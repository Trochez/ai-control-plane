#!/usr/bin/env bash
# Run locally as WSL root, only after stopping the ACP tunnel/worker and draining jobs.
set -euo pipefail
[[ $(id -u) == 0 ]] || { echo "Run locally as WSL root"; exit 1; }
src="$(cd "$(dirname "$0")/.." && pwd -P)"
target="/opt/acp-mcp/ai-control-plane-mcp"
operator="acpmcp"
[[ -x "$target/bin/acp-mcp" && -d "$target/acp_mcp" ]] || { echo "Unexpected gateway installation"; exit 1; }
id "$operator" >/dev/null
[[ "$(realpath "$target")" == "$target" ]] || { echo "Linked install refused"; exit 1; }
files=(tools.py cli.py store.py research_exec.py research_download.py research_qualify.py research_acceptance.py)
for file in "${files[@]}"; do
  [[ -f "$src/acp_mcp/$file" && ! -L "$src/acp_mcp/$file" ]] || exit 1
done
# Tests run as non-root with the current gateway Python, from the reviewed checkout.
runuser -u "$operator" -- env PYTHONDONTWRITEBYTECODE=1 "$target/.venv/bin/python" -m unittest discover -s "$src/tests" -v
backup="$(mktemp -d /opt/acp-mcp/backup-research-XXXXXXXX)"
chmod 700 "$backup"
for file in "${files[@]}"; do
  if [[ -e "$target/acp_mcp/$file" ]]; then cp -a "$target/acp_mcp/$file" "$backup/$file"; fi
done
rollback() {
  for file in "${files[@]}"; do
    if [[ -e "$backup/$file" ]]; then cp -a "$backup/$file" "$target/acp_mcp/$file"
    else rm -f "$target/acp_mcp/$file"; fi
  done
  echo "WSL_UPGRADE=ROLLED_BACK; BACKUP=$backup" >&2
}
trap rollback ERR
for file in "${files[@]}"; do
  install -o root -g root -m 0644 "$src/acp_mcp/$file" "$target/acp_mcp/$file.new"
  mv -f "$target/acp_mcp/$file.new" "$target/acp_mcp/$file"
done
runuser -u "$operator" -- "$target/bin/acp-mcp" selfcheck
trap - ERR
echo "WSL_UPGRADE=PASS; BACKUP=$backup"
echo "WSL_CONFIG=PRESERVED; STATE=PRESERVED"
