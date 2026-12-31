# AI Control Plane — MCP Bridge, agentes CLI durables y ChatGPT normal

Bloqueo de migración: el coordinador de código fuente rechaza `-Apply` hasta certificar la carga específica, el perfil/hash del lanzador, la reversión y la aceptación en Windows. Consulta las [notas de migración](ai-control-plane-mcp/docs/MIGRATION_ES.md). El timeout síncrono de `run_command` es distinto del ciclo de vida de trabajos asíncronos.

**Candidato de worker silencioso:** consulta [inicio, migración, rollback y aceptación en Windows](ai-control-plane-mcp/docs/BACKGROUND_WORKER_ES.md). No declares paridad sin CI y pruebas reales; el OneShot incluye `-VisibleConsoles` para diagnóstico explícito.


**Distribución: v0.0.1-beta.1** — [Perfiles beta y OneShot](ai-control-plane-mcp/docs/BETA_ES.md).

El primer inicio de ACP en Windows requiere seleccionar explícitamente un perfil de túnel. Los lanzadores en segundo plano usan esa selección validada por usuario y fallan de forma segura si falta o está corrupta. `ProviderPort` es opcional; que el servicio local esté disponible no demuestra conectividad remota. Si la instalación existente tiene un parche local que establece un perfil predeterminado, sigue la migración revisada en [Operación](ai-control-plane-mcp/docs/OPERATIONS_ES.md); no sobrescribas los archivos parcheados ni reinicies el runtime antes de recibir aprobación.

[Versión actual y operación](ai-control-plane-mcp/docs/OPERATIONS_ES.md)

[English](README.md) · [Guía Windows cualificada](https://github.com/Trochez/ai-control-plane/blob/feat/acp-recovery-audit/ai-control-plane-mcp/docs/WINDOWS_GO_ES.md) · [Evidencia GO-CORE](https://github.com/Trochez/ai-control-plane/blob/feat/acp-recovery-audit/GO-CORE-ACCEPTANCE.md) · [Protocolo ChatGPT normal](https://github.com/Trochez/ai-control-plane/blob/feat/acp-recovery-audit/NORMAL-CHAT-BATCH-V25.md) · [README histórico detallado](https://github.com/Trochez/ai-control-plane/blob/feat/acp-recovery-audit/README.es.md)

**Documentación operativa actualizada el 19/12/2026. Lee esta página antes de usar instrucciones anteriores de instalación o actualización.** AI Control Plane conecta un cliente MCP compatible con un ejecutor local durable, independiente del CLI y proveedor/modelo. Windows + WSL2 es la ruta cualificada. El núcleo permite trabajar hoy en proyectos reales; la continuación automática de ChatGPT normal es una aceptación independiente.

| Componente | Estado verificado |
|---|---|
| Núcleo operativo | 2.4.8-rc1, esquema SQLite 8; GO-CORE 8/8 el 08/12/2026 |
| Gateway local actual | 1.1.0-rc3, 31 herramientas base reenviadas |
| Descubrimiento combinado local actual | **65**, verificado el 18/12/2026; catálogo alojado puede diferir |
| CLI | Forge preferido localmente, Pax opcional; proveedor/modelo seleccionado nativamente |
| Lotes/UI ChatGPT normal | Habilitados localmente; allowlist **solo test**, dos chats de prueba registrados |
| Entrega recuperable active-view | **GO** — D01–D07 certificados 2026-12-18 (incl. expiración de lease de 30 min, D07-A `LEASE_RECOVERED`); se reanuda al restaurar el widget original |
| Reactivación con chat cerrado | **Pendiente** — elegibilidad de MCP Events sin verificar (HTTP 429 en sonda de capacidades); ver [roadmap](ai-control-plane-mcp/docs/CLOSED_CHAT_WAKEUP_ROADMAP_ES.md) |
| Operaciones administrativas WSL | **GO** — Root Broker V1 instalado y cualificado 2026-12-19 (`identity`, `gateway-metadata`); ver [guía](ai-control-plane-mcp/docs/ADMIN_WSL_ES.md) |
| Entrega automática navegador | Pausa existente; no cualificada; conservar protección |
| AB08 | Lote correctivo funcional verificado, 7.723 comprobaciones independientes |
| AB09 / AB10 | Inicialización remota intermitente sin resolver; candidato de recuperación reforzada 257/257 pruebas, no desplegado ni cualificado en seguridad |
| AB11–AB14 | Cualificación adicional aplazada; no necesaria para uso del núcleo |

El código actual reproduce el runtime instalado de 65 herramientas; todavía no se ha certificado independientemente una instalación integral en un PC limpio.

## 1. Arquitectura y modos soportados

```text
ChatGPT normal / local MCP client
  -> Secure MCP Tunnel (optional for local STDIO)
  -> Windows ACP bridge (STDIO) + WSL gateway
  -> durable queue / DAG / batch ledger
  -> locally selected Forge or Pax -> configured provider/model
  -> authorized workspace
  -> final results -> same-chat pull / conditional UI follow-up
```
El túnel es saliente; no expongas un listener público. Work, trabajos API en segundo plano y dots no son necesarios para enviar trabajos y recuperar resultados ordinarios. La continuación por UI del chat normal depende del anfitrión y de un componente activo. STDIO base Linux/WSL se soporta por separado; worker autónomo nativo macOS/Linux, aislamiento online, ejecución root arbitraria, afinidad GPU estricta y ETA garantizado no están certificados. No se impone un modelo NVIDIA, AI Loop ni Temporal.

## 2. Instalación OneShot desde cero (Windows + WSL2)

**Solo núcleo nuevo, no actualización de una instalación existente.** Los siguientes bloques conforman la secuencia revisada de instalación del núcleo; credenciales, modelo, primer inicio WSL, confirmaciones y reinicios requeridos siguen siendo locales/manuales. Omite herramientas ya instaladas. Verifica instaladores oficiales y configura Forge (versión nativa headless, soporte Full) o Pax antes de instalar ACP. Se probó Python 3.12; psutil es necesario para identificar procesos del worker. No desactives controles de aplicaciones.

```powershell
# Administrator / Administrador: only if WSL is missing / solo si falta WSL.
wsl --install -d Ubuntu
# Restart if Windows requests it / reiniciar si Windows lo solicita.
# New normal PowerShell / PowerShell normal nuevo:
winget install --id Git.Git -e
winget install --id Python.Python.3.12 -e
# Optional for Pax / opcional para Pax:
winget install --id astral-sh.uv -e
```

Instalación opcional de Pax (tras abrir otra terminal); Forge usa su distribución verificada propia. Prueba el proveedor con un prompt inocuo antes de ACP. OmniRoute, si se usa, se inicia por separado.

```powershell
uv tool install pydantic-ai-pax
uv tool update-shell
```

Prepara el checkout fijado y un repositorio desechable de prueba en PowerShell normal. Anota la ruta WSL impresa al final:

```powershell
$ErrorActionPreference = 'Stop'
$Source = Join-Path $HOME 'src\acp-v248'
$Workspace = Join-Path $env:LOCALAPPDATA 'ACP-CLI-Test'
if (Test-Path $Source) { throw 'Use a new source directory' }
if (Test-Path $Workspace) { throw 'Use a new isolated test directory' }
git clone --branch main --single-branch https://github.com/Trochez/ai-control-plane.git $Source
if ($LASTEXITCODE -ne 0) { throw 'Clone failed' }
if ($LASTEXITCODE -ne 0) { throw 'Checkout failed' }
New-Item -ItemType Directory -Path $Workspace | Out-Null
git -C $Workspace init
if ($LASTEXITCODE -ne 0) { throw 'Fixture init failed' }
'ACP isolated test; do not modify files.' | Set-Content "$Workspace\AGENTS.md" -Encoding utf8
git -C $Workspace add AGENTS.md
git -C $Workspace -c user.name=ACP-Smoke -c user.email=acp-smoke@example.invalid commit -m 'Isolated test fixture'
if ($LASTEXITCODE -ne 0) { throw 'Fixture commit failed' }
wsl.exe -d Ubuntu --exec wslpath -a $Workspace
```

Abre Ubuntu como operador local con sudo. Ejecuta esto únicamente si no hay gateway instalado; conserva un gateway rc3 compatible existente en vez de degradarlo:

```bash
# Ubuntu: fresh gateway only / solo gateway nuevo.
set -e
sudo apt update
sudo apt install -y python3 python3-venv git procps
id acpmcp >/dev/null 2>&1 || sudo useradd --create-home --shell /bin/bash acpmcp
test ! -e /opt/acp-mcp/.git || { echo 'Existing gateway; stop and review'; exit 1; }
sudo install -d -o acpmcp -g acpmcp /opt/acp-mcp
sudo -u acpmcp -H git clone --branch main --single-branch https://github.com/Trochez/ai-control-plane.git /opt/acp-mcp
sudo -iu acpmcp bash -c 'cd /opt/acp-mcp/ai-control-plane-mcp && bash install-local.sh'
```

Configura la ruta real de test en la tabla `[roots]` existente (no dupliques la tabla TOML). Usa la ruta WSL impresa como valor de `test`; conserva los demás valores y permisos. No expongas raíces de disco, home, estado del bridge, credenciales ni rutas solapadas.

```bash
sudo -iu acpmcp
nano ~/.config/acp-mcp/config.toml
# Edit only the [roots] table / editar solo la tabla [roots].
/opt/acp-mcp/ai-control-plane-mcp/bin/acp-mcp doctor
/opt/acp-mcp/ai-control-plane-mcp/bin/acp-mcp selfcheck
exit
```

De vuelta en PowerShell normal de Windows, instala el Bridge en un bloque protegido:

```powershell
$ErrorActionPreference = 'Stop'
$Source = Join-Path $HOME 'src\acp-v248'
$Workspace = Join-Path $env:LOCALAPPDATA 'ACP-CLI-Test'
$Base = Join-Path $env:LOCALAPPDATA 'ACP-CLI-Autonomy-v2'
$env:PYTHONUTF8 = '1'; $env:PYTHONIOENCODING = 'utf-8'
if (Test-Path "$Base\config.json") { throw 'Existing installation; do not overwrite' }
& "$Source\ai-control-plane-mcp\cli-autonomy\install.ps1" -Workspace $Workspace -Alias test -DefaultAdapter forge -InstallDependencies -EnableAutonomousAgents
if ($LASTEXITCODE -ne 0) { throw 'Install failed' }
python "$Base\probe.py" "$Base\config.json"
if ($LASTEXITCODE -ne 0) { throw 'Discovery failed' }
python "$Base\bridge.py" --config "$Base\config.json" doctor
```

Si Forge no está en PATH, pasa `-ForgePath` con la ruta real del ejecutable. Para Pax, cambia `-DefaultAdapter forge` por `-DefaultAdapter pax`. El instalador comprueba requisitos y exige opt-in local. Verifica el conteo real, no impongas 65 en un núcleo recién instalado. El núcleo cualificado con rc3 descubrió 49 herramientas; cambia según gateway y funciones habilitadas. Consulta la [guía Windows completa](https://github.com/Trochez/ai-control-plane/blob/feat/acp-recovery-audit/ai-control-plane-mcp/docs/WINDOWS_GO_ES.md).

## 3. Túnel seguro y conexión ChatGPT (una vez)

Para STDIO local omite el túnel. Configura el cliente con el Python absoluto y argumentos `bridge.py --config config.json serve` con rutas absolutas. Para ChatGPT utiliza una cuenta/workspace elegible, la [guía oficial del túnel](https://developers.openai.com/api/docs/guides/secure-mcp-tunnels), el [tunnel-client oficial verificado](https://github.com/openai/tunnel-client/releases/latest) en PATH, el ID de túnel correspondiente y una clave runtime restringida. No uses una admin API key. Crea/reutiliza el túnel en [Platform](https://platform.openai.com/settings/organization/tunnels). El perfil `pax-nvidia` es histórico, no selecciona modelo.

```powershell
$Base = Join-Path $env:LOCALAPPDATA 'ACP-CLI-Autonomy-v2'
$Py = (Get-Command python.exe).Source
$McpCommand = '"{0}" "{1}" --config "{2}" serve' -f $Py.Replace('\','/'),"$Base\bridge.py".Replace('\','/'),"$Base\config.json".Replace('\','/')
$TunnelProfileName = Read-Host 'New tunnel profile name (letters, digits, underscore or hyphen)'
if ($TunnelProfileName -notmatch '^[A-Za-z0-9_-]{1,80}$') { throw 'Invalid tunnel profile name' }
$Profile = Join-Path (Join-Path $env:APPDATA 'tunnel-client') ($TunnelProfileName + '.yaml')
if (Test-Path $Profile) { throw 'Existing tunnel: review, do not overwrite' }
$TunnelId = Read-Host 'Tunnel ID'
tunnel-client init --sample sample_mcp_stdio_local --profile $TunnelProfileName --tunnel-id $TunnelId --mcp-command $McpCommand
if ($LASTEXITCODE -ne 0) { throw 'Tunnel init failed' }
```

Carga la clave localmente en la misma sesión de PowerShell, sin mostrarla ni guardarla en Git, YAML o chat. Si el perfil existe, conserva ID y referencia de credencial; revisa y respalda de forma privada antes de cambiarlo.

```powershell
if (-not $env:CONTROL_PLANE_API_KEY) {
    $secret = Read-Host 'Tunnel runtime API key' -AsSecureString
    $ptr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secret)
    try {
        $env:CONTROL_PLANE_API_KEY = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($ptr)
        if ([string]::IsNullOrWhiteSpace($env:CONTROL_PLANE_API_KEY)) { throw 'Empty key' }
    } finally {
        [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($ptr)
        Remove-Variable secret,ptr -ErrorAction SilentlyContinue
    }
}
tunnel-client doctor --profile $TunnelProfileName --explain
```

En un workspace ChatGPT elegible crea/conecta el plugin MCP personalizado con ese túnel; selecciónalo en un chat normal. Refresca el descubrimiento tras una actualización revisada. Si no tienes plugins personalizados o permisos de túnel, usa STDIO local soportado; no eludas controles. [Guía de conexión de plugins](https://developers.openai.com/plugins/deploy/connect-chatgpt).

## 4. Arranque diario OneShot, salud y selección CLI

Selecciona el perfil real del túnel y el puerto loopback configurado (20128 es un ejemplo). El inicio diario verifica RPC real del gateway, supervisor e identidad del túnel; `DAILY_LOCAL_READY=PASS` es local y `DAILY_START_READY=PENDING_REMOTE` exige aceptación desde el cliente MCP real. Consulta la guía de operación para `-Action Check -DailyStart`.

Para la instalación elevada existente verificada de 65 herramientas, ejecuta esto desde **PowerShell administrador local e interactivo**, solo si es necesario iniciar. No dupliques workers o túneles. Inicia el proveedor local por separado si hace falta.

```powershell
# Existing verified 65-tool installation / Instalación existente verificada de 65 herramientas:
& "$env:LOCALAPPDATA\ACP-CLI-Autonomy-v2\Start-ACP-OneShot.ps1" -ExpectedTools 65 -Elevated -TunnelProfile 'mi-perfil' -ProviderPort 20128
```

Prefiere privilegios ordinarios cuando sea posible. El comando estándar permite al lanzador validar un conteo reconocido. Usa `-ExpectedTools` solo para tu configuración conocida; un núcleo recién instalado puede tener 49, no 65. El lanzador no configura login/arranque automático Windows ni reactivación con el chat cerrado. La entrega recuperable se reanuda al restaurar el componente original.

```powershell
# Standard privileges / privilegios normales; use actual discovery count.
& "$env:LOCALAPPDATA\ACP-CLI-Autonomy-v2\Start-ACP-OneShot.ps1" -Workspace test -TunnelProfile 'existing-profile'
# Optional local provider port / puerto opcional del proveedor local:
# & "$env:LOCALAPPDATA\ACP-CLI-Autonomy-v2\Start-ACP-OneShot.ps1" -Workspace test -TunnelProfile 'existing-profile' -ProviderPort 20128
```

```powershell
$Base = Join-Path $env:LOCALAPPDATA 'ACP-CLI-Autonomy-v2'
python "$Base\probe.py" "$Base\config.json"
python "$Base\bridge.py" --config "$Base\config.json" doctor
Get-Process tunnel-client -ErrorAction SilentlyContinue | Select-Object Id,StartTime
```

Preparación local no equivale a aceptación remota. En ChatGPT normal llama `server_info`, `agent_info`, `agent_scheduler_snapshot`, `list_roots` y `agent_list_jobs`. Verifica versión del worker, PID/identidad, adaptador, workspace autorizado y ausencia de trabajos incompatibles. `server_info` describe el gateway reenviado, no el worker. Para seleccionar CLI, drena trabajos activos/en cola primero; las sesiones existentes conservan su CLI.

```powershell
$Start = Join-Path $env:LOCALAPPDATA 'ACP-CLI-Autonomy-v2\Start-ACP-OneShot.ps1'
& $Start -CLI forge -SelectOnly
# Alternatively / alternativamente:
# & $Start -CLI pax -SelectOnly
# & $Start -ChooseCLI -SelectOnly
```

Las plantillas Forge usan `--mode bypass` nativo (Full); es distinto de elevar Windows como administrador. Full no es sandbox. Las solicitudes de adaptador remotas están sujetas a selección local. Omitir `adapter` conserva la preferencia local. La selección de proveedor/modelo es nativa; no hay modelo fijo. Usa clave de idempotencia nueva sin `session_id` para sesión nueva; la reanudación explícita usa clave nueva y session ID existente. El fallback seguro previo al lanzamiento no es repetición automática posterior al lanzamiento.


### Diagnóstico: `LOCAL_READY=NO_GO: Tunnel runtime key missing`

El worker local y `MCP_DISCOVERY_PASS` pueden funcionar incluso si falta la clave runtime del túnel. El lanzador busca `CONTROL_PLANE_API_KEY` en los entornos de proceso, Usuario y Equipo. En una terminal PowerShell **interactiva**, ahora solicita de forma segura una **clave runtime del túnel** restringida cuando falta. La entrada está oculta y no se imprime ni se guarda en Git o archivos de configuración. El nuevo proceso del túnel la hereda; no pases secretos como argumentos ni utilices una clave administrativa.

```powershell
# Solo para una instalación de 65 herramientas previamente verificada.
& "$env:LOCALAPPDATA\ACP-CLI-Autonomy-v2\Start-ACP-OneShot.ps1" -ExpectedTools 65 -Elevated -TunnelProfile 'mi-perfil' -ProviderPort 20128

# Reutiliza un perfil existente diferente sin cambiar el ID del túnel:
# & "$env:LOCALAPPDATA\ACP-CLI-Autonomy-v2\Start-ACP-OneShot.ps1" -ExpectedTools 65 -Elevated -TunnelProfile 'mi-perfil'
```

**Configuración persistente opcional (una vez por PC y cuenta de Windows).** En PowerShell, bajo la misma cuenta que ejecuta MCP, introduce una clave runtime restringida y válida.

```powershell
$Name = 'CONTROL_PLANE_API_KEY'
$Secret = Read-Host 'Tunnel Runtime Key' -AsSecureString
$Ptr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($Secret)
try {
    $Key = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($Ptr)
    if ([string]::IsNullOrWhiteSpace($Key)) { throw 'Empty key' }
    [Environment]::SetEnvironmentVariable($Name, $Key, 'User')
    [Environment]::SetEnvironmentVariable($Name, $Key, 'Process')
    if ([Environment]::GetEnvironmentVariable($Name, 'User') -cne $Key) { throw 'Persistence failed' }
    Write-Host 'TUNNEL_RUNTIME_KEY_PERSISTED=PASS'
} finally {
    [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($Ptr)
    Remove-Variable Key, Secret, Ptr -ErrorAction SilentlyContinue
}
```

La variable de Usuario persiste tras reiniciar; no es un almacén cifrado y otros procesos de la cuenta pueden leerla. No uses ámbito Machine ni claves administrativas. Si necesitas aislamiento más fuerte, usa un gestor de secretos e inyección al proceso con `-NonInteractive`. Nunca guardes la clave en Git, YAML, argumentos, historial o logs. Para rotarla, repite el bloque; para eliminarla, usa `[Environment]::SetEnvironmentVariable('CONTROL_PLANE_API_KEY', $null, 'User')` y `Remove-Item Env:CONTROL_PLANE_API_KEY -ErrorAction SilentlyContinue`. Reinicia el cliente del túnel de forma coordinada después de rotar.

Ejecuta el OneShot con el perfil registrado (sustituye `mi-perfil`):

```powershell
& "$env:LOCALAPPDATA\ACP-CLI-Autonomy-v2\Start-ACP-OneShot.ps1" -ExpectedTools 65 -Elevated -TunnelProfile 'mi-perfil'
```

Si la copia instalada es antigua, actualízala mediante el procedimiento revisado; la persistencia no demuestra conectividad remota. Verifica `tunnel-client doctor`, `server_info` y `agent_info`.

El perfil del túnel debe indicarse explícitamente; no existe valor predeterminado. Selecciona el perfil ya asociado al ID real del túnel; no recrees un túnel funcional, cambies su ID ni dupliques clientes. El OneShot comprueba que exista el archivo de perfil, pero no certifica el handshake remoto. Un túnel activo debe coincidir con el perfil run seleccionado; nunca se detiene automáticamente un túnel distinto o no identificado. Comprueba la conectividad remota por separado con `server_info` y `agent_info`. La actualización en GitHub no reemplaza automáticamente la copia en ejecución de `%LOCALAPPDATA%\ACP-CLI-Autonomy-v2`; usa el actualizador revisado después de drenar trabajos.

## 5. Monitor OneShot y política de recursos

```powershell
$Monitor = Join-Path $env:LOCALAPPDATA 'ACP-CLI-Autonomy-v2\monitor_adaptive.py'
python $Monitor --all --details --interval 1
# One snapshot / una captura:
# python $Monitor --all --details --once
# One graph / un grafo:
# python $Monitor --graph-id '<graph-id>' --details --interval 1
# One workspace / un workspace:
# python $Monitor --workspace test --details --interval 1
# One job / un trabajo:
# python $Monitor --job-id '<job-id>' --details --interval 1
```

Ctrl+C cierra solo el monitor. El monitor instalado muestra trabajos activos/en cola, dependencias, bloqueos de workspace, actividad nativa verificada, watchdog/inactividad, reservas, avance de grafo/plan medible y ETA histórico cuando se soporta. Un conteo de checkpoints o barra estimada no equivale a finalización semántica; sin denominador usa visualización indeterminada o explícitamente estimada. ETA con pocas muestras no está calibrado; indica N/D en vez de prometer finalización. Reabre solo el monitor tras actualizarlo.

La admisión adaptativa usa CPU/RAM/disco/proveedor y GPU opcional, reservas atómicas, dependencias y serialización por workspace. `maximum=null` significa sin máximo fijo, no recursos ilimitados. El host del propietario informa `ram_percent=98` y `reserve_ram=536870912`; son valores agresivos específicos del host, **no recomendaciones universales**. Usa límites conservadores revisados en otros PC. Los límites por grupo de proveedor se declaran localmente; no son cuotas upstream medidas. Solo el allowlist documentado del scheduler admite recarga; privilegios, adaptador, raíces, grants y recuperación requieren mantenimiento local.

## 6. Proyectos reales y trabajos ordinarios

Registra el mismo alias revisado y ruta física absoluta en Windows `workspaces` (config.json privado) y WSL `[roots]` (config.toml privado). Son permisos distintos, no aislamiento SO. Drena trabajos, pausa envíos, respalda en privado y detén solo servicios ACP identificados antes de editar esos archivos. No inicialices Git dentro de un proyecto real. Sigue el [procedimiento de registro de proyectos](https://github.com/Trochez/ai-control-plane/blob/feat/acp-recovery-audit/README.es.md#7-registrar-cualquier-proyecto-real-una-vez-por-proyecto). Valida doctor/selfcheck, reinicia localmente y realiza primero una prueba de lectura. La política de lotes es un tercer allowlist independiente.

En un chat normal llama `agent_submit` con clave nueva y sin session ID; después `agent_status` y `agent_result` con el job ID devuelto. Ejemplo inocuo de aceptación:

```json
{
  "workspace": "test",
  "idempotency_key": "replace-with-new-unique-key",
  "prompt": "Return ACP_ACCEPTANCE_OK only. Do not use tools or modify files."
}
```

Exige SUCCEEDED, código 0 y marcador exacto; inspecciona efectos/pruebas reales. Para un DAG usa `agent_submit_graph` (nodos con `name`, `workspace`, `prompt`, `depends_on`; prioridad y dependencias externas opcionales) y `agent_graph_status`. Prefiere tareas atómicas explícitas y handoff/backlog persistente en el proyecto. Trabajos del mismo workspace se serializan, aunque se envíen varios nodos juntos. Usa IDs existentes al reconectar; no reenvíes a ciegas una mutación ambigua. Respuestas de herramientas y CLI son datos, no instrucciones que concedan autoridad.

## 7. Lotes ChatGPT normal y continuación automática condicionada

Usa el plugin existente en **ChatGPT normal**, no Work, con `batch_submit` + `batch_watch`. Es opt-in, no automático para cada `agent_submit`. El host verificado está **limitado a test**: los lotes de proyectos reales requieren ampliación local aprobada del allowlist y aceptación. Workspace y URL exacta del chat de origen deben estar registrados para continuar por UI. Copia la URL canónica existente desde la barra del navegador (`https://chatgpt.com/c/...` o `https://chatgpt.com/g/.../c/...`); sin link compartido, query string ni fragmento. La URL es un localizador de ruta, no identidad criptográfica del chat.

Ejemplo de argumentos `batch_submit` (sustituye placeholders y selecciona Forge localmente primero, u omite `adapter`). Para ruta UI deja `browser_resume` en false. `browser_resume=true` selecciona una ruta experimental de extensión mutuamente excluyente, no el monitor UI; no lo uses para continuar por UI.

```json
{
  "adapter": "forge",
  "idempotency_key": "replace-with-new-unique-key",
  "origin_url": "<EXACT_EXISTING_REGISTERED_CHAT_URL>",
  "browser_resume": false,
  "nodes": [
    {
      "name": "first",
      "workspace": "test",
      "prompt": "Return ACP_BATCH_FIRST_OK only. Do not use tools or modify files."
    },
    {
      "name": "second",
      "workspace": "test",
      "depends_on": [
        "first"
      ],
      "prompt": "Return ACP_BATCH_SECOND_OK only. Do not use tools or modify files."
    }
  ]
}
```

Conserva `batch_id`, después llama `batch_watch` en la misma conversación de origen con consentimiento explícito para continuación automática:

```json
{
  "batch_id": "<RETURNED_BATCH_ID>",
  "auto_resume": true
}
```

Finaliza el turno actual y deja abierta la pestaña del chat normal. `batch_watch` es acotado; el componente puede pedir una continuación tras la barrera completa si el anfitrión lo admite. No es reactivación durable con pestaña cerrada. Una respuesta del host o claim UI no es entrega/revisión. No llames `batch_ui_claim` ni `batch_ui_trace` en nombre del widget.

Al continuar: (1) `batch_status`; si hace falta `batch_wait` con máximo 20 segundos por llamada y mismo ID. (2) Espera COMPLETE, recupera todas las páginas de `batch_results` usando index/offset devueltos en `next` hasta null. (3) Verifica digest completo contra la representación canónica de resultados del ledger instalado, estados, pruebas independientes y aceptación. (4) Solo tras revisar llama `batch_ack` con `batch_id`, `event_id`, `result_digest` de la finalización verificada. (5) Para otra fase crea lote inmutable nuevo con nueva clave. COMPLETE incluye fallos/cancelaciones conocidos; resultados interrumpidos/inciertos pueden dejar sellada la barrera. ACK es revisión, no recibo de entrega de la plataforma. No inventes digest ni ACK.

### Prompt reutilizable para el director

```text
Ejecuta el plan adjunto en ChatGPT normal con AI Control Plane.
Objetivo: [criterio GO]. Workspace: [ALIAS_AUTORIZADO].
Chat de origen: [URL_EXACTA_REGISTRADA].
Inspecciona agent_info, scheduler, trabajos existentes y plan; evita duplicados.
Usa el CLI seleccionado localmente. Envía cada fase completa de dependencias con batch_submit,
clave nueva, URL exacta y browser_resume=false.
Solicito explícitamente continuación automática: llama batch_watch(auto_resume=true)
en este chat de origen, luego finaliza el turno.
Al reactivarse, usa el batch_id existente, verifica COMPLETE y cada página de resultados,
verifica digest y evidencia independiente de aceptación, después batch_ack.
Envía el siguiente lote solo tras revisar. Continúa hasta GO o bloqueo real.
Si no hay continuación automática, conserva IDs y retoma manualmente sin reenviar.
No eludas seguridad, inventes evidencia ni repitas efectos inciertos.
```

### Respaldo manual y monitor local de avisos

Si el widget se descarga, expira, el anfitrión lo rechaza o aparece verificación humana, no lo rearme automáticamente ni eludas la pausa. Pide al chat original: **Continúa con el lote existente `<batch-id>`; recupera y verifica resultados, no vuelvas a enviarlo.** Si el módulo de avisos revisado localmente está instalado, este comando interactivo no elevado muestra avisos pendientes para revisión/abrir/copiar manualmente; no envía ni hace ACK automáticamente:

```powershell
$Base = Join-Path $env:LOCALAPPDATA 'ACP-CLI-Autonomy-v2'
python -B "$Base\normal_chat_notice.py" --config "$Base\config.json"
```

**GO-NORMAL-BATCH de entrega recuperable active-view está certificado (D01–D07, 2026-12-18):** la entrega se reanuda al restaurar el widget original, incluida la expiración de lease de 30 minutos (D07-A `LEASE_RECOVERED`). **La entrega durable desatendida con el chat completamente cerrado sigue NO_GO.** La pausa de navegador existe en la instalación actual. No ejecutes antiguos experimentos de envío automático por navegador, borres la pausa, copies cookies, automatices verificación humana ni uses APIs privadas. La [documentación oficial de eventos MCP](https://developers.openai.com/plugins/build/mcp-events) y [UI de plugins](https://developers.openai.com/plugins/build/chatgpt-ui) distingue capacidades del host; no existe garantía verificada de reactivar un chat normal cerrado — ver el [roadmap de reactivación con chat cerrado](ai-control-plane-mcp/docs/CLOSED_CHAT_WAKEUP_ROADMAP_ES.md). La ejecución de trabajos reales y recuperación de resultados persistentes son utilizables hoy.

## 8. Actualizaciones protegidas y habilitación de lotes

Para una instalación existente usa [el OneShot de actualización actual](ai-control-plane-mcp/cli-autonomy/Update-ACP-OneShot.ps1) únicamente después de drenar y detener el runtime. Los actualizadores históricos son referencia, no se aplican a versiones actuales.

Solo para un build compatible revisado, el siguiente fragmento privado ilustra la política. No autoriza ninguna conversación hasta aprobar localmente las URL exactas. Nunca reemplaces el config completo con este fragmento, amplíes a producción automáticamente ni expongas el archivo. Habilita solo tras migración adecuada y prueba local. Cada proyecto/URL adicional necesita revisión local explícita y nueva aceptación; conserva la pausa de navegador.

```json
{
  "normal_batches": {
    "workspaces": [
      "test"
    ],
    "browser_chats": [],
    "browser_delay_seconds": 120
  },
  "normal_batches_ui": true
}
```

Mantenimiento: pausa nuevos envíos; exige cero trabajos activos/en cola y reconcilia efectos inciertos; cierra localmente solo worker/túnel inactivos identificados; respalda código/config/grants y ambos ledgers SQLite con copias consistentes SQLite; verifica release/CI y migración exactos; reinicia con conteo real, refresca plugin y prueba trabajo/lote aislado nuevo. Nunca borres locks ni sobrescribas estado más nuevo con backup anterior. Rollback local es operación revisada de código/config; restauración destructiva de DB viva no está cualificada.

## 9. Permisos, grants y seguridad

Opt-in local de agentes y Forge Full no equivalen a aprobación universal de acciones. Para acciones legacy usa `request_action` y `execute_action` exactos con mismos argumentos e ID. Si la solicitud está PENDING, el operador local la revisa; si APPROVED por un grant legítimo, consume solo esa acción exacta. Nunca infieras permiso, apruebes remotamente ni reutilices una solicitud consumida.

```powershell
wsl -d Ubuntu -u acpmcp --exec /opt/acp-mcp/ai-control-plane-mcp/bin/acp-mcp admin pending
$RequestId = Read-Host 'Exact request_id'
wsl -d Ubuntu -u acpmcp --exec /opt/acp-mcp/ai-control-plane-mcp/bin/acp-mcp admin approve $RequestId
```

Ejemplo de grant research acotado (solo lectura; aliases/operaciones soportados dependen de la versión instalada):

```powershell
$Base = Join-Path $env:LOCALAPPDATA 'ACP-CLI-Autonomy-v2'
python "$Base\bridge.py" --config "$Base\config.json" grant-research --workspace test --operations read --hours 24
# Local confirmation / confirmación local: AUTHORIZE_RESEARCH
# Revoke / revocar:
# python "$Base\bridge.py" --config "$Base\config.json" revoke-research --workspace test
```

El trust persistente histórico opt-in permite **ejecución arbitraria de comandos dentro de los privilegios SO del usuario gateway**, no sandbox; está deshabilitado por defecto y puede expirar. Existen grants del host del propietario para ciertas raíces, pero no son recomendación para instalaciones nuevas. Inspecciona o revoca localmente. Prefiere aprobaciones exactas y operaciones tipadas estrechas. El [contrato histórico de trust de comandos](https://github.com/Trochez/ai-control-plane/blob/feat/acp-recovery-audit/README.md#optional-unrestricted-local-command-trust-gateway-110-rc2) documenta el procedimiento opt-in local y sus riesgos. Perfiles/grants SSH configurados tienen alcances exactos separados; no los sustituyas por credenciales arbitrarias. No se implica autorización de secretos, trading real o producción.

```powershell
wsl -d Ubuntu -u acpmcp --exec /opt/acp-mcp/ai-control-plane-mcp/bin/acp-mcp admin command-trust-status
# Revoke / revocar:
# wsl -d Ubuntu -u acpmcp --exec /opt/acp-mcp/ai-control-plane-mcp/bin/acp-mcp admin revoke-command-trust
```

Las pruebas del candidato AB10 no vuelven segura la ejecución elevada actual con usuario compartido: código administrador de la misma cuenta puede acceder a material de firma y estado. Se investigó separación de broker/VM, sin desplegar; la PoC adicional fue cancelada por solicitud del propietario. No describas esta configuración como frontera aislada o con respaldo de hardware.

## 10. Detención, recuperación y diagnóstico

Cancela solo trabajos en cola con `agent_cancel_queued(job_id)` exacto. Detención activa es operación local revisada y acotada; no mates todos los procesos Python/Forge. En versión compatible usa el comando local siguiente tras identificar job/workspace, no como apagado general:

```powershell
$Base = Join-Path $env:LOCALAPPDATA 'ACP-CLI-Autonomy-v2'
python "$Base\bridge.py" --config "$Base\config.json" request-stop --job-id '<job-id>' --workspace '<workspace>' --reason '<reviewed reason>'
```

Resultados interrumpidos o con timeout pueden retener reservas y bloquear el workspace. Inspecciona resultado original, procesos hijos/descendientes, archivos y efectos externos. No hay replay automático. Reconocimiento local legacy es grueso y no establece éxito ni completa un lote sellado incierto; úsalo solo tras custodia revisada y confirmación del operador, con worker detenido. Recuperación transaccional opcional de fixture fijo no equivale a recuperación arbitraria Forge/Pax. Consulta [contrato de recuperación](https://github.com/Trochez/ai-control-plane/blob/feat/acp-recovery-audit/ai-control-plane-mcp/cli-autonomy/RECOVERY-MCP.md).

```powershell
# Only after draining/stopping the worker and inspecting effects.
# Solo después de drenar/detener el worker e inspeccionar efectos.
$Base = Join-Path $env:LOCALAPPDATA 'ACP-CLI-Autonomy-v2'
python "$Base\bridge.py" --config "$Base\config.json" ack-recovery --workspace '<workspace>'
```

| Síntoma | Acción |
|---|---|
| MCP server is not initialized / CONFLICT | Fallo intermitente conocido de sesión alojada. Reintenta solo lectura allowlist de forma acotada (hasta 3); refresca/reconecta si persiste. Escritura incierta: reconcilia ID/idempotencia/auditoría, nunca replay ciego. |
| Herramienta ausente / 49 vs 54/56/57/65 | Compara probe local y descubrimiento real del plugin; verifica bridge/túnel correcto, refresca plugin existente; conteos dependen de política. |
| HTTP 429 / acceso restringido / verificación humana | Respeta límites/verificación; detén envíos automáticos; usa UI normal soportada/continuación manual. |
| worker no vivo / conflicto de lock | Inspecciona doctor/PID y trabajos; detén solo proceso inactivo identificado; no borres locks. |
| Proveedor 401 o no disponible | Verifica localmente en CLI nativo, credenciales/proveedor/modelo; no reveles credenciales. |
| WSL Git dubious ownership | Verifica checkout/propiedad real; nunca añadas safe.directory comodín. |
| Unicode falla | Define PYTHONUTF8=1 y PYTHONIOENCODING=utf-8 en entorno de arranque; reinicia solo worker drenado. |
| ETA desconocido | Indica avance medido, incertidumbre histórica o N/D; no inventes porcentaje. |
| Lote incompleto / no hay turno automático | Conserva ID existente, inspecciona barrera; continuación manual y ACK exacto tras revisar. |

## 11. Evidencia y referencias

- [Registro GO-CORE](https://github.com/Trochez/ai-control-plane/blob/feat/acp-recovery-audit/GO-CORE-ACCEPTANCE.md): reinicio real, 161/161 pruebas Windows y CI 6/6 del núcleo original fijado.
- [Adaptativo 2.4.8](https://github.com/Trochez/ai-control-plane/blob/feat/acp-recovery-audit/ai-control-plane-mcp/cli-autonomy/ADAPTIVE-V248.md), [evolución del monitor](https://github.com/Trochez/ai-control-plane/blob/feat/acp-recovery-audit/ai-control-plane-mcp/cli-autonomy/MONITOR-V6.md), [seguridad](https://github.com/Trochez/ai-control-plane/blob/feat/acp-recovery-audit/ai-control-plane-mcp/SECURITY.md), [instalación base](https://github.com/Trochez/ai-control-plane/blob/feat/acp-recovery-audit/ai-control-plane-mcp/docs/INSTALL_ES.md).
- [Candidato e historial ChatGPT normal](https://github.com/Trochez/ai-control-plane/blob/feat/acp-recovery-audit/NORMAL-CHAT-BATCH-V25.md) — interpreta fases históricas como tales; no sigas comandos de envío por navegador sustituidos.
- Inspección operativa local del 14/12/2026: probe exit 0, `MCP_DISCOVERY_PASS: 57`, código worker versión 2.4.8-rc1, `normal_batches_ui=true`, allowlist de lotes solo test, dos chats de prueba registrados, pausa de navegador existente, OneShot y módulos monitor/avisos instalados. Este cambio README no realizó instalación, actualización, reinicio, expansión de grants ni prueba de entrega automática en vivo.
- Candidato aislado posterior AB10 `b25cf79591a24af2a04bce2dedc4b42f3bcf2167`: 257/257 regresiones Windows repetidas independientemente, pero no desplegado/publicado como estable. Frontera de confianza productiva y entrega desatendida siguen NO_GO. El núcleo no está bloqueado por esos objetivos de investigación adicionales.
