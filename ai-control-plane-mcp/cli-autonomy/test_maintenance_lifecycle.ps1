$ErrorActionPreference = 'Stop'
$source = Get-Content -Raw (Join-Path $PSScriptRoot 'Invoke-ACP-Maintenance.ps1')
$start = $source.IndexOf('function Assert-AdmissionClosed(')
$end = $source.IndexOf("`nfunction Get-Snapshot", $start)
if ($start -lt 0 -or $end -lt 0) { throw 'Lifecycle functions not found.' }
$shared = $source.Substring($start, $end - $start)
$closedStart = $shared.IndexOf('function Assert-AdmissionClosed(')
$closedEnd = $shared.IndexOf("`nfunction Stop-Admission", $closedStart)
$shared = $shared.Substring(0, $closedStart) + 'function Assert-AdmissionClosed([string]$Root) { }' + $shared.Substring($closedEnd)
. ([scriptblock]::Create($shared))
$script:processes = @(
    [pscustomobject]@{ ProcessId=10; Name='tunnel-client.exe'; CommandLine='tunnel-client run --profile profile'; ExecutablePath='C:\ACP\tunnel-client.exe' },
    [pscustomobject]@{ ProcessId=11; Name='powershell.exe'; CommandLine='powershell -File C:\ACP\Start-ACP-TunnelBackground.ps1'; ExecutablePath='C:\ACP\powershell.exe' },
    [pscustomobject]@{ ProcessId=12; Name='python.exe'; CommandLine='python C:\ACP\bridge.py serve'; ExecutablePath='C:\ACP\python.exe' },
    [pscustomobject]@{ ProcessId=99; Name='python.exe'; CommandLine='python bot_trading.py'; ExecutablePath='C:\Elsewhere\python.exe' }
)
$script:events = New-Object System.Collections.ArrayList
function Get-ProcessInventory([string]$Root) { @($script:processes | Where-Object { $_.ExecutablePath.StartsWith($Root,[StringComparison]::OrdinalIgnoreCase) -and $_.Name -ne 'tunnel-client.exe' -and $_.ProcessId -ne 10 -and $_.ProcessId -ne 12 }) }
function Get-CimInstance { param($ClassName,$Filter,$ErrorAction) if ($Filter -match 'ProcessId=(\d+)') { return @($script:processes | Where-Object ProcessId -eq ([int]$Matches[1])) | Select-Object -First 1 }; if ($Filter -match "Name='tunnel-client.exe'") { return @($script:processes | Where-Object Name -eq 'tunnel-client.exe') }; return @() }
function Stop-Process { param($Id,[switch]$Force,$ErrorAction) [void]$script:events.Add("stop:$Id"); $script:processes = @($script:processes | Where-Object ProcessId -ne $Id); if ($Id -eq 11) { $script:processes = @($script:processes | Where-Object ProcessId -ne 10) } }
Stop-Admission 'C:\ACP' $script:processes[0]
if (($script:events -join ',') -ne 'stop:11') { throw 'Unexpected stop sequence or redundant tunnel stop.' }
if (@($script:processes | Where-Object Name -eq 'tunnel-client.exe').Count -ne 0) { throw 'Tunnel was not verified stopped.' }
if ($script:processes.ProcessId -notcontains 12 -or $script:processes.ProcessId -notcontains 99) { throw 'Gateway or unrelated process state was not preserved.' }
$script:processes += [pscustomobject]@{ ProcessId=13; Name='tunnel-client.exe'; CommandLine='tunnel-client run --profile profile'; ExecutablePath='C:\ACP\tunnel-client.exe' }
function Stop-Process { param($Id,[switch]$Force,$ErrorAction) $script:processes = @($script:processes | Where-Object ProcessId -ne $Id); if ($Id -eq 11) { $script:processes += [pscustomobject]@{ ProcessId=14; Name='tunnel-client.exe'; CommandLine='respawn'; ExecutablePath='C:\ACP\tunnel-client.exe' } } }
$failed = $false
try { Stop-Admission 'C:\ACP' $script:processes[0] } catch { $failed = $_.Exception.Message -like '*respawned during admission close*' }
if (-not $failed) { throw 'Tunnel respawn was not refused.' }
Write-Output 'MAINTENANCE_LIFECYCLE=PASS tunnel_zero=1 no_redundant_stop=1 respawn_refused=1 gateway_preserved=1'
