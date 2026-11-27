"""Defense-in-depth filesystem and process policy."""
from __future__ import annotations

import os
import re
from pathlib import Path
from .config import Config

class Denied(ValueError):
    pass

_SECRET_RE = re.compile(r"(?i)(^\.env($|\.)|\.(?:pem|p12|pfx|key|kdbx)$|(^|[._-])(secret|token|password|credential|private[-_]?key)([._-]|$)|^id_(?:rsa|ecdsa|ed25519))")

class Policy:
    def __init__(self, config: Config):
        self.cfg = config

    def check_name(self, component: str) -> None:
        low = component.lower()
        if low in self.cfg.denied_names or _SECRET_RE.search(component):
            raise Denied("Protected credential or secret path")

    def path(self, root: str, relative: str, *, write: bool = False) -> Path:
        if root not in self.cfg.roots:
            raise Denied(f"Unknown root: {root}. Use list_roots")
        if not isinstance(relative, str) or '\x00' in relative or relative.startswith(('~', '/')):
            raise Denied("Use relative path without NUL, absolute paths or home expansion")
        base = self.cfg.roots[root]
        raw = Path(relative)
        if raw.is_absolute() or any(part in ('..', '') for part in raw.parts):
            raise Denied("Parent traversal and absolute paths forbidden")
        for part in raw.parts:
            self.check_name(part)
        target = base.joinpath(raw)
        try:
            resolved = target.resolve(strict=False)
        except (RuntimeError, OSError) as exc:
            raise Denied("Invalid path") from exc
        if resolved != base and not resolved.is_relative_to(base):
            raise Denied("Symlink traversal escapes configured root")
        # A harmless-looking symlink can point to a secret *within* the same root.
        # Re-check the resolved path components as well as the requested spelling.
        for part in resolved.relative_to(base).parts:
            self.check_name(part)
        if resolved == base and write:
            raise Denied("Cannot write to root directory itself")
        # Symlinks within roots are rejected for writes to avoid time-of-check races.
        if write:
            probe = base
            for part in raw.parts:
                probe = probe / part
                if probe.is_symlink():
                    raise Denied("Writing through symlinks is forbidden")
        return resolved

    def ensure_file(self, path: Path) -> None:
        if not path.is_file():
            raise Denied("File not found or not a regular file")
        if path.stat().st_size > self.cfg.max_read_bytes:
            raise Denied("File exceeds read limit")

    def safe_command(self, argv: list[str]) -> None:
        if not isinstance(argv, list) or not 1 <= len(argv) <= 48:
            raise Denied("argv must contain 1 to 48 elements")
        for item in argv:
            if not isinstance(item, str) or len(item) > 4096 or any(ord(c) < 32 for c in item):
                raise Denied("Invalid command argument")
        if len(' '.join(argv)) > 12000:
            raise Denied("Command too long")

    def safe_ssh_host(self, alias: str) -> dict:
        host = self.cfg.ssh_hosts.get(alias)
        if not host:
            raise Denied("SSH host not configured")
        for field in ('hostname','user'):
            val = host[field]
            if not re.fullmatch(r'[A-Za-z0-9_.@-]{1,253}', val) or val.startswith('-'):
                raise Denied(f"Invalid SSH {field}")
        return host
