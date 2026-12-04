# Windows PowerShell 5.1 / PowerShell 7. Requires installed ACP CLI autonomy.
[CmdletBinding()]
param(
    [ValidatePattern('^[A-Za-z0-9_-]{1,40}$')][string]$Workspace = 'test',
    [ValidateRange(0,65535)][int]$ProviderPort = 0,
    [ValidateRange(15,180)][int]$StartupTimeoutSeconds = 45,
    [string]$TempDir = '',
    [ValidateSet(39,42,44)][int]$ExpectedTools = 44,
    [switch]$RequireResearchGrant
)
$ErrorActionPreference = 'Stop'
$Base = Join-Path $env:LOCALAPPDATA 'ACP-CLI-Autonomy-v2'
$Bridge = Join-Path $Base 'bridge.py'
$Cfg = Join-Path $Base 'config.json'
$Profile = Join-Path $env:APPDATA 'tunnel-client\pax-nvidia.yaml'
$Worker = Join-Path $Base 'start-worker.ps1'
$Tunnel = Join-Path $Base 'start-tunnel.ps1'
$Probe = Join-Path $Base 'probe.py'

function Get-Doctor {
    $lines = @(& $Python $Bridge --config $Cfg doctor)
    if ($LASTEXITCODE -ne 0) { throw 'Bridge doctor failed.' }
    $json = $lines | Where-Object { $_ -match '^\s*\{' } | Select-Object -Last 1
    if (-not $json) { throw 'Bridge doctor returned no JSON.' }
    $json | ConvertFrom-Json -ErrorAction Stop
}
function Get-WorkerProcesses {
    Get-CimInstance Win32_Process | Where-Object {
        $_.Name -match '^python(w)?\.exe$' -and $_.CommandLine -and
        $_.CommandLine.IndexOf($Bridge, [StringComparison]::OrdinalIgnoreCase) -ge 0 -and
        $_.CommandLine -match '\bworker\b'
    }
}
function Start-Console([string]$File) {
    $shell = (Get-Process -Id $PID).Path
    Start-Process -FilePath $shell -ArgumentList ('-NoProfile -NoExit -File "' + $File + '"') -WorkingDirectory $Base
}
function Get-Tunnels {
    Get-Process -Name tunnel-client -ErrorAction SilentlyContinue
}
try {
    foreach ($f in @($Bridge,$Cfg,$Profile,$Worker,$Tunnel,$Probe)) {
        if (-not (Test-Path -LiteralPath $f -PathType Leaf)) { throw "Missing: $f" }
    }
    $Python = (Get-Command python.exe -ErrorAction Stop).Source
    $null = Get-Command tunnel-client.exe -ErrorAction Stop
    $config = Get-Content -LiteralPath $Cfg -Raw | ConvertFrom-Json -ErrorAction Stop
    if (-not $config.enabled) { throw 'Local autonomous agents are not enabled.' }
    foreach ($entry in $config.workspaces.PSObject.Properties) {
        if (-not ($entry.Value -is [string]) -or -not [IO.Path]::IsPathRooted($entry.Value) -or
            -not (Test-Path -LiteralPath $entry.Value -PathType Container)) {
            throw "Invalid workspace: $($entry.Name)"
        }
    }
    if (-not $config.workspaces.PSObject.Properties[$Workspace]) { throw "Workspace not registered: $Workspace" }
    if ($TempDir) {
        New-Item -ItemType Directory -Path $TempDir -Force | Out-Null
        $env:TEMP=$TempDir; $env:TMP=$TempDir
    }
    $env:PYTHONUTF8 = '1'
    $env:PYTHONIOENCODING = 'utf-8'
    & $Python -c "import sys,locale; assert sys.version_info >= (3,11); assert sys.flags.utf8_mode == 1; assert sys.stdout.encoding.lower() == 'utf-8'; print('UTF8=PASS',chr(0x2705))"
    if ($LASTEXITCODE -ne 0) { throw 'Python UTF-8 check failed.' }
    $discovery = @(& $Python $Probe $Cfg)
    $discovery | Write-Output
    if ($LASTEXITCODE -ne 0 -or -not ($discovery -match ('^MCP_DISCOVERY_PASS:\s*' + $ExpectedTools + '.PSObject.Properties[$config.default_adapter].Value
    if (-not $adapter -or -not $adapter.start -or -not (Test-Path -LiteralPath $adapter.start[0] -PathType Leaf)) { throw 'Default adapter executable missing.' }
    if ($config.default_adapter -eq 'pax') {
        & $adapter.start[0] --version
        if ($LASTEXITCODE -ne 0) { throw 'Pax executable failed.' }
    }
    if ($ProviderPort -gt 0) {
        if (-not (Test-NetConnection localhost -Port $ProviderPort -InformationLevel Quiet -WarningAction SilentlyContinue)) {
            throw "Provider TCP unavailable: $ProviderPort. Start the configured provider."
        }
        Write-Host 'PROVIDER_TCP=PASS (not an inference test)'
    } else { Write-Host 'PROVIDER_TCP=SKIP' }
    # Validate presence before starting services, but never print or pass the key as an argument.
    $key = $env:CONTROL_PLANE_API_KEY
    if ([string]::IsNullOrWhiteSpace($key)) { $key = [Environment]::GetEnvironmentVariable('CONTROL_PLANE_API_KEY','User') }
    if ([string]::IsNullOrWhiteSpace($key)) { $key = [Environment]::GetEnvironmentVariable('CONTROL_PLANE_API_KEY','Machine') }
    if ([string]::IsNullOrWhiteSpace($key)) { throw 'Tunnel runtime key missing.' }
    Write-Host 'RUNTIME_KEY_PRESENT=PASS'
    $doctor = Get-Doctor
    if ($doctor.workspaces -notcontains $Workspace -or $doctor.blocked_workspaces -contains $Workspace) {
        throw 'Workspace missing or blocked; inspect recovery state.'
    }
    $grant = $doctor.research_grants.PSObject.Properties[$Workspace]
    $grantActive = $grant -and $grant.Value.active -eq $true
    if ($RequireResearchGrant -and -not $grantActive) { throw "Local research grant inactive for $Workspace" }
    if ($grantActive) { Write-Host 'RESEARCH_GRANT=ACTIVE' } else { Write-Host 'RESEARCH_GRANT=INACTIVE (not automatically authorized)' }
    if ($doctor.worker_alive -eq $true) {
        Write-Host 'WORKER=ALREADY_ACTIVE (existing environment not verified)'
    } elseif (@(Get-WorkerProcesses).Count -gt 0) {
        throw 'Worker process exists but heartbeat is unhealthy; inspect it, do not duplicate.'
    } else {
        # Do not give the new worker the tunnel credential.
        Remove-Item Env:CONTROL_PLANE_API_KEY -ErrorAction SilentlyContinue
        try { Start-Console $Worker } finally { $env:CONTROL_PLANE_API_KEY = $key }
        $deadline = (Get-Date).AddSeconds($StartupTimeoutSeconds)
        do { Start-Sleep -Seconds 1; $doctor = Get-Doctor } until ($doctor.worker_alive -eq $true -or (Get-Date) -ge $deadline)
        if ($doctor.worker_alive -ne $true) { throw 'Worker heartbeat missing; inspect its terminal.' }
        Write-Host 'WORKER=PASS'
    }
    $env:CONTROL_PLANE_API_KEY = $key
    Remove-Variable key -ErrorAction SilentlyContinue
    if (@(Get-Tunnels).Count -gt 0) {
        Write-Host 'TUNNEL=ALREADY_ACTIVE (profile and connectivity not verified)'
    } else {
        Start-Console $Tunnel
        $deadline = (Get-Date).AddSeconds($StartupTimeoutSeconds)
        do { Start-Sleep -Seconds 1 } until (@(Get-Tunnels).Count -gt 0 -or (Get-Date) -ge $deadline)
        if (@(Get-Tunnels).Count -eq 0) { throw 'Tunnel process missing; inspect its terminal.' }
        Start-Sleep -Seconds 2
        if (@(Get-Tunnels).Count -eq 0) { throw 'Tunnel exited; inspect its terminal.' }
        Write-Host 'TUNNEL_PROCESS=PASS (not a remote handshake)'
    }
    $doctor = Get-Doctor
    if ($doctor.worker_alive -ne $true -or $doctor.blocked_workspaces -contains $Workspace) { throw 'Final worker check failed.' }
    $doctor | ConvertTo-Json -Compress -Depth 6
    Write-Host 'LOCAL_READY=PASS'
    Write-Host 'WSL_SANDBOX_ACCEPTANCE=NOT_TESTED_BY_LAUNCHER'
    Write-Host 'REMOTE_ACCEPTANCE=PENDING: call server_info, agent_info, list_roots, agent_list_jobs and perform a read-only fresh-session test.'
} catch {
    Write-Host "LOCAL_READY=NO_GO: $($_.Exception.Message)" -ForegroundColor Red
    exit 1
}
))) {
        throw "MCP discovery failed: expected $ExpectedTools tools"
    }
    $adapter = $config.adapters.PSObject.Properties[$config.default_adapter].Value
    if (-not $adapter -or -not $adapter.start -or -not (Test-Path -LiteralPath $adapter.start[0] -PathType Leaf)) { throw 'Default adapter executable missing.' }
    if ($config.default_adapter -eq 'pax') {
        & $adapter.start[0] --version
        if ($LASTEXITCODE -ne 0) { throw 'Pax executable failed.' }
    }
    if ($ProviderPort -gt 0) {
        if (-not (Test-NetConnection localhost -Port $ProviderPort -InformationLevel Quiet -WarningAction SilentlyContinue)) {
            throw "Provider TCP unavailable: $ProviderPort. Start the configured provider."
        }
        Write-Host 'PROVIDER_TCP=PASS (not an inference test)'
    } else { Write-Host 'PROVIDER_TCP=SKIP' }
    # Validate presence before starting services, but never print or pass the key as an argument.
    $key = $env:CONTROL_PLANE_API_KEY
    if ([string]::IsNullOrWhiteSpace($key)) { $key = [Environment]::GetEnvironmentVariable('CONTROL_PLANE_API_KEY','User') }
    if ([string]::IsNullOrWhiteSpace($key)) { $key = [Environment]::GetEnvironmentVariable('CONTROL_PLANE_API_KEY','Machine') }
    if ([string]::IsNullOrWhiteSpace($key)) { throw 'Tunnel runtime key missing.' }
    Write-Host 'RUNTIME_KEY_PRESENT=PASS'
    $doctor = Get-Doctor
    if ($doctor.workspaces -notcontains $Workspace -or $doctor.blocked_workspaces -contains $Workspace) {
        throw 'Workspace missing or blocked; inspect recovery state.'
    }
    if ($doctor.worker_alive -eq $true) {
        Write-Host 'WORKER=ALREADY_ACTIVE (existing environment not verified)'
    } elseif (@(Get-WorkerProcesses).Count -gt 0) {
        throw 'Worker process exists but heartbeat is unhealthy; inspect it, do not duplicate.'
    } else {
        # Do not give the new worker the tunnel credential.
        Remove-Item Env:CONTROL_PLANE_API_KEY -ErrorAction SilentlyContinue
        try { Start-Console $Worker } finally { $env:CONTROL_PLANE_API_KEY = $key }
        $deadline = (Get-Date).AddSeconds($StartupTimeoutSeconds)
        do { Start-Sleep -Seconds 1; $doctor = Get-Doctor } until ($doctor.worker_alive -eq $true -or (Get-Date) -ge $deadline)
        if ($doctor.worker_alive -ne $true) { throw 'Worker heartbeat missing; inspect its terminal.' }
        Write-Host 'WORKER=PASS'
    }
    $env:CONTROL_PLANE_API_KEY = $key
    Remove-Variable key -ErrorAction SilentlyContinue
    if (@(Get-Tunnels).Count -gt 0) {
        Write-Host 'TUNNEL=ALREADY_ACTIVE (profile and connectivity not verified)'
    } else {
        Start-Console $Tunnel
        $deadline = (Get-Date).AddSeconds($StartupTimeoutSeconds)
        do { Start-Sleep -Seconds 1 } until (@(Get-Tunnels).Count -gt 0 -or (Get-Date) -ge $deadline)
        if (@(Get-Tunnels).Count -eq 0) { throw 'Tunnel process missing; inspect its terminal.' }
        Start-Sleep -Seconds 2
        if (@(Get-Tunnels).Count -eq 0) { throw 'Tunnel exited; inspect its terminal.' }
        Write-Host 'TUNNEL_PROCESS=PASS (not a remote handshake)'
    }
    $doctor = Get-Doctor
    if ($doctor.worker_alive -ne $true -or $doctor.blocked_workspaces -contains $Workspace) { throw 'Final worker check failed.' }
    $doctor | ConvertTo-Json -Compress -Depth 6
    Write-Host 'LOCAL_READY=PASS'
    Write-Host 'REMOTE_ACCEPTANCE=PENDING: call server_info, agent_info, list_roots, agent_list_jobs and perform a read-only fresh-session test.'
} catch {
    Write-Host "LOCAL_READY=NO_GO: $($_.Exception.Message)" -ForegroundColor Red
    exit 1
}
