# ACP migration coordinator status

The coordinator performs source preflight only. When launcher inputs are supplied, it requires an exact SHA-256, a valid explicit profile, and exactly one AST command matching the literal native invocation `tunnel-client.exe run --profile '<profile>'`. A mismatch, dynamic profile, or duplicate invocation is rejected. `-Apply` always fails closed until an installation-specific payload, compatibility proof, rollback plan, and Windows runtime acceptance are independently certified. Static checks do not establish live acceptance.

Synchronous `run_command` has a request timeout and return path; that timeout does not establish that an external process stopped. Asynchronous jobs have independent IDs and status/result/recovery lifecycles. Do not treat one as the other or launch a duplicate after timeout without checking process/job state.
