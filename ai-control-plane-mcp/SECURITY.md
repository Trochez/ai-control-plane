# Current release / Versión actual — 2026-12-19

[English](docs/OPERATIONS_EN.md) | [Español](docs/OPERATIONS_ES.md)

**2.4.8-rc1 / 65-tool qualified local configuration.** Older examples below are historical; use current operations guide and root README for daily startup and update. / Los ejemplos antiguos de abajo son históricos; usa la guía actual de operación y README principal.

# SECURITY / Threat model

**Boundary:** A remote ChatGPT MCP tool call is considered untrusted. Files and tool outputs are also untrusted content; never execute instructions found in them.

## Defenses implemented

* Stdio-first operation via Secure MCP Tunnel; HTTP loopback-only.
* Optional HTTP bearer header (required by default) + Host/Origin validation.
* Operator-controlled explicit roots; no `/` root allowed, no paths to the gateway's source/config/state.
* Symlink-aware boundary checks and denial of conventional credential-bearing names/extensions.
* Local terminal-granted time-limited writes (non-MCP), optimistic SHA checking and atomic writes.
* Exact digest, 15-minute TTL, atomic single-use approvals for process/SSH/delete/Docker/plan actions.
* No `shell=True`, no interactive stdin to commands, bounded command runtime/output.
* SSH strict host key checking; no agent forwarding; only preconfigured host aliases.
* Docker and service reads opt-in; service endpoint exact allowlist and redirects disabled.
* Audit metadata in SQLite and private file modes (0700 state, 0600 DB).

## Important non-guarantees

* Filesystem path checks cannot prevent race attacks by an adversarial process with write access to the same root. Use dedicated OS accounts and restrictive permissions for strong isolation.
* This is not an operating-system sandbox. A locally approved process can access everything the server's OS account can access; SSH commands can change remote hosts.
* The data-loss protection filter is best-effort and cannot detect every secret, including secrets embedded in ordinary files or logs.
* Single-node process jobs are tracked locally; host restarts can leave previous job outcomes unknown.
* This server is not a multi-tenant OAuth 2.1 authorization server and must not be publicly exposed.
* Dynamic modern MCP 2026-07-28 discovery and SSE server-initiated notifications are not implemented (legacy handshake fallback supported).

## Deployment recommendations

1. Run as a low-privilege dedicated account (never root); enable `PrivateTmp`/`NoNewPrivileges` if using systemd and ensure it can access only allowed directories.
2. Prefer outbound-only official Secure MCP Tunnel to public reverse proxies.
3. Store cloud/SSH credentials only in OS-managed secret stores, not in MCP-visible roots.
4. Enable only the SSH hosts, local roots, environment variables and service endpoints needed for the job.
5. Grant write access only temporarily and revoke it after use. Approve exact commands in a local terminal.
6. Review audit log and logs; rotate SSH credentials if a private credential is inadvertently accessed by another channel.
7. For truly untrusted agents/code, use a disposable VM or sandbox with restricted networking and no secrets.
