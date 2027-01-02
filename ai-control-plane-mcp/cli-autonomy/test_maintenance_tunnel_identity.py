import subprocess
import tempfile
import unittest
from pathlib import Path

PROFILE = 'acp-recovered-20261223-164250'
SOURCE = Path(__file__).with_name('Invoke-ACP-Maintenance.ps1')


class MaintenanceTunnelIdentityTests(unittest.TestCase):
    def run_case(self, command, expected):
        source = SOURCE.read_text(encoding='utf-8')
        start = source.index('function Assert-TunnelIdentity(')
        end = source.index('\n}', start) + 2
        function = source[start:end]
        with tempfile.TemporaryDirectory() as temp:
            harness = Path(temp) / 'case.ps1'
            harness.write_text(
                function + "\nfunction Get-CimInstance { param($ClassName,$Filter) "
                + "if ($script:processes.Count -eq 0) { return }; $script:processes }\n"
                + "$script:processes = @([pscustomobject]@{ CommandLine = '" + command.replace("'", "''") + "' })\n"
                + "$failed = $false; try { Assert-TunnelIdentity '" + PROFILE + "' } catch { $failed = $true }\n"
                + "if ($failed -eq $" + str(expected).lower() + ") { throw 'unexpected acceptance result' }\n",
                encoding='utf-8')
            result = subprocess.run(['powershell.exe', '-NoProfile', '-NonInteractive', '-File', str(harness)],
                                    capture_output=True, text=True)
            if result.returncode:
                raise AssertionError(result.stdout + result.stderr)

    def test_quoted_profile_accepted(self):
        self.run_case(f'tunnel-client.exe run --profile "{PROFILE}"', True)

    def test_unquoted_profile_accepted(self):
        self.run_case(f'tunnel-client.exe run --profile {PROFILE}', True)

    def test_wrong_profile_rejected(self):
        self.run_case('tunnel-client.exe run --profile other-profile', False)

    def test_duplicate_profile_rejected(self):
        self.run_case(f'tunnel-client.exe run --profile {PROFILE} --profile other-profile', False)


if __name__ == '__main__':
    unittest.main()
