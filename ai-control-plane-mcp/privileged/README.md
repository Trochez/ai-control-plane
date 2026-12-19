# ACP Root Broker V1 — experimental beta candidate

[Español](README.es.md)

**Scope:** confirm UID 0 and gateway installation metadata only. No arbitrary commands, file contents, service restart or mutation. The gateway remains acpmcp (non-root UID); MCP action approvals remain unchanged.

## Local enrollment
Review both scripts and the pinned payload hash. Run locally from an interactive Windows terminal (adjust checkout path):
```powershell
wsl.exe -d Ubuntu -u root --exec /bin/bash /mnt/d/works/ai-control-plane/acp-github-sync-20261219/ai-control-plane-mcp/privileged/Install-ACP-Root-Broker-V1.sh install
```
Confirm the requested phrase. The installer uses root-owned files and visudo, and grants acpmcp precisely two fixed arguments. No general sudo or unlimited remote root access. The sudo rule persists until local revocation; it does not replace time-bounded MCP authorization. Never expose gateway to untrusted networks.

## Qualification
With an explicitly authorized MCP command request:
```sh
/usr/bin/sudo -n /usr/local/libexec/acp-root-broker-v1 identity
/usr/bin/sudo -n /usr/local/libexec/acp-root-broker-v1 gateway-metadata
```
Check UID 0, non-sensitive output and rejection of extra arguments. This is scoped root, not absolute root. Isolated contract tests 4/4 PASS, live MCP tests 4/4 PASS (UID 0, metadata, unprivileged denial, extra-argument denial); installed SHA-256 matches pinned payload. Isolated authorization lifecycle 6/6 PASS. No production grants changed by tests.

## Revocation
Invoke local installer with `revoke` and confirm. Only the managed rule is removed; executable removed only if its hash matches. Other sudo rules unchanged.

Closed-chat wakeup is separate: recoverable active view still requires original widget restoration, official events need eligible client and real qualification.
