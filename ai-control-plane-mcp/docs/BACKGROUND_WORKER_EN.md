# Windows background-worker operation (candidate)

Migration remains check-only and rejects Apply until an installation-specific payload, compatibility proof and rollback plan are reviewed and Windows acceptance passes. No runtime migration acceptance is claimed. Synchronous command timeout and asynchronous durable-job state are separate; timeout does not imply cancellation.

This implementation changes ACP-owned infrastructure launch behavior, not MCP contracts, authorization, Forge/Pax versions, the job ledger or the WSL gateway. The candidate is not a certified release until Windows CI and live installation, recovery and foreground tests pass. A zero main-window handle is only a snapshot.

## Startup and recovery

- The normal OneShot starts worker and tunnel without opening persistent consoles. Use `-VisibleConsoles` explicitly if interactive troubleshooting is needed. Prompts for the tunnel runtime key remain in the operator terminal; no credential is stored in task arguments.
- The fixed `Launch-ACP-Background.vbs worker` entry points directly to the pinned Python executable (`worker-python.path`) and the supervisor. It does not use a general-purpose shell launcher or bypass PowerShell execution policy. Its worker child uses Windows `CREATE_NO_WINDOW` with redirected streams. The supervisor holds an OS file lock in the configured state directory and checks exact worker argv; the existing bridge worker lock remains authoritative for job execution. The supervisor restarts an exited worker after 10 seconds. It does not retry interrupted jobs or bypass durable recovery.
- The `tunnel` entry point uses a hidden Windows PowerShell wrapper and the selected profile. The wrapper starts a separate hidden PowerShell process with OS-level stdout/stderr redirection; native INFO on stderr is not interpreted as a terminating PowerShell error. The selected profile is forwarded unchanged and the actual exit code is propagated. A new tunnel must retain the same PID for at least five seconds during startup; this is not a remote handshake. In this path, tunnel credentials remain subject to the existing secure startup contract. If local application control blocks a shipped script or Windows Script Host, review that policy locally; do not disable it. Third-party GUI applications or descendants that explicitly create windows are not controlled by CREATE_NO_WINDOW.
- For a **fresh installation only**, pass `-EnableWorkerAutostart` to `install.ps1` for a limited-privilege task at the current user's logon. It requires Windows Script Host and the pinned Python. Add `-ElevatedWorkerAutostart` only from an explicit local Administrator terminal if elevation is required. The installer does not silently enroll elevated autostart. Start the newly registered task locally or sign out/in when safe. The tunnel still requires the normal approved startup; task registration does not enroll its key or profile.
- Existing `ACP-Worker-Elevated` and `ACP-Worker-Background` tasks migrate their action only; principal, run level, trigger, settings and prior enablement are preserved. The legacy `ACP-Worker-Kick` task remains disabled if disabled before the update; if enabled, its bounded kick asks the enabled elevated primary task to start rather than spawning an independent worker. Do not enable it merely to troubleshoot an unhealthy worker. Scheduled-task logon and restart behavior depends on the preserved settings.

## Existing installation: check, update, rollback

1. Pull the reviewed, certified revision (not an unreviewed candidate). In its source tree run `ai-control-plane-mcp\cli-autonomy\Update-ACP-OneShot.ps1` without `-Apply` to verify hashes and syntax.
2. Pause submissions. Verify running/pending jobs are zero and pending deliveries are reviewed. Back up config, ledgers and profiles securely. Plan recovery if the MCP connection will stop; obtain local operator approval before stopping anything.
3. From the local terminal (Administrator for an existing elevated task), stop the identified scheduled worker tasks, supervisor, idle bridge worker and tunnel. Confirm no related launchers or tunnel processes remain. Do not delete locks, kill arbitrary Python processes, or stop active jobs.
4. Run the same updater with `-Apply` and type the local confirmation. It temporarily disables previously enabled ACP tasks, refuses unknown task actions or running processes, rechecks the fence, backs up task XML and overwritten source files, copies and hashes the payload, migrates only the task actions, and restores previous enablement. Existing config, state, profiles, and Python pin are not overwritten. A missing pin is created from the local Python executable. Unexpected failures attempt rollback, never overwrite state from backup. If rollback is incomplete, keep ACP stopped, review the printed backup and restore the specific task action/code files under local supervision. Do not force-reenable unknown tasks.
5. Restart with the verified OneShot, selecting your existing tunnel profile; confirm the actual discovery count and remote connectivity. Verify task actions and states, worker PID/identity, default adapter and real isolated Forge/Pax tests. Re-run durable recovery and verify claim/ACK before declaring parity.

## Diagnostics

```powershell
Get-ScheduledTask -TaskName 'ACP-Worker-*' | Select-Object TaskName,State
Get-ScheduledTask -TaskName 'ACP-Worker-*' | ForEach-Object {
    $_.Actions | Select-Object Execute,Arguments
}
```

Inspect local diagnostics in the configured state directory: `worker-supervisor.jsonl`, `worker-guardian.out.log`, `worker-guardian.err.log`, the previous-run `.log.previous` files and `tunnel-background.log` (launcher status), `tunnel-background.out.log` (native stdout) and `tunnel-background.err.log` (native stderr). Treat logs as local private data; redact secrets and prompts before sharing. The supervisor logs PID and exit status, not credentials. Existing job diagnostics remain in the job ledger. If startup fails, check the pinned Python and WSH support first; use the explicit console option for troubleshooting. A disabled Kick is not a failure when the primary guardian is healthy.

## Acceptance

CI tests Python console flags, pipes/exit status, real fixture restart with single guardian, Windows WSH launch in a path with spaces, and actual Windows PowerShell 5.1 native stderr during an isolated tunnel fixture (exit 0 and 7). Fixture results do not certify a live MCP. For real acceptance, correlate out-of-context Win32 foreground and top-level window creation/show events with ACP process ancestry while idle, running Forge and supported adapters, recovering and after actual logon/reboot. Keep an ordinary foreground application active and, with the user's participation, repeat with Overwatch; do not inject into the game. Capture event counts and any attributable interruption, tool catalog, identity, result digests, claims and ACKs. Do not claim zero focus loss or live parity merely from CI or MainWindowHandle=0.
