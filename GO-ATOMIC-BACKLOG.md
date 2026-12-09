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
| REC-05 | REC-01,REC-02,REC-03/04 fixture qualification | Integrate constrained workload with durable owner/controller | Persist launch/exit evidence and atomic resume; no arbitrary CLI replay | DONE: constrained profile integrated, CI and native deployment PASS; opt-in disabled by default |
| REC-06 | REC-05 | Real MCP admission and recovery qualification | Crash/restart test, preserved IDs, no duplicate receipts or uncertain side effects | PARTIAL: real local MCP stdio recovery PASS; live remote opt-in qualification pending |
| WD-01 | — | Bounded repeat-tool diagnostic | Distinct successes, repeated errors, repeated successes, bounded state | DONE: bounded diagnostic tests PASS; v246 deployed |
| WD-02 | WD-01 | Persist diagnostic without declaring progress | No false reset; no forced kill on repeat evidence alone | DONE: schema6 deployed; persistence tests PASS; no reset/kill |
| WD-03 | WD-02 | Surface diagnostic in monitor/API | State and age; old schema compatible | PARTIAL: monitor deployed; snapshot test PASS; remote proxy refresh qualification pending |
| QUO-01 | — | Operator-declared provider/model group policy | Unknown group explicit; strict parse | CANDIDATE: strict operator-declared adapter group budgets; unknown models not inferred |
| QUO-02 | QUO-01 | Atomic group reservations | Competing adapters share budget, no oversubscription | CANDIDATE: serialized shared group admission and fallback; unresolved jobs retain capacity |
| QUO-03 | — | Per-device GPU metrics and affinity | Unknown device denied, no vendor mandatory | PENDING |
| QUO-04 | QUO-02,QUO-03 | Real provider/GPU qualification | Actual device limits; no guessed remote quota | PENDING |
| ETA-01 | — | Chronological held-out ETA scoring | No future leakage; coverage/MAE/sample counts | DONE: chronological scoring tests PASS; deployed |
| ETA-02 | ETA-01 | Read-only historical calibration report | Actual historical groups, insufficient samples marked | DONE: actual read-only report, 10 measured jobs, 0 scoreable forecasts; no precision claim |
| ETA-03 | ETA-02 | Integrate calibrated confidence | Refuse unsupported precision, distinguish empirical range | PARTIAL: retrospective matching-cohort quality shown at fixed landmarks; no prospective calibration; 13 real durations, zero scoreable forecasts |
| ETA-04 | ETA-03 | Queue/dependency ETA under measured contention | Compare forecasts with outcomes | PENDING |
| REUSE-01 | REC-02,ISO-05 | Explicit reusable output identity | Immutable input/output and authorized scope | PENDING |
| REUSE-02 | REUSE-01 | Opt-in transactional reuse | Stale/modified artifacts rejected, no hidden replay | PENDING |
| BOOT-01 | — | Document exact boot prerequisites | No live reboot during active work | PENDING |
| BOOT-02 | BOOT-01 | Actual fresh Windows boot acceptance | Owner-approved reboot; preference/grants/queue persist | PENDING |
| ROL-01 | — | Isolated rollback across latest schema | Older code reads DB, IDs/records preserved | DONE: schema7→8 and v247 code readback PASS, 3 jobs/sessions and plan metadata preserved; no live rollback |
| ROL-02 | ROL-01 | Guarded maintenance rollback qualification | No active jobs, verified backup and restart | PENDING |
| CFG-01 | — | Validate local policy reload semantics | Invalid update fails closed; active work unaffected | CANDIDATE: malformed and immutable drift deny claims; active job preserved |
| CFG-02 | CFG-01 | Atomic complete reload scope | No unsafe config drift; requires restart for incompatible changes | PARTIAL: worker scheduler policy snapshot reload; coordinated proxy restart required for other changes |
| ROOT-01 | — | Audit Linux elevated profile | Local opt-in, private config, no remote arbitrary root | PENDING |
| ROOT-02 | ROOT-01 | Qualify isolated Linux profile | Actual authorized local environment; do not elevate remotely | PENDING |
| MON-01 | — | Cross-platform terminal/layout test | No historical cards; changed rows only; narrow terminal | PENDING |
| MON-02 | MON-01 | Real Linux/macOS interactive qualification | Explicit unsupported cases | PENDING |
| MON-03 | MON-01 | Native plan or explicit workload total instrumentation | Verified denominator, monotonic scoped units and no fabricated global percent; preserve original job prompt semantics | CANDIDATE: opt-in job plan reporter, fixed denominator, worker fixture PASS; native Forge/Pax acceptance pending |
| MON-04 | MON-03 | Native Forge/Pax plan reporting acceptance | Real jobs with declared total; exact output and no tool restriction preserved | PARTIAL: bounded isolated Forge attempt timed out at 35s; longer qualified attempt and Pax pending |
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

## REC05_06_MERGE_DEPLOY_20261208_1912
PR6 merged at 0b025bccea100dcd37b0c6a2d9050b17dcb06173, exact tree same as qualified head 1f828ab0ef094956ef00483272e7c8e3e731e8bd. CI 48192576760 and postmerge 48193592900 both SUCCESS, 6/6 matrix jobs each. Local Windows full139/139 PASS, real stdio fault test exit73->0 same job/session seven unique receipts. Native v247 deployment PASS PID21168->29432 elevated, schema7, Forge preferred, max null, no queued or running jobs interrupted, config hash preserved, profile default disabled; local fresh probe49 PASS. Backup adaptive-v247-recovery-backup-20261208-191224-08a12549. bridge SHA8ac3633230be9956970fd08f68b0c9fee920555175a5345f949a0ce875e3284f. Existing proxy 2.4.6-rc1, verified worker 2.4.7-rc1. Do not rerun deployment. Local profile intentionally not enabled in live config; remote opt-in qualification still open. No automatic replay of arbitrary Forge/Pax or uncertain supervisor exits. WSL local psutil missing; CI Linux passed; do not claim WSL live qualification. Preserve monitor V6, all projects and current tunnel. Continue remaining atomic tasks; GO integral pending.

## V248 candidate
MON-03, CFG-01/02, QUO-01/02 code and tests implemented. Windows 148/148 PASS before final defensive exception and old-proxy compatibility guards; final regression required. No live changes. See ADAPTIVE-V248.md. No actual upstream model quota or semantic progress implied.

## ETA03 and ROL01 evidence
Matching cohort backtest uses 0/60/300/900/1800/3600s predetermined landmarks, at most 512 durations per cohort, cache bounded 64/30s, 4 evaluations/frame; shows historical coverage/MAE and never promises prospective calibration. Real report: 13 successful measured jobs, zero scoreable forecasts. Focused 21/21 PASS. Isolated rollback v247→v248→v247 code readback PASS 3 jobs, 3 sessions, plan metadata preserved, backup/current integrity OK. Old worker must not execute pending opted-in progress/recovery jobs or configured group budgets after rollback. Live maintenance rollback still pending.

Native plan acceptance harness `accept_native_plan_v248.py` created. Real isolated Forge attempt reached 35-second test deadline, no qualification; cleanup scoped to isolated worker/children. Harness now accepts configurable bounded limit 10..300s and emits partial counters on timeout. Do not infer native compliance from fixture tests.
