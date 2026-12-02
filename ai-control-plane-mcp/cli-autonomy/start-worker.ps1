$ErrorActionPreference='Stop'
$Base=Join-Path $env:LOCALAPPDATA 'ACP-CLI-Autonomy-v2'
$Py=(Get-Command python.exe).Source
& $Py (Join-Path $Base 'bridge.py') --config (Join-Path $Base 'config.json') worker
