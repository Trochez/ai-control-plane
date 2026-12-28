# Helpers used by the local daily-start checks. Never run a command from config.
function Invoke-ACPProbe([string]$FilePath,[string[]]$Arguments,[int]$TimeoutSeconds=45) {
    # Only fixed executables and caller-validated arguments are used. Windows
    # paths cannot contain quotes. Reject ambiguous native argument strings.
    foreach ($arg in $Arguments) {
        if ($arg -match '["\r\n]' -or $arg.EndsWith('\')) { throw 'Invalid probe argument' }
    }
    $argLine = (@($Arguments | ForEach-Object { '"' + $_ + '"' }) -join ' ')
    $dir = Join-Path ([IO.Path]::GetTempPath()) ('acp-daily-probe-' + [Guid]::NewGuid().ToString('N'))
    New-Item -ItemType Directory -Path $dir | Out-Null
    $out = Join-Path $dir 'stdout.log'; $err = Join-Path $dir 'stderr.log'
    $proc = $null
    try {
        $proc = Start-Process -FilePath $FilePath -ArgumentList $argLine -WindowStyle Hidden -RedirectStandardOutput $out -RedirectStandardError $err -PassThru
        if (!$proc.WaitForExit($TimeoutSeconds * 1000)) {
            # Terminate only this newly created read-only probe, never existing ACP services.
            try { $proc.Kill(); $proc.WaitForExit() } catch {}
            throw 'Read-only probe timed out'
        }
        return @{Code=$proc.ExitCode; Lines=@(Get-Content -LiteralPath $out); StderrPresent=((Get-Item -LiteralPath $err).Length -gt 0)}
    } finally {
        if ($proc) { $proc.Dispose() }
        Remove-Item -LiteralPath $dir -Recurse -Force -ErrorAction SilentlyContinue
    }
}
function Test-ACPTunnelProfileCommandLine([string]$CommandLine,[string]$Profile) {
    if ([string]::IsNullOrWhiteSpace($CommandLine)) { return $false }
    $matches = [regex]::Matches($CommandLine, '(?i)(?:^|\s)--profile(?:\s+|=)(?:"([^"]+)"|([^\s"]+))(?=\s|$)')
    if ($matches.Count -ne 1) { return $false }
    $value = if ($matches[0].Groups[1].Success) { $matches[0].Groups[1].Value } else { $matches[0].Groups[2].Value }
    return ($value -ceq $Profile -and $CommandLine -match '(?i)(?:^|\s)run(?:\s|$)')
}
function Get-ACPTunnelIdentity([string]$Profile) {
    $items = @(Get-CimInstance Win32_Process -Filter "Name='tunnel-client.exe'")
    return @{ Count=$items.Count; ProcessId=$(if($items.Count -eq 1){$items[0].ProcessId}else{0}); Match=($items.Count -eq 1 -and (Test-ACPTunnelProfileCommandLine $items[0].CommandLine $Profile)) }
}
function Get-ACPGuardianCount([string]$Base) {
    $path = Join-Path $Base 'acp_worker_supervisor.py'
    return @(Get-CimInstance Win32_Process | Where-Object {
        $_.Name -match '^python(w)?\.exe$' -and $_.CommandLine -and
        ([string]$_.CommandLine).Replace('/','\').IndexOf($path,[StringComparison]::OrdinalIgnoreCase) -ge 0
    }).Count
}
