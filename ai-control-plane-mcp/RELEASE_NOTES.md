# Current release / Versión actual — 2026-12-19

[English](docs/OPERATIONS_EN.md) | [Español](docs/OPERATIONS_ES.md)

**2.4.8-rc1 / 65-tool qualified local configuration.** Older examples below are historical; use current operations guide and root README for daily startup and update. / Los ejemplos antiguos de abajo son históricos; usa la guía actual de operación y README principal.

# Release v1.0.0 — 2026-11-09

## Included

- Standalone Python standard-library MCP gateway, stdio + loopback-only stateless Streamable HTTP JSON.
- MCP 2025 legacy handshake negotiation (up to 2025-11-25), tools/list, tools/call, resources/list/read, prompts/list, ping.
- 25+ MCP tools across filesystem, Git, processes, Docker (read), HTTP services, SSH inventory, jobs, approvals, and optional Workspace Agents API.
- Operator-controlled roots, secret-name denials, symlink boundary checks, SHA-based optimistic writes.
- SQLite approvals, expiring grants, one-use execution fingerprints, audit records and job log capture.
- Exact-approval local shell, SSH, Docker operation and ai-loop plan controls.
- Native Ubuntu/WSL setup, Powershell WSL install launcher, optional systemd templates, detailed README and SECURITY.

## Validation performed in build environment

- `python -m unittest discover -s tests -v`: 14 tests passing.
- `python -m compileall -q acp_mcp`: passing.
- `install-local.sh` under a clean temporary HOME: passing.
- `acp-mcp selfcheck` after installation: passing.
- MCP stdio round-trip using a real subprocess: passing.
- MCP stateless loopback HTTP POST /mcp + Origin rejection: passing.
- Real connection with ChatGPT and Secure MCP Tunnel: **not tested** (account, tunnel ID and local machine credentials not available).
- Real SSH/OpenCode/Hermes/Docker/Workspace Agent APIs: **not tested** (user infrastructure not connected to this runtime).

## Known limitations

- Not a full multi-tenant OAuth endpoint, public HTTPS server, official SDK-powered transport, or OS sandbox.
- MCP 2026-07-28 modern `server/discover` lifecycle and MCP Events are not implemented. Modern clients should fall back to legacy initialize.
- Command jobs are monitored while the server process is alive; post-crash final exit code may be unknown.
- No direct access to normal ChatGPT Web chat messages/history. Workspace Agent API can queue and inspect status, not retrieve generated content.
- Strict per-action manual approvals intentionally add friction to privileged operations.
