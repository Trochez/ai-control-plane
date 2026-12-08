# Safe in-place upgrade from the already checked-out feature branch.
# PowerShell 5.1/7. Does not touch Pax, OmniRoute, tunnel profile, credentials or config.json.
[CmdletBinding()]
param([string]$InstallDir = (Join-Path $env:LOCALAPPDATA 'ACP-CLI-Autonomy-v2'), [string]$BackupDir = '', [string]$TempDir = '', [ValidateSet(0,39,42,44,46)][int]$ExpectedTools = 0, [string]$ForgePath = '')
$ErrorActionPreference = 'Stop'
$Source = $PSScriptRoot
$Config = Join-Path $InstallDir 'config.json'
$Files = @('bridge.py','research_policy.py','test_bridge.py','test_research_policy.py','probe.py','README.md','Start-ACP-OneShot.ps1','cli_registry.py','test_multicli.py')
$Python = (Get-Command python.exe -ErrorAction Stop).Source
if (-not (Test-Path -LiteralPath $Config -PathType Leaf)) { throw 'Existing bridge config missing: do not install over an unknown setup.' }
if (-not (Test-Path -LiteralPath (Join-Path $InstallDir 'bridge.py') -PathType Leaf)) { throw 'Existing bridge missing.' }
$cfg = Get-Content -LiteralPath $Config -Raw | ConvertFrom-Json
if (-not $cfg.enabled -or -not $cfg.workspaces -or -not $cfg.state_dir) { throw 'Unsupported existing configuration.' }
foreach ($f in $Files) { if (-not (Test-Path -LiteralPath (Join-Path $Source $f))) { throw "Missing source: $f" } }
if ($TempDir) {
    New-Item -ItemType Directory -Path $TempDir -Force | Out-Null
    $env:TEMP=$TempDir; $env:TMP=$TempDir
}
# Do not copy a malformed launcher into the active runtime.
$tokens = $null
$parseErrors = $null
[void][System.Management.Automation.Language.Parser]::ParseFile((Join-Path $Source 'Start-ACP-OneShot.ps1'), [ref]$tokens, [ref]$parseErrors)
if ($parseErrors.Count -gt 0) { throw ('Launcher syntax failed: ' + ($parseErrors -join '; ')) }
$env:PYTHONUTF8='1'
$env:PYTHONIOENCODING='utf-8'
Push-Location $Source
try {
    & $Python -m unittest -v test_bridge test_research_policy test_multicli
    if ($LASTEXITCODE -ne 0) { throw 'Unit tests failed: installed code was not changed.' }
    & $Python -m py_compile bridge.py research_policy.py cli_registry.py
    if ($LASTEXITCODE -ne 0) { throw 'Compile check failed: installed code was not changed.' }
} finally { Pop-Location }
$workers = @(Get-CimInstance Win32_Process -ErrorAction Stop | Where-Object {
    $_.CommandLine -and $_.CommandLine.IndexOf((Join-Path $InstallDir 'bridge.py'),[StringComparison]::OrdinalIgnoreCase) -ge 0 -and
    $_.CommandLine -match '\b(worker|serve)\b'
})
if ($workers.Count -ne 0) {
    throw 'ACP bridge/worker is running: stop those processes intentionally, leave the tunnel profile intact, then rerun upgrade.'
}
$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
if ([string]::IsNullOrWhiteSpace($BackupDir)) { $BackupDir = $InstallDir }
New-Item -ItemType Directory -Path $BackupDir -Force | Out-Null
$backup = Join-Path $BackupDir ("backup-research-" + $stamp + "-" + [guid]::NewGuid().ToString('N').Substring(0,8))
New-Item -ItemType Directory -Path $backup -ErrorAction Stop | Out-Null
foreach ($file in $Files) {
    $dest=Join-Path $InstallDir $file
    if (Test-Path -LiteralPath $dest) { Copy-Item -LiteralPath $dest -Destination (Join-Path $backup $file) -Force }
}
Copy-Item -LiteralPath $Config -Destination (Join-Path $backup 'config.json') -Force
try {
    foreach ($file in $Files) {
        $dest=Join-Path $InstallDir $file
        $tmp=$dest+'.pending'
        Copy-Item -LiteralPath (Join-Path $Source $file) -Destination $tmp -Force
        Move-Item -LiteralPath $tmp -Destination $dest -Force
    }
    $regArgs=@((Join-Path $InstallDir 'cli_registry.py'),'--config',$Config)
    if ($ForgePath) {$regArgs+=@('--forge-path',$ForgePath)}
    & $Python @regArgs
    if ($LASTEXITCODE -ne 0) {throw 'CLI registry failed'}
    & $Python (Join-Path $InstallDir 'bridge.py') --config $Config doctor
    if ($LASTEXITCODE -ne 0) { throw 'Doctor failed after upgrade.' }
    $probe = @(& $Python (Join-Path $InstallDir 'probe.py') $Config)
    $probe | Write-Output
    $probeExit = $LASTEXITCODE
    $expectedLine = 'MCP_DISCOVERY_PASS: ' + $ExpectedTools
    if ($probeExit -ne 0 -or ($ExpectedTools -gt 0 -and $probe -notcontains $expectedLine)) {
        throw "MCP discovery failed: expected $ExpectedTools tools."
    }
} catch {
    Copy-Item -LiteralPath (Join-Path $backup 'config.json') -Destination $Config -Force
    foreach ($file in $Files) {
        $saved=Join-Path $backup $file
        if (Test-Path -LiteralPath $saved) { Copy-Item -LiteralPath $saved -Destination (Join-Path $InstallDir $file) -Force }
        else { Remove-Item -LiteralPath (Join-Path $InstallDir $file) -Force -ErrorAction SilentlyContinue }
    }
    throw
}
Write-Host "UPGRADE_FILES=PASS; BACKUP=$backup"
Write-Host 'PAX_CONFIG=PRESERVED; OMNIROUTE=PRESERVED; TUNNEL_PROFILE=PRESERVED; ACP_CONFIG=REGISTRY_UPDATED_EXISTING_SETTINGS_PRESERVED'
Write-Host 'LIVE_MCP=NOT_TESTED; restart the worker/tunnel intentionally and run remote acceptance.'
