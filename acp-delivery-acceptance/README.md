# ACP recovery and acceptance audit

Read-only utilities for inspecting the batch ledger, verifying paginated results and distinguishing recorded delivery attempts from proven autonomous continuation. These utilities do not enable browser delivery, remove holds, submit jobs, acknowledge batches, or modify SQLite.

## Run

From this directory, using Python 3.10 or later:

```sh
python -B -m unittest -v
```

On an ACP Windows installation with the test-only workspace policy:

```powershell
python -B recovery_inventory.py
```

## Interpretation

- EXCLUDED_LEGACY: route is not EXTENSION_ONLY.
- CLOSED_ACK: already acknowledged; not a new delivery.
- REVIEW_NO_REPLAY: a send fence or attempt exists; do not infer receipt or replay.
- HOLD_ACTIVE / DELIVERY_DISABLED: protection or enablement prevents delivery.
- POLICY_REVIEW / INTEGRITY_REVIEW: inspect inconsistencies without changing state.
- Other pending and lease states require review, not an instruction to send.

The acceptance checker validates ledger evidence, not browser identity or absence of human intervention. A successful digest or ACK alone is not GO-NORMAL-BATCH.

## Qualification as of 2026-12-11

- Recovery inventory: 12 unit tests passed on Windows.
- Acceptance and result verification: 18 unit tests previously passed on Windows.
- Real Forge route: two sequential jobs succeeded, EXTENSION_ONLY, independently verified digest, ACK recorded.
- Controlled A/B browser tests: operator-confirmed responses.
- Persistent unattended delivery: not qualified; existing hold remains active.
- This branch preserves audit utilities independently of the unpublished V0.3.0 candidate. It is not a release or deployment of that candidate.
