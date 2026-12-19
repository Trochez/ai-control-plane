# GO-CLOSED-CHAT-WAKEUP — certification roadmap

[Spanish](CLOSED_CHAT_WAKEUP_ROADMAP_ES.md) | [Operations](OPERATIONS_EN.md)

**Date:** 2026-12-19 · **Distribution:** v0.0.1-beta.1

This roadmap defines how to certify the reactivation of a completely closed normal ChatGPT conversation. It is the only MVP objective that remains **pending** and depends on host support, not on ACP code.

## 1. Current state

| Mechanism | State | Evidence |
|---|---|---|
| Recoverable Active View | **GO** | D01–D07: recoverable delivery upon restoring the original widget, including 30-minute lease expiry (D07-A, `LEASE_RECOVERED`) |
| MCP Events (experimental) | **Not certified** | Requires a conversation eligible for cloud execution; capabilities query returned HTTP 429 from OpenAI infrastructure |
| Closed-chat reactivation | **Pending** | No valid proof of wakeup with a completely closed normal ChatGPT |

**Known limit:** official documentation confirms that MCP Events can deliver events to a subscribedconversation, but does **not** prove it is available in all conventional ChatGPT conversations. Universal availability is not assumed.

## 2. Acceptance criteria

GO-CLOSED-CHAT-WAKEUP is declared **only** when demonstrated in an eligible normal ChatGPT conversation:

1. The chat is completely closed (tab closed, no active widget).
2. An MCP event reaches the subscribed conversation and reactivates it.
3. Automatic continuation completes with full results, independent SHA-256 digest, one claim, one host return, review, and persistent ACK.
4. No dispatches or uncertain deliveries are repeated.

GO is not declared by inference, by simulated tests, or by the mechanism's availability in another client.

## 3. Certification phases

### Phase 1 — Host eligibility (blocking)

| Step | Action | Criterion |
|---|---|---|
| 1.1 | Verify the account/workspace is eligible for cloud execution | The conversation appears as eligible in official documentation or the host response |
| 1.2 | Query the MCPcapabilities endpoint without overloading | 200 response with event support; if HTTP 429 persists, wait and retry with backoff |
| 1.3 | Confirm the conversation's subscription to the event channel | The host confirms the subscription without error |

**Output:** confirmed eligibility or documented blocker. If not eligible, the GO remains pending and is not simulated.

### Phase 2 — Subscription and event delivery

| Step | Action | Criterion |
|---|---|---|
| 2.1 | Subscribe the test conversation to the MCP event channel | Subscription confirmed |
| 2.2 | Completely close the chat tab | No active widget, no polling |
| 2.3 | Emit an MCP reactivation event with a unique idempotency key | The event is recorded as delivered |
| 2.4 | Reopen the chat and verify reactivation | The conversation shows the event and the continuation |

**Output:** observed reactivation or documented failure with trace.

### Phase 3 — Full automatic continuation

| Step | Action | Criterion |
|---|---|---|
| 3.1 |Recover `batch_results` until `next=null` | Complete results |
| 3.2 | Independently recalculate the SHA-256 digest | Digest MATCH |
| 3.3 | Verify one exclusive claim and one host return | No duplicates |
| 3.4 | Review and run `batch_ack` once with original Event ID and digest | Persistent ACK |
| 3.5 | Confirm `review_acknowledged=true` and `delivery_state=REVIEW_ACKNOWLEDGED` | Persistent state |

**Output:** GO-CLOSED-CHAT-WAKEUP if all criteria are met; documented NO-GO if any fails.

### Phase 4 — Regression and publication

| Step | Action | Criterion |
|---|---|---|
| 4.1 | Run full regression (gateway, bridge, research, multicli) | 44/44 PASS |
| 4.2 | Verify no authorizations, grants, or production state were modified | No changes |
| 4.3 | Publish the stable version with the verdict | Version published with evidence |

## 4. Risks and limits

| Risk | Mitigation |
|---|---|
| Conversation not eligible for cloud execution | Document the blocker; do not simulate the GO |
|Persistent HTTP 429 from OpenAI infrastructure | Retry with backoff; do not force the query |
| Event does not reactivate the closed chat | Record the trace; keep Recoverable Active View as the valid delivery mechanism |
| Dispatch duplication | Unique idempotency keys; never resend uncertain deliveries |

## 5. Relation to other GOs

| GO | State | Dependency |
|---|---|---|
| GO-MCP-CORE-MVP | PASS | — |
| GO-NORMAL-BATCH-RECOVERABLE | PASS | — |
| GO-ELEVATED-WINDOWS | PASS | — |
| GO-TRUSTED-PROFILE-CHECK | PASS | — |
| GO-NEGATIVE-TRUST-CHECK | PASS | — |
| GO-BETA-LAUNCHER-INSTALL | PASS | — |
| GO-GITHUB-SYNC | PASS | — |
| GO-BETA-PUBLICATION | PASS | — |
| GO-WSL-LOCAL-ROOT | PASS | — |
| GO-WINDOWS-ADMIN | PASS | — |
| GO-SCOPED-UNATTENDED | PASS | — |
| GO-TRUST-PERSISTENCE | PASS | — |
| GO-TRUST-REVOCATION | PASS | — |
| GO-WSL-ADMIN-OPS | PASS | Root Broker V1 |
| GO-ROOT-ABSOLUTE | Out of beta scope | — |
| GO-UNIVERSAL-APPROVAL-FREE | Pending | Extend trust to specificoperations |
| GO-CLOSED-CHAT-WAKEUP | **Pending** | **This roadmap** |

## 6. Immediate next steps

1. Confirm the test conversation's eligibility for cloud execution (Phase 1).
2. If eligible, run the subscription and event delivery (Phase 2).
3. If not eligible, document the blocker and keep Recoverable Active View as the valid delivery mechanism.
4. Do not declare GO-CLOSED-CHAT-WAKEUP without real evidence of closed-chat reactivation.