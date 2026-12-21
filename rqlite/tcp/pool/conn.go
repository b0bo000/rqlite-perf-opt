package pool

import (
	"net"
	"sync"
	"sync/atomic"
	"time"
)

// Conn is a wrapper around net.Conn to modify the behavior of
// net.Conn's Close() method.
type Conn struct {
	net.Conn
	mu          sync.Mutex
	c           *channelPool
	unusable    bool
	deadlineSet atomic.Bool
}

// SetDeadline tracks that a deadline was applied on the connection before
// delegating to the underlying net.Conn.
func (p *Conn) SetDeadline(t time.Time) error {
	p.deadlineSet.Store(true)
	return p.Conn.SetDeadline(t)
}

// SetReadDeadline tracks that a read deadline was applied on the connection
// before delegating to the underlying net.Conn.
func (p *Conn) SetReadDeadline(t time.Time) error {
	p.deadlineSet.Store(true)
	return p.Conn.SetReadDeadline(t)
}

// Close puts the given connection back into the pool instead of closing it.
func (p *Conn) Close() error {
	p.mu.Lock()
	defer p.mu.Unlock()
	if p.unusable {
		if p.Conn != nil {
			return p.c.discard(p.Conn)
		}
		return nil
	}
	return p.c.put(p.Conn, p.deadlineSet.Load())
}

// MarkUnusable marks the connection as unusable, so the pool closes it instead of returning it to the pool.
func (p *Conn) MarkUnusable() {
	p.mu.Lock()
	defer p.mu.Unlock()
	p.unusable = true
}
