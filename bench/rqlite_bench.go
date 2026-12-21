package main

import (
	"bytes"
	"encoding/json"
	"flag"
	"fmt"
	"io"
	"math"
	"math/rand"
	"net"
	"net/http"
	"os"
	"path/filepath"
	"slices"
	"strings"
	"sync"
	"sync/atomic"
	"time"
)

type rqliteResponse struct {
	Error   string `json:"error,omitempty"`
	Results []struct {
		Error        string          `json:"error,omitempty"`
		Columns      []string        `json:"columns,omitempty"`
		Types        []string        `json:"types,omitempty"`
		Values       [][]interface{} `json:"values,omitempty"`
		LastInsertID int64           `json:"last_insert_id,omitempty"`
		RowsAffected int64           `json:"rows_affected,omitempty"`
	} `json:"results,omitempty"`
}

type LatencyStats struct {
	Count int64   `json:"count"`
	MinMs float64 `json:"min_ms"`
	AvgMs float64 `json:"avg_ms"`
	P50Ms float64 `json:"p50_ms"`
	P90Ms float64 `json:"p90_ms"`
	P95Ms float64 `json:"p95_ms"`
	P99Ms float64 `json:"p99_ms"`
	P999Ms float64 `json:"p999_ms"`
	MaxMs float64 `json:"max_ms"`
}

type NodeVerifyResult struct {
	URL            string `json:"url"`
	RaftState      string `json:"raft_state"`
	NodeID         string `json:"node_id"`
	LastApplied    string `json:"last_applied"`
	CommitIndex    string `json:"commit_index"`
	AccountsCount  int64  `json:"accounts_count"`
	AccountsSum    int64  `json:"accounts_sum"`
	LedgerCount    int64  `json:"ledger_count"`
	LedgerDeltaSum int64  `json:"ledger_delta_sum"`
	LedgerMinID    int64  `json:"ledger_min_id"`
	LedgerMaxID    int64  `json:"ledger_max_id"`
	Error          string `json:"error,omitempty"`
}

type VerifyReport struct {
	Consistent bool               `json:"consistent"`
	WaitMs     int64              `json:"wait_ms"`
	Nodes      []NodeVerifyResult `json:"nodes"`
	Summary    string             `json:"summary"`
}

type BenchResult struct {
	Name                 string                  `json:"name"`
	Mode                 string                  `json:"mode"`
	URLs                 []string                `json:"urls"`
	Concurrency          int                     `json:"concurrency"`
	WarmupSeconds        float64                 `json:"warmup_seconds"`
	DurationSeconds      float64                 `json:"duration_seconds"`
	Timestamp            string                  `json:"timestamp"`
	TotalRequests        int64                   `json:"total_requests"`
	SuccessCount         int64                   `json:"success_count"`
	ErrorCount           int64                   `json:"error_count"`
	QPS                  float64                 `json:"qps"`
	EffectiveStmtsPerSec float64                 `json:"effective_stmts_per_sec"`
	Latency              LatencyStats            `json:"latency"`
	SubOps               map[string]LatencyStats `json:"sub_ops,omitempty"`
	PerSecondQPS         []int64                 `json:"per_second_qps"`
	ServedByCounts       map[string]int64        `json:"served_by_counts,omitempty"`
	ErrorSamples         []string                `json:"error_samples,omitempty"`
	Verification         *VerifyReport           `json:"verification,omitempty"`
}

type workerData struct {
	latencies     []int64
	subLatencies  map[string][]int64
	perSecond     []int64
	successCount  int64
	errorCount    int64
	servedBy      map[string]int64
	errorSamples  []string
}

func newTunedHTTPClient() *http.Client {
	tr := &http.Transport{
		Proxy: nil, // Never route localhost benchmark traffic through environment proxy
		DialContext: (&net.Dialer{
			Timeout:   5 * time.Second,
			KeepAlive: 30 * time.Second,
		}).DialContext,
		ForceAttemptHTTP2:     false,
		MaxIdleConns:          512,
		MaxIdleConnsPerHost:   512,
		MaxConnsPerHost:       0,
		IdleConnTimeout:       90 * time.Second,
		TLSHandshakeTimeout:   5 * time.Second,
		ExpectContinueTimeout: 1 * time.Second,
		DisableKeepAlives:     false,
		DisableCompression:    true, // Avoid unnecessary gzip overhead on small local OLTP payloads
	}
	return &http.Client{
		Transport: tr,
		Timeout:   30 * time.Second,
	}
}

func doJSONPost(client *http.Client, endpoint string, body []byte) (string, *rqliteResponse, error) {
	req, err := http.NewRequest(http.MethodPost, endpoint, bytes.NewReader(body))
	if err != nil {
		return "", nil, err
	}
	req.Header.Set("Content-Type", "application/json")
	req.Header.Set("Accept", "application/json")

	resp, err := client.Do(req)
	if err != nil {
		return "", nil, err
	}
	servedBy := resp.Header.Get("X-RQLITE-SERVED-BY")
	raw, readErr := io.ReadAll(resp.Body)
	resp.Body.Close()
	if readErr != nil {
		return servedBy, nil, readErr
	}
	if resp.StatusCode != http.StatusOK {
		msg := strings.TrimSpace(string(raw))
		if len(msg) > 200 {
			msg = msg[:200]
		}
		return servedBy, nil, fmt.Errorf("http %d: %s", resp.StatusCode, msg)
	}

	var parsed rqliteResponse
	if err := json.Unmarshal(raw, &parsed); err != nil {
		return servedBy, nil, fmt.Errorf("json decode error: %w (body=%q)", err, string(raw))
	}
	if parsed.Error != "" {
		return servedBy, &parsed, fmt.Errorf("rqlite error: %s", parsed.Error)
	}
	for i, res := range parsed.Results {
		if res.Error != "" {
			return servedBy, &parsed, fmt.Errorf("stmt[%d] error: %s", i, res.Error)
		}
	}
	return servedBy, &parsed, nil
}

func seedDataset(client *http.Client, targetURL string, numAccounts int) error {
	start := time.Now()
	base := strings.TrimRight(targetURL, "/")

	ddl := []string{
		"DROP TABLE IF EXISTS ledger_events",
		"DROP TABLE IF EXISTS accounts",
		`CREATE TABLE accounts (
			id INTEGER PRIMARY KEY,
			balance INTEGER NOT NULL,
			tier TEXT NOT NULL,
			updated_at INTEGER NOT NULL,
			metadata TEXT NOT NULL
		)`,
		"CREATE INDEX idx_accounts_tier ON accounts(tier)",
		`CREATE TABLE ledger_events (
			id INTEGER PRIMARY KEY AUTOINCREMENT,
			account_id INTEGER NOT NULL,
			delta INTEGER NOT NULL,
			event_type TEXT NOT NULL,
			created_at INTEGER NOT NULL,
			payload TEXT NOT NULL
		)`,
		"CREATE INDEX idx_ledger_account ON ledger_events(account_id)",
		"CREATE INDEX idx_ledger_created ON ledger_events(created_at)",
	}

	ddlBytes, err := json.Marshal(ddl)
	if err != nil {
		return err
	}
	if _, _, err := doJSONPost(client, base+"/db/execute?transaction", ddlBytes); err != nil {
		return fmt.Errorf("ddl failed: %w", err)
	}

	tiers := []string{"bronze", "silver", "gold", "platinum"}
	nowMs := time.Now().UnixMilli()
	batchSize := 500
	for offset := 1; offset <= numAccounts; offset += batchSize {
		end := offset + batchSize - 1
		if end > numAccounts {
			end = numAccounts
		}
		batch := make([][]interface{}, 0, end-offset+1)
		for id := offset; id <= end; id++ {
			tier := tiers[id%len(tiers)]
			balance := 10000 + (id%1000)*10
			meta := fmt.Sprintf(`{"acct":%06d,"region":"us-east-1","tier":"%-8s","kyc":"verified","limit":%d,"flags":["active","oltp"]}`,
				id, tier, 50000+(id%5)*10000)
			batch = append(batch, []interface{}{
				"INSERT INTO accounts (id, balance, tier, updated_at, metadata) VALUES (?, ?, ?, ?, ?)",
				id, balance, tier, nowMs, meta,
			})
		}
		payload, err := json.Marshal(batch)
		if err != nil {
			return err
		}
		if _, _, err := doJSONPost(client, base+"/db/execute?transaction", payload); err != nil {
			return fmt.Errorf("seed batch %d..%d failed: %w", offset, end, err)
		}
	}

	// Verify seeded row count
	checkBody := []byte(`["SELECT COUNT(*) FROM accounts"]`)
	_, resp, err := doJSONPost(client, base+"/db/query?level=linearizable", checkBody)
	if err != nil {
		return fmt.Errorf("seed verify failed: %w", err)
	}
	var count int64
	if len(resp.Results) > 0 && len(resp.Results[0].Values) > 0 && len(resp.Results[0].Values[0]) > 0 {
		if f, ok := resp.Results[0].Values[0][0].(float64); ok {
			count = int64(f)
		}
	}
	if count != int64(numAccounts) {
		return fmt.Errorf("seed count mismatch: expected %d, got %d", numAccounts, count)
	}

	fmt.Printf("[seed] seeded %d accounts + empty ledger_events in %s on %s\n", count, time.Since(start).Round(time.Millisecond), base)
	return nil
}

func toInt64(v interface{}) int64 {
	switch x := v.(type) {
	case float64:
		return int64(x)
	case int64:
		return x
	case json.Number:
		i, _ := x.Int64()
		return i
	default:
		return 0
	}
}

func toFloat64(v interface{}) float64 {
	switch x := v.(type) {
	case float64:
		return x
	case int64:
		return float64(x)
	case string:
		var f float64
		fmt.Sscanf(x, "%f", &f)
		return f
	default:
		return 0
	}
}

func fetchNodeStatus(client *http.Client, baseURL string) (nodeID, state, lastApplied, commitIdx string) {
	resp, err := client.Get(baseURL + "/status")
	if err != nil {
		return "", "error", "", ""
	}
	defer resp.Body.Close()
	raw, err := io.ReadAll(resp.Body)
	if err != nil {
		return "", "error", "", ""
	}
	var m map[string]interface{}
	if err := json.Unmarshal(raw, &m); err != nil {
		return "", "error", "", ""
	}
	if storeObj, ok := m["store"].(map[string]interface{}); ok {
		if id, ok := storeObj["node_id"].(string); ok {
			nodeID = id
		}
		if raftObj, ok := storeObj["raft"].(map[string]interface{}); ok {
			if st, ok := raftObj["state"].(string); ok {
				state = st
			}
			if la, ok := raftObj["applied_index"]; ok && la != nil {
				lastApplied = fmt.Sprintf("%.0f", toFloat64(la))
			} else if la, ok := raftObj["last_applied"]; ok && la != nil {
				lastApplied = fmt.Sprintf("%.0f", toFloat64(la))
			}
			if ci, ok := raftObj["commit_index"]; ok && ci != nil {
				commitIdx = fmt.Sprintf("%.0f", toFloat64(ci))
			}
		}
	}
	return nodeID, state, lastApplied, commitIdx
}

func queryNodeLocalState(client *http.Client, baseURL string) NodeVerifyResult {
	res := NodeVerifyResult{URL: baseURL}
	res.NodeID, res.RaftState, res.LastApplied, res.CommitIndex = fetchNodeStatus(client, baseURL)

	// Query local replica directly with level=none so followers check their own SQLite DB!
	qBody := []byte(`[
		"SELECT COUNT(*), COALESCE(SUM(balance), 0) FROM accounts",
		"SELECT COUNT(*), COALESCE(SUM(delta), 0), COALESCE(MIN(id), 0), COALESCE(MAX(id), 0) FROM ledger_events"
	]`)
	_, qr, err := doJSONPost(client, baseURL+"/db/query?level=none", qBody)
	if err != nil {
		res.Error = err.Error()
		return res
	}
	if len(qr.Results) >= 1 && len(qr.Results[0].Values) >= 1 && len(qr.Results[0].Values[0]) >= 2 {
		res.AccountsCount = toInt64(qr.Results[0].Values[0][0])
		res.AccountsSum = toInt64(qr.Results[0].Values[0][1])
	}
	if len(qr.Results) >= 2 && len(qr.Results[1].Values) >= 1 && len(qr.Results[1].Values[0]) >= 4 {
		res.LedgerCount = toInt64(qr.Results[1].Values[0][0])
		res.LedgerDeltaSum = toInt64(qr.Results[1].Values[0][1])
		res.LedgerMinID = toInt64(qr.Results[1].Values[0][2])
		res.LedgerMaxID = toInt64(qr.Results[1].Values[0][3])
	}
	return res
}

func verifyClusterConsistency(client *http.Client, urls []string, maxWait time.Duration) *VerifyReport {
	start := time.Now()
	deadline := start.Add(maxWait)
	var nodes []NodeVerifyResult
	consistent := false

	for {
		nodes = make([]NodeVerifyResult, len(urls))
		for i, u := range urls {
			nodes[i] = queryNodeLocalState(client, strings.TrimRight(u, "/"))
		}
		consistent = true
		if len(nodes) == 0 {
			consistent = false
		} else {
			ref := nodes[0]
			if ref.Error != "" {
				consistent = false
			}
			for i := 1; i < len(nodes); i++ {
				n := nodes[i]
				if n.Error != "" ||
					n.AccountsCount != ref.AccountsCount ||
					n.AccountsSum != ref.AccountsSum ||
					n.LedgerCount != ref.LedgerCount ||
					n.LedgerDeltaSum != ref.LedgerDeltaSum ||
					n.LedgerMinID != ref.LedgerMinID ||
					n.LedgerMaxID != ref.LedgerMaxID {
					consistent = false
					break
				}
			}
		}
		if consistent || time.Now().After(deadline) {
			break
		}
		time.Sleep(150 * time.Millisecond)
	}

	summary := "INCONSISTENT"
	if consistent && len(nodes) > 0 {
		summary = fmt.Sprintf("CONSISTENT across %d node(s): accounts=%d (sum=%d), ledger_events=%d (delta_sum=%d, max_id=%d)",
			len(nodes), nodes[0].AccountsCount, nodes[0].AccountsSum, nodes[0].LedgerCount, nodes[0].LedgerDeltaSum, nodes[0].LedgerMaxID)
	} else if len(nodes) > 0 {
		parts := make([]string, 0, len(nodes))
		for _, n := range nodes {
			if n.Error != "" {
				parts = append(parts, fmt.Sprintf("%s(err=%s)", n.URL, n.Error))
			} else {
				parts = append(parts, fmt.Sprintf("%s(acct=%d,ledger=%d,sum=%d)", n.URL, n.AccountsCount, n.LedgerCount, n.LedgerDeltaSum))
			}
		}
		summary = "MISMATCH: " + strings.Join(parts, " | ")
	}

	return &VerifyReport{
		Consistent: consistent,
		WaitMs:     time.Since(start).Milliseconds(),
		Nodes:      nodes,
		Summary:    summary,
	}
}

func computeLatencyStats(ns []int64) LatencyStats {
	n := len(ns)
	if n == 0 {
		return LatencyStats{}
	}
	slices.Sort(ns)
	var sum int64
	for _, v := range ns {
		sum += v
	}
	pct := func(p float64) float64 {
		idx := int(math.Ceil(p*float64(n))) - 1
		if idx < 0 {
			idx = 0
		}
		if idx >= n {
			idx = n - 1
		}
		return round3(float64(ns[idx]) / 1e6)
	}
	return LatencyStats{
		Count:  int64(n),
		MinMs:  round3(float64(ns[0]) / 1e6),
		AvgMs:  round3((float64(sum) / float64(n)) / 1e6),
		P50Ms:  pct(0.50),
		P90Ms:  pct(0.90),
		P95Ms:  pct(0.95),
		P99Ms:  pct(0.99),
		P999Ms: pct(0.999),
		MaxMs:  round3(float64(ns[n-1]) / 1e6),
	}
}

func round3(v float64) float64 {
	return math.Round(v*1000) / 1000
}

func buildWriteSinglePayload(workerID int, seq int64, rng *rand.Rand, numAccounts int) []byte {
	acctID := rng.Intn(numAccounts) + 1
	delta := (rng.Intn(200) - 100) * 5
	if delta == 0 {
		delta = 5
	}
	nowMs := time.Now().UnixMilli()
	// ~128B JSON payload
	jsonPayload := fmt.Sprintf(`{"src":"bench","region":"us-east-1","w":%02d,"seq":%08d,"trace":"%016x","tags":["oltp","raft"],"note":"rqlite-128b"}`,
		workerID, seq, rng.Uint64())
	req := [][]interface{}{
		{
			"INSERT INTO ledger_events (account_id, delta, event_type, created_at, payload) VALUES (?, ?, ?, ?, ?)",
			acctID, delta, "transfer", nowMs, jsonPayload,
		},
	}
	b, _ := json.Marshal(req)
	return b
}

func buildWriteBatch10Payload(workerID int, seq int64, rng *rand.Rand, numAccounts int) []byte {
	nowMs := time.Now().UnixMilli()
	req := make([][]interface{}, 10)
	for i := 0; i < 10; i++ {
		acctID := rng.Intn(numAccounts) + 1
		delta := (rng.Intn(200) - 100) * 5
		if delta == 0 {
			delta = 5
		}
		jsonPayload := fmt.Sprintf(`{"src":"bench","region":"us-east-1","w":%02d,"seq":%08d,"trace":"%016x","tags":["oltp","raft"],"note":"rqlite-128b"}`,
			workerID, seq*10+int64(i), rng.Uint64())
		req[i] = []interface{}{
			"INSERT INTO ledger_events (account_id, delta, event_type, created_at, payload) VALUES (?, ?, ?, ?, ?)",
			acctID, delta, "batch_tx", nowMs, jsonPayload,
		}
	}
	b, _ := json.Marshal(req)
	return b
}

func buildReadPayload(rng *rand.Rand, numAccounts int) []byte {
	acctID := rng.Intn(numAccounts) + 1
	req := [][]interface{}{
		{
			"SELECT id, balance, tier, updated_at, metadata FROM accounts WHERE id = ?",
			acctID,
		},
	}
	b, _ := json.Marshal(req)
	return b
}

func runBenchmark(client *http.Client, name, mode string, urls []string, concurrency int, warmup, duration time.Duration, numAccounts int) *BenchResult {
	secBuckets := int(math.Ceil(duration.Seconds()))
	if secBuckets < 1 {
		secBuckets = 1
	}

	var recording atomic.Int32
	var stopFlag atomic.Int32
	var measureStartNano atomic.Int64
	var measureEndNano atomic.Int64

	workers := make([]*workerData, concurrency)
	var wg sync.WaitGroup
	var readyWg sync.WaitGroup
	readyWg.Add(concurrency)

	for w := 0; w < concurrency; w++ {
		wd := &workerData{
			latencies: make([]int64, 0, 16384),
			perSecond: make([]int64, secBuckets),
			servedBy:  make(map[string]int64),
		}
		if mode == "mixed_oltp" {
			wd.subLatencies = map[string][]int64{
				"write_sync":        make([]int64, 0, 8192),
				"read_linearizable": make([]int64, 0, 8192),
				"read_weak":         make([]int64, 0, 4096),
			}
		}
		workers[w] = wd

		wg.Add(1)
		go func(workerID int, data *workerData) {
			defer wg.Done()
			rng := rand.New(rand.NewSource(time.Now().UnixNano() + int64(workerID)*1000003))
			var seq int64
			urlIdx := workerID % len(urls)
			readyWg.Done()

			for stopFlag.Load() == 0 {
				baseURL := urls[urlIdx]
				urlIdx = (urlIdx + 1) % len(urls)
				seq++

				var endpoint string
				var body []byte
				var subOp string

				switch mode {
				case "write_single":
					endpoint = baseURL + "/db/execute"
					body = buildWriteSinglePayload(workerID, seq, rng, numAccounts)
				case "write_batch10":
					endpoint = baseURL + "/db/execute?transaction"
					body = buildWriteBatch10Payload(workerID, seq, rng, numAccounts)
				case "read_weak":
					endpoint = baseURL + "/db/query?level=weak"
					body = buildReadPayload(rng, numAccounts)
				case "read_linearizable":
					endpoint = baseURL + "/db/query?level=linearizable"
					body = buildReadPayload(rng, numAccounts)
				case "read_strong":
					endpoint = baseURL + "/db/query?level=strong"
					body = buildReadPayload(rng, numAccounts)
				case "mixed_oltp":
					roll := rng.Intn(100)
					if roll < 30 {
						subOp = "write_sync"
						endpoint = baseURL + "/db/execute"
						body = buildWriteSinglePayload(workerID, seq, rng, numAccounts)
					} else if roll < 80 {
						subOp = "read_linearizable"
						endpoint = baseURL + "/db/query?level=linearizable"
						body = buildReadPayload(rng, numAccounts)
					} else {
						subOp = "read_weak"
						endpoint = baseURL + "/db/query?level=weak"
						body = buildReadPayload(rng, numAccounts)
					}
				default:
					panic("unsupported mode: " + mode)
				}

				reqStart := time.Now()
				servedBy, _, err := doJSONPost(client, endpoint, body)
				reqEnd := time.Now()

				if recording.Load() == 1 {
					endNs := reqEnd.UnixNano()
					mStart := measureStartNano.Load()
					mEnd := measureEndNano.Load()
					if endNs >= mStart && endNs < mEnd {
						if err != nil {
							data.errorCount++
							if len(data.errorSamples) < 5 {
								data.errorSamples = append(data.errorSamples, err.Error())
							}
						} else {
							latNs := reqEnd.Sub(reqStart).Nanoseconds()
							data.successCount++
							data.latencies = append(data.latencies, latNs)
							if subOp != "" {
								data.subLatencies[subOp] = append(data.subLatencies[subOp], latNs)
							}
							secIdx := int((endNs - mStart) / int64(time.Second))
							if secIdx >= 0 && secIdx < len(data.perSecond) {
								data.perSecond[secIdx]++
							}
							if servedBy != "" {
								data.servedBy[servedBy]++
							} else {
								data.servedBy["local("+baseURL+")"]++
							}
						}
					}
				}
			}
		}(w, wd)
	}

	readyWg.Wait()
	if warmup > 0 {
		time.Sleep(warmup)
	}

	mStart := time.Now()
	mEnd := mStart.Add(duration)
	measureStartNano.Store(mStart.UnixNano())
	measureEndNano.Store(mEnd.UnixNano())
	recording.Store(1)

	time.Sleep(duration)

	recording.Store(0)
	stopFlag.Store(1)
	wg.Wait()

	// Aggregate across all workers
	var totalSuccess, totalErrors int64
	totalLats := 0
	for _, wd := range workers {
		totalSuccess += wd.successCount
		totalErrors += wd.errorCount
		totalLats += len(wd.latencies)
	}

	allLatencies := make([]int64, 0, totalLats)
	perSecond := make([]int64, secBuckets)
	servedByAll := make(map[string]int64)
	errSet := make(map[string]struct{})
	errSamples := make([]string, 0, 10)

	var subAll map[string][]int64
	if mode == "mixed_oltp" {
		subAll = map[string][]int64{
			"write_sync":        make([]int64, 0),
			"read_linearizable": make([]int64, 0),
			"read_weak":         make([]int64, 0),
		}
	}

	for _, wd := range workers {
		allLatencies = append(allLatencies, wd.latencies...)
		for i, c := range wd.perSecond {
			perSecond[i] += c
		}
		for k, v := range wd.servedBy {
			servedByAll[k] += v
		}
		for _, es := range wd.errorSamples {
			if _, exists := errSet[es]; !exists && len(errSamples) < 10 {
				errSet[es] = struct{}{}
				errSamples = append(errSamples, es)
			}
		}
		if subAll != nil {
			for k, slice := range wd.subLatencies {
				subAll[k] = append(subAll[k], slice...)
			}
		}
	}

	durSec := duration.Seconds()
	qps := round3(float64(totalSuccess) / durSec)
	stmtsPerReq := 1.0
	if mode == "write_batch10" {
		stmtsPerReq = 10.0
	}

	var subStats map[string]LatencyStats
	if subAll != nil {
		subStats = make(map[string]LatencyStats, len(subAll))
		for k, slice := range subAll {
			subStats[k] = computeLatencyStats(slice)
		}
	}

	return &BenchResult{
		Name:                 name,
		Mode:                 mode,
		URLs:                 urls,
		Concurrency:          concurrency,
		WarmupSeconds:        warmup.Seconds(),
		DurationSeconds:      durSec,
		Timestamp:            time.Now().UTC().Format(time.RFC3339),
		TotalRequests:        totalSuccess + totalErrors,
		SuccessCount:         totalSuccess,
		ErrorCount:           totalErrors,
		QPS:                  qps,
		EffectiveStmtsPerSec: round3(qps * stmtsPerReq),
		Latency:              computeLatencyStats(allLatencies),
		SubOps:               subStats,
		PerSecondQPS:         perSecond,
		ServedByCounts:       servedByAll,
		ErrorSamples:         errSamples,
	}
}

func splitTrim(s string) []string {
	if strings.TrimSpace(s) == "" {
		return nil
	}
	parts := strings.Split(s, ",")
	out := make([]string, 0, len(parts))
	for _, p := range parts {
		p = strings.TrimRight(strings.TrimSpace(p), "/")
		if p != "" {
			out = append(out, p)
		}
	}
	return out
}

func writeJSONFile(path string, v interface{}) error {
	if err := os.MkdirAll(filepath.Dir(path), 0o755); err != nil {
		return err
	}
	b, err := json.MarshalIndent(v, "", "  ")
	if err != nil {
		return err
	}
	return os.WriteFile(path, b, 0o644)
}

func main() {
	urlsFlag := flag.String("urls", "http://127.0.0.1:4001", "Comma-separated target rqlite HTTP URLs")
	modeFlag := flag.String("mode", "write_single", "Mode: seed, write_single, write_batch10, read_weak, read_linearizable, read_strong, mixed_oltp, verify")
	concurrencyFlag := flag.Int("concurrency", 16, "Number of concurrent worker goroutines")
	warmupFlag := flag.Duration("warmup", 2*time.Second, "Warmup duration before recording metrics")
	durationFlag := flag.Duration("duration", 8*time.Second, "Steady-state measurement duration")
	rowsFlag := flag.Int("rows", 5000, "Number of accounts rows for seeding/key range")
	nameFlag := flag.String("name", "", "Benchmark scenario name")
	outFlag := flag.String("out", "", "Output JSON path")
	verifyURLsFlag := flag.String("verify-urls", "", "Comma-separated cluster node HTTP URLs for consistency verification")
	verifyWaitFlag := flag.Duration("verify-wait", 5*time.Second, "Max wait for Raft replication convergence during verification")
	flag.Parse()

	urls := splitTrim(*urlsFlag)
	verifyURLs := splitTrim(*verifyURLsFlag)
	client := newTunedHTTPClient()

	name := *nameFlag
	if name == "" {
		name = fmt.Sprintf("%s_c%d", *modeFlag, *concurrencyFlag)
	}

	switch *modeFlag {
	case "seed":
		if len(urls) == 0 {
			fmt.Fprintln(os.Stderr, "error: -urls required for seed")
			os.Exit(1)
		}
		if err := seedDataset(client, urls[0], *rowsFlag); err != nil {
			fmt.Fprintf(os.Stderr, "seed failed: %v\n", err)
			os.Exit(1)
		}
		if len(verifyURLs) > 0 {
			rep := verifyClusterConsistency(client, verifyURLs, *verifyWaitFlag)
			fmt.Printf("[verify] %s (waited %dms)\n", rep.Summary, rep.WaitMs)
			if !rep.Consistent {
				os.Exit(2)
			}
		}
		return

	case "verify":
		targets := verifyURLs
		if len(targets) == 0 {
			targets = urls
		}
		if len(targets) == 0 {
			fmt.Fprintln(os.Stderr, "error: -verify-urls or -urls required for verify")
			os.Exit(1)
		}
		rep := verifyClusterConsistency(client, targets, *verifyWaitFlag)
		fmt.Printf("[verify] %s (waited %dms)\n", rep.Summary, rep.WaitMs)
		if *outFlag != "" {
			if err := writeJSONFile(*outFlag, rep); err != nil {
				fmt.Fprintf(os.Stderr, "failed to write output json: %v\n", err)
				os.Exit(1)
			}
		}
		if !rep.Consistent {
			os.Exit(2)
		}
		return

	case "write_single", "write_batch10", "read_weak", "read_linearizable", "read_strong", "mixed_oltp":
		if len(urls) == 0 {
			fmt.Fprintln(os.Stderr, "error: -urls required")
			os.Exit(1)
		}
		res := runBenchmark(client, name, *modeFlag, urls, *concurrencyFlag, *warmupFlag, *durationFlag, *rowsFlag)
		if len(verifyURLs) > 0 {
			res.Verification = verifyClusterConsistency(client, verifyURLs, *verifyWaitFlag)
		}

		fmt.Printf("[%s] mode=%s c=%d ok=%d err=%d qps=%.2f (stmts/s=%.2f) avg=%.2fms p50=%.2fms p95=%.2fms p99=%.2fms p99.9=%.2fms max=%.2fms\n",
			res.Name, res.Mode, res.Concurrency, res.SuccessCount, res.ErrorCount,
			res.QPS, res.EffectiveStmtsPerSec,
			res.Latency.AvgMs, res.Latency.P50Ms, res.Latency.P95Ms, res.Latency.P99Ms, res.Latency.P999Ms, res.Latency.MaxMs)
		if res.SubOps != nil {
			for op, st := range res.SubOps {
				fmt.Printf("   sub[%s]: count=%d avg=%.2fms p50=%.2fms p95=%.2fms p99=%.2fms\n",
					op, st.Count, st.AvgMs, st.P50Ms, st.P95Ms, st.P99Ms)
			}
		}
		if len(res.ErrorSamples) > 0 {
			fmt.Printf("   errors: %v\n", res.ErrorSamples)
		}
		if res.Verification != nil {
			fmt.Printf("   verify: %s (waited %dms)\n", res.Verification.Summary, res.Verification.WaitMs)
		}

		if *outFlag != "" {
			if err := writeJSONFile(*outFlag, res); err != nil {
				fmt.Fprintf(os.Stderr, "failed to write output json: %v\n", err)
				os.Exit(1)
			}
		}
		if res.Verification != nil && !res.Verification.Consistent {
			os.Exit(2)
		}
		if res.SuccessCount == 0 {
			os.Exit(3)
		}

	default:
		fmt.Fprintf(os.Stderr, "unknown mode: %s\n", *modeFlag)
		os.Exit(1)
	}
}
