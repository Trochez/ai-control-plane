# Atomic GO backlog — v2.4.5 baseline
Rules: each task has one deliverable and independent acceptance; no production changes during active jobs. No blind replay, no privilege expansion, no secrets, no arbitrary sandbox bypass. DONE requires evidence and applicable deployment/qualification; code alone = CANDIDATE. Existing completed evidence remains valid. Director/implementer ChatGPT; independent automated QA; MCP only necessary access. No new agent jobs for this batch.

| ID | Dependencies | Deliverable | Acceptance | Status |
|---|---|---|---|---|
| ISO-01 | — | Document offline trust boundaries | Explicit host/network/runtime/limits and negative tests | DONE: V245 fixture and docs |
| ISO-02 | ISO-01 | Define online adapter threat model and profile | Reject unqualified CLI, host paths, secrets and network escape | PENDING |
| ISO-03 | ISO-02 | Qualify available isolation backend and scoped network | Real positive/negative fixture, fail closed if unavailable | PENDING |
| ISO-04 | ISO-03 | Transactional isolated job admission | Same workspace concurrent only for qualified profiles | PENDING |
| ISO-05 | ISO-04 | Explicit result staging/conflict detection | No implicit merge; stale inputs rejected | PENDING |
| REC-01 | — | Identify recovery contract and immutable evidence | Exact job/session/input/checkpoint identity, no replay unknown | PENDING |
| REC-02 | REC-01 | Verify artifact hash and containment | Tampering/links/wrong path denied | PENDING |
| REC-03 | REC-02 | Transactional recovery eligibility | Duplicate and crash tests; bounded attempts | PENDING |
| REC-04 | REC-03 | Real checkpoint resume fixture | No duplicate side effects, unsafe jobs remain blocked | PENDING |
| WD-01 | — | Bounded repeat-tool diagnostic | Distinct successes, repeated errors, repeated successes, bounded state | IN_PROGRESS |
| WD-02 | WD-01 | Persist diagnostic without declaring progress | No false reset; no forced kill on repeat evidence alone | PENDING |
| WD-03 | WD-02 | Surface diagnostic in monitor/API | State and age; old schema compatible | PENDING |
| QUO-01 | — | Operator-declared provider/model group policy | Unknown group explicit; strict parse | PENDING |
| QUO-02 | QUO-01 | Atomic group reservations | Competing adapters share budget, no oversubscription | PENDING |
| QUO-03 | — | Per-device GPU metrics and affinity | Unknown device denied, no vendor mandatory | PENDING |
| QUO-04 | QUO-02,QUO-03 | Real provider/GPU qualification | Actual device limits; no guessed remote quota | PENDING |
| ETA-01 | — | Chronological held-out ETA scoring | No future leakage; coverage/MAE/sample counts | PENDING |
| ETA-02 | ETA-01 | Read-only historical calibration report | Actual historical groups, insufficient samples marked | PENDING |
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
| DOC-01 | all feature gates | Consolidated EN/ES instructions | Install/start/monitor/stop/recovery/rollback, limitations | PENDING |
| QA-01 | feature gates | Windows/Linux regression and CI | Exact SHA and pass/fail/skip | PENDING |
| QA-02 | QA-01,BOOT-02,ROL-02 | End-to-end maintenance acceptance | Fresh proxy, native adapters, queue integrity | PENDING |
| REL-01 | QA-02,DOC-01 | Stable release | All gates proved; no premature stable tag | PENDING |
