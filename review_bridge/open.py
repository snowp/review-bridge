"""`t3-open <path>[:line[:col]]` (also `+line <path>`): what T3's "Open in editor" runs.

T3 Code only offers editors it knows by command name, so install this as `zed`. A folder
opens the repo's review window (Leaf); a file opens the repo's nvim at the line.
Env: REVIEW_BRIDGE_MODE=edit opens the file plainly (no Diffview, no Leaf).
"""
from __future__ import annotations

import os
import re
import subprocess
import sys

from . import REPO, config, repo, t3, windows
from .tools import spawn_detached

ZED_VERSION = "Zed 0.0.0 (review-bridge)"  # T3 lists Zed only if `zed --version` says "Zed"


def parse(args: list[str]) -> tuple[str, int | None, int | None]:
    path, line, col = None, None, None
    for arg in args:
        if arg.startswith("--"):
            continue  # editor flags T3 or Leaf may pass (--goto, --new-window, ...)
        plus = re.fullmatch(r"\+(\d+)", arg)
        if plus:
            line = int(plus.group(1))
        else:
            path = arg
    if path is None:
        raise SystemExit("usage: t3-open <path>[:line[:col]]")
    if not os.path.exists(path):
        m = re.fullmatch(r"(.*?):(\d+)(?::(\d+))?", path)
        if m:
            path, line, col = m.group(1), int(m.group(2)), int(m.group(3)) if m.group(3) else None
    return os.path.realpath(path), line, col


def review_env(root: str) -> dict[str, str]:
    """Leaf runs with a fake `herdr` first on PATH: its agent sends become `t3 thread send`."""
    return {
        "PATH": os.path.join(REPO, "libexec") + os.pathsep + os.environ.get("PATH", ""),
        "HERDR_ENV": "1",
        "HERDR_PANE_ID": "review-bridge",
        "LEAF_AGENT_PANE": "t3",
        "REVIEW_BRIDGE_ROOT": root,
        "EDITOR": os.path.join(REPO, "bin", "t3-open"),
    }


def open_review(root: str) -> None:
    if windows.focus_existing("leaf", root):
        return  # Leaf refreshes on its own
    t3.forget(root)
    env = {**os.environ, **review_env(root)}
    spawn_detached([os.path.join(REPO, "libexec", "herdr"), "prewarm"], env=env)
    windows.open_new("leaf", root, [os.path.join(REPO, "bin", "t3-leaf-review")], review_env(root))


def nvim_running(sock: str) -> bool:
    return os.path.exists(sock) and subprocess.run(
        ["nvim", "--server", sock, "--remote-expr", "1"], capture_output=True
    ).returncode == 0


def lua_str(s: str) -> str:
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'


def open_file(root: str, path: str, line: int | None, col: int | None, mode: str) -> None:
    sock = config.state_file(root, "nvim.sock")
    if nvim_running(sock):
        args = ", ".join([lua_str(path), str(line) if line else "v:null",
                          str(col) if col else "v:null", lua_str(mode)])
        subprocess.run(["nvim", "--server", sock, "--remote-expr",
                        f"luaeval('require(\"review_bridge\").open(_A[1], _A[2], _A[3], _A[4])', [{args}])"],
                       capture_output=True)
        windows.focus_existing("nvim", root)
        return
    try:
        os.remove(sock)
    except OSError:
        pass
    env = {"REVIEW_BRIDGE_PATH": path, "REVIEW_BRIDGE_LINE": str(line or ""),
           "REVIEW_BRIDGE_COL": str(col or ""), "REVIEW_BRIDGE_MODE": mode}
    windows.open_new("nvim", root, ["nvim", "--listen", sock], env)


def main(argv: list[str]) -> None:
    if argv[:1] == ["--version"]:
        print(ZED_VERSION)
        return
    path, line, col = parse(argv)
    mode = os.environ.get("REVIEW_BRIDGE_MODE", "")
    root = repo.root_of(path)
    if os.path.isdir(path) and mode != "edit":
        open_review(root)
    else:
        open_file(root, path, line, col, mode)


if __name__ == "__main__":
    main(sys.argv[1:])
