# Local one-shot: upgrade only the Windows bridge; never change WSL gateway or SSH grants.
[CmdletBinding()]
param([string]$CLI='forge',[string]$ForgePath='',[string]$Workspace='test',[string]$BackupDir='',[string]$TempDir='',[ValidateSet(0,39,42,44,46)][int]$ExpectedTools=0)
$ErrorActionPreference='Stop'
$base=Join-Path $env:LOCALAPPDATA 'ACP-CLI-Autonomy-v2'
$bridge=Join-Path $base 'bridge.py'
$cfg=Join-Path $base 'config.json'
$py=(Get-Command python.exe -ErrorAction Stop).Source
if (!(Test-Path -LiteralPath $cfg) -or !(Test-Path -LiteralPath $bridge)) {throw 'Existing ACP install required'}
$c=Get-Content -LiteralPath $cfg -Raw | ConvertFrom-Json
function Assert-Drained {
    & $py -c "import sqlite3,sys,pathlib; p=pathlib.Path(sys.argv[1])/'jobs-v2.sqlite3'; assert p.is_file(); d=sqlite3.connect(p.as_uri()+'?mode=ro',uri=True); assert d.execute('SELECT count(*) FROM jobs WHERE status IN (?,?)',('RUNNING','QUEUED')).fetchone()[0]==0" $c.state_dir
    if($LASTEXITCODE -ne 0){throw 'Queue not drained or unreadable'}
}
function Get-BridgeProcesses([string]$Mode) {
    @(Get-CimInstance Win32_Process | Where-Object {
        $_.Name -match '^python(w)?\.exe$' -and $_.CommandLine -and
        $_.CommandLine.IndexOf($bridge,[StringComparison]::OrdinalIgnoreCase) -ge 0 -and
        $_.CommandLine -match ('\b'+$Mode+'\b')
    })
}
$env:PYTHONUTF8='1';$env:PYTHONIOENCODING='utf-8'
# Validate release before disrupting the current connection.
foreach($f in @('Update-ACP-MultiCLI-OneShot.ps1','Update-ACP-Research.ps1','Start-ACP-OneShot.ps1','install.ps1')){
    $t=$null;$e=$null
    [void][System.Management.Automation.Language.Parser]::ParseFile((Join-Path $PSScriptRoot $f),[ref]$t,[ref]$e)
    if($e.Count){throw ($e -join '; ')}
}
Push-Location $PSScriptRoot
try {& $py -m unittest -v test_bridge test_research_policy test_multicli;if($LASTEXITCODE -ne 0){throw 'Candidate tests failed'}} finally {Pop-Location}
Assert-Drained
$tunnels=@(Get-CimInstance Win32_Process | Where-Object {$_.Name -eq 'tunnel-client.exe'})
if(@($tunnels|Where-Object {-not $_.CommandLine -or $_.CommandLine -notmatch '(?i)(?:^|\s)--profile\s+"?pax-nvidia"?(?:\s|$)'}).Count){throw 'Unrelated or unknown tunnel process; stop ACP tunnel manually, do not kill unrelated clients'}
foreach($t in $tunnels){Stop-Process -Id $t.ProcessId -ErrorAction Stop}
$deadline=(Get-Date).AddSeconds(10)
while(@(Get-BridgeProcesses 'serve').Count -gt 0 -and (Get-Date) -lt $deadline){Start-Sleep -Milliseconds 500}
if(@(Get-BridgeProcesses 'serve').Count -gt 0){throw 'Other ACP stdio sessions still active. Close them and rerun; tunnel has been stopped.'}
Assert-Drained
foreach($w in @(Get-BridgeProcesses 'worker')){Stop-Process -Id $w.ProcessId -ErrorAction Stop}
Start-Sleep -Seconds 2
Assert-Drained
& (Join-Path $PSScriptRoot 'Update-ACP-Research.ps1') -BackupDir $BackupDir -TempDir $TempDir -ExpectedTools $ExpectedTools -ForgePath $ForgePath
if($LASTEXITCODE -ne 0){throw 'Upgrade failed; inspect rollback output'}
& (Join-Path $base 'Start-ACP-OneShot.ps1') -Workspace $Workspace -CLI $CLI -TempDir $TempDir -ExpectedTools $ExpectedTools
if($LASTEXITCODE -ne 0){throw 'Upgrade installed but restart/selection failed; inspect local output'}
Write-Host 'MULTICLI_LOCAL_UPGRADE=PASS; REMOTE_ACCEPTANCE=PENDING'
