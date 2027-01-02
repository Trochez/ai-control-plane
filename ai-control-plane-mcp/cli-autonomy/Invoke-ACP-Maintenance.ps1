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
foreach ($file in @($operator,$migrator)) {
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
        $_.ProcessId -ne $PID -and $_.CommandLine -and $_.Name -match '^(python(w)?|powershell|pwsh|wscript|cscript|tunnel-client)\.exe$' -and
        (([string]$_.CommandLine).Replace('/','\').IndexOf($rootNorm,[StringComparison]::OrdinalIgnoreCase) -ge 0 -or
         ([string]$_.ExecutablePath).Replace('/','\').IndexOf($rootNorm,[StringComparison]::OrdinalIgnoreCase) -ge 0)
    })
}
function Get-ACPTasks {
    $result = @()
    foreach ($name in @('ACP-Worker-Elevated','ACP-Worker-Kick')) {
        $task = Get-ScheduledTask -TaskName $name -TaskPath '\' -ErrorAction SilentlyContinue
        if ($task) { $result += @($task) }
    }
    return $result
}
function Assert-TaskActions([object[]]$Tasks,[string]$Root) {
    . (Join-Path $PSScriptRoot 'ACP-WorkerTask.ps1')
    foreach ($task in $Tasks) { Assert-ACPWorkerTask $task $Root }
}
function Get-ProcessCreationKey($Process) {
    return '{0}:{1}' -f [int]$Process.ProcessId,([Management.ManagementDateTimeConverter]::ToDateTime([string]$Process.CreationDate).ToUniversalTime().Ticks)
}
function Wait-ProcessExit([object[]]$Processes,[int]$TimeoutSeconds,[string]$Label) {
    $deadline = [DateTime]::UtcNow.AddSeconds($TimeoutSeconds)
    do {
        $alive = @()
        foreach ($process in $Processes) {
            $current = Get-CimInstance Win32_Process -Filter "ProcessId=$($process.ProcessId)" -ErrorAction SilentlyContinue
            if ($current -and (Get-ProcessCreationKey $current) -eq (Get-ProcessCreationKey $process)) { $alive += @($process) }
        }
        if (-not $alive.Count) { return }
        Start-Sleep -Milliseconds 200
    } while ([DateTime]::UtcNow -lt $deadline)
    throw "$Label did not exit within $TimeoutSeconds seconds."
}
function Assert-AdmissionClosed([string]$Root,[string[]]$InitialTunnelKeys=@()) {
    $tunnels = @(Get-CimInstance Win32_Process -Filter "Name='tunnel-client.exe'")
    $newTunnels = @($tunnels | Where-Object { (Get-ProcessCreationKey $_) -notin $InitialTunnelKeys })
    if ($newTunnels.Count) { throw 'Tunnel process respawned during admission close.' }
    $remaining = @(Get-ProcessInventory $Root | Where-Object {
        ($_.Name -match '^python(w)?\.exe$' -and $_.CommandLine -match '(?i)(?:^|\s)serve(?:\s|$)') -or
        $_.CommandLine -match '(?i)(?:Start-ACP-TunnelBackground\.ps1|start-tunnel\.ps1)'
    })
    if ($remaining.Count) { throw 'Gateway admission close or tunnel respawn suppression could not be verified.' }
}
function Stop-Admission([string]$Root,[object]$Tunnel) {
    $tunnelKey = Get-ProcessCreationKey $Tunnel
    $tunnelKeys = @($tunnelKey)
    $launchers = @(Get-ProcessInventory $Root | Where-Object {
        $_.CommandLine -match '(?i)(?:Start-ACP-TunnelBackground\.ps1|start-tunnel\.ps1)'
    })
    foreach ($launcher in $launchers) {
        if ([int]$launcher.ProcessId -eq $PID) { throw 'Refusing to stop the maintenance wrapper itself.' }
        $current = Get-CimInstance Win32_Process -Filter "ProcessId=$($launcher.ProcessId)" -ErrorAction SilentlyContinue
        if (-not $current -or [string]$current.CommandLine -cne [string]$launcher.CommandLine) { throw "Tunnel launcher identity changed: $($launcher.ProcessId)" }
        Stop-Process -Id ([int]$launcher.ProcessId) -ErrorAction Stop
    }
    $currentTunnel = Get-CimInstance Win32_Process -Filter "ProcessId=$($Tunnel.ProcessId)" -ErrorAction SilentlyContinue
    if (-not $currentTunnel -or (Get-ProcessCreationKey $currentTunnel) -ne $tunnelKey -or [string]$currentTunnel.CommandLine -cne [string]$Tunnel.CommandLine) {
        throw 'Verified tunnel identity changed during admission close.'
    }
    Stop-Process -Id ([int]$Tunnel.ProcessId) -ErrorAction Stop
    Wait-ProcessExit $launchers 15 'Dedicated tunnel launcher'
    Wait-ProcessExit @($Tunnel) 15 'Verified tunnel process'
    Assert-AdmissionClosed $Root $tunnelKeys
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
    if ($busy.Count -or [int]$Snapshot.reservations -ne 0 -or $active.Count) {
        throw "$Label is not idle (jobs, reservations, outbox, or batches active)."
    }
}
function Assert-PendingPreserved($Before,$After,[string]$Label) {
    $beforeJson = ConvertTo-Json -InputObject @($Before.pending) -Depth 30 -Compress
    $afterJson = ConvertTo-Json -InputObject @($After.pending) -Depth 30 -Compress
    if ($beforeJson -cne $afterJson) { throw "$Label pending outbox snapshot changed." }
}
function Assert-TunnelIdentity([string]$ExpectedProfile) {
    $tunnel = @(Get-CimInstance Win32_Process -Filter "Name='tunnel-client.exe'")
    if ($tunnel.Count -ne 1) { throw 'Expected exactly one tunnel-client process.' }
    $line = [string]$tunnel[0].CommandLine
    $profileMatches = [regex]::Matches($line,'(?i)(?:^|\s)--profile(?:\s+|=)(?:"([^"]+)"|([^\s"]+))(?=\s|$)')
    if ($profileMatches.Count -ne 1 -or $line -notmatch '(?i)(?:^|\s)run(?:\s|$)') { throw 'Tunnel process command identity is ambiguous.' }
    $profile = if ($profileMatches[0].Groups[1].Success) { $profileMatches[0].Groups[1].Value } else { $profileMatches[0].Groups[2].Value }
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
Assert-TaskActions $tasks $root
$initialTunnelKeys = @((Get-CimInstance Win32_Process -Filter "Name='tunnel-client.exe'" | ForEach-Object { Get-ProcessCreationKey $_ }))
$originalStates = @{}
foreach ($task in $tasks) { $originalStates[$task.TaskName] = [string]$task.State }
$disabledByUs = @()
$primaryFailure = $null
$restartFailure = $null
try {
    Assert-TunnelIdentity $ExpectedProfile
    $tunnel = @(Get-CimInstance Win32_Process -Filter "Name='tunnel-client.exe'")[0]
    $processes = @(Get-ProcessInventory $root)
    $pendingPrimary = Get-Snapshot $db
    $pendingBatch = Get-Snapshot $batchDb
    Assert-Idle $pendingPrimary 'Primary database precheck'
    Assert-Idle $pendingBatch 'Batch database precheck'
    foreach ($process in $processes) { Write-Host ('TARGET_PROCESS pid={0} name={1}' -f $process.ProcessId,$process.Name) }
    foreach ($task in $tasks) { Write-Host ('TARGET_TASK name={0} state={1}' -f $task.TaskName,$task.State) }
    Write-Host 'Confirmation APPLY_ACP_65 accepted; closing admission.'
    foreach ($task in $tasks) {
        if ($originalStates[$task.TaskName] -ne 'Disabled') {
            Disable-ScheduledTask -TaskName $task.TaskName -TaskPath $task.TaskPath | Out-Null
            $disabledByUs += @($task)
        }
    }
    Stop-Admission $root $tunnel
    foreach ($gateway in @(Get-ProcessInventory $root | Where-Object {
        $_.Name -match '^python(w)?\.exe$' -and $_.CommandLine -match '(?i)(?:^|\s)serve(?:\s|$)'
    })) {
        $current = Get-CimInstance Win32_Process -Filter "ProcessId=$($gateway.ProcessId)" -ErrorAction SilentlyContinue
        if (-not $current -or [string]$current.CommandLine -cne [string]$gateway.CommandLine) { throw "Gateway identity changed before admission close: $($gateway.ProcessId)" }
        Stop-Process -Id ([int]$gateway.ProcessId) -ErrorAction Stop
        Wait-ProcessExit @($gateway) 15 "Gateway $($gateway.ProcessId)"
    }
    Assert-AdmissionClosed $root $initialTunnelKeys
    $deadline = (Get-Date).AddSeconds($IdleTimeoutSeconds)
    do {
        Assert-AdmissionClosed $root $initialTunnelKeys
        $processes = @(Get-ProcessInventory $root)
        $primary = Get-Snapshot $db; $batch = Get-Snapshot $batchDb
        $idle = $true
        try {
            Assert-Idle $primary 'Primary database'; Assert-Idle $batch 'Batch database'
            Assert-PendingPreserved $pendingPrimary $primary 'Primary database'
            Assert-PendingPreserved $pendingBatch $batch 'Batch database'
        } catch { if ($_.Exception.Message -like '*pending outbox snapshot changed*') { throw }; $idle = $false }
        if ($idle) { break }
        if ((Get-Date) -ge $deadline) { throw 'Timed out waiting for both ACP databases to become idle.' }
        Start-Sleep -Seconds $PollSeconds
    } while ($true)
    Assert-AdmissionClosed $root $initialTunnelKeys
    $finalPrimary = Get-Snapshot $db
    $finalBatch = Get-Snapshot $batchDb
    Assert-Idle $finalPrimary 'Final primary database check'
    Assert-Idle $finalBatch 'Final batch database check'
    Assert-PendingPreserved $pendingPrimary $finalPrimary 'Primary database'
    Assert-PendingPreserved $pendingBatch $finalBatch 'Batch database'
    foreach ($process in @(Get-ProcessInventory $root | Where-Object { $_.Name -match '^(python(w)?|powershell|pwsh|wscript|cscript)\.exe$' })) {
        $current = Get-CimInstance Win32_Process -Filter "ProcessId=$($process.ProcessId)" -ErrorAction SilentlyContinue
        if (-not $current -or [string]$current.CommandLine -cne [string]$process.CommandLine) { throw "Process identity changed before controlled stop: $($process.ProcessId)" }
        if ([int]$process.ProcessId -eq $PID) { throw 'Refusing to stop the maintenance wrapper itself.' }
        Stop-Process -Id ([int]$process.ProcessId) -Force -ErrorAction Stop
    }
    $remainingWorkers = @(Get-ProcessInventory $root | Where-Object { $_.Name -match '^(python(w)?|powershell|pwsh|wscript|cscript)\.exe$' })
    if ($remainingWorkers.Count) { throw 'ACP worker or launcher remained after controlled stop.' }
    Assert-AdmissionClosed $root $initialTunnelKeys

    foreach ($process in $processes) {
        $remaining = Get-CimInstance Win32_Process -Filter "ProcessId=$($process.ProcessId)" -ErrorAction SilentlyContinue
        if ($remaining) { throw "ACP process did not stop: $($process.ProcessId)" }
    }
    & $operator -Mode Check -InstallRoot $InstallRoot -ExpectedProfile $ExpectedProfile -AllowOfflineTunnel
    if ($LASTEXITCODE -ne 0) { throw 'Deploy operator offline Check failed.' }
    & $operator -Mode Apply -InstallRoot $InstallRoot -ExpectedProfile $ExpectedProfile -EvidencePath (Join-Path $PSScriptRoot 'acp-deploy-evidence.json') -Confirmation 'APPLY_ACP_65' -AllowOfflineTunnel
    if ($LASTEXITCODE -ne 0) { throw 'Deploy operator Apply failed.' }
    Write-Host 'APPLY_COMPLETE; recovery will restart the installed OneShot.'
} catch {
    $primaryFailure = $_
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
    if ($restoreErrors.Count) {
        $restartFailure = 'Task restoration failed: ' + (($restoreErrors | ForEach-Object { $_.Exception.Message }) -join '; ')
    } else {
        try {
            $oneShot = Join-Path $root 'Start-ACP-OneShot.ps1'
            if (-not (Test-Path -LiteralPath $oneShot -PathType Leaf)) { throw "Installed OneShot absent: $oneShot" }
            & $oneShot -CLI forge -TunnelProfile $ExpectedProfile -Elevated
            if ($LASTEXITCODE -ne 0) { throw "Installed OneShot exited with code $LASTEXITCODE" }
        } catch { $restartFailure = $_.Exception.Message }
    }
}
if ($primaryFailure) { if ($restartFailure) { throw "Maintenance failed: $($primaryFailure.Exception.Message); recovery/restart failed: $restartFailure" }; throw $primaryFailure }
if ($restartFailure) { throw "Maintenance completed but recovery/restart failed: $restartFailure" }
Write-Host 'RECOVERY_RESTART=PASS'
