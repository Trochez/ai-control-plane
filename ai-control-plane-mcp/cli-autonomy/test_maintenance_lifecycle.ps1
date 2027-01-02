$ErrorActionPreference = 'Stop'
$source = Get-Content -Raw -LiteralPath (Join-Path $PSScriptRoot 'Invoke-ACP-Maintenance.ps1')
$start = $source.IndexOf('function Assert-AdmissionClosed(')
$end = $source.IndexOf("`nfunction Get-Snapshot", $start)
if ($start -lt 0 -or $end -lt 0) { throw 'Maintenance lifecycle functions not found.' }
$functions = [scriptblock]::Create($source.Substring($start, $end - $start))

$script:events = New-Object System.Collections.ArrayList
$script:processes = @(
    [pscustomobject]@{ ProcessId=10; Name='tunnel-client.exe'; CommandLine='tunnel-client run --profile profile'; ExecutablePath='C:\ACP\tunnel-client.exe' },
    [pscustomobject]@{ ProcessId=11; Name='powershell.exe'; CommandLine='powershell -File C:\ACP\Start-ACP-TunnelBackground.ps1'; ExecutablePath='C:\ACP\powershell.exe' },
    [pscustomobject]@{ ProcessId=12; Name='python.exe'; CommandLine='python C:\ACP\bridge.py serve'; ExecutablePath='C:\ACP\python.exe' },
    [pscustomobject]@{ ProcessId=99; Name='python.exe'; CommandLine='python bot_trading.py'; ExecutablePath='C:\Elsewhere\python.exe' }
)
function Get-ProcessInventory([string]$Root) { @($script:processes | Where-Object { $_.ExecutablePath.StartsWith($Root,[StringComparison]::OrdinalIgnoreCase) }) }
function Get-CimInstance {
    param([string]$ClassName,[string]$Filter,[string]$ErrorAction)
    if ($Filter -match 'ProcessId=(\d+)') {
        $found = @($script:processes | Where-Object { $_.ProcessId -eq [int]$Matches[1] })
        if ($found.Count) { return $found[0] }
        return $null
    }
    if ($Filter -match "Name='tunnel-client.exe'") { return @($script:processes | Where-Object { $_.Name -eq 'tunnel-client.exe' }) }
    return @()
}
function Stop-Process {
    param([int]$Id,[switch]$Force,[string]$ErrorAction)
    [void]$script:events.Add("stop:$Id")
    $script:processes = @($script:processes | Where-Object { $_.ProcessId -ne $Id })
    if ($Id -eq 11 -and $script:respawn) {
        $script:processes += [pscustomobject]@{ ProcessId=13; Name='tunnel-client.exe'; CommandLine='tunnel-client respawn'; ExecutablePath='C:\ACP\tunnel-client.exe' }
    }
}
. $functions

$script:respawn = $true
$tunnel = $script:processes[0]
$failed = $false
try { Stop-Admission 'C:\ACP' $tunnel } catch { $failed = $true }
if (-not $failed -or ($script:events -join ',') -ne 'stop:11' -or $script:processes.ProcessId -notcontains 10) {
    throw 'Respawn was not blocked before stopping the tunnel.'
}
if ($script:processes.ProcessId -notcontains 99) { throw 'Unrelated active job was touched.' }

$script:events.Clear()
$script:respawn = $false
$script:processes = @(
    [pscustomobject]@{ ProcessId=20; Name='tunnel-client.exe'; CommandLine='tunnel-client run --profile profile'; ExecutablePath='C:\ACP\tunnel-client.exe' },
    [pscustomobject]@{ ProcessId=21; Name='powershell.exe'; CommandLine='powershell -File C:\ACP\Start-ACP-TunnelBackground.ps1'; ExecutablePath='C:\ACP\powershell.exe' },
    [pscustomobject]@{ ProcessId=22; Name='python.exe'; CommandLine='python C:\ACP\bridge.py serve'; ExecutablePath='C:\ACP\python.exe' },
    [pscustomobject]@{ ProcessId=99; Name='python.exe'; CommandLine='python bot_trading.py'; ExecutablePath='C:\Elsewhere\python.exe' }
)
$tunnel = $script:processes[0]
Stop-Admission 'C:\ACP' $tunnel
if (($script:events -join ',') -ne 'stop:21,stop:20') { throw 'Tunnel/launcher shutdown sequence was incorrect.' }
if ($script:processes.ProcessId -notcontains 22 -or $script:processes.ProcessId -notcontains 99) {
    throw 'Admission close stopped a gateway or unrelated active job.'
}
$script:processes = @($script:processes | Where-Object { $_.ProcessId -ne 22 })
Assert-AdmissionClosed 'C:\ACP'
if ($script:processes.ProcessId -notcontains 99) { throw 'Admission verification affected unrelated active job.' }
Write-Output 'MAINTENANCE_LIFECYCLE=PASS respawn=blocked active_job=preserved'
