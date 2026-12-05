# AI Control Plane MCP — Instalación y operación (español)

[English](INSTALL_EN.md) · [README original](../README.md) · [Modelo de seguridad](../SECURITY.md)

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


## Perfiles SSH persistentes de solo lectura (p3r_server)

Candidato opt-in. Reconciliar versión instalada y repositorio antes de instalar; no degradar un gateway más reciente. Utilizar `[ssh.hosts.p3r_server]` y clave de host confiable ya configurados localmente. `read_only_unit` opcional en la tabla del host debe ser el nombre real verificado del servicio systemd del recolector; habilita `collector_status`, que se añade con `--profile collector_status`. No admite logs crudos, comandos libres, rutas remotas ni argumentos del cliente. Desde la terminal local interactiva, con el mismo ACP_CONFIG y directorio de estado del gateway:

```bash
acp-mcp admin ssh-read-grant --host p3r_server --profile uptime --profile memory --profile disk_root --profile clock --minutes 10080
acp-mcp admin ssh-read-status --host p3r_server
acp-mcp admin ssh-read-revoke --host p3r_server
```

Escribir AUTHORIZE una vez por conjunto de perfiles. Duración por defecto: 7 días; máximo 30. SQLite conserva huella exacta de host/perfil/argumentos SSH y expiración entre reinicios. Cambios de destino/comando invalidan permisos. Revocar bloquea nuevas admisiones, no las ya admitidas. MCP no puede activar permisos. `ssh_command` arbitrario conserva aprobación individual exacta. Descubrir `ssh_read_profiles({"host":"p3r_server"})`; ejecutar `ssh_read_query({"host":"p3r_server","profile":"uptime"})` dos veces y verificar exit_code 0, mismo grant_id, sin request_id. Revisar `audit_recent` para activación, ADMITTED, resultado y denegación; sin credenciales ni salida en auditoría. Verificación estricta de host, sin forwarding ni PTY. Proteger código/configuración/estado locales contra escritores no confiables; política del gateway no equivale a sandbox del SO. Usar cuenta SSH de privilegio mínimo. No cambiar credenciales ni reiniciar servicios del VPS. Pruebas offline: `cd ai-control-plane-mcp && python -m unittest discover -s tests -v`. La aceptación real requiere activación local y VPS accesible.
