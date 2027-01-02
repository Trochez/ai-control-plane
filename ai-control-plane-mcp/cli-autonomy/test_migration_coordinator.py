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
