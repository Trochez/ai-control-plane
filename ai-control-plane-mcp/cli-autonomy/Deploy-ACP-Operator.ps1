[CmdletBinding()]
param(
    [Parameter(Mandatory=$true)][ValidateSet('Check','Apply')][string]$Mode,
    [string]$InstallRoot = (Join-Path $env:LOCALAPPDATA 'ACP-CLI-Autonomy-v2'),
    [string]$EvidencePath = (Join-Path $PSScriptRoot 'acp-deploy-evidence.json'),
    [ValidateSet('acp-recovered-20261223-164250')][string]$ExpectedProfile = 'acp-recovered-20261223-164250',
    [string]$Confirmation = ''
)
Set-StrictMode -Version 2.0
$ErrorActionPreference = 'Stop'
$origin = 'https://chatgpt.com/g/g-p-6aacc8c63ee081918f198e49f3d5e03e-agentic-pipeline/c/6b317bb7-a7c4-83ea-8a0e-2295d7a1475b'
function Get-Sha256([string]$Path) { $s=[IO.File]::Open($Path,[IO.FileMode]::Open,[IO.FileAccess]::Read,[IO.FileShare]::Read); try{$h=[Security.Cryptography.SHA256]::Create();try{return ([BitConverter]::ToString($h.ComputeHash($s))).Replace('-','').ToLowerInvariant()}finally{$h.Dispose()}}finally{$s.Dispose()} }
function Get-Identity {
    if(!(Test-Path -LiteralPath $InstallRoot -PathType Container)){throw "Installation root absent: $InstallRoot"}
    $root=(Resolve-Path -LiteralPath $InstallRoot).Path.TrimEnd('\');if($root -cne $InstallRoot.TrimEnd('\')){throw 'Canonical installation path required.'}
    $config=Join-Path $root 'config.json';$manifest=Join-Path (Split-Path -Parent $PSScriptRoot) 'installed-source-manifest.json'
    foreach($p in @($config,$manifest)){if(!(Test-Path -LiteralPath $p -PathType Leaf)){throw "Required file absent: $p"}}
    $c=Get-Content -LiteralPath $config -Raw -Encoding UTF8|ConvertFrom-Json;$profileProperty=$c.PSObject.Properties['tunnel_profile'];if(!$profileProperty -or [string]$profileProperty.Value -cne $ExpectedProfile){throw 'Tunnel profile identity mismatch.'}
    if(!$c.state_dir -or !($c.state_dir -is [string])){throw 'Configured state_dir is required.'};$state=[string]$c.state_dir;if(![IO.Path]::IsPathRooted($state)){$state=Join-Path (Split-Path -Parent $config) $state};$state=(Resolve-Path -LiteralPath $state -ErrorAction Stop).Path
    if(!(Test-Path -LiteralPath $state -PathType Container)){throw 'Configured state_dir is not a directory.'};$db=Join-Path $state 'jobs-v2.sqlite3';$batchDb=Join-Path $state 'normal-batches.sqlite3'
    foreach($p in @($db,$batchDb)){if(!(Test-Path -LiteralPath $p -PathType Leaf)){throw "Required state database absent: $p"}}
    return [pscustomobject]@{Root=$root;State=$state;Config=$config;Database=$db;BatchDatabase=$batchDb;Manifest=$manifest;ConfigHash=(Get-Sha256 $config);DatabaseHash=(Get-Sha256 $db);BatchDatabaseHash=(Get-Sha256 $batchDb);ManifestHash=(Get-Sha256 $manifest);ConfigObject=$c}
}
function Get-TargetConfig($id){$target=[ordered]@{};foreach($p in $id.ConfigObject.PSObject.Properties){$target[$p.Name]=$p.Value};$target['recoverable_dispatch']=[ordered]@{enabled=$true;origin_url=$origin;workspaces=@('ai_control_plane');adapters=@('forge')};return (ConvertTo-Json -InputObject $target -Depth 100)+"`r`n"}
function Assert-Quiet($id){if(Get-Process tunnel-client -ErrorAction SilentlyContinue){throw 'Tunnel process running; no process was stopped.'};$p=@(Get-CimInstance Win32_Process|Where-Object{$_.CommandLine -and $_.CommandLine.IndexOf($id.Root,[StringComparison]::OrdinalIgnoreCase)-ge 0 -and $_.Name -match '^(python(w)?|powershell|pwsh|wscript)\.exe$'});if($p.Count){throw 'ACP process references installation; no process was stopped.'}}
function Get-DbSnapshot([string]$Path){$code=@'
import json,sqlite3,sys
c=sqlite3.connect('file:'+sys.argv[1].replace('\\','/')+'?mode=ro',uri=True,timeout=15);c.execute('PRAGMA query_only=ON');t={r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'")}
if not t:raise SystemExit('unsupported empty schema')
jobs=dict(c.execute('SELECT status,count(*) FROM jobs GROUP BY status')) if 'jobs' in t else {}
reservations=c.execute("SELECT count(*) FROM adaptive_reservations WHERE status='reserved'").fetchone()[0] if 'adaptive_reservations' in t else 0
pending=[]
if 'outbox' in t:
 cols={r[1] for r in c.execute('PRAGMA table_info(outbox)')}
 if 'state' in cols:pending=[list(r) for r in c.execute("SELECT * FROM outbox WHERE upper(state) IN ('PENDING','RETRY','READY') ORDER BY 1")]
active_batches={}
if 'batches' in t and 'state' in {r[1] for r in c.execute('PRAGMA table_info(batches)')}:active_batches=dict(c.execute("SELECT state,count(*) FROM batches WHERE upper(state) NOT IN ('COMPLETE','FAILED','CANCELLED','REJECTED') GROUP BY state"))
print(json.dumps({'jobs':jobs,'reservations':reservations,'pending':pending,'active_batches':active_batches},sort_keys=True,separators=(',',':')))
'@;$python=(Get-Command python.exe -ErrorAction Stop).Source;$b=[Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($code));$out=@(& $python -c "import base64;exec(base64.b64decode('$b'))" $Path);if($LASTEXITCODE-ne 0){throw 'Read-only SQLite inspection failed.'};$s=($out-join "`n")|ConvertFrom-Json;$busy=@($s.jobs.PSObject.Properties|Where-Object{$_.Name-in @('QUEUED','RUNNING','PENDING')-and[int]$_.Value-gt 0});$active=@($s.active_batches.PSObject.Properties|Where-Object{[int]$_.Value-gt 0});if($busy.Count-or[int]$s.reservations-ne 0-or$s.pending.Count-or$active.Count){throw 'Queued/running jobs, pending outbox, active batches, or reservations prevent deployment.'};return $s}
function Get-Assessment{$id=Get-Identity;Assert-Quiet $id;$db=Get-DbSnapshot $id.Database;$batchDb=Get-DbSnapshot $id.BatchDatabase;$json=Get-TargetConfig $id;$sha=[Security.Cryptography.SHA256]::Create();try{$phash=([BitConverter]::ToString($sha.ComputeHash([Text.Encoding]::UTF8.GetBytes($json)))).Replace('-','').ToLowerInvariant()}finally{$sha.Dispose()};return [pscustomobject]@{Identity=$id;Snapshot=$db;BatchSnapshot=$batchDb;ProposedJson=$json;ProposedHash=$phash}}
function Write-Evidence($a){$e=[ordered]@{format='ACP-DEPLOY-OPERATOR-3';created_utc=[DateTime]::UtcNow.ToString('o');mode='CHECK_ONLY';install_root=$a.Identity.Root;state_dir=$a.Identity.State;config_sha256=$a.Identity.ConfigHash;database_sha256=$a.Identity.DatabaseHash;batch_database_sha256=$a.Identity.BatchDatabaseHash;manifest_sha256=$a.Identity.ManifestHash;profile=$ExpectedProfile;origin_url=$origin;workspaces=@('ai_control_plane');adapters=@('forge');proposed_config_sha256=$a.ProposedHash;jobs=$a.Snapshot.jobs;active_reservations=[int]$a.Snapshot.reservations;batch_jobs=$a.BatchSnapshot.jobs;batch_reservations=[int]$a.BatchSnapshot.reservations;apply_confirmation='APPLY_ACP_65';apply_not_performed=$true};$parent=Split-Path -Parent $EvidencePath;if(!(Test-Path -LiteralPath $parent -PathType Container)){New-Item -ItemType Directory -Path $parent -Force|Out-Null};$tmp=$EvidencePath+'.tmp-'+[Guid]::NewGuid().ToString('N');[IO.File]::WriteAllText($tmp,(ConvertTo-Json -InputObject $e -Depth 30)+"`r`n",(New-Object Text.UTF8Encoding($false)));Move-Item -LiteralPath $tmp -Destination $EvidencePath -Force;Write-Output "CHECK_PASS; evidence=$([IO.Path]::GetFullPath($EvidencePath)); config_sha256=$($a.Identity.ConfigHash); database_sha256=$($a.Identity.DatabaseHash); batch_database_sha256=$($a.Identity.BatchDatabaseHash); manifest_sha256=$($a.Identity.ManifestHash); proposed_config_sha256=$($a.ProposedHash)"}
if($Mode-eq 'Check'){Write-Evidence (Get-Assessment);return}
if($Confirmation-cne 'APPLY_ACP_65'){throw 'Exact -Confirmation APPLY_ACP_65 required.'};if(!(Test-Path -LiteralPath $EvidencePath -PathType Leaf)){throw "Reviewed Check evidence absent: $EvidencePath"};$review=Get-Content -LiteralPath $EvidencePath -Raw -Encoding UTF8|ConvertFrom-Json;if($review.format-cne 'ACP-DEPLOY-OPERATOR-3'-or$review.apply_not_performed-ne $true){throw 'Unsupported or already-applied evidence.'};$a=Get-Assessment
if($review.install_root-cne $a.Identity.Root-or$review.profile-cne $ExpectedProfile-or$review.origin_url-cne $origin-or(@($review.workspaces)-join ',')-cne 'ai_control_plane'-or(@($review.adapters)-join ',')-cne 'forge'){throw 'Reviewed evidence target mismatch.'}
if($review.state_dir-cne $a.Identity.State-or$review.config_sha256-cne $a.Identity.ConfigHash-or$review.database_sha256-cne $a.Identity.DatabaseHash-or$review.batch_database_sha256-cne $a.Identity.BatchDatabaseHash-or$review.manifest_sha256-cne $a.Identity.ManifestHash-or$review.proposed_config_sha256-cne $a.ProposedHash){throw 'Reviewed evidence hashes no longer match local identity.'}
$migrator=Join-Path $PSScriptRoot 'Migrate-ACP-Coordinator.ps1';if(!(Test-Path -LiteralPath $migrator -PathType Leaf)){throw "PR15 migrator absent: $migrator"};$backup=$a.Identity.Config+'.pre-acp-deploy-'+[DateTime]::UtcNow.ToString('yyyyMMddTHHmmssZ');$temp=$a.Identity.Config+'.tmp-'+[Guid]::NewGuid().ToString('N');Copy-Item -LiteralPath $a.Identity.Config -Destination $backup -ErrorAction Stop
try{[IO.File]::WriteAllText($temp,$a.ProposedJson,(New-Object Text.UTF8Encoding($false)));$null=Get-Content -LiteralPath $temp -Raw -Encoding UTF8|ConvertFrom-Json;if((Get-Sha256 $a.Identity.Config)-cne $a.Identity.ConfigHash){throw 'config changed before transaction.'}
    & $migrator -Apply -InstallRoot $InstallRoot -ExpectedConfigSha256 $a.Identity.ConfigHash -ExpectedDatabaseSha256 $a.Identity.DatabaseHash -ExpectedBatchDatabaseSha256 $a.Identity.BatchDatabaseHash -ExpectedManifestSha256 $a.Identity.ManifestHash -ExpectedProfile $ExpectedProfile
    if($LASTEXITCODE-and$LASTEXITCODE-ne 0){throw 'PR15 migrator failed.'}
    [IO.File]::Replace($temp,$a.Identity.Config,$null,$true)
    $installed=Get-Content -LiteralPath $a.Identity.Config -Raw -Encoding UTF8|ConvertFrom-Json;$d=$installed.recoverable_dispatch;if(!$d.enabled-or$d.origin_url-cne $origin-or(@($d.workspaces)-join ',')-cne 'ai_control_plane'-or(@($d.adapters)-join ',')-cne 'forge'){throw 'Installed recoverable_dispatch validation failed.'}
    $review.mode='APPLIED';$review.applied_utc=[DateTime]::UtcNow.ToString('o');$review.config_after_sha256=Get-Sha256 $a.Identity.Config;$review.backup_path=$backup;[IO.File]::WriteAllText($EvidencePath,(ConvertTo-Json -InputObject $review -Depth 30)+"`r`n",(New-Object Text.UTF8Encoding($false)));Write-Output "APPLY_PASS; backup=$backup; worker_not_restarted=$true"
}catch{$failure=$_;Copy-Item -LiteralPath $backup -Destination $a.Identity.Config -Force;if((Get-Sha256 $a.Identity.Config)-cne $a.Identity.ConfigHash){throw "Rollback verification failed; backup=$backup; $($failure.Exception.Message)"};throw $failure}finally{if(Test-Path -LiteralPath $temp){Remove-Item -LiteralPath $temp -Force}}
