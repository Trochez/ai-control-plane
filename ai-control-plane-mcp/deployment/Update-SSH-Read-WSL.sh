#!/usr/bin/env bash
# Local WSL gateway only. Never invokes SSH or touches any VPS service.
set -euo pipefail
[[ $(id -u) == 0 ]] || { echo "Run from the local WSL root terminal"; exit 1; }
candidate="$(cd "$(dirname "$0")/.." && pwd -P)"
target=/opt/acp-mcp/ai-control-plane-mcp
operator=acpmcp
[[ -x "$target/bin/acp-mcp" && -x "$target/.venv/bin/python" && -d "$target/acp_mcp" ]] || { echo "Unexpected gateway installation"; exit 1; }
[[ "$(realpath "$target")" == "$target" ]] || { echo "Linked installation refused"; exit 1; }
id "$operator" >/dev/null
# Drain local jobs and stop only the local ACP tunnel before invoking this installer.
if pgrep -u "$operator" -f 'acp_mcp[[:space:]]+serve|acp-mcp[[:space:]]+serve' >/dev/null; then
  echo "Local gateway is serving. Drain jobs and stop the local ACP tunnel first."
  exit 1
fi
work="$(mktemp -d /opt/acp-mcp/ssh-read-stage-XXXXXXXX)"
chmod 755 "$work"
trap 'rm -rf -- "$work"' EXIT
cp -a "$target/acp_mcp" "$work/acp_mcp"
if [[ -d "$target/tests" ]]; then cp -a "$target/tests" "$work/tests"
else cp -a "$candidate/tests" "$work/tests"; fi
python3 "$candidate/deployment/patch-ssh-read-rc2.py" --stage "$work" --candidate "$candidate"
(
  cd "$work"
  runuser -u "$operator" -- env PYTHONDONTWRITEBYTECODE=1 "$target/.venv/bin/python" -m unittest discover -s tests -v
)
backup="$(mktemp -d /opt/acp-mcp/backup-ssh-read-XXXXXXXX)"
chmod 700 "$backup"
for file in tools.py cli.py server.py ssh_read.py; do
  if [[ -e "$target/acp_mcp/$file" ]]; then cp -a "$target/acp_mcp/$file" "$backup/$file"; fi
done
rollback() {
  trap - ERR
  for file in tools.py cli.py server.py ssh_read.py; do
    if [[ -e "$backup/$file" ]]; then cp -a "$backup/$file" "$target/acp_mcp/$file"
    else rm -f "$target/acp_mcp/$file"; fi
    rm -f "$target/acp_mcp/$file.new"
  done
  echo "WSL_SSH_READ=ROLLED_BACK; BACKUP=$backup" >&2
}
trap rollback ERR
for file in tools.py cli.py server.py ssh_read.py; do
  install -o root -g root -m 0644 "$work/acp_mcp/$file" "$target/acp_mcp/$file.new"
  mv -f "$target/acp_mcp/$file.new" "$target/acp_mcp/$file"
done
runuser -u "$operator" -- "$target/bin/acp-mcp" selfcheck
trap - ERR
echo "WSL_SSH_READ=PASS; BACKUP=$backup"
echo "CONFIG_AND_EXISTING_STATE_PRESERVED; VPS_UNCHANGED; LOCAL_REDISCOVERY_REQUIRED"
echo "Activate selected SSH read profiles explicitly as acpmcp from the local terminal."
