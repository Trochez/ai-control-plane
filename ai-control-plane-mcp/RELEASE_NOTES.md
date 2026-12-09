# Windows ACP 2.4.8-rc1 — GO-CORE operational acceptance / Aceptación operativa

**2026-12-08 — PASS 8/8.** Qualified local Windows deployment and actual reboot; proxy/worker v248, schema 8, Monitor V7, 49-tool rc3 gateway combination. Windows161/161, exact-source CI6/6, 24 matching installed files, 100 prior jobs/96 sessions preserved. Forge remote new/resume, locally selected isolated Pax, explicit Forge graph3/3, controlled recovery fixture and isolated rollback passed. Native GPU inventory, adaptive reservations, dependency scheduling, watchdog diagnostics, scoped stop, safe pre-launch fallback, optional reported progress, scheduler-only policy reload and retrospective ETA reports are included. No arbitrary postlaunch replay, strict affinity or online isolation guarantee. Not a public stable release.

**Español:** GO operativo Windows 8/8 tras reinicio real, 161/161 pruebas y CI6/6, estado y sesiones conservados, Forge remoto nuevo/reanudado y Pax aislado seleccionado localmente aprobados. Monitor V7, concurrencia adaptativa, grafos, watchdog, parada por identidad, telemetría GPU conservadora e informes retrospectivos ETA. Mejoras experimentales aplazadas, no completadas. No certificación de versión pública estable.

[English current guide](docs/WINDOWS_GO_EN.md) · [Guía vigente ES](docs/WINDOWS_GO_ES.md) · [GO evidence](../GO-CORE-ACCEPTANCE.md) · [Deferred backlog](../GO-ATOMIC-BACKLOG.md). Qualified runtime commit c3d4e12fad10f6a00a3f26d7a73f572c1c600b51; CI [48220159675](https://github.com/Trochez/ai-control-plane/actions/runs/48220159675). PR #5 remains the integration branch.

---

Historical release notes / Notas históricas (not v248 acceptance):

# Windows Multi-CLI bridge 2.3.0-rc1 — 2026-12-05

## Forge Full and local elevation update — 2026-12-08

- Explicit Full mode for new/resumed Forge sessions; discovery migrates existing templates without changing native model selection.
- Targeted Windows update with queue drain, backup and rollback; optional local administrator startup; separate authenticated local root launcher for Linux/WSL.
- Bilingual installation and acceptance procedures. Windows candidate 28/28; native Forge mock and real provider new/resume and isolated file edits passed. Live deployment, reboot and elevated/root acceptance remain pending.
- Modo Full explícito, actualización Windows con respaldo y elevación local opcional; launcher root local separado. Guías EN/ES; calificación de despliegue operativo y elevación todavía pendiente.


**English:** Persistent operator-local CLI selection, hot switching when the queue is idle, Forge/Pax/Codex discovery and extensible native templates, CLI-native model settings, session isolation, audited fallback (retry only before process launch; subsequent jobs after a running turn fails). Existing WSL gateway and grants preserved. Native Windows and WSL 27/27 tests each; 4 PowerShell parsers passed. Installed rc3 gateway + bridge discovered 46 tools; real remote Forge job succeeded in 4.66 s; real resume failed due to HTTP 429/400 and triggered confirmed fallback to Pax; operator switched back to Forge with live worker. Startup stale-heartbeat fix installed and verified by file hash and syntax check, but full cold restart remains untested. Live provider stability and production certification remain open.

**Español:** Selección local persistente del CLI, cambio en caliente con cola inactiva, detección de Forge/Pax/Codex y plantillas extensibles, modelos nativos, sesiones independientes y fallback auditado (reintento solo antes de arrancar el proceso; después de un fallo de ejecución se aplica a trabajos posteriores). Gateway WSL y permisos preservados. 27/27 pruebas en Windows y WSL, cuatro scripts PowerShell validados. Gateway rc3 instalado + bridge: 46 herramientas; trabajo Forge real exitoso en 4,66 s; reanudación fallida por HTTP 429/400 con fallback confirmado a Pax; retorno a Forge con worker vivo. Corrección de heartbeat instalada y validada por hash y sintaxis, sin prueba de reinicio completo en frío. Pendientes estabilidad del proveedor y certificación productiva.

[English install](docs/INSTALL_EN.md) · [Instalación español](docs/INSTALL_ES.md) · [Bridge reference](cli-autonomy/README.md)

---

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


## Adaptive scheduler 2.4.1-rc1 / Scheduler adaptativo

[Installation, DAG API, resource policy, monitor, qualification and limitations](cli-autonomy/ADAPTIVE-V241.md). Release candidate; do not downgrade with pending graphs.


## Adaptive execution 2.4.2-rc1 / Ejecución durable

[Installation, recovery and verification](cli-autonomy/ADAPTIVE-V242.md).
