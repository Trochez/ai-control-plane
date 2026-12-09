# Windows ACP 2.4.8-rc1 — current installation and operation

[Español](WINDOWS_GO_ES.md) · [Acceptance evidence](../../GO-CORE-ACCEPTANCE.md) · [Enhancement backlog](../../GO-ATOMIC-BACKLOG.md)

## 1. Qualified release and scope

**GO-CORE: PASS, 8/8**, on the owner's existing Windows host after the actual reboot on 2026-12-08 (Colombia). Both proxy and worker 2.4.8-rc1, SQLite schema 8, Monitor V7, 49 combined tools on the tested 31-tool rc3 gateway. The qualified runtime source is commit c3d4e12fad10f6a00a3f26d7a73f572c1c600b51 on feat/adaptive-scheduler-v3 (PR #5). Windows 161/161 tests, CI 6/6 on Python 3.11–3.13 (Windows/Linux), 24 matching installed files, 100 prior jobs and 96 sessions preserved. Forge remote new/resume and isolated locally selected Pax passed. This is the local Windows operational GO, not a public stable release or certification of every historical backlog item. Main and older branches are not equivalent to this candidate.

## 2. Fresh Windows installation (one time)

Use Windows 10/11, WSL2 Ubuntu, Git, Python 3.11+ (3.12 tested), and a compatible native headless CLI. Install WSL from a local administrator terminal if missing, then restart if requested. Use a fresh normal PowerShell for subsequent setup. Install Git/Python through their official installers or winget. Optional Pax installation: install uv and run uv tool install pydantic-ai-pax, then uv tool update-shell. Forge and Codex require their own verified native distributions. Configure and test a working provider/model inside the CLI; no particular provider, NVIDIA device or OmniRoute endpoint is required.

```powershell
$Source = Join-Path $HOME 'src\acp-v248'
git clone --branch feat/adaptive-scheduler-v3 --single-branch https://github.com/Trochez/ai-control-plane.git $Source
git -C $Source checkout --detach c3d4e12fad10f6a00a3f26d7a73f572c1c600b51
git -C $Source rev-parse HEAD
$Workspace = Join-Path $env:LOCALAPPDATA 'ACP-CLI-Test'
New-Item -ItemType Directory -Force $Workspace | Out-Null
git -C $Workspace init
wsl.exe -d Ubuntu --exec wslpath -a $Workspace
```

Use a new source directory; do not overwrite an existing checkout or initialize Git inside an existing production project. Record the actual WSL path. The existing Windows installer expects Ubuntu, user acpmcp, and /opt/acp-mcp/ai-control-plane-mcp/bin/acp-mcp. For a different environment, review and adapt these explicit paths rather than bypassing validation.

In Ubuntu as a local sudo-capable operator, for a **fresh gateway only**:
```bash
sudo apt update
sudo apt install -y python3 python3-venv git procps
id acpmcp >/dev/null 2>&1 || sudo useradd --create-home --shell /bin/bash acpmcp
sudo install -d -o acpmcp -g acpmcp /opt/acp-mcp
sudo -u acpmcp -H git clone --branch feat/adaptive-scheduler-v3 --single-branch https://github.com/Trochez/ai-control-plane.git /opt/acp-mcp
sudo -u acpmcp -H git -C /opt/acp-mcp checkout --detach c3d4e12fad10f6a00a3f26d7a73f572c1c600b51
sudo -iu acpmcp
cd /opt/acp-mcp/ai-control-plane-mcp
bash install-local.sh
nano ~/.config/acp-mcp/config.toml
```

Set the test alias in the existing [roots] table to the exact wslpath output. Preserve other defaults; no public bind, root worker, blanket permissions or secrets in Git. See [base gateway configuration](INSTALL_EN.md#3-configure-roots-and-permissions). Run ./bin/acp-mcp doctor and ./bin/acp-mcp selfcheck as acpmcp. Exit to Windows. An existing compatible gateway (including the owner's rc3) must be preserved, not downgraded to the branch's gateway. Test the actual gateway and tool count.

```powershell
$env:PYTHONUTF8 = '1'
$env:PYTHONIOENCODING = 'utf-8'
$Autonomy = Join-Path $Source 'ai-control-plane-mcp\cli-autonomy'
$Base = Join-Path $env:LOCALAPPDATA 'ACP-CLI-Autonomy-v2'
if (Test-Path "$Base\config.json") { throw 'Existing installation: use maintenance procedure, not fresh install' }
& "$Autonomy\install.ps1" -Workspace $Workspace -Alias test -DefaultAdapter forge -InstallDependencies -EnableAutonomousAgents
if ($LASTEXITCODE -ne 0) { throw 'Installation failed' }
python "$Base\probe.py" "$Base\config.json"
python "$Base\bridge.py" --config "$Base\config.json" doctor
```

If Forge is not on PATH, supply -ForgePath with the actual absolute executable. Substitute -DefaultAdapter pax for a locally qualified Pax installation. Codex is optional, not part of this host's GO. The installer runs tests, validates CLI flags and base selfcheck, requires explicit opt-in, and refuses an existing config. Adaptive scheduling is default (minimum logical target 2, maximum null); -FixedWorkers explicitly opts into legacy fixed concurrency. psutil is required. Do not use historical updaters targeting 2.2/2.3 to upgrade this version.

The probe validates discovery and essential names. The installed rc3 combination has 49 tools, the rc2-based variant may have a different supported count; record the actual verified result rather than forcing 49 everywhere. 50 is reserved for the locally enabled fixed experimental recovery profile, which is outside GO-CORE and disabled. Discovery alone is not inference acceptance.

## 3. Remote connection and OneShot startup

Local STDIO clients can register absolute Python, bridge.py, --config, absolute config.json and serve as separate arguments, and run the worker separately. No tunnel is needed for local-only STDIO.

For ChatGPT remote, use an eligible account/workspace and the official [Secure MCP Tunnel guide](https://developers.openai.com/api/docs/guides/secure-mcp-tunnels). Install the verified Windows tunnel-client executable from the official distribution, on PATH; create/reuse the intended tunnel in Platform and a restricted runtime key. Load CONTROL_PLANE_API_KEY privately in the local environment, not in arguments, Git, logs or chat. The launcher's fixed profile name pax-nvidia is historical; it does not select a CLI or model.

```powershell
$Base = Join-Path $env:LOCALAPPDATA 'ACP-CLI-Autonomy-v2'
$Py = (Get-Command python.exe).Source
$McpCommand = '"{0}" "{1}" --config "{2}" serve' -f $Py.Replace('\','/'),"$Base\bridge.py".Replace('\','/'),"$Base\config.json".Replace('\','/')
$Profile = Join-Path $env:APPDATA 'tunnel-client\pax-nvidia.yaml'
if (Test-Path $Profile) { throw 'Existing profile: review and preserve it; do not overwrite' }
$TunnelId = Read-Host 'Tunnel ID from Platform'
tunnel-client init --sample sample_mcp_stdio_local --profile pax-nvidia --tunnel-id $TunnelId --mcp-command $McpCommand
if ($LASTEXITCODE -ne 0) { throw 'Tunnel profile initialization failed' }
tunnel-client doctor --profile pax-nvidia --explain
```

Before starting the tunnel, load the key in the same local PowerShell session (if a trusted local credential workflow has not already provided it). This example keeps the key out of command history and does not persist it:

```powershell
if (-not $env:CONTROL_PLANE_API_KEY) {
    $secret = Read-Host 'Tunnel runtime API key' -AsSecureString
    $ptr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secret)
    try {
        $env:CONTROL_PLANE_API_KEY = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($ptr)
        if ([string]::IsNullOrWhiteSpace($env:CONTROL_PLANE_API_KEY)) { throw 'Empty key' }
    } finally {
        [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($ptr)
        Remove-Variable secret,ptr -ErrorAction SilentlyContinue
    }
}
```

For an existing profile, keep the tunnel identity and credential reference, review the exact Windows bridge serve command locally and back up the YAML privately if changes are needed. Detailed historical credential-loading examples remain under [tunnel setup](../../README.md#4-openai-secure-mcp-tunnel-setup-once-skip-for-local-only-stdio); use the current version/count here.

After configuration, on the **qualified host**, use a local administrator PowerShell if the worker/tunnel are not already running:
```powershell
& "$env:LOCALAPPDATA\ACP-CLI-Autonomy-v2\Start-ACP-OneShot.ps1" -ExpectedTools 49 -Elevated
```
Omit -Elevated for normal privileges; on another installation use the count verified by probe. The elevated launcher requires an actual local interactive admin token. Do not duplicate a worker/tunnel. It starts services as needed, does not configure automatic Windows login/startup, and local readiness is not remote acceptance. Start the local provider separately if applicable. Refresh or reconnect the custom MCP plugin if the old session was terminated or not initialized; verify agent_info, agent_scheduler_snapshot if exposed, list_roots, grants, and a new exact-response test job. The forwarded server_info is the base gateway identity, not the Windows worker version. A stale connector schema may omit new tools even when the local discovery is correct.

After connecting the plugin to the same tunnel, make a real test in workspace test. Call agent_info first and require verified worker, correct selected adapter and no block. Submit a unique request (omit adapter to respect local selection), for example:

```json
{
  "workspace": "test",
  "idempotency_key": "replace-with-unique-acceptance-key",
  "prompt": "Respond only ACP_ACCEPTANCE_OK. Do not use tools, execute commands, read or write files."
}
```

Use agent_submit, then agent_status and agent_result with the returned job ID. Require SUCCEEDED, exit 0 and exact marker; inspect actual effects where applicable. For intentional resume, use the returned session ID, a different idempotency key, and another exact harmless response. Do not count executable discovery, queued state or a provider TCP connection as successful inference.

## 4. Daily use, adapter selection, concurrency and monitoring

From the local terminal, with no active or queued work, select an already registered adapter without changing provider/model settings:
```powershell
$Start = Join-Path $env:LOCALAPPDATA 'ACP-CLI-Autonomy-v2\Start-ACP-OneShot.ps1'
& $Start -CLI forge -SelectOnly
# Alternatively select pax, or use -ChooseCLI -SelectOnly.
```
Omit -CLI during ordinary startup to preserve local selection. The remote caller cannot force an unrelated adapter. Existing sessions remain bound to their adapter; use a new idempotency key and the same session_id for an intentional resume, omit session_id for a new session. Reuse the original idempotency key only for the identical request. Forge templates explicitly use --mode bypass (Full) for new/resumed jobs, so only use trusted workspaces/instructions. Full is not a sandbox or OS elevation. No universal automatic approval or arbitrary remote root grant.

The scheduler adapts concurrency to CPU, RAM, disk, optional I/O, provider and VRAM measurements/reservations. No fixed maximum does not mean unlimited admission. Same-workspace jobs remain serialized; declared shared/exclusive resources and provider groups can constrain other jobs. Per-device VRAM inventory is optional (AMD sysfs or NVIDIA NVML/nvidia-smi), conservative and not hard affinity. Missing required metrics deny adaptive admission. Optional provider_groups are operator-declared concurrency budgets, not measured model quotas. No automatic blind replay after launch; only safe pre-launch fallback or future-job routing.

For meaningful explicit task totals use agent_submit_graph (nodes/name/workspace/prompt/depends_on, unique idempotency_key; optional priority and external dependencies), and agent_graph_status. Example:
```json
{"idempotency_key":"example-graph-unique-001","nodes":[{"name":"first","workspace":"test","prompt":"Respond only STEP_ONE_OK; do not use tools."},{"name":"second","workspace":"test","prompt":"Respond only STEP_TWO_OK; do not use tools.","depends_on":["first"]}]}
```
On any fresh Windows installation, use the installed monitor:
```powershell
python "$env:LOCALAPPDATA\ACP-CLI-Autonomy-v2\monitor_adaptive.py" --all --details --interval 1
```
On the qualified owner host, the existing shortcut also works:
```powershell
python "D:\works\ai-control-plane\Monitor-ACP-Adaptive.py" --all --details --interval 1
```
Use --graph-id ID instead of --all to follow one graph; --once prints one frame. Ctrl+C closes only the monitor. V7 displays active/queued jobs, explicit task progress, resource activity, blocked work, and evidence-based ETA or N/D. Reported plan units are opt-in (progress_plan_enabled=true on a fresh compatible schema, or locally configured progress_plan_workspaces); the Pax qualification passed, but arbitrary Forge internal plans are not exposed reliably. Explicit DAG progress is the proven Forge alternative. Tool call completion is activity, not semantic completion; no invented global percentage or guaranteed ETA. Optional queue_eta_calibration.py is a read-only retrospective report, not prospective prediction.

## 5. Existing installation, approvals and maintenance

If already running the qualified v248 code, **do not reinstall, restart, overwrite config or repeat the GO tests just to apply this documentation**. For another or older installation, use a locally reviewed, version-specific migration: drain jobs, pause submissions, stop only identified idle worker and tunnel locally if required, verify code/config hashes, back up private code/config/SQLite consistently (SQLite backup API), preserve grants, session IDs and queue, check exact installed version and candidate CI, then qualify the updated installation. No general cross-version updater has been qualified for every older release. Do not copy a new bridge.py alone into an older runtime. Do not restore an old database over newer jobs. Isolated schema rollback was tested; destructive live restore was not. Keep backups out of Git.

Local research grants are scoped and expiring; inspect research_grants and existing gateway approvals. Ordinary agent jobs require local opt-in, not blanket approval for legacy actions. Keep exact action authorization or reviewed narrow persistent grants as documented in [security](../SECURITY.md). Never grant arbitrary remote root or bypass access policy. Register real project aliases in both bridge config and gateway roots with services stopped and paths reviewed; do not expose home, drive roots, secrets, config/state or overlapping workspaces.

Queued cancellation uses agent_cancel_queued. Running stop uses the local exact-job command with identity and reviewed reason:
```powershell
python "$Base\bridge.py" --config "$Base\config.json" request-stop --job-id "<job-id>" --workspace "<workspace>" --reason "<reviewed reason>"
```
Inspect possible external effects and detached descendants before acknowledging a blocked workspace with ack-recovery. Never blindly retry an interrupted job. The fixed transactional recovery fixture recovered seven unique receipts after a controlled crash; this is not automatic Forge/Pax recovery. See [recovery contract](../cli-autonomy/RECOVERY-MCP.md).

Only scheduler fields in the documented reload allowlist can reload; incompatible changes require coordinated restart and requalification. Use [2.4.8 details](../cli-autonomy/ADAPTIVE-V248.md) and [boot acceptance](../cli-autonomy/BOOT-QUALIFICATION.md). The actual GO is [the eight-gate record](../../GO-CORE-ACCEPTANCE.md). Advanced online isolation, hard GPU affinity, arbitrary native recovery, automatic artifact reuse, calibrated ETA, macOS/root execution and upstream stable release remain deferred, not completed. No further steps are required on the qualified host for GO-CORE.
