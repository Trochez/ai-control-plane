# CLI-independent agent autonomy bridge — 2.4.8-rc1

## Current qualified Windows release — 2.4.8-rc1 (GO-CORE)

**GO-CORE: PASS (8/8), 2026-12-08.** The installed Windows proxy/worker, schema 8, Monitor V7 and 49-tool rc3 combination passed real post-reboot acceptance. Forge is locally preferred, Pax is available subject to local selection. Windows 161/161, Windows/Linux CI 6/6, 24 runtime hashes matched, 100 prior jobs and 96 sessions retained. The qualified source is c3d4e12fad10f6a00a3f26d7a73f572c1c600b51 on feat/adaptive-scheduler-v3 (PR #5); this is an operational GO, not a public stable release.

**Start here:** [Current installation and operation (English)](../docs/WINDOWS_GO_EN.md) · [Instalación y operación (español)](../docs/WINDOWS_GO_ES.md) · [GO acceptance evidence](../../GO-CORE-ACCEPTANCE.md).

On the already qualified PC, if ACP is not running, use local interactive Administrator PowerShell:

```powershell
& "$env:LOCALAPPDATA\ACP-CLI-Autonomy-v2\Start-ACP-OneShot.ps1" -ExpectedTools 49 -Elevated
```

Monitor on any current installation:

```powershell
python "$env:LOCALAPPDATA\ACP-CLI-Autonomy-v2\monitor_adaptive.py" --all --details --interval 1
```

No reinstall is necessary. Adaptive admission, explicit dependency graphs, bounded watchdog diagnostics, controlled stop, durable state, optional progress plans, conservative GPU telemetry and read-only ETA reports are included. Unknown percentage/ETA is N/D. Arbitrary CLI automatic recovery, online same-workspace isolation, strict GPU affinity, calibrated prospective ETA, macOS/root qualification and public stable release are deferred. Do not use old upgrade scripts or discovery counts below for v248.

## Versión Windows cualificada vigente — 2.4.8-rc1 (GO-CORE)

**GO-CORE: PASS (8/8), 8 de diciembre de 2026.** Proxy/worker Windows instalados, esquema 8, monitor V7 y combinación rc3 de 49 herramientas superaron la aceptación real tras reiniciar. Forge preferido localmente, Pax disponible según selección local. Windows 161/161, CI Windows/Linux 6/6, 24 hashes de runtime coincidentes, 100 trabajos previos y 96 sesiones conservados. Código cualificado c3d4e12fad10f6a00a3f26d7a73f572c1c600b51 en feat/adaptive-scheduler-v3 (PR #5); GO operativo, no versión pública estable.

**Empieza aquí:** [Instalación y operación vigentes (español)](../docs/WINDOWS_GO_ES.md) · [Current installation and operation (English)](../docs/WINDOWS_GO_EN.md) · [Evidencia GO](../../GO-CORE-ACCEPTANCE.md).

En el PC ya cualificado, si ACP no está activo, usa PowerShell local interactivo como administrador:

```powershell
& "$env:LOCALAPPDATA\ACP-CLI-Autonomy-v2\Start-ACP-OneShot.ps1" -ExpectedTools 49 -Elevated
```

Monitor de cualquier instalación vigente:

```powershell
python "$env:LOCALAPPDATA\ACP-CLI-Autonomy-v2\monitor_adaptive.py" --all --details --interval 1
```

No es necesario reinstalar. Incluye admisión adaptativa, grafos explícitos de dependencias, diagnóstico watchdog acotado, parada controlada, estado durable, planes de progreso opt-in, telemetría GPU conservadora e informes ETA de solo lectura. Porcentaje/ETA desconocido = N/D. Se aplazan recuperación automática arbitraria, aislamiento online del mismo workspace, afinidad GPU estricta, ETA prospectivo calibrado, cualificación macOS/root y versión pública estable. No uses los actualizadores ni conteos históricos de abajo para v248.

## Historical reference / Referencia histórica

> Earlier Windows upgrade recipes and results are historical, not v248 instructions. Use the current guides above. / Las recetas Windows y resultados anteriores son históricos; utiliza las guías vigentes de arriba. Root execution is outside GO-CORE / ejecución root fuera de GO-CORE.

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

**Linux/WSL local root gateway (optional and separate):** review and install the gateway in a root-owned, non-world/group-writable location (default `/opt/acp-mcp/ai-control-plane-mcp`), prepare a separate private root configuration and state, then use the root-owned copy of `Start-ACP-Root.sh`. For details and exact configuration, see the [English installation guide](../docs/INSTALL_EN.md). Do not reuse the normal instance's state, credentials or grants, or attach the remote tunnel. Exact action approvals remain in force and persistent arbitrary-command trust is forbidden for a root gateway. The local root launcher is Linux/WSL-oriented, not a tested macOS deployment.

**Qualification:** the candidate passed 28 bridge tests on Windows; the installed Forge executable reported native `system/init.permissionMode=bypassPermissions` in new and resumed sessions (mock and real OmniRoute), and a real isolated file create/edit passed. PowerShell and Bash syntax checks passed. At that historical stage live activation, reboot and elevation were not yet validated; Windows post-reboot and elevated operation are now qualified under GO-CORE, Linux root remains deferred. A successful candidate test is not a production GO.

## Forge Full por defecto y elevación opcional del SO (2026-12-08)

ACP ejecuta Forge con el parámetro nativo explícito `--mode bypass` tanto en sesiones nuevas como reanudadas. Forge lo denomina **Full**; `accept-edits` es Auto-edit. Una tarea expresamente de revisión puede conservar la intención independiente `ReadOnlyReview`. No cambia la selección nativa del proveedor ni del modelo. Full elimina las confirmaciones habituales de Forge; úsalo únicamente con instrucciones y espacios de trabajo confiables. Un directorio de trabajo no constituye un sandbox del SO y Full no equivale a elevación.

**Instalación Multi-CLI 2.3.0-rc1 existente:** abre PowerShell local, permite que terminen los trabajos actuales y pausa los nuevos envíos. Desde el checkout vigente:

```powershell
Set-Location .\ai-control-plane-mcp\cli-autonomy
.\Update-ACP-ForgeFull.ps1 -Workspace test
```

El actualizador específico prueba el candidato, verifica la cola, respalda la configuración, registro y launcher instalados, modifica únicamente el adaptador Forge y reinicia ACP. No termina trabajos activos. Conserva disponible localmente la credencial del túnel; no la imprimas. `-InstallOnly` deja ACP detenido tras instalar. Para versiones anteriores del bridge utiliza primero la actualización Multi-CLI descrita abajo; la instalación desde cero ya crea las plantillas Full.

**Arranque como administrador:** abre PowerShell local como administrador, con ACP detenido, y añade `-Elevated` al actualizador. En los siguientes arranques:

```powershell
& "$env:LOCALAPPDATA\ACP-CLI-Autonomy-v2\Start-ACP-OneShot.ps1" -CLI forge -Workspace test -Elevated
```

Omite `-Elevated` para el arranque normal. El parámetro comprueba el token real de administrador y que la terminal sea interactiva; un worker activo no puede elevarse en caliente. Eleva el worker Windows/Forge, no el gateway WSL no-root existente. No otorga permisos root arbitrarios al túnel remoto ni cambia las reglas de aprobación del MCP.

**Gateway root local en Linux/WSL (opcional y separado):** revisa e instala el gateway en una ubicación propiedad de root y no escribible por grupo/otros (por defecto `/opt/acp-mcp/ai-control-plane-mcp`), prepara configuración y estado privados e independientes de root y usa una copia de `Start-ACP-Root.sh` propiedad de root. Consulta la [guía de instalación en español](../docs/INSTALL_ES.md) para la configuración exacta. No reutilices estado, credenciales o grants de la instancia normal ni conectes el túnel remoto. Se mantienen las aprobaciones exactas y se prohíbe la confianza persistente de comandos arbitrarios para root. El launcher está orientado a Linux/WSL; macOS no ha sido calificado.

**Calificación:** el candidato pasó 28 pruebas del bridge en Windows; Forge instalado reportó `system/init.permissionMode=bypassPermissions` en inicio y reanudación (mock y OmniRoute real), con creación y edición reales de un archivo aislado. Pasaron las verificaciones sintácticas PowerShell y Bash. En esa etapa histórica aún no se habían validado activación, reinicio ni elevación; Windows elevado tras reinicio ya está cualificado en GO-CORE, root Linux sigue aplazado. GO del candidato no implica GO de producción.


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


### Aceptación verificada del host — 5 de diciembre de 2026

- Regresión Windows nativo y WSL: 27/27 en cada uno; cuatro scripts PowerShell validados sintácticamente. Inicio/reanudación offline con Forge nativo: PASS.
- Bridge Windows 2.3.0-rc1 instalado + gateway WSL 1.1.0-rc3 existente: 46 herramientas combinadas (31 gateway + 15 bridge); server_info, agent_info, list_roots y agent_list_jobs remotos: PASS. Se conservaron raíces, permisos, cola y sesiones.
- Trabajo remoto nuevo Forge: SUCCEEDED, salida 0, nonce exacto en 4,66 s. Reanudación real: FAILED (HTTP 429/400 del proveedor); la auditoría confirmó fallback Forge → Pax sin repetir el trabajo fallido. Después se verificó remotamente la selección en caliente Pax → Forge con worker activo. El proveedor sigue siendo intermitente; antes también devolvió HTTP 402. No se certifica la reanudación real ni producción.
- El primer arranque confundió un heartbeat anterior con un worker vivo. La [corrección del iniciador](https://github.com/Trochez/ai-control-plane/commit/285c5feedf2a9f8159a9919c29285b66ac291474) quedó instalada en el host probado: comprueba el proceso real, normaliza separadores de ruta y exige un heartbeat posterior al vencimiento del anterior. Falta demostrar un apagado/reinicio completo con el iniciador corregido.

### Diagnóstico y reglas de operación

`agent_info.default_adapter` es la selección efectiva persistente; `configured_default` es solo la configuración original de respaldo. `available_adapters` indica presencia de ejecutables, no salud del modelo. Un fallo del proveedor puede seleccionar Pax; vuelve a ejecutar el selector para preferir Forge. Una sesión fallida no se reanuda automáticamente. Tras inspeccionar los posibles efectos, inicia sesión nueva con otra clave de idempotencia. No fuerces `adapter: pax` en directores o automatizaciones si se seleccionó Forge. El worker Windows ejecuta el CLI elegido; las herramientas directas de infraestructura (SSH, lecturas, Git, comandos legacy) siguen siendo independientes del CLI. Modelos, permisos y posibles puentes internos de Forge conservan su configuración nativa.

Si el túnel responde pero `worker_alive=false`, comprueba el proceso real y arranca únicamente el worker faltante desde una consola local (no un segundo túnel):

```powershell
$Base = Join-Path $env:LOCALAPPDATA 'ACP-CLI-Autonomy-v2'
$env:PYTHONUTF8 = '1'
$env:PYTHONIOENCODING = 'utf-8'
& "$Base\Start-ACP-OneShot.ps1" -Workspace test
```

Usa el iniciador corregido. Mantén abierta la consola del worker; no mates procesos Python ajenos ni borres la base de datos/lock de la cola. Cambiar el CLI no elimina bloqueos de recuperación existentes (p. ej. `ai_control_plane`). Inspecciona procesos huérfanos, efectos e historial; luego detén el worker y usa el `ack-recovery` local documentado solo para ese workspace. Un permiso de investigación inactivo no impide los trabajos autónomos ya autorizados; las herramientas tipadas mantienen sus propios permisos. La confianza en comandos arbitrarios y las concesiones SSH de lectura siguen siendo políticas locales independientes: seleccionar un CLI no las concede ni amplía.

Por defecto se acepta un conteo reconocido (39/42/44/46); con el gateway rc3 probado exige `-ExpectedTools 46`. Con el gateway rc2 de esta rama fuente espera 44 (29+15); 39/42 son variantes parciales anteriores. No reviertas un gateway rc3 ya instalado por actualizar el bridge Windows. Una instalación nueva debe utilizar el gateway compatible de esta rama. La extensión de perfiles SSH se mantiene por separado en `feat/p3r-ssh-read-profiles`; las ramas divergen y esta actualización de documentación no fusiona ni sustituye los gateways.


## Enrutamiento Multi-CLI del host Windows (2.3.0-rc1)

El bridge recuerda el CLI seleccionado en su SQLite privado existente. En un arranque en frío detecta Forge, Pax y Codex nativos compatibles; otros CLI headless pueden registrarse mediante plantillas locales validadas. Detectar un ejecutable no prueba el acceso al proveedor. Registrar nuevos ejecutables requiere detener worker y gateway stdio. Cambiar entre adaptadores ya registrados se realiza de forma atómica sin reiniciar, únicamente cuando no existen trabajos en cola o en ejecución. El cliente MCP remoto no puede cambiar la selección local.

### Actualizar una instalación existente sin modificar WSL

Ejecuta en PowerShell interactivo local, desde el código fuente de esta versión y con la clave de túnel disponible mediante la configuración existente. Verifica que no hay trabajos activos. El OneShot detiene únicamente el túnel ACP identificado y el worker inactivo, respalda el bridge Windows, ejecuta regresiones, registra Forge, lo selecciona y arranca worker y túnel. Rechaza túneles desconocidos y sesiones stdio que sigan abiertas. No actualiza el gateway WSL, reinicia el recolector, altera permisos SSH ni instala CLI o proveedores.

```powershell
Set-Location 'D:\works\ai-control-plane\.acp-research-source\ai-control-plane-mcp\cli-autonomy'
.\Update-ACP-MultiCLI-OneShot.ps1 -CLI forge -ForgePath 'D:\aiclis\forge\forge.exe' -Workspace test -BackupDir 'D:\ACP-Research-Backups'
```

En otro PC sustituye las rutas por las reales. Si Forge está en PATH, omite `-ForgePath`. El respaldo es opcional y por defecto se guarda en el directorio instalado. Si el instalador detecta trabajos activos u otra sesión stdio, resuelve esa condición localmente; no finalices procesos ajenos. Si falla el arranque después de actualizar, revisa el error y el respaldo indicado. No se presupone éxito remoto.

### Inicio habitual y cambio en caliente

```powershell
$Start = Join-Path $env:LOCALAPPDATA 'ACP-CLI-Autonomy-v2\Start-ACP-OneShot.ps1'
& $Start -Workspace test                       # recordar ultimo CLI
& $Start -ChooseCLI -Workspace test            # menu; Enter conserva seleccion
& $Start -CLI forge -SelectOnly                 # cambio en caliente
& $Start -CLI pax -SelectOnly                   # volver a Pax sin reiniciar
& $Start -ChooseCLI -SelectOnly                 # menu con MCP activo
```

En una instalación nueva utiliza el instalador documentado con `-DefaultAdapter forge` y opcionalmente `-ForgePath`. Se preservan las plantillas locales de Pax y Codex. No se escanean programas arbitrarios ni se infiere su sintaxis: registra otros CLI nativos headless mediante plantillas de argumentos start/resume y modos de sesión soportados en la configuración local del bridge. Detén worker y gateway stdio antes de editar dicha configuración; reinicia y valida el adaptador. No incluyas credenciales en las plantillas. Forge conserva su configuración nativa de modelos y permisos, sin imponer modelos ni bypass desde MCP. Su mesh puede usar proveedores o puentes CLI internos según sus propios ajustes.

Envía trabajos nuevos con `agent_submit(workspace, prompt, idempotency_key)` sin forzar el adaptador. Las sesiones anteriores conservan su CLI original: selecciónalo antes de reanudarlas. `agent_info` reporta CLI activo, registrados/disponibles y auditoría de selección/fallback. Si falta un ejecutable o falla la creación del proceso antes de arrancar, puede reintentarse automáticamente con otro CLI registrado, creando sesión nativa nueva cuando proceda. Si un proceso ya comenzó, registra el fallo y cambia el CLI para trabajos posteriores; nunca repite ciegamente una operación ya iniciada. Los trabajos en cola conservan su adaptador salvo fallback previo al arranque. Las interrupciones mantienen el gate de recuperación existente.

### Aceptación y reversión

Desde el código fuente ejecuta `python -m unittest -v test_bridge test_research_policy test_multicli`. Usa `python accept_multicli.py --forge-path <ejecutable-real>` para una prueba offline nativa de inicio/reanudación aislada; añade `--live` para probar inferencia con el proveedor (puede consumir cuota). Tras reiniciar consulta `agent_info`, envía una instrucción única de solo lectura al workspace `test`, consulta `agent_status` / `agent_result` y verifica adaptador y finalización. Revisa el respaldo guardado antes de revertir. El nombre de perfil de túnel `pax-nvidia` identifica el transporte, no el CLI de ejecución. Los permisos existentes y workspaces de producción se mantienen.

Consulta la aceptación fechada del host instalado; los fallos iniciales del proveedor se conservan como evidencia.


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

## Experimental research grants 2.1.0-rc1 / Permisos de investigación experimentales

The feature branch implements local-only persistent, bounded (1–720 h), revocable workspace-specific grants for five new RPC methods: `research_grants` (status), `research_read` (UTF-8 file, 1 MiB limit), `research_write` (SHA256 compare-and-swap or CREATE, 1 MiB limit), `research_binance_spec` (static Binance Data Vision HTTPS URL validation **without downloading**), and `research_process_self` (bridge PID only). Permission state lives in `state_dir/research-policies/<workspace>.json` outside workspaces; the client cannot grant itself permission. Default is deny and expiration/revocation is checked on each call. Forbidden path components include .git, .env, .ssh, .aws and credentials.

**Security boundary:** No OS sandbox has been qualified here. Arbitrary Pax subprocesses still run with worker OS privileges and therefore the new research grants **must not be interpreted as limitations on Pax execution**. `train-offline` and `python-test` are recognized policy names but their executor fails closed; the download method only validates URL intent and cannot fetch any bytes. Legacy approvals remain unchanged. OS-specific sandboxing (distinct unprivileged account, access control to grant store and other roots, process isolation, network egress blocking with single-host exception for historical downloader, redirect rejection, and resource quotas) is mandatory before enabling actual execution or downloads. Avoid production secrets, live exchange API credentials, trading operations and administrative capabilities in the worker account.

**Actualización:** run `Update-ACP-Research.ps1` from this directory on an installed Windows bridge, with the worker stopped; it runs `test_bridge`, `test_research_policy` and compilation before updating, saves backup, retains config, credentials, provider and tunnel settings, and does not restart any service automatically. Activate/revoke a workspace with the interactive local `bridge.py --config ... grant-research --workspace alias --operations read write --hours 24` / `revoke-research --workspace alias` commands. Never put grant activation behind an MCP tool. After restart perform full live acceptance; unit tests are not evidence of end-to-end operation.

**Acceptance blockers:** real restricted Python execution, real restricted Binance download, policy isolation against same-user Pax, local Windows restart persistence and live MCP/Pax Bot_trading acceptance all remain unverified/unimplemented. Do not claim zero manual approvals for legacy commands.


Candidate extension of the original ACP MCP. The MCP client and the CLI executor are independent. Any stdio MCP client may connect; the worker uses local command templates, not a hardcoded model or provider. The original 24 tools and all their approval checks are forwarded unchanged. Six additional tools use a separate, explicitly enabled local workspace policy: agent_info, agent_submit, agent_status, agent_result, agent_list_jobs, agent_cancel_queued. A one-time local activation is required. No remote call can change the policy or auto-approve a legacy command.

## Windows installation / Instalación Windows

Run from this directory in PowerShell with the existing Windows user, not as Administrator. Read and review the source and policy first. Start with an isolated workspace under LOCALAPPDATA, not the production repository. Install with:

    $Workspace = Join-Path $env:LOCALAPPDATA 'ACP-CLI-Test'
    New-Item -ItemType Directory -Force -Path $Workspace
    .\install.ps1 -Workspace $Workspace -DefaultAdapter pax -EnableAutonomousAgents

The install checks the legacy WSL MCP and runs unit tests plus stdio tool discovery. It copies the bridge outside the exposed workspaces. It does not change the active tunnel. Start the worker in its own terminal:

    & "$env:LOCALAPPDATA\ACP-CLI-Autonomy-v2\start-worker.ps1"

Stop only the existing tunnel client with Ctrl+C in its original terminal, then run:

    & "$env:LOCALAPPDATA\ACP-CLI-Autonomy-v2\start-tunnel.ps1"

Refresh the existing ChatGPT plugin tools. Expect 35 tools (24 base + 6 agent + 5 research). Rollback: stop the new worker/tunnel and run the original tunnel-client run --profile pax-nvidia. No original profile is overwritten.

## Adapter and client configuration / Configuración

The local config.json under LOCALAPPDATA/ACP-CLI-Autonomy-v2 contains default_adapter, adapters, workspaces and legacy_argv. The worker consumes a named adapter with start/resume argument arrays. The only placeholders are whole arguments {prompt} and {session}; no shell is used. The CLI's existing configuration determines the model. Do not include provider keys in this file. Other CLIs can use session_mode=none (stateless) or assigned (caller-supplied native session identifier). jsonl supports Codex thread.started / item.completed / turn.completed events. Codex native executable detection is conditional; npm .cmd shims are not accepted. Use an absolute node executable and its fixed Codex JS entrypoint if necessary. Codex resume syntax and event schema must pass a live acceptance check; this is not a claim that Codex is installed on the target PC. Preserve CLI-native permission/sandbox settings. No global bypass flags are added. For Codex CLI as an MCP client, register the same Python bridge command with its absolute config path via codex mcp add (consult local codex mcp add --help). Pax can use the same stdio command/args in mcp.json. Avoid having a worker delegate to itself recursively.

## API

agent_submit(workspace, prompt, idempotency_key, session_id?, adapter?) returns id and session. A repeated identical key returns the same job; conflicting keys fail. agent_status(job_id), agent_result(job_id), agent_list_jobs(limit), agent_cancel_queued(job_id), agent_info(). Poll within the requesting client when available; no autonomous continuation of a ChatGPT conversation is promised. Only one job per workspace at a time; distinct workspaces can run concurrently. Sessions bind to their workspace and adapter; a failed or interrupted session is not resumed automatically. Interrupted/time-out jobs block their workspace until the local operator inspects orphan processes/effects and runs ack-recovery with the worker stopped. State from the v1 prototype is not migrated.

## Security / Seguridad

A workspace path is not an operating-system sandbox. The local agent can use its enabled tools with the worker account's privileges; use least privilege and a real CLI sandbox or separate account where appropriate. Do not grant unrestricted administrative execution. Legacy run_command, SSH, deletion, Docker and plan execution retain exact local approval. Do not enable roots containing this code, config or queue. Keep tunnel credentials in the tunnel process environment; CONTROL_PLANE_* is removed from worker child processes. Output redaction is best-effort, not a secret boundary. No automatic retries of interrupted work. Review state retention and access permissions on the local machine. Initial target uses only an isolated test workspace; production workspaces require explicit local configuration.

## Qualification

python -m unittest -v test_bridge exercises queue, real local mock subprocess, adapter rendering, synthetic Codex JSONL, session mapping, recovery and discovery composition. No live model or Windows claims are made by these tests. Live acceptance: agent_info reports worker alive; submit a unique nonce, poll terminal status, resume the same session without resending nonce, verify idempotency, then repeat for Codex if configured. Test both MCP clients independently. A successful discovery is not evidence of inference or actual session continuity.
