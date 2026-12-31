# Windows PowerShell 5.1 / PowerShell 7. Requires installed ACP CLI autonomy.
[CmdletBinding()]
param(
    [ValidatePattern('^[A-Za-z0-9_-]{1,40}$')][string]$Workspace = 'test',
    [ValidateRange(0,65535)][int]$ProviderPort = 0,
    [ValidateRange(15,180)][int]$StartupTimeoutSeconds = 45,
    [string]$TempDir = '',
    [ValidateSet(0,39,41,42,44,45,46,47,48,49,50,52,54,55,56,57,60,61,62,63,64,65)][int]$ExpectedTools = 0,
    [string]$CLI = '',
    [switch]$ChooseCLI,
    [switch]$SelectOnly,
    [string]$ForgePath = '',
    [switch]$RequireResearchGrant,
    [switch]$Elevated,
    [ValidatePattern('^[A-Za-z0-9_-]{1,80}$')][string]$TunnelProfile,
    [switch]$NonInteractive,
    [switch]$VisibleConsoles
)
$ErrorActionPreference = 'Stop'
$Base = Join-Path $env:LOCALAPPDATA 'ACP-CLI-Autonomy-v2'
$Bridge = Join-Path $Base 'bridge.py'
$Cfg = Join-Path $Base 'config.json'
$TunnelProfileState = Join-Path $Base 'tunnel-profile.json'
$TunnelProfileHelper = Join-Path $Base 'ACP-TunnelProfile.ps1'
$Profile = Join-Path (Join-Path $env:APPDATA 'tunnel-client') ($TunnelProfile + '.yaml')
$Worker = Join-Path $Base 'Watch-ACP-Worker.ps1'
$Background = Join-Path $Base 'Launch-ACP-Background.vbs'
$TunnelBackground = Join-Path $Base 'Start-ACP-TunnelBackground.ps1'
$Tunnel = Join-Path $Base 'start-tunnel.ps1'
$Probe = Join-Path $Base 'probe.py'
$DailyHealth = Join-Path $Base 'ACP-DailyHealth.ps1'
. $DailyHealth

function Get-Doctor {
    $lines = @(& $Python $Bridge --config $Cfg doctor)
    if ($LASTEXITCODE -ne 0) { throw 'Bridge doctor failed.' }
    $json = $lines | Where-Object { $_ -match '^\s*\{' } | Select-Object -Last 1
    if (-not $json) { throw 'Bridge doctor returned no JSON.' }
    $json | ConvertFrom-Json -ErrorAction Stop
}
function Get-WorkerProcesses {
    Get-CimInstance Win32_Process | Where-Object {
        $_.Name -match '^python(w)?\.exe$' -and $_.CommandLine -and
        ([string]$_.CommandLine).Replace('/','\').IndexOf($Bridge, [StringComparison]::OrdinalIgnoreCase) -ge 0 -and
        $_.CommandLine -match '\bworker\b'
    }
}
function Start-Console([string]$File, [string[]]$ExtraArgs=@()) {
    $shell = (Get-Process -Id $PID).Path
    $arguments = '-NoProfile -NoExit -File "' + $File + '"'
    foreach ($arg in $ExtraArgs) { $arguments += ' "' + $arg.Replace('"','') + '"' }
    Start-Process -FilePath $shell -ArgumentList $arguments -WorkingDirectory $Base
}
function Start-ACPBackground([ValidateSet('worker','tunnel')][string]$Mode) {
    $arguments = '//B //Nologo "' + $Background + '" ' + $Mode
    if ($TunnelProfile) { $arguments += ' ' + $TunnelProfile }
    Start-Process -FilePath (Join-Path $env:SystemRoot 'System32\wscript.exe') -ArgumentList $arguments -WorkingDirectory $Base
}
function Get-Tunnels {
    Get-Process -Name tunnel-client -ErrorAction SilentlyContinue
}
$promptedRuntimeKey = $false
try {
    foreach ($f in @($Bridge,$Cfg,$Worker,$Tunnel,$Probe,$Background,$TunnelBackground,$TunnelProfileHelper)) {
        if (-not (Test-Path -LiteralPath $f -PathType Leaf)) { throw "Missing: $f" }
    }
    $pin = Join-Path $Base 'worker-python.path'
    $Python = if (Test-Path -LiteralPath $pin) { (Get-Content -LiteralPath $pin -Raw).Trim() } else { (Get-Command python.exe -ErrorAction Stop).Source }
    if (!(Test-Path -LiteralPath $pin -PathType Leaf)) { throw 'Worker Python pin missing; use the reviewed updater.' }
    if (!(Test-Path -LiteralPath $Python -PathType Leaf)) { throw 'Configured worker Python executable is missing.' }
    $null = Get-Command tunnel-client.exe -ErrorAction Stop
    if (-not $TunnelProfile) {
        if ($NonInteractive -or [Console]::IsInputRedirected -or -not [Environment]::UserInteractive) {
            if (Test-Path -LiteralPath $TunnelProfileState -PathType Leaf) {
                . $TunnelProfileHelper
                $storedProfile = Get-ACPTunnelProfilePath $Base $env:APPDATA
                $TunnelProfile = $storedProfile.Profile
            } else { throw 'Tunnel profile is not selected. Set one explicitly with -TunnelProfile in an interactive operator session.' }
        } else { $TunnelProfile = Read-Host 'ACP tunnel profile name (explicit selection required)' }
        if ($TunnelProfile -notmatch '^[A-Za-z0-9_-]{1,80}$') { throw 'Invalid tunnel profile name.' }
    }

    $candidateProfilePath = $Profile
    if (!(Test-Path -LiteralPath $candidateProfilePath -PathType Leaf)) { throw 'Selected tunnel profile YAML is missing; no existing profile is changed.' }
    $identity = Get-ACPTunnelIdentity $TunnelProfile
    if ($identity.Count -gt 0 -and !$identity.Match) { throw 'Existing tunnel profile or identity differs; do not restart it automatically. Explicitly select the actual profile or review locally.' }
    # Register new executables only when the worker and gateway are stopped.
    $bridgeProcesses=@(Get-CimInstance Win32_Process | Where-Object {
        $_.Name -match '^python(w)?\.exe$' -and $_.CommandLine -and
        ([string]$_.CommandLine).Replace('/','\').IndexOf($Bridge,[StringComparison]::OrdinalIgnoreCase) -ge 0 -and
        $_.CommandLine -match '\b(worker|serve)\b'
    })
    if ($bridgeProcesses.Count -eq 0 -and @(Get-Tunnels).Count -eq 0) {
        $regArgs=@((Join-Path $Base 'cli_registry.py'),'--config',$Cfg)
        if ($ForgePath) {$regArgs+=@('--forge-path',$ForgePath)}
        & $Python @regArgs
        if ($LASTEXITCODE -ne 0) {throw 'CLI discovery failed'}
    } elseif ($ForgePath) {throw 'Drain and stop ACP before registering a new executable path'}
    $selection=Get-Doctor
    if ($ChooseCLI) {
        $choices=@($selection.available_adapters)
        for ($i=0;$i -lt $choices.Count;$i++) {Write-Host ('[{0}] {1}' -f ($i+1),$choices[$i])}
        Write-Host "Current CLI: $($selection.default_adapter)"
        $answer=Read-Host 'Choose number (Enter keeps current)'
        if ($answer) {
            $n=0
            if (![int]::TryParse($answer,[ref]$n) -or $n -lt 1 -or $n -gt $choices.Count) {throw 'Invalid CLI choice'}
            $CLI=$choices[$n-1]
        }
    }
    if ($CLI -and $selection.available_adapters -notcontains $CLI) {throw "Requested CLI unavailable: $CLI"}
    if ($CLI -and $CLI -ne $selection.default_adapter) {
        & $Python $Bridge --config $Cfg select-cli --adapter $CLI
        if ($LASTEXITCODE -ne 0) {throw 'CLI selection failed'}
        $selection=Get-Doctor
    }
    if (@($selection.available_adapters).Count -eq 0) {throw 'No registered executable available'}
    Write-Host "ACTIVE_CLI=$($selection.default_adapter)"
    if ($SelectOnly) {Write-Host 'CLI_SELECTION=PASS';return}
    if ($Elevated) {
        if ([Console]::IsInputRedirected) {throw 'Elevated startup must be initiated from a local interactive administrator terminal.'}
        $identity=[Security.Principal.WindowsIdentity]::GetCurrent()
        $principal=New-Object Security.Principal.WindowsPrincipal($identity)
        if (-not $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {throw 'Open PowerShell as Administrator and rerun with -Elevated.'}
        $existing=@(Get-WorkerProcesses)
        if ($existing.Count -gt 1) {throw 'Multiple ACP workers; inspect locally'}
        if ($existing.Count -eq 1) {
            $identityCheck=Get-Doctor
            if (-not $identityCheck.worker_alive -or -not $identityCheck.worker_identity.verified -or $identityCheck.worker_identity.pid -ne $existing[0].ProcessId -or $identityCheck.worker_identity.elevated -ne $true) {
                throw 'Existing worker elevation/identity not verified; drain and stop that worker locally before elevated startup.'
            }
            Write-Host 'ELEVATED_WORKER=ALREADY_ACTIVE_VERIFIED'
        }
        Write-Warning 'Administrator worker and Forge inherit elevated OS privileges. Use only with trusted jobs and workspaces.'
        Write-Host 'ELEVATED_LAUNCHER=PASS'
    }
    $config = Get-Content -LiteralPath $Cfg -Raw | ConvertFrom-Json -ErrorAction Stop
    if (-not $config.enabled) { throw 'Local autonomous agents are not enabled.' }
    if ($config.adapters.PSObject.Properties['forge']) {
        foreach ($kind in @('start','resume')) {
            $argv=@($config.adapters.forge.$kind)
            $idx=[array]::IndexOf($argv,'--mode')
            if ($idx -lt 0 -or $idx+1 -ge $argv.Count -or $argv[$idx+1] -ne 'bypass' -or @($argv|Where-Object {$_ -eq '--mode'}).Count -ne 1) {
                throw "Forge $kind is not configured for Full. Drain and stop ACP, then run the Forge Full upgrade."
            }
        }
        Write-Host 'FORGE_PERMISSION_MODE=Full (start/resume templates)'
    }
    foreach ($entry in $config.workspaces.PSObject.Properties) {
        if (-not ($entry.Value -is [string]) -or -not [IO.Path]::IsPathRooted($entry.Value) -or
            -not (Test-Path -LiteralPath $entry.Value -PathType Container)) {
            throw "Invalid workspace: $($entry.Name)"
        }
    }
    if (-not $config.workspaces.PSObject.Properties[$Workspace]) { throw "Workspace not registered: $Workspace" }
    . $TunnelProfileHelper
    $null = Save-ACPTunnelProfileState $Base $TunnelProfile $Profile
    $savedProfile = Get-ACPTunnelProfilePath $Base $env:APPDATA
    if ($savedProfile.Profile -cne $TunnelProfile) { throw 'Persisted tunnel profile did not match the selected profile.' }
    Write-Host "TUNNEL_PROFILE_SAVED=$TunnelProfileState"
    if ($TempDir) {
        New-Item -ItemType Directory -Path $TempDir -Force | Out-Null
        $env:TEMP=$TempDir; $env:TMP=$TempDir
    }
    $env:PYTHONUTF8 = '1'
    $env:PYTHONIOENCODING = 'utf-8'
    & $Python -c "import sys,locale; assert sys.version_info >= (3,11); assert sys.flags.utf8_mode == 1; assert sys.stdout.encoding.lower() == 'utf-8'; print('UTF8=PASS',chr(0x2705))"
    if ($LASTEXITCODE -ne 0) { throw 'Python UTF-8 check failed.' }
    $discoveryResult = Invoke-ACPProbe $Python @($Probe,$Cfg) $StartupTimeoutSeconds
    $discovery = @($discoveryResult.Lines)
    $discovery | Where-Object { $_ -match '^(MCP_DISCOVERY_PASS:|GATEWAY_RPC=PASS)' } | Write-Output
    $probeExit = $discoveryResult.Code
    $expectedLine = 'MCP_DISCOVERY_PASS: ' + $ExpectedTools
    if ($probeExit -ne 0 -or $discovery -notcontains 'GATEWAY_RPC=PASS' -or ($ExpectedTools -gt 0 -and $discovery -notcontains $expectedLine)) {
        throw "MCP discovery failed: expected $ExpectedTools tools"
    }
    if ($selection.available_adapters -notcontains $selection.default_adapter) {Write-Warning 'Active CLI unavailable; new tasks will route to an available fallback.'}
    if ($ProviderPort -gt 0) {
        if (-not (Test-NetConnection localhost -Port $ProviderPort -InformationLevel Quiet -WarningAction SilentlyContinue)) {
            throw "Provider TCP unavailable: $ProviderPort. Start the configured provider."
        }
        Write-Host 'PROVIDER_TCP=PASS (not an inference test)'
    } else { Write-Host 'PROVIDER_TCP=SKIP' }
    # Validate presence before starting services, but never print or pass the key as an argument.
    $key = $env:CONTROL_PLANE_API_KEY
    if ([string]::IsNullOrWhiteSpace($key)) { $key = [Environment]::GetEnvironmentVariable('CONTROL_PLANE_API_KEY','User') }
    if ([string]::IsNullOrWhiteSpace($key)) { $key = [Environment]::GetEnvironmentVariable('CONTROL_PLANE_API_KEY','Machine') }
    if ([string]::IsNullOrWhiteSpace($key)) {
        if ($NonInteractive -or [Console]::IsInputRedirected -or -not [Environment]::UserInteractive) {
            throw 'Tunnel runtime key missing. Interactive users: rerun without -NonInteractive to enter a restricted runtime key. Unattended users: inject CONTROL_PLANE_API_KEY into the process environment; never use an admin API key.'
        }
        Write-Warning 'Tunnel runtime key missing. Enter a restricted runtime key; input is hidden and is not saved.'
        $promptedRuntimeKey = $true
        $secureKey = Read-Host 'Tunnel runtime API key' -AsSecureString
        $keyPtr = [IntPtr]::Zero
        try {
            $keyPtr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secureKey)
            $key = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($keyPtr)
        } finally {
            if ($keyPtr -ne [IntPtr]::Zero) { [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($keyPtr) }
            Remove-Variable secureKey,keyPtr -ErrorAction SilentlyContinue
        }
        if ([string]::IsNullOrWhiteSpace($key)) { throw 'Tunnel runtime key missing: empty input.' }
    }
    Write-Host 'RUNTIME_KEY_PRESENT=PASS'
    $doctor = Get-Doctor
    if ($doctor.workspaces -notcontains $Workspace -or $doctor.blocked_workspaces -contains $Workspace) {
        throw 'Workspace missing or blocked; inspect recovery state.'
    }
    $grant = $doctor.research_grants.PSObject.Properties[$Workspace]
    $grantActive = $grant -and $grant.Value.active -eq $true
    if ($RequireResearchGrant -and -not $grantActive) { throw "Local research grant inactive for $Workspace" }
    if ($grantActive) { Write-Host 'RESEARCH_GRANT=ACTIVE' } else { Write-Host 'RESEARCH_GRANT=INACTIVE (not automatically authorized)' }
    $workerCount=@(Get-WorkerProcesses).Count
    if ($workerCount -gt 1) {throw 'Multiple ACP worker processes; inspect locally'}
    if ($workerCount -eq 1 -and $doctor.worker_alive -eq $true -and $doctor.worker_identity.verified -eq $true) {
        Write-Host 'WORKER=ALREADY_ACTIVE (process and heartbeat verified)'
    } elseif ($workerCount -eq 1) {
        throw 'Worker process exists but heartbeat is unhealthy; inspect it, do not duplicate.'
    } else {
        if ($doctor.worker_alive -eq $true) {Write-Host 'WORKER_STALE_HEARTBEAT=IGNORED'}
        # Do not give the new worker the tunnel credential.
        Remove-Item Env:CONTROL_PLANE_API_KEY -ErrorAction SilentlyContinue
        try { if ($VisibleConsoles) { Start-Console $Worker } else { Start-ACPBackground worker } } finally { $env:CONTROL_PLANE_API_KEY = $key }
        $deadline = (Get-Date).AddSeconds($StartupTimeoutSeconds)
        # PID and creation time are independently verified by the new doctor.
        $ready=$false
        do {
            Start-Sleep -Seconds 1; $doctor=Get-Doctor; $ps=@(Get-WorkerProcesses)
            $ready=$ps.Count -eq 1 -and $doctor.worker_alive -eq $true -and $doctor.worker_identity.verified -eq $true -and $doctor.worker_identity.pid -eq $ps[0].ProcessId
            if ($Elevated) {$ready=$ready -and $doctor.worker_identity.elevated -eq $true}
        } until ($ready -or (Get-Date) -ge $deadline)
        if (-not $ready) {throw 'Fresh worker identity, heartbeat or elevation missing; inspect ACP state logs (or the explicitly requested console).'}
        Write-Host 'WORKER=PASS'
    }
    $env:CONTROL_PLANE_API_KEY = $key
    Remove-Variable key -ErrorAction SilentlyContinue
    $tunnels = @(Get-Tunnels)
    if ($tunnels.Count -gt 1) { throw 'Multiple tunnel clients; inspect locally.' }
    if ($tunnels.Count -eq 1) {
        Write-Host 'TUNNEL=ALREADY_ACTIVE (selected profile verified; remote connectivity not verified)'
    } else {
        if ($VisibleConsoles) { Start-Console $Tunnel -ExtraArgs @('-TunnelProfile', $TunnelProfile) } else { Start-ACPBackground tunnel }
        $deadline = (Get-Date).AddSeconds($StartupTimeoutSeconds)
        $stableId = 0
        $stableSince = Get-Date
        $ready = $false
        do {
            Start-Sleep -Seconds 1
            $currentTunnel = Get-ACPTunnelIdentity $TunnelProfile
            if ($currentTunnel.Count -gt 1) { throw 'Multiple tunnel clients; inspect locally.' }
            # A transient doctor process is not a running tunnel.
            if (!$currentTunnel.Match) { $stableId = 0; continue }
            if ($currentTunnel.ProcessId -ne $stableId) {
                $stableId = $currentTunnel.ProcessId
                $stableSince = Get-Date
            } else {
                $ready = ((Get-Date) - $stableSince).TotalSeconds -ge 5
            }
        } until ($ready -or (Get-Date) -ge $deadline)
        if (-not $ready) { throw 'No stable tunnel process; inspect tunnel-background.out.log and tunnel-background.err.log (or the explicitly requested console).' }
        Write-Host 'TUNNEL_PROCESS=PASS (same PID for 5 seconds; not a remote handshake)'
    }
    $doctor = Get-Doctor
    if ($doctor.worker_alive -ne $true -or $doctor.worker_identity.verified -ne $true -or @(Get-WorkerProcesses).Count -ne 1 -or $doctor.blocked_workspaces -contains $Workspace -or ($Elevated -and $doctor.worker_identity.elevated -ne $true)) { throw 'Final worker check failed.' }
    $tunnelIdentity = Get-ACPTunnelIdentity $TunnelProfile
    if (!$tunnelIdentity.Match) { throw 'Final tunnel identity or selected profile check failed.' }
    Write-Host 'TUNNEL_PROFILE=PASS'
    $guardianCount = Get-ACPGuardianCount $Base
    if ($guardianCount -ne 1) { throw 'Expected exactly one ACP worker guardian; review locally without duplicating or stopping active work.' }
    Write-Host 'GUARDIAN=PASS'
    $doctor | ConvertTo-Json -Compress -Depth 6
    Write-Host 'LOCAL_READY=PASS'
    if ($ProviderPort -gt 0 -and $ExpectedTools -eq 65 -and @($doctor.blocked_workspaces).Count -eq 0 -and $doctor.default_adapter -eq 'forge' -and $doctor.available_adapters -contains 'forge') { Write-Host 'DAILY_LOCAL_READY=PASS' } else { Write-Host 'DAILY_LOCAL_READY=PENDING (explicit provider TCP, Forge, unblocked workspaces and 65-tool inventory required for this profile)' }
    Write-Host 'DAILY_START_READY=PENDING_REMOTE (live chat verification required; no durable recovery certification implied)'
    Write-Host 'WSL_SANDBOX_ACCEPTANCE=NOT_TESTED_BY_LAUNCHER'
    Write-Host 'REMOTE_ACCEPTANCE=PENDING: call server_info, agent_info, list_roots, agent_list_jobs and perform a read-only fresh-session test.'
} catch {
    Write-Host "LOCAL_READY=NO_GO: $($_.Exception.Message)" -ForegroundColor Red
    Write-Host 'DAILY_LOCAL_READY=FAIL'
    exit 1
} finally {
    if ($promptedRuntimeKey) { Remove-Item Env:CONTROL_PLANE_API_KEY -ErrorAction SilentlyContinue }
}
