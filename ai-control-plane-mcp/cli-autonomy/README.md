# CLI-independent agent autonomy bridge 2.2.0-rc1

**Gateway 1.1.0-rc2 / 44 combined tools (29 + 15).** Candidate, not a stable release. The authoritative current runbooks are [English](../../README.md) and [Español](../../README.es.md). Follow them for fresh installation, updates, process shutdown, partial recovery, D-drive storage, daily startup, root registration, individual approvals, scoped research grants, optional arbitrary command trust and end-to-end acceptance.

**Candidata, no versión estable.** Los instructivos principales anteriores incluyen instalación desde cero, actualización, detención de procesos, recuperación parcial, almacenamiento en D:, arranque diario, raíces, aprobación individual, permisos de investigación, confianza opcional en comandos arbitrarios y aceptación integral.

## Optional unrestricted local command trust (gateway 1.1.0-rc2)

**Danger: not a sandbox.** Disabled by default. The local operator can authorize any `run_command` argv for selected root aliases for at most 30 days. The alias constrains the initial working directory only, not the files, credentials, network or subprocesses reachable with the gateway user's OS permissions. Separate action-specific approvals are not a security boundary in this mode. Do not enable on a gateway account holding production or trading credentials. Revocation blocks future executions, not detached processes already started. Prior pending requests remain pending.

After a full coordinated update and successful CI, run interactively (one confirmation for the listed roots):

```powershell
wsl -d Ubuntu -u acpmcp --exec /opt/acp-mcp/ai-control-plane-mcp/bin/acp-mcp admin trust-commands --root ai_control_plane p3r_research --minutes 43200
```

Type `TRUST_ARBITRARY_COMMANDS` only after reviewing the risks. Inspect/revoke locally:

```powershell
wsl -d Ubuntu -u acpmcp --exec /opt/acp-mcp/ai-control-plane-mcp/bin/acp-mcp admin command-trust-status
wsl -d Ubuntu -u acpmcp --exec /opt/acp-mcp/ai-control-plane-mcp/bin/acp-mcp admin revoke-command-trust
```

Director: prefer typed `research_wsl_*` operations. When `request_action` returns `state=APPROVED` and `authorization=persistent_local_command_trust`, call `execute_action` with the same request ID and exact arguments; do not ask the operator to run `admin approve`. If `PENDING`, stop or use the typed alternative; never infer authority. Expiry/revocation and root binding are checked again when consuming a trusted request. The other explicit action types keep their individual approval flow. This is not durable isolated research execution and does not qualify the sandbox.

## Updated OneShot workflow (2.2.0-rc1)

For the existing Windows installation, use a reviewed checkout on the preferred drive. For example, after draining active jobs and stopping the ACP worker and tunnel:

```powershell
$Repo = 'D:\works\ai-control-plane\.acp-research-source'
git -C $Repo pull --ff-only origin feat/workspace-research-policy-v2
if ($LASTEXITCODE -ne 0) { throw 'Git update failed' }
& "$Repo\ai-control-plane-mcp\cli-autonomy\Update-ACP-22-OneShot.ps1" -BackupDir 'D:\ACP-Research-Backups' -TempDir 'D:\ACP-Temp'
```

If WSL already upgraded successfully and only Windows failed, use the same command with `-ResumeWindowsOnly`. Windows preflight runs before changing WSL, and the Windows updater rolls back its files if the expected 44-tool probe fails. Use a private backup directory outside exposed roots. The existing runtime, WSL VHD and tunnel profile are not migrated.

For an existing or fresh installation, the installer now deploys the launcher alongside the runtime. Start it after upgrade:

```powershell
& "$env:LOCALAPPDATA\ACP-CLI-Autonomy-v2\Start-ACP-OneShot.ps1" -Workspace p3r_research -TempDir 'D:\ACP-Temp' -RequireResearchGrant
```

`-RequireResearchGrant` checks the selected Windows workspace's existing grant; omit it for read-only legacy startup. It does not grant permissions or verify WSL sandbox authorization. The launcher requires 44 tools by default; `-ExpectedTools 39` or `42` is explicit partial-version compatibility only, not full acceptance. The fresh Windows installer also accepts `-TempDir`. Never infer remote connectivity or sandbox qualification from `LOCAL_READY=PASS` alone. See the local qualification steps below. The path policy rejects Windows rooted/drive-relative/UNC paths and reserved devices; native Windows CI now runs alongside Linux CI.


## Research policies / Políticas de investigación

Windows grants are local-only, persistent, revocable and time-limited (1–720 h). They cover typed operations such as research_read, research_write, research_log_tail and research_checkpoint_status; research_binance_spec validates intent only. The Windows grant does not authorize arbitrary shell or native CLI tools. The WSL gateway provides separately granted research_wsl_offline_run and research_wsl_download, with a locally registered fixed profile or verified archive checksum respectively. Offline profile limits: 600 seconds, 512 KiB opaque artifact, dedicated Bubblewrap rootfs; actual sandbox compatibility must be qualified locally. Download limit: 128 MiB per archive. Long-running isolated durability and real workload acceptance remain pending.

Las concesiones Windows son locales, persistentes, revocables y temporales. No autorizan comandos arbitrarios ni herramientas nativas del CLI. WSL usa concesiones independientes para ejecución offline y descarga histórica. Consulta los README principales para cualificar Bubblewrap, conceder permisos, probar diez rondas y verificar persistencia. La confianza opcional en comandos arbitrarios no sustituye el aislamiento; no está activada por defecto.

## Windows installation / Instalación Windows

Run from this directory in PowerShell with the existing Windows user, not as Administrator. Read and review the source and policy first. Start with an isolated workspace on D: (or another operator-selected drive), not the production repository. Install with:

    $Workspace = 'D:\ACP-CLI-Test'
    New-Item -ItemType Directory -Force -Path $Workspace
    .\install.ps1 -Workspace $Workspace -DefaultAdapter pax -TempDir 'D:\ACP-Temp' -EnableAutonomousAgents

The install checks the legacy WSL MCP and runs unit tests plus stdio tool discovery. It copies the bridge outside the exposed workspaces. It does not change the active tunnel. Start the worker in its own terminal:

    & "$env:LOCALAPPDATA\ACP-CLI-Autonomy-v2\start-worker.ps1"

Stop only the existing tunnel client with Ctrl+C in its original terminal, then run:

    & "$env:LOCALAPPDATA\ACP-CLI-Autonomy-v2\start-tunnel.ps1"

Refresh the existing ChatGPT plugin tools. Expect 44 tools (29 gateway + 15 bridge). Rollback: stop the new worker/tunnel and run the original tunnel-client run --profile pax-nvidia. No original profile is overwritten.

## Adapter and client configuration / Configuración

The local config.json under LOCALAPPDATA/ACP-CLI-Autonomy-v2 contains default_adapter, adapters, workspaces and legacy_argv. The worker consumes a named adapter with start/resume argument arrays. The only placeholders are whole arguments {prompt} and {session}; no shell is used. The CLI's existing configuration determines the model. Do not include provider keys in this file. Other CLIs can use session_mode=none (stateless) or assigned (caller-supplied native session identifier). jsonl supports Codex thread.started / item.completed / turn.completed events. Codex native executable detection is conditional; npm .cmd shims are not accepted. Use an absolute node executable and its fixed Codex JS entrypoint if necessary. Codex resume syntax and event schema must pass a live acceptance check; this is not a claim that Codex is installed on the target PC. Preserve CLI-native permission/sandbox settings. No global bypass flags are added. For Codex CLI as an MCP client, register the same Python bridge command with its absolute config path via codex mcp add (consult local codex mcp add --help). Pax can use the same stdio command/args in mcp.json. Avoid having a worker delegate to itself recursively.

## API

agent_submit(workspace, prompt, idempotency_key, session_id?, adapter?) returns id and session. A repeated identical key returns the same job; conflicting keys fail. agent_status(job_id), agent_result(job_id), agent_list_jobs(limit), agent_cancel_queued(job_id), agent_info(). Poll within the requesting client when available; no autonomous continuation of a ChatGPT conversation is promised. Only one job per workspace at a time; distinct workspaces can run concurrently. Sessions bind to their workspace and adapter; a failed or interrupted session is not resumed automatically. Interrupted/time-out jobs block their workspace until the local operator inspects orphan processes/effects and runs ack-recovery with the worker stopped. State from the v1 prototype is not migrated.

## Security / Seguridad

A workspace path is not an operating-system sandbox. The local agent can use its enabled tools with the worker account's privileges; use least privilege and a real CLI sandbox or separate account where appropriate. Do not grant unrestricted administrative execution. SSH, deletion, Docker and plan execution retain exact local approval. run_command does too by default; the explicit local trust opt-in above is the sole exception and is not an OS isolation boundary. Do not enable roots containing this code, config or queue. Keep tunnel credentials in the tunnel process environment; CONTROL_PLANE_* is removed from worker child processes. Output redaction is best-effort, not a secret boundary. No automatic retries of interrupted work. Review state retention and access permissions on the local machine. Initial target uses only an isolated test workspace; production workspaces require explicit local configuration.

## Qualification

python -m unittest -v test_bridge exercises queue, real local mock subprocess, adapter rendering, synthetic Codex JSONL, session mapping, recovery and discovery composition. Native Windows and Linux CI run Python 3.11–3.13 tests and Windows PowerShell syntax validation. These tests do not prove live inference or local sandbox qualification. Live acceptance: agent_info reports worker alive; submit a unique nonce, poll terminal status, resume the same session without resending nonce, verify idempotency, then repeat for Codex if configured. Test both MCP clients independently. A successful discovery is not evidence of inference or actual session continuity.
