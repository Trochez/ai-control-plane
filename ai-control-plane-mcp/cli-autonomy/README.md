# Current release / Versión actual — 2026-12-19

Migration status: `Migrate-ACP-Coordinator.ps1` is source-check-only and rejects `-Apply`. See `../docs/MIGRATION_EN.md` and `../docs/MIGRATION_ES.md`.

[English](../docs/OPERATIONS_EN.md) | [Español](../docs/OPERATIONS_ES.md)

**2.4.8-rc1 / 65-tool qualified local configuration.** Older examples below are historical; use current operations guide and root README for daily startup and update. / Los ejemplos antiguos de abajo son históricos; usa la guía actual de operación y README principal.

# CLI-independent agent autonomy bridge 2.1.0-rc1

## Experimental research grants 2.1.0-rc1 / Permisos de investigación experimentales

The feature branch implements local-only persistent, bounded (1–720 h), revocable workspace-specific grants for five new RPC methods: `research_grants` (status), `research_read` (UTF-8 file, 1 MiB limit), `research_write` (SHA256 compare-and-swap or CREATE, 1 MiB limit), `research_binance_spec` (static Binance Data Vision HTTPS URL validation **without downloading**), and `research_process_self` (bridge PID only). Permission state lives in `state_dir/research-policies/<workspace>.json` outside workspaces; the client cannot grant itself permission. Default is deny and expiration/revocation is checked on each call. Forbidden path components include .git, .env, .ssh, .aws and credentials.

**Security boundary:** No OS sandbox has been qualified here. Arbitrary Pax subprocesses still run with worker OS privileges and therefore the new research grants **must not be interpreted as limitations on Pax execution**. `train-offline` and `python-test` are recognized policy names but their executor fails closed; the download method only validates URL intent and cannot fetch any bytes. Legacy approvals remain unchanged. OS-specific sandboxing (distinct unprivileged account, access control to grant store and other roots, process isolation, network egress blocking with single-host exception for historical downloader, redirect rejection, and resource quotas) is mandatory before enabling actual execution or downloads. Avoid production secrets, live exchange API credentials, trading operations and administrative capabilities in the worker account.

**Actualización:** run `Update-ACP-Research.ps1` from this directory on an installed Windows bridge, with the worker stopped; it runs `test_bridge`, `test_research_policy` and compilation before updating, saves backup, retains config, credentials, provider and tunnel settings, and does not restart any service automatically. Activate/revoke a workspace with the interactive local `bridge.py --config ... grant-research --workspace alias --operations read write --hours 24` / `revoke-research --workspace alias` commands. Never put grant activation behind an MCP tool. After restart perform full live acceptance; unit tests are not evidence of end-to-end operation.

**Acceptance blockers:** real restricted Python execution, real restricted Binance download, policy isolation against same-user Pax, local Windows restart persistence and live MCP/Pax Bot_trading acceptance all remain unverified/unimplemented. Do not claim zero manual approvals for legacy commands.

**Migration status:** `Migrate-ACP-Coordinator.ps1` only performs source/static preflight and refuses `-Apply`. No installation-specific payload or live runtime migration is certified. See `../docs/MIGRATION_EN.md` and `../docs/MIGRATION_ES.md`.


Candidate extension of the original ACP MCP. The MCP client and the CLI executor are independent. Any stdio MCP client may connect; the worker uses local command templates, not a hardcoded model or provider. The original 24 tools and all their approval checks are forwarded unchanged. Six additional tools use a separate, explicitly enabled local workspace policy: agent_info, agent_submit, agent_status, agent_result, agent_list_jobs, agent_cancel_queued. A one-time local activation is required. No remote call can change the policy or auto-approve a legacy command.

## Windows installation / Instalación Windows

Run from this directory in PowerShell with the existing Windows user, not as Administrator. Read and review the source and policy first. Start with an isolated workspace under LOCALAPPDATA, not the production repository. Install with:

    $Workspace = Join-Path $env:LOCALAPPDATA 'ACP-CLI-Test'
    New-Item -ItemType Directory -Force -Path $Workspace
    .\install.ps1 -Workspace $Workspace -DefaultAdapter pax -EnableAutonomousAgents

The install checks the legacy WSL MCP and runs unit tests plus stdio tool discovery. It copies the bridge outside the exposed workspaces. It does not change the active tunnel. Start the worker in its own terminal:

    & "$env:LOCALAPPDATA\ACP-CLI-Autonomy-v2\start-worker.ps1"

Stop only the existing tunnel client with Ctrl+C in its original terminal, then run:

    & "$env:LOCALAPPDATA\ACP-CLI-Autonomy-v2\start-tunnel.ps1" -TunnelProfile 'existing-profile'

Refresh the existing ChatGPT plugin tools. Expect 35 tools (24 base + 6 agent + 5 research). Rollback: stop the new worker/tunnel and run the original tunnel-client run --profile <original-profile>. No original profile is overwritten.

## Adapter and client configuration / Configuración

The local config.json under LOCALAPPDATA/ACP-CLI-Autonomy-v2 contains default_adapter, adapters, workspaces and legacy_argv. The worker consumes a named adapter with start/resume argument arrays. The only placeholders are whole arguments {prompt} and {session}; no shell is used. The CLI's existing configuration determines the model. Do not include provider keys in this file. Other CLIs can use session_mode=none (stateless) or assigned (caller-supplied native session identifier). jsonl supports Codex thread.started / item.completed / turn.completed events. Codex native executable detection is conditional; npm .cmd shims are not accepted. Use an absolute node executable and its fixed Codex JS entrypoint if necessary. Codex resume syntax and event schema must pass a live acceptance check; this is not a claim that Codex is installed on the target PC. Preserve CLI-native permission/sandbox settings. No global bypass flags are added. For Codex CLI as an MCP client, register the same Python bridge command with its absolute config path via codex mcp add (consult local codex mcp add --help). Pax can use the same stdio command/args in mcp.json. Avoid having a worker delegate to itself recursively.

## API

agent_submit(workspace, prompt, idempotency_key, session_id?, adapter?) returns id and session. A repeated identical key returns the same job; conflicting keys fail. agent_status(job_id), agent_result(job_id), agent_list_jobs(limit), agent_cancel_queued(job_id), agent_info(). Poll within the requesting client when available; no autonomous continuation of a ChatGPT conversation is promised. Only one job per workspace at a time; distinct workspaces can run concurrently. Sessions bind to their workspace and adapter; a failed or interrupted session is not resumed automatically. Interrupted/time-out jobs block their workspace until the local operator inspects orphan processes/effects and runs ack-recovery with the worker stopped. State from the v1 prototype is not migrated.

## Security / Seguridad

A workspace path is not an operating-system sandbox. The local agent can use its enabled tools with the worker account's privileges; use least privilege and a real CLI sandbox or separate account where appropriate. Do not grant unrestricted administrative execution. Legacy run_command, SSH, deletion, Docker and plan execution retain exact local approval. Do not enable roots containing this code, config or queue. Keep tunnel credentials in the tunnel process environment; CONTROL_PLANE_* is removed from worker child processes. Output redaction is best-effort, not a secret boundary. No automatic retries of interrupted work. Review state retention and access permissions on the local machine. Initial target uses only an isolated test workspace; production workspaces require explicit local configuration.

## Qualification

python -m unittest -v test_bridge exercises queue, real local mock subprocess, adapter rendering, synthetic Codex JSONL, session mapping, recovery and discovery composition. No live model or Windows claims are made by these tests. Live acceptance: agent_info reports worker alive; submit a unique nonce, poll terminal status, resume the same session without resending nonce, verify idempotency, then repeat for Codex if configured. Test both MCP clients independently. A successful discovery is not evidence of inference or actual session continuity.


## Operational migration coordinator (PR15)

`Migrate-ACP-Coordinator.ps1` is a Windows PowerShell 5.1 migration entry point. The default mode is read-only. Supply reviewed SHA-256 values for the installed `config.json`, SQLite database, and source manifest, plus the exact configured tunnel profile. `-Apply` checks identity again, verifies every payload file against the manifest, rejects any queued/running job or reservation, fences the named scheduled worker tasks, takes a SQLite online backup, and verifies queue/outbox/grant snapshots before and after payload deployment. The live database and configuration are not rewritten. A deployment failure restores changed payload files and task definitions; incomplete rollback leaves task admission fenced and reports the backup path. `-Accept -AcceptanceToken ACCEPT_ACP_65` is a separate post-deployment check and does not claim runtime readiness. Never use this against a live installation without a separately approved maintenance window and exact identity hashes.

## Coordinador de migración operativo (PR15)

`Migrate-ACP-Coordinator.ps1` es el punto de entrada para Windows PowerShell 5.1. El modo predeterminado es de solo lectura. Indique los SHA-256 revisados de `config.json`, la base SQLite y el manifiesto, además del perfil de túnel configurado exacto. `-Apply` vuelve a verificar la identidad, valida cada archivo del payload contra el manifiesto, rechaza trabajos en cola/en ejecución o reservas, cerca las tareas programadas indicadas, crea una copia SQLite en línea y compara las instantáneas de trabajos/outbox/permisos antes y después del despliegue. No modifica la base activa ni la configuración. Si falla el despliegue, restaura los archivos y definiciones de tareas modificados; ante rollback incompleto mantiene cercada la admisión e informa la ruta del respaldo. `-Accept -AcceptanceToken ACCEPT_ACP_65` es una comprobación posterior separada y no declara disponibilidad runtime. No ejecutar contra una instalación activa sin ventana de mantenimiento aprobada e hashes exactos de identidad.
