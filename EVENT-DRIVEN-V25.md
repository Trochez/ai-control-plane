# ACP 2.5 — event-driven delegation / Delegación reactiva

> **Scope update:** the owner requires ordinary ChatGPT chat only. [NORMAL-CHAT-BATCH-V25.md](NORMAL-CHAT-BATCH-V25.md) supersedes the Work-dependent target for this owner. The HTTP/webhook companion is retained as an optional historical candidate, not a required new plugin.

Status: **candidate, not deployed**. The qualified ACP 2.4.8-rc1 installation, existing plugin and all other projects remain unchanged. Reference baseline: 93dc6497ed7ecdac94ccc02d815a678ca116a1d0. The initial scope is an independently testable, single-principal, test-workspace-only companion, not a new stable release.

## Priority 1: one notification only after the whole delegation batch

A batch is the complete set of jobs delegated by an originating conversation in one cycle. The conversation must explicitly group its jobs into one graph via the new tools. Arbitrary existing agent_submit calls, other conversations, unrelated graphs and untracked OS processes are NOT implicitly grouped by time or global idle state. A next cycle gets a new batch.

1. Originating Work chat creates a unique batch via batch_create with a unique idempotency key.
2. The same chat subscribes to batch.completed filtered by batch_id. The MCP Events protocol supplies its own callback and signing secret. One verified callback route is immutable per batch; don't share a batch ID across chats.
3. Only after subscription verification, batch_dispatch submits the complete graph. Membership is sealed; a second, different dispatch is rejected. Durable intent and the ACP graph idempotency key recover the cross-database commit gap without duplicate jobs.
4. The private companion scans persisted job state and reservations. No event while any member is running, queued, missing, interrupted, timed out, or has unresolved reservations. Failed/cancelled jobs with known terminal outcomes are included. Uncertain outcomes remain blocked rather than falsely reporting completion. This qualifies ACP-managed CLI completion, not a guarantee that arbitrary detached OS descendants or external effects ended.
5. Final outcomes and complete answers/errors are snapshotted together with a single logical event in a SQLite transaction. The signed webhook carries a compact manifest of all job IDs/statuses/exit codes; the originating chat reads every batch_results page until next=null, reassembles each result, independently validates artifacts/tests and decides whether to dispatch the next batch. No per-job event exists. A receipt ACK is not proof the conversation actually continued.
6. Retries retain event ID and exact body; delivery is at-least-once, not network exactly-once. Consumer continuation must deduplicate on batch/event ID. Restart recovers pending intents and leased deliveries. An expired subscription waits for same-route refresh; unsubscribe/access revocation stops later sends. An already in-flight HTTP request cannot be unsent.

## Components

- cli-autonomy/batch_events.py — private durable batch membership, terminal barrier, immutable result record, outbox and retries.
- cli-autonomy/batch_dispatch.py — graph-only dispatch, persisted request digest and idempotent recovery.
- cli-autonomy/batch_webhooks.py — Standard Webhooks HMAC, challenge verification, exact locally approved callback hostname, DNS/public-address checks, pinned TLS hostname, no redirects; finite retry attempts, subscription expiry and secret rotation.
- cli-autonomy/batch_service.py — separate authenticated loopback Streamable HTTP MCP endpoint; events/list, events/subscribe, events/unsubscribe; batch_create, batch_dispatch, batch_status, batch_results. No caller-supplied principal; single locally configured principal. A verified subscription route binds delivery, but no platform conversation identity is supplied to the service. Do not claim stronger same-account chat access isolation than the platform provides.
- cli-autonomy/monitor_compact.py — compact all-workspace read-only monitor, separate from V7. Project, job, CLI, time since dispatch, known milestones, phase, reported tests, last visible evidence, ETA, recent outcomes, heartbeat. No fabricated total. Uses existing verified V7 data and differential terminal redraw. Optional local exact-job evidence mappings; no automatic scan of all project files.

## Supported transport and finite GO target

OpenAI MCP Events documentation (checked 2026-12-09): https://developers.openai.com/plugins/build/mcp-events . Supported on Work chats (web, desktop Cloud) and dots, over HTTP. Normal ChatGPT chats do not have documented event-triggered continuation. Do not automate browser cookies, DOM, internal endpoints or impersonate chat messages. The existing STDIO bridge is left intact. A second isolated HTTP plugin/tunnel can use the official Secure MCP Tunnel HTTP upstream mode (https://developers.openai.com/api/docs/guides/secure-mcp-tunnels). No assumption that the old plugin or ordinary chat automatically receives events.

GO-EVENT-BATCH: two or more real delegated tasks within a sealed batch, zero notifications until all known terminal, one logical signed event to the originating Work chat, all results read in that chat, a new harmless batch triggered by that chat without a manual prompt, independent concurrent batch not notified to the wrong origin, retries/restart/unsubscribe verified, compact monitor displays both projects and existing v248 remains healthy. Real ChatGPT callback/continuation is mandatory. No GO claim for ordinary chats.

| Gate | Acceptance | Current |
|---|---|---|
| E01 | Immutable membership, identity, no early notification, failures included, uncertain states held | PASS local tests |
| E02 | Durable dispatch and outbox, stable ID, crash recovery, no duplicates | PASS local tests |
| E03 | Authenticated HTTP MCP + verified signed callback protocol | PASS local HTTP with simulated callback; real HTTPS/tunnel pending |
| E04 | Cross-batch routing, expiry, revoke, access | PASS local tests; real multi-chat platform qualification pending |
| E05 | Actual originating Work chat receives and independently resumes from full results | PENDING — requires isolated connected Work chat |
| M01 | Compact all-project read-only monitor, measured totals, reported tests, ETA and evidence | PASS local tests and real Windows queue read; interactive qualification pending |
| QA | Full regression, exact candidate CI, no impact to existing GO | Windows 177/177 before final monitor refinement; final CI and production deployment pending |

No automatic production migration. The candidate service deliberately refuses ordinary live state directories: bridge_config must refer to a test-only workspace and a dedicated acp-events-test-* state directory beneath the private event config directory. Prepare a separate qualified worker, private configuration directory with owner-only OS access, exact callback host allowlist verified locally, and a private bearer token (ACP_EVENTS_LOCAL_TOKEN) through the operator's secure credential workflow. Never include tokens, subscription secrets, callback URLs or result ledger in Git or logs. Launch only after reviewing these prerequisites:
```powershell
python batch_service.py --config <private-event-config.json> --candidate
```
Local HTTP endpoint 127.0.0.1:8795/mcp (default). The service config contains bridge_config, owner, enabled=true, callback_hosts, optional port. The private bridge config must point to the separate state and test workspace. The worker must use that same private config. Do not start against live config. Bind the separate test tunnel to this authenticated HTTP endpoint using supported credential forwarding, qualify authentication and callbacks before enabling any wider workspace. Do not weaken the exact hostname/DNS/TLS checks to make a test pass.

The monitor works against the current queue without migration:
```powershell
python "D:\works\ai-control-plane\acp-event-driven-v25\ai-control-plane-mcp\cli-autonomy\monitor_compact.py" --interval 3
```
Optional --once, --workspace alias, --views path-to-private-local-JSON. Views file maps exact job ID to {"folder":"relative/evidence/folder"} under the registered workspace; folder and files must be local, non-linked paths. progress.json may declare completed,total,stage,tests_done,tests_total. No implied default of eight milestones, no tests invented. Recent file metadata only; reports are not independently approved tests. Do not edit live worker config just to set a monitor view. Ctrl+C closes monitor only.

## Español — alcance y procedimiento

El punto prioritario es una notificación **por lote cerrado**, no por proceso. El chat Work de origen crea el lote, se suscribe mediante MCP Events y despacha todos los trabajos como un grafo indivisible; no se pueden añadir trabajos después del cierre. Cada ciclo posterior crea otro lote. No se mezclan trabajos de otros chats o proyectos ni se usa la cola global vacía como señal. Los fallos/cancelaciones conocidos se incluyen; estados inciertos bloquean el aviso final. La bandeja persiste IDs, resultados, reintentos y ruta verificada. El evento incluye todos los estados y permite leer íntegramente los resultados mediante páginas batch_results; no envía texto de resultados sensibles al webhook. ChatGPT debe revisar cada resultado y decidir la continuación. Un ACK no demuestra que ChatGPT haya retomado el trabajo.

El transporte oficial solo está documentado para Work y Dots. No se ha probado una notificación real a ChatGPT, y no se garantiza en chat normal. La primera prueba debe usar un plugin HTTP separado y un Work chat de prueba. El servidor candidato no se instala sobre el MCP actual; usa un estado privado y un workspace test separado, autenticación local y callback HTTPS verificado. No se usan cookies, automatización del navegador ni endpoints internos. No se cambian las credenciales, permisos o configuración del servidor 2.4.8.

Monitor compacto inspirado en Plan03 V4, para todos los workspaces: proyecto, proceso, fase, barra de hitos, pruebas declaradas, última evidencia, ETA y últimos resultados. Usa el comando de arriba; opcionalmente --views con un archivo privado de asociaciones por ID exacto, sin modificar el config del worker. Si falta evidencia muestra N/D. El porcentaje de grafo mide tareas completadas, no progreso interno de una instrucción arbitraria.

GO-EVENT-BATCH requiere verificar la recepción y continuación real en el mismo Work chat, sin intervención manual entre lotes, además de pruebas de aislamiento de rutas y durabilidad. Las pruebas locales no reemplazan esa aceptación. Mantener el GO-CORE de 2.4.8 intacto.
