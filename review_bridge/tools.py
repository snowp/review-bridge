"""Small host helpers picked by which commands exist, not by OS."""
from __future__ import annotations

import json
import os
import shutil
import subprocess


def have(cmd: str) -> bool:
    return shutil.which(cmd) is not None


def spawn_detached(argv: list[str], env: dict[str, str] | None = None, cwd: str | None = None) -> int:
    """Starts argv in its own session so it outlives us; returns its pid."""
    proc = subprocess.Popen(
        argv, env=env, cwd=cwd, start_new_session=True,
        stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    return proc.pid


def alive(pid: int | None) -> bool:
    if not pid:
        return False
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    # A child we spawned and never reaped would look alive forever as a zombie.
    try:
        done, _ = os.waitpid(pid, os.WNOHANG)
        return done == 0
    except ChildProcessError:
        return True


def copy(text: str) -> bool:
    for argv in (["wl-copy"], ["xclip", "-selection", "clipboard"], ["pbcopy"]):
        if have(argv[0]):
            return subprocess.run(argv, input=text, text=True).returncode == 0
    return False


def notify(title: str, body: str) -> None:
    body = body[:300]
    if have("notify-send"):
        subprocess.run(["notify-send", "-a", "review-bridge", title, body], check=False)
    elif have("osascript"):
        script = f"display notification {json.dumps(body)} with title {json.dumps(title)}"
        subprocess.run(["osascript", "-e", script], check=False)


def read_json(path: str) -> dict:
    try:
        with open(path) as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def write_atomic(path: str, data: str) -> None:
    tmp = f"{path}.{os.getpid()}.tmp"
    with open(tmp, "w") as f:
        f.write(data)
    os.replace(tmp, path)  # readers never see half a file
