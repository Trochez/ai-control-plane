param([ValidateSet('serve','status','fire','deliver')][string]$Mode = 'serve')
$ErrorActionPreference = 'Stop'
$State = Join-Path $env:LOCALAPPDATA 'ACP-Events-Probe-R1'
New-Item -ItemType Directory -Path $State -Force | Out-Null
$Python = (Get-Command python.exe -CommandType Application | Select-Object -First 1).Source
$Probe = Join-Path $PSScriptRoot 'events_probe_r1.py'
& $Python -B $Probe --db (Join-Path $State 'probe.sqlite3') --probe-id e9af8ae178b6ca4e966b64f256b3b94c $Mode
exit $LASTEXITCODE
