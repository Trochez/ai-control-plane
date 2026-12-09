# AI Control Plane — MCP Bridge y agentes CLI autónomos

## Versión Windows cualificada vigente — 2.4.8-rc1 (GO-CORE)

**GO-CORE: PASS (8/8), 8 de diciembre de 2026.** Proxy/worker Windows instalados, esquema 8, monitor V7 y combinación rc3 de 49 herramientas superaron la aceptación real tras reiniciar. Forge preferido localmente, Pax disponible según selección local. Windows 161/161, CI Windows/Linux 6/6, 24 hashes de runtime coincidentes, 100 trabajos previos y 96 sesiones conservados. Código cualificado c3d4e12fad10f6a00a3f26d7a73f572c1c600b51 en feat/adaptive-scheduler-v3 (PR #5); GO operativo, no versión pública estable.

**Empieza aquí:** [Instalación y operación vigentes (español)](ai-control-plane-mcp/docs/WINDOWS_GO_ES.md) · [Current installation and operation (English)](ai-control-plane-mcp/docs/WINDOWS_GO_EN.md) · [Evidencia GO](GO-CORE-ACCEPTANCE.md).

En el PC ya cualificado, si ACP no está activo, usa PowerShell local interactivo como administrador:

```powershell
& "$env:LOCALAPPDATA\ACP-CLI-Autonomy-v2\Start-ACP-OneShot.ps1" -ExpectedTools 49 -Elevated
```

Monitor de cualquier instalación vigente:

```powershell
python "$env:LOCALAPPDATA\ACP-CLI-Autonomy-v2\monitor_adaptive.py" --all --details --interval 1
```

No es necesario reinstalar. Incluye admisión adaptativa, grafos explícitos de dependencias, diagnóstico watchdog acotado, parada controlada, estado durable, planes de progreso opt-in, telemetría GPU conservadora e informes ETA de solo lectura. Porcentaje/ETA desconocido = N/D. Se aplazan recuperación automática arbitraria, aislamiento online del mismo workspace, afinidad GPU estricta, ETA prospectivo calibrado, cualificación macOS/root y versión pública estable. No uses los actualizadores ni conteos históricos de abajo para v248.

## Referencia histórica — versiones Windows anteriores y gateway base

> Las recetas Windows, ramas, conteos y resultados antiguos se conservan únicamente como referencia histórica. Para v248 usa la guía vigente anterior. Los ejemplos compatibles del gateway base y credenciales siguen siendo útiles; no ejecutes actualizadores antiguos ni ejemplos root como parte de GO-CORE.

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

**Gateway root local en Linux/WSL (opcional y separado):** revisa e instala el gateway en una ubicación propiedad de root y no escribible por grupo/otros (por defecto `/opt/acp-mcp/ai-control-plane-mcp`), prepara configuración y estado privados e independientes de root y usa una copia de `Start-ACP-Root.sh` propiedad de root. Consulta la [guía de instalación en español](ai-control-plane-mcp/docs/INSTALL_ES.md) para la configuración exacta. No reutilices estado, credenciales o grants de la instancia normal ni conectes el túnel remoto. Se mantienen las aprobaciones exactas y se prohíbe la confianza persistente de comandos arbitrarios para root. El launcher está orientado a Linux/WSL; macOS no ha sido calificado.

**Calificación:** el candidato pasó 28 pruebas del bridge en Windows; Forge instalado reportó `system/init.permissionMode=bypassPermissions` en inicio y reanudación (mock y OmniRoute real), con creación y edición reales de un archivo aislado. Pasaron las verificaciones sintácticas PowerShell y Bash. En esa etapa histórica aún no se habían validado activación, reinicio ni elevación; Windows elevado tras reinicio ya está cualificado en GO-CORE, root Linux sigue aplazado. GO del candidato no implica GO de producción.


[English](README.md) · [Guía completa de instalación](ai-control-plane-mcp/docs/INSTALL_ES.md) · [Referencia del bridge](ai-control-plane-mcp/cli-autonomy/README.md)

**Versión Windows histórica:** 2.3.0-rc1 en la rama `feat/multi-cli-router-v23`. La sección Multi-CLI prevalece sobre los procedimientos de actualización Windows anteriores. La guía específica incluye cómo obtener el código limpio en cualquier PC.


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


## Confianza opcional en comandos locales sin aislamiento (gateway 1.1.0-rc2)

**Peligro: no es un sandbox.** Desactivado por defecto. El operador local puede autorizar cualquier argv de `run_command` para las raíces seleccionadas durante un máximo de 30 días. La raíz limita el directorio inicial, no los archivos, credenciales, red o procesos alcanzables con los permisos del usuario del gateway. Las aprobaciones separadas no son una frontera de seguridad en este modo. No activar si la cuenta tiene credenciales de producción o trading. Revocar bloquea ejecuciones futuras, no detiene procesos independientes existentes. Las solicitudes pendientes anteriores no se autorizan retroactivamente.

Tras la actualización coordinada completa y CI aprobada, ejecuta interactivamente (una sola confirmación para las raíces listadas):

```powershell
wsl -d Ubuntu -u acpmcp --exec /opt/acp-mcp/ai-control-plane-mcp/bin/acp-mcp admin trust-commands --root ai_control_plane p3r_research --minutes 43200
```

Escribe `TRUST_ARBITRARY_COMMANDS` solo después de aceptar los riesgos. Consulta/revoca localmente:

```powershell
wsl -d Ubuntu -u acpmcp --exec /opt/acp-mcp/ai-control-plane-mcp/bin/acp-mcp admin command-trust-status
wsl -d Ubuntu -u acpmcp --exec /opt/acp-mcp/ai-control-plane-mcp/bin/acp-mcp admin revoke-command-trust
```

Director: prioriza las operaciones tipadas `research_wsl_*`. Cuando `request_action` devuelva `state=APPROVED` y `authorization=persistent_local_command_trust`, llama a `execute_action` con el mismo ID y argumentos exactos; no pidas `admin approve`. Si devuelve `PENDING`, detente o usa la alternativa tipada; nunca infieras autoridad. La caducidad, revocación y ruta de la raíz se verifican nuevamente al consumir la solicitud. Los demás tipos explícitos de acción mantienen su flujo de aprobación individual. Esto no equivale a ejecución durable aislada ni cualifica el sandbox.

## Flujo histórico OneShot (2.2.0-rc1 — no usar para actualizar Multi-CLI)

Para la instalación Windows existente, utiliza un checkout revisado en el disco elegido. Por ejemplo, después de finalizar los trabajos activos y detener el worker y túnel ACP:

```powershell
$Repo = 'D:\works\ai-control-plane\.acp-research-source'
git -C $Repo pull --ff-only origin feat/workspace-research-policy-v2
if ($LASTEXITCODE -ne 0) { throw 'Git update failed' }
& "$Repo\ai-control-plane-mcp\cli-autonomy\Update-ACP-22-OneShot.ps1" -BackupDir 'D:\ACP-Research-Backups' -TempDir 'D:\ACP-Temp'
```

Si WSL ya se actualizó correctamente y solo falló Windows, añade `-ResumeWindowsOnly` al mismo comando. Las pruebas Windows se ejecutan antes de modificar WSL y el actualizador Windows restaura sus archivos si falla el descubrimiento esperado de 44 herramientas. Usa un directorio de respaldo privado fuera de las raíces expuestas. No se migra el runtime existente, VHD de WSL ni perfil del túnel.

El instalador despliega el iniciador junto al runtime, tanto en una instalación nueva como en una actualización. Después de actualizar, inicia con:

```powershell
& "$env:LOCALAPPDATA\ACP-CLI-Autonomy-v2\Start-ACP-OneShot.ps1" -Workspace p3r_research -TempDir 'D:\ACP-Temp' -RequireResearchGrant
```

`-RequireResearchGrant` comprueba la concesión Windows existente del workspace seleccionado; omítelo para arranque legacy de lectura. No concede permisos ni verifica la autorización del sandbox WSL. El flujo histórico rc2 exige 44 herramientas. Multi-CLI 2.3 reconoce conteos compatibles; exige 46 explícitamente para el gateway rc3 probado. El instalador Windows nuevo también admite `-TempDir`. `LOCAL_READY=PASS` no demuestra conexión remota ni cualificación del sandbox. Consulta los pasos de cualificación local. La política rechaza rutas Windows enraizadas, relativas a unidad, UNC y dispositivos reservados; CI nativa Windows se suma a CI Linux.

## Candidata coordinada 2.2.0-rc1 — cualificación local obligatoria

**No es una versión estable.** Las instrucciones 2.1.0 de abajo son históricas. Finaliza los trabajos activos y detén el worker y su túnel ACP (mantén OmniRoute). Utiliza un checkout revisado de la rama, PowerShell normal y el gateway Ubuntu/acpmcp existente.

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

Esto conserva el checkout de actualización y el nuevo respaldo Windows en D:, sin cambiar la rama del repositorio de trabajo existente. `.gitattributes` fuerza LF en Bash y el actualizador normaliza CRLF existentes. El runtime Windows instalado, perfil del túnel y distribución WSL conservan sus ubicaciones; esto no migra el runtime ni el VHD. Mantén privado el directorio de respaldos y fuera de las raíces MCP. Tras una actualización exitosa, elimina el antiguo checkout `%LOCALAPPDATA%\ACP-Research-Source` únicamente si no tiene cambios locales ni commits sin publicar. No elimines el runtime activo, configuración, estado o perfil del túnel.

El actualizador prueba ambas capas y conserva configuración y estado. Cada capa respalda sus archivos; el rollback entre capas no es atómico. Exige `COORDINATED_UPGRADE=PASS` y 44 herramientas descubiertas. Instala localmente los requisitos de sandbox como root de WSL si faltan; no reduzcas la seguridad del kernel para forzar un PASS:

```powershell
wsl -d Ubuntu -u root -- apt-get update
wsl -d Ubuntu -u root -- apt-get install -y bubblewrap debootstrap
wsl -d Ubuntu -u root -- debootstrap --variant=minbase --include=python3 noble /opt/acp-offline-rootfs https://archive.ubuntu.com/ubuntu/
```

El último comando presupone una ruta nueva/vacía y Ubuntu amd64; reutiliza una rootfs revisada si ya existe, sin sobrescribirla. La cualificación local como acpmcp crea una fixture sintética acotada bajo la raíz existente `p3r_research`:

```powershell
wsl -d Ubuntu -u acpmcp --cd /opt/acp-mcp/ai-control-plane-mcp --exec /opt/acp-mcp/ai-control-plane-mcp/.venv/bin/python -m acp_mcp.research_qualify --root p3r_research --rootfs /opt/acp-offline-rootfs
wsl -d Ubuntu -u acpmcp --exec /opt/acp-mcp/ai-control-plane-mcp/bin/acp-mcp admin grant research-run --root p3r_research --minutes 43200
wsl -d Ubuntu -u acpmcp --exec /opt/acp-mcp/ai-control-plane-mcp/bin/acp-mcp admin grant research-download --root p3r_research --minutes 43200
& "$env:LOCALAPPDATA\ACP-CLI-Autonomy-v2\Start-ACP-OneShot.ps1" -Workspace p3r_research
```

Tras cualificar y conceder los permisos locales, ejecuta la aceptación sintética real antes del reinicio y nuevamente después (la segunda ejecución verifica el archivo ya existente en vez de descargarlo de nuevo):

```powershell
wsl -d Ubuntu -u acpmcp --cd /opt/acp-mcp/ai-control-plane-mcp --exec /opt/acp-mcp/ai-control-plane-mcp/.venv/bin/python -m acp_mcp.research_acceptance --root p3r_research --live-download
```

Exige `LOCAL_FIXTURE_ACCEPTANCE=PASS`, diez rondas aprobadas y cero solicitudes legacy nuevas. Es una prueba de protocolo local, no una prueba remota ChatGPT/Pax.

Ejecuta la cualificación desde terminal interactiva; el módulo puede requerir cambiar primero el directorio de trabajo al gateway instalado (ver PYTHONPATH del wrapper). Escribe AUTHORIZE localmente cuando se solicite. Si falla la cualificación, detente: no debilites el sandbox. Comprueba `research_wsl_offline_run` con perfiles `acp-isolation-fixture` y `acp-training-fixture`. Las descargas requieren SHA256 publicado y quedan en estado privado; no hay trading real ni extracción automática. Para monitorizar rutas fuera de las raíces WSL configuradas, añade únicamente el directorio específico a [roots] del TOML local, nunca el home completo. Prioriza herramientas tipadas frente a aprobaciones legacy. La ejecución larga durable, exportación de modelos grandes, reinicio integrado y aceptación de carga real todavía no están cualificados; la fixture no certifica producción.

## Permisos persistentes de investigación — rama experimental 2.1.0-rc1

La implementación está en [feat/workspace-research-policy-v2](https://github.com/Trochez/ai-control-plane/tree/feat/workspace-research-policy-v2) y **no está certificada para producción**. Agrega permisos locales persistentes, revocables y con vencimiento por workspace, además de cinco herramientas MCP: `research_grants`, `research_read`, `research_write`, `research_binance_spec` y `research_process_self`. Las aprobaciones legacy siguen intactas. La ejecución de Python, el entrenamiento y las descargas reales quedan **bloqueadas** hasta incorporar aislamiento del sistema operativo y controles de red comprobados. Un directorio autorizado no constituye un sandbox.

Actualización oneshot desde un checkout revisado de esta rama, en PowerShell **sin privilegios de administrador**, después de detener explícitamente el bridge y el worker ACP:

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

El actualizador ejecuta pruebas, respalda archivos previos y `config.json`, y no sobrescribe Pax, OmniRoute, claves, modelo, aliases, ni perfil del túnel. Reinicia los componentes ACP con tu método habitual y verifica `agent_info` y `research_grants`.

El directorio fuente se clona automáticamente si no existe; no se presupone un checkout en `$HOME/src/acp-source`. Antes de actualizar, detén únicamente el worker y túnel/bridge ACP tras confirmar que no hay trabajos activos. Mantén el proveedor en ejecución. Si la actualización termina correctamente, inicia la instalación existente con:

```powershell
& "$env:LOCALAPPDATA\ACP-CLI-Autonomy-v2\Start-ACP-OneShot.ps1" -Workspace bot_trading
```

**Verificado el 4 de diciembre de 2026:** el operador informó `UTF8=PASS`, Pax 0.77.0, `WORKER=PASS`, `TUNNEL_PROCESS=PASS` y `LOCAL_READY=PASS`; las llamadas MCP remotas `server_info`, `agent_info`, `list_roots` y `agent_list_jobs` se comprobaron independientemente con éxito. El bridge 2.1.0-rc1 informó worker activo, Pax por defecto, ningún workspace bloqueado y todos los permisos de investigación inactivos. El gateway base conserva versión 1.0.0 y 24 herramientas; el bridge agrega 11 (35 esperadas). Se omitió TCP del proveedor; en esta comprobación no se verificó independientemente el descubrimiento remoto de las cinco herramientas nuevas, inferencia Pax con sesión nueva ni aislamiento real. El arranque no activa permisos automáticamente. `TUNNEL_PROCESS=PASS` por sí solo no demuestra conectividad remota; las RPC remotas exitosas sí.

La activación y revocación se ejecutan **solo localmente**, una vez por alcance/duración:

```powershell
$Base = Join-Path $env:LOCALAPPDATA 'ACP-CLI-Autonomy-v2'
python "$Base\bridge.py" --config "$Base\config.json" grant-research --workspace bot_trading --operations read write binance-history process-own --hours 24
# Escribe AUTHORIZE_RESEARCH en la consola local.
python "$Base\bridge.py" --config "$Base\config.json" revoke-research --workspace bot_trading
# Escribe REVOKE_RESEARCH en la consola local.
```

Solo pueden utilizarse aliases existentes en `config.json`. La revocación afecta la siguiente operación de investigación. **No** autoriza comandos legacy, terminal libre de Pax, administración ni transacciones financieras. Consulta [limitaciones y criterios de aceptación](ai-control-plane-mcp/cli-autonomy/README.md).


[English](README.md) · [Base installation EN](ai-control-plane-mcp/docs/INSTALL_EN.md) · [Instalación base ES](ai-control-plane-mcp/docs/INSTALL_ES.md) · [Security](ai-control-plane-mcp/SECURITY.md) · [Validation](ai-control-plane-mcp/docs/VALIDATION.md) · [Bridge source and tests](ai-control-plane-mcp/cli-autonomy/) · [OneShot launcher](ai-control-plane-mcp/cli-autonomy/Start-ACP-OneShot.ps1)


## 0. Alcance, arquitectura y evidencia

ChatGPT o cualquier cliente MCP compatible → Secure MCP Tunnel privado (opcional para clientes locales) → Bridge v2 Python en Windows → gateway MCP original en WSL (24 herramientas) y worker autónomo persistente (seis herramientas) → CLI configurado → modelo/proveedor → proyecto autorizado. Cliente, ejecutor y modelo son independientes. La ruta comprobada es Windows 10/11 con Ubuntu WSL2, Pax nativo de Windows y proveedor de modelo local o remoto. El gateway base admite Linux/Ubuntu y WSL2; consulta las guías base para STDIO en Linux. Esta guía no certifica instalación nativa del Bridge autónomo en macOS/Linux ni otros ejecutores. Codex es opcional. No se requiere puerto público entrante, AI Loop, Temporal ni modelo NVIDIA concreto. La integración ChatGPT depende de plan, organización, workspace y permisos de túneles; STDIO local no requiere clave de túnel OpenAI.

El paquete base 1.0.1 informa versión runtime 1.0.0. Autonomía 2.0.0-rc1 fue la candidata anterior publicada originalmente en [47130090](https://github.com/Trochez/ai-control-plane/commit/47130090c72a9186e1178488162388c6c6124fdf). Una ejecución real de solo lectura Windows/WSL/Pax del 2 de diciembre de 2026 terminó con código 0, sesión nueva y Unicode tras activar UTF-8. No equivale a probar el nuevo OneShot en un PC limpio, certificar seguridad de producción o validar todos los proveedores. Las raíces y workspaces no son un sandbox del SO: utiliza privilegios mínimos y aísla el ejecutor de archivos sensibles, credenciales productivas y trading real. Nunca subas claves, config privada, estado ni autorizaciones a Git.

## 1. Prerrequisitos en Windows desde cero (una vez)

**Elige el ejecutor antes de instalar.** Pax es un ejemplo opcional, no un requisito. Si prefieres Forge, instala su ejecutable nativo verificado, configura el proveedor dentro de Forge y valida `forge --version`, `forge run --help` y un prompt nativo inocuo. Omite la instalación/configuración de Pax salvo que lo quieras como respaldo. En la sección 3 sustituye `-DefaultAdapter pax` por `-DefaultAdapter forge` (y añade `-ForgePath 'C:\ruta\real\forge.exe'` si no está en PATH). Codex también es opcional; otros CLI headless requieren una plantilla local validada. No instales la utilidad Unix de archivos llamada pax como agente de código.


Usa una cuenta Windows normal; eleva solo para instalar prerrequisitos del sistema. Instala Ubuntu WSL2 con Python 3.11+ (Ubuntu 24.04 es adecuado), Git, Python 3.12 y uv. Omite cada instalación si ya existe. El instalador actual usa literalmente Ubuntu, acpmcp y la ruta indicadas; si tu distribución se llama distinto, instala Ubuntu con ese nombre o revisa y adapta el instalador y legacy_argv. No desactives políticas corporativas ni controles de aplicaciones para ejecutar un binario.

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


Abre PowerShell normal nuevo para actualizar PATH. Clona fuera de los proyectos que vas a exponer. Instala el CLI de programación Pax para Windows (no el archivador Unix pax). Consulta [Pax](https://pydantic.dev/docs/ai/pax/) e [instalación uv](https://docs.astral.sh/uv/getting-started/installation/).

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


Abre otra terminal si hace falta. Ejecuta pax y configura el proveedor/modelo según las opciones de tu versión; introduce credenciales localmente y prueba un prompt de texto sencillo. Usa el modelo predeterminado del CLI, sin imponer NVIDIA. Para Omniroute, instala/inicia tu propia instancia siguiendo su documentación y configura el endpoint compatible con OpenAI y la clave del proveedor en Pax; http://localhost:20128/v1 es solo un ejemplo. No confundas esa clave con la de runtime del túnel. El Bridge requiere pax.exe con --session-id, --resume y -p. Configura y verifica UTF-8:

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


## 2. Crear repositorio aislado de prueba e instalar el MCP base en WSL

Crea una carpeta real, nunca un placeholder. Conserva la ruta WSL que imprime wslpath. El ejemplo solo escribe en el repositorio de prueba inicial.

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


Abre Ubuntu con wsl -d Ubuntu. El instalador espera el ejecutable base en /opt/acp-mcp/ai-control-plane-mcp/bin/acp-mcp. Si ya tienes instalación, no clones encima ni la reinstales; revisa su configuración. El gateway usa únicamente la biblioteca estándar de Python.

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


En nano sustituye la tabla [roots] existente por el alias test con la ruta real de wslpath, no el ejemplo literal. Conserva los valores server/policy, sin HTTP público, protecciones de secretos e integraciones opcionales desactivadas salvo necesidad explícita. Guarda con Ctrl+O, Enter, Ctrl+X. El usuario del servicio debe poder leer la carpeta Windows conforme a sus ACL/WSL; nunca uses chmod 777 ni ejecutes MCP como root.

```toml
[roots]
test = "/mnt/c/Users/YOUR_WINDOWS_USER/AppData/Local/ACP-CLI-Test"
```


Ejecuta lo siguiente como acpmcp. Si Git indica dubious ownership, verifica dueño y confianza y, solo para ese checkout, ejecuta git config --global --add safe.directory /ruta/absoluta/real como acpmcp; nunca *. Comprueba exit_code de git_status, no solo éxito RPC. Espera 29 herramientas del gateway de esta rama (31 con rc3) y la raíz test.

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


## 3. Instalar Bridge v2 y validar descubrimiento MCP local (una vez)

Lee las [notas de seguridad y adaptadores](ai-control-plane-mcp/cli-autonomy/README.md) antes de activar trabajos autónomos. Regresa a PowerShell normal. El instalador valida flags nativos del CLI, ejecuta selfcheck base y pruebas unitarias de autonomía, crea estado/config aislados fuera del proyecto y prueba STDIO combinado. El operador local activa explícitamente la política. No ejecutes el instalador sobre una configuración existente para reemplazarla.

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


Esperado en esta rama: INSTALL_PASS, MCP_DISCOVERY_PASS: 44 con rc2 (46 con un gateway rc3 existente) y doctor con 2.3.0-rc1, adaptador seleccionado y workspace test. worker_alive puede ser false hasta iniciar el worker. Las seis herramientas adicionales son agent_info, agent_submit, agent_status, agent_result, agent_list_jobs y agent_cancel_queued. Descubrimiento no equivale a inferencia real.

## 4. Configurar OpenAI Secure MCP Tunnel (una vez; omitir si solo STDIO local)

Consulta [guía oficial Secure MCP Tunnel](https://developers.openai.com/api/docs/guides/secure-mcp-tunnels) y [conexión de plugins ChatGPT](https://developers.openai.com/plugins/deploy/connect-chatgpt). En [túneles de Platform](https://platform.openai.com/settings/organization/tunnels), selecciona la organización correcta, crea o reutiliza un túnel y asócialo con el workspace ChatGPT deseado. Para crear túneles se necesita Tunnels Read + Manage; la clave runtime y el operador del plugin necesitan Read + Use. Crea u obtén una clave runtime restringida en [API keys](https://platform.openai.com/settings/organization/api-keys), no una admin key. Conserva el ID localmente. Depende de permisos de cuenta/organización/workspace; si no está disponible el plugin personalizado, utiliza STDIO local, sin evadir restricciones de la plataforma.

Descarga la versión Windows para tu arquitectura desde [releases oficiales](https://github.com/openai/tunnel-client/releases/latest) o Platform. Comprueba el checksum publicado (Get-FileHash -Algorithm SHA256 sobre el archivo descargado), extrae y copia tunnel-client.exe al directorio siguiente. No utilices binarios de terceros no confiables.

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


Carga la clave sin mostrarla. Persistirla en el entorno de usuario Windows es opcional y no está cifrado; utiliza un almacén seguro local cuando sea posible. Si solo la conservas para la sesión, ejecuta OneShot desde esta misma terminal. No compartas la clave por chat ni la pongas en YAML, argumentos o logs.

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


Crea el perfil para el comando **Bridge v2 serve**, no para el MCP base WSL. El nombre histórico pax-nvidia es fijo en start-tunnel.ps1; no selecciona modelo. Si existe el perfil, detén solo el túnel anterior identificado, respalda YAML fuera de raíces expuestas y revísalo localmente sin revelar secretos. Regenera el perfil o actualiza el comando MCP al Bridge exacto según la configuración soportada por tunnel-client. Conserva el ID y referencia de entorno de la clave; no sobreescribas un perfil funcional a ciegas.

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


Esperado: doctor pass (Codex SKIP es aceptable). Comprueba que el perfil use bridge.py de Windows con --config y serve, y que la clave control-plane se referencie por entorno. El lanzador v2 también establece MCP_COMMAND. No sustituyas el lanzador por el comando genérico de un perfil antiguo que apunte solo al MCP base.

## 5. Arranque diario OneShot (un comando después de configurar)

Inicia el proveedor si es local, por ejemplo Omniroute. Este repositorio no instala ni arranca dicho proveedor. Usa PowerShell normal desde cualquier ruta. El primer comando utiliza el workspace test inicial; el segundo ilustra un proyecto registrado previamente y comprobación TCP opcional. Escoge uno.

**Comando diario recomendado (Windows 10/11 + WSL2, tras completar la instalación y configuración):**

```powershell
# Proyecto de prueba, con cualquier proveedor configurado en el CLI:
$env:PYTHONUTF8 = '1'; $env:PYTHONIOENCODING = 'utf-8'; & "$env:LOCALAPPDATA\ACP-CLI-Autonomy-v2\Start-ACP-OneShot.ps1" -Workspace test
# Ejemplo: proyecto registrado bot_trading y Omniroute local en el puerto 20128:
$env:PYTHONUTF8 = '1'; $env:PYTHONIOENCODING = 'utf-8'; & "$env:LOCALAPPDATA\ACP-CLI-Autonomy-v2\Start-ACP-OneShot.ps1" -Workspace bot_trading -ProviderPort 20128
```

En cualquier PC Windows compatible, sustituye `bot_trading` por el alias registrado durante la instalación; usa el puerto real del proveedor local u omite `-ProviderPort` para otros proveedores. No requiere abrir Pax manualmente ni fijar un modelo. Comprueba que la clave del túnel esté cargada y el ejecutable tunnel-client esté en PATH. La ejecución mediante `agent_submit` es autónoma si la política local está habilitada; los permisos nativos del CLI siguen aplicándose. No existe un parámetro `-AutoApprove` o `-Yolo` en el launcher y las operaciones legacy conservan su autorización local. No se garantiza aprobación universal ni compatibilidad nativa con macOS/Linux.


El lanzador utiliza los scripts instalados, activa UTF-8 y comprueba rutas, ejecutable del adaptador, presencia de clave, doctor y TCP opcional. Abre consolas independientes para worker y túnel solo cuando no estén activos. Mantenlas abiertas. No detiene procesos existentes; en arranque en frío puede registrar adaptadores y la selección local solo cambia el CLI activo. Verifica proceso y heartbeat, pero no el perfil de un túnel existente ni todo el entorno del worker. LOCAL_READY=PASS solo certifica comprobaciones locales; REMOTE_ACCEPTANCE=PENDING es intencional. Ante fallo revisa la consola correspondiente. Si PowerShell bloquea un script descargado, verifica su origen y sigue la política aprobada de tu organización sin desactivar controles.

Alternativa manual (dos consolas PowerShell normales independientes, solo si el servicio correspondiente no está ejecutándose):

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


Diagnóstico desde una tercera consola:

```powershell
$Base = Join-Path $env:LOCALAPPDATA 'ACP-CLI-Autonomy-v2'
python "$Base\bridge.py" --config "$Base\config.json" doctor
Get-Process tunnel-client -ErrorAction SilentlyContinue | Select-Object Id,StartTime
Get-CimInstance Win32_Process | Where-Object { $_.Name -match '^python(w)?\.exe$' -and $_.CommandLine -like '*ACP-CLI-Autonomy-v2*bridge.py*' -and $_.CommandLine -match '\bworker\b' } | Select-Object ProcessId,Name,CreationDate
```


doctor debe indicar worker_alive=true, workspace y default_adapter esperados y ausencia de bloqueo del proyecto. Un proceso de túnel activo no prueba conexión: revisa doctor/consola y disponibilidad de administración local (/healthz, /readyz o /ui usando la dirección realmente configurada); después valida una llamada remota.

## 6. Conectar ChatGPT y aceptar la infraestructura de extremo a extremo

Mantén ambas consolas abiertas. En un workspace ChatGPT elegible abre Plugins, agrega servidor MCP personalizado, selecciona Tunnel, elige o pega el mismo tunnel ID, configura autenticación requerida, revisa permisos y crea el plugin (p. ej. ai-control-plane). Actívalo en un chat convencional. Actualiza descubrimiento o reconecta después de cambiar el servidor. Se esperan 35 herramientas combinadas en esta rama, aunque server_info informa solo las 24 del gateway base reenviado.

Ejecuta primero server_info, agent_info, list_roots, agent_list_jobs, git_status(root=test) y file_metadata(root=test,path=AGENTS.md). Verifica worker_alive, raíz y workspace autorizados/no bloqueados, ausencia de trabajos incompatibles y exit_code 0 de Git. Si algo falla, no envíes el trabajo. Solicita agent_submit con clave única y **sin session_id** (ejemplo de payload, adapta el prompt si deseas):

```json
{
  "workspace": "test",
  "adapter": "pax",
  "idempotency_key": "unique-operator-generated-key",
  "prompt": "Read AGENTS.md, run git status --short --branch and git rev-parse HEAD, report the SHA256 of AGENTS.md. Do not modify files, access secrets, push, deploy or trade. Return ACP_SELECTED_CLI_END_TO_END_PASS and the Unicode character ✅ only if successful."
}
```


Guarda id (job ID) y session (session ID); compara con sesiones anteriores. Consulta agent_status y agent_result con job_id hasta estado terminal, o retoma la consulta más tarde sin volver a enviar. Exige SUCCEEDED, code 0, marcador solicitado, Unicode y evidencias de rama/SHA. Repite Git y metadatos de AGENTS.md antes/después de forma independiente y compara SHA256 exactamente. Git status base omite archivos sin seguimiento; no detectar cambios no es auditoría completa de archivos. .git está protegido; verifica HEAD localmente con git rev-parse HEAD si necesitas verificar ese SHA independientemente. Si falta evidencia declara PARTIAL/NO_GO. Prueba en el repositorio aislado antes de habilitar proyectos reales.

Pruebas opcionales: reutiliza la misma clave y argumentos exactos para comprobar que devuelve el mismo job; usa otra clave sin session_id para verificar sesión nueva; reutiliza una sesión exitosa solo si estás comprobando explícitamente resume. No hagas escrituras concurrentes en el mismo checkout. Trabajos interrumpidos o con timeout requieren recuperación local, no reintento a ciegas.

## 7. Registrar cualquier proyecto real (una vez por proyecto)

Son dos permisos distintos: [roots] del gateway WSL para inspección independiente y workspaces en config.json Windows para ejecución. Usa el mismo alias y carpeta física. Detén ambos servicios de forma normal únicamente después de comprobar con agent_list_jobs que no existan trabajos activos ni en cola. Revisa el directorio: no puede solaparse con otro workspace ni incluir código/configuración/estado del Bridge o datos sensibles. Este script actualiza solo el mapa Windows con copia y validación; no concede sandbox del SO.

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


Copia la ruta WSL impresa. En Ubuntu ejecuta sudo -iu acpmcp y nano ~/.config/acp-mcp/config.toml; agrega el mismo alias bajo la tabla [roots] existente con esa ruta exacta. Conserva otras raíces y políticas; respalda primero la config de forma privada. Ejecuta /opt/acp-mcp/ai-control-plane-mcp/bin/acp-mcp doctor y selfcheck como acpmcp. Reinicia usando OneShot -Workspace <tu alias>; verifica list_roots y agent_info, exit_code de Git y un trabajo nuevo de solo lectura. En un proyecto real existente no ejecutes git init ni crees el fixture de prueba.

## 8. Trabajo diario en sesión nueva; cualquier CLI y proyecto

Usa ChatGPT como supervisor y el repositorio como memoria persistente. En un chat nuevo solicita: «Usa ai-control-plane para comprobar server_info, agent_info, list_roots, agent_list_jobs y git_status de mi workspace. Si está autorizado y sin trabajos incompatibles, envía agent_submit con clave única, adaptador predeterminado y sin session_id. Lee AGENTS.md, README.md, planes, backlog, Git y evidencias; elige la siguiente tarea atómica y criterios de aceptación; implementa y ejecuta pruebas aplicables; actualiza backlog y HANDOFF.md; devuelve job/session ID, evidencias, bloqueos y PASS/PARTIAL/NO_GO. Contrasta cambios y pruebas independientemente. No consultes secretos ni efectúes acciones destructivas, trading real, despliegue productivo o push sin autorización explícita». Ajusta el objetivo para cada proyecto. Un chat ChatGPT nuevo y una sesión CLI nueva son independientes; omite session_id para la segunda. Claves de idempotencia: reutilizar solo para la solicitud idéntica; nuevo trabajo intencional = clave nueva. No confíes solo en exit code. Mantén instrucciones y estado en documentos versionados sin secretos.

Clientes MCP locales no requieren túnel ni clave. Registra el Python absoluto y argumentos separados según el formato STDIO del cliente (ejemplo; reemplaza todas las rutas):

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


Inicia el worker por separado. No configures un ejecutor para delegar recursivamente hacia sí mismo. Bridge admite plantillas con ejecutables absolutos, arrays start/resume y session_mode assigned/jsonl/none; consulta [README de adaptadores](ai-control-plane-mcp/cli-autonomy/README.md) y prueba cualquier otro CLI de extremo a extremo. Selección de modelo permanece en ese CLI. Para Linux sigue la [guía base STDIO](ai-control-plane-mcp/docs/INSTALL_ES.md); este lanzador Windows no es un instalador autónomo nativo para macOS/Linux.

## 9. Autorizaciones, seguridad y recuperación

Los trabajos autónomos requieren activación explícita de política local y workspaces de confianza. No constituyen un permiso universal para acciones MCP antiguas. Para request_action/execute_action originales, obtén request_id exacto, revisa acción y argumentos localmente y escribe AUTHORIZE solo si corresponde. La aprobación es de un uso y caduca. Para write_file temporal consulta la guía base (admin grant write --root ALIAS --minutes 30, revoke-grants). No apruebes remotamente en nombre del operador ni pongas secretos en argumentos.

```powershell
wsl.exe -d Ubuntu -u acpmcp --exec /opt/acp-mcp/ai-control-plane-mcp/bin/acp-mcp admin pending
$RequestId = Read-Host 'Exact request_id'
wsl.exe -d Ubuntu -u acpmcp --exec /opt/acp-mcp/ai-control-plane-mcp/bin/acp-mcp admin approve $RequestId
```


Antes de apagar verifica agent_list_jobs; si no existen trabajos activos/en cola, Ctrl+C en consolas respectivas de worker y túnel. No mates todos los Python ni borres archivos lock. Si hay timeout/interrupción, detén worker e inspecciona estado, procesos huérfanos y efectos de archivos; ack-recovery local puede desbloquear el workspace inspeccionado. Revisa código y semántica de recuperación antes de usarlo.

```powershell
# Only after stopping the worker and checking for orphan CLI processes/effects:
$Base = Join-Path $env:LOCALAPPDATA 'ACP-CLI-Autonomy-v2'
$Alias = Read-Host 'Blocked workspace to recover'
python "$Base\bridge.py" --config "$Base\config.json" ack-recovery --workspace $Alias
```


## 10. Diagnóstico y criterios de aceptación

| Síntoma | Acción |
|---|---|
| FileNotFoundError | Cada workspace debe ser ruta absoluta existente; restaura backup válido; no uses placeholders. |
| CONTROL_PLANE_API_KEY not set | Carga clave runtime local en terminal actual y verifica presencia sin imprimirla. |
| Session terminated / not initialized | Revisa salud túnel y conexión plugin, actualiza/reconecta, reintenta lectura individual. |
| Unknown tool agent_info | Destino MCP base o descubrimiento obsoleto; detén túnel anterior identificado, configura Bridge serve, usa start-tunnel.ps1 y actualiza plugin. |
| Stop existing tunnel first | Inspecciona PID/terminal; detén solo el túnel antiguo identificado; evita duplicados. |
| worker_alive=false | Revisa consola y doctor; confirma ausencia de worker antes de iniciar otro. |
| msvcrt.locking PermissionError | Probable lock exclusivo de worker; revisa procesos y jobs, detén instancia antigua de forma segura; no borres lock. |
| charmap codec can't encode | PYTHONUTF8=1 y PYTHONIOENCODING=utf-8 en entorno de arranque del worker; reinicia worker inactivo y prueba sesión nueva con Unicode. |
| Proveedor rechazado / timeout | Inicia/verifica proveedor y modelo predeterminado con prompt; TCP no prueba inferencia. |
| Propiedad Git / permisos WSL | Verifica raíz exacta, ACL y safe.directory solo para checkout confiable. |
| Workspace bloqueado | Inspecciona efectos huérfanos y recuperación local; no reintentes automáticamente. |
| Exceso de contexto o job fallido | Inspecciona resultados y Git antes de enviar otro; estado persistente y sesión nueva. |
| Codex SKIP | Opcional; no bloquea Pax. |

GO exige selfcheck/pruebas base, probe combinado de 35 herramientas, heartbeat real, raíz/workspace correctos, conexión remota real (si usas túnel) y un trabajo real de sesión nueva con exit 0 y evidencia independiente. No certifica despliegues productivos ni operaciones financieras. Para actualizar/rollback, detén servicios sin trabajos activos, respalda código/config/estado en privado, conserva versión anterior y perfil original, repite pruebas unitarias/descubrimiento/E2E antes de aceptar. El gateway anterior está documentado en [su README](ai-control-plane-mcp/README.md). Archivos históricos AI Loop son independientes de la integración MCP.


## Adaptive scheduler 2.4.1-rc1 / Scheduler adaptativo

[Installation, DAG API, resource policy, monitor, qualification and limitations](ai-control-plane-mcp/cli-autonomy/ADAPTIVE-V241.md). Release candidate; do not downgrade with pending graphs.


## Adaptive execution 2.4.2-rc1 / Ejecución durable

[Installation, recovery and verification](ai-control-plane-mcp/cli-autonomy/ADAPTIVE-V242.md).
