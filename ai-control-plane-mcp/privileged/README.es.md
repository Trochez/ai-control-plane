# ACP Root Broker V1 — candidato experimental de la beta

[English](README.md)

**Alcance:** únicamente comprobar ejecución UID 0 y metadatos de instalación del gateway. No ejecuta comandos arbitrarios, no lee contenidos de archivos, no reinicia servicios. El gateway continúa como acpmcp (UID no root). No modifica la política de aprobación MCP; el comando debe usar una autorización existente o una aprobación exacta.

## Autorización local
Revisa ambos scripts y el hash fijado del payload. Desde una terminal interactiva local de Windows:
```powershell
# Ajustar la ruta al checkout real
wsl.exe -d Ubuntu -u root --exec /bin/bash /mnt/d/works/ai-control-plane/acp-github-sync-20261219/ai-control-plane-mcp/privileged/Install-ACP-Root-Broker-V1.sh install
```
Confirma la frase local solicitada. El instalador protege los archivos con propietario root, valida sudoers con visudo y autoriza exclusivamente dos argumentos exactos para acpmcp. No se habilita sudo general ni acceso remoto root ilimitado. No usar con un gateway expuesto a redes no confiables. La regla permanece hasta revocación local; no sustituye las autorizaciones MCP temporales.

## Certificación
Mediante una solicitud MCP exacta aprobada, ejecutar únicamente:
```sh
/usr/bin/sudo -n /usr/local/libexec/acp-root-broker-v1 identity
/usr/bin/sudo -n /usr/local/libexec/acp-root-broker-v1 gateway-metadata
```
Verificar UID 0, salida no sensible, exclusividad de comandos, y que cualquier argumento adicional es rechazado. No interpretar esto como root absoluto. Estado: pruebas de contrato aisladas 4/4 PASS; pruebas MCP reales 4/4 PASS (UID 0, metadatos, rechazo sin privilegios y argumento extra); SHA-256 instalado coincide con el fijado. Pruebas de ciclo de autorización aisladas 6/6 PASS. No se modifican permisos ni estado de producción en las pruebas.

## Revocación
Ejecuta el mismo instalador local con `revoke` y confirma la frase indicada. Se retira la regla gestionada; el ejecutable solo se elimina si coincide con el hash fijado. No se revocan otras reglas sudo.

## Reactivación de ChatGPT cerrado
No forma parte de este broker. El mecanismo recuperable requiere restaurar el widget original; los eventos oficiales requieren elegibilidad de la conversación y una prueba real.
