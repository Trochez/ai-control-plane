# Adaptive core 2.4.0-rc1 / Núcleo adaptativo

## English

The native worker admits jobs transactionally based on CPU, available RAM, disk, conservative workload profiles and resource reservations. It creates a thread per admitted job, rather than a fixed-size executor. A minimum target of 2 is not a launch guarantee or a maximum. Unknown metrics deny adaptive admissions. Running jobs drain rather than being terminated on scale-down.

Enable the adaptive policy in the operator-owned config.json. Keep the legacy workers integer for compatibility with old running proxies; the new worker gives precedence to adaptive_scheduler:

```json
{
  "workers": 2,
  "adaptive_scheduler": {
    "enabled": true,
    "minimum": 2,
    "maximum": null,
    "cpu_percent": 85,
    "ram_percent": 80,
    "reserve_cores": 2,
    "reserve_ram": 4294967296,
    "reserve_disk": 2147483648,
    "up_cooldown": 10,
    "down_cooldown": 120
  }
}
```

Install psutil in the Python environment of the worker. The scheduler reloads resource policy every two seconds; changing mode requires restart. Keep operator authorization, grants and session rules. Default unknown workload costs are conservative estimates, not enforcement of individual OS resource usage. Same-workspace arbitrary CLI jobs are serialized. Optional workspace profile overrides must be chosen locally after qualification. GPU and provider budgets, full DAG/critical-path execution, universal monitor and complete recovery qualification are unfinished.

On native Windows, start the reviewed installation from a locally opened administrator PowerShell with Start-ACP-OneShot.ps1 -Workspace test -Elevated, after draining jobs and stopping the previous worker and tunnel. Do not grant unrestricted remote root access. Start-ACP-Root.sh is a separate, local-only Linux root gateway profile, not a qualified adaptive Linux worker deployment. Root in WSL does not grant Windows administrator privileges.

Normal reboot startup can reuse existing registered CLIs when pending jobs exist; explicit executable registration still needs a drained queue. Interrupted jobs require reconciliation before retries. The guarded deploy_adaptive_worker.py is a version-specific Windows upgrade from the known 2.3.0-rc1 hotfix; it checks hashes, elevation, process identity and idle queue, backs up DB/config/code and verifies a fresh heartbeat. It intentionally keeps the existing gateway running; reconnect to load the new bridge in a fresh proxy. Do not rerun the upgrade on a different source version.

Verify doctor fields: version 2.4.0-rc1, scheduler_mode adaptive, max_workers null, worker_alive true. A fresh local probe must report MCP_DISCOVERY_PASS. An existing old proxy may report old version and workers 2 until reconnect. Regression command:

```bash
python -B -m unittest test_adaptive_integration test_adaptive_graph test_adaptive_resources test_bridge test_research_policy test_multicli test_inactivity_watchdog test_worker_resilience
python -B accept_adaptive_native.py
```

Native acceptance uses real fixture subprocesses and host CPU/RAM/disk metrics, not production LLM concurrent throughput. This is a release candidate, not the full integral contract or a stable release.

## Español

El worker nativo admite trabajos de manera transaccional según CPU, RAM disponible, disco, estimaciones conservadoras de consumo y reservas. Crea un hilo por trabajo admitido sin límite fijo del ejecutor. El objetivo inicial de dos no es un máximo ni una garantía de admisión. Las métricas desconocidas impiden nuevas admisiones adaptativas; los trabajos activos finalizan sin ser cancelados por reducción de capacidad.

Configura el bloque adaptive_scheduler mostrado arriba en config.json, instalado y controlado localmente. El entero workers se mantiene por compatibilidad con proxies antiguos, pero no limita el nuevo worker adaptativo. Instala psutil en su intérprete Python. Las políticas de recursos se recargan cada dos segundos; cambiar de modo requiere reinicio. La concurrencia dentro de un mismo workspace se mantiene serializada para CLI arbitrarios sin aislamiento demostrado. Las estimaciones no constituyen cuotas del sistema operativo.

En Windows usa PowerShell abierto como administrador y Start-ACP-OneShot.ps1 -Workspace test -Elevated, con trabajos drenados y servicios anteriores detenidos. En Linux/WSL el script Start-ACP-Root.sh es un perfil local separado, no un despliegue adaptativo Linux cualificado; root WSL no equivale a administrador Windows. No conectar el perfil root local al túnel remoto.

El registro CLI ahora puede reutilizar la configuración existente cuando hay cola; cambios explícitos de ejecutable requieren drenaje. Los trabajos interrumpidos no se reejecutan a ciegas. El instalador de actualización Windows verifica hashes y permisos, respalda código/DB/config, conserva estado y verifica heartbeat. El proxy que ya estaba cargado conserva temporalmente la versión anterior: una nueva conexión carga el bridge actualizado. El worker adaptativo ya funciona independientemente del proxy antiguo.

Verifica doctor, probe y las pruebas anteriores. La concurrencia demostrada corresponde a fixtures independientes y métricas reales del host, no a un benchmark de seis inferencias simultáneas. Esta versión candidata no certifica todavía todo el contrato integral; faltan los gates de aislamiento, DAG, GPU/red/proveedor, recuperación, ETA y publicación estable.
