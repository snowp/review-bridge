"""Terminal backends: open a window with a fixed title running a command.

A backend returns the pid of the window's process when it can know it (window managers
that match by pid use it); every backend sets a title that programs can't change, for
window managers that match by title.
"""
from __future__ import annotations

import os
import platform

from . import config
from .tools import have, spawn_detached


class Terminal:
    name = ""

    def available(self) -> bool:
        raise NotImplementedError

    def open(self, title: str, cwd: str, argv: list[str], env: dict[str, str]) -> int | None:
        raise NotImplementedError


def _with_env(argv: list[str], env: dict[str, str]) -> list[str]:
    # Through `env`, so variables survive launchers that drop ours (macOS `open`).
    return ["env", *(f"{k}={v}" for k, v in env.items()), *argv]


class Alacritty(Terminal):
    name = "alacritty"

    def available(self) -> bool:
        return have("alacritty")

    def open(self, title, cwd, argv, env):
        return spawn_detached([
            "alacritty", "--class", "review-bridge", "--title", title, "--working-directory", cwd,
            "-o", "window.dynamic_title=false",
            # Leaf doesn't ask for the kitty keyboard protocol, so alacritty would send
            # ctrl+enter as Enter. Send its CSI-u code, which Leaf's crossterm still parses.
            "-o", 'keyboard.bindings=[{ key = "Return", mods = "Control", chars = "\\u001b[13;5u" }]',
            "-e", *_with_env(argv, env),
        ])


class Ghostty(Terminal):
    """Untested. Ghostty's `title` holds even when programs try to set their own."""
    name = "ghostty"

    def available(self) -> bool:
        return have("ghostty") or os.path.isdir("/Applications/Ghostty.app")

    def open(self, title, cwd, argv, env):
        args = [f"--title={title}", f"--working-directory={cwd}", "-e", *_with_env(argv, env)]
        if platform.system() == "Darwin":
            spawn_detached(["open", "-na", "Ghostty", "--args", *args])
            return None  # `open` doesn't tell us the new window's pid
        return spawn_detached(["ghostty", *args])


BACKENDS = [Alacritty(), Ghostty()]


def pick() -> Terminal:
    wanted = config.tool("terminal")
    for backend in BACKENDS:
        if (wanted == "auto" or wanted == backend.name) and backend.available():
            return backend
    raise SystemExit(f"review-bridge: no terminal available (config: terminal = {wanted})")
