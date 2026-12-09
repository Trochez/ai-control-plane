# Atomic GO backlog — v2.4.5 baseline
Rules: each task has one deliverable and independent acceptance; no production changes during active jobs. No blind replay, no privilege expansion, no secrets, no arbitrary sandbox bypass. DONE requires evidence and applicable deployment/qualification; code alone = CANDIDATE. Existing completed evidence remains valid. Director/implementer ChatGPT; independent automated QA; MCP only necessary access. No new agent jobs for this batch.

| ID | Dependencies | Deliverable | Acceptance | Status |
|---|---|---|---|---|
| ISO-01 | — | Document offline trust boundaries | Explicit host/network/runtime/limits and negative tests | DONE: V245 fixture and docs |
| ISO-02 | ISO-01 | Define online adapter threat model and profile | Reject unqualified CLI, host paths, secrets and network escape | PENDING |
| ISO-03 | ISO-02 | Qualify available isolation backend and scoped network | Real positive/negative fixture, fail closed if unavailable | PENDING |
| ISO-04 | ISO-03 | Transactional isolated job admission | Same workspace concurrent only for qualified profiles | PENDING |
| ISO-05 | ISO-04 | Explicit result staging/conflict detection | No implicit merge; stale inputs rejected | PENDING |
| REC-01 | — | Identify recovery contract and immutable evidence | Exact job/session/input/checkpoint identity, no replay unknown | CANDIDATE: immutable identity and external digest contract, Windows/WSL tests PASS |
| REC-02 | REC-01 | Verify artifact hash and containment | Tampering/links/wrong path denied | CANDIDATE: real bounded artifact verification, native Windows handle and POSIX identity checks PASS |
| REC-03 | REC-02 | Transactional recovery eligibility | Duplicate and crash tests; bounded attempts | PARTIAL: fixture-only transactional seal/claim, epoch fencing and retry bounds PASS; MCP admission integration pending |
| REC-04 | REC-03 | Real checkpoint resume fixture | No duplicate side effects, unsafe jobs remain blocked | PARTIAL: real crash/restart fixture, 7 unique receipts PASS Win/WSL; actual CLI recovery not qualified |
| REC-05 | REC-01,REC-02,REC-03/04 fixture qualification | Integrate constrained workload with durable owner/controller | Persist launch/exit evidence and atomic resume; no arbitrary CLI replay | CANDIDATE: opt-in transactional profile integrated; CI and live acceptance pending |
| REC-06 | REC-05 | Real MCP admission and recovery qualification | Crash/restart test, preserved IDs, no duplicate receipts or uncertain side effects | CANDIDATE: real stdio/worker fault-injection test authored; execution evidence pending |
| WD-01 | — | Bounded repeat-tool diagnostic | Distinct successes, repeated errors, repeated successes, bounded state | DONE: bounded diagnostic tests PASS; v246 deployed |
| WD-02 | WD-01 | Persist diagnostic without declaring progress | No false reset; no forced kill on repeat evidence alone | DONE: schema6 deployed; persistence tests PASS; no reset/kill |
| WD-03 | WD-02 | Surface diagnostic in monitor/API | State and age; old schema compatible | PARTIAL: monitor deployed; snapshot test PASS; remote proxy refresh qualification pending |
| QUO-01 | — | Operator-declared provider/model group policy | Unknown group explicit; strict parse | PENDING |
| QUO-02 | QUO-01 | Atomic group reservations | Competing adapters share budget, no oversubscription | PENDING |
| QUO-03 | — | Per-device GPU metrics and affinity | Unknown device denied, no vendor mandatory | PENDING |
| QUO-04 | QUO-02,QUO-03 | Real provider/GPU qualification | Actual device limits; no guessed remote quota | PENDING |
| ETA-01 | — | Chronological held-out ETA scoring | No future leakage; coverage/MAE/sample counts | DONE: chronological scoring tests PASS; deployed |
| ETA-02 | ETA-01 | Read-only historical calibration report | Actual historical groups, insufficient samples marked | DONE: actual read-only report, 10 measured jobs, 0 scoreable forecasts; no precision claim |
| ETA-03 | ETA-02 | Integrate calibrated confidence | Refuse unsupported precision, distinguish empirical range | PENDING |
| ETA-04 | ETA-03 | Queue/dependency ETA under measured contention | Compare forecasts with outcomes | PENDING |
| REUSE-01 | REC-02,ISO-05 | Explicit reusable output identity | Immutable input/output and authorized scope | PENDING |
| REUSE-02 | REUSE-01 | Opt-in transactional reuse | Stale/modified artifacts rejected, no hidden replay | PENDING |
| BOOT-01 | — | Document exact boot prerequisites | No live reboot during active work | PENDING |
| BOOT-02 | BOOT-01 | Actual fresh Windows boot acceptance | Owner-approved reboot; preference/grants/queue persist | PENDING |
| ROL-01 | — | Isolated rollback across latest schema | Older code reads DB, IDs/records preserved | PENDING |
| ROL-02 | ROL-01 | Guarded maintenance rollback qualification | No active jobs, verified backup and restart | PENDING |
| CFG-01 | — | Validate local policy reload semantics | Invalid update fails closed; active work unaffected | PENDING |
| CFG-02 | CFG-01 | Atomic complete reload scope | No unsafe config drift; requires restart for incompatible changes | PENDING |
| ROOT-01 | — | Audit Linux elevated profile | Local opt-in, private config, no remote arbitrary root | PENDING |
| ROOT-02 | ROOT-01 | Qualify isolated Linux profile | Actual authorized local environment; do not elevate remotely | PENDING |
| MON-01 | — | Cross-platform terminal/layout test | No historical cards; changed rows only; narrow terminal | PENDING |
| MON-02 | MON-01 | Real Linux/macOS interactive qualification | Explicit unsupported cases | PENDING |
| MON-03 | MON-01 | Native plan or explicit workload total instrumentation | Verified denominator, monotonic scoped units and no fabricated global percent; preserve original job prompt semantics | PENDING |
| DOC-01 | all feature gates | Consolidated EN/ES instructions | Install/start/monitor/stop/recovery/rollback, limitations | PENDING |
| QA-01 | feature gates | Windows/Linux regression and CI | Exact SHA and pass/fail/skip | PENDING |
| QA-02 | QA-01,BOOT-02,ROL-02 | End-to-end maintenance acceptance | Fresh proxy, native adapters, queue integrity | PENDING |
| REL-01 | QA-02,DOC-01 | Stable release | All gates proved; no premature stable tag | PENDING |

## V246 evidence
Code commit 54ef1b010d2cad60b841df1d21f3575a64b195f5 pushed to draft PR5. Windows 115/115, final focused 18/18 after extra snapshot assertion. Actual calibration 10 successful measured jobs, 0 eligible forecasts with enough past cohort history. No live schema/config/worker changes. Remaining tasks must follow dependencies; do not repeat qualified tests unless regression requires.

## V246_DEPLOY_PASS_20261208_1658
2.4.6-rc1 native worker deployment PASS, old PID10520 -> 25344 elevated, adaptive max null, Forge preferred. Exact candidate 54ef1b010d2cad60b841df1d21f3575a64b195f5 CI runs 48170271890/48170257370 both SUCCESS. Backup adaptive-v246-diagnostics-backup-20261208-165813-af561c31. Fresh local MCP discovery 49 PASS; root Monitor-ACP-Adaptive.py updated and real --once PASS. No active/queued jobs at cutover; no work interrupted. Current connected proxy 2.4.5-rc1, worker 2.4.6-rc1. Do not redeploy V246; preserve active projects and tunnel. WD-01/02/03 deployed with candidate tests, remote diagnostics qualification still pending proxy refresh. ETA-01/02 deployed read-only scoring; sample insufficient, ETA-03/04 remain pending. Continue remaining atomic tasks in isolated worktree; next REC-01 recovery contract, no blind postlaunch replay. No reboot required for use. GO integral still pending.

## REC-01..04 qualification
Windows 133/133, WSL targeted 18/18, real crash/restart PASS. See cli-autonomy/RECOVERY-QUALIFICATION.md. No live deployment; fixed profile only. Next atomic REC-05 (controller-owned constrained workload integration), REC-06 (real admission/recovery qualification); keep REC-03/04 partial until integration passes.

## MONITOR_V6_LIVE_20261208_1712
User reported no progress bar in active Forge job 7d9a4952-b351-426e-8e69-4549b15e4086. Live stdout metadata showed run_code/shell/write_file, 11 issued, 9 completed (7 OK, 2 errors), 2 pending; watchdog only 2 verified artifact checkpoints. V6 installed both root and local copies SHA e51bce179837b30ab716018911128008a056b7ae158316acbebc13a080c8d5a0, backup .pre-v6-e0f82df0c544, targeted20/20 PASS, live same job snapshot 81.8% observed calls finalized, global indeterminate because no task denominator. No restart/cancel/worker modifications. Monitor needs reopen to load V6. Do not invent functional percentage or treat tool activity as progress reset. MON-03 explicit denominator integration pending. User wants short responses.

## REC05/06 isolated remote candidate
Branch feat/acp-rec05-06 based on 715346ab51a7473f74f93baa91c3cbd7cc7f4b10. Local MCP returned Session terminated; no local edits or deployment. See cli-autonomy/RECOVERY-MCP.md. Recovery applies only to fixed opt-in receipts, never arbitrary Forge/Pax. Preserve existing PR5 and reconcile after connection restored.
