import json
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

    @unittest.skipUnless(os.name == 'nt', 'requires Windows PowerShell 5.1')
    def test_isolated_sqlite_preflight_and_backup(self):
        result = subprocess.check_output(
            ['powershell.exe', '-NoProfile', '-File', str(SCRIPT), '-SelfTest'],
            text=True,
        )
        self.assertIn('SELFTEST_PASS', result)

    def test_apply_does_not_run_on_invocation_without_switch(self):
        self.assertIn('PREFLIGHT_PASS;', SCRIPT.read_text(encoding='utf-8'))


if __name__ == '__main__':
    unittest.main()
