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
 if($name -like '*.ps1'){
  $tokens=$null;$parseErrors=$null
  [void][System.Management.Automation.Language.Parser]::ParseFile($src,[ref]$tokens,[ref]$parseErrors)
  if(@($parseErrors).Count){throw "PowerShell parser errors: $name"}
 }
}
Write-Host "PAYLOAD_HASHES_PASS: $($files.Count)"
if(!$Apply){Write-Host 'CHECK ONLY. Drain jobs and pending deliveries; stop the supervisor, worker and tunnel, then rerun with -Apply.';return}
. (Join-Path $PSScriptRoot 'ACP-WorkerTask.ps1')
function Assert-Stopped {
 if(Get-Process tunnel-client -ErrorAction SilentlyContinue){throw 'Stop tunnel first.'}
 $active=Get-CimInstance Win32_Process | Where-Object {
  $_.Name -match '^(python(w)?|powershell|pwsh|wscript)\.exe$' -and $_.CommandLine -and
  $_.CommandLine.IndexOf($Base,[StringComparison]::OrdinalIgnoreCase) -ge 0 -and
  $_.CommandLine -match 'bridge\.py|acp_worker_supervisor\.py|Watch-ACP-Worker\.ps1|Launch-ACP-Background\.vbs|start-worker\.ps1|start-tunnel\.ps1|Start-ACP-TunnelBackground\.ps1'
 }
 if($active){throw 'Stop ACP supervisor, worker and tunnel launchers first. Do not terminate active jobs.'}
 if(@(Get-ACPWorkerTasks | Where-Object {$_.State -in @('Running','Queued')}).Count){throw 'Stop scheduled ACP worker tasks first.'}
}
$tasks=@(Get-ACPWorkerTasks)
foreach($task in $tasks){Assert-ACPWorkerTask $task $Base}
if(@($tasks | Where-Object {$_.TaskName -eq 'ACP-Worker-Kick'}).Count -and !@($tasks | Where-Object {$_.TaskName -eq 'ACP-Worker-Elevated'}).Count){throw 'Legacy Kick has no elevated primary task. Review locally.'}
if(@($tasks|Where-Object {$_.Principal.RunLevel -eq 'Highest'}).Count){
 $identity=[Security.Principal.WindowsIdentity]::GetCurrent()
 $principal=New-Object Security.Principal.WindowsPrincipal($identity)
 if(!$principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)){throw 'Migrating an existing elevated task requires local Administrator PowerShell.'}
}
Assert-Stopped
if((Read-Host 'Confirm queues drained, pending deliveries reviewed, and configuration backed up. Type APPLY_ACP_65') -cne 'APPLY_ACP_65'){throw 'Cancelled'}
$backup=Join-Path $Base ('release-backup-'+[Guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $backup | Out-Null
$pin=Join-Path $Base 'worker-python.path'
$pinAdded=$false
$done=@();$disabled=@();$changed=@();$rollbackFailed=$false
try{
 # Fence scheduled launches during the copy. Re-check after fencing, before writes.
 foreach($task in $tasks){
  Export-ScheduledTask -TaskName $task.TaskName -TaskPath $task.TaskPath | Set-Content -LiteralPath (Join-Path $backup ($task.TaskName+'.xml')) -Encoding Unicode
  if($task.State -ne 'Disabled'){
   Disable-ScheduledTask -TaskName $task.TaskName -TaskPath $task.TaskPath | Out-Null
   $disabled+=@($task)
  }
 }
 Assert-Stopped
 if(!(Test-Path -LiteralPath $pin)){
  $python=(Get-Command python.exe -ErrorAction Stop).Source
  $python | Set-Content -LiteralPath $pin -Encoding UTF8
  $pinAdded=$true
 }
 if(!(Test-Path -LiteralPath (Get-Content -LiteralPath $pin -Raw).Trim() -PathType Leaf)){throw 'Configured worker Python executable missing.'}
 foreach($f in $files){
  $name=$f.Name.Substring($prefix.Length);$dst=Join-Path $Base $name
  if(Test-Path -LiteralPath $dst){Copy-Item -LiteralPath $dst -Destination $backup}
  $done+=@($name)
  Copy-Item -LiteralPath (Join-Path $PSScriptRoot $name) -Destination $dst -Force
  if((Get-FileHash -Algorithm SHA256 -LiteralPath $dst).Hash.ToLowerInvariant() -ne $f.Value){throw "Installed hash mismatch: $name"}
 }
 # Replace action only; preserve trigger, account, elevation, settings and disabled Kick.
 if($tasks.Count){
  foreach($task in $tasks){
   $mode=if($task.TaskName -eq 'ACP-Worker-Kick'){'kick'}else{'worker'}
   $action=New-ACPWorkerAction -Base $Base -Mode $mode
   Set-ScheduledTask -TaskName $task.TaskName -TaskPath $task.TaskPath -Action $action | Out-Null
   $changed+=@($task)
  }
 }
 foreach($task in $disabled){Enable-ScheduledTask -TaskName $task.TaskName -TaskPath $task.TaskPath | Out-Null}
 Write-Host "APPLY_PASS; backup=$backup; config and state untouched; existing task enablement preserved. Restart locally and verify."
}catch{
 $failure=$_
 # Tasks may already have been re-enabled; fence them before restoring old bytes.
 foreach($task in $disabled){
  try {Disable-ScheduledTask -TaskName $task.TaskName -TaskPath $task.TaskPath -ErrorAction Stop | Out-Null} catch {$rollbackFailed=$true}
 }
 try{Assert-Stopped}catch{$rollbackFailed=$true}
 if(!$rollbackFailed){
  foreach($task in $changed){
   try {Set-ScheduledTask -TaskName $task.TaskName -TaskPath $task.TaskPath -Action $task.Actions -ErrorAction Stop | Out-Null} catch {$rollbackFailed=$true}
  }
  foreach($name in $done){
   try{
    $old=Join-Path $backup $name;$dst=Join-Path $Base $name
    if(Test-Path -LiteralPath $old){Copy-Item -LiteralPath $old -Destination $dst -Force}else{Remove-Item -LiteralPath $dst -Force -ErrorAction Stop}
   }catch{$rollbackFailed=$true}
  }
 }
 if(!$rollbackFailed -and $pinAdded){
  try{Remove-Item -LiteralPath $pin -Force -ErrorAction Stop}catch{$rollbackFailed=$true}
 }
 if(!$rollbackFailed){
  foreach($task in $disabled){
   try {Enable-ScheduledTask -TaskName $task.TaskName -TaskPath $task.TaskPath -ErrorAction Stop | Out-Null} catch {$rollbackFailed=$true}
  }
 }
 if($rollbackFailed){throw "Update failed; automatic rollback incomplete. Keep ACP stopped and recover from $backup locally. $($failure.Exception.GetType().Name)"}
 throw $failure
}
