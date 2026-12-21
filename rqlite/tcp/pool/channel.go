package pool

import (
	"errors"
	"net"
	"os"
	"sync"
	"sync/atomic"
	"time"
)

// aLongTimeAgo is a non-zero time far in the past. Setting it as a read
// deadline wakes a blocked Read with a timeout error at once.
var aLongTimeAgo = time.Unix(1, 0)

const (
	// idleWatchDelay is how long an idle connection remains in the pool before
	// a background watcher goroutine is started to detect peer closure/EOF.
	// Connections reused within idleWatchDelay avoid per-RPC goroutine spawns,
	// netpoll read cancellation, and channel wakeups.
	idleWatchDelay = 20 * time.Millisecond

	icStateIdle     int32 = 0 // Sitting in pool, no watcher running.
	icStateActive   int32 = 1 // Claimed by Get() or Close().
	icStateWatching int32 = 2 // Background watcher goroutine started.
)

// channelPool implements the Pool interface using a LIFO idle connection stack
// with deferred peer-liveness watching for long-idle connections.
type channelPool struct {
	mu      sync.Mutex
	conns   []*idleConn // LIFO stack of idle connections; nil when closed.
	maxCap  int
	factory Factory

	scannerRunning bool
	stopCh         chan struct{}

	nOpenConns atomic.Int64
	nStale     atomic.Int64

	// deadHook, if set, is called by a watcher that has found its idle
	// connection unusable. Tests use it to wait for that moment.
	deadHook func()
}

// Factory is a function to create new connections.
type Factory func() (net.Conn, error)

// NewChannelPool returns a new connection pool with the given maximum capacity.
// During a Get(), if there is no idle connection available in the pool, a new
// connection will be created via the Factory() method.
func NewChannelPool(maxCap int, factory Factory) (Pool, error) {
	if factory == nil {
		return nil, errors.New("factory is nil")
	}
	if maxCap <= 0 {
		return nil, errors.New("invalid capacity settings")
	}
	return &channelPool{
		conns:   make([]*idleConn, 0, maxCap),
		maxCap:  maxCap,
		factory: factory,
		stopCh:  make(chan struct{}),
	}, nil
}

// Get implements the Pool interface's Get() method. If there is no idle
// connection available in the pool, a new connection will be created via the
// Factory() method. Do not call Get() on a closed pool.
//
// An idle connection whose remote side has gone away is closed and skipped,
// so a connection returned by Get is one the pool has no reason to doubt.
func (c *channelPool) Get() (net.Conn, error) {
	for {
		c.mu.Lock()
		if c.conns == nil {
			c.mu.Unlock()
			return nil, ErrClosed
		}
		n := len(c.conns)
		if n == 0 {
			factory := c.factory
			c.mu.Unlock()
			conn, err := factory()
			if err != nil {
				return nil, err
			}
			c.nOpenConns.Add(1)
			return c.wrapConn(conn), nil
		}

		// LIFO pop: reuse the most recently active connection first.
		ic := c.conns[n-1]
		c.conns[n-1] = nil
		c.conns = c.conns[:n-1]
		c.mu.Unlock()

		conn, ok := ic.activate()
		if !ok {
			c.discard(conn)
			continue
		}
		return c.wrapConn(conn), nil
	}
}

// Close closes every connection in the pool.
func (c *channelPool) Close() {
	c.mu.Lock()
	conns := c.conns
	c.conns = nil
	c.factory = nil
	if conns != nil {
		close(c.stopCh)
	}
	c.mu.Unlock()

	if conns == nil {
		return
	}

	for _, ic := range conns {
		ic.Close()
	}
	c.nOpenConns.Store(0)
}

// Len returns the number of idle connections.
func (c *channelPool) Len() int {
	c.mu.Lock()
	defer c.mu.Unlock()
	return len(c.conns)
}

// Stats returns stats for the pool.
func (c *channelPool) Stats() (map[string]any, error) {
	c.mu.Lock()
	idle := len(c.conns)
	maxOpen := 0
	if c.conns != nil {
		maxOpen = c.maxCap
	}
	c.mu.Unlock()
	return map[string]any{
		"idle":                 idle,
		"open_connections":     c.nOpenConns.Load(),
		"max_open_connections": maxOpen,
		"stale_discarded":      c.nStale.Load(),
	}, nil
}

// put puts the connection back to the pool. If the pool is full or closed,
// conn is simply closed. A nil conn will be rejected.
func (c *channelPool) put(conn net.Conn, deadlineSet bool) error {
	if conn == nil {
		return errors.New("connection is nil. rejecting")
	}
	c.mu.Lock()
	if c.conns == nil || len(c.conns) >= c.maxCap {
		c.mu.Unlock()
		return c.discard(conn)
	}
	ic := &idleConn{
		Conn:        conn,
		onDead:      c.connDead,
		idleSince:   time.Now(),
		deadlineSet: deadlineSet,
	}
	c.conns = append(c.conns, ic)
	if !c.scannerRunning {
		c.scannerRunning = true
		go c.watchScanner()
	}
	c.mu.Unlock()
	return nil
}

// watchScanner periodically inspects idle connections and starts a read watcher
// only on connections that have been idle for at least idleWatchDelay. It exits
// automatically when the pool becomes empty or is closed.
func (c *channelPool) watchScanner() {
	ticker := time.NewTicker(idleWatchDelay / 2)
	defer ticker.Stop()

	for {
		select {
		case <-c.stopCh:
			return
		case now := <-ticker.C:
			c.mu.Lock()
			if c.conns == nil || len(c.conns) == 0 {
				c.scannerRunning = false
				c.mu.Unlock()
				return
			}

			var toStart []*idleConn
			var toDiscard []net.Conn
			w := 0
			for _, ic := range c.conns {
				if ic.dead.Load() {
					toDiscard = append(toDiscard, ic.Conn)
					continue
				}
				c.conns[w] = ic
				w++
				if ic.state.Load() == icStateIdle && now.Sub(ic.idleSince) >= idleWatchDelay {
					// Clear any prior read deadline while still holding c.mu so
					// Get() cannot pop ic and race SetReadDeadline(aLongTimeAgo).
					if ic.deadlineSet {
						ic.Conn.SetReadDeadline(time.Time{})
					}
					ic.done = make(chan struct{})
					ic.state.Store(icStateWatching)
					toStart = append(toStart, ic)
				}
			}
			for i := w; i < len(c.conns); i++ {
				c.conns[i] = nil
			}
			c.conns = c.conns[:w]
			c.mu.Unlock()

			for _, conn := range toDiscard {
				c.discard(conn)
			}
			for _, ic := range toStart {
				go ic.watch()
			}
		}
	}
}

// discard closes a connection the pool opened and will not hand out again.
func (c *channelPool) discard(conn net.Conn) error {
	c.nOpenConns.Add(-1)
	return conn.Close()
}

// connDead records that a watcher found an idle connection unusable.
func (c *channelPool) connDead() {
	c.nStale.Add(1)
	if c.deadHook != nil {
		c.deadHook()
	}
}

// wrapConn wraps a standard net.Conn in a pool Conn.
func (c *channelPool) wrapConn(conn net.Conn) net.Conn {
	p := &Conn{c: c}
	p.Conn = conn
	return p
}

// idleConn is a connection sitting in the pool. Freshly returned connections
// stay in icStateIdle without a watcher goroutine; if they remain idle past
// idleWatchDelay, watchScanner transitions them to icStateWatching and starts
// ic.watch() to detect remote close, reset, or unexpected bytes (including TLS
// post-handshake messages / close_notify alerts).
type idleConn struct {
	net.Conn
	onDead      func()
	idleSince   time.Time
	deadlineSet bool

	state   atomic.Int32
	done    chan struct{} // allocated when transitioning to icStateWatching
	dead    atomic.Bool   // set by watcher when the connection is unusable
	closing atomic.Bool   // set when pool.Close() is tearing down the connection
}

// watch blocks reading from the connection until it is activated or the
// connection proves unusable.
func (ic *idleConn) watch() {
	defer close(ic.done)
	var b [1]byte
	_, err := ic.Conn.Read(b[:])
	if errors.Is(err, os.ErrDeadlineExceeded) {
		return
	}
	if ic.closing.Load() {
		return
	}
	ic.dead.Store(true)
	if ic.onDead != nil {
		ic.onDead()
	}
}

// activate claims the connection for use, stopping any watcher if one was
// started, and reports whether the connection is still usable.
func (ic *idleConn) activate() (net.Conn, bool) {
	if ic.state.CompareAndSwap(icStateIdle, icStateActive) {
		if ic.deadlineSet {
			ic.Conn.SetReadDeadline(time.Time{})
		}
		return ic.Conn, true
	}
	ic.Conn.SetReadDeadline(aLongTimeAgo)
	<-ic.done
	if ic.dead.Load() {
		return ic.Conn, false
	}
	ic.Conn.SetReadDeadline(time.Time{})
	return ic.Conn, true
}

// Close closes the connection and waits for any active watcher to exit.
func (ic *idleConn) Close() error {
	ic.closing.Store(true)
	if ic.state.CompareAndSwap(icStateIdle, icStateActive) {
		return ic.Conn.Close()
	}
	err := ic.Conn.Close()
	<-ic.done
	return err
}
