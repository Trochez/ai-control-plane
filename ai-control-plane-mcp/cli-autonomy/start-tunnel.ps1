[CmdletBinding()]
param([ValidatePattern('^[A-Za-z0-9_-]{1,80}$')][string]$TunnelProfile)
$ErrorActionPreference='Stop'
. (Join-Path $PSScriptRoot 'ACP-TunnelProfile.ps1')
$Base=Join-Path $env:LOCALAPPDATA 'ACP-CLI-Autonomy-v2'
$selected=Get-ACPTunnelProfilePath $Base $env:APPDATA
if ($TunnelProfile -and $TunnelProfile -cne $selected.Profile) { throw 'Tunnel profile argument differs from ACP persistent selection; refusing startup.' }
$TunnelProfile=$selected.Profile
$Base=Join-Path $env:LOCALAPPDATA 'ACP-CLI-Autonomy-v2'
$pin=Join-Path $Base 'worker-python.path'
$Py=if(Test-Path -LiteralPath $pin){(Get-Content -LiteralPath $pin -Raw).Trim()}else{(Get-Command python.exe).Source}
if(!(Test-Path -LiteralPath $Py -PathType Leaf)){throw 'Configured worker Python executable is missing.'}
$TC=(Get-Command tunnel-client.exe).Source
if(Get-Process tunnel-client -ErrorAction SilentlyContinue){throw 'Stop existing tunnel first; no duplicate tunnel clients.'}
if(-not $env:CONTROL_PLANE_API_KEY){throw 'Use the local terminal that already has the existing tunnel runtime key loaded.'}
$env:MCP_COMMAND='"{0}" "{1}" --config "{2}" serve' -f $Py.Replace('\','/'),(Join-Path $Base 'bridge.py').Replace('\','/'),(Join-Path $Base 'config.json').Replace('\','/')
try{
 & $TC doctor --profile $TunnelProfile --explain
 if($LASTEXITCODE -ne 0){throw 'Tunnel doctor failed'}
 & $TC run --profile $TunnelProfile
 $tunnelExitCode=$LASTEXITCODE
}finally{Remove-Item Env:MCP_COMMAND -ErrorAction SilentlyContinue}
exit $tunnelExitCode
