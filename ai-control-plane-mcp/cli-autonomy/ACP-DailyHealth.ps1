# Helpers used by the local daily-start checks. Never run a command from config.
function Invoke-ACPProbe([string]$FilePath,[string[]]$Arguments,[int]$TimeoutSeconds=45) {
    # Only fixed executables and caller-validated arguments are used. Windows
    # paths cannot contain quotes. Reject ambiguous native argument strings.
    foreach ($arg in $Arguments) {
        if ($arg -match '["\r\n]' -or $arg.EndsWith('\')) { throw 'Invalid probe argument' }
    }
    $argLine = (@($Arguments | ForEach-Object { '"' + $_ + '"' }) -join ' ')
    $info = New-Object System.Diagnostics.ProcessStartInfo
    $info.FileName = $FilePath
    $info.Arguments = $argLine
    $info.UseShellExecute = $false
    $info.CreateNoWindow = $true
    $info.RedirectStandardOutput = $true
    $info.RedirectStandardError = $true
    $proc = New-Object System.Diagnostics.Process
    $proc.StartInfo = $info
    try {
        if (!$proc.Start()) { throw 'Read-only probe could not start' }
        # Drain both native streams concurrently to avoid pipe deadlock and
        # never use PowerShell stream merging (PS5.1 RemoteException).
        $stdout = $proc.StandardOutput.ReadToEndAsync()
        $stderr = $proc.StandardError.ReadToEndAsync()
        if (!$proc.WaitForExit($TimeoutSeconds * 1000)) {
            try { $proc.Kill(); $proc.WaitForExit() } catch {}
            throw ("Read-only probe timed out after {0} seconds: {1}" -f $TimeoutSeconds,$FilePath)
        }
        # Bound the wait even if a descendant inherited a stream handle.
        $tasks = [System.Threading.Tasks.Task[]]@($stdout,$stderr)
        if (![System.Threading.Tasks.Task]::WaitAll($tasks,5000)) { throw 'Read-only probe streams did not close' }
        $code = $proc.ExitCode
        return @{Code=$code; Lines=@($stdout.Result -split '\r?\n'); StderrPresent=($stderr.Result.Length -gt 0)}
    } finally { $proc.Dispose() }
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
