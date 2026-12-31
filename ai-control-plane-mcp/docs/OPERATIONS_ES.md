# ACP 2.4.8-rc1: operación y recuperación (19/12/2026)

Apply de migración no está certificado y el coordinador lo bloquea. No interprete una autoprueba de código fuente o una prevalidación correcta como aceptación de despliegue. El timeout de una solicitud síncrona `run_command` termina esa espera y no informa si se detuvo un proceso iniciado. Un trabajo asíncrono tiene su propio ID y ciclo de estado/resultado; inspecciónelo y recupérelo sin iniciar un duplicado.

**Candidato de worker silencioso:** consulta [inicio, migración, rollback y aceptación en Windows](BACKGROUND_WORKER_ES.md). No declares paridad sin CI y pruebas reales; el OneShot incluye `-VisibleConsoles` para diagnóstico explícito.


[Perfiles operativos beta](BETA_ES.md)

[English](OPERATIONS_EN.md) | [Instalación](INSTALL_ES.md) | [Seguridad](../SECURITY.md)

La versión incluye bridge nativo, scheduler, registro Forge/Pax, monitor V9, ledger de lotes, UI V5, diagnóstico temporal, guardia semántica V7 y Durable R1. El catálogo combinado observado es de 65 herramientas (31 gateway + 34 locales). El conteo depende de la política; una instalación nueva no habilita automáticamente el piloto de proyectos ni expone workspaces arbitrarios.

## Arranque diario

La comprobación opcional de aceptación es de solo lectura: inspecciona el estado instalado sin iniciar componentes ni autorizar acciones. Desde PowerShell 5.1, usa el punto de entrada aprobado absoluto:
```powershell
& "$env:LOCALAPPDATA\ACP-CLI-Autonomy-v2\Start-ACP-Beta-OneShot.ps1" -Action Check -DailyStart -ExpectedTools 65 -TunnelProfile 'existing-profile' -ProviderPort 20128
```
Inicia con `-Action Start -DailyStart -Profile Elevated` desde PowerShell Administrador local (o `-Profile Standard` sin elevación); usa `-Action Check -DailyStart` solo para comprobar. Indica el perfil real y el puerto loopback configurado explícitamente; 20128 es un ejemplo. El inicio usa el OneShot protegido existente para iniciar únicamente worker/túnel ausentes. El gateway stdio configurado se invoca mediante el bridge combinado, no mediante un servicio persistente inventado. La comprobación verifica el ejecutable WSL absoluto como acpmcp y el RPC real del gateway combinado, 65 herramientas, identidad del worker, supervisor único, Forge Full, puerto TCP configurado y perfil del túnel run seleccionado. No detiene ni duplica túneles con perfil distinto. No ejecuta comandos arbitrarios del proveedor ni autoriza acciones. `DAILY_LOCAL_READY=PASS` significa que pasaron los criterios locales, no inferencia, aceptación remota ni entrega durable real. `DAILY_START_READY=PENDING_REMOTE` requiere llamadas del cliente real y una prueba durable separada. Para aprobar una solicitud específica pendiente localmente usa `wsl.exe -d Ubuntu -u acpmcp --exec /opt/acp-mcp/ai-control-plane-mcp/bin/acp-mcp admin approve REQUEST_ID`; revisa los argumentos exactos antes de aprobar.

El primer inicio debe elegir explícitamente un perfil real; la selección validada se guarda de forma atómica en `tunnel-profile.json` y todos los lanzadores ACP ocultos consultan ese registro. Estado ausente/corrupto o discrepante falla cerradamente, sin recurrir a un perfil instalado. `ProviderPort` es opcional; `DAILY_LOCAL_READY=PASS` no certifica sesión remota ni destino requerido. No se detiene/reinicia el runtime ni se cambia tarea existente en esta migración.

En PowerShell administrador local interactivo, si se requiere ejecución elevada de confianza:
```powershell
& "$env:LOCALAPPDATA\ACP-CLI-Autonomy-v2\Start-ACP-OneShot.ps1" -ExpectedTools 65 -Elevated -TunnelProfile 'mi-perfil' -ProviderPort 20128
```
Prefiere privilegios normales cuando sea posible; omite -Elevated. ExpectedTools 0 permite conteos alternativos reconocidos. No dupliques workers ni túneles. La salud local no prueba el handshake remoto. Verifica server_info, agent_info, list_roots y una consulta inocua de sesión nueva.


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

El lanzador guarda atómicamente el nombre y la ruta del perfil indicado en `%LOCALAPPDATA%\ACP-CLI-Autonomy-v2\tunnel-profile.json`, después de validar el workspace y comprobar que exista el YAML del perfil. Es un registro de selección por usuario, no una copia de credenciales ni del YAML: no cambia el ID del túnel, no inicia un túnel ni demuestra conectividad remota. Nunca sobrescribe los archivos privados existentes. Para seleccionar otro perfil, vuelve a ejecutar OneShot con su valor explícito `-TunnelProfile`; verifica localmente el JSON guardado y, por separado, `server_info` y `agent_info`.

## Instalación desde cero
Sigue el README principal, instala el gateway WSL de la misma versión, crea la cuenta restringida, configura raíces locales y ejecutables Forge/Pax verificados, instala Python y psutil. Ejecuta cli-autonomy/install.ps1 con -Workspace, -Alias test, -DefaultAdapter forge, -EnableAutonomousAgents. La opción -EnableRecoverableBatches -ChatUrls requiere URLs canónicas exactas y consentimiento explícito. Configura el perfil privado correspondiente con clave local; nunca publiques claves. Para el piloto V7 específico se exige política local revisada (solo test, chat registrado, Forge, raíz ai_control_plane, id ACP-REAL-PILOT-20261215-v7); los artefactos fijados son locales y no se distribuyen: no habilites el piloto sin ellos. Una instalación en PC limpio aún no está certificada independientemente.

## Instalación existente
Ejecuta Update-ACP-OneShot.ps1 sin -Apply para comprobar hashes; drena trabajos, revisa lotes pendientes, detén worker/túnel localmente y ejecuta -Apply con confirmación. Conserva configuración y estado; restaura los archivos reemplazados en caso de error e imprime la ruta del respaldo. Solo actualiza Windows, no gateway WSL; verifica compatibilidad del gateway aparte. No uses los actualizadores incrementales anteriores; son referencias históricas, no instaladores independientes.

### Migrar un parche local de perfil de túnel
No ejecutes `install.ps1` sobre una instalación existente. Si un parche local establece un perfil predeterminado, conserva esos archivos y deja intactos el worker y el túnel activos hasta que se apruebe esta migración. Anota el nombre exacto del perfil validado localmente y confirma que exista `%APPDATA%\tunnel-client\<nombre>.yaml`; nunca copies ni publiques su contenido. En PowerShell local, ejecuta el actualizador fuente sin `-Apply` para validar el manifiesto y los scripts. Conserva de forma segura su `release-backup-*` (scripts de inicio y XML de tareas reemplazados), además del respaldo existente de configuración; no elimines `backup-profile-20261231-173456`. Pausa envíos, verifica cero trabajos RUNNING/PENDING y reconcilia reservas/entregas pendientes; solicita aprobación antes de detener cualquier runtime identificado. Solo durante la ventana aprobada, ejecuta el actualizador con `-Apply`, escribe la confirmación exacta `APPLY_ACP_65` y registra la ruta de respaldo. Debe dejar intactos `config.json`, estado/ledgers y YAML del túnel. Antes de reiniciar, registra explícitamente el perfil existente con el OneShot actualizado: `& "$env:LOCALAPPDATA\ACP-CLI-Autonomy-v2\Start-ACP-OneShot.ps1" -ExpectedTools 65 -TunnelProfile '<nombre-validado>'` (agrega `-Elevated` únicamente si el runtime aprobado existente lo requiere). Esto guarda atómicamente `tunnel-profile.json` y sustituye el valor predeterminado local por selección genérica por usuario. Verifica nombre/ruta JSON frente al YAML real y hashes instalados; revisa identidad de procesos/tareas antes de solicitar por separado un reinicio aprobado. Ante cualquier discrepancia, mantén detenido el runtime y restaura archivos/acciones de tareas desde el respaldo del actualizador; conserva config/estado y el respaldo original del parche. Nunca restaures una base antigua sobre estado vivo más reciente. No hace falta reiniciar Windows.

## Lotes
Preflight, despacho único con clave de idempotencia única, opt_in=true explícito y recoverable_active_view, URL original exacta. Finaliza el turno; restaura el componente original después de la interrupción (reabre/refresca si es necesario). Recupera batch_results hasta next=null; verifica digest independientemente; ACK una vez con Event ID y digest originales. COMPLETE o SUCCEEDED no implica éxito semántico. Nunca repitas despachos/entregas inciertos; reconcilia misma clave y lote existente. ACK confirma revisión, no éxito.

D01-D07 demostraron entrega recuperable de alcance limitado, incluida expiración de lease de 30 minutos (D07-A, LEASE_RECOVERED, resultado pendiente 43m29s), reapertura y recuperación con evidencias de reinicio/apagado. D07-B aprobó entrega pero falló la tarea Forge. Los NO-GO históricos por latencia permanecen históricos. No hay SLA máximo de latencia de entrega. Se requiere el widget original restaurado; no hay garantía de despertar navegador cerrado ni de duración ilimitada ni de autenticación del origen. MCP Events es experimental aislado, no instalado ni certificado en Chat normal.

[Root broker: administración acotada](ADMIN_WSL_ES.md)

## Seguridad y diagnóstico
Forge Full/elevado hereda privilegios del SO, usa solo trabajos/workspaces confiables. La confianza de comandos arbitrarios es local, opt-in, acotada temporalmente y no es sandbox. Consulta/revoca con la ayuda admin del gateway; conserva aprobación local por defecto para trabajos no confiables. Ante fallos transitorios de initialize reintenta salud de solo lectura con backoff; no repitas escrituras. Mantén config, estado, grants, credenciales y URLs privadas fuera de git. No expongas HTTP del gateway a Internet.
