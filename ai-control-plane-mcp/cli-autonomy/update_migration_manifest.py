"""Verify or refresh the existing source manifest without expanding installation scope."""
import argparse
import hashlib
import json
import subprocess
from pathlib import Path

root = Path(__file__).resolve().parents[2]
manifest = root / 'ai-control-plane-mcp' / 'installed-source-manifest.json'
prefix = 'ai-control-plane-mcp/cli-autonomy/'
parser = argparse.ArgumentParser()
group = parser.add_mutually_exclusive_group(required=True)
group.add_argument('--check', action='store_true')
group.add_argument('--check-inventory', action='store_true')
group.add_argument('--refresh', action='store_true')
args = parser.parse_args()
data = json.loads(manifest.read_text(encoding='utf-8'))
paths = data['files']
if not paths:
    raise SystemExit('Empty source manifest')
tracked = set(subprocess.check_output(['git', '-C', str(root), 'ls-files', '-z']).decode().split('\0'))
if not set(paths) <= tracked:
    raise SystemExit('Manifest contains untracked or missing paths')
payload = [p for p in paths if p.startswith(prefix) and '/' not in p[len(prefix):]]
if not payload:
    raise SystemExit('Empty installed payload')
expected = {p: hashlib.sha256(subprocess.check_output(['git', '-C', str(root), 'show', ':' + p])).hexdigest() for p in paths}
if args.refresh:
    data['files'] = expected
    manifest.write_bytes((json.dumps(data, indent=2, ensure_ascii=False) + '\n').encode('utf-8'))
elif expected != paths:
    raise SystemExit('Manifest hash mismatch: ' + str([p for p in paths if paths[p] != expected[p]]))
print(f'MANIFEST_VERIFY=PASS source={len(paths)} installed_payload={len(payload)}')
