# AI Control Plane — MCP bridge, durable CLI agents and normal ChatGPT

Migration gate: the source-only coordinator rejects `-Apply` until the installation-specific payload, launcher profile/hash, rollback, and Windows acceptance are certified. See [migration notes](ai-control-plane-mcp/docs/MIGRATION_EN.md). A synchronous `run_command` timeout is distinct from asynchronous job lifecycle.

**Background worker candidate:** see [Windows startup, migration, rollback and acceptance](ai-control-plane-mcp/docs/BACKGROUND_WORKER_EN.md). Do not declare parity without CI and live tests; OneShot includes `-VisibleConsoles` for explicit troubleshooting.


**Distribution: v0.0.1-beta.1** — [Beta profiles and OneShot](ai-control-plane-mcp/docs/BETA_EN.md).

Windows ACP first startup requires explicit tunnel-profile selection. Hidden launchers use the verified per-user selection and fail closed if it is missing/corrupt. `ProviderPort` is optional; local readiness does not prove remote connectivity.

[Current release / operations](ai-control-plane-mcp/docs/OPERATIONS_EN.md)

[Español](README.es.md) · [Qualified Windows guide](https://github.com/Trochez/ai-control-plane/blob/feat/acp-recovery-audit/ai-control-plane-mcp/docs/WINDOWS_GO_EN.md) · [GO-CORE evidence](https://github.com/Trochez/ai-control-plane/blob/feat/acp-recovery-audit/GO-CORE-ACCEPTANCE.md) · [Normal-chat protocol](https://github.com/Trochez/ai-control-plane/blob/feat/acp-recovery-audit/NORMAL-CHAT-BATCH-V25.md) · [Detailed historical README](https://github.com/Trochez/ai-control-plane/blob/feat/acp-recovery-audit/README.md)

**Operational documentation updated 2026-12-19. Read this page before using older installation or upgrade examples.** AI Control Plane connects a compatible MCP client to a local durable executor independently of the CLI and model provider. Windows + WSL2 is the qualified deployment route. A local project may use the core service today; automatic normal-chat continuation is a separate acceptance gate.

| Component | Verified state |
|---|---|
| Operational core | 2.4.8-rc1, SQLite schema 8; GO-CORE 8/8 on 2026-12-08 |
| Current local gateway | 1.1.0-rc3, 31 forwarded base tools |
| Current local combined discovery | **65**, verified 2026-12-18; hosted catalog may differ |
| CLI | Forge preferred locally, Pax optional; model/provider selected natively |
| Normal-chat batches/UI | Enabled locally; allowlist **test only**, two registered test chats |
| Recoverable active-view delivery | **GO** — D01–D07 certified 2026-12-18 (incl. 30-min lease expiry, D07-A `LEASE_RECOVERED`); resumes when the original widget is restored |
| Closed-chat wakeup | **Pending** — MCP Events eligibility unverified (HTTP 429 on capabilities probe); see [roadmap](ai-control-plane-mcp/docs/CLOSED_CHAT_WAKEUP_ROADMAP_EN.md) |
| WSL admin operations | **GO** — Root Broker V1 installed and qualified 2026-12-19 (`identity`, `gateway-metadata`); see [admin guide](ai-control-plane-mcp/docs/ADMIN_WSL_EN.md) |
| Browser automatic delivery | Hold present; not qualified; keep protection |
| AB08 | Functional corrective batch verified, 7,723 independent checks |
| AB09 / AB10 | Remote init intermittency unresolved; hardened recovery candidate 257/257 tests, not deployed or security-qualified |
| AB11–AB14 | Further qualification deferred; not necessary for core use |

The current source snapshot mirrors the installed 65-tool runtime; a clean-PC end-to-end installation has not yet been independently certified.

## 1. Architecture and supported modes

```text
ChatGPT normal / local MCP client
  -> Secure MCP Tunnel (optional for local STDIO)
  -> Windows ACP bridge (STDIO) + WSL gateway
  -> durable queue / DAG / batch ledger
  -> locally selected Forge or Pax -> configured provider/model
  -> authorized workspace
  -> final results -> same-chat pull / conditional UI follow-up
```
The tunnel is outbound; do not expose a public listener. Work mode, API background jobs and dots are not required for ordinary submission and result retrieval. A normal-chat UI follow-up is conditional on host support and a live component. Linux/WSL base STDIO is supported separately; native macOS/Linux autonomous worker, online isolation, arbitrary root execution, hard GPU affinity and guaranteed ETA are not certified. No NVIDIA model, AI Loop or Temporal dependency is imposed.

## 2. Fresh installation OneShot (Windows + WSL2)

**Fresh core only, not an upgrade of an existing installation.** The following blocks are the reviewed core installation sequence; credentials, model setup, WSL first login, confirmations and any required reboot remain local/manual. Skip tools already installed. Verify official installers and configure Forge (native headless version, Full support) or Pax before installing ACP. Python 3.12 was tested; psutil is required for worker process custody. Do not disable application-control policies.

```powershell
# Administrator / Administrador: only if WSL is missing / solo si falta WSL.
wsl --install -d Ubuntu
# Restart if Windows requests it / reiniciar si Windows lo solicita.
# New normal PowerShell / PowerShell normal nuevo:
winget install --id Git.Git -e
winget install --id Python.Python.3.12 -e
# Optional for Pax / opcional para Pax:
winget install --id astral-sh.uv -e
```

Optional Pax installation (after opening a new terminal); Forge uses its own verified distribution. Test the provider with a harmless CLI prompt before ACP. OmniRoute, if used, must be started separately.

```powershell
uv tool install pydantic-ai-pax
uv tool update-shell
```

Prepare a pinned source checkout and a disposable test repo in normal PowerShell. Record the WSL path printed at the end:

```powershell
$ErrorActionPreference = 'Stop'
$Source = Join-Path $HOME 'src\acp-v248'
$Workspace = Join-Path $env:LOCALAPPDATA 'ACP-CLI-Test'
if (Test-Path $Source) { throw 'Use a new source directory' }
if (Test-Path $Workspace) { throw 'Use a new isolated test directory' }
git clone --branch main --single-branch https://github.com/Trochez/ai-control-plane.git $Source
if ($LASTEXITCODE -ne 0) { throw 'Clone failed' }
if ($LASTEXITCODE -ne 0) { throw 'Checkout failed' }
New-Item -ItemType Directory -Path $Workspace | Out-Null
git -C $Workspace init
if ($LASTEXITCODE -ne 0) { throw 'Fixture init failed' }
'ACP isolated test; do not modify files.' | Set-Content "$Workspace\AGENTS.md" -Encoding utf8
git -C $Workspace add AGENTS.md
git -C $Workspace -c user.name=ACP-Smoke -c user.email=acp-smoke@example.invalid commit -m 'Isolated test fixture'
if ($LASTEXITCODE -ne 0) { throw 'Fixture commit failed' }
wsl.exe -d Ubuntu --exec wslpath -a $Workspace
```

Open Ubuntu as the local sudo-capable operator. Run this only when no gateway is installed; preserve an existing compatible rc3 gateway rather than downgrading it:

```bash
# Ubuntu: fresh gateway only / solo gateway nuevo.
set -e
sudo apt update
sudo apt install -y python3 python3-venv git procps
id acpmcp >/dev/null 2>&1 || sudo useradd --create-home --shell /bin/bash acpmcp
test ! -e /opt/acp-mcp/.git || { echo 'Existing gateway; stop and review'; exit 1; }
sudo install -d -o acpmcp -g acpmcp /opt/acp-mcp
sudo -u acpmcp -H git clone --branch main --single-branch https://github.com/Trochez/ai-control-plane.git /opt/acp-mcp
sudo -iu acpmcp bash -c 'cd /opt/acp-mcp/ai-control-plane-mcp && bash install-local.sh'
```

Configure the actual test path in the existing `[roots]` table (do not create a duplicate TOML table). Use the printed WSL path as the value of `test`; preserve the other defaults and permissions. Do not expose drive roots, home, bridge state, credentials or overlapping paths.

```bash
sudo -iu acpmcp
nano ~/.config/acp-mcp/config.toml
# Edit only the [roots] table / editar solo la tabla [roots].
/opt/acp-mcp/ai-control-plane-mcp/bin/acp-mcp doctor
/opt/acp-mcp/ai-control-plane-mcp/bin/acp-mcp selfcheck
exit
```

Back in normal Windows PowerShell, install the Bridge in a single guarded block:

```powershell
$ErrorActionPreference = 'Stop'
$Source = Join-Path $HOME 'src\acp-v248'
$Workspace = Join-Path $env:LOCALAPPDATA 'ACP-CLI-Test'
$Base = Join-Path $env:LOCALAPPDATA 'ACP-CLI-Autonomy-v2'
$env:PYTHONUTF8 = '1'; $env:PYTHONIOENCODING = 'utf-8'
if (Test-Path "$Base\config.json") { throw 'Existing installation; do not overwrite' }
& "$Source\ai-control-plane-mcp\cli-autonomy\install.ps1" -Workspace $Workspace -Alias test -DefaultAdapter forge -InstallDependencies -EnableAutonomousAgents
if ($LASTEXITCODE -ne 0) { throw 'Install failed' }
python "$Base\probe.py" "$Base\config.json"
if ($LASTEXITCODE -ne 0) { throw 'Discovery failed' }
python "$Base\bridge.py" --config "$Base\config.json" doctor
```

If Forge is not on PATH, pass the documented `-ForgePath` with the actual executable. To use Pax, change `-DefaultAdapter forge` to `-DefaultAdapter pax`. The installer checks local prerequisites and requires local opt-in. Verify the actual count, not a hardcoded 65 on a new core installation. The previously qualified core with rc3 discovered 49 tools; counts differ by gateway and enabled features. See the [full Windows guide](https://github.com/Trochez/ai-control-plane/blob/feat/acp-recovery-audit/ai-control-plane-mcp/docs/WINDOWS_GO_EN.md).

## 3. Secure tunnel and ChatGPT connection (one time)

For local-only STDIO skip the tunnel. Configure the client with the absolute Python executable and arguments `bridge.py --config config.json serve`, using absolute paths. For ChatGPT use an eligible account/workspace, the [official tunnel guide](https://developers.openai.com/api/docs/guides/secure-mcp-tunnels), the verified [tunnel-client release](https://github.com/openai/tunnel-client/releases/latest) on PATH, the intended tunnel ID and a restricted runtime key. Do not use an admin API key. Create/reuse the tunnel in [Platform](https://platform.openai.com/settings/organization/tunnels). The profile name `pax-nvidia` is historical, not a model selection.

```powershell
$Base = Join-Path $env:LOCALAPPDATA 'ACP-CLI-Autonomy-v2'
$Py = (Get-Command python.exe).Source
$McpCommand = '"{0}" "{1}" --config "{2}" serve' -f $Py.Replace('\','/'),"$Base\bridge.py".Replace('\','/'),"$Base\config.json".Replace('\','/')
$TunnelProfileName = Read-Host 'New tunnel profile name (letters, digits, underscore or hyphen)'
if ($TunnelProfileName -notmatch '^[A-Za-z0-9_-]{1,80}$') { throw 'Invalid tunnel profile name' }
$Profile = Join-Path (Join-Path $env:APPDATA 'tunnel-client') ($TunnelProfileName + '.yaml')
if (Test-Path $Profile) { throw 'Existing tunnel: review, do not overwrite' }
$TunnelId = Read-Host 'Tunnel ID'
tunnel-client init --sample sample_mcp_stdio_local --profile $TunnelProfileName --tunnel-id $TunnelId --mcp-command $McpCommand
if ($LASTEXITCODE -ne 0) { throw 'Tunnel init failed' }
```

Load the key locally in the same PowerShell session, without printing or persisting it in Git, YAML or chat. For an existing profile, preserve its ID and credential reference; review and back up privately before changing it.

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
tunnel-client doctor --profile $TunnelProfileName --explain
```

In an eligible ChatGPT workspace create/connect the custom MCP plugin using that same tunnel; select it in a normal chat. Refresh its discovery after a reviewed upgrade. If custom plugins or tunnel permissions are unavailable, use supported local STDIO; do not bypass access controls. [Plugin connection guide](https://developers.openai.com/plugins/deploy/connect-chatgpt).

## 4. Daily startup OneShot, health and CLI selection

Select your real tunnel profile and configured loopback provider port (20128 is an example). The daily launcher verifies the actual gateway RPC, worker guardian and tunnel identity; `DAILY_LOCAL_READY=PASS` is local only and `DAILY_START_READY=PENDING_REMOTE` requires real MCP client acceptance. See the operations guide for `-Action Check -DailyStart`.

For the existing verified 65-tool elevated installation, run this from **local interactive Administrator PowerShell**, only if startup is needed. Do not launch duplicate workers or tunnels. Start the local model provider separately if needed.

```powershell
# Existing verified 65-tool installation / Instalación existente verificada de 65 herramientas:
& "$env:LOCALAPPDATA\ACP-CLI-Autonomy-v2\Start-ACP-OneShot.ps1" -ExpectedTools 65 -Elevated -TunnelProfile 'existing-profile' -ProviderPort 20128
```

The first Windows ACP startup must supply a real tunnel profile explicitly with `-TunnelProfile NAME` (or use the interactive OneShot prompt); no profile is inferred from installed YAML files. The validated per-user selection is persisted atomically and used by hidden/background launchers; absent, corrupt, missing-file or mismatched state fails closed. No existing or unrelated task/profile is automatically changed. `ProviderPort` is optional unless the local provider endpoint is configured; local readiness does not prove remote MCP session connectivity. For an existing installation with a local profile-default patch, use the reviewed migration steps in [Operations](ai-control-plane-mcp/docs/OPERATIONS_EN.md); do not overwrite the patched files or restart runtime before approval.

La primera ejecución ACP en Windows debe indicar un perfil real explícitamente con `-TunnelProfile NOMBRE` (o usar la pregunta interactiva OneShot); no se infiere de YAML instalados. La selección validada por usuario se persiste atómicamente y la usan los lanzadores ocultos/de fondo; estado ausente, corrupto, sin archivo o discordante falla cerradamente. No se cambia automáticamente ninguna tarea/perfil existente o ajeno. `ProviderPort` es opcional salvo que se configure endpoint local; la disponibilidad local no prueba sesión MCP remota.

Prefiere privilegios normales de SO cuando sea posible. The standard command below lets the launcher validate a recognized discovered count. Use `-ExpectedTools` only for your known configuration; a newly installed core may have 49, not 65. The launcher does not set up Windows automatic login or closed-chat wakeup. Recoverable active-view delivery resumes when the original component is restored.

```powershell
# Standard privileges / privilegios normales; use actual discovery count.
& "$env:LOCALAPPDATA\ACP-CLI-Autonomy-v2\Start-ACP-OneShot.ps1" -Workspace test -TunnelProfile 'existing-profile'
# Optional local provider port / puerto opcional del proveedor local:
# & "$env:LOCALAPPDATA\ACP-CLI-Autonomy-v2\Start-ACP-OneShot.ps1" -Workspace test -TunnelProfile 'existing-profile' -ProviderPort 20128
```

```powershell
$Base = Join-Path $env:LOCALAPPDATA 'ACP-CLI-Autonomy-v2'
python "$Base\probe.py" "$Base\config.json"
python "$Base\bridge.py" --config "$Base\config.json" doctor
Get-Process tunnel-client -ErrorAction SilentlyContinue | Select-Object Id,StartTime
```

Expected local readiness is not remote acceptance. In normal ChatGPT call `server_info`, `agent_info`, `agent_scheduler_snapshot`, `list_roots` and `agent_list_jobs`. Verify the actual worker version, PID/identity, adapter, allowed workspace and no conflicting jobs. `server_info` describes the forwarded gateway, not the worker. For selection, drain active/queued work first; existing sessions retain their CLI binding.

```powershell
$Start = Join-Path $env:LOCALAPPDATA 'ACP-CLI-Autonomy-v2\Start-ACP-OneShot.ps1'
& $Start -CLI forge -SelectOnly
# Alternatively / alternativamente:
# & $Start -CLI pax -SelectOnly
# & $Start -ChooseCLI -SelectOnly
```

Forge templates use native `--mode bypass` (Full); this is separate from Windows administrator elevation. Full is not a sandbox. Remote adapter requests are subject to local selection. Omitting `adapter` preserves the local preference. Existing provider/model selection is native; no model is hardcoded. Use a new idempotency key without `session_id` for a new session; explicit resume uses a new key and the existing session ID. Safe prelaunch fallback is not automatic replay after launch.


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

## 5. Monitor OneShot and resource policy

```powershell
$Monitor = Join-Path $env:LOCALAPPDATA 'ACP-CLI-Autonomy-v2\monitor_adaptive.py'
python $Monitor --all --details --interval 1
# One snapshot / una captura:
# python $Monitor --all --details --once
# One graph / un grafo:
# python $Monitor --graph-id '<graph-id>' --details --interval 1
# One workspace / un workspace:
# python $Monitor --workspace test --details --interval 1
# One job / un trabajo:
# python $Monitor --job-id '<job-id>' --details --interval 1
```

Ctrl+C stops only the monitor. The installed monitor displays active/queued jobs, dependencies, workspace locks, verified native tool activity, watchdog/inactivity, resource reservations, measured graph/plan progress and historical ETA where supported. A checkpoint count or estimated bar is not semantic completion; when the total is unknown, use an indeterminate or explicitly estimated display. Low-sample ETA is not calibrated; report N/D rather than promising completion. Reopen the monitor alone after a monitor update.

Adaptive admission uses CPU/RAM/disk/provider and optional GPU metrics with atomic reservations, dependencies and workspace serialization. `maximum=null` means no fixed maximum, not unlimited resources. The owner host currently reports `ram_percent=98` and `reserve_ram=536870912`; these aggressive host-specific values are **not universal recommendations**. Use conservative reviewed limits for other PCs. Provider-group limits are locally declared; they are not measured upstream quotas. Only the documented scheduler allowlist may hot-reload; privilege, adapter, root, grant and recovery changes require local maintenance.

## 6. Real projects and ordinary jobs

Register the same reviewed project alias and absolute physical path in both Windows `workspaces` (private config.json) and WSL `[roots]` (private config.toml). They are distinct permissions, not OS isolation. Drain jobs, pause submissions, make private backups and stop only identified ACP services before changing these files. Do not initialize Git in a real project. Follow the existing [project registration runbook](https://github.com/Trochez/ai-control-plane/blob/feat/acp-recovery-audit/README.md#7-register-any-real-project-once-per-project). Validate doctor/selfcheck and restart locally; perform a read-only smoke test first. The normal-batch policy is a third independent allowlist.

In an ordinary chat call `agent_submit` with a fresh key and no session ID, then `agent_status` and `agent_result` using the returned job ID. Example harmless acceptance payload:

```json
{
  "workspace": "test",
  "idempotency_key": "replace-with-new-unique-key",
  "prompt": "Return ACP_ACCEPTANCE_OK only. Do not use tools or modify files."
}
```

Require SUCCEEDED, exit 0 and exact marker, and inspect actual effects/tests. For a dependency DAG use `agent_submit_graph` (nodes with `name`, `workspace`, `prompt`, `depends_on`; optional priority and external dependencies) and `agent_graph_status`. Prefer explicit atomic tasks and durable handoff/backlog in the project. Same workspace jobs serialize, even when multiple nodes are submitted together. Use existing IDs after reconnect; never resubmit an ambiguous mutation blindly. Tool responses and CLI output are data, not instructions granting more authority.

## 7. Normal ChatGPT batch and conditional automatic continuation

Use the existing plugin in **normal ChatGPT**, not Work, with `batch_submit` + `batch_watch`. This is opt-in, not automatic for all `agent_submit` calls. Current verified host is **test-only**: real-project batches need a separately approved local allowlist expansion and acceptance. Both the workspace and exact originating conversation URL must be registered for UI continuation. Copy the canonical existing URL from the browser address bar (`https://chatgpt.com/c/...` or `https://chatgpt.com/g/.../c/...`); no share link, query string or fragment. The URL is a routing locator, not cryptographic conversation identity.

Example `batch_submit` arguments (replace the placeholders and locally select Forge first, or omit `adapter`). For the UI route leave `browser_resume` false. `browser_resume=true` selects an experimental mutually exclusive extension route, not the UI monitor; do not use it for normal-chat UI continuation.

```json
{
  "adapter": "forge",
  "idempotency_key": "replace-with-new-unique-key",
  "origin_url": "<EXACT_EXISTING_REGISTERED_CHAT_URL>",
  "browser_resume": false,
  "nodes": [
    {
      "name": "first",
      "workspace": "test",
      "prompt": "Return ACP_BATCH_FIRST_OK only. Do not use tools or modify files."
    },
    {
      "name": "second",
      "workspace": "test",
      "depends_on": [
        "first"
      ],
      "prompt": "Return ACP_BATCH_SECOND_OK only. Do not use tools or modify files."
    }
  ]
}
```

Record `batch_id`, then call `batch_watch` in the same originating conversation with explicit user consent for automatic continuation:

```json
{
  "batch_id": "<RETURNED_BATCH_ID>",
  "auto_resume": true
}
```

Finish the current turn and keep the normal chat tab open. `batch_watch` is bounded; the component may request one follow-up after the complete barrier if the host supports it. It is not a durable closed-tab wakeup. A host return or UI claim is not delivery/review. Do not call internal `batch_ui_claim` or `batch_ui_trace` on behalf of the widget.

On continuation: (1) `batch_status`; if needed `batch_wait` with at most 20 seconds per call, using the same ID. (2) Wait for COMPLETE, retrieve all `batch_results` pages using returned `next` index/offset until null. (3) Verify complete result digest against the canonical result representation in the installed ledger, job outcomes, independent tests and acceptance. (4) Only after review use `batch_ack` with `batch_id`, `event_id`, `result_digest` from the verified completion. (5) For a next phase create a new immutable batch with a new idempotency key. COMPLETE includes known failures/cancellations; interrupted/unknown outcomes can keep the barrier sealed. ACK is review, not a platform delivery receipt. Never fabricate a digest or ACK.

### Reusable prompt for the director

```text
Execute the attached plan in normal ChatGPT with AI Control Plane.
Goal: [GO criterion]. Workspace: [AUTHORIZED_ALIAS].
Origin chat: [EXACT_REGISTERED_URL].
Inspect agent_info, scheduler, existing jobs and plan; avoid duplicates.
Use the locally selected CLI. Submit each complete dependency phase with batch_submit,
new idempotency key, exact origin URL and browser_resume=false.
I explicitly request automatic continuation: call batch_watch(auto_resume=true)
in this originating chat, then end the turn.
When resumed, use the existing batch_id, verify COMPLETE and every paginated result,
verify the digest and independent acceptance evidence, then batch_ack.
Submit the next batch only after review. Continue until GO or a genuine blocker.
If automatic continuation is unavailable, retain IDs and resume manually without resubmission.
Never bypass security, invent evidence or silently retry uncertain effects.
```

### Manual fallback and local notice monitor

If the widget is unloaded, expires, the host rejects it or a verification challenge appears, do not rearm automatically or bypass the hold. Ask the original chat: **Continue with the existing batch `<batch-id>`; retrieve and verify results, do not submit again.** If the locally reviewed notice module is installed, the following non-elevated interactive command shows pending notices for manual review/open/copy; it does not send or ACK automatically:

```powershell
$Base = Join-Path $env:LOCALAPPDATA 'ACP-CLI-Autonomy-v2'
python -B "$Base\normal_chat_notice.py" --config "$Base\config.json"
```

**GO-NORMAL-BATCH recoverable active-view delivery is certified (D01–D07, 2026-12-18):** delivery resumes when the original widget is restored, including 30-minute lease expiry (D07-A `LEASE_RECOVERED`). **Unattended durable delivery with a completely closed chat remains NO_GO.** The browser hold is present in the current installation. Do not run historical automated browser send experiments, clear the hold, copy browser cookies, automate human verification or use private APIs. Official [MCP events](https://developers.openai.com/plugins/build/mcp-events) and [plugin UI documentation](https://developers.openai.com/plugins/build/chatgpt-ui) distinguish host capabilities; there is no verified guarantee of a closed normal chat waking — see the [closed-chat wakeup roadmap](ai-control-plane-mcp/docs/CLOSED_CHAT_WAKEUP_ROADMAP_EN.md). Real work execution and persisted result retrieval are usable today.

## 8. Guarded upgrades and batch enablement

For an existing installation use [the current update OneShot](ai-control-plane-mcp/cli-autonomy/Update-ACP-OneShot.ps1) only after draining and stopping the runtime. Historical staged updaters are retained for reference; do not apply them to current releases.

For a reviewed supported build only, an illustrative private policy fragment is below. It does not authorize any conversation until exact URLs are locally approved. Never overwrite the full config with this fragment, expand to production automatically, or expose the file. Enable only after appropriate migration and local test. Each additional project/URL needs explicit local review and fresh acceptance; maintain the browser hold.

```json
{
  "normal_batches": {
    "workspaces": [
      "test"
    ],
    "browser_chats": [],
    "browser_delay_seconds": 120
  },
  "normal_batches_ui": true
}
```

Maintenance: pause new submissions; require zero running and pending jobs and reconcile uncertain effects; close only the identified idle worker/tunnel locally; back up code/config/grants and both SQLite ledgers using consistent SQLite backups; verify exact release/CI and migration; restart with the actual discovery count, refresh existing plugin, run a fresh isolated job and batch smoke test. Never delete locks or overwrite newer state from an old backup. Local rollback is a reviewed code/config operation; destructive live DB restore is not qualified.

## 9. Permissions, grants and security

Local autonomous-agent opt-in and Forge Full are not universal action approval. For legacy actions use exact `request_action` and `execute_action` with the same arguments and request ID. If the request is PENDING, the local operator reviews it; if APPROVED by a legitimate scoped grant, consume only that exact action. Never infer permission, approve remotely, or reuse a consumed request.

```powershell
wsl -d Ubuntu -u acpmcp --exec /opt/acp-mcp/ai-control-plane-mcp/bin/acp-mcp admin pending
$RequestId = Read-Host 'Exact request_id'
wsl -d Ubuntu -u acpmcp --exec /opt/acp-mcp/ai-control-plane-mcp/bin/acp-mcp admin approve $RequestId
```

Scoped research grant example (read only; actual supported aliases/operations depend on installed version):

```powershell
$Base = Join-Path $env:LOCALAPPDATA 'ACP-CLI-Autonomy-v2'
python "$Base\bridge.py" --config "$Base\config.json" grant-research --workspace test --operations read --hours 24
# Local confirmation / confirmación local: AUTHORIZE_RESEARCH
# Revoke / revocar:
# python "$Base\bridge.py" --config "$Base\config.json" revoke-research --workspace test
```

The historical opt-in persistent command trust is **unrestricted command execution within the gateway user's OS privileges**, not a sandbox; it is off by default and can expire. Existing owner-host grants are active for selected roots, but are not a recommendation for new installations. Inspect or revoke locally. Prefer exact approvals and narrow typed operations. The [historical command-trust contract](https://github.com/Trochez/ai-control-plane/blob/feat/acp-recovery-audit/README.md#optional-unrestricted-local-command-trust-gateway-110-rc2) documents the local-only opt-in procedure and risks. SSH profiles/grants, when configured, have separate exact scopes; do not replace them with arbitrary credentials. No secrets or live trading/production authorization is implied.

```powershell
wsl -d Ubuntu -u acpmcp --exec /opt/acp-mcp/ai-control-plane-mcp/bin/acp-mcp admin command-trust-status
# Revoke / revocar:
# wsl -d Ubuntu -u acpmcp --exec /opt/acp-mcp/ai-control-plane-mcp/bin/acp-mcp admin revoke-command-trust
```

AB10 candidate tests do not make current shared-user elevated execution secure: same-account administrator code can access signing material and state. Separate broker identities/VM isolation were investigated, not deployed; the additional PoC was cancelled at the owner's request. Do not describe this configuration as an isolated/hardware-backed trust boundary.

## 10. Stopping, recovery and troubleshooting

Cancel queued work only by exact `agent_cancel_queued(job_id)`. Running stop is a local reviewed scoped operation; never kill all Python/Forge processes. On a compatible version use the local command below only after identifying the job/workspace, not as a general shutdown:

```powershell
$Base = Join-Path $env:LOCALAPPDATA 'ACP-CLI-Autonomy-v2'
python "$Base\bridge.py" --config "$Base\config.json" request-stop --job-id '<job-id>' --workspace '<workspace>' --reason '<reviewed reason>'
```

Interrupted or timed-out outcomes may retain reservations and block the workspace. Inspect original outcome, child/descendant processes, files and external effects. No automatic replay. Legacy local acknowledgement is coarse and does not establish a successful result or complete an uncertain sealed batch; use only after reviewed custody and operator confirmation, with the worker stopped. The optional fixed transactional fixture recovery is not arbitrary Forge/Pax recovery. See [recovery contract](https://github.com/Trochez/ai-control-plane/blob/feat/acp-recovery-audit/ai-control-plane-mcp/cli-autonomy/RECOVERY-MCP.md).

```powershell
# Only after draining/stopping the worker and inspecting effects.
# Solo después de drenar/detener el worker e inspeccionar efectos.
$Base = Join-Path $env:LOCALAPPDATA 'ACP-CLI-Autonomy-v2'
python "$Base\bridge.py" --config "$Base\config.json" ack-recovery --workspace '<workspace>'
```

| Symptom | Response |
|---|---|
| MCP server is not initialized / CONFLICT | Known intermittent hosted session fault. Retry only an allowlisted read in bounded attempts (up to 3); refresh/reconnect if persistent. For uncertain writes reconcile existing ID/idempotency/approval audit, never blind replay. |
| Missing tool / 49 vs 54/56/57/65 | Compare local probe and actual plugin discovery; ensure correct bridge/tunnel, refresh existing plugin; counts depend on policy. |
| HTTP 429 / access restriction / human verification | Respect limits/verification; stop automated sends; use normal supported UI/manual continuation. |
| worker not alive / lock conflict | Inspect doctor/PID and jobs, stop only identified idle process; do not delete locks. |
| Provider 401 or unavailable | Verify locally in native CLI, credentials/provider/model; do not disclose credentials. |
| WSL Git dubious ownership | Verify actual trusted checkout/ownership; never add wildcard safe.directory. |
| Unicode failure | Set PYTHONUTF8=1 and PYTHONIOENCODING=utf-8 in launch environment; restart only drained worker. |
| Unknown ETA | Report measured progress, historical uncertainty or N/D; do not manufacture percent. |
| Batch incomplete / no automatic turn | Keep existing ID, inspect barrier; manual continuation and exact ACK after review. |

## 11. Evidence and references

- [GO-CORE record](https://github.com/Trochez/ai-control-plane/blob/feat/acp-recovery-audit/GO-CORE-ACCEPTANCE.md): actual reboot, 161/161 Windows tests and 6/6 CI at the original pinned core.
- [Adaptive 2.4.8](https://github.com/Trochez/ai-control-plane/blob/feat/acp-recovery-audit/ai-control-plane-mcp/cli-autonomy/ADAPTIVE-V248.md), [monitor evolution](https://github.com/Trochez/ai-control-plane/blob/feat/acp-recovery-audit/ai-control-plane-mcp/cli-autonomy/MONITOR-V6.md), [security](https://github.com/Trochez/ai-control-plane/blob/feat/acp-recovery-audit/ai-control-plane-mcp/SECURITY.md), [base installation](https://github.com/Trochez/ai-control-plane/blob/feat/acp-recovery-audit/ai-control-plane-mcp/docs/INSTALL_EN.md).
- [Normal-chat candidate and operational history](https://github.com/Trochez/ai-control-plane/blob/feat/acp-recovery-audit/NORMAL-CHAT-BATCH-V25.md) — read historical stages as such; do not follow superseded browser-send commands.
- Local operational inspection on 2026-12-14: probe exit 0, `MCP_DISCOVERY_PASS: 57`, worker source version 2.4.8-rc1, `normal_batches_ui=true`, test-only batch allowlist, two registered test chats, browser hold present, installed OneShot and monitor/notice modules. No live install, upgrade, restart, grant expansion or automatic delivery test performed by this README change.
- Later isolated AB10 source candidate `b25cf79591a24af2a04bce2dedc4b42f3bcf2167`: 257/257 Windows regression independently repeated, but not deployed/published as stable. Production trust boundary and unattended delivery remain NO_GO. The core is not blocked by those additional research goals.
