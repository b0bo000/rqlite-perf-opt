package proto

// Command_COMMAND_TYPE_EXECUTE_BATCH is the command type for a coalesced batch
// of ExecuteRequest messages encoded as length-prefixed protobuf records inside
// Command.SubCommand.
const Command_COMMAND_TYPE_EXECUTE_BATCH Command_Type = 8

func init() {
	Command_Type_name[int32(Command_COMMAND_TYPE_EXECUTE_BATCH)] = "COMMAND_TYPE_EXECUTE_BATCH"
	Command_Type_value["COMMAND_TYPE_EXECUTE_BATCH"] = int32(Command_COMMAND_TYPE_EXECUTE_BATCH)
}
