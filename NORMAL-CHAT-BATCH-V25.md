# ACP 2.5 — normal ChatGPT chat / ChatGPT normal

**Status: isolated candidate, not deployed.** This supersedes the Work-only GO target in EVENT-DRIVEN-V25.md for this owner. Existing Windows GO-CORE 2.4.8-rc1 remains unchanged. No new plugin or HTTP tunnel is required for the new STDIO tools. Keep the current MCP connection and credentials; after a reviewed deployment, refresh discovery on the existing plugin. This change does not establish an official asynchronous wake-up API for normal ChatGPT chats.

## Fixed workflow

1. In a normal chat, collect all intended delegated jobs into one graph. Invoke batch_submit with one unique idempotency key and complete nodes. Optional origin_url is the exact user-provided existing chat URL (not a shared link). Do not infer it from a title, a job ID or a different chat. Never attach unrelated previously submitted jobs. The immutable graph is a single delegation cycle; later cycles have new IDs.
2. Use batch_wait(batch_id,wait_seconds=15) while the turn is active; nominal maximum 20 seconds (storage contention and transport deadlines can differ). If pending, call again with the same ID, not batch_submit again. The server does not force ChatGPT to keep calling forever. Normal chat may stop before the work completes.
3. Only after COMPLETE, read every page of batch_results, starting index=0,offset=0; follow next until null. Reassemble each result_json_fragment, verify the result digest and independently validate artifacts/tests. Call batch_ack with the exact batch_id,event_id,result_digest once results have been reviewed. This is an explicit client acknowledgement, not a platform delivery receipt. Then delegate another batch only if required. No partial result messages, no per-job notifications.
4. The persistent ledger records membership, graph request, immutable final snapshot, receipt and reminder claim. A reconnect can recover the same graph with its original idempotency key; never duplicate job submission. If a crash happens between graph commit and membership seal, a locally running companion can recover only the stored intent. Failed/cancelled jobs are included when their outcome is known. INTERRUPTED/TIMED_OUT and unresolved reservations remain held for reconciliation, not falsely reported as all done.

## Existing plugin integration / Integración

Five optional tools: batch_submit, batch_status, batch_wait, batch_results, batch_ack. The normal_batches policy is absent/off by default; old tools remain unchanged. On a reviewed installation with 49 existing tools expect 54 after opt-in, or 55 with separately enabled experimental fixed recovery. Actual count depends on the legacy gateway. The candidate still uses compatible v248 worker contracts/schema 8; it is not a new stable worker release.

Example private local configuration fragment (do not blindly edit existing config, and do not expose this file via a workspace):
```json
{
  "normal_batches": {
    "workspaces": ["test"],
    "browser_chats": [],
    "browser_delay_seconds": 120
  }
}
```
Set the allowlist explicitly. To enable a browser fallback for an exact conversation, locally add its canonical https://chatgpt.com/c/UUID or https://chatgpt.com/g/g-.../c/UUID URL to browser_chats and supply that same origin_url at dispatch. Query strings, fragments, other hosts, arbitrary commands and unknown paths are rejected. The STDIO transport authenticates the plugin/account, not an individual chat; the supplied URL is an explicit routing locator, not cryptographic chat identity. Keep batch IDs private to their originating conversation. Do not use this as a multi-tenant security boundary.

Before deploying: require exact CI, empty active/queued jobs, verified backups of code/config and consistent SQLite state; review the new modules and install atomically, restart affected services locally, refresh the same plugin, run test-only acceptance. Do not stop the active tunnel remotely or overwrite the existing approved config from an agent. Requalification is required if changing policy. No replacement plugin, public HTTP listener, Work or Dots required for STDIO batch mode.

## Browser fallback / Respaldo navegador

A local non-elevated interactive companion periodically reconciles durable batches and checks for absent review acknowledgement after a locally configured grace period (minimum 60 s). Only a complete sealed batch with a registered exact chat URL can claim a reminder. Claims are persisted before UI actions, so process crashes or uncertain sends do not trigger automatic repetition. A late ACK is checked again before UI actions; an already in-flight click cannot be unsent. No unrelated conversation is opened. No browser action for unregistered chats or missing origin URL.

After installation and explicit local policy setup, run from a **normal interactive PowerShell** (not administrator):
```powershell
$Base = Join-Path $env:LOCALAPPDATA 'ACP-CLI-Autonomy-v2'
python "$Base\normal_chat_resume.py" --config "$Base\config.json"
```
Default opens the existing exact chat in the normal browser and displays a copyable reminder. The user sends it; OPENED is not delivered. It sends only a batch ID and event ID reminder, never full job outputs or secrets through browser text. The chat reads all results through MCP. If the local browser is unavailable, no claim of delivery is made. This process must be running in the user's interactive session; no unattended boot/login registration.

Experimental `--try-send --profile "$HOME\ACP-Chat-Resume-Profile"` adds a one-attempt visible Playwright browser send. This is **not qualified on real ChatGPT** and is not the default. For a future authorized isolated test, install Playwright via official distribution, use a separate user-created profile, sign in manually, and explicitly confirm ENABLE_ACP_CHAT_SEND in the local terminal. Never copy or access authentication cookies, use private endpoints, automate login, bypass access restrictions, CAPTCHA or rate limits. It validates the exact allowed chat URL, refuses an existing draft or active-generation control, fills only the visible composer and clicks one visible enabled send button once. Missing/changed UI, login or uncertainty stops the attempt. No assistant-output extraction. SEND_ATTEMPTED is not a confirmed delivery; only batch_ack indicates explicit client review. There is no automatic retry after uncertainty; review manually. Browser mode is experimental and may cease working if the UI or platform policy changes. Do not use it to bypass limitations or usage limits. Official product terms: https://openai.com/policies/terms-of-use/ .

## Finite acceptance / GO-NORMAL-BATCH

| Gate | Result |
|---|---|
| N01 immutable all-job barrier, no partial results | PASS local tests |
| N02 real STDIO bridge, worker, disconnect/reconnect, same graph, zero duplicate jobs | PASS isolated fixture |
| N03 durable explicit review ACK and one reminder claim | PASS local tests |
| N04 browser exact-target/empty-composer/no-active-turn guards | PASS mock only; real browser/chat pending |
| N05 existing plugin discovery and normal chat real round trip, automatic next turn through qualified route or explicit user send | PENDING |
| N06 full regression, exact CI, deployment preserving existing GO | PENDING final CI and installation |

No claim that ordinary ChatGPT chats support server-pushed MCP Events. OpenAI's official documentation scopes MCP Events to Work and Dots: https://developers.openai.com/plugins/build/mcp-events . Plugin UI follow-up message APIs may offer an in-chat alternative while the component is available, but do not establish a durable background wake-up guarantee. No mandatory Work mode or second plugin. Do not mark GO until the actual normal-chat integration is verified.

## Español

La unidad de delegación es un lote completo e inmutable. El chat envía batch_submit, conserva batch_id y consulta batch_wait en intervalos acotados. Cuando todos los resultados son terminales conocidos, recupera todas las páginas de batch_results, valida y reconoce mediante batch_ack antes de decidir el siguiente lote. No se envían resultados uno por uno. Si se corta el MCP, el lote persiste; no repetir los trabajos. Un bloqueo de efectos inciertos no se confunde con finalización segura.

Se usa el plugin existente, con cinco herramientas nuevas opt-in. Si el chat no reconoce la revisión después del plazo de gracia, un acompañante local no elevado puede abrir únicamente la URL exacta registrada y mostrar el mensaje preparado. El envío experimental automático requiere perfil de navegador dedicado con sesión iniciada manualmente y confirmación local; comprueba controles visibles, hace como máximo un intento y no reintenta si es incierto. No se ha cualificado con un chat real. No se extraen respuestas, cookies ni credenciales; no se eluden restricciones de la plataforma. La ausencia de ACK no prueba que el mensaje anterior haya fallado. El usuario debe verificar cuando el envío resulte incierto.

Las pruebas locales usan procesos reales de fixture, no inferencia nativa Forge/Pax ni una conversación real de ChatGPT. El MCP 2.4.8 activo y su GO se conservan; no se ha activado este candidato en el servidor operativo. El monitor compacto anterior permanece disponible y no requiere migrar la cola.

## Local upgrade runbook / Procedimiento local de actualización

Candidate upgrade is gated by exact successful six-job CI and the original qualified v248 baseline. It does not terminate a process, overwrite an existing batch ledger or start a browser. Initial deployment is limited to `test`; all existing workspace registrations remain unchanged. Create two disposable **normal ChatGPT** conversations and copy their exact URLs from the address bar after a first harmless message. Use local Administrator PowerShell for the upgrade, not a remote MCP shell. Stop new submissions and close only the idle ACP worker and its tunnel from their local consoles after verifying running=0, pending=0. Do not stop any other project or use indiscriminate process termination.

```powershell
$Repo = 'D:\works\ai-control-plane\acp-event-driven-v25'
git -C $Repo pull --ff-only origin feat/event-driven-orchestration-v25
if ($LASTEXITCODE -ne 0) { throw 'Git update failed' }
$Upgrade = Join-Path $Repo 'ai-control-plane-mcp\cli-autonomy\Update-ACP-NormalBatch.py'
$ChatA = Read-Host 'Exact URL of normal test chat A'
$ChatB = Read-Host 'Exact URL of normal test chat B'
python -B $Upgrade --chat-url $ChatA --chat-url $ChatB
if ($LASTEXITCODE -ne 0) { throw 'Preflight failed; do not apply' }
# Only after local idle-worker/tunnel shutdown:
python -B $Upgrade --apply --chat-url $ChatA --chat-url $ChatB
if ($LASTEXITCODE -ne 0) { throw 'Upgrade failed; inspect output before starting services' }
& "$env:LOCALAPPDATA\ACP-CLI-Autonomy-v2\Start-ACP-OneShot.ps1" -ExpectedTools 54 -Elevated
```

Type `ACP_NORMAL_BATCH_INSTALL` when requested. Require INSTALL PASS and fresh MCP_DISCOVERY_PASS: 54. The installer keeps a private consistent DB backup and preserves live jobs, grants and selection. If probe fails, it restores only the changed code/config (never the old DB). A stopped tunnel means the remote assistant cannot restart it; complete the OneShot locally. Refresh the existing ai-control-plane plugin and open/reopen the normal test conversations. Require all five batch tools in actual ChatGPT discovery. No extra plugin.

Then use **non-admin** PowerShell for the optional visible browser qualification. This installation is a candidate; stop if provider, login, UI or platform policy prevents the test. Do not bypass a challenge, usage limit or access restriction.

```powershell
$Base = Join-Path $env:LOCALAPPDATA 'ACP-CLI-Autonomy-v2'
$Profile = Join-Path $HOME 'ACP-Chat-Resume-Profile'
python -m pip install playwright
if ($LASTEXITCODE -ne 0) { throw 'Playwright install failed' }
python -m playwright install chromium
if ($LASTEXITCODE -ne 0) { throw 'Chromium install failed' }
New-Item -ItemType Directory -Force -Path $Profile | Out-Null
python -B "$Base\normal_chat_resume.py" --config "$Base\config.json" --prepare-profile --profile $Profile
python -B "$Base\normal_chat_resume.py" --config "$Base\config.json" --try-send --profile $Profile
```

Sign in manually in the dedicated browser in prepare mode, then press Enter in the terminal to close preparation. Enter ENABLE_ACP_CHAT_SEND at the second command. Leave the terminal and visible browser running while testing. Closing either can stop the experimental route; no automatic retry. Omitting --try-send and --profile starts the safer manual-send reminder mode instead. The dedicated browser is kept open across attempts. An attempted send is not delivery confirmation. A batch ACK is required, and the real normal-chat continuation must be observed. No background signup/login or browser profile copying.

Acceptance: chat A uses batch_submit to delegate two harmless exact-response jobs in test, with a dependency to separate completion times, and stops without waiting or ACKing. Chat B uses a separate batch and unique idempotency key. Verify no reminder before each full batch terminal state; one reminder per batch after grace period; correct origin chat, all paginated results, explicit ACK, no duplicated job or message, and a harmless follow-on batch from the same chat without user prompt for the automatic-route gate. Verify a reconnect and restart preserve original batch IDs. Do not reuse the previous fixtures' IDs. If the browser route is not permitted or does not work, report NO_GO for automatic normal-chat continuation; manual reminder mode is a separate lesser scope.

**Español:** ejecuta la primera sección desde PowerShell administrador con las dos URL reales de chats normales de prueba. El preflight no modifica nada y exige CI 6/6. Detén localmente solo el worker y túnel propios cuando la cola esté vacía; ejecuta --apply, confirma ACP_NORMAL_BATCH_INSTALL y arranca con 54 herramientas. Refresca el plugin existente. En PowerShell normal instala Playwright, prepara el perfil dedicado, inicia sesión tú mismo y activa el acompañante con ENABLE_ACP_CHAT_SEND. Mantén la ventana y terminal abiertas. Verifica ambos chats de prueba de manera independiente, con dos trabajos por lote, sin avisos parciales ni duplicados, recuperación de todos los resultados, ACK y siguiente lote automático. Si no se puede demostrar la reactivación, no declarar GO automático. No se amplía aún el allowlist a proyectos reales.

## Human verification incident / Incidente de verificación humana (2026-12-09)

Real acceptance: both designated test batches completed with Forge authentication failures and dependent cancellations, full persisted results read back with matching digests, no early notification. Both visible browser attempts were UNCONFIRMED; the owner observed repeated human-verification challenges. This is a blocking access-control condition, not evidence of a successfully sent message or normal-chat wake-up. Do not attempt repeated navigation, solve challenges automatically, change automation fingerprints, copy cookies or otherwise circumvent the platform's access controls. The existing normal-chat tool catalog was 49/54 in the originating assistant turn despite local discovery 54/54.

The browser companion now classifies visible access/verification markers and fails closed on any uncertain attempt, persisting normal-chat-browser-hold.json in the private state directory. It does not clear that hold automatically. The manual inbox normal_chat_notice.py displays completed, unacknowledged, locally allowlisted batches (including existing UNCONFIRMED attempts) after the grace period in a single window. Only direct human clicks open the exact normal-browser chat or copy the reminder. It neither opens tabs automatically nor sends or ACKs messages; it does not change job membership or replay jobs. This is a separate lesser scope, not GO-NORMAL-BATCH automatic.

**Operator action:** stop the existing experimental companion with Ctrl+C in its own non-elevated terminal; do not stop the MCP worker or tunnel. Run the manual inbox from the installed directory once the reviewed notice module is present: `python -B "$env:LOCALAPPDATA\ACP-CLI-Autonomy-v2\normal_chat_notice.py" --config "$env:LOCALAPPDATA\ACP-CLI-Autonomy-v2\config.json"`. For login troubleshooting use the ordinary supported browser and official guidance https://help.openai.com/es-419/articles/7426629-why-cant-i-log-in-to-chatgpt and https://help.openai.com/en/articles/8184038-captchas-in-chatgpt. If repeated verification persists in normal manual use, contact OpenAI Support. Do not resume automated browser sends while the challenge persists. An official supported normal-chat continuation transport or verified allowed route is required to close the automatic GO.

**Español:** se confirma el incidente reportado por el usuario; ambos intentos quedaron sin confirmación. Se incorpora una pausa persistente de la ruta experimental ante verificación humana, acceso restringido o resultado incierto. La bandeja local muestra los resultados pendientes sin duplicarlos, permite abrir y copiar manualmente los avisos, y conserva el GO-CORE. No confundir esta recuperación manual con reactivación autónoma. No reiniciar ni reinstalar MCP para solucionar un CAPTCHA.


## Active-view UI candidate / Continuación dentro del chat abierto

Official MCP Events remain limited to Work and dots (https://developers.openai.com/plugins/build/mcp-events). For normal chat, the documented UI bridge exposes an in-chat follow-up request (https://developers.openai.com/plugins/build/chatgpt-ui and https://developers.openai.com/plugins/reference). This candidate uses the supported compatibility aliases of the existing plugin: a model-visible batch_watch render tool, a private UI-only batch_ui_claim tool, and a registered HTML resource. No browser automation, no browser challenge interaction, no private APIs. The legacy compatibility bridge is feature-detected; support in the actual normal-chat host is still unverified. It does not provide a background wake-up API.

The local flag normal_batches_ui=true adds two tools (56 in raw local discovery, one UI-only, so model-visible count may differ). This flag is off in production at publication. Initial qualification retains the test workspace and the same two locally registered conversation URLs. The chat must submit an explicit complete graph, then render batch_watch in that same originating conversation. auto_resume is false by default and may only be set true on explicit user request. The server verifies the registered route and reserves UI_ONLY exclusively, preventing the browser reminder route from racing it. A widget-only random ticket (stored as a digest) expires after 30 minutes, and a transactional claim is allowed once, after COMPLETE only, while still unacknowledged. The widget polls at bounded intervals; on completion it requests a single host follow-up. Unloading, stopping, rejection, missing APIs, expiry or uncertain delivery never causes an automatic repeat. A successful host request is not proof of review. The destination chat must retrieve every result and explicitly ACK. The component cannot independently authenticate a conversation ID, so rendering in the originating chat is an operator/model convention, not a multi-tenant security boundary. Old unconfirmed browser attempts remain manual; they are never rearmed or rerun automatically.

Qualified locally: 192/192 Python tests and eight Node simulated-host scenarios. Not qualified: real UI host, actual same-chat follow-up, browser closed, post-reboot active UI, arbitrary legacy agent_submit grouping, or real-project expansion. Prior production 54-tool installation is kept. The existing browser guard and hold remain active. The user-reported provider OAuth 401 and stale ChatGPT catalog are independent remaining blockers.

Update-ACP-NormalUI.py is the guarded 54->56 local upgrade, requiring the exact candidate commit and six successful CI jobs with source hashes, idle/stopped ACP services, local Administrator confirmation, backups of both ledgers, and fresh local discovery. It refuses unexpected installed hashes or an absent browser hold. Do not apply before CI; do not restart MCP from the remote chat after the tunnel is closed. Git.exe corruption was observed earlier; this updater uses gh for exact remote verification, not git. Stop if gh or the underlying disk fails. No repair of disk or credentials is performed.

After a successful qualification preflight and local installation, restart with Start-ACP-OneShot.ps1 -ExpectedTools 56 -Elevated, refresh the existing plugin's tool discovery using supported controls (no new plugin), and open the existing test chats. For each chat, use batch_submit with a fresh idempotency key, the exact local registered URL, and two harmless test jobs; call batch_watch(batch_id,auto_resume=true) from that same chat. Do not issue a follow-up manually during the active-view test. Observe one host follow-up per batch after the barrier, full results, explicit ACK, no cross-chat mixing, no duplicates, and a harmless next cycle. Test host rejection/unload separately, retaining durable output. No automatic closed-chat continuation claim is made.

**Español:** esta vía candidata usa la interfaz oficial del plugin dentro del chat normal abierto. No interactúa con CAPTCHAs. Requiere que el anfitrión mantenga activa la vista y permita solicitar una continuación; no garantiza reactivar conversaciones cerradas. La automatización sigue siendo NO_GO hasta comprobar la recepción y el ACK real en los chats correctos. No se equipara el éxito simulado del widget con la entrega de ChatGPT. El GO completo no se declara mientras falte una vía persistente compatible con el chat normal.
