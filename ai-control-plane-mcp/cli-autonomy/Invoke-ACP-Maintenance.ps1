[CmdletBinding()]
param(
    [Parameter(Mandatory=$true)][ValidateSet('APPLY_ACP_65')][string]$Confirmation,
    [string]$InstallRoot = (Join-Path $env:LOCALAPPDATA 'ACP-CLI-Autonomy-v2'),
    [ValidateSet('acp-recovered-20261223-164250')][string]$ExpectedProfile = 'acp-recovered-20261223-164250',
    [ValidateRange(30,3600)][int]$IdleTimeoutSeconds = 600,
    [ValidateRange(1,30)][int]$PollSeconds = 5
)
Set-StrictMode -Version 2.0
$ErrorActionPreference = 'Stop'

$operator = Join-Path $PSScriptRoot 'Deploy-ACP-Operator.ps1'
$migrator = Join-Path $PSScriptRoot 'Migrate-ACP-Coordinator.ps1'
$starter = Join-Path $PSScriptRoot 'Start-ACP-OneShot.ps1'
foreach ($file in @($operator,$migrator,$starter)) {
    if (-not (Test-Path -LiteralPath $file -PathType Leaf)) { throw "Required maintenance contract absent: $file" }
}

function Assert-Elevated {
    $identity = [Security.Principal.WindowsIdentity]::GetCurrent()
    $principal = New-Object Security.Principal.WindowsPrincipal($identity)
    if (-not $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
        throw 'Run this maintenance script from an elevated operator PowerShell.'
    }
    if ([Console]::IsInputRedirected) { throw 'Maintenance requires a local interactive operator terminal.' }
}
function Get-ProcessInventory([string]$Root) {
    $rootNorm = $Root.TrimEnd('\')
    return @(Get-CimInstance Win32_Process | Where-Object {
        $_.CommandLine -and $_.Name -match '^(python(w)?|powershell|pwsh|wscript|cscript)\.exe$' -and
        ([string]$_.CommandLine).Replace('/','\').IndexOf($rootNorm,[StringComparison]::OrdinalIgnoreCase) -ge 0
    })
}
function Get-ACPTasks {
    $result = @()
    foreach ($name in @('ACP-Worker-Elevated','ACP-Worker-Kick')) {
        $task = Get-ScheduledTask -TaskName $name -ErrorAction SilentlyContinue
        if ($task) { $result += @($task) }
    }
    return $result
}
function Get-Snapshot([string]$Path) {
    $code = @'
import json,sqlite3,sys
c=sqlite3.connect('file:'+sys.argv[1].replace('\\','/')+'?mode=ro',uri=True,timeout=15);c.execute('PRAGMA query_only=ON');t={r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'")}
jobs=dict(c.execute('SELECT status,count(*) FROM jobs GROUP BY status')) if 'jobs' in t else {}
r=c.execute("SELECT count(*) FROM adaptive_reservations WHERE status='reserved'").fetchone()[0] if 'adaptive_reservations' in t else 0
pending=[]
if 'outbox' in t and 'state' in {x[1] for x in c.execute('PRAGMA table_info(outbox)')}:pending=[list(x) for x in c.execute("SELECT * FROM outbox WHERE upper(state) IN ('PENDING','RETRY','READY') ORDER BY 1")]
b={}
if 'batches' in t and 'state' in {x[1] for x in c.execute('PRAGMA table_info(batches)')}:b=dict(c.execute("SELECT state,count(*) FROM batches WHERE upper(state) NOT IN ('COMPLETE','FAILED','CANCELLED','REJECTED') GROUP BY state"))
print(json.dumps({'jobs':jobs,'reservations':r,'pending':pending,'active_batches':b},sort_keys=True,separators=(',',':')))
'@
    $python = (Get-Command python.exe -ErrorAction Stop).Source
    $encoded = [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($code))
    $lines = @(& $python -c "import base64;exec(base64.b64decode('$encoded'))" $Path)
    if ($LASTEXITCODE -ne 0) { throw "Read-only state inspection failed: $Path" }
    return (($lines -join "`n") | ConvertFrom-Json)
}
function Assert-Idle($Snapshot,[string]$Label) {
    $busy = @($Snapshot.jobs.PSObject.Properties | Where-Object { $_.Name -in @('QUEUED','RUNNING','PENDING') -and [int]$_.Value -gt 0 })
    $active = @($Snapshot.active_batches.PSObject.Properties | Where-Object { [int]$_.Value -gt 0 })
    if ($busy.Count -or [int]$Snapshot.reservations -ne 0 -or $Snapshot.pending.Count -or $active.Count) {
        throw "$Label is not idle (jobs, reservations, outbox, or batches active)."
    }
}
function Assert-TunnelIdentity([string]$ExpectedProfile) {
    $tunnel = @(Get-CimInstance Win32_Process -Filter "Name='tunnel-client.exe'")
    if ($tunnel.Count -ne 1) { throw 'Expected exactly one tunnel-client process.' }
    $line = [string]$tunnel[0].CommandLine
    $matches = [regex]::Matches($line,'(?i)(?:^|\s)--profile(?:\s+|=)(?:"([^"]+)"|([^\s"]+))(?=\s|$)')
    if ($matches.Count -ne 1 -or $line -notmatch '(?i)(?:^|\s)run(?:\s|$)') { throw 'Tunnel process command identity is ambiguous.' }
    $profile = if ($matches[0].Groups[1].Success) { $matches[0].Groups[1].Value } else { $matches[0].Groups[2].Value }
    if ($profile -cne $ExpectedProfile) { throw 'Tunnel process profile mismatch.' }
}

Assert-Elevated
$root = (Resolve-Path -LiteralPath $InstallRoot -ErrorAction Stop).Path.TrimEnd('\')
if ($root -cne $InstallRoot.TrimEnd('\')) { throw 'Canonical installation path required.' }
$configPath = Join-Path $root 'config.json'
$config = Get-Content -LiteralPath $configPath -Raw -Encoding UTF8 | ConvertFrom-Json
if (-not $config.state_dir) { throw 'Configured state_dir is required.' }
$state = [string]$config.state_dir
if (-not [IO.Path]::IsPathRooted($state)) { $state = Join-Path $root $state }
$state = (Resolve-Path -LiteralPath $state -ErrorAction Stop).Path
$db = Join-Path $state 'jobs-v2.sqlite3'
$batchDb = Join-Path $state 'normal-batches.sqlite3'
foreach ($path in @($db,$batchDb)) { if (-not (Test-Path -LiteralPath $path -PathType Leaf)) { throw "State database absent: $path" } }
$tunnelProfilePath = Join-Path (Join-Path $env:APPDATA 'tunnel-client') ($ExpectedProfile + '.yaml')
if (-not (Test-Path -LiteralPath $tunnelProfilePath -PathType Leaf)) { throw 'Expected tunnel profile YAML absent.' }
$tasks = @(Get-ACPTasks)
$originalStates = @{}
foreach ($task in $tasks) { $originalStates[$task.TaskName] = [string]$task.State }
$disabledByUs = @()
try {
    Assert-TunnelIdentity $ExpectedProfile
    $processes = @(Get-ProcessInventory $root)
    foreach ($process in $processes) { Write-Host ('TARGET_PROCESS pid={0} name={1}' -f $process.ProcessId,$process.Name) }
    foreach ($task in $tasks) { Write-Host ('TARGET_TASK name={0} state={1}' -f $task.TaskName,$task.State) }
    Write-Host 'Confirmation APPLY_ACP_65 accepted; closing admission.'
    foreach ($task in $tasks) {
        if ($originalStates[$task.TaskName] -ne 'Disabled') {
            Disable-ScheduledTask -TaskName $task.TaskName -TaskPath $task.TaskPath | Out-Null
            $disabledByUs += @($task)
        }
    }
    Assert-Idle (Get-Snapshot $db) 'Primary database after admission close'
    Assert-Idle (Get-Snapshot $batchDb) 'Batch database after admission close'
    $deadline = (Get-Date).AddSeconds($IdleTimeoutSeconds)
    do {
        Assert-TunnelIdentity $ExpectedProfile
        $processes = @(Get-ProcessInventory $root)
        $primary = Get-Snapshot $db; $batch = Get-Snapshot $batchDb
        $idle = $true
        try { Assert-Idle $primary 'Primary database'; Assert-Idle $batch 'Batch database' } catch { $idle = $false }
        if ($idle) { break }
        if ((Get-Date) -ge $deadline) { throw 'Timed out waiting for both ACP databases to become idle.' }
        Start-Sleep -Seconds $PollSeconds
    } while ($true)
    foreach ($process in $processes) {
        $current = Get-CimInstance Win32_Process -Filter "ProcessId=$($process.ProcessId)" -ErrorAction SilentlyContinue
        if (-not $current -or [string]$current.CommandLine -cne [string]$process.CommandLine) { throw "Process identity changed before controlled stop: $($process.ProcessId)" }
        Stop-Process -Id ([int]$process.ProcessId) -Force -ErrorAction Stop
    }
    foreach ($process in $processes) {
        $remaining = Get-CimInstance Win32_Process -Filter "ProcessId=$($process.ProcessId)" -ErrorAction SilentlyContinue
        if ($remaining) { throw "ACP process did not stop: $($process.ProcessId)" }
    }
    & $operator -Mode Check -InstallRoot $InstallRoot -ExpectedProfile $ExpectedProfile
    if ($LASTEXITCODE -ne 0) { throw 'Deploy operator offline Check failed.' }
    & $operator -Mode Apply -InstallRoot $InstallRoot -ExpectedProfile $ExpectedProfile -Confirmation 'APPLY_ACP_65'
    if ($LASTEXITCODE -ne 0) { throw 'Deploy operator Apply failed.' }
    Assert-Idle (Get-Snapshot $db) 'Primary database after Apply (outbox/rollback guard)'
    Assert-Idle (Get-Snapshot $batchDb) 'Batch database after Apply (rollback guard)'
    if (@(Get-ProcessInventory $root).Count) { throw 'ACP process remained after Apply; refusing automatic restart.' }
} finally {
    $restoreErrors = @()
    foreach ($task in $tasks) {
        if ($originalStates[$task.TaskName] -eq 'Disabled') {
            if ([string]$task.TaskName -eq 'ACP-Worker-Kick') { continue }
            try { Disable-ScheduledTask -TaskName $task.TaskName -TaskPath $task.TaskPath -ErrorAction Stop | Out-Null }
            catch { $restoreErrors += $_ }
        } elseif ($disabledByUs -contains $task) {
            try { Enable-ScheduledTask -TaskName $task.TaskName -TaskPath $task.TaskPath -ErrorAction Stop | Out-Null }
            catch { $restoreErrors += $_ }
        }
    }
    if ($disabledByUs.Count -and -not $restoreErrors.Count -and -not @(Get-ProcessInventory $root).Count) {
        try {
            Assert-Idle (Get-Snapshot $db) 'Primary database before OneShot restart'
            Assert-Idle (Get-Snapshot $batchDb) 'Batch database before OneShot restart'
            & $starter -Workspace 'test' -ExpectedTools 65 -CLI 'forge' -TunnelProfile $ExpectedProfile -NonInteractive
            if ($LASTEXITCODE -ne 0) { throw "OneShot returned exit code $LASTEXITCODE." }
        } catch { $restoreErrors += $_ }
    }
    if ($restoreErrors.Count) { throw ('Maintenance finalization failed; verify rollback/outbox and restart manually: ' + (($restoreErrors | ForEach-Object { $_.Exception.Message }) -join '; ')) }
}
