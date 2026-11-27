#!/usr/bin/env bash
set -euo pipefail
DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PYTHON="${PYTHON:-python3}"
"$PYTHON" - <<'PY'
import sys
assert sys.version_info >= (3,11), 'Python 3.11+ is required'
PY
"$PYTHON" -m venv "$DIR/.venv"
mkdir -p "$HOME/.config/acp-mcp" "$HOME/.local/state/acp-mcp" "$HOME/projects" "$DIR/bin"
chmod 700 "$HOME/.config/acp-mcp" "$HOME/.local/state/acp-mcp"
if [[ ! -f "$HOME/.config/acp-mcp/config.toml" ]]; then
  cp "$DIR/config.example.toml" "$HOME/.config/acp-mcp/config.toml"
  chmod 600 "$HOME/.config/acp-mcp/config.toml"
fi
cat > "$DIR/bin/acp-mcp" <<WRAPPER
#!/usr/bin/env bash
set -euo pipefail
export PYTHONPATH="$DIR\${PYTHONPATH:+:\$PYTHONPATH}"
exec "$DIR/.venv/bin/python" -m acp_mcp "\$@"
WRAPPER
chmod 700 "$DIR/bin/acp-mcp"
"$DIR/bin/acp-mcp" selfcheck
cat <<DONE
Installed locally, with NO third-party Python packages.
Edit $HOME/.config/acp-mcp/config.toml to set allowed roots and AI-loop commands.
Run: $DIR/bin/acp-mcp doctor
Run: $DIR/bin/acp-mcp serve stdio
For ChatGPT use Secure MCP Tunnel (see README.md).
DONE
