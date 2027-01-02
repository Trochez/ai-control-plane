function Save-ACPTunnelProfileState([string]$Base,[string]$Profile,[string]$ProfilePath) {
    if ([string]::IsNullOrWhiteSpace($Profile) -or $Profile -notmatch '^[A-Za-z0-9_-]{1,80}$') { throw 'Invalid tunnel profile.' }
    if (!(Test-Path -LiteralPath $ProfilePath -PathType Leaf)) { throw "Tunnel profile file missing: $ProfilePath" }
    $statePath = Join-Path $Base 'tunnel-profile.json'
    $state = [ordered]@{ profile=$Profile; profile_path=$ProfilePath; updated_at=[DateTimeOffset]::UtcNow.ToString('o') }
    $temporary = $statePath + '.' + [Guid]::NewGuid().ToString('N') + '.tmp'
    try {
        [IO.File]::WriteAllText($temporary,($state | ConvertTo-Json -Compress),(New-Object System.Text.UTF8Encoding($false)))
        Move-Item -LiteralPath $temporary -Destination $statePath -Force
    } finally {
        if (Test-Path -LiteralPath $temporary) { Remove-Item -LiteralPath $temporary -Force }
    }
    return $statePath
}
