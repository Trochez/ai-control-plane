# Operator-local coordinated update. PowerShell 5.1/7; does not stop active jobs.
[CmdletBinding()]
param([string]$Distro='Ubuntu', [string]$BackupDir = '', [string]$TempDir = '', [switch]$ResumeWindowsOnly)
$ErrorActionPreference='Stop'
# Fail before any installation changes if a shipped PowerShell script is malformed.
foreach ($name in @('install.ps1','Update-ACP-Research.ps1','Update-ACP-22-OneShot.ps1','Start-ACP-OneShot.ps1','start-worker.ps1','start-tunnel.ps1')) {
    $tokens = $null
    $parseErrors = $null
    [void][System.Management.Automation.Language.Parser]::ParseFile((Join-Path $PSScriptRoot $name), [ref]$tokens, [ref]$parseErrors)
    if ($parseErrors.Count -gt 0) { throw ($name + ': ' + ($parseErrors -join '; ')) }
}
Write-Host 'POWERSHELL_PREFLIGHT=PASS'
$Base=Join-Path $env:LOCALAPPDATA 'ACP-CLI-Autonomy-v2'
$Bridge=Join-Path $Base 'bridge.py'
$Cfg=Join-Path $Base 'config.json'
if (-not (Test-Path -LiteralPath $Cfg -PathType Leaf)) { throw 'Existing ACP config missing' }
$running=@(Get-CimInstance Win32_Process | Where-Object {
    $_.CommandLine -and $_.CommandLine.IndexOf($Bridge,[StringComparison]::OrdinalIgnoreCase) -ge 0 -and $_.CommandLine -match '\b(worker|serve)\b'
})
if ($running.Count -gt 0) { throw 'Drain jobs and stop ACP worker and tunnel first.' }
if ($TempDir) {
    New-Item -ItemType Directory -Path $TempDir -Force | Out-Null
    $env:TEMP=$TempDir; $env:TMP=$TempDir
}
# Qualify Windows source before modifying WSL to avoid split updates on test failures.
$env:PYTHONUTF8='1'
$env:PYTHONIOENCODING='utf-8'
Push-Location $PSScriptRoot
try {
    & python -m unittest -v test_bridge test_research_policy
    if ($LASTEXITCODE -ne 0) { throw 'Windows preflight failed; WSL unchanged.' }
} finally { Pop-Location }
if (-not $ResumeWindowsOnly) {
$WslScript=Join-Path $PSScriptRoot 'Update-ACP-WSL.sh'
# Older checkouts may contain CRLF despite the Git attributes; normalize before Bash.
$ShellText=[IO.File]::ReadAllText($WslScript)
$Normalized=$ShellText.Replace("`r`n","`n").Replace("`r","`n")
if ($ShellText -cne $Normalized) {
    [IO.File]::WriteAllText($WslScript,$Normalized,(New-Object System.Text.UTF8Encoding($false)))
}
$LinuxScript=(& wsl.exe -d $Distro -u root --exec wslpath -a $WslScript)
if ($LASTEXITCODE -ne 0 -or -not $LinuxScript) { throw 'Cannot resolve WSL source path' }
& wsl.exe -d $Distro -u root --exec bash $LinuxScript.Trim()
if ($LASTEXITCODE -ne 0) { throw 'WSL gateway upgrade failed' }
} else {
    # Read-only gateway check before touching Windows. The final probe must discover 44 tools.
    $legacy = @(& wsl.exe -d $Distro -u acpmcp --exec /opt/acp-mcp/ai-control-plane-mcp/bin/acp-mcp selfcheck)
    if ($LASTEXITCODE -ne 0 -or -not ($legacy -match 'SELF_CHECK=PASS')) { throw 'WSL selfcheck failed; run full upgrade.' }
    Write-Host 'WSL_UPGRADE=SKIP (operator requested resume; final 44-tool probe required)'
}
try {
    & (Join-Path $PSScriptRoot 'Update-ACP-Research.ps1') -BackupDir $BackupDir -TempDir $TempDir -ExpectedTools 44
    $probe=@(& python (Join-Path $Base 'probe.py') $Cfg)
    if ($LASTEXITCODE -ne 0 -or -not ($probe -match '^MCP_DISCOVERY_PASS:\s*44$')) { throw 'Expected exactly 44 MCP tools' }
    $probe
} catch {
    Write-Warning 'Windows upgrade or 44-tool probe failed. WSL may remain updated; use its printed backup for local rollback if required.'
    throw
}
Write-Host 'COORDINATED_UPGRADE=PASS; REMOTE_ACCEPTANCE=PENDING'
