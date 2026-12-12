"""A stand-in `herdr` for Leaf, so Leaf's agent features talk to T3.

Leaf hands text to an agent through `herdr pane send-text` when HERDR_ENV says it runs in
Herdr, and opens an editor beside itself with `herdr pane split` + `pane run`. t3-open
starts Leaf with Herdr's variables and libexec/ first on PATH, so:
  send-text -> `t3 thread send` to the repo's thread (in the background; Leaf waits on us)
  split/run -> the editor command Leaf built, i.e. t3-open in edit mode
Everything else Leaf asks of Herdr succeeds without doing anything.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys

from . import config, t3
from .tools import copy, notify

ROOT = os.path.realpath(os.environ.get("REVIEW_BRIDGE_ROOT") or os.getcwd())


def context() -> str:
    """What t3-leaf-review says is under review, e.g. "commit abc123 (subject)"."""
    try:
        with open(config.state_file(ROOT, "context")) as f:
            return f.read().strip()
    except OSError:
        return ""


def send(text: str) -> None:
    text = text.replace("\x1b[200~", "").replace("\x1b[201~", "").strip()
    if not text:
        return
    ctx = context()
    if ctx:
        text = f"(Reviewing {ctx}; line numbers refer to that commit.)\n\n{text}"
    if os.fork() != 0:
        return  # Leaf blocks until we exit, and the t3 CLI takes about a second
    os.setsid()
    devnull = os.open(os.devnull, os.O_RDWR)
    for fd in (0, 1, 2):
        os.dup2(devnull, fd)  # Leaf reads our output until these close
    try:
        t3.send(ROOT, text)
    except Exception as error:
        copy(text)
        notify("Couldn't send to T3 (copied to clipboard)", str(error))
    os._exit(0)


def prewarm() -> None:
    """Looks the thread up as the window opens, so the first send doesn't wait for it."""
    try:
        t3.thread_for(ROOT)
    except Exception:
        pass  # send() reports it


def run(line: str) -> None:
    env = {**os.environ, "REVIEW_BRIDGE_MODE": "edit"}
    subprocess.Popen(["sh", "-c", line], env=env, start_new_session=True,
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def main(argv: list[str]) -> None:
    if argv == ["prewarm"]:
        return prewarm()
    if argv[:1] != ["pane"] or len(argv) < 2:
        return
    action, rest = argv[1], argv[2:]
    if action == "send-text" and len(rest) >= 2:
        send(rest[1])
    elif action == "split":
        print(json.dumps({"result": {"pane": {"pane_id": "t3-editor"}}}))
    elif action == "run" and len(rest) >= 2:
        run(rest[1])
    elif action == "list":
        print("[]")


if __name__ == "__main__":
    main(sys.argv[1:])
