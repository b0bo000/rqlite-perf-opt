package store

import (
	"context"
	"expvar"
	"fmt"
	"sync"
	"testing"
	"time"

	"github.com/rqlite/rqlite/v10/command/proto"
)

func Test_WriteCoalescer_ConcurrentWrites_3Node(t *testing.T) {
	s0, ln0 := mustNewStore(t)
	defer ln0.Close()
	if err := s0.Open(); err != nil {
		t.Fatalf("failed to open s0: %s", err)
	}
	defer s0.Close(true)
	if err := s0.Bootstrap(NewServer(s0.ID(), s0.Addr(), true)); err != nil {
		t.Fatalf("failed to bootstrap s0: %s", err)
	}
	if _, err := s0.WaitForLeader(10 * time.Second); err != nil {
		t.Fatalf("s0 wait for leader: %s", err)
	}

	s1, ln1 := mustNewStore(t)
	defer ln1.Close()
	if err := s1.Open(); err != nil {
		t.Fatalf("failed to open s1: %s", err)
	}
	defer s1.Close(true)
	if err := s0.Join(joinRequest(s1.ID(), s1.Addr(), true)); err != nil {
		t.Fatalf("failed to join s1: %s", err)
	}
	if _, err := s1.WaitForLeader(10 * time.Second); err != nil {
		t.Fatalf("s1 wait for leader: %s", err)
	}

	s2, ln2 := mustNewStore(t)
	defer ln2.Close()
	if err := s2.Open(); err != nil {
		t.Fatalf("failed to open s2: %s", err)
	}
	defer s2.Close(true)
	if err := s0.Join(joinRequest(s2.ID(), s2.Addr(), true)); err != nil {
		t.Fatalf("failed to join s2: %s", err)
	}
	if _, err := s2.WaitForLeader(10 * time.Second); err != nil {
		t.Fatalf("s2 wait for leader: %s", err)
	}

	_, _, err := s0.Execute(context.Background(), executeRequestFromString(
		"CREATE TABLE items (id INTEGER PRIMARY KEY AUTOINCREMENT, worker INT, seq INT)", false, false))
	if err != nil {
		t.Fatalf("create table failed: %s", err)
	}

	batchesBefore := stats.Get(numWriteCoalesceBatches).(*expvar.Int).Value()
	reqsBefore := stats.Get(numWriteCoalesceRequests).(*expvar.Int).Value()

	const workers = 32
	const perWorker = 10
	const total = workers * perWorker

	var (
		wg        sync.WaitGroup
		mu        sync.Mutex
		seenIDs   = make(map[int64]bool, total)
		maxIdx    uint64
		firstErr  error
	)

	wg.Add(workers)
	for w := 0; w < workers; w++ {
		go func(workerID int) {
			defer wg.Done()
			for seq := 0; seq < perWorker; seq++ {
				er := executeRequestFromString(
					fmt.Sprintf("INSERT INTO items(worker, seq) VALUES(%d, %d)", workerID, seq),
					false, true)
				res, idx, err := s0.Execute(context.Background(), er)
				mu.Lock()
				if err != nil && firstErr == nil {
					firstErr = fmt.Errorf("worker %d seq %d err: %w", workerID, seq, err)
				} else if err == nil {
					if idx == 0 && firstErr == nil {
						firstErr = fmt.Errorf("worker %d seq %d got raftIndex=0", workerID, seq)
					}
					if idx > maxIdx {
						maxIdx = idx
					}
					if len(res) != 1 || res[0].GetE() == nil {
						if firstErr == nil {
							firstErr = fmt.Errorf("worker %d seq %d unexpected res: %v", workerID, seq, res)
						}
					} else {
						e := res[0].GetE()
						if e.RowsAffected != 1 && firstErr == nil {
							firstErr = fmt.Errorf("worker %d seq %d rows_affected=%d", workerID, seq, e.RowsAffected)
						}
						if seenIDs[e.LastInsertId] && firstErr == nil {
							firstErr = fmt.Errorf("duplicate last_insert_id %d", e.LastInsertId)
						}
						seenIDs[e.LastInsertId] = true
					}
				}
				mu.Unlock()
			}
		}(w)
	}
	wg.Wait()

	if firstErr != nil {
		t.Fatalf("concurrent write error: %v", firstErr)
	}
	if len(seenIDs) != total {
		t.Fatalf("expected %d unique last_insert_ids, got %d", total, len(seenIDs))
	}

	batches := stats.Get(numWriteCoalesceBatches).(*expvar.Int).Value() - batchesBefore
	reqs := stats.Get(numWriteCoalesceRequests).(*expvar.Int).Value() - reqsBefore
	if reqs != total {
		t.Fatalf("expected %d coalesced requests, got %d", total, reqs)
	}
	if batches >= reqs {
		t.Fatalf("expected write coalescing to reduce Raft entries (batches=%d, reqs=%d)", batches, reqs)
	}
	t.Logf("3-node write coalescing: %d requests committed in %d Raft batches (avg %.2f reqs/batch)",
		reqs, batches, float64(reqs)/float64(batches))

	// Wait for all 3 nodes to apply maxIdx and verify identical row counts.
	for name, node := range map[string]*Store{"leader": s0, "follower1": s1, "follower2": s2} {
		select {
		case <-node.fsmTarget.Subscribe(maxIdx):
		case <-time.After(10 * time.Second):
			t.Fatalf("%s timed out waiting for fsmIndex %d (current %d)", name, maxIdx, node.fsmIdx.Load())
		}
		qr := queryRequestFromString("SELECT COUNT(*) FROM items", false, false, false)
		qr.Level = proto.ConsistencyLevel_NONE
		rows, _, _, err := node.Query(context.Background(), qr)
		if err != nil {
			t.Fatalf("%s query failed: %s", name, err)
		}
		if got := rows[0].Values[0].Parameters[0].GetI(); got != total {
			t.Fatalf("%s row count mismatch: want %d, got %d", name, total, got)
		}
	}
}

func Test_WriteCoalescer_TransactionErrorIsolationAndFallback(t *testing.T) {
	s, ln := mustNewStore(t)
	defer ln.Close()
	if err := s.Open(); err != nil {
		t.Fatalf("failed to open store: %s", err)
	}
	defer s.Close(true)
	if err := s.Bootstrap(NewServer(s.ID(), s.Addr(), true)); err != nil {
		t.Fatalf("failed to bootstrap store: %s", err)
	}
	if _, err := s.WaitForLeader(10 * time.Second); err != nil {
		t.Fatalf("wait for leader: %s", err)
	}

	_, _, err := s.Execute(context.Background(), executeRequestFromStrings([]string{
		"CREATE TABLE kv (k INT PRIMARY KEY, v TEXT)",
		"CREATE TABLE strict_kv (k INT PRIMARY KEY ON CONFLICT ROLLBACK, v TEXT)",
		"INSERT INTO kv VALUES (0, 'seed')",
		"INSERT INTO strict_kv VALUES (0, 'seed')",
	}, false, true))
	if err != nil {
		t.Fatalf("setup failed: %s", err)
	}

	const nGood = 20
	const nBadTx = 10
	const nFallback = 10

	var wg sync.WaitGroup
	errCh := make(chan error, nGood+nBadTx+nFallback)

	// Good concurrent tx writes (keys 1..20).
	for i := 1; i <= nGood; i++ {
		wg.Add(1)
		go func(id int) {
			defer wg.Done()
			er := executeRequestFromString(fmt.Sprintf("INSERT INTO kv VALUES (%d, 'good')", id), false, true)
			res, _, err := s.Execute(context.Background(), er)
			if err != nil {
				errCh <- fmt.Errorf("good %d err: %w", id, err)
				return
			}
			if res[0].GetE().GetError() != "" {
				errCh <- fmt.Errorf("good %d sql err: %s", id, res[0].GetE().GetError())
			}
		}(i)
	}

	// Failing tx writes: stmt 1 inserts key 1000+i, stmt 2 collides with key 0 -> MUST rollback stmt 1 only!
	for i := 1; i <= nBadTx; i++ {
		wg.Add(1)
		go func(id int) {
			defer wg.Done()
			er := executeRequestFromStrings([]string{
				fmt.Sprintf("INSERT INTO kv VALUES (%d, 'rolled_back')", 1000+id),
				"INSERT INTO kv VALUES (0, 'dup')",
			}, false, true)
			res, _, err := s.Execute(context.Background(), er)
			if err != nil {
				errCh <- fmt.Errorf("badTx %d err: %w", id, err)
				return
			}
			if len(res) != 2 || res[1].GetE().GetError() == "" {
				errCh <- fmt.Errorf("badTx %d expected error on stmt 2, got %v", id, res)
			}
		}(i)
	}

	// Fallback writes: explicit BEGIN/COMMIT, PRAGMA, and hidden ON CONFLICT ROLLBACK.
	for i := 1; i <= nFallback; i++ {
		wg.Add(1)
		go func(id int) {
			defer wg.Done()
			var er *proto.ExecuteRequest
			switch id % 3 {
			case 0:
				er = executeRequestFromStrings([]string{
					"BEGIN",
					fmt.Sprintf("INSERT INTO kv VALUES (%d, 'explicit_tx')", 2000+id),
					"COMMIT",
				}, false, false)
			case 1:
				er = executeRequestFromString("INSERT INTO strict_kv VALUES (0, 'conflict_rollback')", false, true)
			case 2:
				er = executeRequestFromString("PRAGMA cache_size", false, false)
			}
			if _, _, err := s.Execute(context.Background(), er); err != nil {
				errCh <- fmt.Errorf("fallback %d err: %w", id, err)
			}
		}(i)
	}

	wg.Wait()
	close(errCh)
	for e := range errCh {
		t.Fatal(e)
	}

	// Verify all 20 good rows + 3 explicit_tx rows (id=3,6,9) + 1 seed row = 24 rows,
	// and ZERO rolled-back rows (1001..1010)!
	qr := queryRequestFromString("SELECT COUNT(*) FROM kv WHERE k >= 1000 AND k < 2000", false, false, false)
	rows, _, _, err := s.Query(context.Background(), qr)
	if err != nil {
		t.Fatalf("query rolled back failed: %s", err)
	}
	if got := rows[0].Values[0].Parameters[0].GetI(); got != 0 {
		t.Fatalf("expected 0 rolled-back rows, got %d", got)
	}

	qr2 := queryRequestFromString("SELECT COUNT(*) FROM kv WHERE k >= 1 AND k <= 20", false, false, false)
	rows2, _, _, err := s.Query(context.Background(), qr2)
	if err != nil {
		t.Fatalf("query good failed: %s", err)
	}
	if got := rows2[0].Values[0].Parameters[0].GetI(); got != nGood {
		t.Fatalf("expected %d good rows preserved, got %d", nGood, got)
	}
}

func Test_WriteCoalescer_PreSubmitCancel(t *testing.T) {
	s, ln := mustNewStore(t)
	defer ln.Close()
	if err := s.Open(); err != nil {
		t.Fatalf("failed to open store: %s", err)
	}
	defer s.Close(true)
	if err := s.Bootstrap(NewServer(s.ID(), s.Addr(), true)); err != nil {
		t.Fatalf("failed to bootstrap store: %s", err)
	}
	if _, err := s.WaitForLeader(10 * time.Second); err != nil {
		t.Fatalf("wait for leader: %s", err)
	}

	_, _, err := s.Execute(context.Background(), executeRequestFromString("CREATE TABLE ctest (id INT)", false, false))
	if err != nil {
		t.Fatalf("create table: %s", err)
	}

	// Hold the coalescer's inFlight slot artificially so a queued request sits in pending,
	// then cancel its context before dispatch!
	wc := s.writeCoalescer
	wc.mu.Lock()
	wc.inFlight = 1
	wc.mu.Unlock()

	ctx, cancel := context.WithCancel(context.Background())
	doneCh := make(chan error, 1)
	go func() {
		_, _, err := wc.Submit(ctx, executeRequestFromString("INSERT INTO ctest VALUES (999)", false, false))
		doneCh <- err
	}()

	// Wait until the entry is queued in pending.
	deadline := time.Now().Add(2 * time.Second)
	for {
		wc.mu.Lock()
		n := len(wc.pending)
		wc.mu.Unlock()
		if n == 1 {
			break
		}
		if time.Now().After(deadline) {
			t.Fatal("timed out waiting for entry to enqueue")
		}
		time.Sleep(time.Millisecond)
	}

	cancel()
	select {
	case err := <-doneCh:
		if err != context.Canceled {
			t.Fatalf("expected context.Canceled, got %v", err)
		}
	case <-time.After(2 * time.Second):
		t.Fatal("timed out waiting for canceled Submit")
	}

	// Drain pending via nextBatchLocked and release inFlight; canceled entry must be skipped.
	wc.mu.Lock()
	next := wc.nextBatchLocked()
	wc.inFlight = 0
	wc.mu.Unlock()
	if len(next) != 0 {
		t.Fatalf("expected 0 dispatched entries after cancel, got %d", len(next))
	}

	qr := queryRequestFromString("SELECT COUNT(*) FROM ctest", false, false, false)
	rows, _, _, err := s.Query(context.Background(), qr)
	if err != nil {
		t.Fatalf("query failed: %s", err)
	}
	if got := rows[0].Values[0].Parameters[0].GetI(); got != 0 {
		t.Fatalf("canceled write was unexpectedly applied (count=%d)", got)
	}
}

func Test_WriteCoalescer_LeadershipLoss(t *testing.T) {
	s0, ln0 := mustNewStore(t)
	defer ln0.Close()
	if err := s0.Open(); err != nil {
		t.Fatalf("open s0: %s", err)
	}
	defer s0.Close(true)
	if err := s0.Bootstrap(NewServer(s0.ID(), s0.Addr(), true)); err != nil {
		t.Fatalf("bootstrap s0: %s", err)
	}
	if _, err := s0.WaitForLeader(10 * time.Second); err != nil {
		t.Fatalf("s0 leader: %s", err)
	}

	s1, ln1 := mustNewStore(t)
	defer ln1.Close()
	if err := s1.Open(); err != nil {
		t.Fatalf("open s1: %s", err)
	}
	defer s1.Close(true)
	if err := s0.Join(joinRequest(s1.ID(), s1.Addr(), true)); err != nil {
		t.Fatalf("join s1: %s", err)
	}
	if _, err := s1.WaitForLeader(10 * time.Second); err != nil {
		t.Fatalf("s1 leader: %s", err)
	}

	// Executing on follower s1 must return ErrNotLeader cleanly.
	_, _, err := s1.Execute(context.Background(), executeRequestFromString("CREATE TABLE t (id INT)", false, false))
	if err != ErrNotLeader {
		t.Fatalf("expected ErrNotLeader on follower, got %v", err)
	}

	// Direct submission through follower's coalescer must also propagate ErrNotLeader.
	_, _, err = s1.writeCoalescer.Submit(context.Background(), executeRequestFromString("CREATE TABLE t (id INT)", false, false))
	if err != ErrNotLeader {
		t.Fatalf("expected ErrNotLeader from follower coalescer, got %v", err)
	}
}
