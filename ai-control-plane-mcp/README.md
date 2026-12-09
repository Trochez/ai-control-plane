# AI Control Plane MCP Gateway v1.0.1

## Current qualified Windows release — 2.4.8-rc1 (GO-CORE)

**GO-CORE: PASS (8/8), 2026-12-08.** The installed Windows proxy/worker, schema 8, Monitor V7 and 49-tool rc3 combination passed real post-reboot acceptance. Forge is locally preferred, Pax is available subject to local selection. Windows 161/161, Windows/Linux CI 6/6, 24 runtime hashes matched, 100 prior jobs and 96 sessions retained. The qualified source is c3d4e12fad10f6a00a3f26d7a73f572c1c600b51 on feat/adaptive-scheduler-v3 (PR #5); this is an operational GO, not a public stable release.

**Start here:** [Current installation and operation (English)](docs/WINDOWS_GO_EN.md) · [Instalación y operación (español)](docs/WINDOWS_GO_ES.md) · [GO acceptance evidence](../GO-CORE-ACCEPTANCE.md).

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

**Empieza aquí:** [Instalación y operación vigentes (español)](docs/WINDOWS_GO_ES.md) · [Current installation and operation (English)](docs/WINDOWS_GO_EN.md) · [Evidencia GO](../GO-CORE-ACCEPTANCE.md).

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

**Linux/WSL local root gateway (optional and separate):** review and install the gateway in a root-owned, non-world/group-writable location (default `/opt/acp-mcp/ai-control-plane-mcp`), prepare a separate private root configuration and state, then use the root-owned copy of `Start-ACP-Root.sh`. For details and exact configuration, see the [English installation guide](docs/INSTALL_EN.md). Do not reuse the normal instance's state, credentials or grants, or attach the remote tunnel. Exact action approvals remain in force and persistent arbitrary-command trust is forbidden for a root gateway. The local root launcher is Linux/WSL-oriented, not a tested macOS deployment.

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

**Gateway root local en Linux/WSL (opcional y separado):** revisa e instala el gateway en una ubicación propiedad de root y no escribible por grupo/otros (por defecto `/opt/acp-mcp/ai-control-plane-mcp`), prepara configuración y estado privados e independientes de root y usa una copia de `Start-ACP-Root.sh` propiedad de root. Consulta la [guía de instalación en español](docs/INSTALL_ES.md) para la configuración exacta. No reutilices estado, credenciales o grants de la instancia normal ni conectes el túnel remoto. Se mantienen las aprobaciones exactas y se prohíbe la confianza persistente de comandos arbitrarios para root. El launcher está orientado a Linux/WSL; macOS no ha sido calificado.

**Calificación:** el candidato pasó 28 pruebas del bridge en Windows; Forge instalado reportó `system/init.permissionMode=bypassPermissions` en inicio y reanudación (mock y OmniRoute real), con creación y edición reales de un archivo aislado. Pasaron las verificaciones sintácticas PowerShell y Bash. En esa etapa histórica aún no se habían validado activación, reinicio ni elevación; Windows elevado tras reinicio ya está cualificado en GO-CORE, root Linux sigue aplazado. GO del candidato no implica GO de producción.


> **Historical Windows host bridge / Bridge Windows histórico (2.3.0-rc1):** [English installation and operations](docs/INSTALL_EN.md) · [Instalación y operación en español](docs/INSTALL_ES.md) · [Multi-CLI bridge reference](cli-autonomy/README.md). The original standalone gateway instructions below are historical; Windows native agent execution uses the Multi-CLI bridge, not the gateway alone. / Las instrucciones históricas del gateway independiente aparecen abajo; la ejecución de agentes nativos Windows usa el bridge Multi-CLI. The tested installed combination is gateway 1.1.0-rc3 + bridge 2.3.0-rc1 (46 tools); this branch retains the rc2 gateway source (44 combined tools). Do not downgrade an existing gateway to update the bridge. / No reviertas un gateway existente por actualizar el bridge.


**Servidor MCP local de control de infraestructura, preparado para Linux/Ubuntu/WSL2.**

Implementación basada en Python 3.11+ y en la especificación MCP JSON-RPC, sin paquetes Python de terceros. Incluye transporte **stdio** y **Streamable HTTP stateless** (`POST /mcp`, respuestas `application/json`, sin servidor de notificaciones SSE). Implementa negociación `initialize` con versiones MCP `2025-11-25`, `2025-06-18` y `2025-03-26`. Los clientes MCP modernos que prueban `server/discover` reciben `Method not found` y deben hacer fallback a `initialize`; este servidor NO implementa directamente el ciclo `2026-07-28`.

## 1. Inicio inmediato (Ubuntu/WSL)

Descomprime el paquete **fuera de cualquier directorio que vayas a exponer por MCP**; por ejemplo, en `~/services/ai-control-plane-mcp`. Requiere `python3 >= 3.11`; para `ssh`, `git` o `docker` se necesitan los binarios correspondientes.

```bash
cd ~/services/ai-control-plane-mcp
chmod +x install-local.sh
./install-local.sh
nano ~/.config/acp-mcp/config.toml
./bin/acp-mcp doctor
./bin/acp-mcp selfcheck
python3 -m unittest discover -s tests -v
```

En `[roots]` cambia `projects = "~/projects"` por tus carpetas reales, por ejemplo:

```toml
[roots]
ai_control_plane = "/home/tu_usuario/works/ai-control-plane"
bot_trading = "/home/tu_usuario/works/bot_trading"
ai_loop = "/opt/ai-loop"
```

**Esas rutas deben existir, quedar fuera de `~/.local/state/acp-mcp`, y no incluir la carpeta de este servidor MCP ni su configuración**. Usa `/mnt/d/works/...` para proyectos de Windows montados en WSL. Si un root de archivos incluye datos secretos, usa un root más estrecho en su lugar.

### Ejecución local / Inspector

```bash
./bin/acp-mcp serve stdio
# Alternativa: herramientas en clients MCP stdio que ejecuten el comando anterior.
```

Para desarrollo con HTTP configura un token aleatorio (mínimo 24 caracteres) y arranca:

```bash
export ACP_HTTP_BEARER_TOKEN="$(python3 -c 'import secrets; print(secrets.token_urlsafe(40))')"
./bin/acp-mcp serve http
# http://127.0.0.1:8765/mcp
```

No expongas directamente este puerto en Internet. Para MCP Inspector usando navegador local necesitas permitir expresamente el `Origin` de Inspector en `allowed_origins` y configurar el encabezado `Authorization: Bearer [REDACTED] en el cliente. Para servicios locales no navegador, normalmente no hay `Origin`.

## 2. Conectar a ChatGPT Web (recomendado: Secure MCP Tunnel)

**La conexión MCP nativa con ChatGPT Web depende del plan y permisos.** Según documentación de OpenAI (noviembre de 2026), Full MCP con escritura está disponible para Business/Enterprise/Edu; Pro mantiene limitaciones de lectura y Plus no tiene acceso garantizado a conexiones MCP personalizadas. El servidor también funciona con clientes MCP locales (Codex, Cline, OpenCode, etc.) que soporten `stdio`.

1. En la consola OpenAI Platform, crea un `tunnel_id` con los permisos necesarios en la organización asociada al workspace ChatGPT.
2. Descarga e instala el binario oficial `tunnel-client` desde su página de releases (no se incluye un binario de terceros en este paquete): https://github.com/openai/tunnel-client/releases/latest
3. Usa **stdio**, que no abre ningún puerto HTTP local ni requiere tokens en el servidor:

```bash
export CONTROL_PLANE_API_KEY="<API key para el tunnel-client>"
tunnel-client init \
  --sample sample_mcp_stdio_local \
  --profile acp-local \
  --tunnel-id "<tunnel_id>" \
  --mcp-command "/home/tu_usuario/services/ai-control-plane-mcp/bin/acp-mcp serve stdio"
tunnel-client doctor --profile acp-local --explain
tunnel-client run --profile acp-local
```

4. En **ChatGPT Web → Plugins → (+) → Add custom MCP server → Tunnel**, selecciona el túnel o introduce su `tunnel_id`, revisa permisos, crea el plugin y habilítalo en el chat.
5. Prueba `server_info`, `list_roots` y `read_file` antes de habilitar escritura.

Si no tienes estos permisos de ChatGPT, **no existe un ajuste dentro del servidor que habilite Full MCP en Plus**. Usa el servidor mediante un cliente local MCP soportado y conserva la posibilidad de conectarlo a ChatGPT más adelante.

Documentación oficial:
- https://developers.openai.com/api/docs/guides/secure-mcp-tunnels
- https://developers.openai.com/plugins/deploy/connect-chatgpt
- https://help.openai.com/en/articles/12584461-connecting-custom-mcp-servers-in-chatgpt

### Ejecutar el túnel automáticamente (opcional)

Si el túnel funciona correctamente, copia `deployment/acp-tunnel.service.example` a `~/.config/systemd/user/acp-tunnel.service`, cambia la ruta del binario y crea `~/.config/acp-mcp/tunnel.env` con `CONTROL_PLANE_API_KEY=...`, con permisos `chmod 600`. Después:

```bash
systemctl --user daemon-reload
systemctl --user enable --now acp-tunnel
journalctl --user -u acp-tunnel -f
```

En WSL2 el servicio depende de que la distribución permanezca ejecutándose. Un servicio systemd de usuario no garantiza que WSL siga activo cuando Windows lo detiene.

## 3. Herramientas disponibles

| Tipo | Herramientas | Autorización |
|---|---|---|
| Inventario | `server_info`, `list_roots`, `system_snapshot`, `process_list` | Lectura |
| Archivos | `list_files`, `read_file`, `file_metadata`, `search_text` | Lectura y políticas de secreto |
| Git | `git_status`, `git_diff` | Lectura |
| Contenedores | `docker_ps`, `docker_logs` | Lectura, habilitación en TOML |
| Servicios internos | `service_get` | Solo URLs/rutas exactas configuradas por operador |
| SSH | `list_ssh_hosts` | Lectura |
| ChatGPT Workspace Agents | `list_workspace_agents`, `workspace_agent_status` | Lectura, configuración opcional |
| Trabajos | `list_jobs`, `job_status`, `job_log`, `audit_recent` | Lectura |
| Archivos modificables | `write_file`, `make_directory` | `grant write` local y temporal |
| Acciones privilegiadas | `request_action`, `execute_action` | Aprobación LOCAL exacta y de un solo uso |

Las acciones privilegiadas admitidas son `run_command`, `ssh_command`, `start_plan`, `run_preflight`, `cancel_job`, `delete_file` y `docker_action` (`start/stop/restart`), además de `workspace_agent_trigger` (API oficial). No se expone ninguna herramienta para que ChatGPT apruebe su propia solicitud.

### Ejemplo: escribir un archivo

1. En la consola local, autoriza durante 30 minutos:

```bash
./bin/acp-mcp admin grant write --root bot_trading --minutes 30
```

2. Introduce `AUTHORIZE` cuando el servidor lo solicite. ChatGPT podrá entonces invocar `write_file`, suministrando un SHA-256 del archivo actual, o `""` para crear uno nuevo. Se rechazará si el archivo se modificó entre lectura y escritura.
3. Revoca las concesiones al terminar:

```bash
./bin/acp-mcp admin revoke-grants
```

### Ejemplo: ejecutar un comando local

ChatGPT primero llama a:

```json
{
  "name": "request_action",
  "arguments": {
    "action": "run_command",
    "arguments": {"root":"bot_trading", "cwd":".", "argv":["git", "status", "--short"]}
  }
}
```

La respuesta indica `request_id` (por ejemplo, `req_...`). En la **terminal local**:

```bash
./bin/acp-mcp admin pending
./bin/acp-mcp admin approve req_<id_real>
```

Verás los argumentos exactos. Tras escribir `AUTHORIZE`, ChatGPT puede llamar a `execute_action` con **el mismo `action`, los mismos `arguments` y el `request_id`**. La autorización caduca tras 15 minutos y solo se puede usar una vez. Las órdenes se ejecutan sin `shell=True` y sin entrada estándar.

Las herramientas read-only de Git no necesitan la secuencia anterior. Para tareas de larga duración, usa `start_plan` y consulta `job_status`/`job_log` con el identificador `job_...`.

## 4. Integración ai-control-plane / Hermes / OpenCode

Ajusta las rutas reales del ejecutor bajo `[agent]`:

```toml
[agent]
start_command = "/opt/ai-loop/bin/start-loop-v3"
preflight_command = "/opt/ai-loop/bin/preflight-v4.3"
env_allowlist = ["OPENCODE_URL", "OMNIROUTE_API_KEY"]
```

Estas rutas son ejemplos derivados de documentación histórica del repositorio y **debes comprobar que los binarios existen y son ejecutables en tu instalación actual**. `env_allowlist` permite heredar variables de entorno solo de la cuenta que ejecuta el MCP; no expone valores al modelo. Es recomendable ejecutar el gateway y los workers como una cuenta dedicada con permisos mínimos. Si algún proceso necesita una credencial, colócala exclusivamente en su entorno seguro, fuera de cualquier root MCP.

El flujo para lanzar un plan es `request_action(action="start_plan", arguments={"root":"ai_control_plane","plan":"plan_to_do/PLAN.md"})` → aprobación local → `execute_action(...)`. El servidor registra el PID y el estado en SQLite y guarda logs en el directorio privado de estado. `run_preflight` también requiere aprobación, puesto que no puede asegurarse que un script ajeno sea puramente de lectura.

Para inspeccionar OpenCode por HTTP, añade un servicio configurado:

```toml
[services.opencode]
base_url = "http://127.0.0.1:4096"
allowed_paths = ["/global/health", "/session"]
```

`service_get` solamente admite las rutas exactas de `allowed_paths`. Si el servicio exige token, añade `header_env="NOMBRE_VARIABLE"` e inyéctalo en el entorno del gateway. No utiliza acceso HTTP arbitrario y no sigue redirecciones.

### SSH a infraestructura remota

```toml
[ssh.hosts.prod]
hostname = "10.0.0.10"
user = "deploy"
port = 22
identity_file = "~/.ssh/id_ed25519"
known_hosts = "~/.ssh/known_hosts"
```

Comprueba de forma manual que el host está en `known_hosts` y que la cuenta tiene permisos apropiados. Las llamadas remotas requieren aprobación local exacta, `BatchMode=yes`, `StrictHostKeyChecking=yes` y no reenvían el agente SSH. No requieren pasar claves privadas a ChatGPT.

### Salida hacia ChatGPT: Workspace Agents API opcional

Se admite **activar un Workspace Agent publicado** desde el gateway. Requiere acceso Business/Enterprise y un token específico de Workspace Agents (no sirve una API key de OpenAI Platform):

```toml
[workspace_agents.reviewer]
trigger_id = "agtch_YOUR_PUBLISHED_API_TRIGGER_ID"
token_env = "WORKSPACE_AGENT_ACCESS_TOKEN"
```

Arranca el gateway con `WORKSPACE_AGENT_ACCESS_TOKEN` definido fuera de los roots MCP. Solicita `request_action(action="workspace_agent_trigger", arguments={"agent":"reviewer","input":"Revisa el estado del run...","conversation_key":"run-P000004","idempotency_key":"p000004-review-v1"})`, aprueba desde la terminal y llama a `execute_action`. El resultado de la API contiene un enlace de conversación y, normalmente, el identificador del run. Consulta con `workspace_agent_status` si devuelve `agent_trigger_run_id`.

**Limitación oficial:** la API no devuelve el texto de la respuesta del Workspace Agent. `conversation_key` reutiliza el contexto del agente publicado, no recupera el historial de un chat normal. Más información: https://developers.openai.com/workspace-agents/trigger-runs

## 5. Operación y seguridad

- **Nunca ejecutes el servidor como root**, ni expongas `0.0.0.0`, ni habilites port forwarding al HTTP interno sin una pasarela OAuth/mTLS diseñada para ello.
- Los permisos de escritura temporales están limitados al root aprobado. Las acciones que pueden afectar al sistema operativo, Git, Docker o SSH requieren una aprobación independiente y vinculada a los argumentos completos.
- `write_file` limita el tamaño y usa sustitución atómica con control SHA. La eliminación comprueba SHA y requiere una aprobación por acción.
- El servidor no muestra archivos denominados `.env`, contenidos de `.ssh`, `.aws`, `.git`, `.kube`, etc. Los resultados de procesos/servicios/logs se limitan en longitud; **ningún filtro puede garantizar que datos confidenciales escritos dentro de un documento ordinario no aparezcan al leerlo**.
- Las herramientas MCP no pueden cambiar políticas de configuración, aprobar solicitudes ni modificar la base SQLite. El instalador rechaza roots que incluyan el código del propio servidor o su configuración/estado.
- Los trabajos se inician como subprocesos en una sesión independiente; después de reiniciar el gateway, su exit code anterior puede quedar **desconocido**. La reconciliación automática de procesos posteriores al reinicio **no está implementada**; nunca cancela PIDs antiguos para evitar matar procesos ajenos.
- Si usas SSH, Git o el loop supervisor, un comando explícitamente aprobado puede tener todos los privilegios normales del usuario del sistema. Los límites de archivos de las herramientas MCP **no son un sandbox del sistema operativo**. Para aislamiento fuerte, usa un usuario/VM/contenedor separado.
- Para acceso remoto de varios usuarios y exposición HTTPS pública se necesitarían OAuth 2.1, control de usuarios/scopes y pasarela mTLS. **Este paquete no incluye un servidor OAuth ni admite despliegue público directo.**

## 6. Pruebas

```bash
python3 -m unittest discover -s tests -v
./bin/acp-mcp selfcheck
```

Incluye pruebas de negociación, listado MCP, operaciones, aprobación exacta de un solo uso, denegación de symlinks hacia secretos, bloqueo de traversal, escritura optimista y endpoint HTTP stateless. No se incluye una prueba real con la cuenta ChatGPT del usuario, el `tunnel_id` ni servidores SSH ajenos.

## 7. Alcance de la comunicación bidireccional

Desde ChatGPT se pueden invocar herramientas, recibir resultados y continuar el razonamiento en la misma conversación. La infraestructura puede iniciar trabajos en `ai-control-plane`, pero **no puede enviar mensajes arbitrarios a un chat normal existente ni recuperar su historial por MCP**. Para desencadenar agentes de ChatGPT desde fuera se requiere un adaptador específico de Workspace Agents API y un plan con acceso; este paquete **implementa el adaptador de activación y consulta de estado para Workspace Agents**, pero **no implementa MCP Events** ni captura respuestas del agente a través de esta API. El sentido de regreso disponible aquí es el resultado de cada llamada a herramientas y los resultados consultables de los jobs.

La implementación es local-first y evita dependencias de pago para operaciones en la máquina, aunque la disponibilidad de ChatGPT MCP depende del plan contratado.


## Nota de compatibilidad v1.0.1 para WSL / DrvFs

Se ha corregido `write_file` al crear archivos nuevos en `/mnt/d`: no repite `chmod` después de `mkstemp`, que ya solicita modo 0600. En reemplazos de archivos existentes se mantiene `chmod` y la protección SHA. Ver `PATCH_NOTES_v1.0.1.md`.


## Adaptive scheduler 2.4.1-rc1

[Installation, graph API, resource policy and qualification](cli-autonomy/ADAPTIVE-V241.md). Release candidate; never downgrade with pending graphs.


## Adaptive execution 2.4.2-rc1 / Ejecución durable

[Installation, recovery and verification](cli-autonomy/ADAPTIVE-V242.md).
