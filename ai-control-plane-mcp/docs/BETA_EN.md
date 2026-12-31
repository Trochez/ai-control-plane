# ACP v0.0.1-beta.1 — MVP distribution

**Background worker candidate:** see [Windows startup, migration, rollback and acceptance](BACKGROUND_WORKER_EN.md). Do not declare parity without CI and live tests; OneShot includes `-VisibleConsoles` for explicit troubleshooting.


[Español](BETA_ES.md) | [Operations](OPERATIONS_EN.md)

The distribution tag is independent of the existing runtime versions: Windows bridge/worker 2.4.8-rc1, WSL gateway 1.1.0-rc3, qualified combined catalog 65. No runtime database migration or new MCP tools in this beta. MCP Events is experimental and not a normal-chat dependency.

## Supported operational profiles
| Profile | Windows worker | Gateway command trust |
| --- | --- | --- |
| Standard | ordinary privileges when started from ordinary terminal | does not change existing grants |
| Elevated | local Administrator terminal | does not change existing grants |
| Trusted | ordinary privileges when started from ordinary terminal | verifies explicit currently trusted roots |
| ElevatedTrusted | local Administrator terminal | verifies explicit currently trusted roots |

The launcher checks the gateway runs as non-root acpmcp. The gateway explicitly rejects arbitrary command trust as root; no universal approval bypass is provided. Local WSL root availability can be checked with -VerifyWslRoot from an interactive terminal; it is not evidence of a root gateway. Elevated Forge inherits OS privileges; trust grants are not isolation or a sandbox.

## OneShot
Use the script from this checkout (or installed copy when available):
```powershell
$Beta = "$env:LOCALAPPDATA\ACP-CLI-Autonomy-v2\Start-ACP-Beta-OneShot.ps1"
& $Beta -Profile Standard -Action Check
& $Beta -Profile ElevatedTrusted -Action Check -Roots ai_control_plane,p3r_research
# Local Administrator PowerShell; when startup is needed:
& $Beta -Profile ElevatedTrusted -Action Start -Roots ai_control_plane,p3r_research -TunnelProfile 'selected-profile'
```

For first startup, select a verified profile explicitly (or use interactive OneShot selection). It becomes the persistent ACP selection; hidden startup does not fall back to another installed profile. Missing/corrupt state and mismatch fail closed. Local readiness is distinct from remote MCP session connectivity. `ProviderPort` may be omitted when no local provider port is configured. Existing tunnels are not switched or duplicated.
If the trusted alias is absent/expired, the script stops. To opt in for specific authorized roots, locally and interactively:
```powershell
& $Beta -Profile Trusted -Action Enroll -Roots ai_control_plane -Minutes 480
```
The gateway prints the scope and warning and requires its own consent phrase. No automatic renewals or approval emulation. Enrollment does not start the worker. Revocation:
```powershell
& $Beta -Action Revoke
```
Revocation requires local confirmation and does not terminate detached processes. Explicit action approvals (SSH, deletion, Docker, plans, etc.) and research grants are unchanged. Never grant to aliases you do not trust. Standard/Elevated does not remove existing grants. Use normal privilege where feasible.

## Acceptance and remaining limits
MVP: durable local delegation, persistent results, SHA-256 review/ACK, recoverable_active_view continuation with original widget restored, expiration recovery, no maximum delivery latency. D01-D07 evidence is scoped; historical failures unchanged. Root gateway with arbitrary command trust, universal approval-free operations, closed-browser wakeup and clean-PC end-to-end qualification are excluded. No result replay after uncertain delivery.

Certified 2026-12-19: WSL administrative operations via Root Broker V1 (`identity`, `gateway-metadata` only) — see [ADMIN_WSL_EN.md](ADMIN_WSL_EN.md). Closed-chat wakeup remains pending — see [CLOSED_CHAT_WAKEUP_ROADMAP_EN.md](CLOSED_CHAT_WAKEUP_ROADMAP_EN.md).

Beta profile verification on native Windows: Standard/Trusted/ElevatedTrusted Check PASS; eligible grant checks PASS; unknown root and wrong enrollment profile rejected. Gateway account verified non-root; no enrollment, revocation, start, root diagnostic or production restart was executed during verification. Existing runtime tests: 28 native bridge + 16 WSL gateway passed; prior CI 3/3. 
