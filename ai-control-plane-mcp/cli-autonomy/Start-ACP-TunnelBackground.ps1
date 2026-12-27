[CmdletBinding()]
param([ValidatePattern('^[A-Za-z0-9_-]{1,80}$')][string]$TunnelProfile = 'pax-nvidia')
$ErrorActionPreference='Stop'
$cfg = Get-Content -Raw -LiteralPath (Join-Path $PSScriptRoot 'config.json') | ConvertFrom-Json
$state = $cfg.state_dir
New-Item -ItemType Directory -Path $state -Force | Out-Null
$log = Join-Path $state 'tunnel-background.log'
try {
    & (Join-Path $PSScriptRoot 'start-tunnel.ps1') -TunnelProfile $TunnelProfile *> $log
    exit $LASTEXITCODE
} catch {
    # No runtime key or arbitrary command line in diagnostics.
    Add-Content -LiteralPath $log -Value ('Tunnel launcher failed: ' + $_.Exception.GetType().Name)
    exit 1
}
