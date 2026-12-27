# Operación del worker Windows en segundo plano (candidato)

Esta implementación modifica el lanzamiento de infraestructura propia de ACP, no los contratos MCP, autorizaciones, versiones de Forge/Pax, registro de trabajos ni gateway WSL. El candidato no es una versión certificada hasta superar CI en Windows y pruebas reales de instalación, recuperación y primer plano. Un identificador de ventana principal igual a cero solo es una instantánea.

## Inicio y recuperación

- El OneShot normal inicia worker y túnel sin abrir consolas persistentes. Usa `-VisibleConsoles` expresamente si necesitas diagnóstico interactivo. Las preguntas por la clave de ejecución del túnel permanecen en la terminal del operador; ninguna credencial se guarda en argumentos de tareas.
- El punto de entrada fijo `Launch-ACP-Background.vbs worker` invoca directamente el Python fijado (`worker-python.path`) y el supervisor. No usa un lanzador de comandos arbitrarios ni omite la política de ejecución de PowerShell. El hijo worker usa `CREATE_NO_WINDOW` de Windows con flujos redirigidos. El supervisor mantiene un bloqueo de archivo del sistema operativo en el directorio de estado configurado y comprueba argumentos exactos del worker; el bloqueo existente del Bridge sigue siendo autoritativo para ejecutar trabajos. El supervisor reinicia un worker terminado tras 10 segundos. No reintenta trabajos interrumpidos ni omite la recuperación durable.
- El punto de entrada `tunnel` usa un envoltorio PowerShell oculto y el perfil seleccionado; las credenciales siguen sujetas al contrato de inicio seguro existente. Si el control de aplicaciones bloquea un script distribuido o Windows Script Host, revisa esa política localmente; no la desactives. CREATE_NO_WINDOW no controla aplicaciones gráficas de terceros ni descendientes que crean ventanas explícitamente.
- Solo para **instalación limpia**, añade `-EnableWorkerAutostart` a `install.ps1` para registrar una tarea de privilegios limitados al inicio de sesión del usuario actual. Requiere Windows Script Host y Python fijado. Añade `-ElevatedWorkerAutostart` únicamente desde una terminal local de Administrador explícita cuando sea necesario elevar. El instalador no registra silenciosamente inicio elevado. Inicia la tarea localmente o cierra y vuelve a iniciar sesión cuando sea seguro. El túnel sigue requiriendo el inicio normal aprobado; registrar la tarea no registra su clave ni perfil.
- Las tareas existentes `ACP-Worker-Elevated` y `ACP-Worker-Background` migran únicamente su acción; se conservan principal, nivel, trigger, configuración y habilitación anterior. La tarea histórica `ACP-Worker-Kick` permanece deshabilitada si lo estaba; si está habilitada, su arranque acotado solicita iniciar la tarea principal elevada habilitada en vez de lanzar otro worker independiente. No la habilites solo para diagnosticar un worker no saludable. El inicio de sesión y reinicio dependen de la configuración conservada.

## Instalación existente: comprobación, actualización y rollback

1. Recupera la revisión revisada y certificada (no un candidato sin revisión). En el árbol fuente ejecuta `ai-control-plane-mcp\cli-autonomy\Update-ACP-OneShot.ps1` sin `-Apply` para comprobar hashes y sintaxis.
2. Pausa envíos. Verifica cero trabajos en curso y pendientes, y revisa entregas pendientes. Respalda configuración, registros y perfiles de forma segura. Planifica recuperación si se perderá la conexión MCP; obtén aprobación local antes de detener nada.
3. Desde terminal local (Administrador para una tarea elevada existente), detén las tareas programadas ACP identificadas, supervisor, worker Bridge inactivo y túnel. Confirma que no queden lanzadores o túneles relacionados. No borres bloqueos, termines procesos Python arbitrarios ni interrumpas trabajos activos.
4. Ejecuta el mismo actualizador con `-Apply` y escribe la confirmación local. Deshabilita temporalmente las tareas ACP previamente habilitadas, rechaza acciones desconocidas o procesos activos, vuelve a verificar el cerco, respalda XML de tareas y código reemplazado, copia y verifica hashes del payload, migra solo las acciones y restaura la habilitación anterior. No sobrescribe configuración, estado, perfiles ni Python fijado. Si falta el pin, se crea desde el Python local. Ante errores intenta rollback; nunca sobrescribe estado desde backup. Si el rollback queda incompleto, mantén ACP detenido, revisa el backup informado y restaura los archivos y acciones específicos bajo supervisión local. No fuerces la habilitación de tareas desconocidas.
5. Reinicia con el OneShot verificado y el perfil de túnel existente; comprueba inventario real y conectividad remota. Verifica acciones/estado de tareas, PID/identidad del worker, adaptador predeterminado y pruebas aisladas reales Forge/Pax. Repite recuperación durable y verifica claim/ACK antes de declarar paridad.

## Diagnóstico

```powershell
Get-ScheduledTask -TaskName 'ACP-Worker-*' | Select-Object TaskName,State
Get-ScheduledTask -TaskName 'ACP-Worker-*' | ForEach-Object {
    $_.Actions | Select-Object Execute,Arguments
}
```

Consulta diagnósticos locales en el directorio de estado configurado: `worker-supervisor.jsonl`, `worker-guardian.out.log`, `worker-guardian.err.log`, archivos `.log.previous` de ejecución anterior y `tunnel-background.log`. Trata los logs como datos privados; redacta secretos y prompts antes de compartirlos. El supervisor registra PID y código de salida, no credenciales. Los diagnósticos de trabajos se mantienen en su registro. Si falla el inicio, comprueba primero Python fijado y soporte WSH; usa la opción explícita de consola para diagnosticar. Kick deshabilitada no es un fallo si el supervisor principal está saludable.

## Aceptación

CI prueba flags de consola Python, flujos/código de salida, reinicio de fixture real con supervisor único y lanzamiento WSH Windows en una ruta con espacios. Los resultados de fixtures no certifican el MCP real. Para aceptación real correlaciona eventos Win32 fuera de contexto de primer plano y creación/visibilidad de ventanas principales con la ascendencia de procesos ACP en reposo, ejecutando Forge y adaptadores soportados, recuperación y tras inicio de sesión/reinicio real. Mantén una aplicación común en primer plano y, con la participación del usuario, repite con Overwatch; no inyectes código en el juego. Captura conteos de eventos e interrupciones atribuibles, catálogo de herramientas, identidad, digests, claims y ACKs. No declares ausencia de pérdida de foco o paridad real solo con CI o MainWindowHandle=0.
