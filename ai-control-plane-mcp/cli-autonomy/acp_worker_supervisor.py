"""Single ACP worker guardian. No CLI jobs are submitted by this process."""
import contextlib
import datetime
import json
import os
from pathlib import Path
import subprocess
import sys
import time

import acp_background
import psutil


@contextlib.contextmanager
def exclusive(path):
    """OS-owned lock, released even if the supervisor crashes."""
    with path.open("a+b") as stream:
        stream.seek(0, 2)
        if stream.tell() == 0:
            stream.write(b"0")
            stream.flush()
        stream.seek(0)
        try:
            if os.name == "nt":
                import msvcrt
                msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            yield False
            return
        yield True


def worker_exists(bridge, config):
    """Check exact argv paths, not unrelated Python or stale PID files."""
    def normalized(value):
        return os.path.normcase(os.path.abspath(value))
    expected = [normalized(str(bridge)), "--config", normalized(str(config)), "worker"]
    for proc in psutil.process_iter(["cmdline"]):
        try:
            args = proc.info["cmdline"] or []
            if (len(args) == 5 and normalized(args[1]) == expected[0]
                    and args[2] == expected[1] and normalized(args[3]) == expected[2]
                    and args[4] == expected[3]):
                return True
        except (psutil.NoSuchProcess, psutil.AccessDenied, OSError, ValueError):
            continue
    return False


def supervise(config, delay=10):
    config = config.resolve(strict=True)
    base = config.parent
    bridge = base / "bridge.py"
    if not bridge.is_file():
        raise FileNotFoundError("bridge.py")
    state = Path(json.loads(config.read_text(encoding="utf-8-sig"))["state_dir"]).resolve()
    state.mkdir(parents=True, exist_ok=True)
    # No tunnel credentials in worker descendants.
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith("CONTROL_PLANE_")}
    env.update(PYTHONUTF8="1", PYTHONIOENCODING="utf-8")

    def event(message, **fields):
        with (state / "worker-supervisor.jsonl").open("a", encoding="utf-8") as stream:
            stream.write(json.dumps({"utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
                                     "event": message, **fields}) + "\n")

    with exclusive(state / "worker-supervisor.lock") as owned:
        if not owned:
            return 0
        event("SUPERVISOR_STARTED", pid=os.getpid())
        while True:
            if not worker_exists(bridge, config):
                try:
                    # Keep last-run diagnostics without unbounded logs per restart.
                    for name in ("worker-guardian.out.log", "worker-guardian.err.log"):
                        path = state / name
                        if path.exists():
                            os.replace(path, path.with_suffix(".log.previous"))
                    with (state / "worker-guardian.out.log").open("wb") as out, \
                            (state / "worker-guardian.err.log").open("wb") as err:
                        child = subprocess.Popen([sys.executable, str(bridge), "--config", str(config), "worker"],
                                                 cwd=base, env=env, stdin=subprocess.DEVNULL,
                                                 stdout=out, stderr=err, shell=False,
                                                 creationflags=acp_background.console_flags())
                        event("WORKER_STARTED", pid=child.pid)
                        code = child.wait()
                        event("WORKER_EXITED", exit_code=code)
                except OSError as exc:
                    # Error class only: local paths and secrets must not escape.
                    event("WORKER_LAUNCH_FAILED", error_type=type(exc).__name__)
            time.sleep(delay)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("Usage: acp_worker_supervisor.py CONFIG")
    raise SystemExit(supervise(Path(sys.argv[1])))
