# ACP WSL — administrative operations (Root Broker V1)

[Spanish](ADMIN_WSL_ES.md) | [Root broker](../privileged/README.md) | [Operations](OPERATIONS_EN.md)

**Date:** 2026-12-19 · **Distribution:** v0.0.1-beta.1 · **Gateway:** 1.1.0-rc3 (acpmcp, UID 1001)

This guide documents the WSL administrative operations available through the **Root Broker V1**: a fixed-scope local executor that lets the gateway (user `acpmcp`) run exactly two read-only diagnostics as root, with no arbitrary shell, no file-content access, and no change to the MCP approval policy.

## 1. Scope and limits

| Property | Value |
|---|---|
| Allowed operations | `identity`, `gateway-metadata` |
| Execution | UID 0 (root), only via `sudo -n` from `acpmcp` |
| Arbitrary shell | **No** — the broker rejects any argument other than the two fixed ones |
| File reads | **No** — only `stat` metadata of three fixed gateway paths |
| Service restarts | **No** |
| Replaces MCP authorizations | **No** — time-bounded grants and exactapprovals remain in force |
| Network exposure | Local loopback only; never expose the gateway to untrusted networks |

The broker is **not** absolute root and not a sandbox. It does not remove the need for approval on real privileged operations; it only enables two diagnostic checks.

## 2. Installation state (verified 2026-12-19)

| Component | State |
|---|---|
| `/usr/local/libexec/acp-root-broker-v1` | Installed, root:root, 0755, hash `7348f033…cb049d` |
| `/etc/sudoers.d/acp-root-broker-v1` | Installed, root:root, 0440, validated with `visudo -c` |
| Gateway account | `acpmcp` UID 1001 (not root) |
| Gateway process | `python -m acp_mcp serve stdio` as `acpmcp` |

## 3. Certification (real evidence 2026-12-19)

Verified through actual MCP requests using the existing local command grant after interactive installation:

| Test | Command | Result |
|---|---|---|
| Root identity | `sudo -n /usr/local/libexec/acp-root-broker-v1 identity` | `ACP_ROOT_BROKER_V1 identity uid=0` — **PASS** |
| Gateway metadata | `sudo -n /usr/local/libexec/acp-root-broker-v1 gateway-metadata` | `uid=0` + `stat` of `/opt/acp-mcp`, `/opt/acp-mcp/ai-control-plane-mcp` and `bin/acp-mcp` — **PASS** |
| Extra-argument rejection | `… identity extra` | `sudo: a password is required` (rule does not match) — **PASS** |
| Unprivileged execution | broker identity without sudo | exit 77, DENIED: root required — **PASS** |

**Verdict: GO-WSL-ADMIN-OPS — PASS.** The two specific privileged operations are certified with real root execution through the broker, without modifying the active gateway or its authorizations.

## 4. Daily use

### 4.1 Quick check (without MCP)

```bash
wsl.exe -d Ubuntu -- bash -lc \
  "sudo -n -u acpmcp /usr/bin/sudo -n /usr/local/libexec/acp-root-broker-v1 identity"
```

Expected output: `ACP_ROOT_BROKER_V1 identity uid=0`.

### 4.2 Gateway installation metadata

```bash
wsl.exe -d Ubuntu -- bash -lc \
  "sudo -n -u acpmcp /usr/bin/sudo -n /usr/local/libexec/acp-root-broker-v1 gateway-metadata"
```

Expected output: a `uid=0` line followed by three `stat`lines (type, owner, group, mode) for the gateway paths.

### 4.3 Through MCP (exact approval)

With a locally approved MCP request, run only:

```sh
/usr/bin/sudo -n /usr/local/libexec/acp-root-broker-v1 identity
/usr/bin/sudo -n /usr/local/libexec/acp-root-broker-v1 gateway-metadata
```

Never add extra arguments or chain commands.

## 5. Failure diagnosis

| Symptom | Likely cause | Action |
|---|---|---|
| `sudo: a password is required` | Sudoers rule does not match (extra argument or unknown operation) | Verify the command is exactly one of the two fixed ones |
| `DENIED: root required` | Broker ran without root | Use `sudo -n` from `acpmcp` |
| `DENIED: unknown operation` | Unsupported operation | Only `identity` and `gateway-metadata` |
| `Unsafe parent directory` on reinstall | Permissions on `/usr/local` or `/etc/sudoers.d` changed | Fix root ownership and no-other-write mode before reinstalling |
| `Payload hash mismatch` | Payload does not match the pinned hash | Do not force; checkcheckout integrity |

## 6. Revocation

```powershell
wsl.exe -d Ubuntu -u root --exec /bin/bash /mnt/d/works/ai-control-plane/acp-github-sync-20261219/ai-control-plane-mcp/privileged/Install-ACP-Root-Broker-V1.sh revoke
```

Confirm with `REVOKE_ACP_ROOT_BROKER_V1`. Only the managed rule is removed; the executable is deleted only if its hash matches the pinned one. Other sudo rules are untouched.

## 7. Full regression (2026-12-19)

| Suite | Result |
|---|---|
| Gateway (`tests/test_gateway.py`) | 16/16 PASS |
| Bridge (`cli-autonomy/test_bridge.py`) | 10/10 PASS |
| Research policy (`cli-autonomy/test_research_policy.py`) | 10/10 PASS |
| MultiCLI (`cli-autonomy/test_multicli.py`) | 8/8 PASS |
| `compileall acp_mcp` | PASS |
| `acp-mcp selfcheck` | PASS |
| **Total** | **44/44 PASS** |

## 8. Security

- The broker exposes no arbitrary command output and no file contents.
- The sudoers rule is exact-scope and passwordless, limited to two arguments.
- No credentials, real state paths, orhost logs are published.
- Arbitrary command trust remains local, opt-in, and time-bounded; the broker does not replace it.