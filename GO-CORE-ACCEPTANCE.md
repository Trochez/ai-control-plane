# GO-CORE — alcance definitivo de operación Windows / Windows operational acceptance

**Decision requested by the owner (2026-12-08): narrow the previous 40-task integral target into a finite operational acceptance.** The original backlog is preserved; deferred features are not marked complete. This is a local operational GO for the qualified Windows installation, not a claim that a public stable release, unrestricted autonomous operation or every experimental feature is ready.

## Fixed scope / Alcance

Native Windows ACP 2.4.8-rc1 (schema 8), current account, six registered workspaces and existing local scoped grants, one verified worker and tunnel, Forge locally preferred and Pax available subject to local adapter selection, ordinary fresh and resume jobs, adaptive admission with conservative reservations, explicit DAG dependencies, same-workspace serialization, monitor V7, and fail-closed handling of uncertain effects. The reference implementation is commit c3d4e12fad10f6a00a3f26d7a73f572c1c600b51. No provider/model changes or OS privilege expansion are needed. Do not mistake a reported unit or a successful CLI exit for independent validation of arbitrary deliverables.

## Eight mandatory acceptance gates

| Gate | Acceptance criterion | Recorded result |
|---|---|---|
| CORE-01 startup and MCP | Real Windows reboot, one verified worker/tunnel, fresh local tool discovery, remote connection | PASS: LastBootUpTime 2026-12-09T04:00:11.500Z (23:00 Colombia Dec 8); elevated worker PID32344 born after reboot; proxy/worker 2.4.8-rc1; 49 tools; one tunnel |
| CORE-02 persisted state | SQLite integrity and earlier job/session/graph identities, config and local selection preserved | PASS: live and backup integrity OK; 100 prior job records, 96 sessions, 1 prior graph preserved, subsequent 3-node graph retained; config SHA unchanged versus backup; schema8; Forge preferred; ai_control_plane, p3r_research, practica scoped grants active |
| CORE-03 real CLI execution | Forge remote fresh and resume, Pax locally selected isolated smoke, no bypass of local selection | PASS: Forge fresh job d751c926-0474-4d90-8824-7e9ea3f7918f exit0 exact ACP_GO_POSTBOOT_FORGE_OK; resume 9a4befa5-ad01-4c3c-9022-938d71eaff6b exit0 exact ACP_GO_POSTBOOT_RESUME_OK same session 4c91d591-111e-4d33-a431-cfa6e2ddb7b1; Pax private-state job fa6762bf-abf3-4c8a-9c46-8c8d83504f9c exit0 exact response and unchanged workspace. Remote Pax while Forge selected correctly denied; no live selection change |
| CORE-04 scheduling and failure safety | Qualified adaptive admission, atomic reservations, graph ordering, no automatic postlaunch replay of uncertain effects; no orphan reservation at rest | PASS: exact-source regression suite includes concurrency, resource limits, idempotency, dependency order, stop/recovery and fault tests; real subprocess peak 6 in fixture; earlier live Forge graph a5142265-d1d2-48d9-9c41-33195b7603c8 3/3 exact responses, independent sessions and verified order; current fresh local MCP snapshot adaptive, maximum null, 0 running/queued/reserved; no arbitrary replay |
| CORE-05 monitor and honest ETA | Actual monitor after reboot, graph denominator and terminal outcome, no fabricated arbitrary percent or ETA | PASS: V7 actual 100.0% (3/3) ETA finished for verified prior graph; narrow terminal regression and real WSL PTY passed previously; Pax reported plan 3/3 previously; unknown total or inadequate history displays N/D, no claim of calibrated completion time |
| CORE-06 recovery and rollback baseline | Verified fixed recovery fixture and isolated schema rollback; healthy backups, unknown outcomes blocked; experimental replay disabled | PASS: real fault test exits73→0 seven unique receipts same job/session; isolated v247→v248→v247 code readback preserved three jobs/sessions and plan metadata; latest pre-reboot SQLite backup integrity PASS; experimental recovery profile disabled; no destructive live restore performed |
| CORE-07 exact-code QA | Qualified source matches installed runtime, full Windows regression and exact commit Linux/Windows CI | PASS: 24 checked runtime files match; post-reboot Windows161/161 PASS; CI 48220159675 for c3d4e12... SUCCESS 6/6 across Python3.11/3.12/3.13 Windows/Linux |
| CORE-08 documented supported operation | Finite operating instructions, boundaries, backup/maintenance and deferred features explicit | PASS: this record, BOOT-QUALIFICATION.md, ADAPTIVE-V248.md, RECOVERY-MCP.md and original GO-ATOMIC-BACKLOG.md retained; no unsupported feature represented as done |

**GO-CORE: PASS (8/8).** Exact code candidate is qualified on this installed Windows host, including actual post-reboot acceptance. No further reboot is required for this GO. This decision does not depend on a GitHub merge. The PR remains a candidate for repository integration; stable public release is a separate review/release decision. Future code/config changes require proportionate requalification.

## Operating instructions (EN)

Use the existing installed OneShot in a local interactive Administrator PowerShell after login, if the worker/tunnel are not already running:
```powershell
& "$env:LOCALAPPDATA\ACP-CLI-Autonomy-v2\Start-ACP-OneShot.ps1" -ExpectedTools 49 -Elevated
```
Do not duplicate an already verified worker or tunnel. No automatic Windows boot registration is claimed. Keep current provider/CLI configurations. Use local selection for changing the selected CLI; the current policy deliberately denies a remote request for a nonselected adapter. Verify actual session status/result and job ID after submission; use unique idempotency keys for new jobs and the same key only for the identical request. Explicit dependency graphs provide a meaningful task denominator; ordinary opaque CLI instructions do not. To monitor:
```powershell
python "D:\works\ai-control-plane\Monitor-ACP-Adaptive.py" --all --details --interval 1
```
For a single known graph use `--graph-id <id>` instead of `--all`. Ctrl+C stops the monitor only. Use actual status/exit/artifact evidence; N/D is correct when no valid denominator or comparable time history exists.

For maintenance drain running and queued jobs, verify identities and backup with SQLite's backup API, check integrity and code hashes, then use a reviewed version-specific guarded installer. Preserve the existing database and grants; never overwrite live state with an old backup merely to revert code. An uncertain interrupted job retains its block until locally reconciled. Do not acknowledge or replay blindly. For local stop use the existing exact-job stop workflow with reviewed reason and process identity; queued cancellation is separate. The verified backup used in this acceptance is adaptive-v248-gpu-backup-20261208-221519-fda2ff73 under the installed directory. Its config hash and preexisting records were verified against live state. Actual live rollback/fresh restore was not performed and requires separately planned maintenance; the isolated code rollback evidence is the supported baseline. Keep backups private.

## Instrucciones de operación (ES)

Después de iniciar sesión en Windows, si el MCP no está activo, abre PowerShell local como administrador y usa el OneShot anterior (49 herramientas con configuración actual). No iniciar duplicados. Forge sigue preferido; Pax requiere la selección local permitida. Usa un ID de idempotencia único para cada trabajo nuevo, recupera el resultado real y conserva el ID de sesión al reanudar. Para planes con tareas explícitas, usa grafos y el monitor anterior. Ctrl+C cierra únicamente el monitor. El porcentaje de tareas no es un porcentaje de esfuerzo; N/D es correcto si falta denominador o historial comparable.

Para mantenimiento, drena la cola, verifica identidad de procesos, respaldo SQLite consistente e integridad, hashes de código y configuración. No restaures una base antigua sobre trabajos nuevos ni reconozcas automáticamente efectos inciertos. Usa cancelación de cola o parada local por ID exacto según corresponda. No se reinició nuevamente el equipo durante esta aceptación. Se verificó un reinicio real ya realizado por el propietario.

## Explicitly deferred, not GO blockers for this scope

- Arbitrary postlaunch Forge/Pax automatic resume or semantic recovery; constrained transactional fixture remains opt-in and disabled in live config.
- Online same-workspace parallel isolation, hard GPU affinity/quotas, cross-provider actual model budgets, and automatic output reuse/merge. Existing conservative admission and exclusive workspace locking remain. No sandbox or hard GPU limit claim.
- Forecast calibration/guaranteed ETA for unknown tasks and contention; monitor reports historical estimates or N/D. No arbitrary Forge internal plan progress claim.
- Linux root execution, actual macOS interactive validation, live destructive rollback and remote recoverable profile activation. No root launch or new permissions.
- Unattended Windows startup registration, broad packaging/release and upstream integration. PR5 remains independent of local GO.

Retain these as an improvement backlog, requiring their own acceptance and authorization where appropriate. No continuing hourly implementation is required to obtain this GO once the record is saved. Reopen only for a regression or a separately chosen feature.
