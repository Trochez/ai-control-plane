# ACP v0.0.1-beta.1 — distribución MVP

**Candidato de worker silencioso:** consulta [inicio, migración, rollback y aceptación en Windows](BACKGROUND_WORKER_ES.md). No declares paridad sin CI y pruebas reales; el OneShot incluye `-VisibleConsoles` para diagnóstico explícito.


[English](BETA_EN.md) | [Operación](OPERATIONS_ES.md)

La etiqueta de distribución es independiente de las versiones del runtime: bridge/worker Windows 2.4.8-rc1, gateway WSL 1.1.0-rc3 y catálogo combinado cualificado de 65 herramientas. La beta no migra bases de datos ni agrega herramientas MCP. MCP Events es experimental, no una dependencia de Chat normal.

## Perfiles operativos
| Perfil | Worker Windows | Confianza de comandos gateway |
| --- | --- | --- |
| Standard | privilegios normales al iniciarlo en terminal normal | no cambia grants existentes |
| Elevated | terminal administrador local | no cambia grants existentes |
| Trusted | privilegios normales al iniciarlo en terminal normal | verifica raíces explícitas ya autorizadas |
| ElevatedTrusted | terminal administrador local | verifica raíces explícitas ya autorizadas |

El lanzador comprueba que el gateway opera con acpmcp no root. El gateway rechaza expresamente confianza de comandos arbitrarios como root; no se eluden universalmente las aprobaciones. Puede diagnosticarse root local WSL con -VerifyWslRoot en terminal interactiva; esto no prueba un gateway root. Forge elevado hereda privilegios del SO; los grants no son aislamiento ni sandbox.

## OneShot
Usa el script del checkout o la copia instalada cuando esté disponible:
```powershell
$Beta = "$env:LOCALAPPDATA\ACP-CLI-Autonomy-v2\Start-ACP-Beta-OneShot.ps1"
& $Beta -Profile Standard -Action Check
& $Beta -Profile ElevatedTrusted -Action Check -Roots ai_control_plane,p3r_research
# PowerShell administrador local, cuando necesites arrancar:
& $Beta -Profile ElevatedTrusted -Action Start -Roots ai_control_plane,p3r_research -TunnelProfile 'selected-profile'
```

En el primer inicio selecciona explícitamente un perfil verificado (o usa OneShot interactivo). Queda como selección ACP persistente; el inicio oculto no recurre a otro perfil instalado. Estado ausente/corrupto y desacuerdo se rechazan de forma cerrada. La disponibilidad local no equivale a conectividad MCP remota. `ProviderPort` puede omitirse cuando no hay puerto local de proveedor configurado. No se cambia ni duplica un túnel activo.
Si falta o caducó una autorización, el script se detiene. Para aceptar local e interactivamente raíces de confianza específicas:
```powershell
& $Beta -Profile Trusted -Action Enroll -Roots ai_control_plane -Minutes 480
```
El gateway imprime alcance y advertencia y solicita su frase de consentimiento. No hay renovación automática ni simulación de aprobación. Enroll no inicia el worker. Revocación:
```powershell
& $Beta -Action Revoke
```
Revocar exige confirmación local y no termina procesos desacoplados. Las aprobaciones específicas (SSH, borrado, Docker, planes, etc.) y grants de investigación no cambian. Nunca autorices alias no confiables. Standard/Elevated no elimina grants existentes. Prefiere privilegios normales cuando sea viable.

## Aceptación y límites restantes
MVP: delegación local durable, persistencia, revisión SHA-256/ACK, continuación recoverable_active_view al restaurar el widget original, recuperación del lease expirado, sin SLA máximo de entrega. Evidencias D01-D07 de alcance limitado; fallos históricos intactos. Gateway root con confianza arbitraria, ausencia universal de aprobaciones, reactivación con navegador cerrado y certificación integral de instalación en PC limpio quedan fuera. No repetir entregas inciertas.

Certificado 2026-12-19: operaciones administrativas WSL mediante Root Broker V1 (`identity`, `gateway-metadata` únicamente) — ver [ADMIN_WSL_ES.md](ADMIN_WSL_ES.md). Reactivación con chat cerrado sigue pendiente — ver [CLOSED_CHAT_WAKEUP_ROADMAP_ES.md](CLOSED_CHAT_WAKEUP_ROADMAP_ES.md).

Verificación beta Windows nativo: Check Standard/Trusted/ElevatedTrusted PASS; comprobación de grants existentes PASS; se rechazaron raíz desconocida y perfil incorrecto de inscripción. Cuenta gateway no root verificada; no se ejecutó inscripción, revocación, arranque, diagnóstico root ni reinicio de producción durante esta verificación. Pruebas previas de runtime: 28 bridge + 16 gateway PASS; CI anterior 3/3.
