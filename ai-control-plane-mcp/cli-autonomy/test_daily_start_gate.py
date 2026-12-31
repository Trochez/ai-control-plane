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
        self.assertIn("$TunnelProfileState = Join-Path $Base 'tunnel-profile.json'", start)
        self.assertIn('TUNNEL_PROFILE_SAVED=', start)
        self.assertIn('$TunnelProfileHelper = Join-Path $Base \'ACP-TunnelProfile.ps1\'', start)
        helper = (ROOT / "ACP-TunnelProfile.ps1").read_text(encoding="utf-8")
        self.assertIn('Save-ACPTunnelProfileState', start)
        self.assertIn('[IO.File]::Replace($temporary,$statePath,$backup)', helper)
        self.assertIn('Get-ACPTunnelProfilePath', helper)
        self.assertIn('[ValidatePattern', start)
        self.assertIn('$Profile = Join-Path', start)
        self.assertNotIn('TunnelProfileState', check)
        self.assertIn("$launcher @launch", beta)
        self.assertIn("TunnelProfile=$TunnelProfile", beta)
        install = (ROOT / "install.ps1").read_text(encoding="utf-8")
        self.assertIn("Installation requires an explicit -TunnelProfile selection", install)
        self.assertNotIn("if (!(Test-Path -LiteralPath $selectedTunnelProfile -PathType Leaf)) { Remove-Item", install)
        self.assertNotIn("} else { Remove-Item -LiteralPath $Cfg -Force; throw", install)
        self.assertIn('Get-ACPTunnelIdentity', start)
        self.assertIn("$selected=Get-ACPTunnelProfilePath $Base $env:APPDATA", (ROOT / "start-tunnel.ps1").read_text(encoding="utf-8"))
        self.assertIn("-WindowStyle Hidden", (ROOT / "Start-ACP-TunnelBackground.ps1").read_text(encoding="utf-8"))
        self.assertNotIn("--profile pax-nvidia", (ROOT / "start-tunnel.ps1").read_text(encoding="utf-8"))
        self.assertIn("if($selected.profile -notmatch", beta)
        self.assertIn("if ($TunnelProfile) { $arguments +=", start)
        self.assertIn("DAILY_LOCAL_READY=PASS", start)
        with tempfile.TemporaryDirectory(prefix="ACP profile state ") as tmp:
            root = Path(tmp)
            shutil.copyfile(ROOT / "ACP-TunnelProfile.ps1", root / "ACP-TunnelProfile.ps1")
            script = root / "persist.ps1"
            script.write_text(
                "$ErrorActionPreference='Stop'\n"
                "$Base=$env:ACP_PROFILE_TEST_BASE\n"
                "$env:APPDATA=$Base\n"
                ". (Join-Path $PSScriptRoot 'ACP-TunnelProfile.ps1')\n"
                "$env:APPDATA=$Base\n"
                "$Profile=Join-Path (Join-Path $Base 'tunnel-client') 'verified-profile.yaml'\n"
                "New-Item -ItemType Directory -Force (Split-Path $Profile) | Out-Null\n"
                "Set-Content -LiteralPath $Profile -Value 'fixture'\n"
                "$statePath=Save-ACPTunnelProfileState $Base 'verified-profile' $Profile\n"
                "$selected=Get-ACPTunnelProfilePath $Base $Base;if($selected.Profile -cne 'verified-profile'){throw 'wrong initial selection'}\n"
                "$saved=Get-Content -LiteralPath $statePath -Raw|ConvertFrom-Json;if($saved.profile -cne 'verified-profile' -or $saved.profile_path -cne $Profile){throw 'persisted state mismatch'}\n"
                "Set-Content -LiteralPath $Profile -Value 'updated fixture'\n"
                "$Profile2=Join-Path (Join-Path $Base 'tunnel-client') 'second-profile.yaml';Set-Content -LiteralPath $Profile2 -Value 'fixture'\n"
                "$statePath=Save-ACPTunnelProfileState $Base 'second-profile' $Profile2;$saved=Get-Content -LiteralPath $statePath -Raw|ConvertFrom-Json;if($saved.profile -cne 'second-profile'){throw 'profile update was not durable'}\n"
                "$selected=Get-ACPTunnelProfilePath $Base $Base;if($selected.Profile -cne 'second-profile'){throw 'reboot simulation did not load latest profile'}\n"
                "try {$null=Save-ACPTunnelProfileState $Base '../unsafe' $Profile;throw 'unsafe profile accepted'} catch {if($_.Exception.Message -eq 'unsafe profile accepted'){throw}}\n"
                "Get-ChildItem -LiteralPath $Base -Filter 'tunnel-profile.json.*.tmp'|ForEach-Object {throw 'temporary file was left behind'}\n"
                "Write-Output 'PROFILE_PERSISTENCE_FIXTURE=PASS'\n",
                encoding="utf-8")
            env = dict(os.environ, ACP_PROFILE_TEST_BASE=str(root))
            result = subprocess.check_output(["powershell.exe", "-NoProfile", "-NonInteractive", "-File", str(script)], env=env, text=True)
            self.assertIn("PROFILE_PERSISTENCE_FIXTURE=PASS", result)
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
