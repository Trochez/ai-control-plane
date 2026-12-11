# ACP MCP Capability Probe 0.1.0

Isolated, dependency-free stdio diagnostic. It implements the narrow protocol subset needed for discovery, one read-only diagnostic and a fixed 15-second synthetic task. It is not a full MCP SDK, production task executor, durable task store, or autonomous chat continuation mechanism. Task handles are scoped to one process; restart loses them. Audit retains only the most recent 512 observations, containing generated instance/task tags, timestamps, enumerated protocol events and capability booleans. No raw requests, credentials, prompts, real jobs, browser access, API inference, or network connections. Do not expose this probe publicly. Connect it separately using a private authorized Secure MCP Tunnel (stdio) and custom MCP server connection.

## Local tests
`python -B -m unittest -v test_probe`

## Run
`python -B probe.py` (stdio JSON-RPC, no interactive input).
`python -B probe.py --report` (read-only report; no connection required).

Use a separate tunnel/profile, not the ACP production tunnel. Official guide: https://developers.openai.com/api/docs/guides/secure-mcp-tunnels . Configure the profile's MCP command to the absolute Python executable and probe.py path. The owner must select the separately authorized tunnel in ChatGPT Plugins > Add custom MCP server. Select the new probe in a normal Chat conversation; invoke capability_report, then async_probe once. The latter is a synthetic 15-second protocol experiment, not a real ACP batch. Do not manually poll during the experiment: inspect the local audit afterward.

## Interpretation
- modern declaration observed: extension advertised on that request, not proof of follow-through.
- legacy client tasks declaration: receiver metadata, not proof of requester support; absence is not a negative conclusion.
- legacy task_created then task_result completed: actual task result retrieval on legacy wire.
- modern task_created then task_get completed: actual task result retrieval on modern wire.
- legacy_not_augmented or modern_not_declared: tested invocation did not use task augmentation; no universal claim.
- no invocation or only discovery: inconclusive.
- Neither retrieval nor declaration proves a new turn after a previous turn ends, long-duration behavior, original-chat continuity, or entitlement/usage.

Specifications: https://modelcontextprotocol.io/specification/2025-11-25/basic/utilities/tasks ; https://modelcontextprotocol.io/specification/2026-07-28/server/discover ; https://tasks.extensions.modelcontextprotocol.io/specification/2026-07-28/tasks .

## Bounded polling experiment (0.1.3)

Use `poll_probe_start` with one case P01=15s, P02=60s, P03=120s, P04=300s, P05=600s, P06=1200s. Observe the returned handle with `poll_probe_wait` during an active turn. Each wait is capped at ten seconds; the deadline is fixed and is not extended by progress. One active experiment per process. Same-case start during an active experiment returns the existing handle. The terminal marker is ACP_POLL_PROBE_OK. No real jobs, browser actions, or background inference. Stop on terminal state, errors, normal turn completion or host restrictions. Do not use repeated turns or retries to evade limits. A later manual observation is not evidence of uninterrupted turn continuity. Audit records only synthetic case, hashed handle, elapsed time, wait duration, count and state. Process restart loses the active handle. Test progressively, with only one case per live qualification. Long-duration cases are optional and remain unqualified until directly observed. Local simulated-clock tests do not qualify ChatGPT continuity. Current legacy profile can load this version after a normal restart; no new tunnel or credential needed.
