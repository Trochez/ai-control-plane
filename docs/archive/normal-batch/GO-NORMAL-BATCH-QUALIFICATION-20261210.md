# GO-NORMAL-BATCH — qualification gate (2026-12-10 COT)

## Decision
NO_GO_POST_TURN. Preserve V4 runtime and all completed batches. Do not substitute
same-turn polling for the mandatory asynchronous wakeup of the originating normal
ChatGPT conversation. No Work, Agent, dots, PiP, browser automation, private APIs,
paid API, or extra finite Plus feature as a runtime dependency.

## Real evidence
Candidate b38962d0558ba9fa23e202be1e96e6c5cd1a3787; CI 48711343654 success.
201 Python tests and 16 simulated JS scenarios passed; 7 installed files matched
Git, 57 discovered tools, config unchanged, worker PID 39900 verified.
A 2714f33d-8f7c-4f57-b1f4-90964c494256: 2/2 successful, 11.299 s,
digest 57123561244877c39ee00084e060cf365c5ee2afbf5e112f6e8604d70832f3c2.
B d45c9018-235d-491c-a7ee-7e45d7871c20: 2/2 successful, 11.858 s,
digest eea8d3309abc37bca93bfb13d81b22c2da2482f4f20003a838fb8fd1c347472b.
Both only SERVER_ARMED, no claim, no ACK, no second batch at 1796963104.
All four agent_result calls returned exit 0 and expected answers.
Both batch_wait calls returned COMPLETE. No resubmission or cross-chat ACK.
Ticket expiry ~2026-12-10 23:47:56 COT. No client trace does not establish
whether iframe rendered, was unloaded, lacked metadata, or host denied calls.

## Public protocol evidence
- https://developers.openai.com/plugins/build/mcp-events : MCP Events supports
  signed webhook delivery into subscribed chats, documented for Work and dots.
  Not a qualified normal-chat transport.
- https://developers.openai.com/plugins/build/chatgpt-ui : MCP Apps UI runs
  in an iframe, ui/message is a host bridge operation, not durable server wakeup.
- https://developers.openai.com/plugins/reference : sendFollowUpMessage is
  a component-authored message request; no persistent delivery guarantee.
- https://tasks.extensions.modelcontextprotocol.io/specification/2026-07-28/tasks :
  task polling/notifications require client support; no evidence of normal-chat
  autonomous turn initiation.
- https://developers.openai.com/api/docs/guides/async-tool-calling :
  API-specific async function/custom tool calling; excluded by owner constraints.

## Reopen gate
Require documented normal-chat event subscription or other supported capability,
and evidence that it incurs no additional finite Plus feature quota. Do not
implement speculative transport changes or launch duplicate jobs. If only a live
widget is supported, qualify separately as best-effort, not GO-NORMAL-BATCH.
Once transport is qualified, replace 30-minute ticket lifetime with bounded
durable authorization tied to registered origin and completion event; preserve
idempotency, expiry/revocation, ACK distinction, and crash recovery. Test 15s,
5min, 30min, 2h, 24h, restart, background tab, closed chat, two independent
origins, exactly one accepted continuation and second batch per origin.
Same-turn batch_wait remains an optional short-job fallback; not a substitute.
