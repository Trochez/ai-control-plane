# Current snapshot update. Run locally only after draining and stopping ACP.
[CmdletBinding()]
param([switch]$Apply)
$ErrorActionPreference='Stop'
$Base=Join-Path $env:LOCALAPPDATA 'ACP-CLI-Autonomy-v2'
$Cfg=Join-Path $Base 'config.json'
if(!(Test-Path -LiteralPath $Cfg)){throw 'Existing installation required; use install.ps1 for a fresh install.'}
$manifest=Get-Content -Raw (Join-Path $PSScriptRoot '..\installed-source-manifest.json') | ConvertFrom-Json
$prefix='ai-control-plane-mcp/cli-autonomy/'
$files=@($manifest.files.PSObject.Properties | Where-Object {$_.Name.StartsWith($prefix) -and $_.Name.Substring($prefix.Length) -notmatch '/'})
foreach($f in $files){
 $name=$f.Name.Substring($prefix.Length)
 $src=Join-Path $PSScriptRoot $name
 if((Get-FileHash -Algorithm SHA256 -LiteralPath $src).Hash.ToLowerInvariant() -ne $f.Value){throw "Source hash mismatch: $name"}
}
Write-Host "PAYLOAD_HASHES_PASS: $($files.Count)"
if(!$Apply){Write-Host 'CHECK ONLY. Drain all jobs and pending deliveries, stop the worker and tunnel, then rerun with -Apply.';return}
if(Get-Process tunnel-client -ErrorAction SilentlyContinue){throw 'Stop tunnel first.'}
$active=Get-CimInstance Win32_Process | Where-Object {$_.Name -match '^python(w)?\.exe$' -and $_.CommandLine -and $_.CommandLine.IndexOf($Base,[StringComparison]::OrdinalIgnoreCase) -ge 0}
if($active){throw 'Stop ACP Python processes first.'}
if((Read-Host 'Confirm queues drained, pending deliveries reviewed, and configuration backed up. Type APPLY_ACP_65') -cne 'APPLY_ACP_65'){throw 'Cancelled'}
$backup=Join-Path $Base ('release-backup-'+[Guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $backup | Out-Null
$done=@()
try{
 foreach($f in $files){
  $name=$f.Name.Substring($prefix.Length);$dst=Join-Path $Base $name
  if(Test-Path -LiteralPath $dst){Copy-Item -LiteralPath $dst -Destination $backup}
  $done+=@($name)
  Copy-Item -LiteralPath (Join-Path $PSScriptRoot $name) -Destination $dst -Force
  if((Get-FileHash -Algorithm SHA256 -LiteralPath $dst).Hash.ToLowerInvariant() -ne $f.Value){throw "Installed hash mismatch: $name"}
 }
 Write-Host "APPLY_PASS; backup=$backup; config and state untouched. Restart locally."
}catch{
 foreach($name in $done){$old=Join-Path $backup $name;$dst=Join-Path $Base $name;if(Test-Path -LiteralPath $old){Copy-Item -LiteralPath $old -Destination $dst -Force}else{Remove-Item -LiteralPath $dst -ErrorAction SilentlyContinue}}
 throw
}
