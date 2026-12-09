# AI Control Plane MCP — Installation and operations (English)

## Current qualified Windows release — 2.4.8-rc1 (GO-CORE)

**GO-CORE: PASS (8/8), 2026-12-08.** The installed Windows proxy/worker, schema 8, Monitor V7 and 49-tool rc3 combination passed real post-reboot acceptance. Forge is locally preferred, Pax is available subject to local selection. Windows 161/161, Windows/Linux CI 6/6, 24 runtime hashes matched, 100 prior jobs and 96 sessions retained. The qualified source is c3d4e12fad10f6a00a3f26d7a73f572c1c600b51 on feat/adaptive-scheduler-v3 (PR #5); this is an operational GO, not a public stable release.

**Start here:** [Current installation and operation (English)](WINDOWS_GO_EN.md) · [Instalación y operación (español)](WINDOWS_GO_ES.md) · [GO acceptance evidence](../../GO-CORE-ACCEPTANCE.md).

On the already qualified PC, if ACP is not running, use local interactive Administrator PowerShell:

```powershell
& "$env:LOCALAPPDATA\ACP-CLI-Autonomy-v2\Start-ACP-OneShot.ps1" -ExpectedTools 49 -Elevated
```

Monitor on any current installation:

```powershell
python "$env:LOCALAPPDATA\ACP-CLI-Autonomy-v2\monitor_adaptive.py" --all --details --interval 1
```

No reinstall is necessary. Adaptive admission, explicit dependency graphs, bounded watchdog diagnostics, controlled stop, durable state, optional progress plans, conservative GPU telemetry and read-only ETA reports are included. Unknown percentage/ETA is N/D. Arbitrary CLI automatic recovery, online same-workspace isolation, strict GPU affinity, calibrated prospective ETA, macOS/root qualification and public stable release are deferred. Do not use old upgrade scripts or discovery counts below for v248.

## Historical reference — previous Windows releases and base gateway

> The following older Windows upgrade recipes, branch names, tool counts and acceptance results are retained for historical reference only. For v248 use the current guide above. Base gateway configuration and credential examples remain useful when compatible; do not execute old updaters or root examples as part of GO-CORE.

## Forge Full by default and optional OS elevation (2026-12-08)

Forge runs from ACP with the explicit native flag `--mode bypass` in both the new-session and resume templates. Forge labels this **Full**; `accept-edits` is Auto-edit. An explicitly read-only task can still have the independent `ReadOnlyReview` intent. Native provider/model selection is unchanged. Full removes normal Forge approval prompts; use it only for trusted local workspaces and instructions. A workspace path is not an OS sandbox, and Full is not OS elevation.

**Existing Multi-CLI 2.3.0-rc1 installation:** open a local PowerShell terminal, allow existing jobs to finish and pause new submissions. From the current checkout:

```powershell
Set-Location .\ai-control-plane-mcp\cli-autonomy
.\Update-ACP-ForgeFull.ps1 -Workspace test
```

The targeted updater tests the candidate, checks the queue, backs up the installed config/registry/launcher, modifies only the Forge adapter and restarts ACP. It refuses to terminate active jobs. Keep the existing tunnel runtime credential available locally; never print it. `-InstallOnly` leaves ACP stopped after installation. For older bridge versions, use the Multi-CLI upgrade described below first; a fresh installation already creates the Full templates.

**Administrator startup:** open PowerShell as Administrator locally, with ACP stopped, and add `-Elevated` to the updater. On subsequent launches:

```powershell
& "$env:LOCALAPPDATA\ACP-CLI-Autonomy-v2\Start-ACP-OneShot.ps1" -CLI forge -Workspace test -Elevated
```

Omit `-Elevated` for a normal launch. The switch verifies the actual administrator token and local interactive terminal; a running worker cannot be elevated in place. It elevates the Windows worker/Forge, not the existing non-root WSL gateway. It does not grant arbitrary root privileges to the remote tunnel or change local MCP approval rules.

**Linux/WSL local root gateway (optional and separate):** review and install the gateway in a root-owned, non-world/group-writable location (default `/opt/acp-mcp/ai-control-plane-mcp`), prepare a separate private root configuration and state, then use the root-owned copy of `Start-ACP-Root.sh`. For details and exact configuration, see the root configuration below. Do not reuse the normal instance's state, credentials or grants, or attach the remote tunnel. Exact action approvals remain in force and persistent arbitrary-command trust is forbidden for a root gateway. The local root launcher is Linux/WSL-oriented, not a tested macOS deployment.

**Qualification:** the candidate passed 28 bridge tests on Windows; the installed Forge executable reported native `system/init.permissionMode=bypassPermissions` in new and resumed sessions (mock and real OmniRoute), and a real isolated file create/edit passed. PowerShell and Bash syntax checks passed. At that historical stage live activation, reboot and elevation were not yet validated; Windows post-reboot and elevated operation are now qualified under GO-CORE, Linux root remains deferred. A successful candidate test is not a production GO.

### Separate local root instance: exact prerequisites (Linux/WSL)

From a locally authenticated administrator terminal, review the root launcher and gateway code before installing them under root-controlled paths. Do not execute a root launcher directly from a writable shared checkout. The launcher requires a root-owned tree without group/other write access, including the virtual environment and Python code. Use an independent root state directory (0700) and config (0600):

```toml
[roots]
maintenance = "/absolute/path/to/approved/maintenance/workspace"
[server]
state_dir = "/root/.local/state/acp-mcp-root"
host = "127.0.0.1"
port = 8766
allow_unauthenticated_loopback = false
http_token_env = "ACP_HTTP_BEARER_TOKEN"
```

Save as `/root/.config/acp-mcp-root/config.toml`. Set a separate, strong `ACP_HTTP_BEARER_TOKEN` privately in that root terminal, then invoke `bash /root/path/to/reviewed/Start-ACP-Root.sh` and confirm `START_LOCAL_ROOT`. It uses the root-owned gateway installation at the default path, or an explicit root-owned path argument. Keep port 8766 authenticated on loopback; do not attach a remote tunnel. Use local exact action approvals and stop the process when finished. Running as root does not bypass application-level restrictions, remote SSH identity, or OS-specific protections.


[Español](INSTALL_ES.md) · [Original project README](../README.md) · [Security model](../SECURITY.md)

## Historical Windows Multi-CLI procedure (2.3.0-rc1)

For a new Windows PC, follow the [complete Windows prerequisites, WSL setup, native CLI setup and tunnel instructions](../../README.md#1-fresh-windows-prerequisites-once), then use the selected native CLI with the bridge installer. For an existing installation, use the Windows-only update below. The standalone Linux gateway instructions further down describe the original base gateway; their 24-tool count is historical, not the expected combined count of the Multi-CLI bridge.

### Obtain the correct source on any PC

Use a separate source checkout so an older branch or modified working tree is not overwritten:

```powershell
$Source = Join-Path $HOME 'src\acp-multicli'
if (!(Test-Path -LiteralPath $Source)) {
    git clone --branch feat/multi-cli-router-v23 --single-branch https://github.com/Trochez/ai-control-plane.git $Source
    if ($LASTEXITCODE -ne 0) { throw 'Clone failed' }
}
git -C $Source status --short --branch
# Confirm the branch and review local changes before continuing.
Set-Location (Join-Path $Source 'ai-control-plane-mcp\cli-autonomy')
```

For a fresh installation after the base gateway and isolated test workspace have been configured, run the following instead of the Pax-only example. Use the real Forge executable path if not on PATH:

```powershell
$Workspace = Join-Path $env:LOCALAPPDATA 'ACP-CLI-Test'
.\install.ps1 -Workspace $Workspace -Alias test -DefaultAdapter forge -EnableAutonomousAgents
```

For an existing installation older than Multi-CLI 2.3.0-rc1, do not run install.ps1 or overwrite config.json. Run `.\Update-ACP-MultiCLI-OneShot.ps1 -CLI forge -Workspace test` from this checkout (add `-ForgePath` if necessary). Preserve the existing runtime key and tunnel profile.

## Windows host CLI routing (Multi-CLI 2.3.0-rc1)

The bridge remembers the selected CLI in its existing private SQLite state. It discovers compatible native Forge, Pax and Codex executables on cold start; locally registered command templates support additional headless CLIs. Presence or a compatible help screen is not proof of provider access. A local configuration change or new executable requires stopped bridge processes; switching between already registered CLIs is atomic and requires an empty queued/running job set. The remote MCP client cannot change the local selection.

### Existing installation: upgrade without changing the WSL gateway

Run locally in an interactive PowerShell window using the source checkout of this release, with existing tunnel credentials available through the configured runtime key. Review the commands and make sure there are no active jobs. The one-shot stops only the identified ACP tunnel and idle worker, backs up the Windows bridge, runs regression tests, registers Forge, selects it, and restarts the worker/tunnel. It refuses unknown tunnel processes or still-open stdio sessions. It does not update the WSL gateway, restart the trading collector, alter SSH grants, or install a CLI/provider.

```powershell
Set-Location 'D:\works\ai-control-plane\.acp-research-source\ai-control-plane-mcp\cli-autonomy'
.\Update-ACP-MultiCLI-OneShot.ps1 -CLI forge -ForgePath 'D:\aiclis\forge\forge.exe' -Workspace test -BackupDir 'D:\ACP-Research-Backups'
```

On a different PC replace the source and Forge paths with the actual paths. If Forge is on PATH, omit `-ForgePath`. The backup path is optional and defaults to the install directory. If the installer refuses an active job or another stdio session, resolve that condition locally rather than killing unrelated processes. If startup fails after an upgrade, inspect the printed backup and local error; no remote success is implied.

### Everyday startup and hot switching

```powershell
$Start = Join-Path $env:LOCALAPPDATA 'ACP-CLI-Autonomy-v2\Start-ACP-OneShot.ps1'
& $Start -Workspace test                      # remember last selected CLI
& $Start -ChooseCLI -Workspace test           # menu; Enter retains current choice
& $Start -CLI forge -SelectOnly                # switch without restarting
& $Start -CLI pax -SelectOnly                  # switch back when no jobs are active
& $Start -ChooseCLI -SelectOnly                # interactive menu while running
```

For fresh Windows installs use the documented installer with `-DefaultAdapter forge` and optional `-ForgePath`. Existing local templates for Pax and Codex remain registered. The registry does not scan arbitrary programs or infer unknown command syntax; register additional native headless CLIs locally in the bridge configuration using validated start/resume argument arrays and supported session modes. Stop worker and stdio gateway before editing that configuration, then restart and qualify each adapter. Do not put credentials in templates. Forge uses native model routing with no MCP-imposed model; the current Forge template explicitly sets --mode bypass; its own mesh may internally route to other providers or CLI bridges according to your Forge settings.

Submit a new job using `agent_submit(workspace, prompt, idempotency_key)` without forcing an adapter. Existing sessions remain bound to their original CLI; select that CLI before resuming an old session. `agent_info` reports the current CLI, registered/available adapters and selection/fallback audit. A missing executable or pre-launch process creation failure permits automatic fallback to another registered CLI, using a new native session when necessary. Once a process has started, a failure is recorded and only subsequent jobs route to the alternative; an already-started job is never blindly replayed. Queued jobs retain their selected adapter unless pre-launch fallback is required. Interrupted workspaces remain subject to the existing recovery gate.

### Acceptance and rollback

Run from the source directory: `python -m unittest -v test_bridge test_research_policy test_multicli`. Use `python accept_multicli.py --forge-path <actual-exe>` for a disposable native offline start/resume test; add `--live` for a provider inference test (may consume your configured quota). After restart inspect `agent_info`, submit a unique read-only prompt in workspace `test`, poll `agent_status` / `agent_result`, and confirm the adapter and native completion. Check the saved backup before any manual rollback. The tunnel profile name `pax-nvidia` is a transport identifier, not the chosen execution CLI. Existing authorization policies and production workspaces remain unchanged.

See the dated installed-host acceptance below; initial provider failures are retained in the evidence.


### Verified host acceptance — 2026-12-05

- Native Windows and WSL regression: 27/27 each; four PowerShell scripts parsed. Native Forge offline start/resume: PASS.
- Installed Windows bridge 2.3.0-rc1 + existing WSL gateway 1.1.0-rc3: 46 combined tools (31 gateway + 15 bridge); remote server_info, agent_info, list_roots, agent_list_jobs: PASS. Existing roots, grants, queue and sessions were preserved.
- Fresh remote Forge job: SUCCEEDED, exit 0, exact nonce returned in 4.66 s. Live resume: FAILED (provider HTTP 429/400); the audit confirmed automatic Forge → Pax fallback, without replaying the failed job. Local hot selection Pax → Forge was then verified remotely; worker alive. The provider remains intermittent; earlier inference also returned HTTP 402. Do not claim live resume or production certification.
- Startup initially misread a stale heartbeat as a live worker. The [launcher fix](https://github.com/Trochez/ai-control-plane/commit/285c5feedf2a9f8159a9919c29285b66ac291474) is installed on the tested host: it checks the actual worker process, normalizes path separators, and waits beyond the old heartbeat TTL before accepting a newly started worker. Full cold reboot of the patched launcher has not yet been demonstrated.

### Troubleshooting and operating contract

`agent_info.default_adapter` is the effective persistent selection; `configured_default` is only the original configuration fallback. `available_adapters` means executable presence, not model health. A provider failure can move the active selection to Pax; run the selection command again to prefer Forge. A failed session cannot be resumed automatically. Start a new session with a new idempotency key after inspecting any side effects. Do not pass a hardcoded `adapter: pax` in directors or automation if the operator selected Forge. The Windows worker runs the selected CLI, while direct infrastructure tools (SSH, reads, Git, legacy command execution) remain independent of that CLI. Model/permission settings, including any internal Forge CLI bridges, remain native to each CLI.

If the tunnel is reachable but `worker_alive=false`, check the actual ACP worker process and start only the missing worker in a local console (not a second tunnel):

```powershell
$Base = Join-Path $env:LOCALAPPDATA 'ACP-CLI-Autonomy-v2'
$env:PYTHONUTF8 = '1'
$env:PYTHONIOENCODING = 'utf-8'
& "$Base\Start-ACP-OneShot.ps1" -Workspace test
```

Use the corrected launcher. Keep the worker console open; do not kill unrelated Python processes or delete the queue database/lock. An existing recovery block (e.g. `ai_control_plane`) is not cleared by changing CLI. Inspect orphan processes, effects and job history first; then stop the worker and use the documented local `ack-recovery` for that workspace only. A research grant being inactive does not prevent an already authorized autonomous agent job; typed research tools still require their own grants. Arbitrary command trust and SSH read grants remain separate local policies; CLI selection does not grant or extend them.

Discovery defaults to a recognized count (39/42/44/46); for the tested rc3 gateway require `-ExpectedTools 46`. With the rc2 gateway in this source branch, expect 44 (29+15); 39/42 are older partial variants. Do not downgrade an installed rc3 gateway merely to update the Windows bridge. Fresh Windows setup of this branch must use its own compatible gateway source. The SSH profile extension is separately maintained on `feat/p3r-ssh-read-profiles`; the branches diverge, and this documentation update does not merge or replace either gateway.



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


## Adaptive scheduler 2.4.1-rc1 / Scheduler adaptativo

[Installation, DAG API, resource policy, monitor, qualification and limitations](../cli-autonomy/ADAPTIVE-V241.md). Release candidate; do not downgrade with pending graphs.


## Adaptive execution 2.4.2-rc1 / Ejecución durable

[Installation, recovery and verification](../cli-autonomy/ADAPTIVE-V242.md).
