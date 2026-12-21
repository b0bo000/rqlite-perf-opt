package db

import (
	"context"
	"strings"
	"time"

	command "github.com/rqlite/rqlite/v10/command/proto"
)

// ExecuteBatchItem represents a single Execute request in a batch.
type ExecuteBatchItem struct {
	Request *command.Request
	Timings bool
}

// ExecuteBatchResult holds the execution result and error for one ExecuteBatchItem.
type ExecuteBatchResult struct {
	Results []*command.ExecuteQueryResponse
	Error   error
}

// HasCDC returns true if the writer connection has a CDC pre-update hook configured.
func (db *DB) HasCDC() bool {
	return db.cfg.Writer.PreUpdateHook != nil
}

// HasCDC returns true if the underlying database has a CDC pre-update hook configured.
func (s *SwappableDB) HasCDC() bool {
	s.dbMu.RLock()
	defer s.dbMu.RUnlock()
	return s.db.HasCDC()
}

// ExecuteBatch executes a sequence of Execute requests on the underlying database,
// amortizing SQLite WAL transaction commits while preserving per-request isolation
// and exact error/rollback semantics.
func (s *SwappableDB) ExecuteBatch(ctx context.Context, items []ExecuteBatchItem) ([]ExecuteBatchResult, error) {
	s.dbMu.RLock()
	defer s.dbMu.RUnlock()
	return s.db.ExecuteBatch(ctx, items)
}

// ExecuteBatch executes a sequence of Execute requests on a single acquired writer
// connection, grouping contiguous safe requests into a single outer SQLite WAL
// transaction.
func (db *DB) ExecuteBatch(ctx context.Context, items []ExecuteBatchItem) (results []ExecuteBatchResult, retErr error) {
	if len(items) == 0 {
		return nil, nil
	}
	if len(items) == 1 {
		res, err := db.ExecuteWithContext(ctx, items[0].Request, items[0].Timings)
		if isFatalError(err) {
			return nil, err
		}
		return []ExecuteBatchResult{{Results: res, Error: err}}, nil
	}

	defer func() { retErr = classifyError(retErr) }()

	totalStmts := int64(0)
	for i := range items {
		if items[i].Request != nil {
			totalStmts += int64(len(items[i].Request.Statements))
		}
	}
	stats.Add(numExecutions, totalStmts)

	conn, err := db.AcquireWriter(ctx)
	if err != nil {
		return nil, err
	}
	defer func() { preserveFatalError(&retErr, conn.Close()) }()

	return conn.ExecuteBatch(ctx, items, db.HasCDC())
}

// canBatchExecuteRequest reports whether req can safely execute inside a shared
// outer SQLite transaction without changing its observable semantics.
func canBatchExecuteRequest(req *command.Request, hasCDC bool) bool {
	if req == nil {
		return true
	}
	if req.RollbackOnError || req.DbTimeout > 0 {
		return false
	}
	if req.Transaction && hasCDC {
		return false
	}
	for _, stmt := range req.Statements {
		if stmt == nil || stmt.Sql == "" {
			continue
		}
		if hasUnsafeBatchKeyword(stmt.Sql) {
			return false
		}
	}
	return true
}

// hasUnsafeBatchKeyword scans SQL tokens (skipping comments and quoted literals)
// for keywords that manipulate transaction state or cannot run inside a shared
// outer transaction.
func hasUnsafeBatchKeyword(s string) bool {
	for len(s) > 0 {
		var tok string
		tok, s = nextPragmaToken(s)
		if len(tok) == 0 {
			break
		}
		switch tok[0] {
		case '\'', '"', '`', '[':
			continue
		}
		switch len(tok) {
		case 3:
			if strings.EqualFold(tok, "END") {
				return true
			}
		case 5:
			if strings.EqualFold(tok, "BEGIN") {
				return true
			}
		case 6:
			if strings.EqualFold(tok, "COMMIT") ||
				strings.EqualFold(tok, "PRAGMA") ||
				strings.EqualFold(tok, "VACUUM") ||
				strings.EqualFold(tok, "ATTACH") ||
				strings.EqualFold(tok, "DETACH") {
				return true
			}
		case 7:
			if strings.EqualFold(tok, "RELEASE") {
				return true
			}
		case 8:
			if strings.EqualFold(tok, "ROLLBACK") {
				return true
			}
		case 9:
			if strings.EqualFold(tok, "SAVEPOINT") {
				return true
			}
		}
	}
	return false
}

// ExecuteBatch runs multiple Execute requests sequentially on this writer
// connection. Contiguous safe requests are grouped into a single outer SQLite
// transaction; sub-requests with Transaction=true are isolated via SAVEPOINT
// _rq_sp. Any request with explicit transaction/control SQL, RollbackOnError,
// DbTimeout, or Transaction+CDC commits the outer transaction and runs standalone.
// If a hidden schema-level conflict clause (e.g. ON CONFLICT ROLLBACK) or
// deferred constraint aborts the outer transaction, the affected range is
// deterministically replayed standalone so every caller observes identical
// results to independent execution.
func (c *Conn) ExecuteBatch(ctx context.Context, items []ExecuteBatchItem, hasCDC bool) (out []ExecuteBatchResult, retErr error) {
	out = make([]ExecuteBatchResult, len(items))
	outerTx := false
	batchStart := 0
	var lastPinnedStmt *command.Statement
	lastPinTime := false

	defer func() {
		if outerTx {
			_, rbErr := c.conn.ExecContext(context.Background(), "ROLLBACK")
			preserveFatalError(&retErr, rbErr)
			outerTx = false
		}
		retErr = classifyError(retErr)
	}()

	replayRangeStandalone := func(start, end int) error {
		for k := start; k <= end; k++ {
			res, err := c.Execute(ctx, items[k].Request, items[k].Timings)
			if isFatalError(err) {
				return err
			}
			out[k] = ExecuteBatchResult{Results: res, Error: err}
		}
		return nil
	}

	commitOuter := func(end int) error {
		if !outerTx {
			return nil
		}
		var err error
		func() {
			if ns := lastPinnedStmt.GetTimestamp().GetUnixNano(); lastPinTime && ns != 0 && c.clock != nil {
				c.clock.Pin(time.Unix(0, ns))
				defer c.clock.Unpin()
			}
			_, err = c.conn.ExecContext(ctx, "COMMIT")
		}()
		outerTx = false
		lastPinnedStmt = nil
		lastPinTime = false
		if err == nil {
			return nil
		}
		err = classifyError(err)
		if isFatalError(err) {
			return err
		}
		// Non-fatal COMMIT error (e.g., deferred FK constraint): roll back
		// cleanly and deterministically replay [batchStart..end] standalone.
		if inTx, checkErr := c.InTransaction(); checkErr != nil {
			return classifyError(checkErr)
		} else if inTx {
			if _, rbErr := c.conn.ExecContext(context.Background(), "ROLLBACK"); rbErr != nil {
				return classifyError(rbErr)
			}
		}
		return replayRangeStandalone(batchStart, end)
	}

	for i := 0; i < len(items); i++ {
		req := items[i].Request
		xTime := items[i].Timings

		if !canBatchExecuteRequest(req, hasCDC) {
			if err := commitOuter(i - 1); err != nil {
				return nil, err
			}
			res, err := c.Execute(ctx, req, xTime)
			if isFatalError(err) {
				return nil, err
			}
			out[i] = ExecuteBatchResult{Results: res, Error: err}
			continue
		}

		stmts := trimTrailingEmptyStatements(req.GetStatements())
		if len(stmts) == 0 {
			continue
		}

		// If no outer transaction is open and the next item cannot share a batch,
		// execute standalone directly to avoid redundant BEGIN/COMMIT overhead.
		if !outerTx && (i+1 == len(items) || !canBatchExecuteRequest(items[i+1].Request, hasCDC)) {
			res, err := c.Execute(ctx, req, xTime)
			if isFatalError(err) {
				return nil, err
			}
			out[i] = ExecuteBatchResult{Results: res, Error: err}
			continue
		}

		if !outerTx {
			if _, err := c.conn.ExecContext(ctx, "BEGIN"); err != nil {
				return nil, classifyError(err)
			}
			outerTx = true
			batchStart = i
		}

		// Per-item random seed setup.
		seeded := false
		if req.PinRandom && len(req.RandomSeed) != 0 && c.seededRandom {
			seed, err := randomSeed(req)
			if err != nil {
				out[i] = ExecuteBatchResult{Error: classifyError(err)}
				continue
			}
			if err := c.seedRandom(seed); err != nil {
				return nil, err
			}
			seeded = true
		}

		spActive := false
		if req.Transaction {
			stats.Add(numETx, 1)
			if _, err := c.conn.ExecContext(ctx, "SAVEPOINT _rq_sp"); err != nil {
				if seeded {
					c.unseedRandom()
				}
				return nil, classifyError(err)
			}
			spActive = true
		}

		var itemResults []*command.ExecuteQueryResponse
		var itemErr error
		outerAborted := false

		for _, stmt := range stmts {
			if stmt.Sql == "" {
				continue
			}
			result, err := c.executeStmt(ctx, stmt, req.PinTime, xTime, c.conn, 0)
			if err != nil {
				err = classifyError(err)
				if isFatalError(err) {
					if seeded {
						c.unseedRandom()
					}
					return nil, err
				}
				// Check whether SQLite silently aborted the outer transaction
				// (e.g., table-level ON CONFLICT ROLLBACK or RAISE(ROLLBACK)).
				inTx, txCheckErr := c.InTransaction()
				if txCheckErr != nil {
					if seeded {
						c.unseedRandom()
					}
					return nil, classifyError(txCheckErr)
				}
				if !inTx {
					outerTx = false
					spActive = false
					lastPinnedStmt = nil
					lastPinTime = false
					if seeded {
						c.unseedRandom()
						seeded = false
					}
					if repErr := replayRangeStandalone(batchStart, i); repErr != nil {
						return nil, repErr
					}
					outerAborted = true
					break
				}

				stats.Add(numExecutionErrors, 1)
				if result == nil {
					result = &command.ExecuteQueryResponse{}
				}
				result.Result = &command.ExecuteQueryResponse_E{
					E: newExecuteResultError(err),
				}
				itemResults = append(itemResults, result)
				if spActive {
					if _, rbErr := c.conn.ExecContext(context.Background(), "ROLLBACK TO SAVEPOINT _rq_sp"); rbErr != nil {
						preserveFatalError(&itemErr, classifyError(rbErr))
					}
					if _, relErr := c.conn.ExecContext(context.Background(), "RELEASE SAVEPOINT _rq_sp"); relErr != nil {
						preserveFatalError(&itemErr, classifyError(relErr))
					}
					spActive = false
					if isFatalError(itemErr) {
						if seeded {
							c.unseedRandom()
						}
						return nil, itemErr
					}
					break
				}
				continue
			}
			itemResults = append(itemResults, result)
		}

		if outerAborted {
			continue
		}

		if spActive {
			if _, err := c.conn.ExecContext(ctx, "RELEASE SAVEPOINT _rq_sp"); err != nil {
				err = classifyError(err)
				if isFatalError(err) {
					if seeded {
						c.unseedRandom()
					}
					return nil, err
				}
				itemErr = err
			}
		}

		if seeded {
			c.unseedRandom()
		}

		lastPinnedStmt = stmts[len(stmts)-1]
		lastPinTime = req.PinTime
		out[i] = ExecuteBatchResult{Results: itemResults, Error: itemErr}
	}

	if err := commitOuter(len(items) - 1); err != nil {
		return nil, err
	}
	return out, nil
}
