# GO-NORMAL-BATCH reliability reconciliation handoff

**Status: NO_GO / not deployed.** This isolated checkout began at exact base `0d8289a9bf657e8a1116ac2f8363446a5cca1469`; the candidate branch head on origin remains that exact base. No deployment, installer, live config/grant/database/queue/project modification, browser automation, private API, fabricated ACK, claim, or A/B acceptance was performed. Old checkout `D:\works\ai-control-plane\acp-event-driven-v25` was read-only; only this file and the five scoped source/test paths were inspected there.

## Reconciliation

Read the old checkout's original `NORMAL-CHAT-BATCH-RELIABILITY-HANDOFF.md`, then compared the requested five paths against base. Old checkout is substantially dirty, and those five tracked files were untracked additions (or `test_normal_batches.py` had extra modifications); they did not constitute a clean patch against the stated base. The handoff additionally references `normal_chat_notice.py`, outside the five-file list, so wholesale transfer would include unscoped content. To avoid carrying unrelated or unverified old changes, the five paths in this worktree were reset byte-for-byte to exact base versions using `git show <base>:<path>`: `normal_ui.py`, `normal_batch_watch.html`, `test_normal_ui.py`, `test_normal_ui_client.js`, `test_normal_batches.py`. The five UI paths were reset to base and were not changed. The active implementation instead addresses the explicitly requested monitor and production worker/reconciliation files described below; it does not carry over code from the old dirty checkout.

## Implemented candidate (not deployed)

- `ai-control-plane-mcp/cli-autonomy/monitor_adaptive.py`: every active or queued card now renders a numeric estimate. Declared work units take precedence (active capped at 99%, raw counts retained); otherwise historical remaining ETA is used (95% cap); otherwise elapsed/(elapsed+300s) is shown with a very-low-confidence label (90% cap). Queued is 0%. Graph completion counts and native CLI call counters remain separate; display percentages are explicitly not proof of objective completion. Terminal success remains governed by the existing terminal rendering.
- `bridge.py`: when locally configured normal batches are enabled, the worker invokes `Normal.tick()` on a bounded 1-second cadence; initialization and each tick failure are isolated and type-only logged. Existing transactional claims remain authoritative.
- `normal_batches.py`: lifecycle phase and timestamp are persisted in the private ledger using additive schema migration. `tick()` catches exceptions per batch, allowing later batches to proceed and transient failures to retry on a later cadence. Dispatch retries continue to use the existing preclaim-only recovery rules; ambiguous host/browser outcomes are not replayed. There is no automated browser send or acceptance.
- Tests added for numeric progress sources and caps; no-poll completion/restart, transient isolation, two batch origins, expiry eligibility and duplicate-safe reminder claiming.

This is a bounded local candidate, not a verified host-level unattended-send path. The requested persistent telemetry is limited to sanitized batch lifecycle phase/time; this does not claim per-worker runtime events or objective-completion evidence.

## Verification evidence

From `ai-control-plane-mcp/cli-autonomy`:

- `python -m unittest test_monitor_live -v` — **16 passed**.
- `python -m unittest test_normal_batches -v` — **13 passed**.
- `python -m py_compile monitor_adaptive.py test_monitor_live.py bridge.py normal_batches.py test_normal_batches.py` — passed.
- `D:\git\Git\cmd\git.exe diff --check` — passed.
- `node test_normal_ui_client.js` — passed, UI client mock scenarios.
- Exact workflow-style `python -m unittest discover -v -p 'test_*.py'` returned **0 tests / exit 5** in this Windows shell; explicit focused module suites above passed. An earlier named broader batch of **59 tests** passed before the new lifecycle field. Broader full discovery is therefore not claimed.
- `python -m unittest discover -s tests -p 'test_*.py'` from repository root and from `ai-control-plane-mcp` both returned 0 tests/exit 5 on this Windows setup. Gateway Unix permissions test remains Ubuntu CI-only; do not weaken it.


## Exact CI and guarded follow-up

Exact CI is `.github/workflows/research-policy-checks.yml`: Python 3.11/3.12/3.13 on Ubuntu and Windows, install `psutil>=5.9,<8`; in `ai-control-plane-mcp/cli-autonomy`, run `python -m py_compile bridge.py research_policy.py cli_registry.py test_bridge.py test_research_policy.py test_multicli.py`, `python -m unittest discover -v -p 'test_*.py'`, and `node test_normal_ui_client.js`. Ubuntu additionally runs `bash -n Start-ACP-Root.sh && bash -n Start-ACP-RootWorker.sh` and gateway tests from `ai-control-plane-mcp` (`python -m unittest discover -s tests -v`). Windows parses the listed PowerShell scripts as shown in the workflow. Obtain successful hosted CI before considering integration.

A later authorized guarded installer action must happen outside this active job, after human review of the scoped diff, successful exact CI, fast-forward-only push to `feat/event-driven-orchestration-v25`, and explicit operational authorization. Do not run an installer from this job or modify live configuration, grants, databases, previous batches, browser hold, or other projects. No force push or merge. GO-NORMAL-BATCH remains NO_GO until actual, authorized A/B acceptance evidence exists; do not automate browser acceptance or infer it from tests.

## Remaining gates

1. Review the scoped five-file code diff (monitor, monitor tests, worker, batch ledger and batch tests) and this handoff.
2. Run the exact complete hosted CI matrix; Windows discovery, Unix permission tests, shell syntax, and full-workspace test status are not established here.
3. Only after CI and review, create separate focused monitor and reconciliation commits and consider fast-forward-only push to the existing feature branch. No force push/merge or deployment from this job. Neither commits nor push have yet been made.
4. Require separate authorized real A/B acceptance before any GO decision; status remains NO_GO.
