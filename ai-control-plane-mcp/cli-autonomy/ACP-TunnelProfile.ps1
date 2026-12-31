function Get-ACPTunnelProfilePath([string]$Base,[string]$AppData) {
    $statePath = Join-Path $Base 'tunnel-profile.json'
    if (!(Test-Path -LiteralPath $statePath -PathType Leaf)) { throw 'No ACP tunnel profile has been explicitly selected; run the installer/launcher with -TunnelProfile.' }
    try { $state = Get-Content -LiteralPath $statePath -Raw | ConvertFrom-Json -ErrorAction Stop } catch { throw 'ACP tunnel profile state is corrupt; explicitly select a profile to repair it.' }
    if ($state.profile -notmatch '^[A-Za-z0-9_-]{1,80}$' -or [string]::IsNullOrWhiteSpace($state.profile_path)) { throw 'ACP tunnel profile state is invalid; explicitly select a profile to repair it.' }
    $expected = Join-Path (Join-Path $AppData 'tunnel-client') ($state.profile + '.yaml')
    if ([IO.Path]::GetFullPath($state.profile_path) -ine [IO.Path]::GetFullPath($expected) -or !(Test-Path -LiteralPath $expected -PathType Leaf)) { throw 'ACP tunnel profile state does not match an installed profile; explicitly select a profile to repair it.' }
    return @{ Profile=$state.profile; Path=$expected }
}
function Save-ACPTunnelProfileState([string]$Base,[string]$Profile,[string]$ProfilePath) {
    if ([string]::IsNullOrWhiteSpace($Profile) -or $Profile -notmatch '^[A-Za-z0-9_-]{1,80}$') { throw 'Invalid tunnel profile.' }
    if (!(Test-Path -LiteralPath $ProfilePath -PathType Leaf)) { throw "Tunnel profile file missing: $ProfilePath" }
    $statePath = Join-Path $Base 'tunnel-profile.json'
    $state = [ordered]@{ profile=$Profile; profile_path=$ProfilePath; updated_at=[DateTimeOffset]::UtcNow.ToString('o') }
    $parsed = Get-Content -LiteralPath $ProfilePath -Raw -ErrorAction Stop
    if ([string]::IsNullOrWhiteSpace($parsed)) { throw 'Selected tunnel profile is empty.' }
    $temporary = $statePath + '.' + [Guid]::NewGuid().ToString('N') + '.tmp'
    New-Item -ItemType Directory -Path $Base -Force | Out-Null
    try {
        [IO.File]::WriteAllText($temporary,($state | ConvertTo-Json -Compress),(New-Object System.Text.UTF8Encoding($false)))
        if ([IO.File]::Exists($statePath)) {
            $backup = $statePath + '.' + [Guid]::NewGuid().ToString('N') + '.bak'
            [IO.File]::Replace($temporary,$statePath,$backup)
            [IO.File]::Delete($backup)
        } else { [IO.File]::Move($temporary,$statePath) }
    } finally {
        if (Test-Path -LiteralPath $temporary) { Remove-Item -LiteralPath $temporary -Force }
    }
    return $statePath
}
