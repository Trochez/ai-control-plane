# ACP distribution v0.0.1-beta.1; Windows PowerShell 5.1+
[CmdletBinding()]
param(
 [ValidateSet('Standard','Elevated','Trusted','ElevatedTrusted')][string]$Profile='Standard',
 [ValidateSet('Check','Start','Enroll','Revoke')][string]$Action='Check',
 [ValidatePattern('^[A-Za-z0-9_-]{1,40}$')][string]$Workspace='test',
 [string[]]$Roots=@(),
 [ValidateRange(1,43200)][int]$Minutes=480,
 [ValidateSet(0,39,41,42,44,45,46,47,48,49,50,52,54,55,56,57,60,61,62,63,64,65)][int]$ExpectedTools=65,
 [string]$Distro='Ubuntu',
 [switch]$VerifyWslRoot,
 [ValidatePattern('^[A-Za-z0-9_-]{1,80}
$ErrorActionPreference='Stop'
$trusted=$Profile -in @('Trusted','ElevatedTrusted')
$elevated=$Profile -in @('Elevated','ElevatedTrusted')
$identity=[Security.Principal.WindowsIdentity]::GetCurrent()
$principal=New-Object Security.Principal.WindowsPrincipal($identity)
$isAdmin=$principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
$base=Join-Path $env:LOCALAPPDATA 'ACP-CLI-Autonomy-v2'
$launcher=Join-Path $base 'Start-ACP-OneShot.ps1'
$wsl=(Get-Command wsl.exe -ErrorAction Stop).Source
$mcp='/opt/acp-mcp/ai-control-plane-mcp/bin/acp-mcp'
if(!(Test-Path -LiteralPath $launcher -PathType Leaf)){throw 'Install ACP first.'}
if($trusted -and !$Roots.Count -and $Action -ne 'Revoke'){throw 'Specify explicit -Roots for the trusted profile.'}
foreach($r in $Roots){if($r -notmatch '^[A-Za-z0-9_-]{1,60}$'){throw 'Invalid root alias'}}
if($Action -eq 'Enroll' -and !$trusted){throw 'Enrollment requires a Trusted profile.'}
if($Action -in @('Enroll','Revoke') -or ($Action -eq 'Start' -and $elevated) -or $VerifyWslRoot){
 if([Console]::IsInputRedirected){throw 'Use a local interactive terminal; no automated approval or root diagnostic.'}
}
if($elevated -and $Action -eq 'Start' -and !$isAdmin){throw 'Open local Administrator PowerShell.'}
# Preserve the actual gateway account. Root is never used for gateway commands.
$uid=@(& $wsl -d $Distro -u acpmcp --exec id -u)
if($LASTEXITCODE -ne 0 -or $uid.Count -ne 1 -or $uid[0].Trim() -notmatch '^[1-9][0-9]*$'){throw 'Expected non-root acpmcp gateway account.'}
if($VerifyWslRoot){
 $rootUid=@(& $wsl -d $Distro -u root --exec id -u)
 if($LASTEXITCODE -ne 0 -or $rootUid.Count -ne 1 -or $rootUid[0].Trim() -ne '0'){throw 'WSL root diagnostic failed'}
 Write-Host 'WSL_LOCAL_ROOT_DIAGNOSTIC=PASS (not gateway execution)'
}
if($Action -eq 'Enroll'){
 Write-Warning 'Selected roots permit arbitrary commands with ALL gateway-user privileges for the requested period. CWD is not a sandbox. No automated consent.'
 $wslArgs=@('-d',$Distro,'-u','acpmcp','--exec',$mcp,'admin','trust-commands','--root')+@($Roots)+@('--minutes',[string]$Minutes)
 & $wsl @wslArgs
 if($LASTEXITCODE -ne 0){throw 'Local enrollment declined or failed.'}
}
if($Action -eq 'Revoke'){
 & $wsl -d $Distro -u acpmcp --exec $mcp admin revoke-command-trust
 if($LASTEXITCODE -ne 0){throw 'Revocation declined or failed.'}
}
$lines=@(& $wsl -d $Distro -u acpmcp --exec $mcp admin command-trust-status)
if($LASTEXITCODE -ne 0){throw 'Cannot read gateway command trust.'}
$status=($lines -join [Environment]::NewLine) | ConvertFrom-Json
$missing=@()
if($trusted -and $Action -ne 'Revoke'){
 foreach($r in $Roots){
  $entry=$status.PSObject.Properties[$r]
  if(!$entry -or $entry.Value.active -ne $true -or [double]$entry.Value.expires_at -le ([DateTimeOffset]::UtcNow.ToUnixTimeSeconds())){$missing+=@($r)}
 }
}
[ordered]@{distribution='0.0.1-beta.1';profile=$Profile;action=$Action;windows_admin=$isAdmin;gateway_uid=[int]$uid[0];expected_tools=$ExpectedTools;missing_trusted_roots=$missing;other_approval_actions_unchanged=$true;trust_isolation=$false} | ConvertTo-Json -Compress
if($missing.Count){throw ('Missing or expired local command trust: '+($missing -join ', '))}
if($Action -eq 'Start'){
 $launch=@{Workspace=$Workspace;ExpectedTools=$ExpectedTools;TunnelProfile=$TunnelProfile;NonInteractive=$NonInteractive}
 if($elevated){$launch.Elevated=$true}
 & $launcher @launch
}
)][string]$TunnelProfile='pax-nvidia',
 [switch]$NonInteractive
)
$ErrorActionPreference='Stop'
$trusted=$Profile -in @('Trusted','ElevatedTrusted')
$elevated=$Profile -in @('Elevated','ElevatedTrusted')
$identity=[Security.Principal.WindowsIdentity]::GetCurrent()
$principal=New-Object Security.Principal.WindowsPrincipal($identity)
$isAdmin=$principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
$base=Join-Path $env:LOCALAPPDATA 'ACP-CLI-Autonomy-v2'
$launcher=Join-Path $base 'Start-ACP-OneShot.ps1'
$wsl=(Get-Command wsl.exe -ErrorAction Stop).Source
$mcp='/opt/acp-mcp/ai-control-plane-mcp/bin/acp-mcp'
if(!(Test-Path -LiteralPath $launcher -PathType Leaf)){throw 'Install ACP first.'}
if($trusted -and !$Roots.Count -and $Action -ne 'Revoke'){throw 'Specify explicit -Roots for the trusted profile.'}
foreach($r in $Roots){if($r -notmatch '^[A-Za-z0-9_-]{1,60}$'){throw 'Invalid root alias'}}
if($Action -eq 'Enroll' -and !$trusted){throw 'Enrollment requires a Trusted profile.'}
if($Action -in @('Enroll','Revoke') -or ($Action -eq 'Start' -and $elevated) -or $VerifyWslRoot){
 if([Console]::IsInputRedirected){throw 'Use a local interactive terminal; no automated approval or root diagnostic.'}
}
if($elevated -and $Action -eq 'Start' -and !$isAdmin){throw 'Open local Administrator PowerShell.'}
# Preserve the actual gateway account. Root is never used for gateway commands.
$uid=@(& $wsl -d $Distro -u acpmcp --exec id -u)
if($LASTEXITCODE -ne 0 -or $uid.Count -ne 1 -or $uid[0].Trim() -notmatch '^[1-9][0-9]*$'){throw 'Expected non-root acpmcp gateway account.'}
if($VerifyWslRoot){
 $rootUid=@(& $wsl -d $Distro -u root --exec id -u)
 if($LASTEXITCODE -ne 0 -or $rootUid.Count -ne 1 -or $rootUid[0].Trim() -ne '0'){throw 'WSL root diagnostic failed'}
 Write-Host 'WSL_LOCAL_ROOT_DIAGNOSTIC=PASS (not gateway execution)'
}
if($Action -eq 'Enroll'){
 Write-Warning 'Selected roots permit arbitrary commands with ALL gateway-user privileges for the requested period. CWD is not a sandbox. No automated consent.'
 $wslArgs=@('-d',$Distro,'-u','acpmcp','--exec',$mcp,'admin','trust-commands','--root')+@($Roots)+@('--minutes',[string]$Minutes)
 & $wsl @wslArgs
 if($LASTEXITCODE -ne 0){throw 'Local enrollment declined or failed.'}
}
if($Action -eq 'Revoke'){
 & $wsl -d $Distro -u acpmcp --exec $mcp admin revoke-command-trust
 if($LASTEXITCODE -ne 0){throw 'Revocation declined or failed.'}
}
$lines=@(& $wsl -d $Distro -u acpmcp --exec $mcp admin command-trust-status)
if($LASTEXITCODE -ne 0){throw 'Cannot read gateway command trust.'}
$status=($lines -join [Environment]::NewLine) | ConvertFrom-Json
$missing=@()
if($trusted -and $Action -ne 'Revoke'){
 foreach($r in $Roots){
  $entry=$status.PSObject.Properties[$r]
  if(!$entry -or $entry.Value.active -ne $true -or [double]$entry.Value.expires_at -le ([DateTimeOffset]::UtcNow.ToUnixTimeSeconds())){$missing+=@($r)}
 }
}
[ordered]@{distribution='0.0.1-beta.1';profile=$Profile;action=$Action;windows_admin=$isAdmin;gateway_uid=[int]$uid[0];expected_tools=$ExpectedTools;missing_trusted_roots=$missing;other_approval_actions_unchanged=$true;trust_isolation=$false} | ConvertTo-Json -Compress
if($missing.Count){throw ('Missing or expired local command trust: '+($missing -join ', '))}
if($Action -eq 'Start'){
 $launch=@{Workspace=$Workspace;ExpectedTools=$ExpectedTools}
 if($elevated){$launch.Elevated=$true}
 & $launcher @launch
}
