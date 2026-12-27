# Shared task functions. Dot-source from local installation/update scripts.
function Get-ACPWorkerTasks {
    foreach ($name in @('ACP-Worker-Elevated','ACP-Worker-Kick','ACP-Worker-Background')) {
        Get-ScheduledTask -TaskName $name -TaskPath '\' -ErrorAction SilentlyContinue
    }
}
function New-ACPWorkerAction([string]$Base, [ValidateSet('worker','kick')][string]$Mode = 'worker') {
    $launcher = Join-Path $Base 'Launch-ACP-Background.vbs'
    if (!(Test-Path -LiteralPath $launcher -PathType Leaf)) { throw 'Background launcher missing.' }
    New-ScheduledTaskAction -Execute (Join-Path $env:SystemRoot 'System32\wscript.exe') -Argument ('//B //Nologo "' + $launcher + '" ' + $Mode) -WorkingDirectory $Base
}
function Assert-ACPWorkerTask([object]$Task, [string]$Base) {
    if (@($Task.Actions).Count -ne 1 -or -not $Task.Actions[0].Arguments -or
        $Task.Actions[0].Arguments.IndexOf($Base,[StringComparison]::OrdinalIgnoreCase) -lt 0 -or
        $Task.Actions[0].Arguments -notmatch 'Watch-ACP-Worker\.ps1|Kick-ACP-Worker\.ps1|start-worker\.ps1|Launch-ACP-Background\.vbs|bridge\.py') {
        throw "Unexpected action on $($Task.TaskName). Review locally; no task changes made."
    }
}
function Register-ACPWorkerAutostart([string]$Base, [switch]$Elevated) {
    if (@(Get-ACPWorkerTasks).Count -gt 0) { throw 'ACP task exists; use the reviewed updater instead.' }
    $identity = [Security.Principal.WindowsIdentity]::GetCurrent()
    $level = 'Limited'
    $name = 'ACP-Worker-Background'
    if ($Elevated) {
        $admin = New-Object Security.Principal.WindowsPrincipal($identity)
        if (!$admin.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) { throw 'Elevated autostart requires an explicit local administrator session.' }
        $level = 'Highest'; $name = 'ACP-Worker-Elevated'
    }
    $principal = New-ScheduledTaskPrincipal -UserId $identity.Name -LogonType Interactive -RunLevel $level
    $trigger = New-ScheduledTaskTrigger -AtLogOn -User $identity.Name
    $settings = New-ScheduledTaskSettingsSet -MultipleInstances IgnoreNew -StartWhenAvailable -ExecutionTimeLimit ([TimeSpan]::Zero) -RestartCount 3 -RestartInterval (New-TimeSpan -Minutes 1) -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries
    Register-ScheduledTask -TaskName $name -TaskPath '\' -Action (New-ACPWorkerAction $Base) -Trigger $trigger -Principal $principal -Settings $settings -ErrorAction Stop | Out-Null
    Write-Host "WORKER_AUTOSTART_REGISTERED=$name; runs at next logon (or local Start-ScheduledTask)."
}
