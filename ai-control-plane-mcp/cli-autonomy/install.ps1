param(
 [Parameter(Mandatory=$true)][string]$Workspace,
 [ValidatePattern('^[a-zA-Z0-9_-]{1,40}$')][string]$Alias='test',
 [ValidateSet('pax','codex','forge')][string]$DefaultAdapter='pax',
 [string]$ForgePath='',
 [ValidateRange(1,2147483647)][int]$Workers=2,
 [switch]$FixedWorkers,
 [switch]$InstallDependencies,
 [ValidateRange(10,7200)][int]$TimeoutSeconds=1800,
 [string]$TempDir = '',
 [switch]$EnableAutonomousAgents
)
$ErrorActionPreference='Stop'
# Fail before any installation changes if a shipped PowerShell script is malformed.
foreach ($name in @('install.ps1','Update-ACP-Research.ps1','Update-ACP-22-OneShot.ps1','Start-ACP-OneShot.ps1','start-worker.ps1','start-tunnel.ps1','Update-ACP-ForgeFull.ps1')) {
    $tokens = $null
    $parseErrors = $null
    [void][System.Management.Automation.Language.Parser]::ParseFile((Join-Path $PSScriptRoot $name), [ref]$tokens, [ref]$parseErrors)
    if ($parseErrors.Count -gt 0) { throw ($name + ': ' + ($parseErrors -join '; ')) }
}
Write-Host 'POWERSHELL_PREFLIGHT=PASS'
$env:PYTHONUTF8='1'
$env:PYTHONIOENCODING='utf-8'
if ($TempDir) {
 New-Item -ItemType Directory -Path $TempDir -Force | Out-Null
 $env:TEMP=$TempDir; $env:TMP=$TempDir
}
if (-not $EnableAutonomousAgents) { throw 'Local operator must explicitly enable agent jobs after reviewing README.md.' }
$Py=(Get-Command python.exe).Source
$Wsl="$env:SystemRoot\System32\wsl.exe"
& $Py -c "import psutil"
if($LASTEXITCODE -ne 0){
 if(-not $InstallDependencies){throw 'psutil is required for adaptive admission; rerun with -InstallDependencies or install it in this Python environment.'}
 & $Py -m pip install 'psutil>=5.9,<8'
 if($LASTEXITCODE -ne 0){throw 'psutil install failed'}
}
$Base=Join-Path $env:LOCALAPPDATA 'ACP-CLI-Autonomy-v2'
$Cfg=Join-Path $Base 'config.json'
if(Test-Path $Cfg){throw 'Existing configuration found; stop and review instead of overwriting.'}
$Root=(Resolve-Path -LiteralPath $Workspace).Path
$Adapters=@{}
$Pax=Get-Command pax.exe -ErrorAction SilentlyContinue
if($Pax){
 $Help=(& $Pax.Source --help | Out-String)
 if($LASTEXITCODE -eq 0 -and $Help -match '--session-id' -and $Help -match '--resume'){
  $Adapters.pax=@{session_mode='assigned';start=@($Pax.Source,'--session-id','{session}','-p','{prompt}');resume=@($Pax.Source,'--resume','{session}','-p','{prompt}')}
 }
}
$Codex=Get-Command codex.exe -ErrorAction SilentlyContinue
if($Codex){
 $Help=(& $Codex.Source exec --help | Out-String)
 if($LASTEXITCODE -eq 0 -and $Help -match '--json' -and $Help -match 'resume'){
  $Adapters.codex=@{session_mode='jsonl';start=@($Codex.Source,'exec','--json','--sandbox','workspace-write','{prompt}');resume=@($Codex.Source,'exec','resume','--json','{session}','{prompt}')}
 }
}
$Forge=if($ForgePath){(Resolve-Path -LiteralPath $ForgePath).Path}else{(Get-Command forge.exe -ErrorAction SilentlyContinue).Source}
if($Forge){
 $Help=(& $Forge run --help | Out-String)
 if($LASTEXITCODE -eq 0 -and $Help -match '--session-id' -and $Help -match '--resume' -and $Help -match '--output-format' -and $Help -match '--no-publish-to-fleet' -and $Help -match '--mode' -and $Help -match 'bypass'){
  $Adapters.forge=@{session_mode='assigned';result_format='forge-json';start=@($Forge,'run','--mode','bypass','--no-publish-to-fleet','--output-format','json','--session-id','{session}','{prompt}');resume=@($Forge,'run','--mode','bypass','--no-publish-to-fleet','--output-format','json','--resume','{session}','{prompt}')}
 }
}
if(-not $Adapters.ContainsKey($DefaultAdapter)){throw 'Default CLI not detected or incompatible; configure a native executable explicitly.'}
& $Wsl -d Ubuntu -u acpmcp --exec /opt/acp-mcp/ai-control-plane-mcp/bin/acp-mcp selfcheck
if($LASTEXITCODE -ne 0){throw 'Legacy MCP selfcheck failed'}
Push-Location $PSScriptRoot
try{& $Py -m unittest -v discover -p 'test_*.py'; if($LASTEXITCODE -ne 0){throw 'Tests failed'}}finally{Pop-Location}
New-Item -ItemType Directory -Force -Path $Base | Out-Null
foreach($f in @('bridge.py','research_policy.py','test_bridge.py','test_research_policy.py','README.md','start-worker.ps1','start-tunnel.ps1','probe.py','Start-ACP-OneShot.ps1','cli_registry.py','test_multicli.py','adaptive_policy.py','adaptive_resources.py','adaptive_schema.py','adaptive_admission.py','adaptive_graph.py','adaptive_dag.py','adaptive_safety.py','adaptive_gpu.py','adaptive_lifecycle.py','adapter_preference.py','adaptive_cancel.py','acp_unit_progress.py','scheduler_snapshot.py','eta_calibration.py','inactivity_watchdog.py','checkpoint_contract.py','recovery_fixture.py','recovery_controller.py','progress_plan.py','test_progress_plan.py','provider_groups.py','test_provider_groups.py','test_checkpoint_contract.py','test_recovery_fixture.py','test_recovery_mcp.py','test_adaptive_resources.py','test_adaptive_gpu.py','queue_eta_calibration.py','test_queue_eta_calibration.py','batch_events.py','batch_dispatch.py','normal_batches.py','normal_chat_resume.py','monitor_compact.py','test_normal_batches.py','test_normal_stdio.py','normal_ui.py','normal_batch_watch.html','normal_chat_notice.py','test_normal_ui.py','test_adaptive_graph.py','test_adaptive_dag.py','test_adaptive_safety.py','test_adaptive_lifecycle.py','test_adapter_preference.py','test_adaptive_cancel.py','test_acp_unit_progress.py','test_scheduler_snapshot.py','test_eta_calibration.py','test_monitor_live.py','test_adaptive_integration.py','test_inactivity_watchdog.py','test_worker_resilience.py','ADAPTIVE-CORE.md','ADAPTIVE-V241.md','ADAPTIVE-V242.md','ADAPTIVE-V243.md','ADAPTIVE-V244.md','ADAPTIVE-V245.md','ADAPTIVE-V246.md','ADAPTIVE-V248.md','monitor_adaptive.py','accept_adaptive_native.py','benchmark_adaptive.py')){Copy-Item -LiteralPath (Join-Path $PSScriptRoot $f) -Destination $Base -Force}
$Roots=@{};$Roots[$Alias]=$Root
$Config=@{enabled=$true;workers=$Workers;timeout_seconds=$TimeoutSeconds;state_dir=(Join-Path $Base 'state');workspaces=$Roots;adapters=$Adapters;default_adapter=$DefaultAdapter;legacy_argv=@($Wsl,'-d','Ubuntu','-u','acpmcp','--exec','/opt/acp-mcp/ai-control-plane-mcp/bin/acp-mcp','serve','stdio')}
if(-not $FixedWorkers){$Config.adaptive_scheduler=@{enabled=$true;minimum=$Workers;maximum=$null;cpu_percent=85;ram_percent=80;reserve_cores=2;reserve_ram=4294967296;reserve_disk=2147483648;up_cooldown=10;down_cooldown=120}}
$Config | ConvertTo-Json -Depth 10 | Set-Content -LiteralPath $Cfg -Encoding UTF8
& $Py (Join-Path $Base 'probe.py') $Cfg
if($LASTEXITCODE -ne 0){Remove-Item -LiteralPath $Cfg;throw 'Discovery failed; policy disabled'}
Write-Host "INSTALL_PASS: $Base"
