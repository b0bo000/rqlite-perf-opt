param(
    [string]$Binary = "C:\Users\10443\.gemini\antigravity\scratch\rqlite-perf-opt\bin\rqlited-baseline.exe",
    [string]$OutDir = "C:\Users\10443\.gemini\antigravity\scratch\rqlite-perf-opt\results\tracing\baseline",
    [string]$BenchBin = "C:\Users\10443\.gemini\antigravity\scratch\rqlite-perf-opt\bin\rqlite-bench.exe",
    [string]$ToolsDir = "C:\Users\10443\.gemini\antigravity\scratch\rqlite-perf-opt\.tools",
    [int]$BasePort = 14001,
    [int]$SeedRows = 5000,
    [string]$Warmup = "2s",
    [string]$Duration = "12s",
    [int]$CpuSeconds = 8,
    [string]$TraceWarmup = "1s",
    [string]$TraceDuration = "5s",
    [string]$Tag = "baseline"
)

$ErrorActionPreference = "Stop"

# Ensure toolchain is on PATH and localhost traffic never goes through a proxy
$env:PATH = "$ToolsDir\go\bin;$ToolsDir\w64devkit\bin;$env:PATH"
$env:CGO_ENABLED = "1"
$env:HTTP_PROXY = ""
$env:HTTPS_PROXY = ""
$env:ALL_PROXY = ""
$env:http_proxy = ""
$env:https_proxy = ""
$env:all_proxy = ""
$env:NO_PROXY = "127.0.0.1,localhost"

if (-not (Test-Path $Binary)) { throw "rqlited binary not found: $Binary" }
if (-not (Test-Path $BenchBin)) { throw "rqlite-bench binary not found: $BenchBin" }

$BinaryFull = (Resolve-Path $Binary).Path
$BenchFull = (Resolve-Path $BenchBin).Path
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$WorkRoot = Join-Path $ScriptDir "data_trace"
$SeedTemplateDir = Join-Path $WorkRoot "seed_template"
$LogRoot = Join-Path $WorkRoot "logs"

# Inline C# helper:
# 1. StartProcessInNewGroup with redirected stdout/stderr (allows graceful CTRL_BREAK_EVENT to flush -trace-profile)
# 2. Direct no-proxy HTTP GET to string or binary file (never uses WinINET/system proxy)
# 3. Binary-safe stdout capture for `go tool trace -pprof=...`
if (-not ("RqliteTraceHelper" -as [type])) {
    Add-Type -ReferencedAssemblies @("System.dll", "System.Core.dll") @"
using System;
using System.Collections.Generic;
using System.ComponentModel;
using System.Diagnostics;
using System.IO;
using System.Net;
using System.Runtime.InteropServices;
using System.Threading.Tasks;
using Microsoft.Win32.SafeHandles;

public static class RqliteTraceHelper {
    static RqliteTraceHelper() {
        ServicePointManager.DefaultConnectionLimit = 64;
        ServicePointManager.Expect100Continue = false;
    }

    [DllImport("kernel32.dll", SetLastError = true)]
    public static extern bool GenerateConsoleCtrlEvent(uint dwCtrlEvent, uint dwProcessGroupId);

    [StructLayout(LayoutKind.Sequential, CharSet = CharSet.Unicode)]
    public struct STARTUPINFO {
        public uint cb;
        public string lpReserved;
        public string lpDesktop;
        public string lpTitle;
        public uint dwX; public uint dwY; public uint dwXSize; public uint dwYSize;
        public uint dwXCountChars; public uint dwYCountChars; public uint dwFillAttribute;
        public uint dwFlags;
        public short wShowWindow;
        public short cbReserved2;
        public IntPtr lpReserved2;
        public IntPtr hStdInput; public IntPtr hStdOutput; public IntPtr hStdError;
    }

    [StructLayout(LayoutKind.Sequential, CharSet = CharSet.Unicode)]
    public struct PROCESS_INFORMATION {
        public IntPtr hProcess;
        public IntPtr hThread;
        public uint dwProcessId;
        public uint dwThreadId;
    }

    [StructLayout(LayoutKind.Sequential)]
    public struct SECURITY_ATTRIBUTES {
        public int nLength;
        public IntPtr lpSecurityDescriptor;
        public bool bInheritHandle;
    }

    [DllImport("kernel32.dll", SetLastError = true, CharSet = CharSet.Unicode)]
    public static extern SafeFileHandle CreateFileW(
        string lpFileName, uint dwDesiredAccess, uint dwShareMode,
        ref SECURITY_ATTRIBUTES lpSecurityAttributes, uint dwCreationDisposition,
        uint dwFlagsAndAttributes, IntPtr hTemplateFile);

    [DllImport("kernel32.dll", SetLastError = true, CharSet = CharSet.Unicode)]
    public static extern bool CreateProcessW(
        string lpApplicationName, string lpCommandLine,
        IntPtr lpProcessAttributes, IntPtr lpThreadAttributes,
        bool bInheritHandles, uint dwCreationFlags,
        IntPtr lpEnvironment, string lpCurrentDirectory,
        ref STARTUPINFO lpStartupInfo, out PROCESS_INFORMATION lpProcessInformation);

    [DllImport("kernel32.dll", SetLastError = true)]
    public static extern bool CloseHandle(IntPtr hObject);

    public static int StartNodeInNewGroup(string exe, string args, string outLog, string errLog) {
        Directory.CreateDirectory(Path.GetDirectoryName(outLog));
        Directory.CreateDirectory(Path.GetDirectoryName(errLog));
        SECURITY_ATTRIBUTES sa = new SECURITY_ATTRIBUTES();
        sa.nLength = Marshal.SizeOf(sa);
        sa.bInheritHandle = true;
        uint GENERIC_WRITE = 0x40000000;
        uint FILE_SHARE_READ_WRITE = 0x00000003;
        uint CREATE_ALWAYS = 2;

        using (SafeFileHandle hOut = CreateFileW(outLog, GENERIC_WRITE, FILE_SHARE_READ_WRITE, ref sa, CREATE_ALWAYS, 0x80, IntPtr.Zero))
        using (SafeFileHandle hErr = CreateFileW(errLog, GENERIC_WRITE, FILE_SHARE_READ_WRITE, ref sa, CREATE_ALWAYS, 0x80, IntPtr.Zero)) {
            if (hOut.IsInvalid || hErr.IsInvalid) {
                throw new Win32Exception(Marshal.GetLastWin32Error());
            }
            STARTUPINFO si = new STARTUPINFO();
            si.cb = (uint)Marshal.SizeOf(si);
            si.dwFlags = 0x00000100; // STARTF_USESTDHANDLES
            si.hStdInput = IntPtr.Zero;
            si.hStdOutput = hOut.DangerousGetHandle();
            si.hStdError = hErr.DangerousGetHandle();

            PROCESS_INFORMATION pi;
            uint CREATE_NEW_PROCESS_GROUP = 0x00000200;
            string cmdLine = "\"" + exe + "\" " + args;
            bool ok = CreateProcessW(null, cmdLine, IntPtr.Zero, IntPtr.Zero, true, CREATE_NEW_PROCESS_GROUP, IntPtr.Zero, null, ref si, out pi);
            if (!ok) {
                throw new Win32Exception(Marshal.GetLastWin32Error());
            }
            CloseHandle(pi.hThread);
            CloseHandle(pi.hProcess);
            return (int)pi.dwProcessId;
        }
    }

    public static bool SendCtrlBreak(int pid) {
        return GenerateConsoleCtrlEvent(1, (uint)pid);
    }

    public static string HttpGetStringNoProxy(string url, int timeoutMs) {
        HttpWebRequest req = (HttpWebRequest)WebRequest.Create(url);
        req.Method = "GET";
        req.Proxy = null;
        req.Timeout = timeoutMs;
        req.ReadWriteTimeout = timeoutMs;
        req.KeepAlive = false;
        using (HttpWebResponse resp = (HttpWebResponse)req.GetResponse())
        using (Stream s = resp.GetResponseStream())
        using (StreamReader sr = new StreamReader(s)) {
            return sr.ReadToEnd();
        }
    }

    public static int HttpGetStatusCodeNoProxy(string url, int timeoutMs) {
        HttpWebRequest req = (HttpWebRequest)WebRequest.Create(url);
        req.Method = "GET";
        req.Proxy = null;
        req.Timeout = timeoutMs;
        req.ReadWriteTimeout = timeoutMs;
        req.KeepAlive = false;
        try {
            using (HttpWebResponse resp = (HttpWebResponse)req.GetResponse()) {
                return (int)resp.StatusCode;
            }
        } catch (WebException wex) {
            HttpWebResponse errResp = wex.Response as HttpWebResponse;
            if (errResp != null) {
                int code = (int)errResp.StatusCode;
                errResp.Close();
                return code;
            }
            throw;
        }
    }

    public static long HttpDownloadNoProxy(string url, string outPath, int timeoutMs) {
        Directory.CreateDirectory(Path.GetDirectoryName(outPath));
        HttpWebRequest req = (HttpWebRequest)WebRequest.Create(url);
        req.Method = "GET";
        req.Proxy = null;
        req.Timeout = timeoutMs;
        req.ReadWriteTimeout = timeoutMs;
        req.KeepAlive = false;
        using (HttpWebResponse resp = (HttpWebResponse)req.GetResponse())
        using (Stream s = resp.GetResponseStream())
        using (FileStream fs = new FileStream(outPath, FileMode.Create, FileAccess.Write, FileShare.None)) {
            s.CopyTo(fs);
            fs.Flush();
            return fs.Length;
        }
    }

    public static Task<long> StartHttpDownloadAsync(string url, string outPath, int timeoutMs) {
        return Task.Run(() => HttpDownloadNoProxy(url, outPath, timeoutMs));
    }

    public static int RunBinaryStdoutToFile(string exe, string args, string outPath, out string stderrText) {
        Directory.CreateDirectory(Path.GetDirectoryName(outPath));
        ProcessStartInfo psi = new ProcessStartInfo();
        psi.FileName = exe;
        psi.Arguments = args;
        psi.UseShellExecute = false;
        psi.RedirectStandardOutput = true;
        psi.RedirectStandardError = true;
        psi.CreateNoWindow = true;
        using (Process p = Process.Start(psi)) {
            Task<string> errTask = p.StandardError.ReadToEndAsync();
            using (FileStream fs = new FileStream(outPath, FileMode.Create, FileAccess.Write, FileShare.None)) {
                p.StandardOutput.BaseStream.CopyTo(fs);
                fs.Flush();
            }
            p.WaitForExit();
            stderrText = errTask.Result;
            return p.ExitCode;
        }
    }
}
"@
}

function Stop-AllRqlited {
    $procs = Get-Process -ErrorAction SilentlyContinue | Where-Object { $_.ProcessName -like "rqlited*" }
    if ($procs) {
        Write-Host "[cleanup] Force-stopping $($procs.Count) rqlited process(es): $($procs.Id -join ', ')"
        $procs | Stop-Process -Force -ErrorAction SilentlyContinue
        Start-Sleep -Milliseconds 700
    }
    $rem = Get-Process -ErrorAction SilentlyContinue | Where-Object { $_.ProcessName -like "rqlited*" }
    if ($rem) {
        $rem | Stop-Process -Force -ErrorAction SilentlyContinue
        Start-Sleep -Milliseconds 700
    }
}

function Stop-ClusterGracefully {
    param([int[]]$ProcIds, [int]$WaitMs = 15000)
    foreach ($procId in $ProcIds) {
        try { [RqliteTraceHelper]::SendCtrlBreak($procId) | Out-Null } catch {}
    }
    $deadline = (Get-Date).AddMilliseconds($WaitMs)
    while ((Get-Date) -lt $deadline) {
        $alive = @()
        foreach ($procId in $ProcIds) {
            $pr = Get-Process -Id $procId -ErrorAction SilentlyContinue
            if ($pr) { $alive += $pr }
        }
        if ($alive.Count -eq 0) {
            Start-Sleep -Milliseconds 300
            return $true
        }
        Start-Sleep -Milliseconds 200
    }
    Write-Warning "[shutdown] Some rqlited processes did not exit gracefully within ${WaitMs}ms; force stopping."
    Stop-AllRqlited
    return $false
}

function Remove-DirWithRetry {
    param([string]$Path)
    if (-not (Test-Path $Path)) { return }
    for ($i = 0; $i -lt 12; $i++) {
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
        $txt = [RqliteTraceHelper]::HttpGetStringNoProxy("$Url/status", 3000)
        return ($txt | ConvertFrom-Json)
    } catch {
        return $null
    }
}

function Save-EndpointText {
    param([string]$Url, [string]$OutPath, [int]$TimeoutMs = 8000, [int]$Retries = 8)
    $lastErr = $null
    for ($attempt = 1; $attempt -le $Retries; $attempt++) {
        try {
            $txt = [RqliteTraceHelper]::HttpGetStringNoProxy($Url, $TimeoutMs)
            $dir = Split-Path -Parent $OutPath
            if ($dir -and -not (Test-Path $dir)) { New-Item -ItemType Directory -Force -Path $dir | Out-Null }
            Set-Content -Path $OutPath -Value $txt -Encoding UTF8
            return $txt
        } catch {
            $lastErr = $_
            if ($attempt -lt $Retries) {
                Write-Warning "[http] Attempt $attempt/$Retries failed for $Url : $($_.Exception.Message); retrying..."
                Start-Sleep -Milliseconds (300 * $attempt)
            }
        }
    }
    throw "Failed to fetch $Url after $Retries attempts: $lastErr"
}

function Wait-ThreeNodeClusterReady {
    param([hashtable[]]$Nodes, [int]$TimeoutSec = 45)
    $deadline = (Get-Date).AddSeconds($TimeoutSec)
    while ((Get-Date) -lt $deadline) {
        $leader = $null
        $followers = New-Object System.Collections.Generic.List[hashtable]
        $allReady = $true
        foreach ($n in $Nodes) {
            $u = $n.HttpUrl
            try {
                $code = [RqliteTraceHelper]::HttpGetStatusCodeNoProxy("$u/readyz", 2000)
                if ($code -ne 200) { $allReady = $false; break }
            } catch {
                $allReady = $false; break
            }
            $st = Get-NodeStatus -Url $u
            if (-not $st -or -not $st.store -or -not $st.store.raft -or -not $st.store.nodes -or $st.store.nodes.Count -lt 3) {
                $allReady = $false; break
            }
            $state = $st.store.raft.state
            if ($state -eq "Leader") {
                $leader = $n
            } elseif ($state -eq "Follower") {
                $followers.Add($n) | Out-Null
            } else {
                $allReady = $false; break
            }
        }
        if ($allReady -and $leader -and $followers.Count -eq 2) {
            Write-Host "[cluster] Ready! Leader=$($leader.NodeId)($($leader.HttpUrl)), Followers=$($followers[0].NodeId)($($followers[0].HttpUrl)), $($followers[1].NodeId)($($followers[1].HttpUrl))"
            return @{
                Leader    = $leader
                Followers = @($followers.ToArray())
            }
        }
        Start-Sleep -Milliseconds 350
    }
    throw "Timed out waiting for 3-node Raft cluster to become ready"
}

function Start-ThreeNodeCluster {
    param(
        [string]$Phase,
        [string]$DataBaseDir,
        [bool]$Bootstrap,
        [bool]$EnableHttpPprof = $true,
        [string]$TraceOutDir = ""
    )
    $p1Http = $BasePort;     $p1Raft = $BasePort + 1
    $p2Http = $BasePort + 2; $p2Raft = $BasePort + 3
    $p3Http = $BasePort + 4; $p3Raft = $BasePort + 5
    $joinList = "127.0.0.1:${p1Raft},127.0.0.1:${p2Raft},127.0.0.1:${p3Raft}"

    $defs = @(
        @{ NodeId = "node1"; HttpAddr = "127.0.0.1:$p1Http"; RaftAddr = "127.0.0.1:$p1Raft"; HttpUrl = "http://127.0.0.1:$p1Http"; DataDir = (Join-Path $DataBaseDir "node1") },
        @{ NodeId = "node2"; HttpAddr = "127.0.0.1:$p2Http"; RaftAddr = "127.0.0.1:$p2Raft"; HttpUrl = "http://127.0.0.1:$p2Http"; DataDir = (Join-Path $DataBaseDir "node2") },
        @{ NodeId = "node3"; HttpAddr = "127.0.0.1:$p3Http"; RaftAddr = "127.0.0.1:$p3Raft"; HttpUrl = "http://127.0.0.1:$p3Http"; DataDir = (Join-Path $DataBaseDir "node3") }
    )

    foreach ($d in $defs) {
        New-Item -ItemType Directory -Force -Path $d.DataDir | Out-Null
        $argParts = New-Object System.Collections.Generic.List[string]
        $argParts.Add("-node-id"); $argParts.Add($d.NodeId)
        $argParts.Add("-http-addr"); $argParts.Add($d.HttpAddr)
        $argParts.Add("-raft-addr"); $argParts.Add($d.RaftAddr)
        if ($EnableHttpPprof) {
            $argParts.Add("-http-pprof")
        }
        if ($Bootstrap) {
            $argParts.Add("-bootstrap-expect"); $argParts.Add("3")
            $argParts.Add("-join"); $argParts.Add($joinList)
        }
        if ($TraceOutDir -ne "") {
            New-Item -ItemType Directory -Force -Path $TraceOutDir | Out-Null
            $tracePath = Join-Path $TraceOutDir "$($d.NodeId).trace"
            $d.TraceFile = $tracePath
            $argParts.Add("-trace-profile"); $argParts.Add("`"$tracePath`"")
        }
        $argParts.Add("`"$($d.DataDir)`"")

        $argLine = $argParts -join " "
        $outLog = Join-Path $LogRoot "${Phase}_$($d.NodeId).out.log"
        $errLog = Join-Path $LogRoot "${Phase}_$($d.NodeId).err.log"
        $pidNum = [RqliteTraceHelper]::StartNodeInNewGroup($BinaryFull, $argLine, $outLog, $errLog)
        $d.Pid = $pidNum
        Write-Host "[launch][$Phase] $($d.NodeId) PID=$pidNum http=$($d.HttpAddr) raft=$($d.RaftAddr)"
    }
    return $defs
}

function Invoke-PprofText {
    param([string[]]$PprofArgs, [string]$OutFile)
    $prevEAP = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    $lines = & go tool pprof @PprofArgs 2>&1
    $code = $LASTEXITCODE
    $ErrorActionPreference = $prevEAP
    $text = ($lines | ForEach-Object { $_.ToString() }) -join "`n"
    Set-Content -Path $OutFile -Value $text -Encoding UTF8
    if ($code -ne 0) {
        Write-Warning "[pprof] exit=$code for args: $($PprofArgs -join ' ')"
    }
    return $text
}

function Analyze-CpuPprof {
    param([string]$PprofPath, [string]$Prefix)
    $dir = Split-Path -Parent $PprofPath
    $flatPath = Join-Path $dir "${Prefix}_top_flat.txt"
    $cumPath  = Join-Path $dir "${Prefix}_top_cum.txt"
    $flatTxt = Invoke-PprofText -PprofArgs @("-top", "-nodecount=25", $PprofPath) -OutFile $flatPath
    $cumTxt  = Invoke-PprofText -PprofArgs @("-top", "-cum", "-nodecount=30", $PprofPath) -OutFile $cumPath
    return @{ flat = $flatTxt; cum = $cumTxt }
}

function Analyze-AllocsPprof {
    param([string]$AfterPath, [string]$BeforePath, [string]$Prefix)
    $dir = Split-Path -Parent $AfterPath
    $res = @{}
    # Standard cumulative alloc_space (top 25 flat, top 30 cum)
    $res.total_space_flat = Invoke-PprofText -PprofArgs @("-alloc_space", "-top", "-nodecount=25", $AfterPath) -OutFile (Join-Path $dir "${Prefix}_top_flat.txt")
    $res.total_space_cum  = Invoke-PprofText -PprofArgs @("-alloc_space", "-top", "-cum", "-nodecount=30", $AfterPath) -OutFile (Join-Path $dir "${Prefix}_top_cum.txt")
    $res.total_objs_cum   = Invoke-PprofText -PprofArgs @("-alloc_objects", "-top", "-cum", "-nodecount=30", $AfterPath) -OutFile (Join-Path $dir "${Prefix}_objects_top_cum.txt")
    if ($BeforePath -and (Test-Path $BeforePath)) {
        $res.delta_space_flat = Invoke-PprofText -PprofArgs @("-alloc_space", "-base=$BeforePath", "-top", "-nodecount=25", $AfterPath) -OutFile (Join-Path $dir "${Prefix}_delta_space_flat.txt")
        $res.delta_space_cum  = Invoke-PprofText -PprofArgs @("-alloc_space", "-base=$BeforePath", "-top", "-cum", "-nodecount=30", $AfterPath) -OutFile (Join-Path $dir "${Prefix}_delta_space_cum.txt")
        $res.delta_objs_flat  = Invoke-PprofText -PprofArgs @("-alloc_objects", "-base=$BeforePath", "-top", "-nodecount=25", $AfterPath) -OutFile (Join-Path $dir "${Prefix}_delta_objects_flat.txt")
        $res.delta_objs_cum   = Invoke-PprofText -PprofArgs @("-alloc_objects", "-base=$BeforePath", "-top", "-cum", "-nodecount=30", $AfterPath) -OutFile (Join-Path $dir "${Prefix}_delta_objects_cum.txt")
    }
    return $res
}

function Analyze-ExecTrace {
    param([string]$TracePath, [string]$Prefix)
    $dir = Split-Path -Parent $TracePath
    $goExe = (Get-Command go).Source
    $results = @{}
    foreach ($kind in @("sync", "syscall", "net", "sched")) {
        $pprofOut = Join-Path $dir "${Prefix}_${kind}.pprof"
        $stderrText = ""
        $exitCode = [RqliteTraceHelper]::RunBinaryStdoutToFile($goExe, "tool trace -pprof=$kind `"$TracePath`"", $pprofOut, [ref]$stderrText)
        if ($exitCode -ne 0) {
            Write-Warning "[trace] go tool trace -pprof=$kind failed (exit=$exitCode): $stderrText"
            continue
        }
        $cumTxt  = Invoke-PprofText -PprofArgs @("-top", "-cum", "-nodecount=35", $pprofOut) -OutFile (Join-Path $dir "${Prefix}_${kind}_top_cum.txt")
        $flatTxt = Invoke-PprofText -PprofArgs @("-top", "-nodecount=25", $pprofOut) -OutFile (Join-Path $dir "${Prefix}_${kind}_top_flat.txt")
        # Also generate a request-path focused view to expose blocking underneath idle daemon goroutines
        $focusRegex = "rqlite|hashicorp/raft|bbolt|sqlite|database/sql|net/http\.\(\*conn\)\.serve|Forward|Proxy"
        $focusTxt = Invoke-PprofText -PprofArgs @("-top", "-cum", "-nodecount=30", "-focus=$focusRegex", $pprofOut) -OutFile (Join-Path $dir "${Prefix}_${kind}_focus_cum.txt")
        $results[$kind] = @{
            pprof_bytes = (Get-Item $pprofOut).Length
            cum         = $cumTxt
            flat        = $flatTxt
            focus_cum   = $focusTxt
        }
    }
    return $results
}

function Parse-PprofTopTable {
    param([string]$Text, [int]$Limit = 15)
    $rows = New-Object System.Collections.Generic.List[object]
    $totalLine = ""
    $durationLine = ""
    foreach ($line in ($Text -split "`r?`n")) {
        $trim = $line.Trim()
        if ($trim -like "Duration:*") {
            $durationLine = $trim
        }
        if ($trim -like "Showing nodes accounting for*") {
            $totalLine = $trim
        }
        # Match: flat flat% sum% cum cum% name
        if ($trim -match '^(\S+)\s+([\d\.\-]+%)\s+([\d\.\-]+%)\s+(\S+)\s+([\d\.\-]+%)\s+(.+)$') {
            if ($rows.Count -lt $Limit) {
                $rows.Add([ordered]@{
                    flat     = $Matches[1]
                    flat_pct = $Matches[2]
                    sum_pct  = $Matches[3]
                    cum      = $Matches[4]
                    cum_pct  = $Matches[5]
                    func     = $Matches[6].Trim()
                }) | Out-Null
            }
        }
    }
    return [ordered]@{
        duration = $durationLine
        header   = $totalLine
        entries  = @($rows.ToArray())
    }
}

function Get-NestedVal {
    param($Obj, [string[]]$Path)
    $cur = $Obj
    foreach ($k in $Path) {
        if ($null -eq $cur) { return 0 }
        $prop = $cur.PSObject.Properties[$k]
        if ($null -eq $prop) { return 0 }
        $cur = $prop.Value
    }
    if ($null -eq $cur) { return 0 }
    return [double]$cur
}

function Compute-NodeDeltas {
    param($StatusBefore, $StatusAfter, $VarsBefore, $VarsAfter)
    return [ordered]@{
        node_id                        = $StatusAfter.store.node_id
        raft_state                     = $StatusAfter.store.raft.state
        fsm_index_delta                = (Get-NestedVal $StatusAfter @("store","fsm_index")) - (Get-NestedVal $StatusBefore @("store","fsm_index"))
        db_applied_index_delta         = (Get-NestedVal $StatusAfter @("store","db_applied_index")) - (Get-NestedVal $StatusBefore @("store","db_applied_index"))
        raft_commit_index_delta        = (Get-NestedVal $StatusAfter @("store","raft","commit_index")) - (Get-NestedVal $StatusBefore @("store","raft","commit_index"))
        raft_applied_index_delta       = (Get-NestedVal $StatusAfter @("store","raft","applied_index")) - (Get-NestedVal $StatusBefore @("store","raft","applied_index"))
        bolt_tx_n_delta                = (Get-NestedVal $StatusAfter @("store","raft","bolt","TxN")) - (Get-NestedVal $StatusBefore @("store","raft","bolt","TxN"))
        bolt_write_count_delta         = (Get-NestedVal $StatusAfter @("store","raft","bolt","TxStats","Write")) - (Get-NestedVal $StatusBefore @("store","raft","bolt","TxStats","Write"))
        bolt_write_time_ms_delta       = [math]::Round(((Get-NestedVal $StatusAfter @("store","raft","bolt","TxStats","WriteTime")) - (Get-NestedVal $StatusBefore @("store","raft","bolt","TxStats","WriteTime"))) / 1e6, 3)
        bolt_page_count_delta          = (Get-NestedVal $StatusAfter @("store","raft","bolt","TxStats","PageCount")) - (Get-NestedVal $StatusBefore @("store","raft","bolt","TxStats","PageCount"))
        bolt_spill_count_delta         = (Get-NestedVal $StatusAfter @("store","raft","bolt","TxStats","Spill")) - (Get-NestedVal $StatusBefore @("store","raft","bolt","TxStats","Spill"))
        bolt_spill_time_ms_delta       = [math]::Round(((Get-NestedVal $StatusAfter @("store","raft","bolt","TxStats","SpillTime")) - (Get-NestedVal $StatusBefore @("store","raft","bolt","TxStats","SpillTime"))) / 1e6, 3)
        sqlite_ro_max_open             = (Get-NestedVal $StatusAfter @("store","sqlite3","conn_pool_stats","ro","max_open_connections"))
        sqlite_ro_open_after           = (Get-NestedVal $StatusAfter @("store","sqlite3","conn_pool_stats","ro","open_connections"))
        sqlite_ro_max_idle_closed_delta = (Get-NestedVal $StatusAfter @("store","sqlite3","conn_pool_stats","ro","max_idle_closed")) - (Get-NestedVal $StatusBefore @("store","sqlite3","conn_pool_stats","ro","max_idle_closed"))
        sqlite_ro_wait_count_delta     = (Get-NestedVal $StatusAfter @("store","sqlite3","conn_pool_stats","ro","wait_count")) - (Get-NestedVal $StatusBefore @("store","sqlite3","conn_pool_stats","ro","wait_count"))
        sqlite_ro_wait_dur_ms_delta    = [math]::Round(((Get-NestedVal $StatusAfter @("store","sqlite3","conn_pool_stats","ro","wait_duration")) - (Get-NestedVal $StatusBefore @("store","sqlite3","conn_pool_stats","ro","wait_duration"))) / 1e6, 3)
        sqlite_rw_wait_count_delta     = (Get-NestedVal $StatusAfter @("store","sqlite3","conn_pool_stats","rw","wait_count")) - (Get-NestedVal $StatusBefore @("store","sqlite3","conn_pool_stats","rw","wait_count"))
        sqlite_rw_wait_dur_ms_delta    = [math]::Round(((Get-NestedVal $StatusAfter @("store","sqlite3","conn_pool_stats","rw","wait_duration")) - (Get-NestedVal $StatusBefore @("store","sqlite3","conn_pool_stats","rw","wait_duration"))) / 1e6, 3)
        sqlite_wal_size_after          = (Get-NestedVal $StatusAfter @("store","sqlite3","wal_size"))
        store_fsm_apply_us_delta               = (Get-NestedVal $VarsAfter @("store","fsm_apply_duration_us")) - (Get-NestedVal $VarsBefore @("store","fsm_apply_duration_us"))
        store_num_verify_leader_delta          = (Get-NestedVal $VarsAfter @("store","num_verify_leader")) - (Get-NestedVal $VarsBefore @("store","num_verify_leader"))
        store_verify_leader_dur_delta          = (Get-NestedVal $VarsAfter @("store","verify_leader_duration")) - (Get-NestedVal $VarsBefore @("store","verify_leader_duration"))
        store_num_verify_leader_batches_delta  = (Get-NestedVal $VarsAfter @("store","num_verify_leader_batches")) - (Get-NestedVal $VarsBefore @("store","num_verify_leader_batches"))
        store_num_verify_leader_coalesced_delta = (Get-NestedVal $VarsAfter @("store","num_verify_leader_coalesced")) - (Get-NestedVal $VarsBefore @("store","num_verify_leader_coalesced"))
        store_num_write_coalesce_batches_delta = (Get-NestedVal $VarsAfter @("store","num_write_coalesce_batches")) - (Get-NestedVal $VarsBefore @("store","num_write_coalesce_batches"))
        store_num_write_coalesce_requests_delta = (Get-NestedVal $VarsAfter @("store","num_write_coalesce_requests")) - (Get-NestedVal $VarsBefore @("store","num_write_coalesce_requests"))
        store_num_fsm_apply_batches_delta      = (Get-NestedVal $VarsAfter @("store","num_fsm_apply_batches")) - (Get-NestedVal $VarsBefore @("store","num_fsm_apply_batches"))
        store_num_fsm_apply_batch_logs_delta   = (Get-NestedVal $VarsAfter @("store","num_fsm_apply_batch_logs")) - (Get-NestedVal $VarsBefore @("store","num_fsm_apply_batch_logs"))
        store_num_snapshots_delta              = (Get-NestedVal $VarsAfter @("store","num_snapshots")) - (Get-NestedVal $VarsBefore @("store","num_snapshots"))
        db_executions_delta            = (Get-NestedVal $VarsAfter @("db","executions")) - (Get-NestedVal $VarsBefore @("db","executions"))
        db_queries_delta               = (Get-NestedVal $VarsAfter @("db","queries")) - (Get-NestedVal $VarsBefore @("db","queries"))
        db_checkpoints_delta           = (Get-NestedVal $VarsAfter @("db","checkpoints")) - (Get-NestedVal $VarsBefore @("db","checkpoints"))
        db_checkpoint_ms_delta         = (Get-NestedVal $VarsAfter @("db","checkpoint_duration_ms")) - (Get-NestedVal $VarsBefore @("db","checkpoint_duration_ms"))
        cluster_num_execute_req_delta  = (Get-NestedVal $VarsAfter @("cluster","num_execute_req")) - (Get-NestedVal $VarsBefore @("cluster","num_execute_req"))
        cluster_num_query_req_delta    = (Get-NestedVal $VarsAfter @("cluster","num_query_req")) - (Get-NestedVal $VarsBefore @("cluster","num_query_req"))
        cluster_retries_delta          = (Get-NestedVal $VarsAfter @("cluster","num_client_retries")) - (Get-NestedVal $VarsBefore @("cluster","num_client_retries"))
        proxy_remote_exec_delta        = (Get-NestedVal $VarsAfter @("proxy","remote_executions")) - (Get-NestedVal $VarsBefore @("proxy","remote_executions"))
        proxy_remote_query_delta       = (Get-NestedVal $VarsAfter @("proxy","remote_queries")) - (Get-NestedVal $VarsBefore @("proxy","remote_queries"))
        gc_num_delta                   = (Get-NestedVal $VarsAfter @("memstats","NumGC")) - (Get-NestedVal $VarsBefore @("memstats","NumGC"))
        gc_pause_ms_delta              = [math]::Round(((Get-NestedVal $VarsAfter @("memstats","PauseTotalNs")) - (Get-NestedVal $VarsBefore @("memstats","PauseTotalNs"))) / 1e6, 3)
        mem_total_alloc_mb_delta       = [math]::Round(((Get-NestedVal $VarsAfter @("memstats","TotalAlloc")) - (Get-NestedVal $VarsBefore @("memstats","TotalAlloc"))) / 1MB, 2)
        mem_mallocs_delta              = (Get-NestedVal $VarsAfter @("memstats","Mallocs")) - (Get-NestedVal $VarsBefore @("memstats","Mallocs"))
    }
}

$workloads = @(
    [ordered]@{
        name                  = "3node_write_c32"
        mode                  = "write_single"
        target                = "leader"
        concurrency           = 32
        capture_follower_cpu  = $true
        capture_follower_allocs = $false
        capture_follower_trace = $true
        capture_leader_cpu    = $true
        capture_leader_allocs = $true
        capture_leader_trace  = $true
    },
    [ordered]@{
        name                  = "3node_mixed_oltp_c32"
        mode                  = "mixed_oltp"
        target                = "leader"
        concurrency           = 32
        capture_follower_cpu  = $false
        capture_follower_allocs = $false
        capture_follower_trace = $false
        capture_leader_cpu    = $true
        capture_leader_allocs = $true
        capture_leader_trace  = $true
    },
    [ordered]@{
        name                  = "3node_read_linearizable_c32"
        mode                  = "read_linearizable"
        target                = "leader"
        concurrency           = 32
        capture_follower_cpu  = $false
        capture_follower_allocs = $false
        capture_follower_trace = $false
        capture_leader_cpu    = $true
        capture_leader_allocs = $true
        capture_leader_trace  = $true
    },
    [ordered]@{
        name                  = "3node_follower_write_c32"
        mode                  = "write_single"
        target                = "followers"
        concurrency           = 32
        capture_follower_cpu  = $true
        capture_follower_allocs = $true
        capture_follower_trace = $true
        capture_leader_cpu    = $true
        capture_leader_allocs = $true
        capture_leader_trace  = $true
    }
)

Write-Host "================================================================="
Write-Host "rqlite Live Dynamic Tracing & Performance Profiling Harness"
Write-Host "Tag:          $Tag"
Write-Host "Binary:       $BinaryFull"
Write-Host "OutDir:       $OutDir"
Write-Host "BasePort:     $BasePort | SeedRows: $SeedRows"
Write-Host "Phase1 Load:  warmup=$Warmup duration=$Duration | CPU=${CpuSeconds}s"
Write-Host "Phase2 Trace: warmup=$TraceWarmup duration=$TraceDuration"
Write-Host "================================================================="

$summaryWorkloads = [ordered]@{}
$traceCaptureMethod = "unknown"
$httpTraceSupported = $false
$runStart = Get-Date

try {
    Stop-AllRqlited
    Remove-DirWithRetry -Path $WorkRoot
    New-Item -ItemType Directory -Force -Path $WorkRoot, $LogRoot, $OutDir | Out-Null

    # -------------------------------------------------------------------------
    # STEP 1: Boot fresh 3-node cluster, seed 5,000 rows, verify, snapshot template
    # -------------------------------------------------------------------------
    Write-Host "`n--- STEP 1: Bootstrap & Seed 3-Node Cluster ($SeedRows rows) ---"
    $seedDataDir = Join-Path $WorkRoot "seed_live"
    $nodes = Start-ThreeNodeCluster -Phase "seed" -DataBaseDir $seedDataDir -Bootstrap $true -EnableHttpPprof $true
    $topo = Wait-ThreeNodeClusterReady -Nodes $nodes
    $leaderUrl = $topo.Leader.HttpUrl
    $allUrlsCsv = ($nodes | ForEach-Object { $_.HttpUrl }) -join ","

    # Probe whether /debug/pprof/trace is exposed on this binary
    try {
        $trCode = [RqliteTraceHelper]::HttpGetStatusCodeNoProxy("$leaderUrl/debug/pprof/trace?seconds=1", 4000)
        $httpTraceSupported = ($trCode -eq 200)
    } catch {
        $httpTraceSupported = $false
    }
    Write-Host "[probe] /debug/pprof/trace HTTP supported = $httpTraceSupported"
    if ($httpTraceSupported) {
        $traceCaptureMethod = "http_debug_pprof_trace"
    } else {
        $traceCaptureMethod = "cli_trace_profile_graceful_ctrl_break"
    }

    $prevEAP = $ErrorActionPreference; $ErrorActionPreference = "Continue"
    & $BenchFull -mode seed -urls $leaderUrl -rows $SeedRows -verify-urls $allUrlsCsv | Out-Host
    $code = $LASTEXITCODE; $ErrorActionPreference = $prevEAP
    if ($code -ne 0) { throw "Seeding failed with exit code $code" }

    # Snapshot clean seeded state for reproducible per-workload Phase 2 traces
    Write-Host "[seed] Stopping cluster gracefully to save clean seed_template..."
    Stop-ClusterGracefully -ProcIds ($nodes | ForEach-Object { $_.Pid }) | Out-Null
    Copy-Item -Recurse -Force -Path $seedDataDir -Destination $SeedTemplateDir
    Write-Host "[seed] Clean 3-node seed_template saved."

    # -------------------------------------------------------------------------
    # PHASE 1: Live HTTP pprof (/debug/pprof/profile, allocs, goroutine) + /status & /debug/vars
    # -------------------------------------------------------------------------
    Write-Host "`n--- PHASE 1: Live HTTP Profiling (CPU, Allocs Delta, Goroutine, /status, /debug/vars) ---"
    $p1DataDir = Join-Path $WorkRoot "phase1_live"
    Copy-Item -Recurse -Force -Path $SeedTemplateDir -Destination $p1DataDir
    $p1Nodes = Start-ThreeNodeCluster -Phase "phase1" -DataBaseDir $p1DataDir -Bootstrap $false -EnableHttpPprof $true
    $p1Topo = Wait-ThreeNodeClusterReady -Nodes $p1Nodes
    $p1Leader = $p1Topo.Leader
    $p1Follower1 = $p1Topo.Followers[0]
    $p1FollowerUrlsCsv = ($p1Topo.Followers | ForEach-Object { $_.HttpUrl }) -join ","

    foreach ($wl in $workloads) {
        $wName = $wl.name
        $wDir = Join-Path $OutDir $wName
        New-Item -ItemType Directory -Force -Path $wDir | Out-Null
        Write-Host "`n[Phase1][$wName] Starting live pprof capture (Leader=$($p1Leader.NodeId) $($p1Leader.HttpUrl), Follower1=$($p1Follower1.NodeId) $($p1Follower1.HttpUrl))"

        # Before snapshots (/status, /debug/vars, /debug/pprof/allocs)
        $stLeaderBefore   = (Save-EndpointText -Url "$($p1Leader.HttpUrl)/status" -OutPath (Join-Path $wDir "status_leader_before.json")) | ConvertFrom-Json
        $varsLeaderBefore = (Save-EndpointText -Url "$($p1Leader.HttpUrl)/debug/vars" -OutPath (Join-Path $wDir "vars_leader_before.json")) | ConvertFrom-Json
        $stFollBefore     = (Save-EndpointText -Url "$($p1Follower1.HttpUrl)/status" -OutPath (Join-Path $wDir "status_follower_before.json")) | ConvertFrom-Json
        $varsFollBefore   = (Save-EndpointText -Url "$($p1Follower1.HttpUrl)/debug/vars" -OutPath (Join-Path $wDir "vars_follower_before.json")) | ConvertFrom-Json

        $leaderAllocsBefore = Join-Path $wDir "allocs_before.pprof"
        if ($wName -eq "3node_follower_write_c32") { $leaderAllocsBefore = Join-Path $wDir "leader_allocs_before.pprof" }
        if ($wl.capture_leader_allocs) {
            [RqliteTraceHelper]::HttpDownloadNoProxy("$($p1Leader.HttpUrl)/debug/pprof/allocs", $leaderAllocsBefore, 10000) | Out-Null
        }
        $follAllocsBefore = Join-Path $wDir "follower_allocs_before.pprof"
        if ($wl.capture_follower_allocs) {
            [RqliteTraceHelper]::HttpDownloadNoProxy("$($p1Follower1.HttpUrl)/debug/pprof/allocs", $follAllocsBefore, 10000) | Out-Null
        }

        $targetUrls = if ($wl.target -eq "followers") { $p1FollowerUrlsCsv } else { $p1Leader.HttpUrl }
        $benchJsonPath = Join-Path $wDir "bench.json"
        $benchOutLog = Join-Path $LogRoot "p1_${wName}_bench.out.log"
        $benchErrLog = Join-Path $LogRoot "p1_${wName}_bench.err.log"
        $benchArgs = @(
            "-name", $wName,
            "-mode", $wl.mode,
            "-urls", $targetUrls,
            "-concurrency", $wl.concurrency.ToString(),
            "-warmup", $Warmup,
            "-duration", $Duration,
            "-rows", $SeedRows.ToString(),
            "-out", $benchJsonPath
        )

        # Start load generator (cache .Handle so PowerShell 5.1 populates .ExitCode after WaitForExit)
        $benchProc = Start-Process -FilePath $BenchFull -ArgumentList $benchArgs -NoNewWindow -PassThru `
            -RedirectStandardOutput $benchOutLog -RedirectStandardError $benchErrLog
        $null = $benchProc.Handle

        # Wait 3s to enter steady-state (warmup is 2s)
        Start-Sleep -Seconds 3

        # Launch parallel live CPU profile downloads for CpuSeconds (8s -> covers t=3s..11s inside 2s..14s steady state)
        $cpuTasks = New-Object System.Collections.Generic.List[object]
        $leaderCpuFile = if ($wName -eq "3node_follower_write_c32") { Join-Path $wDir "leader_cpu.pprof" } else { Join-Path $wDir "cpu.pprof" }
        $follCpuFile   = Join-Path $wDir "follower_cpu.pprof"

        if ($wl.capture_leader_cpu) {
            Write-Host "[Phase1][$wName] Capturing ${CpuSeconds}s Leader CPU profile..."
            $cpuTasks.Add([RqliteTraceHelper]::StartHttpDownloadAsync("$($p1Leader.HttpUrl)/debug/pprof/profile?seconds=$CpuSeconds", $leaderCpuFile, ($CpuSeconds + 20) * 1000)) | Out-Null
        }
        if ($wl.capture_follower_cpu) {
            Write-Host "[Phase1][$wName] Capturing ${CpuSeconds}s Follower CPU profile..."
            $cpuTasks.Add([RqliteTraceHelper]::StartHttpDownloadAsync("$($p1Follower1.HttpUrl)/debug/pprof/profile?seconds=$CpuSeconds", $follCpuFile, ($CpuSeconds + 20) * 1000)) | Out-Null
        }

        # Mid-steady-state goroutine dump (t ~ 6.5s)
        Start-Sleep -Milliseconds 3500
        if ($wl.capture_leader_cpu) {
            $gPrefix = if ($wName -eq "3node_follower_write_c32") { "leader_goroutine" } else { "goroutine" }
            [RqliteTraceHelper]::HttpDownloadNoProxy("$($p1Leader.HttpUrl)/debug/pprof/goroutine", (Join-Path $wDir "${gPrefix}.pprof"), 10000) | Out-Null
            Save-EndpointText -Url "$($p1Leader.HttpUrl)/debug/pprof/goroutine?debug=1" -OutPath (Join-Path $wDir "${gPrefix}_debug1.txt") -TimeoutMs 10000 | Out-Null
        }
        if ($wl.capture_follower_cpu) {
            [RqliteTraceHelper]::HttpDownloadNoProxy("$($p1Follower1.HttpUrl)/debug/pprof/goroutine", (Join-Path $wDir "follower_goroutine.pprof"), 10000) | Out-Null
            Save-EndpointText -Url "$($p1Follower1.HttpUrl)/debug/pprof/goroutine?debug=1" -OutPath (Join-Path $wDir "follower_goroutine_debug1.txt") -TimeoutMs 10000 | Out-Null
        }

        # Wait for all CPU profile downloads to complete
        foreach ($t in $cpuTasks) { $t.Wait() }

        # Wait for rqlite-bench to finish
        $benchProc.WaitForExit()
        if ($benchProc.ExitCode -ne 0) {
            $errTxt = Get-Content -Raw -Path $benchErrLog -ErrorAction SilentlyContinue
            throw "Phase1 benchmark $wName failed (exit=$($benchProc.ExitCode)): $errTxt"
        }

        # Immediately capture after-workload allocs, /status, /debug/vars
        $leaderAllocsAfter = if ($wName -eq "3node_follower_write_c32") { Join-Path $wDir "leader_allocs.pprof" } else { Join-Path $wDir "allocs.pprof" }
        $follAllocsAfter   = Join-Path $wDir "follower_allocs.pprof"
        if ($wl.capture_leader_allocs) {
            [RqliteTraceHelper]::HttpDownloadNoProxy("$($p1Leader.HttpUrl)/debug/pprof/allocs", $leaderAllocsAfter, 10000) | Out-Null
        }
        if ($wl.capture_follower_allocs) {
            [RqliteTraceHelper]::HttpDownloadNoProxy("$($p1Follower1.HttpUrl)/debug/pprof/allocs", $follAllocsAfter, 10000) | Out-Null
        }

        $stLeaderAfter   = (Save-EndpointText -Url "$($p1Leader.HttpUrl)/status" -OutPath (Join-Path $wDir "status_leader_after.json")) | ConvertFrom-Json
        $varsLeaderAfter = (Save-EndpointText -Url "$($p1Leader.HttpUrl)/debug/vars" -OutPath (Join-Path $wDir "vars_leader_after.json")) | ConvertFrom-Json
        $stFollAfter     = (Save-EndpointText -Url "$($p1Follower1.HttpUrl)/status" -OutPath (Join-Path $wDir "status_follower_after.json")) | ConvertFrom-Json
        $varsFollAfter   = (Save-EndpointText -Url "$($p1Follower1.HttpUrl)/debug/vars" -OutPath (Join-Path $wDir "vars_follower_after.json")) | ConvertFrom-Json

        $benchRes = Get-Content -Raw -Path $benchJsonPath | ConvertFrom-Json
        Write-Host ("[Phase1][{0}] Done: QPS={1:N2}, avg={2:N2}ms, P50={3:N2}ms, P95={4:N2}ms, P99={5:N2}ms, err={6}" -f `
            $wName, $benchRes.qps, $benchRes.latency.avg_ms, $benchRes.latency.p50_ms, $benchRes.latency.p95_ms, $benchRes.latency.p99_ms, $benchRes.error_count)

        # If /debug/pprof/trace IS supported via HTTP, run a dedicated 6s burst to capture 3s live trace cleanly
        if ($httpTraceSupported) {
            Write-Host "[Phase1][$wName] Capturing 3s live HTTP /debug/pprof/trace..."
            $trBench = Start-Process -FilePath $BenchFull -ArgumentList @(
                "-name", "${wName}_trace", "-mode", $wl.mode, "-urls", $targetUrls,
                "-concurrency", $wl.concurrency.ToString(), "-warmup", "1s", "-duration", "6s",
                "-rows", $SeedRows.ToString(), "-out", (Join-Path $wDir "bench_trace.json")
            ) -NoNewWindow -PassThru
            $null = $trBench.Handle
            Start-Sleep -Seconds 2
            $trTasks = New-Object System.Collections.Generic.List[object]
            $trLeaderPath = ""
            $trFollPath = ""
            if ($wl.capture_leader_trace) {
                $trLeaderPath = if ($wName -eq "3node_follower_write_c32") { Join-Path $wDir "leader_exec.trace" } else { Join-Path $wDir "exec.trace" }
                $trTasks.Add([RqliteTraceHelper]::StartHttpDownloadAsync("$($p1Leader.HttpUrl)/debug/pprof/trace?seconds=3", $trLeaderPath, 45000)) | Out-Null
            }
            if ($wl.capture_follower_trace) {
                $trFollPath = Join-Path $wDir "follower_exec.trace"
                $trTasks.Add([RqliteTraceHelper]::StartHttpDownloadAsync("$($p1Follower1.HttpUrl)/debug/pprof/trace?seconds=3", $trFollPath, 45000)) | Out-Null
            }
            foreach ($t in $trTasks) { $t.Wait() }
            $trBench.WaitForExit()
            if ($trLeaderPath -and (Test-Path $trLeaderPath)) {
                Write-Host "[Phase1][$wName] Captured live HTTP Leader trace -> $trLeaderPath ($((Get-Item $trLeaderPath).Length) bytes)"
            }
            if ($trFollPath -and (Test-Path $trFollPath)) {
                Write-Host "[Phase1][$wName] Captured live HTTP Follower trace -> $trFollPath ($((Get-Item $trFollPath).Length) bytes)"
            }
        }

        $summaryWorkloads[$wName] = [ordered]@{
            workload        = $wName
            mode            = $wl.mode
            concurrency     = $wl.concurrency
            bench           = $benchRes
            leader_deltas   = (Compute-NodeDeltas -StatusBefore $stLeaderBefore -StatusAfter $stLeaderAfter -VarsBefore $varsLeaderBefore -VarsAfter $varsLeaderAfter)
            follower_deltas = (Compute-NodeDeltas -StatusBefore $stFollBefore -StatusAfter $stFollAfter -VarsBefore $varsFollBefore -VarsAfter $varsFollAfter)
            profiles        = [ordered]@{}
            traces          = [ordered]@{}
        }
    }

    Write-Host "`n[Phase1] Stopping Phase 1 cluster..."
    Stop-ClusterGracefully -ProcIds ($p1Nodes | ForEach-Object { $_.Pid }) | Out-Null

    # -------------------------------------------------------------------------
    # PHASE 2: Native `-trace-profile` Execution Traces (when /debug/pprof/trace is 404)
    # -------------------------------------------------------------------------
    if (-not $httpTraceSupported) {
        Write-Host "`n--- PHASE 2: Native Go Execution Tracing (-trace-profile + graceful CTRL_BREAK flush) ---"
        foreach ($wl in $workloads) {
            $wName = $wl.name
            $wDir = Join-Path $OutDir $wName
            $runDir = Join-Path $WorkRoot "trace_$wName"
            $rawTraceDir = Join-Path $runDir "raw_traces"
            Copy-Item -Recurse -Force -Path $SeedTemplateDir -Destination (Join-Path $runDir "data")

            Write-Host "`n[Phase2][$wName] Booting traced 3-node cluster from seed_template..."
            $tNodes = Start-ThreeNodeCluster -Phase "trace_$wName" -DataBaseDir (Join-Path $runDir "data") -Bootstrap $false -EnableHttpPprof $false -TraceOutDir $rawTraceDir
            $tTopo = Wait-ThreeNodeClusterReady -Nodes $tNodes
            $tLeader = $tTopo.Leader
            $tFoll1  = $tTopo.Followers[0]
            $tFollUrlsCsv = ($tTopo.Followers | ForEach-Object { $_.HttpUrl }) -join ","
            $targetUrls = if ($wl.target -eq "followers") { $tFollUrlsCsv } else { $tLeader.HttpUrl }

            $benchTraceJson = Join-Path $wDir "bench_trace.json"
            $prevEAP = $ErrorActionPreference; $ErrorActionPreference = "Continue"
            & $BenchFull -name "${wName}_trace" -mode $wl.mode -urls $targetUrls `
                -concurrency $wl.concurrency -warmup $TraceWarmup -duration $TraceDuration `
                -rows $SeedRows -out $benchTraceJson | Out-Host
            $bCode = $LASTEXITCODE; $ErrorActionPreference = $prevEAP
            if ($bCode -ne 0) { throw "Phase2 traced workload $wName failed (exit=$bCode)" }

            Write-Host "[Phase2][$wName] Flushing execution traces via graceful CTRL_BREAK..."
            $graceful = Stop-ClusterGracefully -ProcIds ($tNodes | ForEach-Object { $_.Pid }) -WaitMs 20000
            Write-Host "[Phase2][$wName] Graceful flush = $graceful"

            if ($wl.capture_leader_trace) {
                $dst = if ($wName -eq "3node_follower_write_c32") { Join-Path $wDir "leader_exec.trace" } else { Join-Path $wDir "exec.trace" }
                Copy-Item -Force -Path $tLeader.TraceFile -Destination $dst
                Write-Host "[Phase2][$wName] Saved Leader trace -> $dst ($((Get-Item $dst).Length) bytes)"
            }
            if ($wl.capture_follower_trace) {
                $dstF = Join-Path $wDir "follower_exec.trace"
                Copy-Item -Force -Path $tFoll1.TraceFile -Destination $dstF
                Write-Host "[Phase2][$wName] Saved Follower trace -> $dstF ($((Get-Item $dstF).Length) bytes)"
            }
            Remove-DirWithRetry -Path $runDir
        }
    }

    # -------------------------------------------------------------------------
    # PHASE 3: Deep Quantitative Profile & Execution Trace Deconvolution
    # -------------------------------------------------------------------------
    Write-Host "`n--- PHASE 3: Quantitative Profile & Execution Trace Deconvolution ---"
    foreach ($wl in $workloads) {
        $wName = $wl.name
        $wDir = Join-Path $OutDir $wName
        $entry = $summaryWorkloads[$wName]
        Write-Host "`n[Analyze][$wName] Deconvolving pprof & trace files..."

        # CPU profiles
        $leaderCpuFile = if ($wName -eq "3node_follower_write_c32") { Join-Path $wDir "leader_cpu.pprof" } else { Join-Path $wDir "cpu.pprof" }
        if (Test-Path $leaderCpuFile) {
            $prefix = if ($wName -eq "3node_follower_write_c32") { "leader_cpu" } else { "cpu" }
            $res = Analyze-CpuPprof -PprofPath $leaderCpuFile -Prefix $prefix
            $entry.profiles[$prefix] = [ordered]@{
                top_flat = (Parse-PprofTopTable -Text $res.flat -Limit 20)
                top_cum  = (Parse-PprofTopTable -Text $res.cum  -Limit 25)
            }
        }
        $follCpuFile = Join-Path $wDir "follower_cpu.pprof"
        if (Test-Path $follCpuFile) {
            $res = Analyze-CpuPprof -PprofPath $follCpuFile -Prefix "follower_cpu"
            $entry.profiles["follower_cpu"] = [ordered]@{
                top_flat = (Parse-PprofTopTable -Text $res.flat -Limit 20)
                top_cum  = (Parse-PprofTopTable -Text $res.cum  -Limit 25)
            }
        }

        # Allocs profiles (both cumulative and exact workload-delta!)
        $leaderAllocsAfter  = if ($wName -eq "3node_follower_write_c32") { Join-Path $wDir "leader_allocs.pprof" } else { Join-Path $wDir "allocs.pprof" }
        $leaderAllocsBefore = if ($wName -eq "3node_follower_write_c32") { Join-Path $wDir "leader_allocs_before.pprof" } else { Join-Path $wDir "allocs_before.pprof" }
        if (Test-Path $leaderAllocsAfter) {
            $prefix = if ($wName -eq "3node_follower_write_c32") { "leader_allocs" } else { "allocs" }
            $res = Analyze-AllocsPprof -AfterPath $leaderAllocsAfter -BeforePath $leaderAllocsBefore -Prefix $prefix
            $entry.profiles[$prefix] = [ordered]@{
                delta_space_flat   = (Parse-PprofTopTable -Text $res.delta_space_flat -Limit 20)
                delta_space_cum    = (Parse-PprofTopTable -Text $res.delta_space_cum  -Limit 25)
                delta_objects_flat = (Parse-PprofTopTable -Text $res.delta_objs_flat  -Limit 20)
                delta_objects_cum  = (Parse-PprofTopTable -Text $res.delta_objs_cum   -Limit 25)
            }
        }
        $follAllocsAfter  = Join-Path $wDir "follower_allocs.pprof"
        $follAllocsBefore = Join-Path $wDir "follower_allocs_before.pprof"
        if (Test-Path $follAllocsAfter) {
            $res = Analyze-AllocsPprof -AfterPath $follAllocsAfter -BeforePath $follAllocsBefore -Prefix "follower_allocs"
            $entry.profiles["follower_allocs"] = [ordered]@{
                delta_space_flat   = (Parse-PprofTopTable -Text $res.delta_space_flat -Limit 20)
                delta_space_cum    = (Parse-PprofTopTable -Text $res.delta_space_cum  -Limit 25)
                delta_objects_flat = (Parse-PprofTopTable -Text $res.delta_objs_flat  -Limit 20)
                delta_objects_cum  = (Parse-PprofTopTable -Text $res.delta_objs_cum   -Limit 25)
            }
        }

        # Execution Traces (sync, syscall, net, sched)
        $leaderTraceFile = if ($wName -eq "3node_follower_write_c32") { Join-Path $wDir "leader_exec.trace" } else { Join-Path $wDir "exec.trace" }
        if (Test-Path $leaderTraceFile) {
            $prefix = if ($wName -eq "3node_follower_write_c32") { "leader_exec" } else { "exec" }
            Write-Host "[Analyze][$wName] Deconvolving $prefix.trace ($((Get-Item $leaderTraceFile).Length) bytes)..."
            $trRes = Analyze-ExecTrace -TracePath $leaderTraceFile -Prefix $prefix
            $parsedTr = [ordered]@{ trace_bytes = (Get-Item $leaderTraceFile).Length }
            foreach ($k in @("sync", "syscall", "net", "sched")) {
                if ($trRes.ContainsKey($k)) {
                    $parsedTr[$k] = [ordered]@{
                        top_cum   = (Parse-PprofTopTable -Text $trRes[$k].cum       -Limit 20)
                        top_flat  = (Parse-PprofTopTable -Text $trRes[$k].flat      -Limit 15)
                        focus_cum = (Parse-PprofTopTable -Text $trRes[$k].focus_cum -Limit 20)
                    }
                }
            }
            $entry.traces[$prefix] = $parsedTr
        }

        $follTraceFile = Join-Path $wDir "follower_exec.trace"
        if (Test-Path $follTraceFile) {
            Write-Host "[Analyze][$wName] Deconvolving follower_exec.trace ($((Get-Item $follTraceFile).Length) bytes)..."
            $trRes = Analyze-ExecTrace -TracePath $follTraceFile -Prefix "follower_exec"
            $parsedTr = [ordered]@{ trace_bytes = (Get-Item $follTraceFile).Length }
            foreach ($k in @("sync", "syscall", "net", "sched")) {
                if ($trRes.ContainsKey($k)) {
                    $parsedTr[$k] = [ordered]@{
                        top_cum   = (Parse-PprofTopTable -Text $trRes[$k].cum       -Limit 20)
                        top_flat  = (Parse-PprofTopTable -Text $trRes[$k].flat      -Limit 15)
                        focus_cum = (Parse-PprofTopTable -Text $trRes[$k].focus_cum -Limit 20)
                    }
                }
            }
            $entry.traces["follower_exec"] = $parsedTr
        }
    }

    $elapsed = [math]::Round(((Get-Date) - $runStart).TotalSeconds, 2)
    $summary = [ordered]@{
        tag                  = $Tag
        binary               = $BinaryFull
        timestamp_utc        = (Get-Date).ToUniversalTime().ToString("o")
        elapsed_seconds      = $elapsed
        http_pprof_trace_api = $httpTraceSupported
        trace_capture_method = $traceCaptureMethod
        config               = [ordered]@{
            base_port      = $BasePort
            seed_rows      = $SeedRows
            phase1_warmup  = $Warmup
            phase1_dur     = $Duration
            cpu_seconds    = $CpuSeconds
            phase2_warmup  = $TraceWarmup
            phase2_dur     = $TraceDuration
        }
        workloads            = $summaryWorkloads
    }

    $summaryPath = Join-Path $OutDir "tracing_summary.json"
    $summary | ConvertTo-Json -Depth 12 | Set-Content -Path $summaryPath -Encoding UTF8
    Write-Host "`n[saved] Structured tracing summary written to: $summaryPath"
    Write-Host "Total tracing pipeline elapsed: ${elapsed}s"
}
finally {
    Write-Host "`n[cleanup] Ensuring zero stray rqlited processes..."
    Stop-AllRqlited
    if (Test-Path $WorkRoot) {
        try { Remove-DirWithRetry -Path $WorkRoot } catch { Write-Warning "Could not remove $WorkRoot : $_" }
    }
    $strays = Get-Process -ErrorAction SilentlyContinue | Where-Object { $_.ProcessName -like "rqlited*" }
    if ($strays) {
        Write-Warning "Stray rqlited processes still running: $($strays.Id -join ', ')"
    } else {
        Write-Host "[cleanup] Verified 0 rqlited processes running."
    }
}
