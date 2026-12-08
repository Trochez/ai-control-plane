#!/usr/bin/env bash
# Explicit local root worker; no tunnel and no remote privilege escalation.
set -euo pipefail
[[ "$(id -u)" == 0 && -t 0 && -t 2 ]] || { echo 'Run in a locally opened interactive root terminal.' >&2; exit 1; }
base=/opt/acp-cli-autonomy
cfg=/root/.config/acp-cli-autonomy/config.json
[[ $# == 0 ]] || { echo 'Use the reviewed default root-owned installation/config.' >&2; exit 2; }
py="$base/.venv/bin/python"
[[ -x "$py" ]] || { echo 'Root-owned Python environment required.' >&2; exit 1; }
unset PYTHONPATH PYTHONHOME
export PYTHONNOUSERSITE=1 PYTHONUTF8=1 PYTHONIOENCODING=utf-8
umask 077
"$py" -I - "$base" "$cfg" <<'PY'
import os,sys,json
from pathlib import Path
base,cfg=map(Path,sys.argv[1:])
def trusted(path):
    path=Path(path)
    if not path.is_absolute() or not path.exists():raise SystemExit("Missing/relative trusted path: "+str(path))
    for p in (path,*path.parents):
        if p.is_symlink():
            # Python executable symlinks must themselves be root-owned;
            # their resolved targets must meet the same trust checks.
            if p.lstat().st_uid!=0:raise SystemExit("Untrusted link: "+str(p))
            trusted(p.resolve(strict=True))
        else:
            st=p.stat()
            if st.st_uid!=0 or st.st_mode&0o022:raise SystemExit("Unsafe ownership/mode: "+str(p))
trusted(base);trusted(cfg)
if cfg.stat().st_mode&0o077:raise SystemExit("Root config must be private (0600)")
for p in base.rglob("*"):trusted(p)
c=json.loads(cfg.read_text())
state=Path(c["state_dir"])
trusted(state)
if state.stat().st_mode&0o077:raise SystemExit("Root state must be private (0700)")
if state!=Path("/root/.local/state/acp-cli-autonomy"):raise SystemExit("Separate root state required")
for a in c["adapters"].values():
    for field in ("start","resume"):
        if field in a:trusted(a[field][0])
for root in c["workspaces"].values():
    trusted(Path(root))
import psutil
sys.path.insert(0,str(base))
import bridge
validated=bridge.load(cfg)
if not bridge.adaptive_policy.parse_adaptive_policy(validated).is_adaptive():raise SystemExit("Adaptive policy required")
print("ROOT_WORKER_PREFLIGHT=PASS")
PY
echo 'WARNING: local root worker runs reviewed CLI tasks with root privileges; not an OS sandbox. Do not connect it to a remote tunnel.' >&2
read -r -p 'Type START_LOCAL_ROOT_WORKER to continue: ' answer
[[ "$answer" == START_LOCAL_ROOT_WORKER ]] || exit 1
exec "$py" -I -c 'import sys,runpy; base=sys.argv.pop(1);sys.path.insert(0,base);sys.argv[0]=base+"/bridge.py";runpy.run_path(sys.argv[0],run_name="__main__")' "$base" --config "$cfg" worker
