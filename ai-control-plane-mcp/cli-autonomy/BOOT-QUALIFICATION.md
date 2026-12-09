# BOOT-01 — Windows startup and acceptance checklist / Arranque y aceptación

This is a preflight and controlled fresh-boot acceptance plan, not evidence that a reboot occurred. Preserve the active installation, state database, provider settings, local approvals and CLI sessions. Never reboot or stop a worker with active/queued work; the owner must separately authorize a real reboot (BOOT-02). Do not use a remote connector to terminate the tunnel that serves it.

## Prerequisites

- Same Windows account, Python >=3.11, psutil installed, PATH resolves python.exe and tunnel-client.exe.
- Installed files under %LOCALAPPDATA%/ACP-CLI-Autonomy-v2: bridge.py, config.json, start-worker.ps1, start-tunnel.ps1, Start-ACP-OneShot.ps1, probe.py, monitor_adaptive.py, all version-specific modules. Keep the existing state_dir and jobs-v2.sqlite3; do not create a replacement empty DB.
- Tunnel profile %APPDATA%/tunnel-client/pax-nvidia.yaml, existing runtime key in process/user/machine environment (never print or log it), and provider available according to the locally configured CLI.
- All registered workspace directories exist, have the intended owner/access policy, and do not overlap. Preserve explicit local grants and check expiry; do not reauthorize them implicitly.
- If running elevated, open a local interactive administrator PowerShell. Elevated agents inherit OS privileges; this is not a sandbox.
- No duplicate bridge workers or tunnels. Keep existing native Forge/Pax model selection. If changing CLI binary or model-related policy requires maintenance, drain first; do not regenerate settings on an active worker.

## Controlled fresh-boot steps

1. Before reboot, capture doctor health (version, PID/birth, queued/running, blocked, preferred CLI, grant status), IDs/status/session mapping of existing jobs, and database integrity. Verify a consistent SQLite backup and config hashes; never dump credentials. Require running=0 and pending=0. Preserve unresolved jobs and do not acknowledge them automatically. Record boot time before the reboot.
2. Only after separate operator authorization, reboot normally. The user can open an interactive administrator PowerShell after sign-in. Do not claim unattended boot registration: this command performs startup on demand.
3. Execute:
   ```powershell
   & "$env:LOCALAPPDATA\ACP-CLI-Autonomy-v2\Start-ACP-OneShot.ps1" -ExpectedTools 49 -Elevated
   ```
   The existing configuration has the optional recovery profile disabled, so fresh discovery is 49. A deliberately enabled fixed recovery profile would expose 50; use the count matching the reviewed installed configuration, never bypass discovery to make a test pass.
4. Require successful UTF-8 and tool discovery; confirm one verified worker and one tunnel, new boot time, fresh worker heartbeat/version and persistent preferred adapter. A TCP probe alone is not provider inference qualification.
5. From a fresh connected MCP session, verify agent_info, agent_scheduler_snapshot and existing grant expiry/status; compare job/session IDs and DB integrity. Use a new idempotency key and harmless exact-response smoke in the isolated test workspace for each configured adapter. No files or production effects. Do not replay an old job.
6. Reopen the monitor using `python "D:\works\ai-control-plane\Monitor-ACP-Adaptive.py" --all --details --interval 1`. Record each gate and failures. If any gate fails, stop the acceptance and preserve existing data; do not automatically reinstall, acknowledge, reset or broaden permissions.

## Live read-only preflight evidence (2026-12-08, Colombia)

Python 3.12.10; tunnel executable, profile and runtime key presence verified without revealing the key; all seven checked installed entry files present; state DB exists; six of six registered workspaces present; verified elevated worker v2.4.8-rc1, Forge preferred, no queued/running jobs or blocked workspaces at observation, one tunnel; active scoped grants ai_control_plane, p3r_research, practica. BOOT-01 documentation/preflight PASS; at this earlier observation BOOT-02 remained unqualified (see the later post-reboot PASS below). No reboot, startup mutation, grant renewal or credential export performed.

## Español

El arranque conserva el mismo usuario de Windows, configuración, clave existente (sin mostrarla), base SQLite y sesiones. Antes de reiniciar, exige cola vacía, respaldos consistentes, integridad y evidencia de identidades; no reconocer trabajos inciertos automáticamente. Tras un reinicio autorizado, abrir PowerShell local como administrador y ejecutar el OneShot anterior; validar descubrimiento fresco, heartbeat, un solo worker/túnel, CLI preferido y grants vigentes. Realizar pruebas nuevas inocuas por adaptador y verificar persistencia de IDs y estado. El monitor se abre por separado. No se garantiza inicio automático sin inicio de sesión; BOOT-02 estaba pendiente en esa observación; el resultado posterior PASS se registra abajo.

## Actual post-reboot qualification — 2026-12-08
The owner rebooted Windows; observed OS boot 2026-12-09T04:00:11.500Z. Fresh worker and proxy v2.4.8-rc1, PID32344 elevated, one tunnel, fresh49, config and previous records preserved, Forge fresh/resume and private selected Pax smoke PASS. See the [8-gate GO-CORE acceptance record](../../GO-CORE-ACCEPTANCE.md). This does not assert unattended startup registration or live destructive restore. BOOT-02 is qualified for the finite Windows operational scope.
