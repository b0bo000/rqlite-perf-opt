package store

import (
	"context"
	"fmt"
	"sync"
	"time"
)

type readIndexResult struct {
	readIndex uint64
	preTerm   uint64
	postTerm  uint64
	err       error
}

type readIndexWaiter struct {
	done chan readIndexResult
}

// readIndexCoalescer implements a provably linearizable Two-Phase (Active + Pending)
// ReadIndex coalescer for Raft linearizable reads.
//
// Invariant: a reader arriving while an active VerifyLeader round is already in
// flight NEVER joins the active round; it joins the pending slice. Only after
// the active round finishes is pending promoted to the next active round, and
// only THEN are CurrentTerm() and CommitIndex() sampled before executing a
// single VerifyLeader() heartbeat round for the entire promoted batch. Because
// every reader in the promoted batch was invoked strictly before CommitIndex()
// was sampled and before VerifyLeader() confirmed quorum leadership, every
// write that completed prior to any reader's invocation is guaranteed to have
// Raft log index <= readIndex.
type readIndexCoalescer struct {
	store *Store

	mu      sync.Mutex
	closed  bool
	active  bool
	pending []*readIndexWaiter
}

func newReadIndexCoalescer(s *Store) *readIndexCoalescer {
	return &readIndexCoalescer{store: s}
}

// Close marks the coalescer closed and wakes any queued pending waiters with ErrNotOpen.
func (rc *readIndexCoalescer) Close() {
	rc.mu.Lock()
	rc.closed = true
	pending := rc.pending
	rc.pending = nil
	rc.mu.Unlock()

	for _, w := range pending {
		w.done <- readIndexResult{err: ErrNotOpen}
	}
}

// ReadIndex obtains a linearizable readIndex and the Raft terms sampled before
// and after VerifyLeader. When idle, it executes immediately on the caller's
// goroutine with zero added delay. Under concurrency, arriving readers coalesce
// into the next VerifyLeader round.
func (rc *readIndexCoalescer) ReadIndex(ctx context.Context, timeout time.Duration) (uint64, uint64, uint64, error) {
	rc.mu.Lock()
	if rc.closed {
		rc.mu.Unlock()
		return 0, 0, 0, ErrNotOpen
	}

	// Zero-wait fast path when no VerifyLeader round is in flight.
	if !rc.active && len(rc.pending) == 0 {
		rc.active = true
		rc.mu.Unlock()

		res := rc.execRound(1)

		rc.mu.Lock()
		if rc.closed || len(rc.pending) == 0 {
			rc.active = false
			rc.mu.Unlock()
		} else {
			next := rc.pending
			rc.pending = nil
			rc.mu.Unlock()
			go rc.runLoop(next)
		}
		return res.readIndex, res.preTerm, res.postTerm, res.err
	}

	// A VerifyLeader round is already active: enroll in the next phase (pending).
	w := &readIndexWaiter{done: make(chan readIndexResult, 1)}
	rc.pending = append(rc.pending, w)
	rc.mu.Unlock()

	timer := time.NewTimer(timeout)
	defer timer.Stop()

	select {
	case res := <-w.done:
		return res.readIndex, res.preTerm, res.postTerm, res.err
	case <-ctx.Done():
		return 0, 0, 0, ctx.Err()
	case <-timer.C:
		return 0, 0, 0, fmt.Errorf("timeout waiting for leader verification: %w", ErrWaitForFSMTimeout)
	}
}

func (rc *readIndexCoalescer) runLoop(batch []*readIndexWaiter) {
	for {
		res := rc.execRound(len(batch))
		for _, w := range batch {
			w.done <- res
		}

		rc.mu.Lock()
		if rc.closed || len(rc.pending) == 0 {
			rc.active = false
			rc.mu.Unlock()
			return
		}
		batch = rc.pending
		rc.pending = nil
		rc.mu.Unlock()
	}
}

func (rc *readIndexCoalescer) execRound(batchLen int) readIndexResult {
	s := rc.store
	stats.Add(numVerifyLeaderBatches, 1)
	stats.Add(numVerifyLeaderCoalesced, int64(batchLen))

	// Sample term and commit index strictly AFTER all waiters in this batch
	// were enqueued, then confirm quorum leadership via one VerifyLeader round.
	preTerm := s.raft.CurrentTerm()
	readIndex := s.raft.CommitIndex()
	if err := s.VerifyLeader(); err != nil {
		return readIndexResult{err: err}
	}
	postTerm := s.raft.CurrentTerm()
	return readIndexResult{
		readIndex: readIndex,
		preTerm:   preTerm,
		postTerm:  postTerm,
	}
}
