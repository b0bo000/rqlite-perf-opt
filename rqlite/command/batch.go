package command

import (
	"encoding/binary"
	"fmt"

	"github.com/rqlite/rqlite/v10/command/proto"
	pb "google.golang.org/protobuf/proto"
)

// MarshalExecuteBatch encodes a slice of ExecuteRequest messages as a single
// length-prefixed binary payload, applying gzip compression according to the
// marshaler's thresholds.
func (m *RequestMarshaler) MarshalExecuteBatch(reqs []*proto.ExecuteRequest) ([]byte, bool, error) {
	stats.Add(numRequests, int64(len(reqs)))

	compress := false
	totalStmts := 0
	totalSize := 0
	for _, r := range reqs {
		stmts := r.GetRequest().GetStatements()
		totalStmts += len(stmts)
		if totalStmts >= m.BatchThreshold {
			compress = true
			break
		}
		for i := range stmts {
			totalSize += len(stmts[i].Sql)
			for _, p := range stmts[i].Parameters {
				switch v := p.GetValue().(type) {
				case *proto.Parameter_S:
					totalSize += len(v.S)
				case *proto.Parameter_Y:
					totalSize += len(v.Y)
				}
			}
			if totalSize >= m.SizeThreshold {
				compress = true
				break
			}
		}
		if compress {
			break
		}
	}

	// Precompute exact buffer size to avoid intermediate allocations.
	bufCap := 4
	sizes := make([]int, len(reqs))
	for i, r := range reqs {
		sz := pb.Size(r)
		sizes[i] = sz
		bufCap += 4 + sz
	}

	buf := make([]byte, 4, bufCap)
	binary.LittleEndian.PutUint32(buf[0:4], uint32(len(reqs)))
	marshalOpts := pb.MarshalOptions{}
	for i, r := range reqs {
		var lenBuf [4]byte
		binary.LittleEndian.PutUint32(lenBuf[:], uint32(sizes[i]))
		buf = append(buf, lenBuf[:]...)
		var err error
		buf, err = marshalOpts.MarshalAppend(buf, r)
		if err != nil {
			return nil, false, err
		}
	}

	ubz := len(buf)
	stats.Add(numPrecompressedBytes, int64(ubz))

	if compress || m.ForceCompression {
		gzData, err := gzCompress(buf)
		if err != nil {
			return nil, false, err
		}
		if ubz > len(gzData) || m.ForceCompression {
			buf = gzData
			compress = true
			stats.Add(numCompressedRequests, 1)
			stats.Add(numCompressedBytes, int64(len(buf)))
		} else {
			compress = false
			stats.Add(numCompressionMisses, 1)
		}
	} else {
		stats.Add(numUncompressedRequests, 1)
		stats.Add(numUncompressedBytes, int64(len(buf)))
	}

	return buf, compress, nil
}

// UnmarshalExecuteBatch decodes a COMMAND_TYPE_EXECUTE_BATCH payload into its
// constituent ExecuteRequest messages in deterministic order.
func UnmarshalExecuteBatch(c *proto.Command) ([]*proto.ExecuteRequest, error) {
	b := c.SubCommand
	if c.Compressed {
		var err error
		b, err = gzUncompress(b)
		if err != nil {
			return nil, fmt.Errorf("unmarshal execute-batch uncompress: %w", err)
		}
	}
	if len(b) < 4 {
		return nil, fmt.Errorf("unmarshal execute-batch: truncated header (%d bytes)", len(b))
	}
	count := int(binary.LittleEndian.Uint32(b[0:4]))
	off := 4
	if count < 0 || len(b)-off < count*4 {
		return nil, fmt.Errorf("unmarshal execute-batch: invalid count %d for %d bytes", count, len(b))
	}

	reqs := make([]*proto.ExecuteRequest, count)
	for i := 0; i < count; i++ {
		if off+4 > len(b) {
			return nil, fmt.Errorf("unmarshal execute-batch: truncated length at item %d", i)
		}
		sz := int(binary.LittleEndian.Uint32(b[off : off+4]))
		off += 4
		if sz < 0 || off+sz > len(b) {
			return nil, fmt.Errorf("unmarshal execute-batch: truncated payload at item %d (need %d, have %d)", i, sz, len(b)-off)
		}
		er := &proto.ExecuteRequest{}
		if err := pb.Unmarshal(b[off:off+sz], er); err != nil {
			return nil, fmt.Errorf("unmarshal execute-batch item %d: %w", i, err)
		}
		reqs[i] = er
		off += sz
	}
	return reqs, nil
}
