"""Window manager backends: bring an existing window (by pid or title) into view.

`focus` returns False when the window can't be found, and the caller opens a new one.
"""
from __future__ import annotations

import json
import os
import subprocess

from . import config
from .tools import have


class WindowManager:
    name = ""

    def available(self) -> bool:
        raise NotImplementedError

    def focus(self, pid: int | None, title: str) -> bool:
        raise NotImplementedError


def _json(argv: list[str]):
    out = subprocess.run(argv, capture_output=True, text=True)
    if out.returncode != 0:
        return None
    try:
        return json.loads(out.stdout)
    except ValueError:
        return None


class Niri(WindowManager):
    name = "niri"

    def available(self) -> bool:
        return have("niri") and bool(os.environ.get("NIRI_SOCKET"))

    def focus(self, pid, title):
        windows = _json(["niri", "msg", "-j", "windows"]) or []
        match = next((w for w in windows if pid and w.get("pid") == pid), None) \
            or next((w for w in windows if w.get("title") == title), None)
        if not match:
            return False
        subprocess.run(["niri", "msg", "action", "focus-window", "--id", str(match["id"])],
                       capture_output=True)
        return True


class Paneru(WindowManager):
    """Untested. Paneru's query has no pids, so windows are found by title. Its CLI focuses
    by column on the shown virtual workspace, so switch to the window's workspace first."""
    name = "paneru"

    def available(self) -> bool:
        return have("paneru")

    def focus(self, pid, title):
        state = _json(["paneru", "query", "state", "--json"]) or {}
        for workspace in state.get("virtual_workspaces", []):
            for window in workspace.get("windows", []):
                if window.get("title") != title or window.get("column") is None:
                    continue
                if not workspace.get("active"):
                    subprocess.run(["paneru", "send-cmd", "window", "virtualnum",
                                    str(workspace["number"])], capture_output=True)
                subprocess.run(["paneru", "send-cmd", "window", "focus",
                                str(window["column"] + 1)], capture_output=True)
                return True
        return False


class NoWindowManager(WindowManager):
    """Can't focus anything: a window that's still open is left where it is."""
    name = "none"

    def available(self) -> bool:
        return True

    def focus(self, pid, title):
        from .tools import alive
        return alive(pid)


BACKENDS = [Niri(), Paneru(), NoWindowManager()]


def pick() -> WindowManager:
    wanted = config.tool("wm")
    for backend in BACKENDS:
        if (wanted == "auto" or wanted == backend.name) and backend.available():
            return backend
    raise SystemExit(f"review-bridge: window manager {wanted!r} isn't available")
