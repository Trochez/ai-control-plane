# v1.0.1 — corrección de escritura para archivos nuevos en WSL/DrvFs

La herramienta `write_file` utiliza `tempfile.mkstemp()` y `os.replace()` para escrituras atómicas. En v1.0.0 llamaba a `os.chmod()` sobre cada archivo temporal, incluido un archivo recién creado. En montajes Windows (`/mnt/c`, `/mnt/d`) ese `chmod` puede devolver `[Errno 1] Operation not permitted` aunque el archivo temporal se haya creado.

**Cambio:** para un destino nuevo (`expected_sha256 = ""`) ya no llama a `os.chmod()` porque `mkstemp()` solicita el modo 0600. Para reemplazar archivos existentes el `chmod` sigue siendo obligatorio para preservar el modo anterior, y falla de forma segura si el sistema de archivos no lo admite.

**Sin cambios en seguridad:** autorización local temporal por raíz, control SHA-256 optimista, política de rutas, denylist y auditoría. La configuración `~/.config/acp-mcp/config.toml` y el estado `~/.local/state/acp-mcp` no se incluyen en el ZIP y no se modifican al reemplazar el código.

**Limitación de DrvFs:** permisos POSIX pueden no corresponder a ACL de Windows. Si incluso la creación o `os.replace` se rechaza, se debe examinar la ACL de Windows y configuración WSL. No usar `chmod 777` o ejecutar el MCP como root como solución.

**Uso esperado:** `write_file` de archivo nuevo envía `expected_sha256: ""`. No debe enviar SHA del contenido. Los hashes de respuesta y los hashes antiguos para actualizar un archivo son conceptos distintos.

**Recomendación:** conservar copia del directorio v1.0.0, descomprimir v1.0.1 fuera de las raíces expuestas y ejecutar `install-local.sh` como `acpmcp` para regenerar el ejecutable. Volver a otorgar un permiso de escritura local temporal después de cualquier revocación.
