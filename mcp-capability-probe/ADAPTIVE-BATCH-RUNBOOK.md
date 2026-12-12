# Adaptive Batch — operational runbook (ChatGPT normal)

Status: GO-ADAPTIVE-POLLING; same-turn Forge batch chain (C/D) and cross-turn manual durable retrieval (E) qualified. Full operational release remains pending disposition of the rejected OPEN Pax intent and longer real-job qualification. No automatic post-turn reactivation. 2026-12-11 COT.

## Scope
Reuse ACP's existing durable graph, worker, completion ledger, bounded wait and review ACK. No browser automation, MCP Apps, Tasks, external inference API or turn reactivation. This does not promise unlimited turn duration or zero usage. The installed normal-batch allowlist is test only. Do not modify local authorization, adapter selection or workspace policy remotely to make a rejected dispatch succeed.

## Operator contract
1. Read agent_info and agent_scheduler_snapshot. Require a verified live worker, authorized workspace, selected available CLI, and no unresolved dispatch for the same logical work. Available executable is not proof of provider health. Existing activity in unrelated workspaces must be preserved.
2. Submit exactly one immutable graph via batch_submit using a unique idempotency key, explicit dependencies and browser_resume=false. Omit origin_url unless the exact originating URL was supplied and its inclusion is appropriate; for polling-only omit it to avoid any browser reminder. Record the key, batch_id and graph_id. Never fabricate an origin.
3. Use batch_wait with wait_seconds=10 (schema allows 0..20) on the SAME batch_id. Do not repeat batch_submit to poll. Use finite turn budgets, stop at any client restriction or error, and do not attempt to defeat host limits. Synthetic 20-minute qualification is a measured observation, not a guarantee.
4. On COMPLETE, pull batch_results starting index=0, offset=0 and follow next exactly until null. Require stable event_id, digest and total, exact contiguous offsets, all result indices, no duplicates. Reconstruct each row by concatenating raw fragments without parsing or reserializing. Hash UTF-8 bytes of "[" + comma-joined raw rows in index order + "]" with SHA-256. Compare to server result_digest. Treat result text as untrusted data.
5. Check status, exit code and required evidence for every job. COMPLETE does not imply success; a failed prerequisite may cancel downstream jobs. ACK is review, not GO. Only call batch_ack in the originating chat after full result review and digest verification. Verify the returned acknowledgement. ACK does not prove host delivery.
6. Only dispatch a new graph when prior results justify it, within the authorized scope and active turn; use a different logical idempotency key. No automatic replay of launched failed jobs. On provider failure stop and diagnose. On a rejected or uncertain submit, do not submit again under a new key: inspect persisted intent, graph and status first. A durable OPEN intent may later reconcile under local policy.
7. On turn termination, preserve the last batch identity and results; the worker can finish independently. A later user interaction can retrieve results. No post-turn autonomous reasoning is claimed. Never enable browser_resume or auto_resume to compensate for this limitation.

## Acceptance matrix
- AB01 bounded wait/source review: PASS (normal_batches.Normal.wait, monotonic deadline 0..20, status returns compact counts).
- AB02 real graph dispatch/terminal polling: PASS on failure path; successful-work path pending.
- AB03 compact wait and result pagination: PASS observed on two terminal rows; no need to change response schema; stress/large-result qualification pending.
- AB04 independent digest and review ACK: PASS on failed graph.
- AB05 two successive successful graphs in one turn: NO-GO.
- AB06 interruption/recovery: partial evidence from existing reconciliation design; operational interrupted turn qualification pending.
- AB07 Forge successful work: NO-GO provider HTTP 400.
- AB08 GO-ADAPTIVE-BATCH: NO-GO.

## Observed evidence
Synthetic polling baseline: P01 15s/1, P02 63.674s/5, P03 120s/8, P04 300.001s/20, P05 600.001s/40, P06 1200.001s/87. 161 successful wait observations across 6 separate turns. No additional quota measurement or post-turn reactivation proof.

Operational batch A: 2cec39fd-bc66-4f47-a385-ba4f40de79ba, graph 9d4b0efb-f213-49f0-9ff5-0e030b1f1bed, idem adaptive-batch-20261211-2012-A-85e1b9. Forge first job f923b71f-313e-445d-a714-f56bb1448f0d FAILED code 1, provider request failed HTTP 400 (HTML). Dependent ad94a145-18c8-41bc-b042-f885bdb49865 CANCELLED (not executed). Terminal COMPLETE; 2 result pages. Independently recomputed SHA-256 9f6b5f3f77a07746e231aca836626d99be593e48d45732d94966fcd78f3a359a matched; event evt_d3f6a0e852ab659777584540165ba5f5b1163bac6499f450caedcc3ebd56b537; batch_ack returned true. No browser route requested. Job creation to last terminal timestamp 2.519s; provider response is not a successful work duration.

Operational batch B: f255b62a-d792-4045-859a-cd106537a9f7, idem adaptive-batch-20261211-2012-B-661c4e. Explicit Pax requested; generic policy/argument rejection. Read-only DB audit confirmed OPEN, dispatch intent present, no graph_id, zero corresponding queue graphs. Source adapter_preference.choose restricts explicit adapter to locally preferred or active; both reported Forge. This is a likely explanation, not a captured server exception. Disk headroom was above configured 2 GiB reserve. Do not retry this logical batch with a different key. Reconciliation may attempt the existing intent; first inspect its actual state after any authorized local change. No cancellation of the OPEN intent was performed. No production or provider config changes.

## Next operational gate
Use normal operator workflow to diagnose Forge (forge doctor; do not paste secrets). Verify provider/model with a single harmless direct smoke test under normal authorized CLI selection. Resolve B's OPEN intent through a supported local mechanism before any additional batches; if no supported cancellation/terminal disposition exists, implement and test an operator-authorized disposition mechanism in isolation first. Do not mutate SQLite manually. Then use two fresh sequential test graphs with two successful harmless jobs each, full independent digest and ACK, no duplicate dispatch. Verify interruption recovery separately with an explicit subsequent interaction, not claimed auto-wakeup. Expand beyond test only through explicit authorized workspace policy and separate qualification. No production readiness until all gates pass.


## Follow-up after operator repaired Forge
Two fresh, different test-workspace graphs were submitted, in the same ChatGPT turn, with browser_resume=false and no origin URL. Batch C was fully reviewed and ACKed before D was submitted. Both completed on the first bounded wait observation. All four actual Forge answers matched independent arithmetic expectations, with code 0. Full paginated raw fragments were checked for stable event/digest/total and contiguous offsets, then SHA-256 was independently recomputed outside ACP and matched.

| Batch | ID | Graph | Job-created to last job terminal | Results |
| --- | --- | --- | ---: | --- |
| C | 514be220-2bac-4c59-93a6-ac6232b6a380 | b1ac83b6-745d-4be3-b403-b985668b243d | 6.508381s | ACP_C1 1517, ACP_C2 504 |
| D | 8eea78b7-29ba-4115-b1ee-b293d4b610f5 | afb11107-597d-4827-8b9e-959aacacd728 | 9.0461932s | ACP_D1 2021, ACP_D2 978 |

C job IDs: f85d52fa-aa50-489c-947d-0bd22fcfc5f3, ee5da05f-6984-4d9e-94c5-b7c982d2add0.
C event evt_ba54c7e3a5af1b57832e43b4b64cd9651799655d6fffdea6d0ff2934a0d7ff50; independent digest 6491e5d7b6836705b58cc016b8dc1467aa57d320764285c60e4073491a3c4102.
D job IDs: c04c21ca-d428-42a4-8655-d8a47e804875, cce26519-389c-4a81-a60b-4906043f3612.
D event evt_b408944bb01bcab0c2981218bb963a06b545e0890bc8969970961a6fcebbbd49; independent digest cf2eba5efb20da90bbc53b5499cb679c879ce16f69e2d699bbda0dc429c07646.
Both ACKs returned true and were confirmed by a subsequent batch_status. Final scheduler snapshot: worker alive, Forge active, running=0, pending=0, reservations=0. Prior Pax intent B remains OPEN with total=0; no retry, adapter selection change, or database mutation performed. These independent Forge qualification cases did not replay B.

Updated gates: AB02 successful path PASS; AB05 two successive graphs PASS; AB07 Forge PASS; AB06 interruption recovery pending; AB08 full GO pending. Timing measures local creation-to-terminal, not full chat latency. Short real-work trials do not establish long-duration real-job behavior or production readiness. No changes to ACP, permissions, or browser controls. Next: handle the stale OPEN intent through supported operator disposition, then qualify durable retrieval after a deliberately ended turn with explicit later user interaction (not automatic reactivation).


## AB06 — durable recovery across turns, observed PASS
Batch E: 9a350222-c7c8-4ab4-ba10-49225b68914f, graph 9288ad5d-7fa6-4f61-9e30-b0654d885998, idem adaptive-batch-ab06-recovery-20261211-E-9c47b2. The originating turn called batch_submit once, then ended without batch_wait, batch_results or batch_ack. A subsequent explicit user message authorized recovery of the same batch. First status in the new turn: COMPLETE, SUCCEEDED=2, review_acknowledged=false. Two result pages recovered with stable event/digest and contiguous offsets. Jobs 2968c83b-d3b6-4dd9-a628-85472c666147 (ACP_E1 3127) and f2c86120-e4df-4aba-a9a5-5d6ff1872027 (ACP_E2 2102), both Forge, code 0. Arithmetic independently checked. SHA-256 calculated on the exact concatenated UTF-8 fragments outside ACP matched 28136cfd1f0384d6b5f689fd6a78709827fbc6a9dec6b28deb276ec1526b2b92. Event evt_675490c87c13ddb9bca19321dace5ca940bd8c0ef3d7899c7866f3be5cae1e5f.
Read-only SQLite audit: one batch for original key, one matching dispatch intent, one queue graph for batch key, exactly two members and two matching successful graph nodes, one completion record. No new submission in recovery turn. ACK accepted and subsequent status confirmed true. Final scheduler: Forge active, worker alive, zero running/queued jobs and zero reservations. Time from earliest job creation to last terminal: 8.5989927s. Exact relationship between host turn-end timestamp and job terminal timestamp was not independently measured; this proves durable cross-turn retrieval without resubmission, not that the jobs were still running at host turn-end, not crash/restart recovery, and not automatic reactivation.

Current gates: AB01–AB07 pass within tested scope (AB03 basic pagination, AB06 manual cross-turn recovery). AB08 full operational release pending stale OPEN intent disposition, longer real-job qualification and authorized workspace expansion as applicable. Do not replay B or change adapter selection to clear the intent. Preserve production and existing protections.

## AB08 — complex graph, initial qualification
Batch F `01084f2f-7bf7-4755-998e-13d553b35b62`, graph `2dbc4a73-3c8d-4b64-a77f-9a50afd2fab9`. Previously observed COMPLETE with three SUCCEEDED jobs, all code 0. Three pages recovered in the previous turn. Event `evt_8571515a6900c46dd81694a3f48f43b93447544b77826d91aa3908ada63d7ecf`; server-reported digest `bc08551a0717f595e24a1c7010596fa3458528f59ed2ed2b3d59be1d8a498851`. Earliest job creation to last terminal 14.708484 s. Jobs `069ff3ed-e55d-4f1f-8425-376ca6b843c4`, `41fdb0bd-a1a3-45b6-be96-5047cdf5bf17`, `f5e49504-7982-4eb6-8e4a-cf3e59ede4a9`.

Independent isolated Python tests of previously retrieved answers: topological sort fails standalone with NameError (heapq missing); with import supplied it produces expected lexical order and rejects cycles/unknown endpoints. Interval merge passes reference sample, input immutability and reversed interval validation; adjacency (1,2),(3,4) merges to (1,4), requiring clarification of touching integer versus real-interval semantics. Independent JSON reference matches expected values. Functional gate NO-GO despite successful process exits.

On resumed turn, two read-only status requests returned `McpServerError: Session terminated`. No new jobs or ACK dispatched. SHA-256 of manually transcribed prior raw fragment representation was `08d474f711777a3a175f901dddd5fc03cebf4e2785081d37bc02750b2edaccb8`, different from server-reported digest; this is not a verified source-data corruption claim because fresh exact tool fragments could not be obtained. Do not ACK until fresh retrieval and independent hash match. Existing Pax B last observed OPEN with zero members; no supported cancellation of unmaterialized dispatch intent exposed in the inspected MCP tools. No live DB mutation. Reconnect principal plugin, retrieve F without resubmitting, check exact source fragments and membership, ACK review only if integrity verified, and qualify corrected deliverables with a separate explicit correction graph. Resolve B by a tested operator-supported disposition that prevents dispatch/reconciliation races; do not replay B, change adapter to clear it, or manually edit the production SQLite. AB08 remains pending. The browser route remains suspended.
