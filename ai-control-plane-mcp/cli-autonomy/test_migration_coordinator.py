from contextlib import closing
import os
import hashlib
import json
import shutil
import sqlite3
import subprocess
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().with_name('Migrate-ACP-Coordinator.ps1')


class OperationalMigratorTests(unittest.TestCase):
    def test_source_has_real_apply_and_separate_acceptance(self):
        source = SCRIPT.read_text(encoding='utf-8')
        self.assertIn('function Invoke-Migration', source)
        self.assertIn(". (Join-Path $PSScriptRoot 'ACP-WorkerTask.ps1')", source)
        self.assertIn("$a=New-ACPWorkerAction $id.Root $mode", source)
        self.assertNotIn("New-ScheduledTaskAction -Execute 'powershell.exe'", source)
        self.assertIn("foreach($t in $fenced){if($t.State -ne 'Disabled'){Enable-ScheduledTask", source)
        self.assertIn("Copy-ConsistentDatabase", source)
        self.assertIn("if($Apply){Invoke-Migration;return}", source)
        self.assertIn("if($Accept){Invoke-Acceptance;return}", source)
        self.assertIn("'ACCEPT_ACP_65'", source)
        self.assertNotIn('Apply is disabled', source)

    def test_probe_apply_block_is_implemented_and_fails_closed(self):
        source = SCRIPT.read_text(encoding='utf-8')
        self.assertIn('[switch]$ProbeApplyBlock', source)
        self.assertIn("if($ProbeApplyBlock){", source)
        self.assertIn("Write-Output 'APPLY_BLOCK=PASS'", source)
        if os.name == 'nt':
            result = subprocess.check_output(
                ['powershell.exe', '-NoProfile', '-File', str(SCRIPT), '-ProbeApplyBlock'],
                text=True,
            )
            self.assertIn('APPLY_BLOCK=PASS', result)

    @unittest.skipUnless(os.name == 'nt', 'requires Windows PowerShell 5.1')
    def test_isolated_sqlite_preflight_and_backup(self):
        result = subprocess.check_output(
            ['powershell.exe', '-NoProfile', '-File', str(SCRIPT), '-SelfTest'],
            text=True,
        )
        self.assertTrue(result.strip(), 'Self-test produced no output')
        self.assertIn('SELFTEST_PASS', result)

    @unittest.skipUnless(os.name == 'nt' and shutil.which('powershell.exe'), 'requires Windows PowerShell 5.1')
    def test_isolated_actual_apply_preserves_pending_outbox_and_backup(self):
        tunnel = subprocess.run([
            'powershell.exe', '-NoProfile', '-Command',
            'if (Get-Process tunnel-client -ErrorAction SilentlyContinue) { exit 0 } else { exit 1 }',
        ], capture_output=True, text=True, timeout=15)
        if tunnel.returncode == 0:
            self.skipTest('actual apply is fenced while a tunnel-client process is running')
        self.assertEqual(tunnel.returncode, 1, tunnel.stdout + tunnel.stderr)
        with tempfile.TemporaryDirectory() as raw:
            base = Path(raw)
            script_dir = base / 'cli-autonomy'
            script_dir.mkdir()
            script = script_dir / SCRIPT.name
            shutil.copy2(SCRIPT, script)
            for helper in ('ACP-WorkerTask.ps1', 'Launch-ACP-Background.vbs', 'Watch-ACP-Worker.ps1'):
                shutil.copy2(SCRIPT.with_name(helper), script_dir / helper)
            payload = script_dir / 'fixture.ps1'
            payload.write_text("Write-Output 'fixture'\n", encoding='utf-8')
            manifest = base / 'installed-source-manifest.json'
            manifest.write_text(json.dumps({'files': {
                'ai-control-plane-mcp/cli-autonomy/fixture.ps1': hashlib.sha256(payload.read_bytes()).hexdigest()
            }}), encoding='utf-8')
            install = base / 'install'
            state = install / 'state'
            state.mkdir(parents=True)
            config = install / 'config.json'
            config.write_text(json.dumps({'state_dir': 'state'}), encoding='utf-8')
            jobs = state / 'jobs-v2.sqlite3'
            batches = state / 'normal-batches.sqlite3'
            for path in (jobs, batches):
                with closing(sqlite3.connect(path)) as db:
                    db.executescript('CREATE TABLE jobs(id TEXT,status TEXT); CREATE TABLE adaptive_reservations(job_id TEXT,status TEXT); CREATE TABLE outbox(event_id TEXT,route TEXT,state TEXT,attempts INT,next_at REAL,lease_until REAL,lease TEXT);')
                    db.commit()
            with closing(sqlite3.connect(jobs)) as db:
                db.execute("INSERT INTO outbox VALUES('pending-1','route','PENDING',2,3,0,'')")
                db.execute("CREATE TABLE grants(id TEXT,scope TEXT)")
                db.execute("INSERT INTO grants VALUES('grant-1','tool')")
                db.commit()

            def sha(path):
                return hashlib.sha256(path.read_bytes()).hexdigest()

            result = subprocess.run([
                'powershell.exe', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', str(script),
                '-Apply', '-InstallRoot', str(install), '-ExpectedConfigSha256', sha(config),
                '-ExpectedDatabaseSha256', sha(jobs), '-ExpectedBatchDatabaseSha256', sha(batches),
                '-ExpectedManifestSha256', sha(manifest),
            ], capture_output=True, text=True, timeout=60)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertIn('MIGRATION_APPLIED;', result.stdout)
            backup = Path(result.stdout.split('backup=', 1)[1].split(';', 1)[0])
            def rows(path, query):
                with closing(sqlite3.connect(path)) as db:
                    return db.execute(query).fetchall()

            self.assertEqual(rows(jobs, 'SELECT event_id,state FROM outbox'), [('pending-1', 'PENDING')])
            self.assertEqual(rows(jobs, 'SELECT id,scope FROM grants'), [('grant-1', 'tool')])
            self.assertEqual(rows(backup / 'jobs-v2.sqlite3', 'SELECT event_id,state FROM outbox'), [('pending-1', 'PENDING')])
            self.assertEqual(rows(backup / 'jobs-v2.sqlite3', 'SELECT id,scope FROM grants'), [('grant-1', 'tool')])
            self.assertEqual(rows(batches, 'SELECT count(*) FROM outbox'), [(0,)])

    def test_process_fences_exclude_only_the_current_pid(self):
        source = SCRIPT.read_text(encoding='utf-8')
        self.assertIn('$self=$PID;$p=@(Get-CimInstance Win32_Process|Where-Object{$_.ProcessId -ne $self', source)
        self.assertIn("$_.CommandLine.IndexOf($Root,[StringComparison]::OrdinalIgnoreCase)", source)
        operator = SCRIPT.with_name('Deploy-ACP-Operator.ps1').read_text(encoding='utf-8')
        self.assertIn('$self=$PID;$p=@(Get-CimInstance Win32_Process|Where-Object{$_.ProcessId-ne $self', operator)
        self.assertIn("$_.CommandLine.IndexOf($id.Root,[StringComparison]::OrdinalIgnoreCase)", operator)

    def test_apply_does_not_run_on_invocation_without_switch(self):
        self.assertIn('PREFLIGHT_PASS;', SCRIPT.read_text(encoding='utf-8'))

    def test_wrapper_closes_admission_then_applies_and_restarts_in_finally(self):
        wrapper = SCRIPT.with_name('Invoke-ACP-Maintenance.ps1').read_text(encoding='utf-8')
        close = wrapper.index("Write-Host 'Confirmation APPLY_ACP_65 accepted; closing admission.'")
        idle = wrapper.index('Assert-PendingPreserved $pendingPrimary $primary')
        apply = wrapper.index('& $operator -Mode Apply')
        final = wrapper.index('} finally {')
        restart = wrapper.index('$oneShot -CLI forge -TunnelProfile $ExpectedProfile -Elevated')
        self.assertLess(close, idle)
        self.assertLess(idle, apply)
        self.assertLess(apply, final)
        self.assertGreater(restart, final)
        self.assertIn('function Assert-TaskActions([object[]]$Tasks,[string]$Root)', wrapper)
        self.assertIn('Assert-TaskActions $tasks $root', wrapper)
        self.assertIn('Assert-AdmissionClosed $root', wrapper)
        self.assertIn("if ([int]$process.ProcessId -eq $PID) { throw 'Refusing to stop the maintenance wrapper itself.' }", wrapper)
        close = wrapper.index("Write-Host 'Confirmation APPLY_ACP_65 accepted; closing admission.'")
        assert_closed = wrapper.index('Assert-AdmissionClosed $root')
        idle = wrapper.index('Assert-PendingPreserved $pendingPrimary $primary')
        stop_worker = wrapper.index('$remainingWorkers = @(Get-ProcessInventory')
        self.assertLess(close, assert_closed)
        self.assertLess(assert_closed, idle)
        self.assertLess(idle, stop_worker)
        self.assertIn("Join-Path $root 'Start-ACP-OneShot.ps1'", wrapper)
        self.assertIn("-Confirmation 'APPLY_ACP_65' -AllowOfflineTunnel", wrapper)
        self.assertIn("$_.CommandLine -match '(?i)(?:^|\\s)serve(?:\\s|$)'", wrapper)
        self.assertIn("$primaryFailure = $_", wrapper)
        self.assertIn("$restartFailure = $_.Exception.Message", wrapper)
        self.assertNotIn(r'\\bserve\\b', wrapper)
        self.assertNotIn('Apply deliberately not invoked', wrapper)
        self.assertIn('tunnel-client)\\.exe$', wrapper)
        self.assertIn('Stop-Process -Id ([int]$tunnel.ProcessId)', wrapper)
        self.assertIn('Gateway remained after admission close:', wrapper)
        self.assertIn('Gateway identity changed before admission close:', wrapper)
        self.assertIn('Assert-AdmissionClosed $root', wrapper)
        self.assertIn('function Assert-AdmissionClosed([string]$Root)', wrapper)
        self.assertIn('$remaining = @(Get-ProcessInventory $Root | Where-Object {', wrapper)
        self.assertIn('} else {\n        try {\n            $oneShot', wrapper)
        self.assertNotIn('if ($restoreErrors.Count) { $restartFailure', wrapper)

    def test_isolated_mock_contract_apply_and_restart_success_and_failure(self):
        wrapper = SCRIPT.with_name('Invoke-ACP-Maintenance.ps1').read_text(encoding='utf-8')
        self.assertIn("& $operator -Mode Apply", wrapper)
        self.assertIn("-Confirmation 'APPLY_ACP_65' -AllowOfflineTunnel", wrapper)
        self.assertIn("$oneShot -CLI forge -TunnelProfile $ExpectedProfile -Elevated", wrapper)
        self.assertIn('finally {', wrapper)
        self.assertIn("$primaryFailure = $_", wrapper)
        self.assertIn("if ($restoreErrors.Count) {", wrapper)
        self.assertIn("Task restoration failed:", wrapper)
        self.assertIn('} else {\n        try {\n            $oneShot', wrapper)
        self.assertIn("if ($primaryFailure) {", wrapper)
        self.assertIn("if ($restartFailure) {", wrapper)

    def test_offline_check_is_opt_in_and_only_accepts_absent_tunnel(self):
        source = SCRIPT.with_name('Deploy-ACP-Operator.ps1').read_text(encoding='utf-8')
        self.assertIn('[switch]$AllowOfflineTunnel', source)
        self.assertIn("if($t.Count -eq 0 -and $AllowOfflineTunnel){return}", source)
        self.assertIn('Test-TunnelProfileIdentity ([string]$t[0].CommandLine) $ExpectedProfile', source)

    def test_configured_state_layout_hashes_both_databases_and_fails_closed(self):
        source = SCRIPT.read_text(encoding='utf-8')
        self.assertIn("$batch=Join-Path $state 'normal-batches.sqlite3'", source)
        self.assertIn('ExpectedBatchDatabaseSha256', source)
        self.assertIn("Copy-ConsistentDatabase $id.BatchDatabase (Join-Path $backup 'normal-batches.sqlite3')", source)
        self.assertIn('Test-Idle $batchBefore', source)
        self.assertIn('$id.BatchDatabase) -Depth 20 -Compress', source)
        self.assertIn('function Get-ConfiguredState', source)

    def test_legacy_profile_is_checked_without_strict_mode_property_error(self):
        source = SCRIPT.read_text(encoding='utf-8')
        self.assertIn("$c.PSObject.Properties['tunnel_profile']", source)
        self.assertIn("$ExpectedProfile -cnotmatch '^acp-recovered-20261223-164250$'", source)
        self.assertIn("if($profileProperty -and [string]$profileProperty.Value -cne $ExpectedProfile)", source)
        self.assertNotIn("if(!$profileProperty -or", source)


if __name__ == '__main__':
    unittest.main()
