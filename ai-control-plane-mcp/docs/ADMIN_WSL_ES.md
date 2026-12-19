# ACP WSL — operaciones administrativas (Root Broker V1)

[English](ADMIN_WSL_EN.md) | [Root broker](../privileged/README.es.md) | [Operación](OPERATIONS_ES.md)

**Fecha:** 2026-12-19 · **Distribución:** v0.0.1-beta.1 · **Gateway:** 1.1.0-rc3 (acpmcp, UID 1001)

Esta guía documenta las operaciones administrativas de WSL disponibles mediante el **Root Broker V1**: un ejecutor local de alcance fijo que permite al gateway (usuario `acpmcp`) ejecutar exactamente dos diagnósticos de lectura como root, sin shell arbitraria, sin acceso a contenidos de archivos y sin modificar la política de aprobación MCP.

## 1. Alcance y límites

| Propiedad | Valor |
|---|---|
| Operaciones permitidas | `identity`, `gateway-metadata` |
| Ejecución | UID 0 (root), solo vía `sudo -n` desde `acpmcp` |
| Shell arbitraria | **No** — el broker rechaza cualquier argumento distinto de los dos fijos |
| Lectura de archivos | **No** — solo metadatos (`stat`) de tres rutas fijas del gateway |
| Reinicio de servicios | **No**|
| Sustitución de autorizaciones MCP | **No** — los grants temporales y aprobaciones exactas siguen vigentes |
| Red de exposición | Solo loopback local; nunca exponer el gateway a redes no confiables |

El broker **no** es root absoluto ni un sandbox. No elimina la necesidad de aprobación para operaciones privilegiadas reales; solo habilita dos comprobaciones de diagnóstico.

## 2. Estado de instalación (verificado 2026-12-19)

| Componente | Estado |
|---|---|
| `/usr/local/libexec/acp-root-broker-v1` | Instalado, root:root, 0755, hash `7348f033…cb049d` |
| `/etc/sudoers.d/acp-root-broker-v1` | Instalado, root:root, 0440, validado con `visudo -c` |
| Cuenta gateway | `acpmcp` UID 1001 (no root) |
| Proceso gateway | `python -m acp_mcp serve stdio` como `acpmcp` |

## 3. Certificación (evidencia real 2026-12-19)

Verificada mediante solicitudes MCP reales con el grant local existente tras instalación interactiva:

| Prueba | Comando | Resultado |
|---|---|---|
| Identidad root | `sudo -n /usr/local/libexec/acp-root-broker-v1 identity` | `ACP_ROOT_BROKER_V1 identity uid=0` — **PASS** |
| Metadatos gateway | `sudo -n /usr/local/libexec/acp-root-broker-v1 gateway-metadata` | `uid=0` + `stat` de `/opt/acp-mcp`, `/opt/acp-mcp/ai-control-plane-mcp` y `bin/acp-mcp` — **PASS** |
| Rechazo de argumento extra | `… identity extra` | `sudo: a password is required` (regla no coincide) — **PASS** |
| Ejecución sin privilegios | broker identity sin sudo | código 77, DENIED: root required — **PASS** |

**Veredicto: GO-WSL-ADMIN-OPS — PASS.** Las dos operaciones privilegiadas específicas están certificadas con ejecución root real mediante el broker, sin modificar el gateway activo ni sus autorizaciones.

## 4. Uso diario

### 4.1 Verificación rápida (sin MCP)

```bash
wsl.exe -d Ubuntu -- bash -lc \
  "sudo -n -u acpmcp /usr/bin/sudo -n /usr/local/libexec/acp-root-broker-v1 identity"
```

Salida esperada: `ACP_ROOT_BROKER_V1 identity uid=0`.

### 4.2 Metadatos de instalación del gateway

```bash
wsl.exe -d Ubuntu -- bash -lc \
  "sudo -n -u acpmcp /usr/bin/sudo -n /usr/local/libexec/acp-root-broker-v1 gateway-metadata"
```

Salida esperada: línea `uid=0` seguida de tres líneas `stat` (tipo, propietario, grupo, modo) de las rutas del gateway.

### 4.3 Mediante MCP (autorización exacta)

Con una solicitud MCP aprobada localmente, ejecutar únicamente:

```sh
/usr/bin/sudo -n /usr/local/libexec/acp-root-broker-v1 identity
/usr/bin/sudo -n /usr/local/libexec/acp-root-broker-v1 gateway-metadata
```

Nunca añadir argumentos adicionales ni encadenar comandos.

## 5. Diagnóstico de fallos

| Síntoma | Causa probable | Acción |
|---|---|---|
| `sudo: a password is required` | La regla sudoers no coincide (argumento extra u operación desconocida) | Verificar que el comando sea exactamente uno de los dos fijos |
| `DENIED: root required` | El broker se ejecutó sin root | Usar `sudo -n` desde `acpmcp` |
| `DENIED: unknown operation` | Operación no soportada | Solo `identity` y `gateway-metadata` |
| `Unsafe parent directory` al reinstalar | Permisos de`/usr/local` o `/etc/sudoers.d` cambiaron | Corregir propietario root y modo sin escritura de otros antes de reinstalar |
| `Payload hash mismatch` | El payload no coincide con el hash fijado | No forzar; revisar la integridad del checkout |

## 6. Revocación

```powershell
wsl.exe -d Ubuntu -u root --exec /bin/bash /mnt/d/works/ai-control-plane/acp-github-sync-20261219/ai-control-plane-mcp/privileged/Install-ACP-Root-Broker-V1.sh revoke
```

Confirmar con `REVOKE_ACP_ROOT_BROKER_V1`. Se retira solo la regla gestionada; el ejecutable se elimina únicamente si su hash coincide con el fijado. Otras reglas sudo no se tocan.

## 7. Regresión integral (2026-12-19)

| Suite | Resultado |
|---|---|
| Gateway (`tests/test_gateway.py`) | 16/16 PASS |
| Bridge (`cli-autonomy/test_bridge.py`) | 10/10 PASS |
| Research policy (`cli-autonomy/test_research_policy.py`) | 10/10 PASS |
| MultiCLI (`cli-autonomy/test_multicli.py`) | 8/8 PASS |
| `compileall acp_mcp` | PASS |
| `acp-mcp selfcheck` | PASS |
| **Total** | **44/44 PASS** |

## 8. Seguridad

- El broker no expone la salida de comandos arbitrarios ni el contenido de archivos.
- La regla sudoers es de alcance exacto y sin contraseña, limitada a dos argumentos.
- No se publica ninguna credencial, ruta de estado real ni log del host.
- La confianza de comandos arbitrarios sigue siendo local, opt-in y acotada temporalmente; el broker no la sustituye.
