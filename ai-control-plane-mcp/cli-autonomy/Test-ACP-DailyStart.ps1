[CmdletBinding()]
param(
    [ValidatePattern('^[A-Za-z0-9_-]{1,80}$')][string]$TunnelProfile = 'pax-nvidia',
    [string]$Distro = 'Ubuntu'
)
$ErrorActionPreference = 'Stop'
$script:Ready = $true
function Result([string]$Name,[bool]$Pass,[string]$Detail) {
    if (-not $Pass) { $script:Ready = $false }
    $state = if ($Pass) { 'PASS' } else { 'PENDING' }
    Write-Output ("{0}={1}: {2}" -f $Name,$state,$Detail)
}
function Invoke-Wsl([string[]]$Arguments) {
    $out = @(& $script:WslExe @Arguments 2>&1)
    $code = $LASTEXITCODE
    return @{ Code=$code; Text=(@($out | ForEach-Object { [string]$_ }) -join "`n") }
}
try { $script:WslExe = (Get-Command wsl.exe -ErrorAction Stop).Source } catch {
    Result 'WSL' $false 'wsl.exe unavailable'; Write-Output 'DAILY_START_READY=PENDING'; exit 2
}
$cli = '/opt/acp-mcp/ai-control-plane-mcp/bin/acp-mcp'
$check = Invoke-Wsl @('-d',$Distro,'-u','acpmcp','--exec','test','-x',$cli)
if ($check.Code -ne 0) { Result 'GATEWAY_CLI' $false 'absolute executable absent or not executable under acpmcp'; Write-Output 'DAILY_START_READY=PENDING'; exit 2 }
$doctor = Invoke-Wsl @('-d',$Distro,'-u','acpmcp','--exec',$cli,'doctor')
Result 'WSL_GATEWAY_CONFIG' ($doctor.Code -eq 0 -and $doctor.Text -match 'state_dir') 'actual installed gateway doctor'
$self = Invoke-Wsl @('-d',$Distro,'-u','acpmcp','--exec',$cli,'selfcheck')
Result 'WSL_GATEWAY_SELF_CHECK' ($self.Code -eq 0 -and $self.Text -match 'SELF_CHECK=PASS') 'installed gateway selfcheck'
$base = Join-Path $env:LOCALAPPDATA 'ACP-CLI-Autonomy-v2'
$cfgPath = Join-Path $base 'config.json'
$bridge = Join-Path $base 'bridge.py'
$probe = Join-Path $base 'probe.py'
$pin = Join-Path $base 'worker-python.path'
$pyCmd = $null
if (Test-Path -LiteralPath $pin -PathType Leaf) { $pythonPath = (Get-Content -LiteralPath $pin -Raw).Trim(); if (Test-Path -LiteralPath $pythonPath -PathType Leaf) { $pyCmd = @{ Source=$pythonPath } } }
if (-not $pyCmd -or -not (Test-Path -LiteralPath $cfgPath) -or -not (Test-Path -LiteralPath $bridge) -or -not (Test-Path -LiteralPath $probe)) {
    Result 'LOCAL_INSTALL' $false 'required Python, config, bridge or probe missing'
} else {
    $cfg = Get-Content -LiteralPath $cfgPath -Raw | ConvertFrom-Json
    $discovery = @(& $pyCmd.Source $probe $cfgPath 2>&1); $discoveryCode = $LASTEXITCODE
    Result 'MCP_DISCOVERY' ($discoveryCode -eq 0 -and $discovery -contains 'MCP_DISCOVERY_PASS: 65') 'required 65-tool discovery'
    $doctorLines = @(& $pyCmd.Source $bridge --config $cfgPath doctor 2>&1); $doctorCode = $LASTEXITCODE
    $jd=$null
    if ($doctorCode -eq 0) { $json=$doctorLines | Where-Object { $_ -match '^\s*\{' } | Select-Object -Last 1; if ($json) { try {$jd=$json|ConvertFrom-Json} catch {} } }
    $worker=$false
    if ($jd) { $worker=($jd.worker_alive -eq $true -and $jd.worker_identity.verified -eq $true) }
    Result 'WORKER' $worker 'existing heartbeat and identity; read-only; health contract remains unverified'
    Result 'EXISTING_COMPONENT_STATE' $false 'stable check-only worker/tunnel combined health contract is not defined here'
    $forge=$false
    if ($cfg.adapters.PSObject.Properties['forge']) { $forge=$true; foreach ($kind in @('start','resume')) { $argv=@($cfg.adapters.forge.$kind); $i=[array]::IndexOf($argv,'--mode'); if ($i -lt 0 -or $i+1 -ge $argv.Count -or $argv[$i+1] -ne 'bypass') {$forge=$false} } }
    Result 'FORGE_FULL' $forge 'Forge start/resume mode inspection'
    $provider=$false
    if ($cfg.provider_probe -and $cfg.provider_probe.command) { $pp=Get-Command $cfg.provider_probe.command -ErrorAction SilentlyContinue; if ($pp) { try { & $pp.Source @($cfg.provider_probe.arguments); $provider=($LASTEXITCODE -eq 0) } catch {} } }
    Result 'PROVIDER_PROBE' $provider 'configured provider probe required'
    $profilePath=Join-Path (Join-Path $env:APPDATA 'tunnel-client') ($TunnelProfile+'.yaml'); $profile=Test-Path -LiteralPath $profilePath -PathType Leaf
    Result 'TUNNEL_PROFILE' $profile (if($profile){$TunnelProfile}else{'selected profile missing'})
    $tp=@(Get-CimInstance Win32_Process | Where-Object {$_.Name -ieq 'tunnel-client.exe'})
    $tunnel=$false
    if ($tp.Count -eq 1) { $tunnel=$tp[0].CommandLine -match ('--profile\s+'+[regex]::Escape($TunnelProfile)+'(\s|$)') }
    Result 'TUNNEL_PROCESS' $tunnel 'exactly one process using selected profile'
    if ($tp.Count -eq 0) { Result 'TUNNEL_HEALTH' $false 'tunnel absent; no start attempted' }
    elseif (-not $tunnel) { Result 'TUNNEL_HEALTH' $false 'process does not match selected profile' }
    else { Result 'TUNNEL_HEALTH' $false 'remote route acceptance is unverified' }
    $stateCheck=Invoke-Wsl @('-d',$Distro,'-u','acpmcp','--exec',$cli,'admin','pending')
    Result 'DURABLE_STATE_READ_ONLY' ($stateCheck.Code -eq 0) 'admin pending read-only diagnostic; output intentionally not exposed'
    Result 'DURABLE_RECOVERY_HEALTH' $false 'no supported read-only durable recovery health report in installed CLI'
    $processList=Invoke-Wsl @('-d',$Distro,'-u','acpmcp','--exec','ps','-eo','pid=,args=')
    $duplicates=@($processList.Text -split "`n" | Where-Object {$_ -match '/opt/acp-mcp/ai-control-plane-mcp/bin/acp-mcp\s+serve\s+(stdio|http)'})
    Result 'WSL_GATEWAY_PROCESS_COUNT' ($processList.Code -eq 0 -and $duplicates.Count -le 1) 'visible gateway process inventory; hidden processes cannot be certified from Windows'
}
Result 'REMOTE_ACCEPTANCE' $false 'client handshake and read-only remote call not established by this local check'
Write-Output 'DAILY_START_READY=PENDING'
exit 2
