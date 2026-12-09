# AI Control Plane — MCP Bridge and autonomous CLI agents

## Current qualified Windows release — 2.4.8-rc1 (GO-CORE)

**GO-CORE: PASS (8/8), 2026-12-08.** The installed Windows proxy/worker, schema 8, Monitor V7 and 49-tool rc3 combination passed real post-reboot acceptance. Forge is locally preferred, Pax is available subject to local selection. Windows 161/161, Windows/Linux CI 6/6, 24 runtime hashes matched, 100 prior jobs and 96 sessions retained. The qualified source is c3d4e12fad10f6a00a3f26d7a73f572c1c600b51 on feat/adaptive-scheduler-v3 (PR #5); this is an operational GO, not a public stable release.

**Start here:** [Current installation and operation (English)](ai-control-plane-mcp/docs/WINDOWS_GO_EN.md) · [Instalación y operación (español)](ai-control-plane-mcp/docs/WINDOWS_GO_ES.md) · [GO acceptance evidence](GO-CORE-ACCEPTANCE.md).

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

**Linux/WSL local root gateway (optional and separate):** review and install the gateway in a root-owned, non-world/group-writable location (default `/opt/acp-mcp/ai-control-plane-mcp`), prepare a separate private root configuration and state, then use the root-owned copy of `Start-ACP-Root.sh`. For details and exact configuration, see the [English installation guide](ai-control-plane-mcp/docs/INSTALL_EN.md). Do not reuse the normal instance's state, credentials or grants, or attach the remote tunnel. Exact action approvals remain in force and persistent arbitrary-command trust is forbidden for a root gateway. The local root launcher is Linux/WSL-oriented, not a tested macOS deployment.

**Qualification:** the candidate passed 28 bridge tests on Windows; the installed Forge executable reported native `system/init.permissionMode=bypassPermissions` in new and resumed sessions (mock and real OmniRoute), and a real isolated file create/edit passed. PowerShell and Bash syntax checks passed. At that historical stage live activation, reboot and elevation were not yet validated; Windows post-reboot and elevated operation are now qualified under GO-CORE, Linux root remains deferred. A successful candidate test is not a production GO.


[Español](README.es.md) · [Complete installation guide](ai-control-plane-mcp/docs/INSTALL_EN.md) · [Bridge reference](ai-control-plane-mcp/cli-autonomy/README.md)

**Historical Windows release:** 2.3.0-rc1 on branch `feat/multi-cli-router-v23`. The Multi-CLI section supersedes older Windows upgrade procedures below. Use the separate guide for a clean source checkout on any PC.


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

## Historical OneShot workflow (2.2.0-rc1 — do not use for Multi-CLI upgrades)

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

`-RequireResearchGrant` checks the selected Windows workspace's existing grant; omit it for read-only legacy startup. It does not grant permissions or verify WSL sandbox authorization. For the historical rc2 workflow, 44 tools are required. In Multi-CLI 2.3, the default is automatic recognized-count discovery; specify 46 for the tested rc3 gateway. The fresh Windows installer also accepts `-TempDir`. Never infer remote connectivity or sandbox qualification from `LOCAL_READY=PASS` alone. See the local qualification steps below. The path policy rejects Windows rooted/drive-relative/UNC paths and reserved devices; native Windows CI now runs alongside Linux CI.

## 2.2.0-rc1 coordinated candidate — local qualification required

**Not a stable release.** The earlier 2.1.0 instructions below are historical. Drain jobs and stop the ACP worker and its tunnel (leave OmniRoute running). Use a reviewed checkout of the feature branch, regular PowerShell and the existing Ubuntu/acpmcp gateway installation.

```powershell
$ErrorActionPreference = 'Stop'
$Root = 'D:\works\ai-control-plane'
$Repo = Join-Path $Root '.acp-research-source'
$Branch = 'feat/workspace-research-policy-v2'
$BackupDir = 'D:\ACP-Research-Backups'
if (!(Test-Path "$Repo\.git")) {
    git -c core.autocrlf=false clone --branch $Branch --single-branch https://github.com/Trochez/ai-control-plane.git $Repo
} else {
    $Current = git -C $Repo branch --show-current
    if ($LASTEXITCODE -ne 0 -or $Current -ne $Branch) { throw 'Unexpected source branch' }
    git -C $Repo -c core.autocrlf=false pull --ff-only origin $Branch
}
if ($LASTEXITCODE -ne 0) { throw 'Git failed' }
& "$Repo\ai-control-plane-mcp\cli-autonomy\Update-ACP-22-OneShot.ps1" -BackupDir $BackupDir
```

This keeps the update checkout and new Windows rollback backup on D:, without switching the existing working repository. Bash scripts are forced to LF by `.gitattributes` and the updater also normalizes existing CRLF files. The installed Windows runtime, tunnel profile and WSL distribution retain their existing locations; this is not a runtime or VHD migration. Keep the backup directory private and outside MCP-exposed roots. After a successful update, remove the old `%LOCALAPPDATA%\ACP-Research-Source` checkout only if it contains no local changes or unpublished commits. Never delete the active runtime, config, state or tunnel profile.

The updater tests both layers and retains existing config and state. Each layer backs up its files; cross-layer rollback is not atomic. Require `COORDINATED_UPGRADE=PASS` and 44 discovered tools. Install sandbox prerequisites locally as WSL root if absent; do not change kernel security settings to force a pass:

```powershell
wsl -d Ubuntu -u root -- apt-get update
wsl -d Ubuntu -u root -- apt-get install -y bubblewrap debootstrap
wsl -d Ubuntu -u root -- debootstrap --variant=minbase --include=python3 noble /opt/acp-offline-rootfs https://archive.ubuntu.com/ubuntu/
```

The last command assumes a new, empty rootfs path and amd64 Ubuntu; reuse an existing reviewed rootfs instead of overwriting it. Operator-only qualification, as acpmcp, creates a narrow synthetic fixture under the existing `p3r_research` root:

```powershell
wsl -d Ubuntu -u acpmcp --cd /opt/acp-mcp/ai-control-plane-mcp --exec /opt/acp-mcp/ai-control-plane-mcp/.venv/bin/python -m acp_mcp.research_qualify --root p3r_research --rootfs /opt/acp-offline-rootfs
wsl -d Ubuntu -u acpmcp --exec /opt/acp-mcp/ai-control-plane-mcp/bin/acp-mcp admin grant research-run --root p3r_research --minutes 43200
wsl -d Ubuntu -u acpmcp --exec /opt/acp-mcp/ai-control-plane-mcp/bin/acp-mcp admin grant research-download --root p3r_research --minutes 43200
& "$env:LOCALAPPDATA\ACP-CLI-Autonomy-v2\Start-ACP-OneShot.ps1" -Workspace p3r_research
```

After qualification and local grants, run the actual synthetic acceptance before restart and again afterward (the second run verifies the existing archive rather than fetching it again):

```powershell
wsl -d Ubuntu -u acpmcp --cd /opt/acp-mcp/ai-control-plane-mcp --exec /opt/acp-mcp/ai-control-plane-mcp/.venv/bin/python -m acp_mcp.research_acceptance --root p3r_research --live-download
```

Require `LOCAL_FIXTURE_ACCEPTANCE=PASS`, ten successful rounds and zero new legacy approvals. This is a local protocol test, not a remote ChatGPT/Pax test.

Run qualification from an interactive terminal; the module may require changing working directory to the installed gateway first (see CLI wrapper PYTHONPATH). Type AUTHORIZE locally at each prompt. If qualification fails, stop: do not weaken the sandbox. Check `research_wsl_offline_run` with profiles `acp-isolation-fixture` and `acp-training-fixture`. Downloads require a published SHA256 and are stored privately; no live trading or automatic extraction. For monitoring a path outside configured WSL roots, add only that specific directory to local TOML [roots], never an entire home directory. Prefer typed tools to legacy command approvals. Long-running durable execution, large model export, integrated restart and real workload acceptance remain unqualified; this fixture is not production certification.

## Research workspace grants — experimental 2.1.0-rc1 branch

The [research policy implementation](ai-control-plane-mcp/cli-autonomy/research_policy.py) is currently on [feat/workspace-research-policy-v2](https://github.com/Trochez/ai-control-plane/tree/feat/workspace-research-policy-v2), **not yet a production-approved release**. It adds local-only, persistent, expiring per-workspace grants and five MCP tools: `research_grants`, `research_read`, `research_write`, `research_binance_spec`, and `research_process_self`. Local grant/revoke commands are not remote MCP tools. Legacy approvals and autonomous Pax privileges are **unchanged**. Research Python execution, training and real Binance downloads are **not enabled** without independently verified OS isolation and egress restrictions. Do not treat a workspace allowlist as an OS sandbox.

Windows existing-installation upgrade, from a reviewed local checkout of this branch, in a **regular non-administrator PowerShell**, after intentionally stopping the ACP bridge and worker (not the provider):

```powershell
$ErrorActionPreference = 'Stop'
$Repo = Join-Path $env:LOCALAPPDATA 'ACP-Research-Source'
$Branch = 'feat/workspace-research-policy-v2'
if (-not (Test-Path -LiteralPath "$Repo\.git")) {
    git clone --branch $Branch --single-branch https://github.com/Trochez/ai-control-plane.git $Repo
    if ($LASTEXITCODE -ne 0) { throw 'Clone failed' }
} else {
    $Current = git -C $Repo branch --show-current
    if ($LASTEXITCODE -ne 0 -or $Current -ne $Branch) { throw 'Unexpected source branch' }
    git -C $Repo pull --ff-only origin $Branch
    if ($LASTEXITCODE -ne 0) { throw 'Update failed' }
}
$env:PYTHONUTF8 = '1'
$env:PYTHONIOENCODING = 'utf-8'
$Installer = Join-Path $Repo 'ai-control-plane-mcp\cli-autonomy\Update-ACP-Research.ps1'
if (-not (Test-Path -LiteralPath $Installer -PathType Leaf)) { throw 'Installer not found' }
& $Installer
```

The updater runs unit tests and compile checks before touching the installed program, backs up replaced files and `config.json`, and preserves configured Pax, OmniRoute, provider model, credentials, workspace aliases and existing `pax-nvidia` tunnel YAML. Restart the existing worker and tunnel using your normal launch sequence, then verify `agent_info` and `research_grants`. Remote verification is required after restart.

The source directory is created automatically by Git when absent; no pre-existing `$HOME/src/acp-source` checkout is required. Stop only the existing ACP worker and tunnel/bridge before updating, after confirming no jobs are running. Keep the provider running. If the installer succeeds, start the existing installation with:

```powershell
& "$env:LOCALAPPDATA\ACP-CLI-Autonomy-v2\Start-ACP-OneShot.ps1" -Workspace bot_trading
```

**Verified on 2026-12-04:** operator reported `UTF8=PASS`, Pax 0.77.0, `WORKER=PASS`, `TUNNEL_PROCESS=PASS`, `LOCAL_READY=PASS`; remote MCP calls `server_info`, `agent_info`, `list_roots`, and `agent_list_jobs` independently succeeded. Bridge 2.1.0-rc1 reported a live worker, Pax default adapter, no blocked workspaces and all research grants inactive. Base gateway still reports version 1.0.0 and 24 tools; bridge adds 11 tools (35 expected). Provider TCP was skipped; remote discovery of all five new tools, a fresh-session Pax inference test, and real sandbox qualification were not independently verified in this check. Startup does not activate grants automatically. `TUNNEL_PROCESS=PASS` alone is not proof of remote connectivity; successful remote RPCs are.

A local console on that Windows machine must explicitly authorize each workspace grant (once per chosen scope and duration):

```powershell
$Base = Join-Path $env:LOCALAPPDATA 'ACP-CLI-Autonomy-v2'
python "$Base\bridge.py" --config "$Base\config.json" grant-research --workspace bot_trading --operations read write binance-history process-own --hours 24
# Type AUTHORIZE_RESEARCH in the local console.
python "$Base\bridge.py" --config "$Base\config.json" revoke-research --workspace bot_trading
# Type REVOKE_RESEARCH in the local console.
```

Grant only an alias already present in your existing configuration. Revocation takes effect on the next research operation. These research grants are **not** automatically applied to legacy `run_command`, Pax shell tools, administrative tools or financial actions. See [detailed security limitations and acceptance criteria](ai-control-plane-mcp/cli-autonomy/README.md).


[Español](README.es.md) · [Base installation EN](ai-control-plane-mcp/docs/INSTALL_EN.md) · [Instalación base ES](ai-control-plane-mcp/docs/INSTALL_ES.md) · [Security](ai-control-plane-mcp/SECURITY.md) · [Validation](ai-control-plane-mcp/docs/VALIDATION.md) · [Bridge source and tests](ai-control-plane-mcp/cli-autonomy/) · [OneShot launcher](ai-control-plane-mcp/cli-autonomy/Start-ACP-OneShot.ps1)


## 0. Scope, architecture and evidence

ChatGPT or any compatible MCP client → private Secure MCP Tunnel (optional for local clients) → Windows Python Bridge v2 → original WSL MCP gateway (24 tools) and durable local worker (six agent tools) → configured CLI → model/provider → authorized project. The client, executor and model are independent. The qualified route is Windows 10/11 with WSL2 Ubuntu, a Windows Pax CLI and a local or remote model provider. The base gateway supports Linux/Ubuntu and WSL2; see the base guides for Linux STDIO. Native macOS/Linux autonomous Bridge installation and non-Pax executors have not been qualified by this Windows runbook. Codex is optional. No inbound public port, AI Loop, Temporal, or NVIDIA-specific model is required. Cloud account, plan, workspace and tunnel permissions may constrain ChatGPT integration; local STDIO does not require an OpenAI tunnel key.

Base source 1.0.1 reports runtime version 1.0.0. Autonomy 2.0.0-rc1 was the previous candidate, originally published at [47130090](https://github.com/Trochez/ai-control-plane/commit/47130090c72a9186e1178488162388c6c6124fdf). A real Windows/WSL Pax read-only run on 2026-12-02 completed with exit 0, a fresh session and Unicode output after UTF-8 was enabled. This is not a clean-PC test of the new OneShot launcher, a production security certification, or qualification of all providers. The root allowlist and CLI workspace policy are not OS sandboxes: run only with least privilege and isolate the executor from sensitive files, production credentials and live trading. Never commit keys, private config, state or approvals.

## 1. Fresh Windows prerequisites (once)

**Choose the executor before installing.** Pax below is an optional example, not a requirement. If Forge is your preferred CLI, install a verified native Forge executable, configure its provider in Forge itself, and validate `forge --version`, `forge run --help` and a harmless native prompt. Omit the Pax installation/configuration steps unless you want it as a fallback. In section 3 use `-DefaultAdapter forge` instead of `pax` (and `-ForgePath 'C:\actual\path\forge.exe'` if it is not on PATH). Codex is also optional; any other headless CLI requires a locally validated template. Do not install a Unix archive utility named pax as a coding agent.


Use a normal Windows account; elevation is only for installing system prerequisites. Install WSL2 Ubuntu with Python 3.11+ (Ubuntu 24.04 is suitable), Git, Python 3.12 and uv. If WSL/Git/Python/uv already exist, skip the corresponding command. If the distro is not named Ubuntu, the current installer uses that literal name and service account/path: either install Ubuntu as named or review and adapt the installer and legacy_argv before proceeding. Do not change system execution policy or disable application controls to force an executable to run.

```powershell
# Administrator PowerShell only for WSL installation, if missing:
wsl --install -d Ubuntu
# Restart Windows if requested, then use regular PowerShell:
wsl --list --verbose
# If these tools are missing, install them (or use official installers):
winget install --id Git.Git -e
winget install --id Python.Python.3.12 -e
winget install --id astral-sh.uv -e
```


Open a fresh non-admin PowerShell so the installed PATH is loaded. Clone the source outside any workspace that will be exposed. Install the Windows Pax coding CLI; not the Unix pax archive utility. See [Pax docs](https://pydantic.dev/docs/ai/pax/) and [uv installation](https://docs.astral.sh/uv/getting-started/installation/).

```powershell
# New regular PowerShell after installations; skip clone if already present.
$Source = Join-Path $HOME 'src\acp-source'
if (-not (Test-Path $Source)) {
    New-Item -ItemType Directory -Force (Split-Path $Source) | Out-Null
    git clone --branch feat/multi-cli-router-v23 --single-branch https://github.com/Trochez/ai-control-plane.git $Source
}
git -C $Source status --short --branch
python --version
git --version
uv --version
uv tool install pydantic-ai-pax
uv tool update-shell
```


Open a fresh terminal again if needed. Configure Pax interactively by running pax; follow its provider/model configuration for the installed version, choose a working model, supply provider credentials locally and test with a simple text-only prompt. Use existing CLI defaults, not a forced NVIDIA model. For Omniroute, install/start your own instance using its documentation and enter its OpenAI-compatible endpoint and provider key in Pax; http://localhost:20128/v1 is an example, not a requirement. Do not confuse provider keys with the OpenAI tunnel runtime key. The bridge needs pax.exe with --session-id, --resume and -p supported. Run the UTF-8 checks now:

```powershell
[Environment]::SetEnvironmentVariable('PYTHONUTF8','1','User')
[Environment]::SetEnvironmentVariable('PYTHONIOENCODING','utf-8','User')
$env:PYTHONUTF8 = '1'
$env:PYTHONIOENCODING = 'utf-8'
python -c "import sys; assert sys.version_info >= (3,11); assert sys.flags.utf8_mode; print('UTF8=PASS',chr(0x2705))"
Get-Command python.exe,pax.exe
pax --version
pax --help
```


## 2. Create an isolated test repository and install the base MCP in WSL

Create an actual directory, not a placeholder. Record the WSL path printed by wslpath. This initial fixture is the only repository written by the setup example.

```powershell
$Workspace = Join-Path $env:LOCALAPPDATA 'ACP-CLI-Test'
New-Item -ItemType Directory -Force -Path $Workspace | Out-Null
if (-not (Test-Path "$Workspace\.git")) {
    git -C $Workspace init
    if (-not (Test-Path "$Workspace\AGENTS.md")) {
        'Read-only ACP smoke test. Do not modify files.' | Set-Content "$Workspace\AGENTS.md" -Encoding utf8
    }
    git -C $Workspace add AGENTS.md
    git -C $Workspace -c user.name=ACP-Smoke -c user.email=acp-smoke@example.invalid commit -m 'Initial isolated smoke fixture'
}
wsl.exe -d Ubuntu --exec wslpath -a $Workspace
```


Open Ubuntu using wsl -d Ubuntu. The installer below expects the base executable at /opt/acp-mcp/ai-control-plane-mcp/bin/acp-mcp. For an existing installation, skip cloning/installing over it and review its config instead. The base server uses only the Python standard library.

```bash
# In Ubuntu as the normal sudo-capable local operator:
sudo apt update
sudo apt install -y python3 python3-venv git procps
python3 --version
id acpmcp >/dev/null 2>&1 || sudo useradd --create-home --shell /bin/bash acpmcp
sudo install -d -o acpmcp -g acpmcp /opt/acp-mcp
# Fresh install only; do not overwrite an existing checkout.
sudo -u acpmcp -H git clone --branch feat/multi-cli-router-v23 --single-branch https://github.com/Trochez/ai-control-plane.git /opt/acp-mcp
sudo -iu acpmcp
cd /opt/acp-mcp/ai-control-plane-mcp
bash install-local.sh
nano ~/.config/acp-mcp/config.toml
```


In nano replace the existing [roots] table with the single test alias (use the real wslpath output, not the example literal below). Preserve server/policy defaults, no public HTTP bind, secret protections and optional integrations disabled unless explicitly needed. Save with Ctrl+O, Enter, Ctrl+X. The service user must be able to read the Windows directory under its existing NTFS/WSL permissions. Never use chmod 777 or run the MCP as root.

```toml
[roots]
test = "/mnt/c/Users/YOUR_WINDOWS_USER/AppData/Local/ACP-CLI-Test"
```


Run the following as acpmcp. If Git reports dubious ownership, verify the repository and, only if trusted, set git config --global --add safe.directory /actual/absolute/path for that one checkout as acpmcp; never use *. Check git_status exit_code, not just the RPC response. Expect 29 gateway tools on this branch (31 with rc3) and the test root.

```bash
# Still as acpmcp, with real path configured:
./bin/acp-mcp doctor
./bin/acp-mcp selfcheck
python3 -m unittest discover -s tests -v
./bin/acp-mcp serve stdio <<'JSONRPC'
{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-11-25","capabilities":{},"clientInfo":{"name":"local-test","version":"1"}}}
{"jsonrpc":"2.0","method":"notifications/initialized"}
{"jsonrpc":"2.0","id":2,"method":"tools/list","params":{}}
{"jsonrpc":"2.0","id":3,"method":"tools/call","params":{"name":"server_info","arguments":{}}}
{"jsonrpc":"2.0","id":4,"method":"tools/call","params":{"name":"list_roots","arguments":{}}}
{"jsonrpc":"2.0","id":5,"method":"tools/call","params":{"name":"git_status","arguments":{"root":"test"}}}
JSONRPC
exit
```


## 3. Install Bridge v2 and qualify local MCP discovery (once)

Read the [autonomy security and adapter notes](ai-control-plane-mcp/cli-autonomy/README.md) before enabling autonomous jobs. Return to normal Windows PowerShell. The installer validates native CLI flags, runs the base selfcheck and autonomy unit tests, creates an isolated state/config directory outside the project, and probes the combined STDIO server. The local operator explicitly opts in. Do not rerun the installer to overwrite an existing config.

```powershell
$Source = Join-Path $HOME 'src\acp-source'
$Workspace = Join-Path $env:LOCALAPPDATA 'ACP-CLI-Test'
$Base = Join-Path $env:LOCALAPPDATA 'ACP-CLI-Autonomy-v2'
$Autonomy = Join-Path $Source 'ai-control-plane-mcp\cli-autonomy'
wsl.exe -d Ubuntu -u acpmcp --exec whoami
wsl.exe -d Ubuntu -u acpmcp --exec /opt/acp-mcp/ai-control-plane-mcp/bin/acp-mcp selfcheck
if ($LASTEXITCODE -ne 0) { throw 'Base selfcheck failed' }
if (-not (Test-Path "$Base\config.json")) {
    & "$Autonomy\install.ps1" -Workspace $Workspace -Alias test -DefaultAdapter pax -EnableAutonomousAgents
} else {
    Write-Host 'Existing config: not overwritten; review before proceeding.'
}
if (-not (Test-Path "$Base\config.json")) { throw 'Bridge install did not complete' }
Copy-Item "$Autonomy\Start-ACP-OneShot.ps1" "$Base\Start-ACP-OneShot.ps1" -Force
python "$Base\probe.py" "$Base\config.json"
if ($LASTEXITCODE -ne 0) { throw 'Bridge discovery failed' }
python "$Base\bridge.py" --config "$Base\config.json" doctor
```


Expected on this branch: INSTALL_PASS, MCP_DISCOVERY_PASS: 44 with rc2 (46 with an existing rc3 gateway), and doctor showing 2.3.0-rc1, the selected adapter and test workspace. worker_alive may be false until startup. The bridge includes agent_info, agent_submit, agent_status, agent_result, agent_list_jobs, agent_cancel_queued in addition to the base tools. A successful discovery is not a live model test.

## 4. OpenAI Secure MCP Tunnel setup (once; skip for local-only STDIO)

Read the [official Secure MCP Tunnel guide](https://developers.openai.com/api/docs/guides/secure-mcp-tunnels) and [ChatGPT plugin connection guide](https://developers.openai.com/plugins/deploy/connect-chatgpt). In [Platform tunnel settings](https://platform.openai.com/settings/organization/tunnels), select the right organization, create or reuse a tunnel and associate it with the intended ChatGPT workspace. Tunnel creators need Tunnels Read + Manage; the runtime key and plugin operator need Read + Use. Create or obtain a restricted runtime API key in [Platform API keys](https://platform.openai.com/settings/organization/api-keys), not an admin key. Record the tunnel ID locally. Access is account/organization/workspace dependent; if no eligible custom plugin option exists, use local STDIO, do not bypass platform restrictions.

Download the Windows architecture-matching tunnel-client release from [official releases](https://github.com/openai/tunnel-client/releases/latest) or the Platform download link. Verify the release checksum against the publisher-provided checksums (Get-FileHash -Algorithm SHA256 on the downloaded archive); extract and copy tunnel-client.exe into the directory below. Do not install a random third-party binary. Use the local path rather than assuming a package manager install.

```powershell
$TunnelDir = Join-Path $env:LOCALAPPDATA 'OpenAI\tunnel-client'
New-Item -ItemType Directory -Force $TunnelDir | Out-Null
# After extracting the verified release executable to $TunnelDir:
if (-not (Test-Path "$TunnelDir\tunnel-client.exe")) { throw 'Install verified tunnel-client.exe first' }
$userPath = [Environment]::GetEnvironmentVariable('Path','User')
if (($userPath -split ';') -notcontains $TunnelDir) {
    [Environment]::SetEnvironmentVariable('Path', ($userPath.TrimEnd(';') + ';' + $TunnelDir), 'User')
}
$env:Path = "$TunnelDir;$env:Path"
tunnel-client --version
tunnel-client help quickstart
```


Load the runtime key without displaying it. Persistent user environment storage is optional and is not encrypted; use a secure local credential workflow if available. For session-only storage, run OneShot from this same terminal. Do not share the key with ChatGPT or put it in YAML, command arguments or logs.

```powershell
# Keep the literal key out of the shell history and config files.
$env:CONTROL_PLANE_API_KEY = [Environment]::GetEnvironmentVariable('CONTROL_PLANE_API_KEY','User')
if (-not $env:CONTROL_PLANE_API_KEY) {
    $secret = Read-Host 'Tunnel runtime API key' -AsSecureString
    $ptr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secret)
    try {
        $env:CONTROL_PLANE_API_KEY = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($ptr)
        if ([string]::IsNullOrWhiteSpace($env:CONTROL_PLANE_API_KEY)) { throw 'Empty key' }
        # Optional persistence for daily startup; Windows user environment is not encrypted.
        if ((Read-Host 'Persist key for this Windows user? Type YES') -eq 'YES') {
            [Environment]::SetEnvironmentVariable('CONTROL_PLANE_API_KEY',$env:CONTROL_PLANE_API_KEY,'User')
        }
    } finally {
        [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($ptr)
        Remove-Variable secret,ptr -ErrorAction SilentlyContinue
    }
}
```


Create the profile for the **Bridge v2 serve command**, not the WSL base command. The profile name pax-nvidia is a historical fixed name used by the included start-tunnel.ps1; it does not choose a model. On an existing profile, first stop only the identified previous tunnel, back up the YAML outside exposed roots, inspect it locally (avoid printing credentials), then regenerate the profile or update its MCP command to the exact Bridge command using supported tunnel-client configuration. Retain the existing tunnel ID and env reference for the key; do not overwrite a working profile blindly.

```powershell
$Base = Join-Path $env:LOCALAPPDATA 'ACP-CLI-Autonomy-v2'
$Py = (Get-Command python.exe).Source
$McpCommand = '"{0}" "{1}" --config "{2}" serve' -f $Py.Replace('\','/'),"$Base\bridge.py".Replace('\','/'),"$Base\config.json".Replace('\','/')
$TunnelId = Read-Host 'Tunnel ID from Platform'
$Profile = Join-Path $env:APPDATA 'tunnel-client\pax-nvidia.yaml'
if (Test-Path $Profile) { throw 'Existing profile: review/back up and configure explicitly; do not overwrite blindly' }
tunnel-client init --sample sample_mcp_stdio_local --profile pax-nvidia --tunnel-id $TunnelId --mcp-command $McpCommand
if ($LASTEXITCODE -ne 0) { throw 'Profile initialization failed' }
tunnel-client doctor --profile pax-nvidia --explain
if ($LASTEXITCODE -ne 0) { throw 'Tunnel doctor failed' }
```


Expected doctor result pass (optional Codex plugin SKIP is acceptable). Ensure the profile uses the Windows bridge.py command with --config and serve, and the control-plane key is referenced via the environment. The v2 launcher sets MCP_COMMAND as well. Never substitute an old base-only generic tunnel command.

## 5. OneShot daily startup (one command after configuration)

Start the configured provider if it is local, e.g. Omniroute. It is not installed or started by this repository. Use a regular PowerShell from any directory. The first command works for the initial test workspace, the second illustrates a previously registered workspace and optional TCP check; choose one, not both.

**Recommended daily command (Windows 10/11 + WSL2, after installation and configuration):**

```powershell
# Test workspace, with any provider configured in the CLI:
$env:PYTHONUTF8 = '1'; $env:PYTHONIOENCODING = 'utf-8'; & "$env:LOCALAPPDATA\ACP-CLI-Autonomy-v2\Start-ACP-OneShot.ps1" -Workspace test
# Example: registered bot_trading workspace and local Omniroute on port 20128:
$env:PYTHONUTF8 = '1'; $env:PYTHONIOENCODING = 'utf-8'; & "$env:LOCALAPPDATA\ACP-CLI-Autonomy-v2\Start-ACP-OneShot.ps1" -Workspace bot_trading -ProviderPort 20128
```

On any supported Windows PC, replace `bot_trading` with the alias registered during installation; use the actual local provider port or omit `-ProviderPort` for other providers. No need to open Pax manually or pin a model. Ensure the tunnel key is loaded and tunnel-client is on PATH. Execution via `agent_submit` is autonomous when the local policy is enabled; native CLI permissions still apply. The launcher has no `-AutoApprove` or `-Yolo` option, and legacy operations retain local approval. Universal approval and native macOS/Linux compatibility are not guaranteed.


The launcher uses the installed scripts, sets UTF-8, checks paths, adapter executable, runtime-key presence, doctor and optional provider TCP. It starts separate worker and tunnel consoles only when needed. Keep them open. It does not terminate existing processes; cold startup may register new adapters and local selection changes only the active CLI. It verifies the worker process and heartbeat, but not an existing tunnel's profile or a running worker's entire environment. LOCAL_READY=PASS means local checks passed, not remote authentication or inference; REMOTE_ACCEPTANCE=PENDING is intentional. On failure inspect the relevant console. If PowerShell blocks a downloaded script, verify its origin and follow your organization's approved execution policy rather than disabling controls.

Manual fallback (two separate non-admin PowerShell consoles, only if the respective service is not already running):

```powershell
$env:PYTHONUTF8 = '1'
$env:PYTHONIOENCODING = 'utf-8'
& "$env:LOCALAPPDATA\ACP-CLI-Autonomy-v2\start-worker.ps1"
```


```powershell
if (-not $env:CONTROL_PLANE_API_KEY) { $env:CONTROL_PLANE_API_KEY = [Environment]::GetEnvironmentVariable('CONTROL_PLANE_API_KEY','User') }
if (-not $env:CONTROL_PLANE_API_KEY) { throw 'Load tunnel runtime key locally first' }
& "$env:LOCALAPPDATA\ACP-CLI-Autonomy-v2\start-tunnel.ps1"
```


Diagnostic from a third console:

```powershell
$Base = Join-Path $env:LOCALAPPDATA 'ACP-CLI-Autonomy-v2'
python "$Base\bridge.py" --config "$Base\config.json" doctor
Get-Process tunnel-client -ErrorAction SilentlyContinue | Select-Object Id,StartTime
Get-CimInstance Win32_Process | Where-Object { $_.Name -match '^python(w)?\.exe$' -and $_.CommandLine -like '*ACP-CLI-Autonomy-v2*bridge.py*' -and $_.CommandLine -match '\bworker\b' } | Select-Object ProcessId,Name,CreationDate
```


doctor must report worker_alive=true, expected workspace/default_adapter, and no block for that workspace. A running tunnel process alone is insufficient: check its doctor/console and local admin readiness (/healthz, /readyz or /ui using the actual configured address), then verify a remote tool call.

## 6. Connect ChatGPT and accept the system end-to-end

Keep both consoles running. In an eligible ChatGPT workspace open Plugins, add a custom MCP server, choose Tunnel, select or paste the same tunnel ID, configure authentication as required, review permissions and create the plugin (e.g. ai-control-plane). Enable it in a regular chat. Refresh discovery or reconnect after changing the server. The expected combined discovery on this branch is 35 tools, although server_info itself reports only 24 for the forwarded base gateway.

First call server_info, agent_info, list_roots, agent_list_jobs, git_status(root=test) and file_metadata(root=test,path=AGENTS.md). Verify worker_alive, authorized/unblocked root and workspace, no incompatible jobs, and Git exit_code 0. If any fail, stop before submission. Ask the client to call agent_submit with a unique key and **omit session_id**:

```json
{
  "workspace": "test",
  "adapter": "pax",
  "idempotency_key": "unique-operator-generated-key",
  "prompt": "Read AGENTS.md, run git status --short --branch and git rev-parse HEAD, report the SHA256 of AGENTS.md. Do not modify files, access secrets, push, deploy or trade. Return ACP_SELECTED_CLI_END_TO_END_PASS and the Unicode character ✅ only if successful."
}
```


Record the returned id (job ID) and session (session ID); compare against previous sessions. Query agent_status and agent_result with the returned job_id until terminal, or resume polling later without submitting again. Require SUCCEEDED, code 0, the requested marker, Unicode output and actual branch/SHA evidence. Recheck Git and AGENTS.md metadata independently before/after; compare the SHA256 exactly. The base Git status omits untracked files; no changes detected is not a complete filesystem audit. The .git directory is protected; verify HEAD locally with git rev-parse HEAD if independent SHA verification is required. Any missing evidence is PARTIAL/NO_GO, not a fabricated pass. Test in the isolated repo before enabling real projects.

Optional qualification: use the same idempotency key and exact same arguments to confirm it returns the same job, then a different key without session_id to confirm a new session; reuse a successful session only when explicitly testing resume. Do not submit concurrent writes to the same checkout. Interrupted or timed-out jobs require local recovery, not blind retry.

## 7. Register any real project (once per project)

Two distinct permissions are required: [roots] of the WSL gateway for independent inspection; workspaces in Windows config.json for autonomous execution. Use the same alias and the same physical folder. Stop both services gracefully only after agent_list_jobs confirms no active or queued jobs. Review the actual directory and ensure it does not overlap another workspace or include bridge source, configuration, queue/state or sensitive data. The following updates only the Windows workspace map, with backup and validation; it does not grant an OS sandbox.

```powershell
# Stop worker and tunnel gracefully after checking no RUNNING/QUEUED jobs.
$Base = Join-Path $env:LOCALAPPDATA 'ACP-CLI-Autonomy-v2'
$Cfg = Join-Path $Base 'config.json'
$Alias = Read-Host 'Project alias (letters, digits, _ or -)'
if ($Alias -notmatch '^[A-Za-z0-9_-]{1,40}$') { throw 'Invalid alias' }
$Project = (Resolve-Path -LiteralPath (Read-Host 'Absolute existing project directory')).Path
if (-not (Test-Path -LiteralPath $Project -PathType Container)) { throw 'Not a directory' }
$c = Get-Content -LiteralPath $Cfg -Raw | ConvertFrom-Json -ErrorAction Stop
if ($c.workspaces.PSObject.Properties[$Alias]) { throw 'Alias exists; review manually' }
$c.workspaces | Add-Member -MemberType NoteProperty -Name $Alias -Value $Project
foreach ($entry in $c.workspaces.PSObject.Properties) {
    if (-not [IO.Path]::IsPathRooted($entry.Value) -or -not (Test-Path -LiteralPath $entry.Value -PathType Container)) { throw "Invalid: $($entry.Name)" }
}
$Backup = "$Cfg.bak.$(Get-Date -Format 'yyyyMMdd-HHmmss')"
Copy-Item -LiteralPath $Cfg -Destination $Backup
[IO.File]::WriteAllText($Cfg,($c | ConvertTo-Json -Depth 100),[Text.UTF8Encoding]::new($false))
python "$Base\bridge.py" --config $Cfg doctor
if ($LASTEXITCODE -ne 0) { Copy-Item $Backup $Cfg -Force; throw 'Policy invalid; previous config restored' }
wsl.exe -d Ubuntu --exec wslpath -a $Project
```


Copy the WSL path printed above. In Ubuntu run sudo -iu acpmcp and nano ~/.config/acp-mcp/config.toml; add the same alias under the existing [roots] table with that exact path. Keep other roots and policies unchanged; back up config privately first. Run /opt/acp-mcp/ai-control-plane-mcp/bin/acp-mcp doctor and selfcheck as acpmcp. Restart using OneShot -Workspace <your alias>; confirm both list_roots and agent_info, Git exit_code, and a fresh read-only job. For an existing real project do not run git init or generate the smoke fixture in it.

## 8. Daily work in a fresh session; any CLI and any project

Use ChatGPT as supervisor and the repository as persistent context. In a new chat ask: 'Use ai-control-plane to check server_info, agent_info, list_roots, agent_list_jobs and git_status for my workspace. If authorized and idle, send agent_submit with a unique key, default adapter and no session_id. Read AGENTS.md, README.md, plans, backlog, Git and evidence; select the next atomic task and its acceptance criteria; implement and run applicable tests; update backlog and HANDOFF.md; return job/session IDs, evidence, blockers and PASS/PARTIAL/NO_GO. Independently inspect changes and tests. No secrets, destructive operations, live trading, production deployment or push unless explicitly authorized.' Modify the objective for your own project. A new ChatGPT chat and a new CLI session are distinct; omit session_id for the latter. Idempotency keys prevent duplicates: reuse only for the identical request; new intentional job = new key. Do not trust process exit alone. Preserve project instructions and state in versioned docs; keep secrets out of handoffs.

Local MCP clients do not need a tunnel or key. Register the absolute Windows Python command and separate arguments using your client's STDIO schema, for example (replace every placeholder with the actual path):

```json
{
  "mcpServers": {
    "ai_control_plane": {
      "command": "C:/absolute/path/to/python.exe",
      "args": ["C:/absolute/path/to/bridge.py", "--config", "C:/absolute/path/to/config.json", "serve"]
    }
  }
}
```


Start the worker independently. Do not configure an executor to recursively delegate jobs to itself. The bridge supports adapter templates with absolute executables, start/resume arrays and session_mode assigned/jsonl/none; consult the [adapter README](ai-control-plane-mcp/cli-autonomy/README.md) and run live acceptance for any other CLI. Model selection remains in that CLI. On Linux, use the [base STDIO guide](ai-control-plane-mcp/docs/INSTALL_EN.md) for the supported gateway; this Windows launcher is not a native macOS/Linux autonomous installer.

## 9. Approvals, security and recovery

Autonomous jobs require explicit local policy activation and trusted workspaces. They are not a universal grant for legacy MCP actions. For legacy request_action/execute_action, obtain exact request_id, review its action and arguments locally and enter AUTHORIZE only if appropriate. Approval is one-use and expires. For temporary write_file grants see the base guide (admin grant write --root ALIAS --minutes 30, revoke-grants). Do not auto-approve remote requests or store secrets in arguments.

```powershell
wsl.exe -d Ubuntu -u acpmcp --exec /opt/acp-mcp/ai-control-plane-mcp/bin/acp-mcp admin pending
$RequestId = Read-Host 'Exact request_id'
wsl.exe -d Ubuntu -u acpmcp --exec /opt/acp-mcp/ai-control-plane-mcp/bin/acp-mcp admin approve $RequestId
```


Before shutdown check agent_list_jobs; if no active/queued jobs, Ctrl+C in the respective worker and tunnel terminals. Do not kill all Python processes or delete lock files. For interrupted or timed-out jobs, stop the worker, inspect status, orphan processes and filesystem effects; the locally approved ack-recovery command can unblock the inspected workspace. Review source and recovery semantics before using it.

```powershell
# Only after stopping the worker and checking for orphan CLI processes/effects:
$Base = Join-Path $env:LOCALAPPDATA 'ACP-CLI-Autonomy-v2'
$Alias = Read-Host 'Blocked workspace to recover'
python "$Base\bridge.py" --config "$Base\config.json" ack-recovery --workspace $Alias
```


## 10. Troubleshooting and acceptance checklist

| Symptom | Action |
|---|---|
| FileNotFoundError | Every workspace must be a real existing absolute directory; restore valid config backup; do not use example placeholders. |
| CONTROL_PLANE_API_KEY not set | Load the local runtime key in the current terminal; verify presence without printing it. |
| Session terminated / not initialized | Verify tunnel health and app connection, refresh/reconnect, retry read-only call individually. |
| Unknown tool agent_info | Wrong base-only target or stale discovery; stop old identified tunnel, configure Bridge serve and use start-tunnel.ps1, refresh plugin. |
| Stop existing tunnel first | Inspect PID/terminal, stop only the identified old tunnel; no duplicates. |
| worker_alive=false | Inspect worker console and doctor; verify no existing worker before restart. |
| msvcrt.locking PermissionError | Likely exclusive worker lock; check actual processes and jobs, stop the old worker safely; never delete lock. |
| charmap codec can't encode | Set PYTHONUTF8=1 and PYTHONIOENCODING=utf-8 in the worker launch environment; restart idle worker; retry fresh read-only job with Unicode. |
| provider refused / timeout | Start/check provider, verify CLI default model with text prompt; TCP alone is not inference. |
| WSL Git ownership / permission | Verify exact root, ACL and safe.directory for trusted checkout only. |
| workspace blocked | Inspect orphan effects and recover locally; no automatic retry. |
| Context overflow or failed job | Inspect result and Git before a new job; use persistent state and new session. |
| Codex SKIP | Optional, not a blocker for Pax. |

GO requires the base selfcheck/tests, combined 30-tool probe, actual worker heartbeat, correct root/workspace, live tunnel connection (if used), and a new-session real job with exit 0 and independent evidence. This does not certify production deployment or financial operations. For update/rollback, stop idle services, securely back up code/config/state, preserve the prior working version and original profile, rerun unit/discovery and E2E tests before accepting. The previous base-only gateway remains documented in [its README](ai-control-plane-mcp/README.md). Historical AI Loop files are separate from this MCP integration.


## Adaptive scheduler 2.4.1-rc1 / Scheduler adaptativo

[Installation, DAG API, resource policy, monitor, qualification and limitations](ai-control-plane-mcp/cli-autonomy/ADAPTIVE-V241.md). Release candidate; do not downgrade with pending graphs.


## Adaptive execution 2.4.2-rc1 / Ejecución durable

[Installation, recovery and verification](ai-control-plane-mcp/cli-autonomy/ADAPTIVE-V242.md).
