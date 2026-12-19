# Local, transactional Forge Full update; no WSL gateway/grant changes.
[CmdletBinding()]
param(
  [string]$Workspace='test',
  [switch]$Elevated,
  [switch]$InstallOnly
)
$ErrorActionPreference='Stop'
if([Console]::IsInputRedirected){throw 'Run this upgrade from a local interactive PowerShell terminal.'}
$base=Join-Path $env:LOCALAPPDATA 'ACP-CLI-Autonomy-v2'
$cfg=Join-Path $base 'config.json'
$bridge=Join-Path $base 'bridge.py'
$py=(Get-Command python.exe -ErrorAction Stop).Source
$files=@('cli_registry.py','Start-ACP-OneShot.ps1','test_multicli.py')
if($Elevated){
  $principal=New-Object Security.Principal.WindowsPrincipal([Security.Principal.WindowsIdentity]::GetCurrent())
  if(-not $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)){throw 'Open PowerShell as Administrator for -Elevated.'}
}
$c=Get-Content -LiteralPath $cfg -Raw|ConvertFrom-Json
if(-not $c.adapters.forge){throw 'Forge not registered.'}
if(-not $c.workspaces.PSObject.Properties[$Workspace]){throw 'Unknown workspace.'}
$env:PYTHONUTF8='1';$env:PYTHONIOENCODING='utf-8'
function Assert-Drained {
  & $py -c "import sqlite3,sys,pathlib; p=pathlib.Path(sys.argv[1])/'jobs-v2.sqlite3'; assert p.is_file(); d=sqlite3.connect(p.as_uri()+'?mode=ro',uri=True); n=d.execute('SELECT count(*) FROM jobs WHERE status IN (?,?)',('QUEUED','RUNNING')).fetchone()[0]; print('ACTIVE_JOBS='+str(n)); assert n==0" $c.state_dir
  if($LASTEXITCODE -ne 0){throw 'Queue not drained; no running jobs will be terminated.'}
}
function Get-Bridge([string]$Mode){
  @(Get-CimInstance Win32_Process | Where-Object {
    $_.Name -match '^python(w)?\.exe$' -and $_.CommandLine -and
    ([string]$_.CommandLine).Replace('/','\').IndexOf($bridge,[StringComparison]::OrdinalIgnoreCase) -ge 0 -and
    $_.CommandLine -match ('\b'+$Mode+'\b')
  })
}
foreach($f in $files){
  if(-not (Test-Path -LiteralPath (Join-Path $PSScriptRoot $f))){throw "Missing candidate $f"}
}
$t=$null;$e=$null
[void][System.Management.Automation.Language.Parser]::ParseFile((Join-Path $PSScriptRoot 'Start-ACP-OneShot.ps1'),[ref]$t,[ref]$e)
if($e.Count){throw ($e -join '; ')}
# Tests exercise the installed bridge without changing it.
$testDir=Join-Path ([IO.Path]::GetTempPath()) ('ACP-Full-Test-'+[guid]::NewGuid())
New-Item -ItemType Directory -Path $testDir|Out-Null
try{
  foreach($f in @('bridge.py','research_policy.py','test_bridge.py','test_research_policy.py')){Copy-Item -LiteralPath (Join-Path $base $f) -Destination $testDir}
  foreach($f in @('cli_registry.py','test_multicli.py')){Copy-Item -LiteralPath (Join-Path $PSScriptRoot $f) -Destination $testDir}
  Push-Location $testDir
  try{& $py -m unittest -v test_bridge test_research_policy test_multicli;if($LASTEXITCODE -ne 0){throw 'Candidate tests failed'}}finally{Pop-Location}
}finally{Remove-Item -LiteralPath $testDir -Recurse -Force}
Assert-Drained
if(-not $InstallOnly){
  $key=$env:CONTROL_PLANE_API_KEY
  if(-not $key){$key=[Environment]::GetEnvironmentVariable('CONTROL_PLANE_API_KEY','User')}
  if(-not $key){$key=[Environment]::GetEnvironmentVariable('CONTROL_PLANE_API_KEY','Machine')}
  if(-not $key){throw 'Load your existing tunnel runtime key in this terminal before stopping ACP.'}
  $env:CONTROL_PLANE_API_KEY=$key
  Remove-Variable key
}
# Close only the identified ACP tunnel, then confirm that no new jobs were admitted.
$tunnels=@(Get-CimInstance Win32_Process | Where-Object {$_.Name -eq 'tunnel-client.exe'})
if(@($tunnels|Where-Object {-not $_.CommandLine -or $_.CommandLine -notmatch '(?i)(?:^|\s)--profile\s+"?pax-nvidia"?(?:\s|$)'}).Count){throw 'Unknown tunnel process; stop ACP manually.'}
foreach($p in $tunnels){Stop-Process -Id $p.ProcessId -ErrorAction Stop}
$deadline=(Get-Date).AddSeconds(15)
while(@(Get-Bridge 'serve').Count -gt 0 -and (Get-Date) -lt $deadline){Start-Sleep -Milliseconds 300}
if(@(Get-Bridge 'serve').Count -gt 0){throw 'Close remaining ACP stdio sessions; tunnel stopped, no worker terminated.'}
Assert-Drained
foreach($p in @(Get-Bridge 'worker')){Stop-Process -Id $p.ProcessId -ErrorAction Stop}
Assert-Drained
if(@(Get-Bridge 'worker').Count -gt 0){throw 'Worker still running.'}
$backup=Join-Path $base ('forge-full-backup-'+[guid]::NewGuid())
New-Item -ItemType Directory -Path $backup|Out-Null
foreach($f in @($files)+@('config.json')){Copy-Item -LiteralPath (Join-Path $base $f) -Destination $backup}
try{
  foreach($f in $files){Copy-Item -LiteralPath (Join-Path $PSScriptRoot $f) -Destination $base -Force}
  & $py (Join-Path $base 'cli_registry.py') --config $cfg --forge-only
  if($LASTEXITCODE -ne 0){throw 'Registry migration failed'}
  $after=Get-Content -LiteralPath $cfg -Raw|ConvertFrom-Json
  foreach($kind in 'start','resume'){
    $argv=@($after.adapters.forge.$kind)
    $i=[array]::IndexOf($argv,'--mode')
    if($i -lt 0 -or $i+1 -ge $argv.Count -or $argv[$i+1] -ne 'bypass'){throw 'Full validation failed'}
  }
  $before=Get-Content -LiteralPath (Join-Path $backup 'config.json') -Raw|ConvertFrom-Json
  foreach($p in $before.PSObject.Properties){if($p.Name -ne 'adapters' -and (($p.Value|ConvertTo-Json -Depth 30 -Compress) -ne ($after.($p.Name)|ConvertTo-Json -Depth 30 -Compress))){throw ('Unexpected policy change: '+$p.Name)}}
  foreach($p in $before.adapters.PSObject.Properties){if($p.Name -ne 'forge' -and (($p.Value|ConvertTo-Json -Depth 30 -Compress) -ne ($after.adapters.($p.Name)|ConvertTo-Json -Depth 30 -Compress))){throw ('Unexpected adapter change: '+$p.Name)}}
}catch{
  foreach($f in @($files)+@('config.json')){Copy-Item -LiteralPath (Join-Path $backup $f) -Destination $base -Force}
  throw
}
Write-Host "FORGE_FULL_CONFIG=PASS; BACKUP=$backup"
if(-not $InstallOnly){
  & (Join-Path $base 'Start-ACP-OneShot.ps1') -CLI forge -Workspace $Workspace -Elevated:$Elevated
  if($LASTEXITCODE -ne 0){throw 'Config installed; launcher failed. Inspect console and restart locally.'}
  Write-Host 'LOCAL_RESTART=PASS; REMOTE_ACCEPTANCE_REQUIRES_MCP_TEST'
}
