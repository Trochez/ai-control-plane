# Windows ACP 2.4.8-rc1 — instalación y operación vigentes

[English](WINDOWS_GO_EN.md) · [Evidencia de aceptación](../../GO-CORE-ACCEPTANCE.md) · [Backlog de mejoras](../../GO-ATOMIC-BACKLOG.md)

## 1. Versión cualificada y alcance

**GO-CORE: PASS, 8/8**, en el equipo Windows del propietario después del reinicio real del 8 de diciembre de 2026 (Colombia). Proxy y worker 2.4.8-rc1, esquema SQLite 8, monitor V7 y 49 herramientas combinadas con el gateway rc3 probado de 31 herramientas. Código cualificado: commit c3d4e12fad10f6a00a3f26d7a73f572c1c600b51 en feat/adaptive-scheduler-v3 (PR #5). Windows 161/161 pruebas, CI 6/6 en Python 3.11–3.13 (Windows/Linux), 24 archivos instalados coincidentes, 100 trabajos y 96 sesiones previos preservados. Forge remoto en sesión nueva y reanudada, y Pax seleccionado localmente en estado aislado, aprobados. Es el GO operativo local Windows, no una versión estable pública ni una certificación de todas las tareas históricas. Main y las ramas anteriores no equivalen a este candidato.

## 2. Instalación desde cero en Windows (una sola vez)

Usa Windows 10/11, WSL2 Ubuntu, Git, Python 3.11+ (3.12 probado) y un CLI nativo headless compatible. Instala WSL desde una terminal local de administrador si falta y reinicia si se solicita. Para el resto abre PowerShell normal nuevo. Instala Git/Python con sus instaladores oficiales o winget. Pax opcional: instala uv, ejecuta uv tool install pydantic-ai-pax y uv tool update-shell. Forge y Codex requieren sus propias distribuciones nativas verificadas. Configura y prueba el proveedor/modelo en el CLI; no se exige un proveedor concreto, GPU NVIDIA ni endpoint OmniRoute.

```powershell
$Source = Join-Path $HOME 'src\acp-v248'
git clone --branch feat/adaptive-scheduler-v3 --single-branch https://github.com/Trochez/ai-control-plane.git $Source
git -C $Source checkout --detach c3d4e12fad10f6a00a3f26d7a73f572c1c600b51
git -C $Source rev-parse HEAD
$Workspace = Join-Path $env:LOCALAPPDATA 'ACP-CLI-Test'
New-Item -ItemType Directory -Force $Workspace | Out-Null
git -C $Workspace init
wsl.exe -d Ubuntu --exec wslpath -a $Workspace
```

Usa un directorio fuente nuevo; no sobrescribas un checkout existente ni inicialices Git en un proyecto productivo existente. Anota la ruta WSL real. El instalador Windows espera Ubuntu, usuario acpmcp y /opt/acp-mcp/ai-control-plane-mcp/bin/acp-mcp. Para otro entorno revisa y adapta esas rutas explícitas, sin eludir validaciones.

En Ubuntu, como operador local autorizado para sudo, **solo para gateway nuevo**:

```bash
sudo apt update
sudo apt install -y python3 python3-venv git procps
id acpmcp >/dev/null 2>&1 || sudo useradd --create-home --shell /bin/bash acpmcp
sudo install -d -o acpmcp -g acpmcp /opt/acp-mcp
sudo -u acpmcp -H git clone --branch feat/adaptive-scheduler-v3 --single-branch https://github.com/Trochez/ai-control-plane.git /opt/acp-mcp
sudo -u acpmcp -H git -C /opt/acp-mcp checkout --detach c3d4e12fad10f6a00a3f26d7a73f572c1c600b51
sudo -iu acpmcp
cd /opt/acp-mcp/ai-control-plane-mcp
bash install-local.sh
nano ~/.config/acp-mcp/config.toml
```

Configura el alias test en la tabla [roots] existente con la salida exacta de wslpath. Conserva los demás valores predeterminados; no habilites acceso público, worker root, permisos generales ni secretos en Git. Consulta [configuración del gateway base](INSTALL_ES.md#3-configurar-raíces-y-permisos). Ejecuta ./bin/acp-mcp doctor y ./bin/acp-mcp selfcheck como acpmcp. Regresa a Windows. Si ya existe un gateway compatible (incluido el rc3 del propietario), consérvalo; no retrocedas a la versión de gateway de esta rama. Comprueba el gateway real y el conteo de herramientas.

```powershell
$env:PYTHONUTF8 = '1'
$env:PYTHONIOENCODING = 'utf-8'
$Autonomy = Join-Path $Source 'ai-control-plane-mcp\cli-autonomy'
$Base = Join-Path $env:LOCALAPPDATA 'ACP-CLI-Autonomy-v2'
if (Test-Path "$Base\config.json") { throw 'Instalacion existente: usar mantenimiento, no instalacion nueva' }
& "$Autonomy\install.ps1" -Workspace $Workspace -Alias test -DefaultAdapter forge -InstallDependencies -EnableAutonomousAgents
if ($LASTEXITCODE -ne 0) { throw 'Instalacion fallida' }
python "$Base\probe.py" "$Base\config.json"
python "$Base\bridge.py" --config "$Base\config.json" doctor
```

Si Forge no está en PATH, indica -ForgePath con su ejecutable absoluto real. Sustituye -DefaultAdapter pax para una instalación Pax cualificada localmente. Codex es opcional, fuera del GO de este host. El instalador ejecuta pruebas, valida opciones del CLI y selfcheck del gateway, exige activación explícita y rechaza una configuración existente. La concurrencia adaptativa es predeterminada (objetivo lógico mínimo 2, máximo null); -FixedWorkers activa el modo fijo anterior. Requiere psutil. No uses actualizadores históricos 2.2/2.3 para actualizar esta versión.

El probe valida descubrimiento y nombres esenciales. La combinación instalada rc3 tiene 49 herramientas; una variante rc2 puede tener otro conteo soportado. Registra el resultado real verificado, no fuerces 49 universalmente. 50 corresponde al perfil experimental fijo recuperable habilitado localmente, fuera del GO-CORE y desactivado. El descubrimiento no equivale a inferencia real.

## 3. Conexión remota y arranque OneShot

Para clientes STDIO locales, registra Python absoluto, bridge.py, --config, config.json absoluto y serve como argumentos separados, y ejecuta el worker por separado. STDIO local no necesita túnel.

Para ChatGPT remoto usa una cuenta/workspace elegible y la [guía oficial Secure MCP Tunnel](https://developers.openai.com/api/docs/guides/secure-mcp-tunnels). Instala el tunnel-client.exe verificado para Windows desde la distribución oficial, en PATH; crea o reutiliza el túnel deseado en Platform y una clave de ejecución restringida. Carga CONTROL_PLANE_API_KEY en privado en el entorno local, nunca en argumentos, Git, logs o chat. El nombre fijo del perfil pax-nvidia es histórico: no selecciona CLI ni modelo.

```powershell
$Base = Join-Path $env:LOCALAPPDATA 'ACP-CLI-Autonomy-v2'
$Py = (Get-Command python.exe).Source
$McpCommand = '"{0}" "{1}" --config "{2}" serve' -f $Py.Replace('\','/'),"$Base\bridge.py".Replace('\','/'),"$Base\config.json".Replace('\','/')
$Profile = Join-Path $env:APPDATA 'tunnel-client\pax-nvidia.yaml'
if (Test-Path $Profile) { throw 'Perfil existente: revisar y conservar, no sobrescribir' }
$TunnelId = Read-Host 'ID del tunel en Platform'
tunnel-client init --sample sample_mcp_stdio_local --profile pax-nvidia --tunnel-id $TunnelId --mcp-command $McpCommand
if ($LASTEXITCODE -ne 0) { throw 'Inicializacion del perfil fallida' }
tunnel-client doctor --profile pax-nvidia --explain
```

Antes de iniciar el túnel, carga la clave en la misma sesión local de PowerShell (si un mecanismo local confiable de credenciales aún no la proporcionó). Este ejemplo evita dejar la clave en el historial y no la persiste:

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
```

Para un perfil existente conserva la identidad del túnel y la referencia de credencial; revisa localmente el comando exacto Windows bridge serve y respalda privadamente el YAML si necesita cambios. Los ejemplos históricos de carga de credenciales están en [configuración del túnel](../../README.es.md#4-configurar-openai-secure-mcp-tunnel-una-vez-omitir-si-solo-stdio-local); utiliza la versión y conteo vigentes de esta guía.

Tras configurar, en el **host cualificado**, abre PowerShell local como administrador si worker/túnel aún no están activos:
```powershell
& "$env:LOCALAPPDATA\ACP-CLI-Autonomy-v2\Start-ACP-OneShot.ps1" -ExpectedTools 49 -Elevated
```
Omite -Elevated para privilegios normales; en otro equipo usa el conteo verificado por probe. El arranque elevado exige token real de administrador en terminal interactiva local. No dupliques worker/túnel. Inicia los servicios necesarios, no configura autoarranque/inicio de sesión Windows; disponibilidad local no implica aceptación remota. Inicia el proveedor local por separado si aplica. Refresca o reconecta el plugin MCP personalizado si la sesión anterior terminó o no está inicializada; verifica agent_info, agent_scheduler_snapshot si aparece, list_roots, grants y un trabajo nuevo con respuesta exacta. server_info reenviado identifica el gateway base, no la versión del worker Windows. Un esquema antiguo del conector puede omitir herramientas nuevas aunque el descubrimiento local sea correcto.

Tras conectar el plugin al mismo túnel, realiza una prueba real en workspace test. Llama primero agent_info y exige worker verificado, adaptador local correcto y ausencia de bloqueo. Envía una solicitud única (omite adapter para respetar la selección local), por ejemplo:

```json
{
  "workspace": "test",
  "idempotency_key": "replace-with-unique-acceptance-key",
  "prompt": "Respond only ACP_ACCEPTANCE_OK. Do not use tools, execute commands, read or write files."
}
```

Usa agent_submit y después agent_status y agent_result con el ID devuelto. Exige SUCCEEDED, código 0 y marcador exacto; comprueba efectos reales cuando corresponda. Para reanudación intencional usa la sesión devuelta, otra clave de idempotencia y una respuesta exacta inocua diferente. No cuentes detección de ejecutable, estado en cola o conexión TCP del proveedor como inferencia exitosa.

## 4. Uso diario, selección de CLI, concurrencia y monitor

En terminal local, sin trabajos activos ni pendientes, selecciona un adaptador registrado sin cambiar proveedor/modelo:
```powershell
$Start = Join-Path $env:LOCALAPPDATA 'ACP-CLI-Autonomy-v2\Start-ACP-OneShot.ps1'
& $Start -CLI forge -SelectOnly
# Alternativamente selecciona pax o usa -ChooseCLI -SelectOnly.
```
Omite -CLI al iniciar normalmente para conservar la selección local. El cliente remoto no puede forzar un adaptador ajeno a esa selección. Las sesiones conservan su adaptador; para reanudar intencionalmente usa nueva clave de idempotencia y el mismo session_id; omítelo para sesión nueva. Reutiliza la clave original únicamente para la solicitud idéntica. Las plantillas Forge usan explícitamente --mode bypass (Full) en sesiones nuevas/reanudadas: solo instrucciones y espacios confiables. Full no es sandbox ni elevación del SO. No existe aprobación automática universal ni concesión root remota arbitraria.

El scheduler adapta la concurrencia a CPU, RAM, disco, E/S opcional, proveedor y mediciones/reservas VRAM. Sin máximo fijo no significa admisión ilimitada. Los trabajos del mismo workspace siguen serializados; los recursos compartidos/exclusivos declarados y grupos de proveedor pueden limitar otros trabajos. Inventario VRAM por dispositivo opcional (AMD sysfs o NVIDIA NVML/nvidia-smi), conservador, sin afinidad estricta. Métricas requeridas desconocidas impiden admisión adaptativa. provider_groups opcional define presupuestos de concurrencia del operador, no cuotas medidas del modelo. Sin replay ciego tras lanzar un proceso; solo fallback seguro previo al lanzamiento o en trabajos posteriores.

Para un total explícito significativo usa agent_submit_graph (nodes/name/workspace/prompt/depends_on, idempotency_key única; prioridad y dependencias externas opcionales) y agent_graph_status. Ejemplo:
```json
{"idempotency_key":"example-graph-unique-001","nodes":[{"name":"first","workspace":"test","prompt":"Respond only STEP_ONE_OK; do not use tools."},{"name":"second","workspace":"test","prompt":"Respond only STEP_TWO_OK; do not use tools.","depends_on":["first"]}]}
```
En cualquier instalación nueva Windows, usa el monitor instalado:
```powershell
python "$env:LOCALAPPDATA\ACP-CLI-Autonomy-v2\monitor_adaptive.py" --all --details --interval 1
```
En el host cualificado del propietario también funciona el acceso existente:
```powershell
python "D:\works\ai-control-plane\Monitor-ACP-Adaptive.py" --all --details --interval 1
```
Usa --graph-id ID en lugar de --all para seguir un grafo; --once imprime un cuadro. Ctrl+C solo cierra el monitor. V7 muestra trabajos activos/pendientes, progreso explícito, actividad de recursos, bloqueos y ETA basado en evidencia o N/D. Unidades declaradas de plan son opt-in (progress_plan_enabled=true en un esquema reciente compatible, o progress_plan_workspaces configurado localmente); Pax pasó la cualificación, pero Forge no expone de forma fiable sus planes internos arbitrarios. El grafo explícito es la alternativa probada con Forge. Las llamadas a herramientas indican actividad, no completitud semántica; sin porcentajes globales inventados ni ETA garantizado. queue_eta_calibration.py es un reporte retrospectivo opcional de solo lectura, no una predicción prospectiva.

## 5. Instalación existente, autorizaciones y mantenimiento

Si ya utilizas el código v248 cualificado, **no reinstales, reinicies, sobrescribas config ni repitas las pruebas GO por aplicar esta documentación**. Para otra instalación o una anterior utiliza migración específica de versión revisada localmente: drena trabajos, pausa envíos, detén solo worker/túnel identificados e inactivos si es necesario, verifica hashes de código/configuración, respalda privadamente código/configuración/SQLite de forma consistente (API SQLite backup), conserva grants, sesiones y cola, comprueba versión instalada y CI del candidato, y cualifica la actualización. No hay actualizador universal entre versiones cualificado para todas las versiones anteriores. No copies solo bridge.py nuevo a un runtime antiguo. No restaures una base antigua sobre trabajos nuevos. Se probó rollback aislado de esquema, no restauración destructiva real. Mantén respaldos fuera de Git.

Los grants locales de investigación son restringidos y caducan; inspecciona research_grants y las aprobaciones del gateway. Los trabajos ordinarios requieren activación local, no aprobación general de acciones legacy. Mantén autorización de acción exacta o grants persistentes estrechos y revisados según [seguridad](../SECURITY.md). No concedas root remoto arbitrario ni eludas controles. Registra proyectos reales en configuración bridge y roots del gateway con servicios detenidos y rutas revisadas; no expongas home, raíz de disco, secretos, config/estado ni workspaces solapados.

La cancelación de cola utiliza agent_cancel_queued. La parada de un trabajo en ejecución utiliza comando local por ID exacto, identidad y motivo revisado:
```powershell
python "$Base\bridge.py" --config "$Base\config.json" request-stop --job-id "<job-id>" --workspace "<workspace>" --reason "<motivo revisado>"
```
Inspecciona posibles efectos externos y descendientes separados antes de reconocer un workspace bloqueado con ack-recovery. No reintentes a ciegas trabajos interrumpidos. El fixture transaccional fijo recuperó siete recibos únicos tras un fallo controlado; no es recuperación automática Forge/Pax. Consulta el [contrato de recuperación](../cli-autonomy/RECOVERY-MCP.md).

Solo los campos del scheduler incluidos en la lista permitida se recargan; cambios incompatibles requieren reinicio coordinado y recualificación. Consulta [detalles 2.4.8](../cli-autonomy/ADAPTIVE-V248.md) y [aceptación de arranque](../cli-autonomy/BOOT-QUALIFICATION.md). El GO real está en el [acta de ocho criterios](../../GO-CORE-ACCEPTANCE.md). Aislamiento online avanzado, afinidad GPU estricta, recuperación nativa arbitraria, reutilización automática de artefactos, ETA calibrado, ejecución macOS/root y versión pública estable siguen aplazados, no completados. En el host cualificado no se requiere ningún paso adicional para GO-CORE.
