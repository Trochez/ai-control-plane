# Estado del coordinador de migración ACP

El coordinador solo realiza prevalidación de código fuente. Si se proporcionan datos del lanzador, exige SHA-256 exacto, perfil explícito válido y exactamente un comando AST que coincida con la invocación nativa literal `tunnel-client.exe run --profile '<perfil>'`. Rechaza diferencias, perfiles dinámicos o invocaciones duplicadas. `-Apply` siempre falla de forma segura hasta certificar de manera independiente la carga específica de instalación, compatibilidad, plan de reversión y aceptación real en Windows. Las comprobaciones estáticas no establecen aceptación real.

`run_command` síncrono tiene tiempo límite y ruta de retorno de solicitud; ese límite no demuestra que se haya detenido un proceso externo. Los trabajos asíncronos tienen ID y ciclo independiente de estado/resultado/recuperación. No confunda uno con otro ni inicie duplicados tras un timeout sin revisar el estado del proceso/trabajo.
