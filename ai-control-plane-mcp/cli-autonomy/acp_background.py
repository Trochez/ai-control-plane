"""Windows console suppression for ACP-owned non-interactive subprocesses.

Do not use this for user-requested interactive launches. CREATE_NO_WINDOW
does not hide GUI applications and does not guarantee third-party descendants
will refrain from creating their own windows.
"""
import os
import subprocess


def console_flags() -> int:
    """Keep stdout/stderr, exit status and process custody unchanged."""
    return subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
