# Run in Windows PowerShell. Assumes this project is in a folder accessible from WSL.
# Requires WSL2 Ubuntu with python3 >= 3.11, python3-venv.
param([string]$WslProjectPath)
if (-not $WslProjectPath) {
  Write-Host 'Provide the path to this extracted directory inside WSL, e.g. /mnt/d/works/ai-control-plane-mcp' -ForegroundColor Yellow
  exit 1
}
wsl.exe -- bash -lc "cd '$WslProjectPath' && ./install-local.sh && ./bin/acp-mcp doctor"
