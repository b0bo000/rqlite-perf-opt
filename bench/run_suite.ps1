param(
    [string]$Binary = "C:\Users\10443\.gemini\antigravity\scratch\rqlite-perf-opt\bin\rqlited-baseline.exe",
    [string]$OutputJson = "C:\Users\10443\.gemini\antigravity\scratch\rqlite-perf-opt\results\baseline_bench.json",
    [string]$Tag = "baseline",
    [string]$BenchBin = "C:\Users\10443\.gemini\antigravity\scratch\rqlite-perf-opt\bin\rqlite-bench.exe",
    [string]$Warmup = "2s",
    [string]$Duration = "8s",
    [int]$SeedRows = 5000,
    [int]$BasePort = 14001
)

$ErrorActionPreference = "Stop"

# Ensure localhost HTTP calls never route through environment proxies
$env:HTTP_PROXY = ""
$env:HTTPS_PROXY = ""
$env:ALL_PROXY = ""
$env:http_proxy = ""
$env:https_proxy = ""
$env:all_proxy = ""
$env:NO_PROXY = "127.0.0.1,localhost"

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$RootDir = Split-Path -Parent $ScriptDir
$DataRoot = Join-Path $ScriptDir "data_run"
$LogRoot = Join-Path $DataRoot "logs"
$ScenarioOutDir = Join-Path $DataRoot "scenario_results"

if (-not (Test-Path $Binary)) {
    throw "rqlited binary not found: $Binary"
}
if (-not (Test-Path $BenchBin)) {
    throw "rqlite-bench binary not found: $BenchBin"
}

$BinaryFull = (Resolve-Path $Binary).Path
$BenchFull = (Resolve-Path $BenchBin).Path

function Stop-AllRqlited {
    $procs = Get-Process -ErrorAction SilentlyContinue | Where-Object { $_.ProcessName -like "rqlited*" }
    if ($procs) {
        Write-Host "[cleanup] Stopping $($procs.Count) rqlited process(es): $($procs.Id -join ', ')"
        $procs | Stop-Process -Force -ErrorAction SilentlyContinue
        Start-Sleep -Milliseconds 800
    }
    $remaining = Get-Process -ErrorAction SilentlyContinue | Where-Object { $_.ProcessName -like "rqlited*" }
    if ($remaining) {
        $remaining | Stop-Process -Force -ErrorAction SilentlyContinue
        Start-Sleep -Milliseconds 800
    }
}

function Remove-DirWithRetry {
    param([string]$Path)
    if (-not (Test-Path $Path)) { return }
    for ($i = 0; $i -lt 10; $i++) {
        try {
            Remove-Item -LiteralPath $Path -Recurse -Force -ErrorAction Stop
            return
        } catch {
            Start-Sleep -Milliseconds 300
        }
    }
    throw "Failed to remove directory after retries: $Path"
}

function Get-NodeStatus {
    param([string]$Url)
    try {
        return Invoke-RestMethod -Uri "$Url/status" -Method Get -TimeoutSec 3 -ErrorAction Stop
    } catch {
        return $null
    }
}

function Test-NodeReadyz {
    param([string]$Url)
    try {
        $resp = Invoke-WebRequest -Uri "$Url/readyz" -Method Get -TimeoutSec 3 -UseBasicParsing -ErrorAction Stop
        return ($resp.StatusCode -eq 200)
    } catch {
        return $false
    }
}

function Wait-SingleNodeReady {
    param([string]$Url, [int]$TimeoutSec = 30)
    $deadline = (Get-Date).AddSeconds($TimeoutSec)
    while ((Get-Date) -lt $deadline) {
        if (Test-NodeReadyz -Url $Url) {
            $st = Get-NodeStatus -Url $Url
            if ($st -and $st.store -and $st.store.raft -and $st.store.raft.state -eq "Leader") {
                Write-Host "[cluster] Single node ready & Leader at $Url (node_id=$($st.store.node_id))"
                return $st
            }
        }
        Start-Sleep -Milliseconds 300
    }
    throw "Timed out waiting for single node at $Url to become ready Leader"
}

function Wait-ThreeNodeClusterReady {
    param([string[]]$Urls, [int]$TimeoutSec = 45)
    $deadline = (Get-Date).AddSeconds($TimeoutSec)
    while ((Get-Date) -lt $deadline) {
        $leaderUrl = $null
        $followerUrls = New-Object System.Collections.Generic.List[string]
        $allReady = $true
        $statuses = @{}

        foreach ($u in $Urls) {
            if (-not (Test-NodeReadyz -Url $u)) {
                $allReady = $false
                break
            }
            $st = Get-NodeStatus -Url $u
            if (-not $st -or -not $st.store -or -not $st.store.raft) {
                $allReady = $false
                break
            }
            $statuses[$u] = $st
            $state = $st.store.raft.state
            if ($state -eq "Leader") {
                $leaderUrl = $u
            } elseif ($state -eq "Follower") {
                $followerUrls.Add($u) | Out-Null
            } else {
                $allReady = $false
                break
            }
            if (-not $st.store.nodes -or $st.store.nodes.Count -lt 3) {
                $allReady = $false
                break
            }
        }

        if ($allReady -and $leaderUrl -and $followerUrls.Count -eq 2) {
            Write-Host "[cluster] 3-node Raft cluster ready! Leader=$leaderUrl, Followers=$($followerUrls -join ', ')"
            return @{
                LeaderUrl    = $leaderUrl
                FollowerUrls = @($followerUrls.ToArray())
                Statuses     = $statuses
            }
        }
        Start-Sleep -Milliseconds 400
    }
    throw "Timed out waiting for 3-node Raft cluster to elect leader and reach 3 ready nodes"
}

function Start-RqlitedNode {
    param(
        [string]$Phase,
        [string]$NodeId,
        [string]$HttpAddr,
        [string]$RaftAddr,
        [string]$DataDir,
        [string]$JoinAddrs = "",
        [int]$BootstrapExpect = 0
    )
    New-Item -ItemType Directory -Force -Path $DataDir | Out-Null
    New-Item -ItemType Directory -Force -Path $LogRoot | Out-Null

    $argsList = New-Object System.Collections.Generic.List[string]
    $argsList.Add("-node-id")
    $argsList.Add($NodeId)
    $argsList.Add("-http-addr")
    $argsList.Add($HttpAddr)
    $argsList.Add("-raft-addr")
    $argsList.Add($RaftAddr)
    if ($BootstrapExpect -gt 0) {
        $argsList.Add("-bootstrap-expect")
        $argsList.Add($BootstrapExpect.ToString())
    }
    if ($JoinAddrs -ne "") {
        $argsList.Add("-join")
        $argsList.Add($JoinAddrs)
    }
    $argsList.Add($DataDir)

    $outLog = Join-Path $LogRoot "${Phase}_${NodeId}.out.log"
    $errLog = Join-Path $LogRoot "${Phase}_${NodeId}.err.log"

    $proc = Start-Process -FilePath $BinaryFull -ArgumentList $argsList.ToArray() -NoNewWindow -PassThru `
        -RedirectStandardOutput $outLog -RedirectStandardError $errLog
    Write-Host "[launch] Started $NodeId (PID=$($proc.Id)) http=$HttpAddr raft=$RaftAddr"
    return $proc
}

function Invoke-BenchScenario {
    param(
        [string]$Name,
        [string]$Mode,
        [string]$Urls,
        [int]$Concurrency,
        [string]$VerifyUrls = ""
    )
    $outFile = Join-Path $ScenarioOutDir "$Name.json"
    $benchArgs = @(
        "-name", $Name,
        "-mode", $Mode,
        "-urls", $Urls,
        "-concurrency", $Concurrency.ToString(),
        "-warmup", $Warmup,
        "-duration", $Duration,
        "-rows", $SeedRows.ToString(),
        "-out", $outFile
    )
    if ($VerifyUrls -ne "") {
        $benchArgs += @("-verify-urls", $VerifyUrls)
    }
    $prevEAP = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    & $BenchFull @benchArgs | Out-Host
    $code = $LASTEXITCODE
    $ErrorActionPreference = $prevEAP
    if ($code -ne 0) {
        throw "Benchmark scenario '$Name' failed with exit code $code"
    }
    $parsed = Get-Content -Raw -Path $outFile | ConvertFrom-Json
    return $parsed
}

function Get-CompactNodeMetrics {
    param([string[]]$Urls)
    $snap = @{}
    foreach ($u in $Urls) {
        $st = Get-NodeStatus -Url $u
        $ev = $null
        try {
            $ev = Invoke-RestMethod -Uri "$u/debug/vars" -Method Get -TimeoutSec 3 -ErrorAction Stop
        } catch {
            $ev = $null
        }
        if ($st) {
            $entry = @{
                node_id = $st.store.node_id
                raft    = $st.store.raft
                sqlite3 = $st.store.sqlite3
                http    = $st.http
            }
            if ($ev -and $ev.store) {
                $entry["expvar_store"] = $ev.store
            }
            $snap[$u] = $entry
        }
    }
    return $snap
}

# Capture binary version & machine metadata
$prevEAP = $ErrorActionPreference
$ErrorActionPreference = "Continue"
$rqlitedVersion = ((& $BinaryFull -version 2>&1) | ForEach-Object { $_.ToString() }) -join " "
$ErrorActionPreference = $prevEAP
$cpuInfo = Get-CimInstance Win32_Processor | Select-Object -First 1
$osInfo = Get-CimInstance Win32_OperatingSystem | Select-Object -First 1
$envInfo = @{
    cpu_name           = $cpuInfo.Name.Trim()
    physical_cores     = $cpuInfo.NumberOfCores
    logical_processors = $cpuInfo.NumberOfLogicalProcessors
    total_ram_gb       = [math]::Round($osInfo.TotalVisibleMemorySize / 1MB, 2)
    os_caption         = $osInfo.Caption.Trim()
    os_version         = $osInfo.Version
}

Write-Host "================================================================="
Write-Host "rqlite Distributed Performance Benchmark Suite"
Write-Host "Tag:      $Tag"
Write-Host "Binary:   $BinaryFull"
Write-Host "Version:  $rqlitedVersion"
Write-Host "CPU:      $($envInfo.cpu_name) ($($envInfo.physical_cores)C/$($envInfo.logical_processors)T)"
Write-Host "Warmup:   $Warmup | Duration: $Duration | SeedRows: $SeedRows"
Write-Host "================================================================="

$allScenarios = New-Object System.Collections.Generic.List[object]
$clusterTopology = @{}
$finalVerify = $null
$statusSnapshot = @{}
$suiteStart = Get-Date

try {
    # Clean up any stray processes and old data_run
    Stop-AllRqlited
    Remove-DirWithRetry -Path $DataRoot
    New-Item -ItemType Directory -Force -Path $DataRoot, $LogRoot, $ScenarioOutDir | Out-Null

    # =========================================================================
    # PHASE 1: 1-NODE SINGLE-NODE BASELINE
    # =========================================================================
    $p1Http = $BasePort
    $p1Raft = $BasePort + 1
    $p2Http = $BasePort + 2
    $p2Raft = $BasePort + 3
    $p3Http = $BasePort + 4
    $p3Raft = $BasePort + 5

    Write-Host "`n--- PHASE 1: 1-Node Single-Node Cluster ---"
    $singleDir = Join-Path $DataRoot "single\node1"
    $p1 = Start-RqlitedNode -Phase "1node" -NodeId "node1" -HttpAddr "127.0.0.1:$p1Http" -RaftAddr "127.0.0.1:$p1Raft" -DataDir $singleDir
    $singleUrl = "http://127.0.0.1:$p1Http"
    Wait-SingleNodeReady -Url $singleUrl | Out-Null

    # Seed dataset on 1-node
    $prevEAP = $ErrorActionPreference; $ErrorActionPreference = "Continue"
    & $BenchFull -mode seed -urls $singleUrl -rows $SeedRows -verify-urls $singleUrl
    $code = $LASTEXITCODE; $ErrorActionPreference = $prevEAP
    if ($code -ne 0) { throw "1-node seed failed with exit code $code" }

    $allScenarios.Add((Invoke-BenchScenario -Name "1node_write_c1" -Mode "write_single" -Urls $singleUrl -Concurrency 1)) | Out-Null
    $allScenarios.Add((Invoke-BenchScenario -Name "1node_write_c16" -Mode "write_single" -Urls $singleUrl -Concurrency 16)) | Out-Null
    $allScenarios.Add((Invoke-BenchScenario -Name "1node_write_c32" -Mode "write_single" -Urls $singleUrl -Concurrency 32 -VerifyUrls $singleUrl)) | Out-Null
    $allScenarios.Add((Invoke-BenchScenario -Name "1node_read_linearizable_c32" -Mode "read_linearizable" -Urls $singleUrl -Concurrency 32)) | Out-Null

    $statusSnapshot["single_node"] = Get-CompactNodeMetrics -Urls @($singleUrl)

    # Stop 1-node cleanly before starting 3-node cluster
    Stop-AllRqlited

    # =========================================================================
    # PHASE 2: 3-NODE DISTRIBUTED RAFT CLUSTER
    # =========================================================================
    Write-Host "`n--- PHASE 2: 3-Node Distributed Raft Cluster ---"
    $joinList = "127.0.0.1:${p1Raft},127.0.0.1:${p2Raft},127.0.0.1:${p3Raft}"
    $n1 = Start-RqlitedNode -Phase "3node" -NodeId "node1" -HttpAddr "127.0.0.1:$p1Http" -RaftAddr "127.0.0.1:$p1Raft" `
        -DataDir (Join-Path $DataRoot "cluster\node1") -JoinAddrs $joinList -BootstrapExpect 3
    $n2 = Start-RqlitedNode -Phase "3node" -NodeId "node2" -HttpAddr "127.0.0.1:$p2Http" -RaftAddr "127.0.0.1:$p2Raft" `
        -DataDir (Join-Path $DataRoot "cluster\node2") -JoinAddrs $joinList -BootstrapExpect 3
    $n3 = Start-RqlitedNode -Phase "3node" -NodeId "node3" -HttpAddr "127.0.0.1:$p3Http" -RaftAddr "127.0.0.1:$p3Raft" `
        -DataDir (Join-Path $DataRoot "cluster\node3") -JoinAddrs $joinList -BootstrapExpect 3

    $clusterUrls = @("http://127.0.0.1:$p1Http", "http://127.0.0.1:$p2Http", "http://127.0.0.1:$p3Http")
    $allClusterUrlsCsv = $clusterUrls -join ","
    $topo = Wait-ThreeNodeClusterReady -Urls $clusterUrls
    $leaderUrl = $topo.LeaderUrl
    $followerUrlsCsv = $topo.FollowerUrls -join ","
    $clusterTopology = @{
        all_urls      = $clusterUrls
        leader_url    = $leaderUrl
        follower_urls = $topo.FollowerUrls
    }

    # Seed dataset on 3-node cluster via leader and verify replication to all 3 nodes
    $prevEAP = $ErrorActionPreference; $ErrorActionPreference = "Continue"
    & $BenchFull -mode seed -urls $leaderUrl -rows $SeedRows -verify-urls $allClusterUrlsCsv
    $code = $LASTEXITCODE; $ErrorActionPreference = $prevEAP
    if ($code -ne 0) { throw "3-node seed failed with exit code $code" }

    # Distributed synchronous writes to Leader
    $allScenarios.Add((Invoke-BenchScenario -Name "3node_write_c1" -Mode "write_single" -Urls $leaderUrl -Concurrency 1)) | Out-Null
    $allScenarios.Add((Invoke-BenchScenario -Name "3node_write_c8" -Mode "write_single" -Urls $leaderUrl -Concurrency 8)) | Out-Null
    $allScenarios.Add((Invoke-BenchScenario -Name "3node_write_c16" -Mode "write_single" -Urls $leaderUrl -Concurrency 16)) | Out-Null
    $allScenarios.Add((Invoke-BenchScenario -Name "3node_write_c32" -Mode "write_single" -Urls $leaderUrl -Concurrency 32)) | Out-Null
    $allScenarios.Add((Invoke-BenchScenario -Name "3node_write_c64" -Mode "write_single" -Urls $leaderUrl -Concurrency 64 -VerifyUrls $allClusterUrlsCsv)) | Out-Null

    # Batched distributed transactional writes (10 stmts/tx) to Leader
    $allScenarios.Add((Invoke-BenchScenario -Name "3node_write_batch10_c16" -Mode "write_batch10" -Urls $leaderUrl -Concurrency 16 -VerifyUrls $allClusterUrlsCsv)) | Out-Null

    # Follower-forwarded writes (sent directly to the 2 Follower nodes -> forwarded to Leader)
    $allScenarios.Add((Invoke-BenchScenario -Name "3node_follower_write_c32" -Mode "write_single" -Urls $followerUrlsCsv -Concurrency 32 -VerifyUrls $allClusterUrlsCsv)) | Out-Null

    # Weak reads on Leader
    $allScenarios.Add((Invoke-BenchScenario -Name "3node_read_weak_c32" -Mode "read_weak" -Urls $leaderUrl -Concurrency 32)) | Out-Null

    # Linearizable reads via Raft quorum ReadIndex/VerifyLeader
    $allScenarios.Add((Invoke-BenchScenario -Name "3node_read_linearizable_c1" -Mode "read_linearizable" -Urls $leaderUrl -Concurrency 1)) | Out-Null
    $allScenarios.Add((Invoke-BenchScenario -Name "3node_read_linearizable_c8" -Mode "read_linearizable" -Urls $leaderUrl -Concurrency 8)) | Out-Null
    $allScenarios.Add((Invoke-BenchScenario -Name "3node_read_linearizable_c32" -Mode "read_linearizable" -Urls $leaderUrl -Concurrency 32)) | Out-Null
    $allScenarios.Add((Invoke-BenchScenario -Name "3node_read_linearizable_c64" -Mode "read_linearizable" -Urls $leaderUrl -Concurrency 64)) | Out-Null

    # Strong reads via Raft log
    $allScenarios.Add((Invoke-BenchScenario -Name "3node_read_strong_c32" -Mode "read_strong" -Urls $leaderUrl -Concurrency 32)) | Out-Null

    # Mixed OLTP workload (30% sync write, 50% linearizable read, 20% weak read)
    $allScenarios.Add((Invoke-BenchScenario -Name "3node_mixed_oltp_c32" -Mode "mixed_oltp" -Urls $leaderUrl -Concurrency 32 -VerifyUrls $allClusterUrlsCsv)) | Out-Null

    # Final cross-node consistency verification
    Write-Host "`n--- Final Cross-Node Consistency Verification ---"
    $finalVerifyPath = Join-Path $ScenarioOutDir "final_verify.json"
    $prevEAP = $ErrorActionPreference; $ErrorActionPreference = "Continue"
    & $BenchFull -mode verify -verify-urls $allClusterUrlsCsv -verify-wait 10s -out $finalVerifyPath
    $code = $LASTEXITCODE; $ErrorActionPreference = $prevEAP
    if ($code -ne 0) { throw "Final cross-node consistency check FAILED!" }
    $finalVerify = Get-Content -Raw -Path $finalVerifyPath | ConvertFrom-Json

    # Snapshot final Raft/SQLite/HTTP server metrics from all 3 nodes
    $statusSnapshot["three_node"] = Get-CompactNodeMetrics -Urls $clusterUrls

    # Build unified report JSON
    $suiteElapsedSec = [math]::Round(((Get-Date) - $suiteStart).TotalSeconds, 2)
    $report = [ordered]@{
        tag                        = $Tag
        binary                     = $BinaryFull
        version                    = $rqlitedVersion
        timestamp_utc              = (Get-Date).ToUniversalTime().ToString("o")
        suite_elapsed_seconds      = $suiteElapsedSec
        benchmark_config           = [ordered]@{
            warmup                 = $Warmup
            duration               = $Duration
            seed_rows              = $SeedRows
            rqlited_defaults_note  = "rqlite v10.10.2 authentic defaults: on-disk BoltDB Raft log (fsync enabled), on-disk SQLite WAL (SYNCHRONOUS=off), raft-snap=8192, raft-snap-wal-size=4194304, raft-snap-int=5s, raft-commit-timeout=50ms, raft-heartbeat-timeout=1s, db-max-ro-conns=256"
            single_node_flags      = "-node-id node1 -http-addr 127.0.0.1:$p1Http -raft-addr 127.0.0.1:$p1Raft <dataDir>"
            three_node_flags       = "-node-id node{1,2,3} -http-addr 127.0.0.1:{$p1Http,$p2Http,$p3Http} -raft-addr 127.0.0.1:{$p1Raft,$p2Raft,$p3Raft} -bootstrap-expect 3 -join $joinList <dataDir>"
        }
        environment                = $envInfo
        cluster_topology           = $clusterTopology
        scenarios                  = @($allScenarios.ToArray())
        final_cluster_verification = $finalVerify
        status_snapshot            = $statusSnapshot
    }

    $outDir = Split-Path -Parent $OutputJson
    if ($outDir -and -not (Test-Path $outDir)) {
        New-Item -ItemType Directory -Force -Path $outDir | Out-Null
    }
    $report | ConvertTo-Json -Depth 10 | Set-Content -Path $OutputJson -Encoding UTF8
    Write-Host "`n[saved] Unified JSON results written to: $OutputJson"

    # Also emit companion CSV
    $csvPath = [System.IO.Path]::ChangeExtension($OutputJson, ".csv")
    $csvRows = foreach ($s in $allScenarios) {
        [PSCustomObject]@{
            tag                   = $Tag
            scenario              = $s.name
            mode                  = $s.mode
            concurrency           = $s.concurrency
            success               = $s.success_count
            errors                = $s.error_count
            qps                   = $s.qps
            effective_stmts_s     = $s.effective_stmts_per_sec
            avg_ms                = $s.latency.avg_ms
            min_ms                = $s.latency.min_ms
            p50_ms                = $s.latency.p50_ms
            p90_ms                = $s.latency.p90_ms
            p95_ms                = $s.latency.p95_ms
            p99_ms                = $s.latency.p99_ms
            p999_ms               = $s.latency.p999_ms
            max_ms                = $s.latency.max_ms
        }
    }
    $csvRows | Export-Csv -Path $csvPath -NoTypeInformation -Encoding UTF8
    Write-Host "[saved] Companion CSV written to: $csvPath"

    # Print summary table
    Write-Host "`n================ SUMMARY TABLE ($Tag) ================"
    Write-Host ("{0,-28} {1,4} {2,10} {3,10} {4,8} {5,8} {6,8} {7,8} {8,8} {9,5}" -f "Scenario", "C", "QPS", "Stmts/s", "Avg(ms)", "P50(ms)", "P95(ms)", "P99(ms)", "P99.9", "Err")
    Write-Host ("-" * 108)
    foreach ($s in $allScenarios) {
        Write-Host ("{0,-28} {1,4} {2,10:N2} {3,10:N2} {4,8:N2} {5,8:N2} {6,8:N2} {7,8:N2} {8,8:N2} {9,5}" -f `
            $s.name, $s.concurrency, $s.qps, $s.effective_stmts_per_sec, `
            $s.latency.avg_ms, $s.latency.p50_ms, $s.latency.p95_ms, $s.latency.p99_ms, $s.latency.p999_ms, $s.error_count)
    }
    Write-Host ("-" * 108)
    Write-Host "Final consistency: $($finalVerify.summary)"
    Write-Host "Total suite elapsed: ${suiteElapsedSec}s"
}
finally {
    Write-Host "`n[cleanup] Shutting down all rqlited processes..."
    Stop-AllRqlited
    $strays = Get-Process -ErrorAction SilentlyContinue | Where-Object { $_.ProcessName -like "rqlited*" }
    if ($strays) {
        Write-Warning "Stray rqlited processes still present: $($strays.Id -join ', ')"
    } else {
        Write-Host "[cleanup] Verified 0 rqlited processes running."
    }
}
