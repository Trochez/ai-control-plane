param(
 [Parameter(Mandatory=$true)][string]$Workspace,
 [ValidatePattern('^[a-zA-Z0-9_-]{1,40}$')][string]$Alias='test',
 [ValidateSet('pax','codex','forge')][string]$DefaultAdapter='pax',
 [string]$ForgePath='',
 [ValidateRange(1,4)][int]$Workers=2,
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
try{& $Py -m unittest -v test_bridge test_research_policy test_multicli; if($LASTEXITCODE -ne 0){throw 'Tests failed'}}finally{Pop-Location}
New-Item -ItemType Directory -Force -Path $Base | Out-Null
foreach($f in @('bridge.py','research_policy.py','test_bridge.py','test_research_policy.py','README.md','start-worker.ps1','start-tunnel.ps1','probe.py','Start-ACP-OneShot.ps1','cli_registry.py','test_multicli.py')){Copy-Item -LiteralPath (Join-Path $PSScriptRoot $f) -Destination $Base -Force}
$Roots=@{};$Roots[$Alias]=$Root
@{enabled=$true;workers=$Workers;timeout_seconds=$TimeoutSeconds;state_dir=(Join-Path $Base 'state');workspaces=$Roots;adapters=$Adapters;default_adapter=$DefaultAdapter;legacy_argv=@($Wsl,'-d','Ubuntu','-u','acpmcp','--exec','/opt/acp-mcp/ai-control-plane-mcp/bin/acp-mcp','serve','stdio')} | ConvertTo-Json -Depth 10 | Set-Content -LiteralPath $Cfg -Encoding UTF8
& $Py (Join-Path $Base 'probe.py') $Cfg
if($LASTEXITCODE -ne 0){Remove-Item -LiteralPath $Cfg;throw 'Discovery failed; policy disabled'}
Write-Host "INSTALL_PASS: $Base"
