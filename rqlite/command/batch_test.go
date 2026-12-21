package command

import (
	"testing"

	"github.com/rqlite/rqlite/v10/command/proto"
)

func Test_MarshalUnmarshalExecuteBatch(t *testing.T) {
	m := NewRequestMarshaler()
	reqs := []*proto.ExecuteRequest{
		{
			Request: &proto.Request{
				Transaction: true,
				Statements: []*proto.Statement{
					{Sql: "INSERT INTO foo(id, name) VALUES(1, 'alice')"},
				},
			},
			Timings: true,
		},
		{
			Request: &proto.Request{
				Transaction: false,
				Statements: []*proto.Statement{
					{Sql: "INSERT INTO foo(id, name) VALUES(2, 'bob')"},
					{Sql: "UPDATE foo SET name='bobby' WHERE id=2"},
				},
			},
		},
	}

	for _, forceComp := range []bool{false, true} {
		m.ForceCompression = forceComp
		b, compressed, err := m.MarshalExecuteBatch(reqs)
		if err != nil {
			t.Fatalf("MarshalExecuteBatch(forceComp=%v) failed: %v", forceComp, err)
		}
		if forceComp && !compressed {
			t.Fatalf("expected compressed=true when ForceCompression=true")
		}

		cmd := &proto.Command{
			Type:       proto.Command_COMMAND_TYPE_EXECUTE_BATCH,
			SubCommand: b,
			Compressed: compressed,
		}
		wire, err := Marshal(cmd)
		if err != nil {
			t.Fatalf("Marshal Command failed: %v", err)
		}

		var decodedCmd proto.Command
		if err := Unmarshal(wire, &decodedCmd); err != nil {
			t.Fatalf("Unmarshal Command failed: %v", err)
		}
		if decodedCmd.Type != proto.Command_COMMAND_TYPE_EXECUTE_BATCH {
			t.Fatalf("expected type %v, got %v", proto.Command_COMMAND_TYPE_EXECUTE_BATCH, decodedCmd.Type)
		}

		got, err := UnmarshalExecuteBatch(&decodedCmd)
		if err != nil {
			t.Fatalf("UnmarshalExecuteBatch failed: %v", err)
		}
		if len(got) != len(reqs) {
			t.Fatalf("expected %d reqs, got %d", len(reqs), len(got))
		}
		if !got[0].Request.Transaction || !got[0].Timings {
			t.Fatalf("unexpected item 0 flags: tx=%v timings=%v", got[0].Request.Transaction, got[0].Timings)
		}
		if got[0].Request.Statements[0].Sql != reqs[0].Request.Statements[0].Sql {
			t.Fatalf("unexpected item 0 sql: %q", got[0].Request.Statements[0].Sql)
		}
		if len(got[1].Request.Statements) != 2 || got[1].Request.Statements[1].Sql != reqs[1].Request.Statements[1].Sql {
			t.Fatalf("unexpected item 1 stmts: %v", got[1].Request.Statements)
		}
	}
}
