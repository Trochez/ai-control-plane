# MCP session resilience

Independent client-side reference policy. Does not patch ChatGPT, tunnel-client, the active bridge, or browser delivery. Only explicitly allowlisted reads may retry the exact observed initialization error, at most three attempts. Security, permission, approval, rate limit, and unknown errors stop. Writes are never automatically replayed. A stable idempotency key and fingerprint must match an authoritative record before recovering its existing ID. Missing evidence means stop, not resubmit. Run: python -B -m unittest -v test_policy.

Qualification: 11 unit tests PASS; 12 live agent_info calls PASS on first attempt, PID 39900. The live test did not exercise retry recovery. Prior local STDIO 100/100; prior remote sequential 12/12 and concurrent 9/12. Remote root cause remains unproven.

For ChatGPT-hosted tools the caller must apply the policy; this module cannot intercept or change the platform's session lifecycle. No service restart, browser permission changes, or deployment. No GO-NORMAL-BATCH claim.
