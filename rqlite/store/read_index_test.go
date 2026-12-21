package store

import (
	"context"
	"expvar"
	"fmt"
	"sync"
	"sync/atomic"
	"testing"
	"time"

	"github.com/rqlite/rqlite/v10/command/proto"
)

func Test_ReadIndex_CoalescingAndLinearizability_3Node(t *testing.T) {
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

	s2, ln2 := mustNewStore(t)
	defer ln2.Close()
	if err := s2.Open(); err != nil {
		t.Fatalf("open s2: %s", err)
	}
	defer s2.Close(true)
	if err := s0.Join(joinRequest(s2.ID(), s2.Addr(), true)); err != nil {
		t.Fatalf("join s2: %s", err)
	}
	if _, err := s2.WaitForLeader(10 * time.Second); err != nil {
		t.Fatalf("s2 leader: %s", err)
	}

	_, _, err := s0.Execute(context.Background(), executeRequestFromStrings([]string{
		"CREATE TABLE counter (id INT PRIMARY KEY, v INT)",
		"INSERT INTO counter VALUES (1, 0)",
	}, false, true))
	if err != nil {
		t.Fatalf("setup failed: %s", err)
	}

	// Warm up strongReadTerm with the first linearizable read (which upgrades to STRONG once).
	warmQR := queryRequestFromString("SELECT v FROM counter WHERE id = 1", false, false, false)
	warmQR.Level = proto.ConsistencyLevel_LINEARIZABLE
	if _, _, _, err := s0.Query(context.Background(), warmQR); err != nil {
		t.Fatalf("warmup linearizable query failed: %s", err)
	}

	batchesBefore := stats.Get(numVerifyLeaderBatches).(*expvar.Int).Value()
	coalescedBefore := stats.Get(numVerifyLeaderCoalesced).(*expvar.Int).Value()

	// Real-time linearizability invariant:
	// Any write v = k that has completed before a linearizable read is invoked
	// MUST be visible to that read (got >= minAllowed).
	var committedVal atomic.Int64
	var stopWriters atomic.Bool
	var errMu sync.Mutex
	var firstErr error
	setErr := func(e error) {
		errMu.Lock()
		if firstErr == nil {
			firstErr = e
		}
		errMu.Unlock()
	}

	var writerWG sync.WaitGroup
	writerWG.Add(1)
	go func() {
		defer writerWG.Done()
		for k := int64(1); k <= 25 && !stopWriters.Load(); k++ {
			er := executeRequestFromString(fmt.Sprintf("UPDATE counter SET v = %d WHERE id = 1", k), false, true)
			if _, _, err := s0.Execute(context.Background(), er); err != nil {
				setErr(fmt.Errorf("write %d failed: %w", k, err))
				return
			}
			committedVal.Store(k)
		}
	}()

	const numReaders = 32
	const readsPerReader = 20
	var readerWG sync.WaitGroup
	readerWG.Add(numReaders)
	for r := 0; r < numReaders; r++ {
		go func(id int) {
			defer readerWG.Done()
			var lastSeen int64
			for i := 0; i < readsPerReader; i++ {
				minAllowed := committedVal.Load()
				qr := queryRequestFromString("SELECT v FROM counter WHERE id = 1", false, false, false)
				qr.Level = proto.ConsistencyLevel_LINEARIZABLE
				rows, lvl, _, err := s0.Query(context.Background(), qr)
				if err != nil {
					setErr(fmt.Errorf("reader %d iter %d failed: %w", id, i, err))
					return
				}
				if lvl != proto.ConsistencyLevel_LINEARIZABLE {
					setErr(fmt.Errorf("reader %d iter %d expected LINEARIZABLE, got %v", id, i, lvl))
					return
				}
				got := rows[0].Values[0].Parameters[0].GetI()
				if got < minAllowed {
					setErr(fmt.Errorf("LINEARIZABILITY VIOLATION reader %d iter %d: got %d < committed %d", id, i, got, minAllowed))
					return
				}
				if got < lastSeen {
					setErr(fmt.Errorf("MONOTONIC READ VIOLATION reader %d iter %d: got %d < lastSeen %d", id, i, got, lastSeen))
					return
				}
				lastSeen = got
			}
		}(r)
	}

	readerWG.Wait()
	stopWriters.Store(true)
	writerWG.Wait()

	if firstErr != nil {
		t.Fatal(firstErr)
	}

	batches := stats.Get(numVerifyLeaderBatches).(*expvar.Int).Value() - batchesBefore
	coalesced := stats.Get(numVerifyLeaderCoalesced).(*expvar.Int).Value() - coalescedBefore
	if coalesced != numReaders*readsPerReader {
		t.Fatalf("expected %d coalesced reads, got %d", numReaders*readsPerReader, coalesced)
	}
	if batches >= coalesced {
		t.Fatalf("expected VerifyLeader coalescing (batches=%d, coalesced=%d)", batches, coalesced)
	}
	t.Logf("3-node ReadIndex coalescing: %d linearizable reads in %d VerifyLeader rounds (avg %.2f reads/round)",
		coalesced, batches, float64(coalesced)/float64(batches))

	// Follower linearizable read must return ErrNotLeader cleanly.
	qrF := queryRequestFromString("SELECT v FROM counter WHERE id = 1", false, false, false)
	qrF.Level = proto.ConsistencyLevel_LINEARIZABLE
	if _, _, _, err := s1.Query(context.Background(), qrF); err != ErrNotLeader {
		t.Fatalf("expected ErrNotLeader on follower linearizable read, got %v", err)
	}
}

func Test_ReadIndex_ContextCancelAndUnsubscribe(t *testing.T) {
	s, ln := mustNewStore(t)
	defer ln.Close()
	if err := s.Open(); err != nil {
		t.Fatalf("open: %s", err)
	}
	defer s.Close(true)
	if err := s.Bootstrap(NewServer(s.ID(), s.Addr(), true)); err != nil {
		t.Fatalf("bootstrap: %s", err)
	}
	if _, err := s.WaitForLeader(10 * time.Second); err != nil {
		t.Fatalf("leader: %s", err)
	}

	// Verify canceled context while waiting on pending ReadIndex returns context.Canceled promptly.
	rc := s.readIndexCoalescer
	rc.mu.Lock()
	rc.active = true
	rc.mu.Unlock()

	ctx, cancel := context.WithCancel(context.Background())
	errCh := make(chan error, 1)
	go func() {
		_, _, _, err := rc.ReadIndex(ctx, 5*time.Second)
		errCh <- err
	}()

	time.Sleep(10 * time.Millisecond)
	cancel()
	select {
	case err := <-errCh:
		if err != context.Canceled {
			t.Fatalf("expected context.Canceled, got %v", err)
		}
	case <-time.After(2 * time.Second):
		t.Fatal("timed out waiting for canceled ReadIndex")
	}

	rc.mu.Lock()
	rc.active = false
	rc.pending = nil
	rc.mu.Unlock()

	// Verify fsmTarget.Unsubscribe cleans up subscribers on timeout (no subscriber leak!).
	s.strongReadTerm.Store(s.raft.CurrentTerm())
	ch := s.fsmTarget.Subscribe(s.fsmIdx.Load() + 1000)
	if s.fsmTarget.Len() != 1 {
		t.Fatalf("expected 1 subscriber, got %d", s.fsmTarget.Len())
	}
	s.fsmTarget.Unsubscribe(ch)
	if s.fsmTarget.Len() != 0 {
		t.Fatalf("expected 0 subscribers after Unsubscribe, got %d", s.fsmTarget.Len())
	}
}

func Test_IsVoter_CacheUpdatesOnJoinDemotePromote(t *testing.T) {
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

	if v, err := s0.IsVoter(); err != nil || !v {
		t.Fatalf("expected leader s0 IsVoter=true, got %v, %v", v, err)
	}
	if got := s0.voterCache.Load(); got != voterCacheTrue {
		t.Fatalf("expected leader voterCacheTrue, got %d", got)
	}

	s1, ln1 := mustNewStore(t)
	defer ln1.Close()
	if err := s1.Open(); err != nil {
		t.Fatalf("open s1: %s", err)
	}
	defer s1.Close(true)
	if err := s0.Join(joinRequest(s1.ID(), s1.Addr(), false)); err != nil {
		t.Fatalf("join s1 non-voter: %s", err)
	}
	if _, err := s1.WaitForLeader(10 * time.Second); err != nil {
		t.Fatalf("s1 leader: %s", err)
	}

	testPoll(t, func() bool {
		v, err := s1.IsVoter()
		return err == nil && !v && s1.voterCache.Load() == voterCacheFalse
	}, 20*time.Millisecond, 5*time.Second)

	// Promote s1 to voter and verify cache updates to true.
	if err := s0.Promote(context.Background(), &proto.PromoteNodeRequest{Id: s1.ID()}); err != nil {
		t.Fatalf("promote s1: %s", err)
	}
	testPoll(t, func() bool {
		v, err := s1.IsVoter()
		return err == nil && v && s1.voterCache.Load() == voterCacheTrue
	}, 20*time.Millisecond, 5*time.Second)

	// Demote s1 back to non-voter and verify cache updates to false.
	if err := s0.Demote(context.Background(), &proto.DemoteNodeRequest{Id: s1.ID()}); err != nil {
		t.Fatalf("demote s1: %s", err)
	}
	testPoll(t, func() bool {
		v, err := s1.IsVoter()
		return err == nil && !v && s1.voterCache.Load() == voterCacheFalse
	}, 20*time.Millisecond, 5*time.Second)
}

func Test_FollowerStrongQuerySkip_3Node(t *testing.T) {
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

	s2, ln2 := mustNewStore(t)
	defer ln2.Close()
	if err := s2.Open(); err != nil {
		t.Fatalf("open s2: %s", err)
	}
	defer s2.Close(true)
	if err := s0.Join(joinRequest(s2.ID(), s2.Addr(), true)); err != nil {
		t.Fatalf("join s2: %s", err)
	}
	if _, err := s2.WaitForLeader(10 * time.Second); err != nil {
		t.Fatalf("s2 leader: %s", err)
	}

	_, _, err := s0.Execute(context.Background(), executeRequestFromStrings([]string{
		"CREATE TABLE t (id INT PRIMARY KEY, name TEXT)",
		"INSERT INTO t VALUES (1, 'rqlite')",
	}, false, true))
	if err != nil {
		t.Fatalf("setup failed: %s", err)
	}

	skippedBefore := stats.Get(numFollowerStrongQueriesSkipped).(*expvar.Int).Value()
	const numStrong = 10
	var lastIdx uint64
	for i := 0; i < numStrong; i++ {
		qr := queryRequestFromString("SELECT name FROM t WHERE id = 1", false, false, false)
		qr.Level = proto.ConsistencyLevel_STRONG
		rows, lvl, idx, err := s0.Query(context.Background(), qr)
		if err != nil {
			t.Fatalf("STRONG query %d failed: %s", i, err)
		}
		if lvl != proto.ConsistencyLevel_STRONG {
			t.Fatalf("expected STRONG, got %v", lvl)
		}
		if got := rows[0].Values[0].Parameters[0].GetS(); got != "rqlite" {
			t.Fatalf("expected 'rqlite', got %q", got)
		}
		lastIdx = idx
	}

	// Wait for both followers to apply up to lastIdx.
	for name, f := range map[string]*Store{"s1": s1, "s2": s2} {
		select {
		case <-f.fsmTarget.Subscribe(lastIdx):
		case <-time.After(10 * time.Second):
			t.Fatalf("%s timed out waiting for index %d", name, lastIdx)
		}
	}

	skipped := stats.Get(numFollowerStrongQueriesSkipped).(*expvar.Int).Value() - skippedBefore
	if skipped < int64(2*numStrong) {
		t.Fatalf("expected at least %d follower STRONG queries skipped, got %d", 2*numStrong, skipped)
	}
	t.Logf("Follower STRONG queries skipped: %d for %d leader STRONG queries across 2 followers", skipped, numStrong)
}
