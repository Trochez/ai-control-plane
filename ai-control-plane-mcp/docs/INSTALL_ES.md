# AI Control Plane MCP — Instalación y operación (español)

## Versión Windows cualificada vigente — 2.4.8-rc1 (GO-CORE)

**GO-CORE: PASS (8/8), 8 de diciembre de 2026.** Proxy/worker Windows instalados, esquema 8, monitor V7 y combinación rc3 de 49 herramientas superaron la aceptación real tras reiniciar. Forge preferido localmente, Pax disponible según selección local. Windows 161/161, CI Windows/Linux 6/6, 24 hashes de runtime coincidentes, 100 trabajos previos y 96 sesiones conservados. Código cualificado c3d4e12fad10f6a00a3f26d7a73f572c1c600b51 en feat/adaptive-scheduler-v3 (PR #5); GO operativo, no versión pública estable.

**Empieza aquí:** [Instalación y operación vigentes (español)](WINDOWS_GO_ES.md) · [Current installation and operation (English)](WINDOWS_GO_EN.md) · [Evidencia GO](../../GO-CORE-ACCEPTANCE.md).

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

**Gateway root local en Linux/WSL (opcional y separado):** revisa e instala el gateway en una ubicación propiedad de root y no escribible por grupo/otros (por defecto `/opt/acp-mcp/ai-control-plane-mcp`), prepara configuración y estado privados e independientes de root y usa una copia de `Start-ACP-Root.sh` propiedad de root. Consulta la configuración root de abajo para la configuración exacta. No reutilices estado, credenciales o grants de la instancia normal ni conectes el túnel remoto. Se mantienen las aprobaciones exactas y se prohíbe la confianza persistente de comandos arbitrarios para root. El launcher está orientado a Linux/WSL; macOS no ha sido calificado.

**Calificación:** el candidato pasó 28 pruebas del bridge en Windows; Forge instalado reportó `system/init.permissionMode=bypassPermissions` en inicio y reanudación (mock y OmniRoute real), con creación y edición reales de un archivo aislado. Pasaron las verificaciones sintácticas PowerShell y Bash. En esa etapa histórica aún no se habían validado activación, reinicio ni elevación; Windows elevado tras reinicio ya está cualificado en GO-CORE, root Linux sigue aplazado. GO del candidato no implica GO de producción.

### Instancia root local separada: requisitos exactos (Linux/WSL)

Desde una terminal administrativa autenticada localmente, revisa el launcher y el código del gateway antes de instalarlos en rutas controladas por root. No ejecutes un launcher root directamente desde un checkout compartido escribible. El árbol, incluyendo entorno virtual y código Python, debe pertenecer a root sin escritura de grupo/otros. Usa configuración (0600) y directorio de estado (0700) independientes:

```toml
[roots]
maintenance = "/ruta/absoluta/al/workspace/de/mantenimiento/autorizado"
[server]
state_dir = "/root/.local/state/acp-mcp-root"
host = "127.0.0.1"
port = 8766
allow_unauthenticated_loopback = false
http_token_env = "ACP_HTTP_BEARER_TOKEN"
```

Guarda en `/root/.config/acp-mcp-root/config.toml`. Establece de forma privada un `ACP_HTTP_BEARER_TOKEN` robusto e independiente en esa terminal root, ejecuta `bash /root/ruta/al/Start-ACP-Root.sh` revisado y confirma `START_LOCAL_ROOT`. Usa la ubicación predeterminada del gateway o pasa como argumento una ruta explícita propiedad de root. Mantén el puerto 8766 autenticado en loopback y no conectes un túnel remoto. Usa aprobaciones locales exactas y detén el proceso al terminar. Root no elimina las restricciones de la aplicación, la identidad SSH remota ni las protecciones específicas del SO.


[English](INSTALL_EN.md) · [README original](../README.md) · [Modelo de seguridad](../SECURITY.md)

## Procedimiento Windows Multi-CLI histórico (2.3.0-rc1)

En un PC Windows nuevo, sigue los [requisitos, configuración WSL, CLI nativo y túnel de la guía completa](../../README.es.md#1-prerrequisitos-en-windows-desde-cero-una-vez), luego instala el bridge con el CLI nativo elegido. En instalaciones existentes usa el actualizador exclusivo de Windows de abajo. Las instrucciones del gateway Linux independiente que siguen describen el gateway base original; sus 24 herramientas son un conteo histórico, no el conteo combinado del bridge Multi-CLI.

### Obtener el código correcto en cualquier PC

Utiliza un checkout independiente para no sobrescribir ramas antiguas ni cambios locales:

```powershell
$Source = Join-Path $HOME 'src\acp-multicli'
if (!(Test-Path -LiteralPath $Source)) {
    git clone --branch feat/multi-cli-router-v23 --single-branch https://github.com/Trochez/ai-control-plane.git $Source
    if ($LASTEXITCODE -ne 0) { throw 'Clone failed' }
}
git -C $Source status --short --branch
# Confirma la rama y revisa cambios locales antes de continuar.
Set-Location (Join-Path $Source 'ai-control-plane-mcp\cli-autonomy')
```

Para una instalación nueva, tras configurar el gateway y workspace aislado de pruebas, ejecuta el siguiente comando en lugar del ejemplo exclusivo de Pax. Si Forge no está en PATH, indica su ejecutable real con `-ForgePath`:

```powershell
$Workspace = Join-Path $env:LOCALAPPDATA 'ACP-CLI-Test'
.\install.ps1 -Workspace $Workspace -Alias test -DefaultAdapter forge -EnableAutonomousAgents
```

Para una instalación anterior a Multi-CLI 2.3.0-rc1, no ejecutes install.ps1 ni sobrescribas config.json. Ejecuta `.\Update-ACP-MultiCLI-OneShot.ps1 -CLI forge -Workspace test` desde este checkout (añade `-ForgePath` si hace falta). Conserva la clave de ejecución y perfil de túnel existentes.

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



## 1. Alcance y requisitos

AI Control Plane MCP es una pasarela local de infraestructura para un operador. Expone 24 herramientas a cualquier cliente MCP compatible, independientemente del CLI, LLM, proveedor u orquestador. Utiliza la biblioteca estándar de Python; no requiere claves LLM, Temporal, AI Loop, Codex, Pax, OpenCode, automatización del navegador ni puertos públicos para STDIO local. Las integraciones opcionales tienen requisitos propios. Esta guía cubre Linux/Ubuntu y Windows con WSL2. Un cliente macOS puede conectarse a un host Linux compatible mediante un transporte apropiado; no se ha cualificado el servidor nativo en macOS ni en Python nativo de Windows. No se garantiza la portabilidad de todas las herramientas.

**Versión:** paquete original 1.0.1 con la corrección de escritura de archivos nuevos en DrvFs. `acp_mcp.__version__` y `pyproject.toml` indican 1.0.1, pero `initialize.serverInfo.version` y `server_info.version` siguen codificados como 1.0.0. Identifica la compilación por el checksum, los archivos del paquete y las pruebas. Consulta [validación](VALIDATION.md).

Requisitos: Linux de confianza, Bash, Python 3.11+ con `venv`, Git (clonación/herramientas Git), `ps` (procesos); SSH y Docker opcionales. Utiliza una cuenta dedicada de privilegios mínimos. Nunca ejecutes el servidor como root ni concedas sudo ilimitado; el acceso al daemon de Docker es altamente privilegiado. Expón solo datos necesarios, no todo el disco o directorio personal. El MCP no es un sandbox del SO: los comandos aprobados y las herramientas nativas del cliente pueden actuar fuera de las raíces MCP según sus permisos del SO. El filtrado de secretos no es infalible.

## 2. Instalación en Linux / WSL2

En Windows, abre PowerShell. Si no tienes Ubuntu, instala con `wsl --install -d Ubuntu` (puede requerir elevación/reinicio). Confirma WSL2 y el nombre real con `wsl --list --verbose`. Abre Ubuntu con `wsl -d Ubuntu`; sustituye el nombre en toda la guía si es distinto. En Linux, inicia una terminal normal.

Instala dependencias y crea el usuario dedicado desde una terminal administrativa (ejemplo Ubuntu). Conserva el usuario si ya existe.

```bash
sudo apt update
sudo apt install -y python3 python3-venv git procps
python3 --version
id acpmcp >/dev/null 2>&1 || sudo useradd --create-home --shell /bin/bash acpmcp
sudo -iu acpmcp
```

Los siguientes comandos Linux se ejecutan como esa cuenta. Si ya tienes una instalación, no reinstales ni restablezcas la configuración innecesariamente. El ejemplo instala en el sistema de archivos Linux, fuera de DrvFs y de las raíces que se expondrán por MCP. Clona en una ubicación dedicada (o descomprime allí el ZIP):

```bash
mkdir -p "$HOME/services"
cd "$HOME/services"
git clone https://github.com/Trochez/ai-control-plane.git acp-source
cd acp-source/ai-control-plane-mcp
bash install-local.sh
./bin/acp-mcp doctor
./bin/acp-mcp selfcheck
python3 -m unittest discover -s tests -v
```

Obtén la ruta absoluta con `realpath bin/acp-mcp`. En los ejemplos se utiliza `/home/acpmcp/services/acp-source/ai-control-plane-mcp/bin/acp-mcp`. Si instalaste en otro sitio (p. ej. `/opt/acp-mcp/ai-control-plane-mcp/bin/acp-mcp`), sustituye la ruta en todos los comandos. El instalador crea el entorno virtual, lanzador, configuración (solo si falta) y estado privado. No instala paquetes Python de terceros ni sobreescribe un `config.toml` existente. Para descargar solo el servidor, usa el [ZIP original 1.0.1](../releases/ai-control-plane-mcp-v1.0.1.zip) y verifica su SHA-256 con el `.sha256` contiguo (`sha256sum -c ai-control-plane-mcp-v1.0.1.sha256` en la carpeta de descargas).

## 3. Configurar raíces y permisos

La configuración predeterminada es `~/.config/acp-mcp/config.toml` **del usuario del servicio** (puedes indicar `ACP_CONFIG` o `--config PATH` antes del subcomando). El estado se guarda en `~/.local/state/acp-mcp`. Mantén ambos fuera de las raíces expuestas y el código del servidor también fuera de ellas. Una copia del repositorio que contiene el servidor no debe ser raíz expuesta; si trabajas en el mismo repositorio, utiliza una segunda copia de trabajo independiente. Todas las raíces deben existir y ser directorios. Para la primera prueba, crea un directorio aislado:

```bash
mkdir -p "$HOME/projects/acp-smoke"
printf 'ACP smoke test\n' > "$HOME/projects/acp-smoke/hello.txt"
chmod 700 "$HOME/.config/acp-mcp" "$HOME/.local/state/acp-mcp"
chmod 600 "$HOME/.config/acp-mcp/config.toml"
```

Edita la tabla `[roots]` existente, sin duplicarla. Ejemplo:

```toml
[roots]
smoke = "~/projects/acp-smoke"
# project = "/mnt/d/works/my-project"
# ai_loop = "/opt/ai-loop"
```

Conserva `[server]` en `127.0.0.1`, `allow_unauthenticated_loopback = false` y `enable_docker_read = false` en `[policy]` hasta necesitarlos. Preserva las denegaciones de secretos. Límites por defecto: lectura 262144 bytes, escritura 1048576 bytes, salida 50000 bytes, timeout de comandos 60 s. Lectura y metadatos usan el mismo límite de lectura. Consulta [config.example.toml](../config.example.toml) para las opciones de integración. Verifica permisos de lectura/escritura del SO como usuario del servicio; en `/mnt/c` y `/mnt/d` también aplican las ACL de Windows. No uses `chmod 777`, cambios masivos de propietario ni ejecución root para resolver permisos.

```bash
./bin/acp-mcp doctor
./bin/acp-mcp selfcheck
```

## 4. Registro agnóstico al cliente (STDIO recomendado)

El cliente solo necesita lanzar el proceso MCP y comunicar JSON-RPC delimitado por líneas mediante stdin/stdout. Los logs van a stderr. No se necesita OAuth ni listener HTTP. Configura el cliente con sus opciones MCP nativas, separando ejecutable y cada argumento. Ejemplos genéricos (la clave exterior `mcpServers` puede variar):

Cliente Linux **ejecutado como usuario del servicio**:

```json
{"mcpServers":{"ai_control_plane":{"command":"/home/acpmcp/services/acp-source/ai-control-plane-mcp/bin/acp-mcp","args":["serve","stdio"]}}}
```

Cliente Windows mediante WSL:

```json
{"mcpServers":{"ai_control_plane":{"command":"C:/Windows/System32/wsl.exe","args":["-d","Ubuntu","-u","acpmcp","--exec","/home/acpmcp/services/acp-source/ai-control-plane-mcp/bin/acp-mcp","serve","stdio"]}}}
```

Utiliza la misma distribución, identidad del SO, configuración y estado para el MCP y las autorizaciones locales. Si un cliente Linux utiliza otra cuenta, establece un mecanismo local aprobado para ejecutar bajo la identidad dedicada; no otorgues sudo ilimitado al agente. Si el cliente lo soporta, configura timeout de inicio razonable (p. ej. 60 s por arranque de WSL) y de herramientas (p. ej. 120 s, superior al timeout de comandos). Reinicia/recarga el cliente y lista herramientas. Un servidor de inicio diferido puede mostrar `not started` hasta la primera llamada. Descubrimiento no equivale a prueba funcional.

**Ejemplos opcionales de clientes** (no son dependencias del servidor). Codex en PowerShell:

```powershell
wsl.exe -d Ubuntu -u acpmcp --exec /usr/bin/whoami
codex mcp add ai_control_plane -- wsl.exe -d Ubuntu -u acpmcp --exec /home/acpmcp/services/acp-source/ai-control-plane-mcp/bin/acp-mcp serve stdio
codex mcp list
codex
```

Usa `/mcp` en Codex. Si añades `enabled_tools` de solo lectura en TOML, colócalo bajo la única sección existente `[mcp_servers.ai_control_plane]`, no junto al encabezado de un hook; editar el TOML evita problemas de comillas de PowerShell. En Pax consulta `/mcp help` y el formulario de instalación/edición de tu versión (`/mcp install`, `/mcp edit NAME` si están disponibles); elige STDIO y el ejecutable/argumentos anteriores; usa `/mcp start NAME`, `/mcp status NAME`, `/mcp logs NAME` según corresponda. Si falla la resolución, usa la ruta absoluta de `wsl.exe`. Para Cline, OpenCode u otro cliente MCP utiliza el mismo ejecutable y argumentos en su formato documentado. Cambiar de modelo/proveedor no altera el contrato del servidor. Restringe por separado las herramientas nativas de terminal/archivos del cliente si es necesario; un prompt no es un sandbox.

## 5. Verificación independiente del CLI

Ejecuta como usuario del servicio en Linux, desde la carpeta del servidor instalado. Esto prueba STDIO real, no solo imports. Utiliza la raíz aislada `smoke`.

```bash
./bin/acp-mcp serve stdio <<'JSONRPC'
{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-11-25","capabilities":{},"clientInfo":{"name":"acp-smoke","version":"1"}}}
{"jsonrpc":"2.0","method":"notifications/initialized"}
{"jsonrpc":"2.0","id":2,"method":"tools/list","params":{}}
{"jsonrpc":"2.0","id":3,"method":"tools/call","params":{"name":"server_info","arguments":{}}}
{"jsonrpc":"2.0","id":4,"method":"tools/call","params":{"name":"list_roots","arguments":{}}}
{"jsonrpc":"2.0","id":5,"method":"tools/call","params":{"name":"read_file","arguments":{"root":"smoke","path":"hello.txt"}}}
JSONRPC
sha256sum "$HOME/projects/acp-smoke/hello.txt"
```

Espera respuestas JSON-RPC exitosas, 24 herramientas, el alias configurado y `ACP smoke test` con SHA-256 coincidente. En el cliente ejecuta `server_info`, `list_roots`, `list_files(root="smoke",path=".")`, `file_metadata(root="smoke",path="hello.txt")` y `read_file` sobre el mismo archivo; compara hash y contenido. Prueba `git_status` sobre una raíz Git de confianza y verifica su **exit_code**, no solo el estado de la llamada MCP. Exige llamadas reales, no comandos alternativos ni declaraciones de éxito sin evidencia.

## 6. Prueba de autorización local exacta

Desde el cliente MCP llama `request_action` con:

```json
{"action":"run_command","arguments":{"root":"smoke","cwd":".","argv":["/usr/bin/whoami"]}}
```

Espera PENDING, request_id y fingerprint. Antes de aprobar, `execute_action` con ID/acción/argumentos exactos debe ser rechazado. En otra terminal Linux interactiva **como el mismo usuario del servicio**, ejecuta `./bin/acp-mcp admin pending` y `./bin/acp-mcp admin approve REQUEST_ID` (sustituye el ID). Desde Windows:

```powershell
$rid = Read-Host 'Request ID'
wsl.exe -d Ubuntu -u acpmcp --exec /home/acpmcp/services/acp-source/ai-control-plane-mcp/bin/acp-mcp admin approve $rid
```

Verifica acción, todos los argumentos, caducidad y fingerprint; escribe `AUTHORIZE` solo si corresponde. El cliente llama `execute_action` con los mismos argumentos y acción más el `request_id`. Debe devolver exit_code 0 y stdout `acpmcp` (o la identidad del servicio). Repite inmediatamente ese mismo ID inocuo: debe ser rechazado con `Requires an exact, unused local approval matching all arguments`. La autorización queda ligada a todos los argumentos, caduca a los 15 minutos por defecto y se consume antes de ejecutar. Nunca apruebes automáticamente en nombre del agente; tras un fallo o resultado incierto, inspecciona la evidencia antes de pedir nueva aprobación. No incluyas secretos en argumentos de comandos. Las autorizaciones se guardan en SQLite privado, no en Git.

## 7. Escritura e integraciones opcionales

La lectura no necesita permiso de escritura. Concede una autorización temporal y restringida mediante `./bin/acp-mcp admin grant write --root smoke --minutes 5` en terminal interactiva; revisa y escribe `AUTHORIZE`. Llama `write_file` con `root`, `path`, `content` y `expected_sha256` (`""` para archivo nuevo, SHA anterior para reemplazo). Verifica lectura posterior y revoca con `./bin/acp-mcp admin revoke-grants`. `make_directory` también requiere concesión. El borrado requiere autorización exacta por acción y SHA actual. No pruebes sobre raíces sensibles/productivas. En DrvFs, 1.0.1 elimina el chmod redundante de archivos nuevos; el reemplazo de archivos existentes preserva el modo o falla de forma segura.

Familias de herramientas: inventario (`server_info`, `list_roots`, `system_snapshot`, `process_list`), archivos (`list_files`, `read_file`, `file_metadata`, `search_text`), Git (`git_status`, `git_diff`), Docker lectura opt-in (`docker_ps`, `docker_logs`), servicios permitidos (`service_get`), inventario SSH (`list_ssh_hosts`), agentes workspace opcionales (`list_workspace_agents`, `workspace_agent_status`), jobs/auditoría (`list_jobs`, `job_status`, `job_log`, `audit_recent`), escritura (`write_file`, `make_directory`), autorizaciones (`request_action`, `execute_action`). Acciones: `run_command`, `ssh_command`, `start_plan`, `run_preflight`, `cancel_job`, `delete_file`, `docker_action`, `workspace_agent_trigger`. Consulta esquemas; configura las integraciones individualmente. SSH necesita hosts configurados y claves de host confiables; Docker necesita acceso explícito del SO; servicios requieren rutas exactas permitidas. Evita credenciales de producción innecesarias. `start_plan` solo entrega la ruta del plan al ejecutable configurado; si tu lanzador (p. ej. AI Loop R3) requiere además el tipo de run, usa un wrapper compatible revisado por separado o deja deshabilitada la integración. Un comando MCP exitoso no valida el workflow externo. Los jobs no garantizan recuperación tras reiniciar la pasarela; no hay cancelación por PID antiguo arbitrario.

## 8. Diagnóstico, actualización y desinstalación

| Síntoma | Acción |
|---|---|
| Falla handshake | Revisa logs MCP del cliente, ruta/argumentos/usuario/configuración; ejecuta la prueba STDIO; stdout solo debe emitir JSON-RPC. Clientes nuevos pueden necesitar fallback a initialize (2025-11-25, 2025-06-18, 2025-03-26). |
| Error WSL | `wsl --list --verbose`; comprueba `wsl.exe -d Ubuntu -u acpmcp --exec /usr/bin/whoami`; ruta absoluta y timeout de arranque. |
| `File exceeds read limit` | Usa archivo pequeño; metadatos y contenido respetan el límite. No lo elimines solo para aprobar una prueba. |
| Git dubious ownership | Verifica propietario y confianza; como usuario del servicio `git config --global --add safe.directory /ruta/absoluta/repositorio-confiable`; nunca `*`. Status excluye archivos no rastreados por diseño. |
| Rechazo de autorización | Verifica usuario/configuración/estado, ID, argumentos, caducidad y consumo; no evadas el control. |
| Permiso denegado en montaje Windows | Revisa ACL de Windows y opciones de montaje; no ejecutes como root. |
| Otros MCP fallan | Revisa sus rutas/configuración de forma independiente; no demuestra fallo de ACP. |

Para actualizar: detén sesiones y confirma ausencia de jobs activos o acciones sensibles pendientes; respalda código instalado y configuración/estado privados de forma segura (nunca los subas a Git); revoca permisos de escritura; verifica checksum de nueva versión; instala en otra carpeta, ejecuta pruebas/selfcheck y cambia el lanzador en el cliente. No restaures a ciegas la base de autorizaciones antigua, pues puede reintroducir autorizaciones obsoletas. Rollback requiere código anterior verificado y revisión de compatibilidad del estado. Para desinstalar, elimina el registro del cliente y detén servicios systemd opcionales; archiva o borra estado solo bajo control del operador y conserva auditoría según necesidad.

## 9. HTTP y acceso remoto opcionales

STDIO es el transporte local recomendado. Si un cliente local exige HTTP, usa el endpoint stateless JSON POST `/mcp` solo en loopback, token bearer generado por el operador en `ACP_HTTP_BEARER_TOKEN` (mínimo 24 caracteres), sin binding público y `allowed_origins` exactos para clientes navegador. Arranca `./bin/acp-mcp serve http` como usuario dedicado. No hay flujo SSE independiente. Para ChatGPT remoto, consulta documentación oficial vigente de planes/workspaces elegibles, MCP personalizado y Secure MCP Tunnel; no expongas directamente el servidor ni intentes eludir controles de acceso de la plataforma. Este código no es un servidor OAuth y no puede enviar mensajes arbitrarios a chats normales de ChatGPT ni recuperar su historial. Workspace Agent trigger/status es opcional y no devuelve texto generado. Las pruebas locales no implican aceptación de ChatGPT remoto, SSH/Docker reales ni integración conjunta Pax/Temporal/Graph Execution.


## Adaptive scheduler 2.4.1-rc1 / Scheduler adaptativo

[Installation, DAG API, resource policy, monitor, qualification and limitations](../cli-autonomy/ADAPTIVE-V241.md). Release candidate; do not downgrade with pending graphs.


## Adaptive execution 2.4.2-rc1 / Ejecución durable

[Installation, recovery and verification](../cli-autonomy/ADAPTIVE-V242.md).
