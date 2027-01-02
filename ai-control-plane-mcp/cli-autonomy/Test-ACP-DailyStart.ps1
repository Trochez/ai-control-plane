[CmdletBinding()]
param(
    [Parameter(Mandatory=$true)][ValidatePattern('^[A-Za-z0-9_-]{1,80}$')][string]$TunnelProfile,
    [ValidatePattern('^[A-Za-z0-9_.-]{1,80}$')][string]$Distro='Ubuntu',
    [ValidateRange(0,65535)][int]$ProviderPort=0,
    [ValidateSet(0,39,41,42,44,45,46,47,48,49,50,52,54,55,56,57,60,61,62,63,64,65)][int]$ExpectedTools=65,
    [switch]$Elevated
)
$ErrorActionPreference='Stop'
$script:Ready=$true
function Result([string]$Name,[bool]$Pass,[string]$Detail) {
    if (!$Pass) { $script:Ready=$false }
    $state=if($Pass){'PASS'}else{'PENDING'}
    Write-Output ("{0}={1}: {2}" -f $Name,$state,$Detail)
}
try {
    $base=Join-Path $env:LOCALAPPDATA 'ACP-CLI-Autonomy-v2'
    . (Join-Path $base 'ACP-DailyHealth.ps1')
    $wsl=(Get-Command wsl.exe -ErrorAction Stop).Source
    $cli='/opt/acp-mcp/ai-control-plane-mcp/bin/acp-mcp'
    $check=Invoke-ACPProbe $wsl @('-d',$Distro,'-u','acpmcp','--exec','test','-x',$cli)
    Result 'GATEWAY_CLI' ($check.Code -eq 0) 'absolute executable under acpmcp'
    $pin=Join-Path $base 'worker-python.path'
    $python=(Get-Content -LiteralPath $pin -Raw).Trim()
    $cfgPath=Join-Path $base 'config.json'
    $bridge=Join-Path $base 'bridge.py'; $probe=Join-Path $base 'probe.py'
    foreach ($f in @($python,$cfgPath,$bridge,$probe)) { if (!(Test-Path -LiteralPath $f -PathType Leaf)) { throw 'Required installed component missing' } }
    $cfg=Get-Content -LiteralPath $cfgPath -Raw | ConvertFrom-Json
    $d=Invoke-ACPProbe $python @($probe,$cfgPath)
    Result 'GATEWAY_RPC' ($d.Code -eq 0 -and $d.Lines -contains 'GATEWAY_RPC=PASS') 'actual configured gateway through the combined bridge'
    Result 'MCP_DISCOVERY' ($d.Code -eq 0 -and $ExpectedTools -eq 65 -and $d.Lines -contains 'MCP_DISCOVERY_PASS: 65') '65-tool daily profile'
    $d=Invoke-ACPProbe $python @($bridge,'--config',$cfgPath,'doctor')
    if ($d.Code -ne 0) { throw 'Bridge doctor failed' }
    $jd=($d.Lines -join [Environment]::NewLine) | ConvertFrom-Json
    Result 'WORKER' ($jd.worker_alive -eq $true -and $jd.worker_identity.verified -eq $true -and (!$Elevated -or $jd.worker_identity.elevated -eq $true)) 'heartbeat, identity and requested elevation'
    Result 'GUARDIAN' ((Get-ACPGuardianCount $base) -eq 1) 'one ACP worker guardian'
    $forge=($jd.default_adapter -eq 'forge' -and $jd.available_adapters -contains 'forge' -and $null -ne $cfg.adapters.PSObject.Properties['forge'])
    if ($forge) { foreach ($kind in @('start','resume')) { $argv=@($cfg.adapters.forge.$kind); $i=[array]::IndexOf($argv,'--mode'); if ($i -lt 0 -or $i+1 -ge $argv.Count -or $argv[$i+1] -ne 'bypass' -or @($argv|Where-Object {$_ -eq '--mode'}).Count -ne 1) {$forge=$false} } }
    Result 'FORGE_FULL' $forge 'Forge available, selected and Full templates'
    $provider=$false
    if ($ProviderPort -gt 0) { $provider=Test-NetConnection localhost -Port $ProviderPort -InformationLevel Quiet -WarningAction SilentlyContinue }
    Result 'PROVIDER_TCP' $provider 'explicit loopback port only; not inference acceptance'
    $profilePath=Join-Path (Join-Path $env:APPDATA 'tunnel-client') ($TunnelProfile+'.yaml')
    Result 'TUNNEL_PROFILE' ((Test-Path -LiteralPath $profilePath -PathType Leaf) -and (Get-ACPTunnelIdentity $TunnelProfile).Match) 'existing exact run process and selected profile'
    Result 'DURABLE_BLOCKED_WORKSPACES' (@($jd.blocked_workspaces).Count -eq 0) 'bridge doctor; not a durable delivery certification'
    Write-Output ('JOBS_RUNNING='+$jd.running+' JOBS_PENDING='+$jd.pending)
    if ($script:Ready) { Write-Output 'DAILY_LOCAL_READY=PASS' } else { Write-Output 'DAILY_LOCAL_READY=PENDING' }
    Write-Output 'DAILY_START_READY=PENDING_REMOTE'
    if (!$script:Ready) { exit 2 }
    exit 0
} catch {
    Write-Output ('DAILY_LOCAL_READY=FAIL ('+$_.Exception.GetType().Name+')')
    Write-Output 'DAILY_START_READY=PENDING_REMOTE'
    exit 1
}
