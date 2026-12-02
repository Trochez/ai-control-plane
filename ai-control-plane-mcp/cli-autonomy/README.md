# CLI-independent agent autonomy bridge 2.0.0-rc1

Candidate extension of the original ACP MCP. The MCP client and the CLI executor are independent. Any stdio MCP client may connect; the worker uses local command templates, not a hardcoded model or provider. The original 24 tools and all their approval checks are forwarded unchanged. Six additional tools use a separate, explicitly enabled local workspace policy: agent_info, agent_submit, agent_status, agent_result, agent_list_jobs, agent_cancel_queued. A one-time local activation is required. No remote call can change the policy or auto-approve a legacy command.

## Windows installation / Instalación Windows

Run from this directory in PowerShell with the existing Windows user, not as Administrator. Read and review the source and policy first. Start with an isolated workspace under LOCALAPPDATA, not the production repository. Install with:

    $Workspace = Join-Path $env:LOCALAPPDATA 'ACP-CLI-Test'
    New-Item -ItemType Directory -Force -Path $Workspace
    .\install.ps1 -Workspace $Workspace -DefaultAdapter pax -EnableAutonomousAgents

The install checks the legacy WSL MCP and runs unit tests plus stdio tool discovery. It copies the bridge outside the exposed workspaces. It does not change the active tunnel. Start the worker in its own terminal:

    & "$env:LOCALAPPDATA\ACP-CLI-Autonomy-v2\start-worker.ps1"

Stop only the existing tunnel client with Ctrl+C in its original terminal, then run:

    & "$env:LOCALAPPDATA\ACP-CLI-Autonomy-v2\start-tunnel.ps1"

Refresh the existing ChatGPT plugin tools. Expect 30 tools. Rollback: stop the new worker/tunnel and run the original tunnel-client run --profile pax-nvidia. No original profile is overwritten.

## Adapter and client configuration / Configuración

The local config.json under LOCALAPPDATA/ACP-CLI-Autonomy-v2 contains default_adapter, adapters, workspaces and legacy_argv. The worker consumes a named adapter with start/resume argument arrays. The only placeholders are whole arguments {prompt} and {session}; no shell is used. The CLI's existing configuration determines the model. Do not include provider keys in this file. Other CLIs can use session_mode=none (stateless) or assigned (caller-supplied native session identifier). jsonl supports Codex thread.started / item.completed / turn.completed events. Codex native executable detection is conditional; npm .cmd shims are not accepted. Use an absolute node executable and its fixed Codex JS entrypoint if necessary. Codex resume syntax and event schema must pass a live acceptance check; this is not a claim that Codex is installed on the target PC. Preserve CLI-native permission/sandbox settings. No global bypass flags are added. For Codex CLI as an MCP client, register the same Python bridge command with its absolute config path via codex mcp add (consult local codex mcp add --help). Pax can use the same stdio command/args in mcp.json. Avoid having a worker delegate to itself recursively.

## API

agent_submit(workspace, prompt, idempotency_key, session_id?, adapter?) returns id and session. A repeated identical key returns the same job; conflicting keys fail. agent_status(job_id), agent_result(job_id), agent_list_jobs(limit), agent_cancel_queued(job_id), agent_info(). Poll within the requesting client when available; no autonomous continuation of a ChatGPT conversation is promised. Only one job per workspace at a time; distinct workspaces can run concurrently. Sessions bind to their workspace and adapter; a failed or interrupted session is not resumed automatically. Interrupted/time-out jobs block their workspace until the local operator inspects orphan processes/effects and runs ack-recovery with the worker stopped. State from the v1 prototype is not migrated.

## Security / Seguridad

A workspace path is not an operating-system sandbox. The local agent can use its enabled tools with the worker account's privileges; use least privilege and a real CLI sandbox or separate account where appropriate. Do not grant unrestricted administrative execution. Legacy run_command, SSH, deletion, Docker and plan execution retain exact local approval. Do not enable roots containing this code, config or queue. Keep tunnel credentials in the tunnel process environment; CONTROL_PLANE_* is removed from worker child processes. Output redaction is best-effort, not a secret boundary. No automatic retries of interrupted work. Review state retention and access permissions on the local machine. Initial target uses only an isolated test workspace; production workspaces require explicit local configuration.

## Qualification

python -m unittest -v test_bridge exercises queue, real local mock subprocess, adapter rendering, synthetic Codex JSONL, session mapping, recovery and discovery composition. No live model or Windows claims are made by these tests. Live acceptance: agent_info reports worker alive; submit a unique nonce, poll terminal status, resume the same session without resending nonce, verify idempotency, then repeat for Codex if configured. Test both MCP clients independently. A successful discovery is not evidence of inference or actual session continuity.
