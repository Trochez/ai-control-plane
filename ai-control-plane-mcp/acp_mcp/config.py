"""Configuration for a single-user, local-first MCP gateway.

Only the operator may change this TOML file.  Never make the config directory
accessible through MCP writable roots.
"""
from __future__ import annotations

import os
import stat
import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Any


def expand(path: str) -> Path:
    return Path(os.path.expandvars(os.path.expanduser(path))).resolve()


@dataclass(frozen=True)
class Config:
    path: Path
    state_dir: Path
    roots: dict[str, Path]
    denied_names: tuple[str, ...]
    max_read_bytes: int
    max_write_bytes: int
    host: str
    port: int
    allowed_origins: tuple[str, ...]
    http_bearer_token: str | None
    allow_unauthenticated_loopback: bool
    enable_docker_read: bool
    ai_loop_start: Path | None
    ai_loop_preflight: Path | None
    agent_env_allowlist: tuple[str, ...]
    ssh_hosts: dict[str, dict[str, Any]]
    services: dict[str, dict[str, Any]]
    workspace_agents: dict[str, dict[str, Any]]
    command_timeout: int
    max_tool_output: int


def load(path: str | Path | None = None) -> Config:
    config_path = expand(str(path or os.getenv("ACP_CONFIG", "~/.config/acp-mcp/config.toml")))
    if not config_path.is_file():
        raise RuntimeError(f"Config not found: {config_path}. Copy config.example.toml and set ACP_CONFIG.")
    # If auth credentials exist in this file, don't let other users read it.
    mode = stat.S_IMODE(config_path.stat().st_mode)
    if mode & 0o022:
        raise RuntimeError(f"Insecure config permissions {oct(mode)}: remove group/other write permissions")
    with config_path.open("rb") as handle:
        data = tomllib.load(handle)
    root_items = data.get("roots", {})
    if not root_items:
        raise RuntimeError("Configure at least one explicit [roots] entry")
    roots: dict[str, Path] = {}
    for alias, location in root_items.items():
        if not alias.isidentifier() or not isinstance(location, str):
            raise ValueError("Root aliases must be identifiers and paths must be strings")
        path_value = expand(location)
        if path_value == Path(path_value.anchor):
            raise ValueError("Refusing to expose filesystem root; configure narrow roots")
        if not path_value.is_dir():
            raise ValueError(f"Root does not exist: {path_value}")
        roots[alias] = path_value
    source_dir = Path(__file__).resolve().parent.parent
    for name, root in roots.items():
        if config_path == root or config_path.is_relative_to(root):
            raise ValueError(f"Config file must be outside exposed root {name}")
        if source_dir == root or source_dir.is_relative_to(root):
            raise ValueError(f"Gateway source code must be outside exposed root {name}")
    server = data.get("server", {})
    policy = data.get("policy", {})
    agent = data.get("agent", {})
    ssh = data.get("ssh", {}).get("hosts", {})
    services = data.get("services", {})
    workspace_agents = data.get("workspace_agents", {})
    state_dir = expand(server.get("state_dir", "~/.local/state/acp-mcp"))
    for name, root in roots.items():
        if root == state_dir or state_dir.is_relative_to(root) or root.is_relative_to(state_dir):
            raise ValueError(f"State directory overlaps MCP root {name}; place it outside all roots")
    host = server.get("host", "127.0.0.1")
    if host not in ("127.0.0.1", "::1", "localhost"):
        raise ValueError("Public listening is intentionally disabled. Use Secure MCP Tunnel.")
    token_env = server.get("http_token_env", "ACP_HTTP_BEARER_TOKEN")
    token = os.getenv(token_env, "") or None
    if token is not None and len(token) < 24:
        raise ValueError("HTTP bearer token must be at least 24 characters")
    for alias, entry in ssh.items():
        if not alias.isidentifier() or not isinstance(entry, dict):
            raise ValueError("Invalid SSH host alias")
        if not entry.get("hostname") or not entry.get("user"):
            raise ValueError(f"SSH host {alias}: hostname and user required")
    return Config(
        path=config_path,
        state_dir=state_dir,
        roots=roots,
        denied_names=tuple(str(s).lower() for s in policy.get("denied_names", [
            ".env", ".aws", ".ssh", ".kube", ".gnupg", ".config", ".git-credentials",
            ".npmrc", ".pypirc", ".netrc", ".git", ".venv", ".bash_history", ".zsh_history", ".docker", ".azure", ".local", ".terraform", "id_rsa", "id_ed25519", "credentials", "secrets",
        ])),
        max_read_bytes=int(policy.get("max_read_bytes", 262144)),
        max_write_bytes=int(policy.get("max_write_bytes", 1048576)),
        host=host,
        port=int(server.get("port", 8765)),
        allowed_origins=tuple(server.get("allowed_origins", [])),
        http_bearer_token=token,
        allow_unauthenticated_loopback=bool(server.get("allow_unauthenticated_loopback", False)),
        enable_docker_read=bool(policy.get("enable_docker_read", False)),
        ai_loop_start=expand(agent["start_command"]) if agent.get("start_command") else None,
        ai_loop_preflight=expand(agent["preflight_command"]) if agent.get("preflight_command") else None,
        agent_env_allowlist=tuple(x for x in agent.get('env_allowlist', []) if x.isidentifier()),
        ssh_hosts=ssh,
        services=services,
        workspace_agents=workspace_agents,
        command_timeout=max(1, min(int(policy.get("command_timeout", 60)), 300)),
        max_tool_output=max(1024, min(int(policy.get("max_tool_output", 50000)), 200000)),
    )
