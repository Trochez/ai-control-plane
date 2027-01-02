import re
import subprocess
import tempfile
import unittest
from pathlib import Path

PROFILE = 'acp-recovered-20261223-164250'


def accepts_legacy(config, yaml_profile, process_command):
    configured = config.get('tunnel_profile')
    if configured is not None and configured != PROFILE:
        return False
    if yaml_profile != PROFILE:
        return False
    matches = re.findall(r'(?:^|\s)--profile(?:\s+|=)(?:"([^"]+)"|([^\s"]+))(?=\s|$)', process_command)
    if len(matches) != 1 or not re.search(r'(?:^|\s)run(?:\s|$)', process_command):
        return False
    actual = matches[0][0] or matches[0][1]
    return actual == PROFILE


class LegacyProfileIdentityTests(unittest.TestCase):
    def run_powershell_case(self, command, expected):
        script = Path(__file__).with_name('Deploy-ACP-Operator.ps1')
        with tempfile.TemporaryDirectory() as temp:
            harness = Path(temp) / 'case.ps1'
            harness.write_text(
                "$source = Get-Content -Raw -LiteralPath '" + str(script).replace("'", "''") + "'\n"
                "$block = [regex]::Match($source, '(?ms)^function Test-TunnelProfileIdentity.*?^function Assert-TunnelIdentity').Value\n"
                "if (!$block) { throw 'identity validator not found' }\n"
                "$block = $block -replace '(?ms)function Assert-Quiet.*$', ''\n"
                "Invoke-Expression $block\n"
                "if ((Test-TunnelProfileIdentity '" + command + "' '" + PROFILE + "') -ne $" + str(expected).lower() + ") { throw 'identity result mismatch' }\n",
                encoding='utf-8')
            result = subprocess.run(['powershell.exe', '-NoProfile', '-NonInteractive', '-File', str(harness)],
                                    capture_output=True, text=True)
            if result.returncode:
                raise AssertionError(result.stdout + result.stderr)

    def test_legacy_config_without_key_accepts_matching_yaml_and_process(self):
        self.assertTrue(accepts_legacy({}, PROFILE, f'tunnel-client.exe run --profile "{PROFILE}"'))
        self.run_powershell_case(f'tunnel-client.exe run --profile "{PROFILE}"', True)

    def test_legacy_config_rejects_yaml_or_process_mismatch(self):
        self.assertFalse(accepts_legacy({}, 'other-profile', f'tunnel-client.exe run --profile {PROFILE}'))
        self.assertFalse(accepts_legacy({}, PROFILE, 'tunnel-client.exe run --profile other-profile'))
        self.run_powershell_case('tunnel-client.exe run --profile other-profile', False)

    def test_explicit_config_profile_mismatch_is_rejected(self):
        self.assertFalse(accepts_legacy({'tunnel_profile': 'other-profile'}, PROFILE,
                                        f'tunnel-client.exe run --profile {PROFILE}'))


if __name__ == '__main__':
    unittest.main()
