import hashlib
from pathlib import Path
import subprocess
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().with_name('Migrate-ACP-Coordinator.ps1')


class MigrationCoordinatorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = SCRIPT.read_text(encoding='utf-8')

    def test_apply_is_disabled_pending_full_certification(self):
        self.assertIn('if ($Apply) { throw', self.source)
        self.assertIn('Apply is disabled until', self.source)
        self.assertIn('installation-specific payload', self.source)
        self.assertIn('legacy-launcher compatibility proof', self.source)
        self.assertIn('rollback plan', self.source)
        self.assertIn('Windows runtime acceptance', self.source)
        self.assertNotIn('Copy-Item', self.source)
        self.assertNotIn('Invoke-Migration', self.source)

    def test_optional_launcher_check_requires_profile_hash_and_ast(self):
        self.assertIn('ExpectedLauncherSha256', self.source)
        self.assertIn('VerifiedProfile', self.source)
        self.assertIn('[Management.Automation.Language.Parser]::ParseFile', self.source)
        self.assertIn("-cne '--profile'", self.source)
        self.assertIn('tunnel-client.exe', self.source)

    def test_native_profile_ast_contract_executes(self):
        self.assertIn("$node.GetCommandName() -ceq 'tunnel-client.exe'", self.source)
        self.assertIn("$elements[0].Extent.Text -cne 'tunnel-client.exe'", self.source)
        cases = (
            ('verified-profile', "& tunnel-client.exe run --profile 'verified-profile'\n", 'ACCEPT'),
            ('wrong-profile', "& tunnel-client.exe run --profile 'other-profile'\n", 'REJECT'),
            ('verified-profile', "& tunnel-client.exe run --profile $env:PROFILE\n", 'REJECT'),
            ('verified-profile', "& tunnel-client.exe run --profile 'verified-profile'\n& tunnel-client.exe run --profile 'verified-profile'\n", 'REJECT'),
        )
        for profile, source, expected in cases:
            with self.subTest(profile=profile, expected=expected), tempfile.TemporaryDirectory() as tmp:
                path = Path(tmp) / 'launcher.ps1'
                path.write_text(source.replace('\\n', '\n'), encoding='utf-8')
                digest = hashlib.sha256(path.read_bytes()).hexdigest()
                script = f". '{SCRIPT}'; try {{ Test-LegacyLauncher '{path}' '{digest}' '{profile}' | Out-Null; Write-Output 'ACCEPT' }} catch {{ Write-Output 'REJECT' }}"
                command = ['powershell.exe', '-NoProfile', '-Command', script]
                actual = subprocess.check_output(command, text=True).strip().splitlines()[-1]
                self.assertEqual(actual, expected)

    def test_launcher_hash_mismatch_executes_as_rejection(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'launcher.ps1'
            path.write_text("& tunnel-client.exe run --profile 'verified-profile'\n", encoding='utf-8')
            script = f". '{SCRIPT}'; try {{ Test-LegacyLauncher '{path}' '{'0' * 64}' 'verified-profile' | Out-Null; Write-Output 'ACCEPT' }} catch {{ Write-Output 'REJECT' }}"
            command = ['powershell.exe', '-NoProfile', '-Command', script]
            actual = subprocess.check_output(command, text=True).strip().splitlines()[-1]
            self.assertEqual(actual, 'REJECT')

    def test_sha256_stream_and_provider_are_disposed(self):
        body = self.source.split('function Get-Sha256', 1)[1].split('function Test-LegacyLauncher', 1)[0]
        self.assertIn('$stream.Dispose()', body)
        self.assertIn('$sha.Dispose()', body)

    def test_selftest_does_not_claim_runtime_acceptance(self):
        self.assertIn('STATIC_SELFTEST=PASS; APPLY_DISABLED_PENDING_CERTIFICATION', self.source)
        self.assertNotIn('runtime acceptance PASS', self.source)

    def test_apply_block_probe_is_executable(self):
        result = subprocess.check_output(['powershell.exe', '-NoProfile', '-File', str(SCRIPT), '-ProbeApplyBlock'], text=True)
        self.assertIn('APPLY_BLOCK=PASS', result)


if __name__ == '__main__':
    unittest.main()
