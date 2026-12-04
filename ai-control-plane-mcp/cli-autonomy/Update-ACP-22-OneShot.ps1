# Operator-local coordinated update. PowerShell 5.1/7; does not stop active jobs.
[CmdletBinding()]
param([string]$Distro='Ubuntu', [string]$BackupDir = '')
$ErrorActionPreference='Stop'
$Base=Join-Path $env:LOCALAPPDATA 'ACP-CLI-Autonomy-v2'
$Bridge=Join-Path $Base 'bridge.py'
$Cfg=Join-Path $Base 'config.json'
if (-not (Test-Path -LiteralPath $Cfg -PathType Leaf)) { throw 'Existing ACP config missing' }
$running=@(Get-CimInstance Win32_Process | Where-Object {
    $_.CommandLine -and $_.CommandLine.IndexOf($Bridge,[StringComparison]::OrdinalIgnoreCase) -ge 0 -and $_.CommandLine -match '\b(worker|serve)\b'
})
if ($running.Count -gt 0) { throw 'Drain jobs and stop ACP worker and tunnel first.' }
# Qualify Windows source before modifying WSL to avoid split updates on test failures.
$env:PYTHONUTF8='1'
$env:PYTHONIOENCODING='utf-8'
Push-Location $PSScriptRoot
try {
    & python -m unittest -v test_bridge test_research_policy
    if ($LASTEXITCODE -ne 0) { throw 'Windows preflight failed; WSL unchanged.' }
} finally { Pop-Location }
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
try {
    & (Join-Path $PSScriptRoot 'Update-ACP-Research.ps1') -BackupDir $BackupDir
    $probe=@(& python (Join-Path $Base 'probe.py') $Cfg)
    if ($LASTEXITCODE -ne 0 -or -not ($probe -match '^MCP_DISCOVERY_PASS:\s*44$')) { throw 'Expected exactly 44 MCP tools' }
    $probe
} catch {
    Write-Warning 'Windows upgrade or 44-tool probe failed. WSL may remain updated; use its printed backup for local rollback if required.'
    throw
}
Write-Host 'COORDINATED_UPGRADE=PASS; REMOTE_ACCEPTANCE=PENDING'
