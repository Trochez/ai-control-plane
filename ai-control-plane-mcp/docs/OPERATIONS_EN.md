# ACP 2.4.8-rc1: operations and recovery (2026-12-19)

Migration Apply is not certified and is blocked by the coordinator. Do not treat a source self-test or successful preflight as deployment acceptance. A synchronous `run_command` request timeout ends that request’s wait and does not report whether a spawned process stopped. An asynchronous job has its own ID and status/result lifecycle; inspect and recover it rather than starting a duplicate.

**Background worker candidate:** see [Windows startup, migration, rollback and acceptance](BACKGROUND_WORKER_EN.md). Do not declare parity without CI and live tests; OneShot includes `-VisibleConsoles` for explicit troubleshooting.


[Beta operational profiles](BETA_EN.md)

[Español](OPERATIONS_ES.md) | [Installation](INSTALL_EN.md) | [Security](../SECURITY.md)

The snapshot includes the native bridge, worker scheduler, Forge/Pax registry, monitor V9, batch ledger, V5 UI, timing probe, semantic guard V7 and durable R1. The observed combined catalog is 65 (31 gateway + 34 local). Counts are policy-dependent; fresh installation does not automatically enable project pilot or expose arbitrary workspaces.

## Daily startup

The optional read-only acceptance gate verifies installed state without starting or authorizing components. From PowerShell 5.1, use the absolute approved entry point:
```powershell
& "$env:LOCALAPPDATA\ACP-CLI-Autonomy-v2\Start-ACP-Beta-OneShot.ps1" -Action Check -DailyStart -ExpectedTools 65 -TunnelProfile 'existing-profile' -ProviderPort 20128
```
Start with `-Action Start -DailyStart -Profile Elevated` from local Administrator PowerShell (or `-Profile Standard` without elevation); use `-Action Check -DailyStart` for checking only. Pass your actual tunnel profile and explicitly configured loopback provider port; 20128 is an example. The start path uses the existing guarded OneShot to start missing worker/tunnel only. The configured stdio gateway is invoked through the combined bridge, not an invented persistent service. The check path verifies the absolute WSL executable as acpmcp and checks the actual combined gateway RPC, 65 tools, worker identity, one guardian, Forge Full, configured TCP port and selected tunnel run profile. Existing mismatched tunnels are not stopped or duplicated. No arbitrary provider command or authorization is invoked. `DAILY_LOCAL_READY=PASS` means these local gates passed, not inference, remote chat acceptance or actual durable delivery. `DAILY_START_READY=PENDING_REMOTE` requires real client calls and a separate durable acceptance test. To approve a specific pending request locally, use `wsl.exe -d Ubuntu -u acpmcp --exec /opt/acp-mcp/ai-control-plane-mcp/bin/acp-mcp admin approve REQUEST_ID`; inspect the exact arguments before approving.

In a local interactive Administrator PowerShell, when trusted elevated execution is required:
```powershell
& "$env:LOCALAPPDATA\ACP-CLI-Autonomy-v2\Start-ACP-OneShot.ps1" -ExpectedTools 65 -Elevated -TunnelProfile 'existing-profile' -ProviderPort 20128
```
The first startup must explicitly select a real profile; the verified selection is saved atomically in `tunnel-profile.json` and read by all hidden ACP launchers. Missing/corrupt/mismatched state fails closed instead of falling back to another installed profile. `ProviderPort` is optional; `DAILY_LOCAL_READY=PASS` does not certify a remote session or required destination. This migration does not stop/restart runtime or change existing tasks.

Prefer ordinary privileges otherwise; omit -Elevated. ExpectedTools 0 allows recognized alternate counts. Never duplicate workers/tunnels. Local readiness is not proof of remote handshake. Verify server_info, agent_info, list_roots and a read-only fresh-session probe.
 

### Troubleshooting: `LOCAL_READY=NO_GO: Tunnel runtime key missing`

Local worker health and `MCP_DISCOVERY_PASS` can succeed even when the tunnel runtime key is missing. The startup launcher checks `CONTROL_PLANE_API_KEY` in the process, User and Machine environments. In an **interactive** PowerShell terminal, it now prompts securely for a restricted **tunnel runtime key** if none is available. The input is hidden and is neither printed nor saved to source control or configuration files. It is inherited by the new tunnel process; never pass secrets as command-line arguments or use an admin API key.

```powershell
# Only for a previously verified 65-tool installation; otherwise use your actual count.
& "$env:LOCALAPPDATA\ACP-CLI-Autonomy-v2\Start-ACP-OneShot.ps1" -ExpectedTools 65 -Elevated -TunnelProfile 'existing-profile' -ProviderPort 20128

# Reuse a different existing profile without changing its tunnel ID:
# & "$env:LOCALAPPDATA\ACP-CLI-Autonomy-v2\Start-ACP-OneShot.ps1" -ExpectedTools 65 -Elevated -TunnelProfile 'existing-profile'
```

**Optional persistent enrollment (once per PC and Windows account).** In PowerShell, under the same account that runs MCP, enter a valid restricted tunnel runtime key.

```powershell
$Name = 'CONTROL_PLANE_API_KEY'
$Secret = Read-Host 'Tunnel Runtime Key' -AsSecureString
$Ptr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($Secret)
try {
    $Key = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($Ptr)
    if ([string]::IsNullOrWhiteSpace($Key)) { throw 'Empty key' }
    [Environment]::SetEnvironmentVariable($Name, $Key, 'User')
    [Environment]::SetEnvironmentVariable($Name, $Key, 'Process')
    if ([Environment]::GetEnvironmentVariable($Name, 'User') -cne $Key) { throw 'Persistence failed' }
    Write-Host 'TUNNEL_RUNTIME_KEY_PERSISTED=PASS'
} finally {
    [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($Ptr)
    Remove-Variable Key, Secret, Ptr -ErrorAction SilentlyContinue
}
```

The User variable survives reboot; it is not an encrypted vault and other processes under that account can read it. Do not use Machine scope or admin keys. For stronger isolation, use a secret manager and process injection with `-NonInteractive`. Never store the key in Git, YAML, arguments, history or logs. To rotate, repeat enrollment; to remove, use `[Environment]::SetEnvironmentVariable('CONTROL_PLANE_API_KEY', $null, 'User')` and `Remove-Item Env:CONTROL_PLANE_API_KEY -ErrorAction SilentlyContinue`. Coordinate tunnel-client restart after rotation.

Run OneShot with the registered profile (replace `mi-perfil`):

```powershell
& "$env:LOCALAPPDATA\ACP-CLI-Autonomy-v2\Start-ACP-OneShot.ps1" -ExpectedTools 65 -Elevated -TunnelProfile 'mi-perfil'
```

If the installed launcher is outdated, update it through the reviewed procedure; persistence does not prove remote connectivity. Verify `tunnel-client doctor`, `server_info` and `agent_info`.

The tunnel profile must be supplied explicitly; there is no default. Select the profile already associated with the correct tunnel ID; do not recreate a working tunnel, change its ID, or duplicate a running client. The launcher checks the selected profile file but does not establish a remote handshake. An already active tunnel must match the selected run profile; a mismatched or unidentified tunnel is never stopped automatically. Confirm remote connectivity separately with `server_info` and `agent_info`. Installing a GitHub change does not automatically replace the running copy in `%LOCALAPPDATA%\ACP-CLI-Autonomy-v2`; use the reviewed updater after draining work.

The launcher persists the explicitly selected profile name and path atomically in `%LOCALAPPDATA%\ACP-CLI-Autonomy-v2\tunnel-profile.json` after validating the workspace and confirming the profile YAML exists. This is a per-user selection record, not a copy of tunnel credentials or YAML; it does not change the tunnel ID, start a tunnel, or establish remote connectivity. Existing private profile files are never overwritten. To select a different profile, rerun OneShot with its explicit `-TunnelProfile` value; verify the saved JSON locally and separately verify `server_info` and `agent_info`.

## Fresh installation
Follow the root README, install the WSL gateway from the same source snapshot, create the restricted service account, configure local roots and verified Forge/Pax executables, install Python and psutil. Invoke cli-autonomy/install.ps1 with -Workspace, -Alias test, -DefaultAdapter forge, -EnableAutonomousAgents. Optional -EnableRecoverableBatches -ChatUrls requires exact canonical chat URLs and explicit opt-in. Configure the intended private tunnel profile with runtime key injected locally; never commit keys. For configuration-specific pilot V7 use explicit reviewed local policy (test only, registered chat, Forge, ai_control_plane root, id ACP-REAL-PILOT-20261215-v7); pinned evidence artifacts are local and not shipped, so do not enable the pilot without them. A clean-PC install has not been independently tested.

## Existing installation
Use Update-ACP-OneShot.ps1 without -Apply to check hashes; drain jobs and review pending batches, stop worker/tunnel locally, then use -Apply and confirm. The updater preserves config/state and restores overwritten files on an error; backup is printed. It updates Windows files only, not the WSL gateway; check gateway compatibility separately. Never run older incremental scripts on this snapshot; historical scripts are archived references, not standalone installers.

### Existing local tunnel-profile patch migration
Do not run `install.ps1` over an existing installation. If a local patch currently supplies a default profile, leave its files and running worker/tunnel untouched until this migration is approved. Record the exact locally verified profile name and confirm `%APPDATA%\tunnel-client\<name>.yaml` exists; never copy or publish its contents. In local PowerShell, run the source updater without `-Apply` to validate its manifest and scripts. Securely retain its `release-backup-*` (overwritten startup scripts and task XML), plus the existing configuration backup; do not delete operator backup `backup-profile-20261231-173456`. Pause submissions, verify zero RUNNING/PENDING jobs and reconcile pending reservations/deliveries; obtain approval before stopping any identified runtime. Only in the approved maintenance window, run the updater with `-Apply`, type exact confirmation `APPLY_ACP_65`, and record its backup path. It must leave `config.json`, state/ledgers and tunnel YAML unchanged. Before any restart, explicitly enroll the existing profile with the updated OneShot: `& "$env:LOCALAPPDATA\ACP-CLI-Autonomy-v2\Start-ACP-OneShot.ps1" -ExpectedTools 65 -TunnelProfile '<verified-name>'` (add `-Elevated` only if the existing approved runtime requires it). This atomically writes `tunnel-profile.json`, replacing the local default behavior with generic per-user selection. Verify stored JSON name/path against the real YAML and installed hashes; review process/task identity before separately approved restart. On mismatch, keep runtime stopped and restore updater-backed files/task actions; preserve config/state and original patch backup. Never restore an older database over newer live state. No reboot is required.

## Batch operation
Preflight, submit one batch with unique idempotency key, explicit opt_in=true and recoverable_active_view, exact origin URL. Finish chat turn; restore the original component after interruption (reopen/refresh when needed). Pull batch_results until next=null; verify digest independently; ACK once with original event ID and digest. COMPLETE or SUCCEEDED does not imply semantic success. Never resubmit uncertain dispatch or delivery; reconcile same key and existing batch. An ACK records review, not success.
 
D01-D07 demonstrated scoped recoverable delivery including expired 30-minute lease (D07-A, LEASE_RECOVERED, 43m29s result pending), reopen and restart/power-cycle recovery evidence. D07-B delivery passed but Forge workload failed. Historical latency NO-GOs remain historical. No maximum delivery latency criterion now. The original live widget is still required; no closed-browser wakeup or unlimited-duration guarantee, and no claim of authenticated host origin. MCP Events is isolated experimental code, not installed or certified for normal chat.

[Root broker: scoped administration](ADMIN_WSL_EN.md)

## Security and troubleshooting
Full/elevated Forge can access the OS with inherited privileges; only trusted workspaces/jobs. Arbitrary command trust is local, opt-in, time-bounded, not a sandbox. Inspect/revoke via gateway admin help; keep default local approvals for untrusted jobs. On transient initialize errors retry read-only health with backoff; don't replay writes. Keep real config, state, grants, credentials and chat URLs outside git. Never expose gateway HTTP publicly.
