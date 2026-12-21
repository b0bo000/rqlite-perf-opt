param(
    [string]$Binary = "C:\Users\10443\.gemini\antigravity\scratch\rqlite-perf-opt\bin\rqlited-opt-full.exe",
    [string]$BenchBin = "C:\Users\10443\.gemini\antigravity\scratch\rqlite-perf-opt\bin\rqlite-bench.exe",
    [string]$OutputJson = "C:\Users\10443\.gemini\antigravity\scratch\rqlite-perf-opt\results\failover_verification.json",
    [int]$BasePort = 14001,
    [int]$SeedRows = 5000
)

$ErrorActionPreference = "Stop"

# Clear proxy env vars so localhost traffic never hits proxy
$env:HTTP_PROXY = ""
$env:HTTPS_PROXY = ""
$env:ALL_PROXY = ""
$env:http_proxy = ""
$env:https_proxy = ""
$env:all_proxy = ""
$env:NO_PROXY = "127.0.0.1,localhost"

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$DataRoot = Join-Path $ScriptDir "data_run\failover"
$LogRoot = Join-Path $DataRoot "logs"
$OutTmpDir = Join-Path $DataRoot "results"

$BinaryFull = (Resolve-Path $Binary).Path
$BenchFull = (Resolve-Path $BenchBin).Path

function Stop-AllRqlited {
    $procs = Get-Process -ErrorAction SilentlyContinue | Where-Object { $_.ProcessName -like "rqlited*" }
    if ($procs) {
        Write-Host "[cleanup] Stopping $($procs.Count) rqlited process(es): $($procs.Id -join ', ')"
        $procs | Stop-Process -Force -ErrorAction SilentlyContinue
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
    throw "Failed to remove directory: $Path"
}

function Get-NodeStatus {
    param([string]$Url)
    try { return Invoke-RestMethod -Uri "$Url/status" -Method Get -TimeoutSec 2 -ErrorAction Stop } catch { return $null }
}

function Get-NodeExpvars {
    param([string]$Url)
    try { return Invoke-RestMethod -Uri "$Url/debug/vars" -Method Get -TimeoutSec 2 -ErrorAction Stop } catch { return $null }
}

function Test-NodeReadyz {
    param([string]$Url)
    try {
        $resp = Invoke-WebRequest -Uri "$Url/readyz" -Method Get -TimeoutSec 2 -UseBasicParsing -ErrorAction Stop
        return ($resp.StatusCode -eq 200)
    } catch { return $false }
}

function Query-LinearizableChecksum {
    param([string]$Url)
    $body = '["SELECT COUNT(*), COALESCE(SUM(balance), 0) FROM accounts","SELECT COUNT(*), COALESCE(SUM(delta), 0), COALESCE(MIN(id), 0), COALESCE(MAX(id), 0) FROM ledger_events"]'
    $resp = Invoke-RestMethod -Uri "$Url/db/query?level=linearizable" -Method Post -ContentType "application/json" -Body $body -TimeoutSec 10 -ErrorAction Stop
    $st = Get-NodeStatus -Url $Url
    return [ordered]@{
        url              = $Url
        node_id          = $st.store.node_id
        raft_state       = $st.store.raft.state
        term             = [int64]$st.store.raft.term
        commit_index     = [int64]$st.store.raft.commit_index
        applied_index    = [int64]$st.store.raft.applied_index
        accounts_count   = [int64]$resp.results[0].values[0][0]
        accounts_sum     = [int64]$resp.results[0].values[0][1]
        ledger_count     = [int64]$resp.results[1].values[0][0]
        ledger_delta_sum = [int64]$resp.results[1].values[0][1]
        ledger_min_id    = [int64]$resp.results[1].values[0][2]
        ledger_max_id    = [int64]$resp.results[1].values[0][3]
    }
}

function Start-ClusterNode {
    param(
        [hashtable]$NodeDef,
        [string]$JoinList,
        [int]$BootstrapExpect,
        [string]$Suffix = "init"
    )
    New-Item -ItemType Directory -Force -Path $NodeDef.DataDir, $LogRoot | Out-Null
    $argsList = New-Object System.Collections.Generic.List[string]
    $argsList.Add("-node-id"); $argsList.Add($NodeDef.NodeId)
    $argsList.Add("-http-addr"); $argsList.Add($NodeDef.HttpAddr)
    $argsList.Add("-raft-addr"); $argsList.Add($NodeDef.RaftAddr)
    if ($BootstrapExpect -gt 0) {
        $argsList.Add("-bootstrap-expect"); $argsList.Add($BootstrapExpect.ToString())
    }
    if ($JoinList -ne "") {
        $argsList.Add("-join"); $argsList.Add($JoinList)
    }
    $argsList.Add($NodeDef.DataDir)

    $outLog = Join-Path $LogRoot "$($NodeDef.NodeId)_${Suffix}.out.log"
    $errLog = Join-Path $LogRoot "$($NodeDef.NodeId)_${Suffix}.err.log"
    $proc = Start-Process -FilePath $BinaryFull -ArgumentList $argsList.ToArray() -NoNewWindow -PassThru `
        -RedirectStandardOutput $outLog -RedirectStandardError $errLog
    Write-Host "[launch] Started $($NodeDef.NodeId) (PID=$($proc.Id)) http=$($NodeDef.HttpAddr) raft=$($NodeDef.RaftAddr) [$Suffix]"
    return $proc
}

function Wait-ClusterNodes {
    param([string[]]$Urls, [int]$ExpectedNodes, [int]$TimeoutSec = 45)
    $deadline = (Get-Date).AddSeconds($TimeoutSec)
    while ((Get-Date) -lt $deadline) {
        $leader = $null
        $followers = New-Object System.Collections.Generic.List[string]
        $ok = $true
        foreach ($u in $Urls) {
            if (-not (Test-NodeReadyz -Url $u)) { $ok = $false; break }
            $st = Get-NodeStatus -Url $u
            if (-not $st -or -not $st.store -or -not $st.store.raft) { $ok = $false; break }
            if ($st.store.raft.state -eq "Leader") { $leader = $u }
            elseif ($st.store.raft.state -eq "Follower") { $followers.Add($u) | Out-Null }
            else { $ok = $false; break }
        }
        if ($ok -and $leader -and ($followers.Count + 1) -eq $ExpectedNodes) {
            return @{ LeaderUrl = $leader; FollowerUrls = @($followers.ToArray()) }
        }
        Start-Sleep -Milliseconds 250
    }
    throw "Timed out waiting for $ExpectedNodes ready nodes with elected Leader"
}

function Extract-CoalesceExpvars {
    param([string]$Url)
    $ev = Get-NodeExpvars -Url $Url
    if (-not $ev -or -not $ev.store) { return $null }
    $s = $ev.store
    return [ordered]@{
        num_write_coalesce_batches          = $s.num_write_coalesce_batches
        num_write_coalesce_requests         = $s.num_write_coalesce_requests
        num_fsm_apply_batches               = $s.num_fsm_apply_batches
        num_fsm_apply_batch_logs            = $s.num_fsm_apply_batch_logs
        num_verify_leader                   = $s.num_verify_leader
        num_verify_leader_batches           = $s.num_verify_leader_batches
        num_verify_leader_coalesced         = $s.num_verify_leader_coalesced
        num_follower_strong_queries_skipped = $s.num_follower_strong_queries_skipped
    }
}

$p1Http = $BasePort;     $p1Raft = $BasePort + 1
$p2Http = $BasePort + 2; $p2Raft = $BasePort + 3
$p3Http = $BasePort + 4; $p3Raft = $BasePort + 5
$joinList = "127.0.0.1:${p1Raft},127.0.0.1:${p2Raft},127.0.0.1:${p3Raft}"

$nodeDefs = @(
    @{ NodeId = "node1"; HttpAddr = "127.0.0.1:$p1Http"; RaftAddr = "127.0.0.1:$p1Raft"; Url = "http://127.0.0.1:$p1Http"; DataDir = (Join-Path $DataRoot "node1") },
    @{ NodeId = "node2"; HttpAddr = "127.0.0.1:$p2Http"; RaftAddr = "127.0.0.1:$p2Raft"; Url = "http://127.0.0.1:$p2Http"; DataDir = (Join-Path $DataRoot "node2") },
    @{ NodeId = "node3"; HttpAddr = "127.0.0.1:$p3Http"; RaftAddr = "127.0.0.1:$p3Raft"; Url = "http://127.0.0.1:$p3Http"; DataDir = (Join-Path $DataRoot "node3") }
)
$allUrls = @($nodeDefs | ForEach-Object { $_.Url })
$allUrlsCsv = $allUrls -join ","

Write-Host "================================================================="
Write-Host "rqlite Opt-Full Distributed Failover & Durability Verification"
Write-Host "Binary: $BinaryFull"
Write-Host "================================================================="

try {
    Stop-AllRqlited
    Remove-DirWithRetry -Path $DataRoot
    New-Item -ItemType Directory -Force -Path $DataRoot, $LogRoot, $OutTmpDir | Out-Null

    # 1. Start fresh 3-node cluster
    $procsByUrl = @{}
    $defsByUrl = @{}
    foreach ($nd in $nodeDefs) {
        $procsByUrl[$nd.Url] = Start-ClusterNode -NodeDef $nd -JoinList $joinList -BootstrapExpect 3 -Suffix "init"
        $defsByUrl[$nd.Url] = $nd
    }
    $topo1 = Wait-ClusterNodes -Urls $allUrls -ExpectedNodes 3
    $leader1Url = $topo1.LeaderUrl
    $leader1Def = $defsByUrl[$leader1Url]
    $leader1Proc = $procsByUrl[$leader1Url]
    Write-Host "[step 1] Initial 3-node cluster ready. Leader=$($leader1Def.NodeId) ($leader1Url, PID=$($leader1Proc.Id))"

    # 2. Seed dataset
    $prevEAP = $ErrorActionPreference; $ErrorActionPreference = "Continue"
    & $BenchFull -mode seed -urls $leader1Url -rows $SeedRows -verify-urls $allUrlsCsv | Out-Host
    $code = $LASTEXITCODE; $ErrorActionPreference = $prevEAP
    if ($code -ne 0) { throw "Seed failed with exit code $code" }

    # 3. Run concurrent writes (c=32, 5s + 1s warmup) on initial Leader so coalesced batches actively commit
    $phase1Out = Join-Path $OutTmpDir "phase1_writes.json"
    $prevEAP = $ErrorActionPreference; $ErrorActionPreference = "Continue"
    & $BenchFull -name failover_phase1_write_c32 -mode write_single -urls $leader1Url -concurrency 32 -warmup 1s -duration 5s -rows $SeedRows -out $phase1Out | Out-Host
    $code = $LASTEXITCODE; $ErrorActionPreference = $prevEAP
    if ($code -ne 0) { throw "Phase 1 writes failed with exit code $code" }
    $phase1Res = Get-Content -Raw -Path $phase1Out | ConvertFrom-Json

    # Capture exact committed checksum & expvars on Leader right before crash
    $preCrashChecksum = Query-LinearizableChecksum -Url $leader1Url
    $preCrashExpvars = Extract-CoalesceExpvars -Url $leader1Url
    Write-Host "[step 3] Pre-crash Leader committed state: accounts=$($preCrashChecksum.accounts_count), ledger=$($preCrashChecksum.ledger_count), delta_sum=$($preCrashChecksum.ledger_delta_sum), commit_idx=$($preCrashChecksum.commit_index)"
    Write-Host "[step 3] Pre-crash Leader expvars: coalesce_batches=$($preCrashExpvars.num_write_coalesce_batches), coalesce_reqs=$($preCrashExpvars.num_write_coalesce_requests), fsm_batches=$($preCrashExpvars.num_fsm_apply_batches), fsm_logs=$($preCrashExpvars.num_fsm_apply_batch_logs)"

    if ([int64]$preCrashExpvars.num_write_coalesce_batches -le 0) {
        throw "Expected num_write_coalesce_batches > 0 before leader crash!"
    }

    # 4. FORCE-KILL the Leader (sudden crash!)
    $crashTime = Get-Date
    Write-Host "[step 4] CRASHING Leader $($leader1Def.NodeId) (PID=$($leader1Proc.Id)) with Stop-Process -Force!"
    Stop-Process -Id $leader1Proc.Id -Force -ErrorAction Stop

    # 5. Wait for remaining 2 nodes to elect a new Leader
    $survivorUrls = @($allUrls | Where-Object { $_ -ne $leader1Url })
    $topo2 = Wait-ClusterNodes -Urls $survivorUrls -ExpectedNodes 2 -TimeoutSec 30
    $electionMs = [math]::Round(((Get-Date) - $crashTime).TotalMilliseconds, 1)
    $leader2Url = $topo2.LeaderUrl
    $leader2Def = $defsByUrl[$leader2Url]
    Write-Host "[step 5] New Leader elected in ${electionMs}ms: $($leader2Def.NodeId) ($leader2Url)"

    # 6. Verify 100% of previously committed writes survived on new Leader (0 lost writes!)
    $postFailoverChecksum = Query-LinearizableChecksum -Url $leader2Url
    $zeroLostWrites = (
        $postFailoverChecksum.accounts_count -eq $preCrashChecksum.accounts_count -and
        $postFailoverChecksum.accounts_sum -eq $preCrashChecksum.accounts_sum -and
        $postFailoverChecksum.ledger_count -eq $preCrashChecksum.ledger_count -and
        $postFailoverChecksum.ledger_delta_sum -eq $preCrashChecksum.ledger_delta_sum -and
        $postFailoverChecksum.ledger_max_id -eq $preCrashChecksum.ledger_max_id
    )
    $lostWriteCount = $preCrashChecksum.ledger_count - $postFailoverChecksum.ledger_count
    Write-Host "[step 6] Post-failover Leader state: accounts=$($postFailoverChecksum.accounts_count), ledger=$($postFailoverChecksum.ledger_count), delta_sum=$($postFailoverChecksum.ledger_delta_sum), lost_writes=$lostWriteCount, zero_lost=$zeroLostWrites"
    if (-not $zeroLostWrites) {
        throw "DURABILITY VIOLATION! Lost writes detected after leader crash: pre=$($preCrashChecksum.ledger_count), post=$($postFailoverChecksum.ledger_count)"
    }

    # 7. Execute additional concurrent writes (c=16, 3s + 1s warmup) on the 2-node quorum
    $phase2Out = Join-Path $OutTmpDir "phase2_quorum_writes.json"
    $prevEAP = $ErrorActionPreference; $ErrorActionPreference = "Continue"
    & $BenchFull -name failover_phase2_quorum_write_c16 -mode write_single -urls $leader2Url -concurrency 16 -warmup 1s -duration 3s -rows $SeedRows -out $phase2Out | Out-Host
    $code = $LASTEXITCODE; $ErrorActionPreference = $prevEAP
    if ($code -ne 0) { throw "Phase 2 quorum writes failed with exit code $code" }
    $phase2Res = Get-Content -Raw -Path $phase2Out | ConvertFrom-Json

    $postQuorumChecksum = Query-LinearizableChecksum -Url $leader2Url
    $newLeaderExpvars = Extract-CoalesceExpvars -Url $leader2Url
    Write-Host "[step 7] Post-quorum writes on 2-node cluster: ledger=$($postQuorumChecksum.ledger_count) (+$($postQuorumChecksum.ledger_count - $preCrashChecksum.ledger_count) new rows), delta_sum=$($postQuorumChecksum.ledger_delta_sum)"

    # 8. Restart the crashed node and wait for full catch-up
    $rejoinStart = Get-Date
    Write-Host "[step 8] Restarting crashed node $($leader1Def.NodeId) to rejoin cluster..."
    $procsByUrl[$leader1Url] = Start-ClusterNode -NodeDef $leader1Def -JoinList "" -BootstrapExpect 0 -Suffix "rejoin"
    $topo3 = Wait-ClusterNodes -Urls $allUrls -ExpectedNodes 3 -TimeoutSec 45
    $rejoinMs = [math]::Round(((Get-Date) - $rejoinStart).TotalMilliseconds, 1)
    Write-Host "[step 8] Crashed node $($leader1Def.NodeId) rejoined and became ready in ${rejoinMs}ms! Current Leader=$($topo3.LeaderUrl)"

    # 9. Verify all 3 nodes converge to identical local SQLite data & Raft applied_index
    $finalVerifyOut = Join-Path $OutTmpDir "final_3node_verify.json"
    $prevEAP = $ErrorActionPreference; $ErrorActionPreference = "Continue"
    & $BenchFull -mode verify -verify-urls $allUrlsCsv -verify-wait 15s -out $finalVerifyOut | Out-Host
    $code = $LASTEXITCODE; $ErrorActionPreference = $prevEAP
    if ($code -ne 0) { throw "Final 3-node convergence verification FAILED!" }
    $finalVerify = Get-Content -Raw -Path $finalVerifyOut | ConvertFrom-Json

    # Wait briefly if applied_index lags commit_index on rejoined node, then collect exact indices
    $raftConverged = $false
    $finalNodeIndices = @{}
    for ($i = 0; $i -lt 20; $i++) {
        $indices = @()
        $finalNodeIndices = @{}
        foreach ($u in $allUrls) {
            $st = Get-NodeStatus -Url $u
            $finalNodeIndices[$u] = [ordered]@{
                node_id       = $st.store.node_id
                raft_state    = $st.store.raft.state
                term          = [int64]$st.store.raft.term
                commit_index  = [int64]$st.store.raft.commit_index
                applied_index = [int64]$st.store.raft.applied_index
                expvar_store  = (Extract-CoalesceExpvars -Url $u)
            }
            $indices += [int64]$st.store.raft.applied_index
        }
        if (($indices | Select-Object -Unique).Count -eq 1 -and $indices[0] -ge $postQuorumChecksum.applied_index) {
            $raftConverged = $true
            break
        }
        Start-Sleep -Milliseconds 250
    }
    Write-Host "[step 9] All 3 nodes Raft applied_index converged=$raftConverged : $($finalNodeIndices.Values | ForEach-Object { "$($_.node_id)($($_.raft_state))=$($_.applied_index)" } | Out-String)"

    $report = [ordered]@{
        test_name                 = "distributed_leader_crash_failover_and_rejoin_durability"
        binary                    = $BinaryFull
        timestamp_utc             = (Get-Date).ToUniversalTime().ToString("o")
        passed                    = ($zeroLostWrites -and $finalVerify.consistent -and $raftConverged -and ($phase1Res.error_count -eq 0) -and ($phase2Res.error_count -eq 0))
        initial_leader            = @{ node_id = $leader1Def.NodeId; url = $leader1Url }
        new_leader_after_crash    = @{ node_id = $leader2Def.NodeId; url = $leader2Url; election_ms = $electionMs }
        rejoined_node             = @{ node_id = $leader1Def.NodeId; url = $leader1Url; rejoin_ready_ms = $rejoinMs }
        durability_checks         = [ordered]@{
            coalescing_active_before_crash = ([int64]$preCrashExpvars.num_write_coalesce_batches -gt 0)
            zero_lost_committed_writes     = $zeroLostWrites
            lost_write_count               = $lostWriteCount
            quorum_writes_succeeded        = ($phase2Res.success_count -gt 0 -and $phase2Res.error_count -eq 0)
            three_node_data_converged      = $finalVerify.consistent
            three_node_raft_index_converged = $raftConverged
        }
        phase1_writes_pre_crash   = $phase1Res
        pre_crash_leader_checksum = $preCrashChecksum
        pre_crash_leader_expvars  = $preCrashExpvars
        post_failover_checksum    = $postFailoverChecksum
        phase2_writes_on_quorum   = $phase2Res
        post_quorum_checksum      = $postQuorumChecksum
        new_leader_expvars        = $newLeaderExpvars
        final_3node_verification  = $finalVerify
        final_node_raft_and_expvars = $finalNodeIndices
    }

    $outDir = Split-Path -Parent $OutputJson
    if ($outDir -and -not (Test-Path $outDir)) { New-Item -ItemType Directory -Force -Path $outDir | Out-Null }
    $report | ConvertTo-Json -Depth 12 | Set-Content -Path $OutputJson -Encoding UTF8
    Write-Host "`n[saved] Failover verification report written to: $OutputJson"
    Write-Host "[RESULT] PASSED = $($report.passed)"
    if (-not $report.passed) {
        throw "Failover verification did NOT pass all checks!"
    }
}
finally {
    Write-Host "`n[cleanup] Shutting down all rqlited processes..."
    Stop-AllRqlited
    $strays = Get-Process -ErrorAction SilentlyContinue | Where-Object { $_.ProcessName -like "rqlited*" }
    if ($strays) {
        Write-Warning "Stray rqlited processes remain: $($strays.Id -join ', ')"
    } else {
        Write-Host "[cleanup] Verified 0 rqlited processes running."
    }
}
