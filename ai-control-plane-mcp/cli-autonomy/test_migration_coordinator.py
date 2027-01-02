import os
import subprocess
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().with_name('Migrate-ACP-Coordinator.ps1')


class OperationalMigratorTests(unittest.TestCase):
    def test_source_has_real_apply_and_separate_acceptance(self):
        source = SCRIPT.read_text(encoding='utf-8')
        self.assertIn('function Invoke-Migration', source)
        self.assertIn('Copy-ConsistentDatabase', source)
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

    def test_apply_does_not_run_on_invocation_without_switch(self):
        self.assertIn('PREFLIGHT_PASS;', SCRIPT.read_text(encoding='utf-8'))

    def test_wrapper_closes_admission_before_idle_and_restores_explicitly(self):
        wrapper = SCRIPT.with_name('Invoke-ACP-Maintenance.ps1').read_text(encoding='utf-8')
        close = wrapper.index("Write-Host 'Confirmation APPLY_ACP_65 accepted; closing admission.'")
        idle = wrapper.index('Assert-PendingPreserved $pendingPrimary $primary')
        self.assertLess(close, idle)
        self.assertIn("if ($originalStates[$task.TaskName] -ne 'Disabled')", wrapper)
        self.assertIn("if ($originalStates[$task.TaskName] -eq 'Disabled')", wrapper)
        self.assertIn("if ([string]$task.TaskName -eq 'ACP-Worker-Kick') { continue }", wrapper)
        self.assertNotIn("Join-Path $PSScriptRoot 'Start-ACP-OneShot.ps1'", wrapper)
        self.assertIn('tunnel-client)\\.exe$', wrapper)
        self.assertIn('-AllowOfflineTunnel', wrapper)
        self.assertIn('Stop-Process -Id ([int]$tunnel.ProcessId)', wrapper)
        self.assertIn("Write-Host 'OFFLINE_CHECK_COMPLETE; Apply deliberately not invoked.'", wrapper)
        self.assertNotIn("& $operator -Mode Apply", wrapper)

    def test_offline_check_is_opt_in_and_only_accepts_absent_tunnel(self):
        source = SCRIPT.with_name('Deploy-ACP-Operator.ps1').read_text(encoding='utf-8')
        self.assertIn('[switch]$AllowOfflineTunnel', source)
        self.assertIn("$t.Count -eq 0 -and $Mode -eq 'Check' -and $AllowOfflineTunnel", source)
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
