# GO-DELIVERY-COMPATIBILITY — 2026-12-11

Decision: NO_GO for unattended durable normal-chat delivery under the current constraints. This is not a claim that all future implementations are impossible.

Required: originating normal chat resumes after the complete batch barrier, verifies the immutable result digest, acknowledges review and continues, without Work, Agent, PiP, dots or API.

Official interfaces reviewed:
- https://developers.openai.com/plugins/build/mcp-events : documented event subscriptions are available in Work and dots.
- https://developers.openai.com/plugins/build/chatgpt-ui : ui/message and compatibility sendFollowUpMessage are component bridge methods; no durable execution guarantee after component teardown identified.
- https://developers.openai.com/plugins/reference : follow-up component message method.
- https://developers.openai.com/api/docs/guides/background : asynchronous API workflow, outside the requested constraints.

Live MCP discovery: batch_submit does not expose browser_resume. batch_watch is a bounded monitor, explicitly not a guarantee of closed-chat wakeup.
Live status: core batch 377fe7a6-8d95-4990-9a4d-deda96bc79b2 COMPLETE, 2 SUCCEEDED, ACK true. V4 A 2714f33d-8f7c-4f57-b1f4-90964c494256 and B d45c9018-235d-491c-a7ee-7e45d7871c20 each COMPLETE, 2 SUCCEEDED, UI_ONLY, ACK false. A read initially failed with MCP initialization conflict and succeeded on retry.

Preserve the existing browser hold and disabled delivery. No publication of the previously blocked candidate, no changes to live services, no new jobs, no historical replay or ACK. Controlled browser test is not evidence of unattended delivery.

Exit criteria: documented compatible delivery mechanism or explicit support guidance that resolves the outstanding restriction; then actual A/B acceptance. If constraints are changed, separately qualify the supported route. Do not mark manual continuation as GO-NORMAL-BATCH.
