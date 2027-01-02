# Foreground invocation is supported for local maintenance; normal startup uses WScript.
$ErrorActionPreference = 'Stop'
$base = $PSScriptRoot
$pin = Join-Path $base 'worker-python.path'
$python = if (Test-Path -LiteralPath $pin) { (Get-Content -LiteralPath $pin -Raw).Trim() } else { (Get-Command python.exe -ErrorAction Stop).Source }
if (!(Test-Path -LiteralPath $python -PathType Leaf)) { throw 'Configured worker Python executable is missing.' }
$env:PYTHONUTF8 = '1'
$env:PYTHONIOENCODING = 'utf-8'
Remove-Item Env:CONTROL_PLANE_API_KEY -ErrorAction SilentlyContinue
& $python (Join-Path $base 'acp_worker_supervisor.py') (Join-Path $base 'config.json')
exit $LASTEXITCODE
