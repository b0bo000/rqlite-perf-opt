package db

import (
	"context"
	"testing"

	command "github.com/rqlite/rqlite/v10/command/proto"
)

func Test_HasUnsafeBatchKeyword(t *testing.T) {
	unsafe := []string{
		"BEGIN",
		"BEGIN IMMEDIATE",
		"COMMIT",
		"END TRANSACTION",
		"ROLLBACK",
		"INSERT OR ROLLBACK INTO foo VALUES (1)",
		"CREATE TABLE t (id INT PRIMARY KEY ON CONFLICT ROLLBACK)",
		"SAVEPOINT s1",
		"RELEASE s1",
		"PRAGMA cache_size=100",
		"VACUUM",
		"ATTACH DATABASE 'x' AS y",
		"DETACH DATABASE y",
		"/* comment */ begin;",
	}
	for _, s := range unsafe {
		if !hasUnsafeBatchKeyword(s) {
			t.Errorf("expected unsafe for SQL: %q", s)
		}
	}

	safe := []string{
		"INSERT INTO foo VALUES (1, 'BEGIN COMMIT ROLLBACK PRAGMA VACUUM')",
		"INSERT INTO foo VALUES (2, \"SAVEPOINT\") -- ROLLBACK",
		"UPDATE foo SET x = 1 WHERE id = 2 /* BEGIN */",
		"DELETE FROM foo WHERE name = 'END'",
	}
	for _, s := range safe {
		if hasUnsafeBatchKeyword(s) {
			t.Errorf("expected safe for SQL: %q", s)
		}
	}
}

func Test_DB_ExecuteBatch_SavepointAndFallback(t *testing.T) {
	db, _ := mustCreateOnDiskDatabaseWAL(t)
	defer db.Close()

	mustExecute(db, "CREATE TABLE foo (id INTEGER PRIMARY KEY, val TEXT)")
	mustExecute(db, "CREATE TABLE strict_t (id INTEGER PRIMARY KEY ON CONFLICT ROLLBACK, val TEXT)")
	mustExecute(db, "INSERT INTO strict_t VALUES (1, 'existing')")

	// Mix:
	// 0: valid tx insert (id=1)
	// 1: failing tx multi-stmt (inserts id=2, then duplicates id=1 -> must rollback id=2 via SAVEPOINT, keep id=1)
	// 2: valid non-tx insert (id=3)
	// 3: explicit BEGIN/COMMIT fallback (id=4)
	// 4: valid insert (id=5)
	// 5: hidden schema-level ON CONFLICT ROLLBACK conflict on strict_t (must replay [4..5] standalone so id=5 survives!)
	// 6: valid insert (id=6)
	items := []ExecuteBatchItem{
		{Request: &command.Request{Transaction: true, Statements: []*command.Statement{{Sql: "INSERT INTO foo VALUES (1, 'a')"}}}},
		{Request: &command.Request{Transaction: true, Statements: []*command.Statement{
			{Sql: "INSERT INTO foo VALUES (2, 'should_rollback')"},
			{Sql: "INSERT INTO foo VALUES (1, 'dup_fail')"},
		}}},
		{Request: &command.Request{Transaction: false, Statements: []*command.Statement{{Sql: "INSERT INTO foo VALUES (3, 'c')"}}}},
		{Request: &command.Request{Transaction: false, Statements: []*command.Statement{
			{Sql: "BEGIN"},
			{Sql: "INSERT INTO foo VALUES (4, 'd')"},
			{Sql: "COMMIT"},
		}}},
		{Request: &command.Request{Transaction: true, Statements: []*command.Statement{{Sql: "INSERT INTO foo VALUES (5, 'e')"}}}},
		{Request: &command.Request{Transaction: true, Statements: []*command.Statement{{Sql: "INSERT INTO strict_t VALUES (1, 'conflict_rollback')"}}}},
		{Request: &command.Request{Transaction: true, Statements: []*command.Statement{{Sql: "INSERT INTO foo VALUES (6, 'f')"}}}},
	}

	res, err := db.ExecuteBatch(context.Background(), items)
	if err != nil {
		t.Fatalf("ExecuteBatch failed: %v", err)
	}
	if len(res) != len(items) {
		t.Fatalf("expected %d results, got %d", len(items), len(res))
	}

	// Verify item 1 reported error on 2nd stmt.
	if len(res[1].Results) != 2 || res[1].Results[1].GetE().GetError() == "" {
		t.Fatalf("expected error on item 1 stmt 2, got %v", res[1].Results)
	}
	// Verify item 5 reported constraint error.
	if len(res[5].Results) != 1 || res[5].Results[0].GetE().GetError() == "" {
		t.Fatalf("expected error on item 5, got %v", res[5].Results)
	}

	// Verify exact surviving rows in foo: 1, 3, 4, 5, 6 (NOT 2!).
	q, err := db.QueryStringStmt("SELECT id FROM foo ORDER BY id")
	if err != nil {
		t.Fatalf("query failed: %v", err)
	}
	if exp, got := `[{"columns":["id"],"types":["integer"],"values":[[1],[3],[4],[5],[6]]}]`, asJSON(q); exp != got {
		t.Fatalf("unexpected rows: exp %s, got %s", exp, got)
	}
}
