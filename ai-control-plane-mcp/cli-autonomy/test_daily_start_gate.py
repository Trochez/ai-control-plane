"""Regression tests for the real Windows PowerShell daily-start helper."""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent

class DailyStartGateTests(unittest.TestCase):
    def test_start_and_check_contract(self):
        beta = (ROOT / "Start-ACP-Beta-OneShot.ps1").read_text(encoding="utf-8")
        start = (ROOT / "Start-ACP-OneShot.ps1").read_text(encoding="utf-8")
        check = (ROOT / "Test-ACP-DailyStart.ps1").read_text(encoding="utf-8")
        self.assertIn("ProviderPort=$ProviderPort", beta)
        self.assertIn("Get-ACPTunnelIdentity", start)
        self.assertIn("DAILY_LOCAL_READY=PASS", start)
        self.assertIn("DAILY_START_READY=PENDING_REMOTE", check)
        self.assertNotIn("provider_probe.command", check)
        self.assertNotIn("2>&1", check)
        self.assertIn("GATEWAY_RPC=PASS", (ROOT / "probe.py").read_text(encoding="utf-8"))

    @unittest.skipUnless(os.name == "nt", "requires Windows PowerShell 5.1")
    def test_native_stderr_and_profile_matching(self):
        with tempfile.TemporaryDirectory(prefix="ACP daily space ") as tmp:
            root = Path(tmp)
            shutil.copyfile(ROOT / "ACP-DailyHealth.ps1", root / "ACP-DailyHealth.ps1")
            (root / "fixture.py").write_text(
                "import sys; print('out',flush=True); print('diagnostic',file=sys.stderr,flush=True); sys.exit(int(sys.argv[1]))",
                encoding="ascii")
            (root / "python.path").write_text(sys.executable, encoding="utf-8-sig")
            (root / "fixture.ps1").write_text(
                "$ErrorActionPreference='Stop'\n"
                ". (Join-Path $PSScriptRoot 'ACP-DailyHealth.ps1')\n"
                "$py=(Get-Content -LiteralPath (Join-Path $PSScriptRoot 'python.path') -Raw).Trim()\n"
                "foreach($code in @(0,7)) {$r=Invoke-ACPProbe $py @((Join-Path $PSScriptRoot 'fixture.py'),[string]$code);"
                "if($r.Code -ne $code -or $r.Lines -notcontains 'out' -or !$r.StderrPresent){throw ('native streams/exit mismatch expected='+$code+' actual='+$r.Code+' stderr='+$r.StderrPresent+' stdout='+($r.Lines -join '|'))}}\n"
                "if(!(Test-ACPTunnelProfileCommandLine 'tunnel-client.exe run --profile \"fixture-profile\"' 'fixture-profile')){throw 'quoted profile rejected'}\n"
                "if(Test-ACPTunnelProfileCommandLine 'tunnel-client.exe doctor --profile fixture-profile' 'fixture-profile'){throw 'doctor accepted'}\n"
                "if(Test-ACPTunnelProfileCommandLine 'tunnel-client.exe run --profile different' 'fixture-profile'){throw 'wrong profile accepted'}\n"
                "if(Test-ACPTunnelProfileCommandLine 'tunnel-client.exe run --profile fixture-profile --profile other' 'fixture-profile'){throw 'duplicate profile accepted'}\n"
                "Write-Output 'DAILY_WINDOWS_NATIVE_AND_PROFILE=PASS'\n", encoding="ascii")
            result = subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive",
                                     "-File", str(root / "fixture.ps1")], capture_output=True,
                                    text=True, timeout=60)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertIn("DAILY_WINDOWS_NATIVE_AND_PROFILE=PASS", result.stdout)
            print(result.stdout.strip())

if __name__ == "__main__":
    unittest.main()
