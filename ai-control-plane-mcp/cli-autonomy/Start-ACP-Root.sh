#!/usr/bin/env bash
# Local root-only gateway. Never attach this instance to the remote ACP tunnel.
set -euo pipefail
[[ "$(id -u)" == 0 && -t 0 && -t 2 ]] || { echo 'Run locally in an interactive root terminal.' >&2; exit 1; }
base=/opt/acp-mcp/ai-control-plane-mcp
if [[ $# == 1 ]]; then base="$1"; elif [[ $# != 0 ]]; then exit 2; fi
cfg=/root/.config/acp-mcp-root/config.toml
state=/root/.local/state/acp-mcp-root
[[ "$base" == /* && -x "$base/bin/acp-mcp" && -f "$cfg" ]] || { echo 'Reviewed root-owned installation and separate config required.' >&2; exit 1; }
python3 - "$base" "$cfg" "$state" <<'PY'
import os,sys,tomllib
from pathlib import Path
base,cfg,state=map(Path,sys.argv[1:])
def trusted(p):
    if p.is_symlink() or not p.exists(): raise SystemExit(f'Linked/missing path: {p}')
    for q in (p,*p.parents):
        st=q.lstat()
        if q.is_symlink() or st.st_uid!=0 or st.st_mode & 0o022:
            raise SystemExit(f'Not root-owned/non-writable by others: {q}')
trusted(base);trusted(base/'bin/acp-mcp');trusted(cfg);trusted(state)
if cfg.stat().st_mode & 0o077 or state.stat().st_mode & 0o077:
    raise SystemExit('Use chmod 600 for config and chmod 700 for state.')
for name in ('acp_mcp','.venv','bin'):
    folder=base/name
    trusted(folder)
    for q in folder.rglob('*'):
        if q.is_symlink():
            trusted(q.resolve(strict=True))
            if q.lstat().st_uid!=0: raise SystemExit(f'Untrusted link: {q}')
        elif q.stat().st_uid!=0 or q.stat().st_mode & 0o022:
            raise SystemExit(f'Untrusted installed path: {q}')
with cfg.open('rb') as f: data=tomllib.load(f)
server=data.get('server',{})
if server.get('state_dir')!=str(state) or server.get('host','127.0.0.1')!='127.0.0.1' or server.get('port')!=8766:
    raise SystemExit('Use explicit separate root state, host 127.0.0.1, port 8766.')
if server.get('allow_unauthenticated_loopback',False) or server.get('http_token_env','ACP_HTTP_BEARER_TOKEN')!='ACP_HTTP_BEARER_TOKEN':
    raise SystemExit('Authenticated loopback only.')
if len(os.environ.get('ACP_HTTP_BEARER_TOKEN',''))<24:
    raise SystemExit('Set a separate root-instance bearer token locally.')
print('ROOT_CONFIG_PREFLIGHT=PASS')
PY
echo 'WARNING: this local gateway runs as root. Exact action approvals remain required; do not attach the remote tunnel.' >&2
read -r -p 'Type START_LOCAL_ROOT to continue: ' answer
[[ "$answer" == START_LOCAL_ROOT ]] || exit 1
umask 077
exec "$base/bin/acp-mcp" --config "$cfg" serve http
