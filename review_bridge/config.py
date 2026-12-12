"""~/.config/review-bridge/config.ini (INI, since macOS's stock Python predates tomllib).

    [tools]
    terminal = auto     ; alacritty | ghostty | auto
    wm = auto           ; niri | paneru | none | auto
"""
from __future__ import annotations

import configparser
import hashlib
import os

CONFIG_PATH = os.path.join(
    os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config"), "review-bridge", "config.ini"
)


def tool(name: str) -> str:
    parser = configparser.ConfigParser()
    parser.read(CONFIG_PATH)
    return parser.get("tools", name, fallback="auto").strip() or "auto"


def state_dir() -> str:
    """Per-session scratch: sockets, window handles, cached thread ids."""
    base = os.environ.get("XDG_RUNTIME_DIR") or os.environ.get("TMPDIR") or "/tmp"
    path = os.path.join(base, "review-bridge")
    os.makedirs(path, exist_ok=True)
    return path


def repo_key(root: str) -> str:
    return hashlib.sha1(root.encode()).hexdigest()[:12]


def state_file(root: str, kind: str) -> str:
    return os.path.join(state_dir(), f"{repo_key(root)}.{kind}")
