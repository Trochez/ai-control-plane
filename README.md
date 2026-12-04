# AI Control Plane — MCP Bridge and autonomous CLI agents

## Current release candidate and choice of workflow

Bridge **2.2.0-rc1**, WSL gateway **1.1.0-rc2**, expected discovery **44 tools** (29 gateway + 15 bridge). This is the feature branch, not a stable release. For a fresh PC follow sections 1–4 below; for an existing installation use the update procedure immediately below. For daily operation use section 5. Choose authorization mode separately; startup never silently grants permissions.

| Use case | Authorization |
|---|---|
| Normal reads / monitoring | Configured root and applicable read policy |
| Windows research read/write/logs/checkpoints | Local workspace research grant |
| WSL offline Python / historical ZIP download | Separate local research-run / research-download grant |
| Arbitrary gateway commands | Exact per-request approval by default; optional time-limited local trust described below |
| SSH, deletion, Docker, plan and other legacy actions | Exact local approval; no blanket action-specific grant |
| Native CLI agent work | Explicitly enabled agent policy plus CLI-native permissions |

## Update an existing installation (OneShot)

First check `agent_list_jobs` and any separately launched research processes; wait for completion or stop them deliberately. Close the worker and its ACP tunnel with Ctrl+C in their own consoles. If you see `Drain jobs and stop ACP worker and tunnel first`, inspect the remaining matching processes without exposing their command arguments. Do not terminate all Python processes, OmniRoute or unrelated tunnels.

```powershell
$Base = Join-Path $env:LOCALAPPDATA 'ACP-CLI-Autonomy-v2'
$Bridge = Join-Path $Base 'bridge.py'
Get-CimInstance Win32_Process | Where-Object {
    $_.CommandLine -and (
        ($_.CommandLine.IndexOf($Bridge,[StringComparison]::OrdinalIgnoreCase) -ge 0 -and $_.CommandLine -match '\b(worker|serve)\b') -or
        ($_.Name -eq 'tunnel-client.exe' -and $_.CommandLine -match 'pax-nvidia')
    )
} | Select-Object ProcessId,Name,CreationDate
```

After confirming the displayed PIDs belong to idle ACP components, stop those specific processes from their consoles. If necessary use `Stop-Process -Id <verified PID>` only for that process. Then update:

```powershell
$ErrorActionPreference = 'Stop'
$Repo = 'D:\works\ai-control-plane\.acp-research-source'
$Branch = 'feat/workspace-research-policy-v2'
$BackupDir = 'D:\ACP-Research-Backups'
$TempDir = 'D:\ACP-Temp'
New-Item -ItemType Directory -Path $BackupDir,$TempDir -Force | Out-Null
$Sid = [System.Security.Principal.WindowsIdentity]::GetCurrent().User.Value
icacls $BackupDir /inheritance:r /grant:r "*${Sid}:(OI)(CI)F" "*S-1-5-18:(OI)(CI)F"
if ($LASTEXITCODE -ne 0) { throw 'Backup ACL failed' }
$env:TEMP = $TempDir
$env:TMP = $TempDir
if (-not (Test-Path "$Repo\.git")) {
    git -c core.autocrlf=false clone --branch $Branch --single-branch https://github.com/Trochez/ai-control-plane.git $Repo
} else {
    $Current = git -C $Repo branch --show-current
    if ($LASTEXITCODE -ne 0 -or $Current -ne $Branch) { throw 'Unexpected source branch' }
    git -C $Repo -c core.autocrlf=false pull --ff-only origin $Branch
}
if ($LASTEXITCODE -ne 0) { throw 'Git update failed' }
git -C $Repo status --short
git -C $Repo rev-parse HEAD
& "$Repo\ai-control-plane-mcp\cli-autonomy\Update-ACP-22-OneShot.ps1" -BackupDir $BackupDir -TempDir $TempDir
```

Review the checkout and verify the exact commit against the CI before executing, especially if an agent can write inside the parent workspace. Prefer a source checkout outside all exposed roots for a new PC (e.g. D:\ACP-Source); the nested path above is only for compatibility with existing installations. The update script runs syntax checks and Windows tests before modifying WSL, preserves config/state, creates per-layer backups, and checks 44 tools. Expected: `POWERSHELL_PREFLIGHT=PASS`, `WSL_UPGRADE=PASS`, `MCP_DISCOVERY_PASS: 44`, `COORDINATED_UPGRADE=PASS`. Cross-layer rollback is not atomic.

Use `-ResumeWindowsOnly` only when WSL is already at the intended revision and Windows alone failed. A 44-tool count alone does not distinguish gateway rc1 from rc2; for command trust verify `server_info.version == 1.1.0-rc2`. Do not use resume for the rc2 gateway upgrade. CRLF is normalized by the updater and .gitattributes. If a syntax error occurs, pull the fixed commit and require successful preflight; do not skip tests.

For disk C cleanup, after successful update check that the old `%LOCALAPPDATA%\ACP-Research-Source` checkout has no uncommitted changes or unpublished commits; only then remove that checkout. Move only identified historical backups to a private directory on D:. Never remove the active runtime, its state or tunnel profile. This does not migrate the runtime, Windows-installed dependencies or WSL VHD. WSL rootfs and downloads use the physical drive hosting its VHD.

## Scoped Windows research grants (recommended)

Use an existing Windows alias (e.g. test, bot_trading or p3r_research). Grants expire after the selected duration (1–720 hours), survive restart and do not authorize legacy run_command or WSL execution. Verify with agent_info or research_grants. Never run the revoke command unless you intend to remove the grant.

```powershell
$Base = Join-Path $env:LOCALAPPDATA 'ACP-CLI-Autonomy-v2'
python "$Base\bridge.py" --config "$Base\config.json" grant-research --workspace p3r_research --operations read write binance-history process-own --hours 720
# AUTHORIZE_RESEARCH
python "$Base\bridge.py" --config "$Base\config.json" doctor
# Only to revoke / Solo para revocar:
python "$Base\bridge.py" --config "$Base\config.json" revoke-research --workspace p3r_research
# REVOKE_RESEARCH
```

## Optional unrestricted local command trust (gateway 1.1.0-rc2)

**Danger: not a sandbox.** Disabled by default. The local operator can authorize any policy-accepted `run_command` argv for selected root aliases for at most 30 days. The alias constrains the initial working directory only, not the files, credentials, network or subprocesses reachable with the gateway user's OS permissions. Separate action-specific approvals are not a security boundary in this mode. Do not enable on a gateway account holding production or trading credentials. Revocation blocks future executions, not detached processes already started. Prior pending requests remain pending.

After a full coordinated update and successful CI, run interactively (one confirmation for the listed roots):

```powershell
wsl -d Ubuntu -u acpmcp --exec /opt/acp-mcp/ai-control-plane-mcp/bin/acp-mcp admin trust-commands --root ai_control_plane p3r_research --minutes 43200
```

Type `TRUST_ARBITRARY_COMMANDS` only after reviewing the risks. Inspect locally with the first command; the second revokes trust and is optional:

```powershell
wsl -d Ubuntu -u acpmcp --exec /opt/acp-mcp/ai-control-plane-mcp/bin/acp-mcp admin command-trust-status
wsl -d Ubuntu -u acpmcp --exec /opt/acp-mcp/ai-control-plane-mcp/bin/acp-mcp admin revoke-command-trust
```

Director: prefer typed `research_wsl_*` operations. When `request_action` returns `state=APPROVED` and `authorization=persistent_local_command_trust`, call `execute_action` with the same request ID and exact arguments; do not ask the operator to run `admin approve`. If `PENDING`, stop or use the typed alternative; never infer authority. Expiry/revocation and root binding are checked again when consuming a trusted request. The other explicit action types keep their individual approval flow. This is not durable isolated research execution and does not qualify the sandbox.


## Isolated WSL research, historical downloads and acceptance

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


[Español](README.es.md) · [Base installation EN](ai-control-plane-mcp/docs/INSTALL_EN.md) · [Instalación base ES](ai-control-plane-mcp/docs/INSTALL_ES.md) · [Security](ai-control-plane-mcp/SECURITY.md) · [Validation](ai-control-plane-mcp/docs/VALIDATION.md) · [Bridge source and tests](ai-control-plane-mcp/cli-autonomy/) · [OneShot launcher](ai-control-plane-mcp/cli-autonomy/Start-ACP-OneShot.ps1)


## 0. Scope, architecture and evidence

ChatGPT or any compatible MCP client → private Secure MCP Tunnel (optional for local clients) → Windows Python Bridge v2 → original WSL MCP gateway (29 tools) and durable local worker (six agent tools) → configured CLI → model/provider → authorized project. The client, executor and model are independent. The qualified route is Windows 10/11 with WSL2 Ubuntu, a Windows Pax CLI and a local or remote model provider. The base gateway supports Linux/Ubuntu and WSL2; see the base guides for Linux STDIO. Native macOS/Linux autonomous Bridge installation and non-Pax executors have not been qualified by this Windows runbook. Codex is optional. No inbound public port, AI Loop, Temporal, or NVIDIA-specific model is required. Cloud account, plan, workspace and tunnel permissions may constrain ChatGPT integration; local STDIO does not require an OpenAI tunnel key.

Base source 1.0.1 reports runtime version 1.0.0. Autonomy 2.0.0-rc1 was the previous candidate, originally published at [47130090](https://github.com/Trochez/ai-control-plane/commit/47130090c72a9186e1178488162388c6c6124fdf). A real Windows/WSL Pax read-only run on 2026-12-02 completed with exit 0, a fresh session and Unicode output after UTF-8 was enabled. This is not a clean-PC test of the new OneShot launcher, a production security certification, or qualification of all providers. The root allowlist and CLI workspace policy are not OS sandboxes: run only with least privilege and isolate the executor from sensitive files, production credentials and live trading. Never commit keys, private config, state or approvals.

## 1. Fresh Windows prerequisites (once)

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
$Source = 'D:\ACP-Source'
if (-not (Test-Path $Source)) {
    New-Item -ItemType Directory -Force (Split-Path $Source) | Out-Null
    git -c core.autocrlf=false clone --branch feat/workspace-research-policy-v2 --single-branch https://github.com/Trochez/ai-control-plane.git $Source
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
$Workspace = 'D:\ACP-CLI-Test'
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
sudo -u acpmcp -H git clone --branch feat/workspace-research-policy-v2 --single-branch https://github.com/Trochez/ai-control-plane.git /opt/acp-mcp
sudo -iu acpmcp
cd /opt/acp-mcp/ai-control-plane-mcp
bash install-local.sh
nano ~/.config/acp-mcp/config.toml
```


In nano replace the existing [roots] table with the single test alias (use the real wslpath output, not the example literal below). Preserve server/policy defaults, no public HTTP bind, secret protections and optional integrations disabled unless explicitly needed. Save with Ctrl+O, Enter, Ctrl+X. The service user must be able to read the Windows directory under its existing NTFS/WSL permissions. Never use chmod 777 or run the MCP as root.

```toml
[roots]
test = "/mnt/d/ACP-CLI-Test"
```


Run the following as acpmcp. If Git reports dubious ownership, verify the repository and, only if trusted, set git config --global --add safe.directory /actual/absolute/path for that one checkout as acpmcp; never use *. Check git_status exit_code, not just the RPC response. Expect 29 tools and the test root.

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
$Source = 'D:\ACP-Source'
$Workspace = 'D:\ACP-CLI-Test'
$Base = Join-Path $env:LOCALAPPDATA 'ACP-CLI-Autonomy-v2'
$Autonomy = Join-Path $Source 'ai-control-plane-mcp\cli-autonomy'
wsl.exe -d Ubuntu -u acpmcp --exec whoami
wsl.exe -d Ubuntu -u acpmcp --exec /opt/acp-mcp/ai-control-plane-mcp/bin/acp-mcp selfcheck
if ($LASTEXITCODE -ne 0) { throw 'Base selfcheck failed' }
if (-not (Test-Path "$Base\config.json")) {
    & "$Autonomy\install.ps1" -Workspace $Workspace -Alias test -DefaultAdapter pax -TempDir 'D:\ACP-Temp' -EnableAutonomousAgents
} else {
    Write-Host 'Existing config: not overwritten; review before proceeding.'
}
if (-not (Test-Path "$Base\config.json")) { throw 'Bridge install did not complete' }
python "$Base\probe.py" "$Base\config.json"
if ($LASTEXITCODE -ne 0) { throw 'Bridge discovery failed' }
python "$Base\bridge.py" --config "$Base\config.json" doctor
```


Expected: INSTALL_PASS on fresh installation, MCP_DISCOVERY_PASS: 44, and doctor showing version 2.2.0-rc1, default_adapter pax, test workspace. worker_alive may be false until startup. The bridge includes agent_info, agent_submit, agent_status, agent_result, agent_list_jobs, agent_cancel_queued in addition to the base tools. A successful discovery is not a live model test.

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
$env:PYTHONUTF8 = '1'; $env:PYTHONIOENCODING = 'utf-8'; & "$env:LOCALAPPDATA\ACP-CLI-Autonomy-v2\Start-ACP-OneShot.ps1" -Workspace test -TempDir 'D:\ACP-Temp'
# Example: registered bot_trading workspace and local Omniroute on port 20128:
$env:PYTHONUTF8 = '1'; $env:PYTHONIOENCODING = 'utf-8'; & "$env:LOCALAPPDATA\ACP-CLI-Autonomy-v2\Start-ACP-OneShot.ps1" -Workspace bot_trading -ProviderPort 20128 -TempDir 'D:\ACP-Temp'
```

On any supported Windows PC, replace `bot_trading` with the alias registered during installation; use the actual local provider port or omit `-ProviderPort` for other providers. No need to open Pax manually or pin a model. Ensure the tunnel key is loaded and tunnel-client is on PATH. Execution via `agent_submit` is autonomous when the local policy is enabled; native CLI permissions still apply. The launcher has no `-AutoApprove` or `-Yolo` option, and does not itself authorize commands; the separate local trust mode above is optional. Universal approval and native macOS/Linux compatibility are not guaranteed.


The launcher uses the installed scripts, sets UTF-8, checks paths, adapter executable, runtime-key presence, doctor and optional provider TCP. It starts separate worker and tunnel consoles only when needed. Keep them open. It never terminates existing processes or edits policy, and cannot verify an existing tunnel's profile or a running worker's environment. LOCAL_READY=PASS means local checks passed, not remote authentication or inference; REMOTE_ACCEPTANCE=PENDING is intentional. On failure inspect the relevant console. If PowerShell blocks a downloaded script, verify its origin and follow your organization's approved execution policy rather than disabling controls.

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

Keep both consoles running. In an eligible ChatGPT workspace open Plugins, add a custom MCP server, choose Tunnel, select or paste the same tunnel ID, configure authentication as required, review permissions and create the plugin (e.g. ai-control-plane). Enable it in a regular chat. Refresh discovery or reconnect after changing the server. The expected combined discovery on this branch is 44 tools, although server_info itself reports only 29 for the forwarded base gateway.

First call server_info, agent_info, list_roots, agent_list_jobs, git_status(root=test) and file_metadata(root=test,path=AGENTS.md). Verify worker_alive, authorized/unblocked root and workspace, no incompatible jobs, and Git exit_code 0. If any fail, stop before submission. Ask the client to call agent_submit with a unique key and **omit session_id**:

```json
{
  "workspace": "test",
  "adapter": "pax",
  "idempotency_key": "unique-operator-generated-key",
  "prompt": "Read AGENTS.md, run git status --short --branch and git rev-parse HEAD, report the SHA256 of AGENTS.md. Do not modify files, access secrets, push, deploy or trade. Return ACP_PAX_END_TO_END_PASS and the Unicode character ✅ only if successful."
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

Autonomous jobs require explicit local policy activation and trusted workspaces. They are not a universal grant for legacy MCP actions. For legacy request_action/execute_action, obtain exact request_id, review its action and arguments locally and enter AUTHORIZE only if appropriate. Approval is one-use and expires. For temporary write_file grants see the base guide (admin grant write --root ALIAS --minutes 30, revoke-grants). For the explicit optional command trust mode, follow the separate opt-in procedure above; do not approve PENDING requests on behalf of the operator. Never store secrets in arguments.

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
| MCP SSE probe 429 | Upstream throttling; check tunnel status and retry read-only discovery after backoff, do not start duplicate tunnels. |
| Drain jobs and stop ACP worker and tunnel first | Follow the update shutdown procedure above; check active jobs before stopping. |
| run_command remains PENDING | Confirm rc2, matching root and unexpired trust; generate a new request after opt-in. Other actions remain individually approved. |
| Codex SKIP | Optional, not a blocker for Pax. |

GO requires the base selfcheck/tests, combined 44-tool probe, actual worker heartbeat, correct root/workspace, live tunnel connection (if used), and a new-session real job with exit 0 and independent evidence. This does not certify production deployment or financial operations. For update/rollback, stop idle services, securely back up code/config/state, preserve the prior working version and original profile, rerun unit/discovery and E2E tests before accepting. The previous base-only gateway remains documented in [its README](ai-control-plane-mcp/README.md). Historical AI Loop files are separate from this MCP integration.
