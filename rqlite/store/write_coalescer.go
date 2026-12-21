package store

import (
	"context"
	"sync"

	"github.com/hashicorp/raft"
	"github.com/rqlite/rqlite/v10/command"
	"github.com/rqlite/rqlite/v10/command/proto"
)

const (
	writeCoalesceMaxBatchReqs  = 128
	writeCoalesceMaxBatchBytes = 512 * 1024
	writeCoalesceMaxInFlight   = 2
)

type writeResult struct {
	results   []*proto.ExecuteQueryResponse
	raftIndex uint64
	err       error
}

type writeEntry struct {
	req        *proto.ExecuteRequest
	estBytes   int
	done       chan writeResult
	dispatched bool
	canceled   bool
}

// writeCoalescer adaptively batches concurrent synchronous Store.Execute calls
// into single Raft log entries (COMMAND_TYPE_EXECUTE_BATCH) with zero added
// delay when idle.
type writeCoalescer struct {
	store *Store

	mu           sync.Mutex
	closed       bool
	inFlight     int
	pending      []*writeEntry
	pendingBytes int
}

func newWriteCoalescer(s *Store) *writeCoalescer {
	return &writeCoalescer{store: s}
}

// Close marks the coalescer closed and fails all queued (not yet dispatched)
// requests with ErrNotOpen.
func (w *writeCoalescer) Close() {
	w.mu.Lock()
	w.closed = true
	pending := w.pending
	w.pending = nil
	w.pendingBytes = 0
	w.mu.Unlock()

	for _, e := range pending {
		if !e.canceled {
			e.done <- writeResult{err: ErrNotOpen}
		}
	}
}

// Submit submits an ExecuteRequest through the coalescer. When no batch is
// currently in flight, Submit dispatches immediately on the caller's goroutine
// with zero wait. When a batch is already in flight in Raft, concurrent callers
// accumulate into pending and are committed together in a single Raft entry.
func (w *writeCoalescer) Submit(ctx context.Context, ex *proto.ExecuteRequest) ([]*proto.ExecuteQueryResponse, uint64, error) {
	estBytes := estimateExecuteRequestBytes(ex)
	entry := &writeEntry{
		req:      ex,
		estBytes: estBytes,
		done:     make(chan writeResult, 1),
	}

	w.mu.Lock()
	if w.closed {
		w.mu.Unlock()
		return nil, 0, ErrNotOpen
	}

	// Zero-wait fast path: nothing in flight and nothing pending.
	if w.inFlight == 0 && len(w.pending) == 0 {
		entry.dispatched = true
		w.inFlight++
		w.mu.Unlock()

		w.applyBatch([]*writeEntry{entry})

		w.mu.Lock()
		next := w.nextBatchLocked()
		if len(next) == 0 {
			w.inFlight--
			w.mu.Unlock()
		} else {
			// Hand off subsequent accumulated work so this caller returns immediately.
			w.mu.Unlock()
			go w.runLoop(next)
		}

		res := <-entry.done
		return res.results, res.raftIndex, res.err
	}

	// Enqueue behind the in-flight Raft Apply.
	w.pending = append(w.pending, entry)
	w.pendingBytes += estBytes

	// If pending reached a full batch and pipelining headroom exists, launch a
	// second concurrent in-flight Raft Apply immediately.
	if w.inFlight < writeCoalesceMaxInFlight &&
		(len(w.pending) >= writeCoalesceMaxBatchReqs || w.pendingBytes >= writeCoalesceMaxBatchBytes) {
		batch := w.popPendingLocked()
		if len(batch) > 0 {
			w.inFlight++
			w.mu.Unlock()
			go w.runLoop(batch)
		} else {
			w.mu.Unlock()
		}
	} else {
		w.mu.Unlock()
	}

	select {
	case res := <-entry.done:
		return res.results, res.raftIndex, res.err
	case <-ctx.Done():
		w.mu.Lock()
		if !entry.dispatched {
			entry.canceled = true
			w.mu.Unlock()
			return nil, 0, ctx.Err()
		}
		w.mu.Unlock()
		return nil, 0, ctx.Err()
	}
}

func (w *writeCoalescer) runLoop(batch []*writeEntry) {
	for {
		w.applyBatch(batch)

		w.mu.Lock()
		batch = w.nextBatchLocked()
		if len(batch) == 0 {
			w.inFlight--
			w.mu.Unlock()
			return
		}
		w.mu.Unlock()
	}
}

// nextBatchLocked returns the next batch to dispatch while holding w.mu, or nil
// if the caller should decrement inFlight and stop.
func (w *writeCoalescer) nextBatchLocked() []*writeEntry {
	if w.closed {
		return nil
	}
	// Trim leading canceled entries before checking thresholds.
	start := 0
	for start < len(w.pending) && w.pending[start].canceled {
		w.pendingBytes -= w.pending[start].estBytes
		start++
	}
	if start > 0 {
		w.pending = w.pending[start:]
	}
	if len(w.pending) == 0 {
		w.pending = nil
		w.pendingBytes = 0
		return nil
	}
	// When another batch is already in flight, keep steady-state concurrency at
	// 1 in-flight batch unless pending has already filled a full batch.
	if w.inFlight > 1 && len(w.pending) < writeCoalesceMaxBatchReqs && w.pendingBytes < writeCoalesceMaxBatchBytes {
		return nil
	}
	return w.popPendingLocked()
}

// popPendingLocked pops up to writeCoalesceMaxBatchReqs / writeCoalesceMaxBatchBytes
// non-canceled entries from w.pending while holding w.mu, marking them dispatched.
func (w *writeCoalescer) popPendingLocked() []*writeEntry {
	if len(w.pending) == 0 {
		return nil
	}
	batch := make([]*writeEntry, 0, min(len(w.pending), writeCoalesceMaxBatchReqs))
	batchBytes := 0
	consumed := 0
	for consumed < len(w.pending) {
		e := w.pending[consumed]
		if e.canceled {
			w.pendingBytes -= e.estBytes
			consumed++
			continue
		}
		if len(batch) > 0 && (len(batch) >= writeCoalesceMaxBatchReqs || batchBytes+e.estBytes > writeCoalesceMaxBatchBytes) {
			break
		}
		e.dispatched = true
		batch = append(batch, e)
		batchBytes += e.estBytes
		w.pendingBytes -= e.estBytes
		consumed++
	}
	if consumed == len(w.pending) {
		w.pending = nil
		w.pendingBytes = 0
	} else {
		// Copy remaining entries to avoid retaining old backing array references.
		rem := len(w.pending) - consumed
		copy(w.pending, w.pending[consumed:])
		for i := rem; i < len(w.pending); i++ {
			w.pending[i] = nil
		}
		w.pending = w.pending[:rem]
	}
	return batch
}

func (w *writeCoalescer) applyBatch(batch []*writeEntry) {
	if len(batch) == 0 {
		return
	}
	s := w.store

	stats.Add(numWriteCoalesceBatches, 1)
	stats.Add(numWriteCoalesceRequests, int64(len(batch)))

	// Single-request fast path: emit standard COMMAND_TYPE_EXECUTE with zero
	// batch-framing overhead.
	if len(batch) == 1 {
		res, idx, err := s.execute(batch[0].req)
		batch[0].done <- writeResult{results: res, raftIndex: idx, err: err}
		return
	}

	reqs := make([]*proto.ExecuteRequest, len(batch))
	for i, e := range batch {
		reqs[i] = e.req
	}

	b, compressed, err := s.tryCompressExecuteBatch(reqs)
	if err != nil {
		for _, e := range batch {
			e.done <- writeResult{err: err}
		}
		return
	}

	c := &proto.Command{
		Type:       proto.Command_COMMAND_TYPE_EXECUTE_BATCH,
		SubCommand: b,
		Compressed: compressed,
	}
	b, err = command.Marshal(c)
	if err != nil {
		for _, e := range batch {
			e.done <- writeResult{err: err}
		}
		return
	}

	af := s.raft.Apply(b, s.ApplyTimeout)
	if af.Error() != nil {
		applyErr := af.Error()
		if applyErr == raft.ErrNotLeader {
			applyErr = ErrNotLeader
		}
		for _, e := range batch {
			e.done <- writeResult{err: applyErr}
		}
		return
	}

	resps := af.Response().([]*fsmExecuteQueryResponse)
	idx := af.Index()
	for i, e := range batch {
		r := resps[i]
		e.done <- writeResult{results: r.results, raftIndex: idx, err: r.error}
	}
}

func estimateExecuteRequestBytes(ex *proto.ExecuteRequest) int {
	if ex == nil || ex.Request == nil {
		return 16
	}
	n := 32
	for _, stmt := range ex.Request.Statements {
		if stmt == nil {
			continue
		}
		n += len(stmt.Sql) + 16
		for _, p := range stmt.Parameters {
			switch v := p.GetValue().(type) {
			case *proto.Parameter_S:
				n += len(v.S) + 4
			case *proto.Parameter_Y:
				n += len(v.Y) + 4
			default:
				n += 12
			}
		}
	}
	return n
}
