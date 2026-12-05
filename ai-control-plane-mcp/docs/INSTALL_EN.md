# AI Control Plane MCP — Installation and operations (English)

[Español](INSTALL_ES.md) · [Original project README](../README.md) · [Security model](../SECURITY.md)

## 1. Scope and prerequisites

AI Control Plane MCP is a local, single-operator infrastructure gateway. It exposes 24 MCP tools to any compatible client, independent of the CLI, LLM, model provider or orchestrator. The server uses Python's standard library; no LLM API key, Temporal, AI Loop, Codex, Pax, OpenCode, browser automation or public port is required for local STDIO use. Optional integrations have their own prerequisites. This guide targets the tested Linux/Ubuntu and Windows-with-WSL2 architecture. A macOS client can use a supported Linux host through an appropriate local/remote MCP transport; a native macOS server or native Windows Python server has not been qualified. Do not assume that every tool is portable.

**Release:** original source package 1.0.1, with the DrvFs new-file write fix. `acp_mcp.__version__` and `pyproject.toml` say 1.0.1, but `initialize.serverInfo.version` and `server_info.version` are hard-coded to 1.0.0 in this source. Use the release checksum, package files and the test results to identify the build. See [validation](VALIDATION.md).

Requirements: a trusted Linux host, Bash, Python 3.11+ with `venv`, Git (for cloning/Git tools), and `ps` (for process inspection). SSH and Docker are optional. Create a dedicated low-privilege OS account. Never run the server as root or provide unrestricted sudo; access to Docker's daemon is itself highly privileged. Expose only necessary data, not an entire home directory or disk. The MCP is not an OS sandbox: its approved commands and the client's own native tools can act outside MCP root aliases according to their OS permissions. Tool data can contain confidential information even after best-effort filtering.

## 2. Linux / WSL2 installation

On Windows, open a separate PowerShell terminal. If Ubuntu is not installed, use `wsl --install -d Ubuntu` (elevation/restart may be required). Confirm WSL2 and the actual distribution name using `wsl --list --verbose`. Open Ubuntu with `wsl -d Ubuntu`; replace `Ubuntu` throughout this guide if your distro name differs. On a Linux host, start in a normal shell instead.

Install dependencies and create the service user from an administrator shell (Ubuntu example). If the account already exists, keep it.

```bash
sudo apt update
sudo apt install -y python3 python3-venv git procps
python3 --version
id acpmcp >/dev/null 2>&1 || sudo useradd --create-home --shell /bin/bash acpmcp
sudo -iu acpmcp
```

The remaining Linux commands are run as the service account. For an existing installation, do not reinstall or reset configuration unnecessarily. The example installs into the Linux filesystem rather than DrvFs, and outside any root that the MCP will expose. Clone into a dedicated location (or extract the release ZIP there):

```bash
mkdir -p "$HOME/services"
cd "$HOME/services"
git clone https://github.com/Trochez/ai-control-plane.git acp-source
cd acp-source/ai-control-plane-mcp
bash install-local.sh
./bin/acp-mcp doctor
./bin/acp-mcp selfcheck
python3 -m unittest discover -s tests -v
```

Record the absolute executable path with `realpath bin/acp-mcp`. The examples below use `/home/acpmcp/services/acp-source/ai-control-plane-mcp/bin/acp-mcp`. If installed elsewhere (e.g. `/opt/acp-mcp/ai-control-plane-mcp/bin/acp-mcp`), substitute that actual path in every example. The installer creates a venv, launcher, config (only if missing), and private state directory. It does not install third-party Python dependencies. An existing `config.toml` is not overwritten. For a standalone download, use [the original 1.0.1 ZIP](../releases/ai-control-plane-mcp-v1.0.1.zip) and verify SHA-256 against the adjacent `.sha256` file before extraction (`sha256sum -c ai-control-plane-mcp-v1.0.1.sha256` in the download directory).

## 3. Configure roots and permissions

The default config is `~/.config/acp-mcp/config.toml` **for the service user** (override with `ACP_CONFIG` or `--config PATH` before the subcommand). State defaults to `~/.local/state/acp-mcp`. Keep both outside every exposed root; keep the gateway source outside every exposed root as well. A source clone containing the gateway cannot itself be an exposed root. If you also work on this repository, use a separate working checkout for the exposed root. All roots must exist and be directories. The example below is a minimal setup for a first test; replace it with actual, narrow project paths after verifying OS permissions.

```bash
mkdir -p "$HOME/projects/acp-smoke"
printf 'ACP smoke test\n' > "$HOME/projects/acp-smoke/hello.txt"
chmod 700 "$HOME/.config/acp-mcp" "$HOME/.local/state/acp-mcp"
chmod 600 "$HOME/.config/acp-mcp/config.toml"
```

Edit the existing `[roots]` table (do not duplicate it). For example:

```toml
[roots]
smoke = "~/projects/acp-smoke"
# project = "/mnt/d/works/my-project"
# ai_loop = "/opt/ai-loop"
```

Keep `[server]` on `127.0.0.1`, `allow_unauthenticated_loopback = false`, and `enable_docker_read = false` under `[policy]` until required. Preserve the default secret-path denies. Default limits: 262144 read bytes, 1048576 write bytes, 50000 output bytes, 60 seconds command timeout. Read and metadata both use the read cap. Review all optional integration settings in [config.example.toml](../config.example.toml). Check OS read/write access to each root as the service account; on `/mnt/c` and `/mnt/d`, Windows ACLs also matter. Do not use `chmod 777`, broad ownership changes or root execution to resolve access errors.

```bash
./bin/acp-mcp doctor
./bin/acp-mcp selfcheck
```

## 4. Client-independent registration (recommended: STDIO)

The only required client capability is spawning a local MCP server process and exchanging newline-delimited JSON-RPC over stdin/stdout. Logs go to stderr. No OAuth token or HTTP listener is needed. Configure the client using its native MCP settings, keeping command and each argument separate. Generic examples (the outer `mcpServers` key varies by client):

Linux client **running as the service account**:

```json
{"mcpServers":{"ai_control_plane":{"command":"/home/acpmcp/services/acp-source/ai-control-plane-mcp/bin/acp-mcp","args":["serve","stdio"]}}}
```

Windows client, using WSL:

```json
{"mcpServers":{"ai_control_plane":{"command":"C:/Windows/System32/wsl.exe","args":["-d","Ubuntu","-u","acpmcp","--exec","/home/acpmcp/services/acp-source/ai-control-plane-mcp/bin/acp-mcp","serve","stdio"]}}}
```

Use the same distribution, OS identity, config path and state directory for MCP and local approvals. If a Linux client uses a different account, arrange an approved local execution mechanism under the service identity; do not give the agent unrestricted sudo. Set a reasonable startup timeout (e.g. 60 s for a cold WSL start) and tool timeout (e.g. 120 s, greater than the command timeout) when the client supports them. Start/reload the client and list MCP tools. A lazily started server may show `not started` until first use. A successful discovery is not yet a functional test.

**Optional client examples:** these are convenience mappings, not server dependencies. In Codex PowerShell:

```powershell
wsl.exe -d Ubuntu -u acpmcp --exec /usr/bin/whoami
codex mcp add ai_control_plane -- wsl.exe -d Ubuntu -u acpmcp --exec /home/acpmcp/services/acp-source/ai-control-plane-mcp/bin/acp-mcp serve stdio
codex mcp list
codex
```

Use `/mcp` in Codex. If adding a TOML `enabled_tools` allowlist for a read-only trial, put it under the single existing `[mcp_servers.ai_control_plane]` section, not on a hook's header; avoid PowerShell native argument quoting problems by editing TOML directly. In Pax, use the version's `/mcp help` and MCP installation/edit form (`/mcp install`, `/mcp edit NAME` if supported); choose STDIO, set the executable/arguments above, then `/mcp start NAME`, `/mcp status NAME`, `/mcp logs NAME` as appropriate. Use absolute `wsl.exe` if command lookup fails. For Cline, OpenCode or another MCP client, use the same executable/args in that client's documented format. The server contract is unchanged when switching models or providers. Restrict native client filesystem/terminal access separately if needed; a prompt alone is not a sandbox.

## 5. Verify independently of any CLI

Run as service account in Linux, from the installed server directory. This checks the actual STDIO transport, not just Python imports. Use an isolated smoke root for the first run.

```bash
./bin/acp-mcp serve stdio <<'JSONRPC'
{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-11-25","capabilities":{},"clientInfo":{"name":"acp-smoke","version":"1"}}}
{"jsonrpc":"2.0","method":"notifications/initialized"}
{"jsonrpc":"2.0","id":2,"method":"tools/list","params":{}}
{"jsonrpc":"2.0","id":3,"method":"tools/call","params":{"name":"server_info","arguments":{}}}
{"jsonrpc":"2.0","id":4,"method":"tools/call","params":{"name":"list_roots","arguments":{}}}
{"jsonrpc":"2.0","id":5,"method":"tools/call","params":{"name":"read_file","arguments":{"root":"smoke","path":"hello.txt"}}}
JSONRPC
sha256sum "$HOME/projects/acp-smoke/hello.txt"
```

Expect successful JSON-RPC replies, 24 tools, the configured alias and `ACP smoke test` with a SHA-256 matching the local file. In the client itself, call `server_info`, `list_roots`, `list_files(root="smoke",path=".")`, `file_metadata(root="smoke",path="hello.txt")` and `read_file` on the same file. Compare the hash and content. Try `git_status` on a separate configured trusted Git root and check its **exit_code**, not only the MCP call status. Use actual tool calls, not a shell fallback or a generated claim of success.

## 6. Exact local approval test

From the MCP client, call `request_action` with these arguments:

```json
{"action":"run_command","arguments":{"root":"smoke","cwd":".","argv":["/usr/bin/whoami"]}}
```

Expect PENDING, request_id and fingerprint. Before approval, an `execute_action` with the exact ID/action/arguments must be rejected. In a separate interactive Linux terminal **as the same service user**, execute `./bin/acp-mcp admin pending` and `./bin/acp-mcp admin approve REQUEST_ID` (replace REQUEST_ID with the real ID). Windows operators can use:

```powershell
$rid = Read-Host 'Request ID'
wsl.exe -d Ubuntu -u acpmcp --exec /home/acpmcp/services/acp-source/ai-control-plane-mcp/bin/acp-mcp admin approve $rid
```

Check action, all arguments, expiry and fingerprint, then type `AUTHORIZE` only if intended. The client calls `execute_action` with the same action/arguments plus `request_id`. Expect exit_code 0 and stdout `acpmcp` (or your service account name). Immediately repeat that exact harmless request ID: it must be rejected with `Requires an exact, unused local approval matching all arguments`. Approval is bound to all arguments, expires after 15 minutes by default, and is consumed before execution. Never automatically approve on the agent's behalf; after a failed or uncertain execution, inspect evidence before requesting a new approval. Never put secrets in command arguments. Approvals live in private SQLite state, not in the repository.

## 7. Write permissions and optional tools

Read tools require no write grant. For a narrowly scoped temporary write grant, run `./bin/acp-mcp admin grant write --root smoke --minutes 5` interactively; inspect and type `AUTHORIZE`. Call `write_file` with `root`, `path`, `content` and `expected_sha256` (`""` for a new file; the old SHA for a replacement). Confirm read-back and revoke using `./bin/acp-mcp admin revoke-grants`. `make_directory` requires a grant too. A deletion instead requires exact approval and current SHA. Never grant writes to sensitive/production roots for a smoke test. On DrvFs, v1.0.1 avoids redundant chmod for new files; existing-file replacement must preserve mode or fail safely.

Tool families: inventory (`server_info`, `list_roots`, `system_snapshot`, `process_list`), files (`list_files`, `read_file`, `file_metadata`, `search_text`), Git (`git_status`, `git_diff`), opt-in Docker reads (`docker_ps`, `docker_logs`), exact allowlisted services (`service_get`), SSH inventory (`list_ssh_hosts`), optional workspace agents (`list_workspace_agents`, `workspace_agent_status`), jobs/audit (`list_jobs`, `job_status`, `job_log`, `audit_recent`), writes (`write_file`, `make_directory`), approvals (`request_action`, `execute_action`). Actions include `run_command`, `ssh_command`, `start_plan`, `run_preflight`, `cancel_job`, `delete_file`, `docker_action`, `workspace_agent_trigger`. Read the tool schemas; configure integrations individually. SSH requires preconfigured hosts and trusted host keys, Docker requires explicit OS access, and services require exact allowed paths. Do not give the service account production credentials unnecessarily. `start_plan` passes only the plan path to the configured executable; if your launcher (e.g. AI Loop R3) requires an additional run-kind argument, use a separately reviewed compatible wrapper or leave this integration disabled. A successful MCP command does not validate the external workflow. Job monitoring does not guarantee recovery after gateway restart; no arbitrary stale-PID cancellation.

## 8. Troubleshooting, upgrades and removal

| Symptom | Action |
|---|---|
| Handshake failed | Inspect client MCP logs; check executable path/args, service user and config; run STDIO smoke test; ensure stdout only contains JSON-RPC. Some newer clients need legacy initialize fallback (supported 2025-11-25, 2025-06-18, 2025-03-26). |
| Windows error starting WSL | `wsl --list --verbose`; verify `wsl.exe -d Ubuntu -u acpmcp --exec /usr/bin/whoami`; absolute executable path; cold start timeout. |
| `File exceeds read limit` | Use a smaller fixture; both metadata and content enforce the configured cap. Do not remove limits merely to pass a test. |
| Git dubious ownership | Verify repository ownership and trust first, then as service user `git config --global --add safe.directory /absolute/trusted/repo`; never use `*`. Status excludes untracked files by design. |
| Approval rejected | Check same service account/config/state, exact action/args/ID, expiry and consumption; never bypass. |
| Permission denied on Windows-mounted files | Inspect Windows ACLs and WSL mount permissions; avoid running as root. |
| Other MCP servers failed | Troubleshoot their own paths/settings independently; a failure elsewhere is not proof ACP failed. |

For upgrade: stop client sessions and confirm there are no active jobs or pending sensitive actions; back up the installed source and private configuration/state securely (never commit them); revoke write grants; verify new source checksum; install in a separate directory, run tests/selfcheck, then point client to the new launcher. Do not restore old approval state blindly, as it can reintroduce stale authorizations. Rollback requires a verified previous source and review of state compatibility. For removal, unregister the MCP from clients and stop any optional systemd services; archive or delete local state only under operator control. Retain audit evidence as required.

## 9. Optional HTTP and remote access

STDIO is the recommended local transport. If a local client requires HTTP, use the loopback-only stateless JSON POST `/mcp`, with an operator-generated bearer token in `ACP_HTTP_BEARER_TOKEN` (minimum 24 characters), no public binding, and exact `allowed_origins` for browser clients. Start `./bin/acp-mcp serve http` as the service account. No standalone SSE stream is implemented. For remote ChatGPT integration, consult the current official documentation for eligible workspace plans, custom MCP servers and Secure MCP Tunnel; do not expose this server directly or attempt to bypass platform access controls. This code is not an OAuth authorization server and cannot send arbitrary messages to a normal ChatGPT conversation or read its history. Workspace Agent trigger/status is optional and cannot return response text. No remote ChatGPT, live SSH/Docker or combined Pax/Temporal/Graph Execution acceptance is implied by local tests.


## Persistent read-only SSH profiles (p3r_server)

Opt-in candidate. Reconcile the repository and installed gateway before installing; never downgrade a newer gateway. Use the existing locally configured `[ssh.hosts.p3r_server]` and trusted host key. Optional `read_only_unit` in that host table must be the actual verified systemd collector service name; it enables the `collector_status` profile, which can be added with `--profile collector_status`. No raw logs, arbitrary commands, remote paths or caller-controlled arguments are accepted. From the local interactive terminal, with the same ACP_CONFIG and state directory as the gateway:

```bash
acp-mcp admin ssh-read-grant --host p3r_server --profile uptime --profile memory --profile disk_root --profile clock --minutes 10080
acp-mcp admin ssh-read-status --host p3r_server
acp-mcp admin ssh-read-revoke --host p3r_server
```

Type AUTHORIZE once per selected set of profiles. Default 7 days; maximum 30. SQLite persists exact host/profile/SSH argv fingerprint and expiry across restarts. Changed effective destination/command invalidates the grant. Revocation blocks new admissions, not already admitted calls. Grants cannot be activated through MCP. Arbitrary `ssh_command` retains exact individual approval. Discover `ssh_read_profiles({"host":"p3r_server"})`; call `ssh_read_query({"host":"p3r_server","profile":"uptime"})` twice and verify exit_code 0, same grant_id, no request_id. Inspect `audit_recent` for activation, ADMITTED, result and denial events; audit stores metadata, not credentials or output. Strict host key checking, no forwarding or PTY. Protect local source/config/state from untrusted writers; the gateway policy is not an OS sandbox. Use a minimally privileged SSH account. Do not change VPS credentials or restart services as part of the rollout. Offline tests: `cd ai-control-plane-mcp && python -m unittest discover -s tests -v`. Live acceptance requires local activation and a reachable VPS.
