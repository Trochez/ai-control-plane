# Candidate: local operator only; stop worker and tunnel before running.
[CmdletBinding()]
param([string]$CLI='', [string]$ForgePath='', [switch]$AllowOtherAdapters)
$ErrorActionPreference='Stop'
$Base=Join-Path $env:LOCALAPPDATA 'ACP-CLI-Autonomy-v2'
$Cfg=Join-Path $Base 'config.json'
$Bridge=Join-Path $Base 'bridge.py'
$active=@(Get-CimInstance Win32_Process | Where-Object {
    $_.Name -match '^python(w)?\.exe$' -and $_.CommandLine -and
    $_.CommandLine.IndexOf($Bridge,[StringComparison]::OrdinalIgnoreCase) -ge 0 -and
    $_.CommandLine -match '\b(worker|serve)\b'
})
if($active.Count -or (Get-Process tunnel-client -ErrorAction SilentlyContinue)){throw 'Stop worker and tunnel after draining jobs.'}
$c=Get-Content -LiteralPath $Cfg -Raw | ConvertFrom-Json
$py=(Get-Command python.exe -ErrorAction Stop).Source
& $py -c "import sqlite3,sys,pathlib; p=pathlib.Path(sys.argv[1])/'jobs-v2.sqlite3'; assert not p.exists() or sqlite3.connect(p.as_uri()+'?mode=ro',uri=True).execute('SELECT count(*) FROM jobs WHERE status IN (?,?)',('QUEUED','RUNNING')).fetchone()[0]==0" $c.state_dir
if($LASTEXITCODE -ne 0){throw 'Queue not drained or cannot be verified.'}
if(!$ForgePath){
    $found=Get-Command forge.exe -ErrorAction SilentlyContinue
    if($found){$ForgePath=$found.Source}
    elseif($c.adapters.PSObject.Properties['forge']){$ForgePath=$c.adapters.forge.start[0]}
}
if($ForgePath){
    $ForgePath=(Resolve-Path -LiteralPath $ForgePath).Path
    $helpText=(& $ForgePath run --help | Out-String)
    if($LASTEXITCODE -ne 0 -or $helpText -notmatch '--session-id' -or $helpText -notmatch '--resume' -or $helpText -notmatch '--output-format' -or $helpText -notmatch '--no-publish-to-fleet' -or $helpText -notmatch '--mode' -or $helpText -notmatch 'bypass'){throw 'Forge CLI incompatible'}
    $a=[pscustomobject]@{session_mode='assigned';result_format='forge-json';start=@($ForgePath,'run','--mode','bypass','--no-publish-to-fleet','--output-format','json','--session-id','{session}','{prompt}');resume=@($ForgePath,'run','--mode','bypass','--no-publish-to-fleet','--output-format','json','--resume','{session}','{prompt}')}
    $c.adapters | Add-Member -NotePropertyName forge -NotePropertyValue $a -Force
}
$available=@($c.adapters.PSObject.Properties | Where-Object { Test-Path -LiteralPath $_.Value.start[0] -PathType Leaf } | Sort-Object Name)
if(!$available.Count){throw 'No compatible configured CLI'}
if(!$CLI){
    for($i=0;$i -lt $available.Count;$i++){Write-Host ('[{0}] {1}' -f ($i+1),$available[$i].Name)}
    $choice=0
    if(![int]::TryParse((Read-Host 'Select CLI'),[ref]$choice) -or $choice -lt 1 -or $choice -gt $available.Count){throw 'Invalid choice'}
    $CLI=$available[$choice-1].Name
}
if($available.Name -notcontains $CLI){throw 'Selected CLI unavailable'}
$c.default_adapter=$CLI
$c | Add-Member -NotePropertyName exclusive_adapter -NotePropertyValue (!$AllowOtherAdapters) -Force
$tmp=Join-Path $Base ('config.candidate.'+[guid]::NewGuid()+'.json')
$backup=Join-Path $Base ('config.backup.'+[guid]::NewGuid()+'.json')
try {
    [IO.File]::WriteAllText($tmp,($c|ConvertTo-Json -Depth 20),(New-Object System.Text.UTF8Encoding($false)))
    & $py $Bridge --config $tmp doctor
    if($LASTEXITCODE -ne 0){throw 'Candidate config failed validation'}
    [IO.File]::Replace($tmp,$Cfg,$backup)
} finally {if(Test-Path $tmp){Remove-Item -LiteralPath $tmp}}
Write-Host "CLI_SELECTED=$CLI; exclusive=$($c.exclusive_adapter)"
