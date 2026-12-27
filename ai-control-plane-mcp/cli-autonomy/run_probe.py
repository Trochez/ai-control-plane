"""Run discovery probe with bounded time and forward diagnostics via stdout."""
import acp_background
import subprocess, sys
from pathlib import Path
try:
    result = subprocess.run([sys.executable, str(Path(__file__).with_name("probe.py")), sys.argv[1]], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=25,creationflags=acp_background.console_flags())
except subprocess.TimeoutExpired as exc:
    print("MCP_DISCOVERY_TIMEOUT", flush=True)
    if exc.stdout: print(exc.stdout.decode("utf-8", "replace"))
    sys.exit(1)
print(result.stdout.decode("utf-8", "replace"), end="", flush=True)
sys.exit(result.returncode)
