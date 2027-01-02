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
changed_payload = {
    'ai-control-plane-mcp/cli-autonomy/Invoke-ACP-Maintenance.ps1',
    'ai-control-plane-mcp/cli-autonomy/acp_combined_dispatch_candidate_20261214.py',
    'ai-control-plane-mcp/cli-autonomy/acp_delivery_contract_candidate_20261214.py',
    'ai-control-plane-mcp/cli-autonomy/normal_batches.py',
    'ai-control-plane-mcp/cli-autonomy/Start-ACP-TunnelBackground.ps1',
    'ai-control-plane-mcp/cli-autonomy/test_background.py',
    'ai-control-plane-mcp/cli-autonomy/ACP-DailyHealth.ps1',
    'ai-control-plane-mcp/cli-autonomy/Migrate-ACP-Coordinator.ps1',
}
if args.refresh:
    paths.setdefault('ai-control-plane-mcp/cli-autonomy/Invoke-ACP-Maintenance.ps1', '')
if args.refresh and not changed_payload <= set(paths):
    raise SystemExit('Manifest inventory does not include every changed installed payload')
payload = [p for p in paths if p.startswith(prefix) and '/' not in p[len(prefix):]]
if not payload:
    raise SystemExit('Empty installed payload')
expected = {p: hashlib.sha256(subprocess.check_output(['git', '-C', str(root), 'show', ':' + p])).hexdigest() for p in paths}
if args.check:
    checkout_mismatches = []
    for p in payload:
        checkout = (root / p).read_bytes()
        if hashlib.sha256(checkout).hexdigest() != expected[p]:
            checkout_mismatches.append(p)
    if checkout_mismatches:
        raise SystemExit('Windows checkout payload hash mismatch: ' + str(checkout_mismatches))
if args.refresh:
    data['files'] = expected
    manifest.write_bytes((json.dumps(data, indent=2, ensure_ascii=False) + '\n').encode('utf-8'))
elif expected != paths:
    raise SystemExit('Manifest hash mismatch: ' + str([p for p in paths if paths[p] != expected[p]]))
print(f'MANIFEST_VERIFY=PASS source={len(paths)} installed_payload={len(payload)}')
