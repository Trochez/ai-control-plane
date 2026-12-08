# ACP 2.4.1-rc1 — Adaptive graph scheduler / Scheduler adaptativo

## English

This release candidate extends the deployed adaptive worker core (see [ADAPTIVE-CORE.md](ADAPTIVE-CORE.md)). The worker has no fixed maximum when `adaptive_scheduler.maximum=null`. The minimum is a logical starting target, not a guaranteed slot count. CPU/RAM/disk reservations remain conservative estimates; they are not OS-enforced per-process quotas.

New install: run the reviewed `install.ps1 -Workspace <absolute-path> -EnableAutonomousAgents` from a locally opened PowerShell. Adaptive scheduling is the default; `-FixedWorkers` explicitly selects legacy fixed mode. Install psutil in the worker interpreter, or use `-InstallDependencies`. Start `Start-ACP-OneShot.ps1 -Workspace test -Elevated` from a local Administrator shell only after previous services are stopped and active jobs are drained. Do not connect a local root profile to a remote tunnel.

Existing installations: the version-specific `deploy_v241_worker.py` supports the exact tested 2.4.0-rc1 installation, validates hashes, elevation, idle worker identity, backs up config/code/SQLite, and verifies a fresh adaptive heartbeat. Do not rerun it against a different release. A fresh MCP stdio connection exposes 48 tools for the 31-tool gateway. Old already-loaded proxies may report the old version until reconnection. Never downgrade to a graph-unaware worker while graph jobs are pending.

Graph MCP tools:
- `agent_submit_graph`: one atomic graph submission with unique `idempotency_key`, array of nodes with `name`, `workspace`, `prompt`, optional `depends_on` (node names), `depends_on_jobs` (existing job IDs), `priority` (-100..100), optional active adapter. Fresh sessions only. Reusing the exact graph key returns its persisted state; changed content is rejected. Unknown dependencies, cycles and invalid workspaces are rejected. Failed prerequisites cancel descendants without executing them. Graph submission requires a fresh graph-capable worker heartbeat.
- `agent_graph_status`: persisted node states, dependency reasons, actual execution duration samples where available, conditional critical-path estimate only when evidence suffices. No fake completion percent.

Example:
```json
{"idempotency_key":"graph-example-001","nodes":[{"name":"prepare","workspace":"test","prompt":"Prepare a reviewed artifact"},{"name":"verify","workspace":"test","prompt":"Verify the prepared artifact","depends_on":["prepare"],"priority":10}]}
```

Local operator configuration (optional): `max_pending_jobs` controls queue storage, not concurrency (default 100, null removes fixed queue count while retaining estimated disk reserve check). In `adaptive_scheduler`, optional `provider_slots`, `max_disk_io_bps`, `max_network_bps` are positive integers or null; unknown required measurements deny admissions. For GPU profiles, optional native GPU telemetry uses NVML, Linux AMD sysfs or a known local nvidia-smi executable; absent data is unknown. It does not guarantee GPU device affinity. Provider rate limits trigger persisted adapter-level 10/30/90-second backoff and a single probe admission; already-running jobs are not replayed. Provider quotas and model selection remain local, not inferred from hardware.

Operator-owned `workspace_resources` can declare shared/exclusive `db:shared-id`, `resource:shared-id`, or absolute `path:<path>` keys. Known overlapping exclusive locks are acquired transactionally with job reservation. Interrupted/timeout jobs retain locks until local reconciliation. Example: `{"workspace_resources":{"a":[{"key":"db:common","mode":"exclusive"}],"b":[{"key":"db:common","mode":"shared"}]}}`. These are scheduling declarations, not a sandbox. Arbitrary elevated CLI jobs within one workspace stay serialized; separate workspaces are not security boundaries.

Monitor: `python monitor_adaptive.py --all --config /path/to/config.json --project-root /path/to/backlog` (Windows default config already supported). Run natively on the worker host, not from another OS against a live SQLite WAL file. Exact package percentage is documentary, tool events are activity, not completion. Unknown ETA is N/D.

Root Linux/WSL: `Start-ACP-RootWorker.sh` requires local interactive UID 0, reviewed root-owned code and Python environment under /opt/acp-cli-autonomy, separate private config and state under /root. No remote tunnel. WSL root is not Windows Administrator. The root launcher has passed syntax checks; real root execution has not been qualified on this host.

Tests: `python -B -m unittest discover -p 'test_*.py'`. Benchmark: `python -B benchmark_adaptive.py 2 4 8 16 32 64 --output benchmark.json`. Native Windows and WSL 76/76 regression tests passed on 2026-12-08. Benchmark is a real lightweight subprocess fixture, not LLM throughput. Remaining gates: true OS isolation for same-workspace arbitrary agents, richer checkpoint/recovery and ETA calibration, full provider/device quotas, portable root qualification, production Forge acceptance and full rollback/reboot qualification. This is a candidate, not a stable release.

## Español

Esta versión candidata extiende el núcleo adaptativo desplegado. `adaptive_scheduler.maximum=null` elimina el máximo fijo; el mínimo de 2 es un objetivo inicial, nunca un límite máximo. Las reservas CPU/RAM/disco son estimaciones conservadoras, no cuotas impuestas por el SO.

Instalación nueva: `install.ps1 -Workspace <ruta-absoluta> -EnableAutonomousAgents`. El modo adaptativo es predeterminado; `-FixedWorkers` activa expresamente el modo fijo. Instala psutil en el intérprete del worker o usa `-InstallDependencies`. Arranque elevado: PowerShell local como administrador, servicios anteriores detenidos y trabajos drenados, `Start-ACP-OneShot.ps1 -Workspace test -Elevated`. No conectar el perfil root local a un túnel remoto.

Actualización existente: `deploy_v241_worker.py` verifica los hashes de la instalación 2.4.0-rc1 cualificada, identidad y elevación del worker, cola vacía, respaldo de código/configuración/SQLite y heartbeat fresco. No usar para versiones diferentes. Un proxy MCP nuevo descubre 48 herramientas sobre gateway de 31; el proxy ya cargado conserva su versión hasta reconectar. Nunca retroceder a un worker que desconoce DAG mientras haya grafos pendientes.

`agent_submit_graph` crea en una sola transacción sesiones nuevas con dependencias internas o trabajos existentes, prioridades, clave idempotente y validación de ciclos. `agent_graph_status` devuelve estados persistidos, razones de espera y estimación de ruta crítica solo si hay datos comparables. Los descendientes de prerrequisitos fallidos se cancelan sin ejecutar. El ejemplo JSON de arriba aplica directamente.

`max_pending_jobs` controla almacenamiento de cola, no slots (100 por defecto; null elimina contador fijo conservando reserva estimada de disco). En el bloque adaptativo se pueden definir `provider_slots`, `max_disk_io_bps`, `max_network_bps`; cuando una métrica obligatoria es desconocida no se admite. La VRAM es opcional (NVML, AMD sysfs o nvidia-smi local), no garantiza afinidad por GPU. El circuito persistente de proveedor aplica espera 10/30/90 s por adaptador y una admisión de prueba; no reproduce trabajos ejecutados.

`workspace_resources` declara recursos compartidos/exclusivos de forma local. Los locks persisten tras interrupción hasta reconciliación local; las declaraciones no constituyen aislamiento de seguridad. Los agentes arbitrarios elevados dentro del mismo workspace siguen serializados.

Monitor nativo: `python monitor_adaptive.py --all --config /ruta/config.json --project-root /ruta/backlog`. No consultar simultáneamente el WAL desde otro SO. No confundir pasos del agente con progreso funcional. ETA desconocido = N/D.

Root Linux/WSL: `Start-ACP-RootWorker.sh` exige terminal local interactiva UID 0, código/entorno Python revisados bajo /opt/acp-cli-autonomy, configuración y estado privados separados bajo /root, sin túnel remoto. Validado sintácticamente, no ejecución root real cualificada. Root de WSL no concede administrador Windows.

Pruebas y benchmark: comandos anteriores. 76/76 Windows y 76/76 WSL el 8 de diciembre de 2026. El benchmark ejecuta subprocesos reales ligeros, no inferencias LLM. Quedan gates de aislamiento real, checkpoints/recuperación y ETA calibrada, cuotas completas, root, Forge y rollback/reboot. No es una versión estable.
