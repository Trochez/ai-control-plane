[CmdletBinding()]
param(
    [switch]$Apply,
    [switch]$SelfTest,
    [switch]$ProbeApplyBlock,
    [string]$LegacyLauncherPath = '',
    [string]$ExpectedLauncherSha256 = '',
    [string]$VerifiedProfile = ''
)
Set-StrictMode -Version 2.0
$ErrorActionPreference = 'Stop'

function Get-Sha256([string]$Path) {
    $stream = [IO.File]::Open($Path, [IO.FileMode]::Open, [IO.FileAccess]::Read, [IO.FileShare]::Read)
    try {
        $sha = [Security.Cryptography.SHA256]::Create()
        try { ([BitConverter]::ToString($sha.ComputeHash($stream))).Replace('-', '').ToLowerInvariant() }
        finally { $sha.Dispose() }
    } finally { $stream.Dispose() }
}
function Test-LegacyLauncher([string]$Path, [string]$ExpectedHash, [string]$Profile) {
    if ([string]::IsNullOrWhiteSpace($ExpectedHash) -or $ExpectedHash -notmatch '^[0-9a-fA-F]{64}$') { throw 'A reviewed SHA-256 is required.' }
    if ([string]::IsNullOrWhiteSpace($Profile) -or $Profile -notmatch '^[A-Za-z0-9_-]{1,80}$') { throw 'An explicit verified profile is required.' }
    if (!(Test-Path -LiteralPath $Path -PathType Leaf)) { throw 'Legacy launcher is absent.' }
    if ((Get-Sha256 $Path) -ne $ExpectedHash.ToLowerInvariant()) { throw 'Legacy launcher hash differs from reviewed evidence.' }
    $tokens = $null; $errors = $null
    $ast = [Management.Automation.Language.Parser]::ParseFile($Path, [ref]$tokens, [ref]$errors)
    if (@($errors).Count -gt 0) { throw 'Legacy launcher does not parse.' }
    $matches = @($ast.FindAll({
        param($node)
        if ($node -isnot [Management.Automation.Language.CommandAst]) { return $false }
        $node.GetCommandName() -ceq 'tunnel-client.exe'
    }, $true))
    if ($matches.Count -ne 1) { throw 'Launcher AST must contain exactly one literal tunnel-client.exe run --profile matching the verified profile.' }
    $elements = @($matches[0].CommandElements)
    if ($elements.Count -ne 4 -or $elements[0].Extent.Text -cne 'tunnel-client.exe' -or
        $elements[1].Extent.Text -cne 'run' -or $elements[2].Extent.Text -cne '--profile' -or
        $elements[3] -isnot [Management.Automation.Language.StringConstantExpressionAst] -or
        $elements[3].Value -cne $Profile) {
        throw 'Launcher AST must contain exactly one literal tunnel-client.exe run --profile matching the verified profile.'
    }
    return $true
}

if ($SelfTest) {
    Write-Output 'STATIC_SELFTEST=PASS; APPLY_DISABLED_PENDING_CERTIFICATION'
    return
}
if ($ProbeApplyBlock) {
    try { & $PSCommandPath -Apply; throw 'Apply unexpectedly returned.' }
    catch {
        if ($_.Exception.Message -notmatch 'Apply is disabled until') { throw }
    }
    Write-Output 'APPLY_BLOCK=PASS'
    return
}
if ($Apply) { throw 'Apply is disabled until a reviewed installation-specific payload, legacy-launcher compatibility proof, rollback plan, and Windows runtime acceptance are available.' }
if (![string]::IsNullOrWhiteSpace($LegacyLauncherPath) -or ![string]::IsNullOrWhiteSpace($ExpectedLauncherSha256) -or ![string]::IsNullOrWhiteSpace($VerifiedProfile)) {
    Test-LegacyLauncher $LegacyLauncherPath $ExpectedLauncherSha256 $VerifiedProfile | Out-Null
}
Write-Output 'PREFLIGHT_PASS_STATIC_ONLY; APPLY_DISABLED_PENDING_CERTIFICATION'
