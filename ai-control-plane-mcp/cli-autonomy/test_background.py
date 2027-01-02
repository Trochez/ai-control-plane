"""Real subprocess tests; Windows-only console assertion is not mocked."""
import os
import subprocess
import sys
import unittest
import tempfile
from pathlib import Path
import json
import shutil
import time
import psutil

from acp_background import console_flags


class BackgroundProcessTests(unittest.TestCase):
    def test_one_shot_probe_timeout_has_exact_diagnostic(self):
        helper = Path(__file__).with_name("ACP-DailyHealth.ps1").read_text(encoding="utf-8")
        self.assertIn('Read-only probe timed out after {0} seconds: {1}', helper)

    def test_tunnel_launcher_is_detached_and_profile_scoped(self):
        launcher = Path(__file__).with_name("Start-ACP-TunnelBackground.ps1").read_text(encoding="utf-8")
        self.assertIn("-WindowStyle Hidden", launcher)
        self.assertNotIn("-Wait", launcher)
        self.assertIn("-TunnelProfile ' + $TunnelProfile", launcher)

    def test_maintenance_waits_for_same_process_exit_and_detects_new_creation(self):
        maintenance = Path(__file__).with_name("Invoke-ACP-Maintenance.ps1").read_text(encoding="utf-8")
        self.assertIn("function Get-ProcessCreationKey", maintenance)
        self.assertIn("function Wait-ProcessExit", maintenance)
        self.assertIn("Wait-ProcessExit @($Tunnel) 15", maintenance)
        self.assertIn("$newTunnels", maintenance)
        with tempfile.TemporaryDirectory(prefix="ACP process lifecycle ") as raw:
            root = Path(raw)
            delayed = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(.6)"])
            before = psutil.Process(delayed.pid).create_time()
            time.sleep(.15)
            self.assertIsNone(delayed.poll())
            delayed.wait(timeout=5)
            self.assertEqual(delayed.returncode, 0)
            first = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(.15)"])
            first_created = psutil.Process(first.pid).create_time()
            first.wait(timeout=5)
            replacement = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(.15)"])
            replacement_created = psutil.Process(replacement.pid).create_time()
            replacement.wait(timeout=5)
            self.assertGreater(first_created, before - 1)
            self.assertNotEqual(first.pid, replacement.pid)
            self.assertGreater(replacement_created, first_created)

    def test_flags_platform(self):
        self.assertEqual(console_flags(), subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0)

    def test_pipes_arguments_and_exit_status(self):
        value = 'path with spaces / "quoted text"'
        p = subprocess.run([sys.executable, "-c",
                            "import sys; print(sys.argv[1]); print('diagnostic',file=sys.stderr); sys.exit(7)",
                            value], capture_output=True, text=True,
                           creationflags=console_flags(), timeout=10)
        self.assertEqual(p.returncode, 7)
        self.assertEqual(p.stdout.strip(), value)
        self.assertEqual(p.stderr.strip(), "diagnostic")

    @unittest.skipUnless(os.name == "nt", "requires Windows console APIs")
    def test_no_visible_console_or_foreground(self):
        # CREATE_NO_WINDOW can still have a headless/pseudoconsole association.
        # Measure the Win32 window itself, not the number of console processes.
        p = subprocess.run([sys.executable, "-c",
                            "import ctypes,json; k=ctypes.windll.kernel32; u=ctypes.windll.user32; "
                            "k.GetConsoleWindow.restype=ctypes.c_void_p; u.GetForegroundWindow.restype=ctypes.c_void_p; "
                            "u.IsWindowVisible.argtypes=[ctypes.c_void_p]; h=k.GetConsoleWindow(); "
                            "a=(ctypes.c_ulong*16)(); "
                            "print(json.dumps({'count':k.GetConsoleProcessList(a,16),'visible':bool(h and u.IsWindowVisible(h)),"
                            "'foreground':bool(h and h==u.GetForegroundWindow())}))"],
                           capture_output=True, text=True, creationflags=console_flags(),
                           check=True, timeout=10)
        observed = json.loads(p.stdout)
        print("CONSOLE_OBSERVATION", observed)
        self.assertFalse(observed["visible"])
        self.assertFalse(observed["foreground"])


    def test_guardian_restarts_fixture_and_excludes_second_guardian(self):
        # Test fixture only; live MCP recovery must be certified separately.
        with tempfile.TemporaryDirectory(prefix="ACP path with spaces ") as raw:
            root = Path(raw)
            state = root / "state"
            config = root / "config.json"
            config.write_text(json.dumps({"state_dir": str(state)}), encoding="utf-8")
            for name in ("acp_worker_supervisor.py", "acp_background.py"):
                shutil.copyfile(Path(__file__).with_name(name), root / name)
            (root / "bridge.py").write_text(
                "from pathlib import Path\nimport sys,time\n"
                "with Path('runs.txt').open('a') as f: f.write('started\\n')\n"
                "print('fixture stdout',flush=True); print('fixture stderr',file=sys.stderr,flush=True)\n"
                "time.sleep(.3); sys.exit(7)\n", encoding="utf-8")
            argv = [sys.executable, "-c",
                    "import sys; from acp_worker_supervisor import supervise; from pathlib import Path; sys.exit(supervise(Path('config.json'),.2))"]
            proc = subprocess.Popen(argv, cwd=root, creationflags=console_flags())
            try:
                deadline = time.monotonic() + 10
                while not (root / "runs.txt").exists() and time.monotonic() < deadline:
                    time.sleep(.05)
                self.assertTrue((root / "runs.txt").exists())
                second = subprocess.run(argv, cwd=root, creationflags=console_flags(), timeout=5)
                self.assertEqual(second.returncode, 0)
                deadline = time.monotonic() + 10
                while time.monotonic() < deadline:
                    events = (state / "worker-supervisor.jsonl").read_text().splitlines()
                    if sum('"event": "WORKER_EXITED"' in line for line in events) >= 2:
                        break
                    time.sleep(.05)
                else:
                    self.fail("No second real fixture exit observed")
                self.assertEqual(sum('"event": "SUPERVISOR_STARTED"' in line for line in events), 1)
                self.assertTrue(any('"exit_code": 7' in line for line in events))
                self.assertIn("fixture stdout", (state / "worker-guardian.out.log.previous").read_text())
                self.assertIn("fixture stderr", (state / "worker-guardian.err.log.previous").read_text())
            finally:
                children = psutil.Process(proc.pid).children(recursive=True) if proc.poll() is None else []
                if proc.poll() is None:
                    proc.terminate()
                proc.wait(timeout=5)
                for child in children:
                    try:
                        child.kill()
                    except psutil.NoSuchProcess:
                        pass
                psutil.wait_procs(children, timeout=5)


    @unittest.skipUnless(os.name == "nt", "requires Windows Script Host")
    def test_wscript_fixed_worker_launcher(self):
        # Actual Windows launcher with an isolated fixture, no task/ACP data changes.
        with tempfile.TemporaryDirectory(prefix="ACP Unicode dir ") as raw:
            root = Path(raw)
            for name in ("Launch-ACP-Background.vbs", "acp_worker_supervisor.py", "acp_background.py"):
                shutil.copyfile(Path(__file__).with_name(name), root / name)
            (root / "worker-python.path").write_text(sys.executable + "\n", encoding="utf-8-sig")
            state = root / "state"
            (root / "config.json").write_text(json.dumps({"state_dir": str(state)}), encoding="utf-8")
            (root / "bridge.py").write_text(
                "import ctypes,os,json\nfrom pathlib import Path\n"
                "k=ctypes.windll.kernel32; u=ctypes.windll.user32; k.GetConsoleWindow.restype=ctypes.c_void_p; "
                "u.GetForegroundWindow.restype=ctypes.c_void_p; u.IsWindowVisible.argtypes=[ctypes.c_void_p]; h=k.GetConsoleWindow()\n"
                "a=(ctypes.c_ulong*16)(); result={'count':k.GetConsoleProcessList(a,16),'visible':bool(h and u.IsWindowVisible(h)),"
                "'foreground':bool(h and h==u.GetForegroundWindow()),'key_present':'CONTROL_PLANE_API_KEY' in os.environ}\n"
                "Path('observed.tmp').write_text(json.dumps(result)); Path('observed.tmp').replace('observed.txt')\n", encoding="utf-8")
            host = Path(os.environ["SystemRoot"]) / "System32" / "wscript.exe"
            command = [str(host), "//B", "//Nologo", str(root / "Launch-ACP-Background.vbs")]
            invalid = subprocess.run(command + ["arbitrary"], timeout=10)
            self.assertEqual(invalid.returncode, 64)
            env = dict(os.environ, CONTROL_PLANE_API_KEY="fixture-not-a-real-key")
            proc = subprocess.Popen(command + ["worker"], env=env)
            try:
                deadline = time.monotonic() + 20
                while not (root / "observed.txt").exists() and time.monotonic() < deadline and proc.poll() is None:
                    time.sleep(.1)
                self.assertTrue((root / "observed.txt").exists(), f"WSH exit: {proc.poll()}")
                observed = json.loads((root / "observed.txt").read_text())
                print("WSH_CONSOLE_OBSERVATION", observed)
                self.assertFalse(observed["visible"])
                self.assertFalse(observed["foreground"])
                self.assertFalse(observed["key_present"])
            finally:
                children = psutil.Process(proc.pid).children(recursive=True) if proc.poll() is None else []
                if proc.poll() is None:
                    proc.terminate()
                proc.wait(timeout=5)
                for child in children:
                    try:
                        child.kill()
                    except psutil.NoSuchProcess:
                        pass
                psutil.wait_procs(children, timeout=5)


    @unittest.skipUnless(os.name == "nt", "requires Windows PowerShell 5.1 and WSH")
    def test_wscript_tunnel_native_stderr_and_exit(self):
        # Exercise the real fixed WSH tunnel entry point with a harmless native
        # subprocess; it logs to stderr BEFORE remaining alive and returning.
        # No real tunnel, key, ACP installation or network is used.
        host = Path(os.environ["SystemRoot"]) / "System32" / "wscript.exe"
        for code in (0, 7):
            with self.subTest(code=code), tempfile.TemporaryDirectory(prefix="ACP tunnel path ") as raw:
                root = Path(raw)
                state = root / "state directory"
                for name in ("Launch-ACP-Background.vbs", "Start-ACP-TunnelBackground.ps1"):
                    shutil.copyfile(Path(__file__).with_name(name), root / name)
                (root / "config.json").write_text(json.dumps({"state_dir": str(state)}), encoding="utf-8")
                (root / "python.path").write_text(sys.executable, encoding="utf-8-sig")
                (root / "fixture.py").write_text(
                    "import ctypes, json, os, sys, time\nfrom pathlib import Path\n"
                    "k=ctypes.windll.kernel32; u=ctypes.windll.user32; "
                    "k.GetConsoleWindow.restype=ctypes.c_void_p; u.GetForegroundWindow.restype=ctypes.c_void_p; "
                    "u.IsWindowVisible.argtypes=[ctypes.c_void_p]; h=k.GetConsoleWindow()\n"
                    "print('fixture stdout: '+sys.argv[1],flush=True)\n"
                    "print('fixture native stderr',file=sys.stderr,flush=True)\n"
                    "time.sleep(2)\n"
                    "Path('after-stderr.tmp').write_text(json.dumps({'visible':bool(h and u.IsWindowVisible(h)),"
                    "'foreground':bool(h and h==u.GetForegroundWindow()),"
                    "'key_inherited':os.environ.get('CONTROL_PLANE_API_KEY')=='fixture-not-a-real-key'}))\n"
                    "Path('after-stderr.tmp').replace('after-stderr.json')\n"
                    "sys.exit(int(sys.argv[2]))\n", encoding="utf-8")
                (root / "start-tunnel.ps1").write_text(
                    "[CmdletBinding()]\nparam([string]$TunnelProfile)\n"
                    "$ErrorActionPreference='Stop'\n"
                    "$py=(Get-Content -LiteralPath (Join-Path $PSScriptRoot 'python.path') -Raw).Trim()\n"
                    "& $py (Join-Path $PSScriptRoot 'fixture.py') $TunnelProfile " + str(code) + "\n"
                    "exit $LASTEXITCODE\n", encoding="ascii")
                env = dict(os.environ, CONTROL_PLANE_API_KEY="fixture-not-a-real-key")
                proc = subprocess.Popen([str(host), "//B", "//Nologo", str(root / "Launch-ACP-Background.vbs"),
                                         "tunnel", "fixture-profile"], env=env)
                try:
                    self.assertEqual(proc.wait(timeout=40), 0)
                    deadline = time.monotonic() + 20
                    while not (root / "after-stderr.json").exists() and time.monotonic() < deadline:
                        time.sleep(.1)
                    self.assertTrue((root / "after-stderr.json").exists(), "detached tunnel did not finish")
                    deadline = time.monotonic() + 10
                    children = psutil.Process(proc.pid).children(recursive=True) if proc.poll() is None else []
                    psutil.wait_procs(children, timeout=10)
                    observed = json.loads((root / "after-stderr.json").read_text())
                    self.assertFalse(observed["visible"])
                    self.assertFalse(observed["foreground"])
                    self.assertTrue(observed["key_inherited"])
                    out = (state / "tunnel-background.out.log").read_text(errors="replace")
                    err = (state / "tunnel-background.err.log").read_text(errors="replace")
                    log = (state / "tunnel-background.log").read_text(errors="replace")
                    self.assertIn("fixture stdout: fixture-profile", out)
                    self.assertIn("fixture native stderr", err)
                    self.assertNotIn("fixture native stderr", out)
                    self.assertNotIn("fixture-not-a-real-key", out + err + log)
                    self.assertIn("Tunnel launcher detached for profile fixture-profile", log)
                    self.assertNotIn("RemoteException", log)
                    print("PS51_TUNNEL_NATIVE_STDERR", code, observed)
                finally:
                    children = [p for p in psutil.process_iter(["cmdline"]) if str(root / "fixture.py") in " ".join(p.info.get("cmdline") or [])]
                    if proc.poll() is None:
                        proc.terminate()
                    proc.wait(timeout=5)
                    for child in children:
                        try:
                            child.kill()
                        except (psutil.NoSuchProcess, psutil.AccessDenied):
                            pass
                    psutil.wait_procs(children, timeout=5)


if __name__ == "__main__":
    unittest.main()
