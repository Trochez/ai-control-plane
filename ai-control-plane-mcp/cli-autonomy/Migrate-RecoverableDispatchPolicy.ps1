param(
    [Parameter(Mandatory=$true)][string]$ConfigPath,
    [switch]$Apply
)
$ErrorActionPreference = 'Stop'
$origin = 'https://chatgpt.com/g/g-p-6aacc8c63ee081918f198e49f3d5e03e-agentic-pipeline/c/6b317bb7-a7c4-83ea-8a0e-2295d7a1475b'
if (-not (Test-Path -LiteralPath $ConfigPath -PathType Leaf)) { throw "Config not found: $ConfigPath" }
$resolved = (Resolve-Path -LiteralPath $ConfigPath).Path
$text = Get-Content -LiteralPath $resolved -Raw -Encoding UTF8
$pattern = '(?ms)^\[recoverable_dispatch\]\s*\r?\n.*?(?=^\[|\z)'
$section = @"
[recoverable_dispatch]
enabled = true
origin_url = "$origin"
workspaces = ["ai_control_plane"]
adapters = ["forge"]
"@
if ($text -match $pattern) { $updated = [regex]::Replace($text, $pattern, $section + "`r`n", 1) }
else { $updated = $text.TrimEnd() + "`r`n`r`n" + $section + "`r`n" }
if (-not $Apply) {
    Write-Output "Review-only. Proposed recoverable_dispatch for $resolved; rerun with -Apply to write."
    Write-Output $section
    exit 0
}
$backup = "$resolved.pre-recoverable-dispatch"
Copy-Item -LiteralPath $resolved -Destination $backup -ErrorAction Stop
[System.IO.File]::WriteAllText($resolved, $updated, [System.Text.UTF8Encoding]::new($false))
Write-Output "Updated $resolved; backup: $backup"
