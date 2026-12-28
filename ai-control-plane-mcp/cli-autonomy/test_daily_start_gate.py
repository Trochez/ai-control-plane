import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().with_name('Test-ACP-DailyStart.ps1')

class DailyStartGateSourceTests(unittest.TestCase):
    def test_required_checks_fail_closed(self):
        text = SCRIPT.read_text(encoding='utf-8')
        for value in ('/opt/acp-mcp/ai-control-plane-mcp/bin/acp-mcp', 'MCP_DISCOVERY', 'FORGE_FULL', 'PROVIDER_PROBE', 'TUNNEL_PROFILE', 'DURABLE_STATE_READ_ONLY', 'REMOTE_ACCEPTANCE'):
            self.assertIn(value, text)
        self.assertIn("Write-Output 'DAILY_START_READY=PENDING'", text)
        self.assertNotIn("Write-Output $(if($script:Ready)", text)

    def test_selected_profile_is_checked_against_existing_process(self):
        text = SCRIPT.read_text(encoding='utf-8')
        self.assertIn("$tp[0].CommandLine -match ('--profile\\s+'", text)
        self.assertIn("Result 'TUNNEL_HEALTH' $false", text)

    def test_native_stderr_is_captured_for_wsl_calls(self):
        text = SCRIPT.read_text(encoding='utf-8')
        self.assertIn('& $script:WslExe @Arguments 2>&1', text)
        self.assertIn('$code = $LASTEXITCODE', text)

if __name__ == '__main__':
    unittest.main()
