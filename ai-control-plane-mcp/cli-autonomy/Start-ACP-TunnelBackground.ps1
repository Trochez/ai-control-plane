[CmdletBinding()]
param([ValidatePattern('^[A-Za-z0-9_-]{1,80}$')][string]$TunnelProfile)
$ErrorActionPreference='Stop'
. (Join-Path $PSScriptRoot 'ACP-TunnelProfile.ps1')
$selected=Get-ACPTunnelProfilePath (Join-Path $env:LOCALAPPDATA 'ACP-CLI-Autonomy-v2') $env:APPDATA
if ($TunnelProfile -and $TunnelProfile -cne $selected.Profile) { throw 'Tunnel profile argument differs from ACP persistent selection; refusing startup.' }
$TunnelProfile=$selected.Profile
$cfg = Get-Content -Raw -LiteralPath (Join-Path $PSScriptRoot 'config.json') | ConvertFrom-Json
$state = $cfg.state_dir
New-Item -ItemType Directory -Path $state -Force | Out-Null
$log = Join-Path $state 'tunnel-background.log'
try {
    # Windows PowerShell 5.1 can turn native stderr into RemoteException
    # when an enclosing PowerShell invocation redirects *> under Stop.
    # Redirect at the OS process boundary instead; keep both streams separate.
    $shell = Join-Path $PSHOME 'powershell.exe'
    $script = Join-Path $PSScriptRoot 'start-tunnel.ps1'
    $arguments = '-NoProfile -NonInteractive -WindowStyle Hidden -File "' + $script + '"'
    if ($TunnelProfile) { $arguments += ' -TunnelProfile ' + $TunnelProfile }
    $process = Start-Process -FilePath $shell -ArgumentList $arguments -WorkingDirectory $PSScriptRoot -WindowStyle Hidden -RedirectStandardOutput (Join-Path $state 'tunnel-background.out.log') -RedirectStandardError (Join-Path $state 'tunnel-background.err.log') -Wait -PassThru
    Add-Content -LiteralPath $log -Value ('Tunnel launcher exited: ' + $process.ExitCode)
    exit $process.ExitCode
} catch {
    # No runtime key or arbitrary command line in diagnostics.
    Add-Content -LiteralPath $log -Value ('Tunnel launcher failed: ' + $_.Exception.GetType().Name)
    exit 1
}
