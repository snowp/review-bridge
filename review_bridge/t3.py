"""Finding a repo's T3 thread and sending it text, through the `t3` CLI."""
from __future__ import annotations

import json
import os
import subprocess
from concurrent.futures import ThreadPoolExecutor

from . import config, repo
from .tools import write_atomic

CANDIDATES = 8


class NoThread(Exception):
    pass


def _json(*args: str):
    out = subprocess.run(["t3", *args, "--json"], capture_output=True, text=True)
    if out.returncode != 0:
        return None
    try:
        return json.loads(out.stdout)
    except ValueError:
        return None


def resolve(root: str) -> str:
    """The thread whose worktree is `root`; in the main checkout, the newest local thread.

    `t3 thread list` doesn't say where a thread works, so the newest few are shown in parallel.
    """
    main = repo.main_checkout(root)
    threads = _json("thread", "list", "--project", root)
    if threads is None and main != root:
        threads = _json("thread", "list", "--project", main)
    if not threads:
        raise NoThread(f"no T3 project or threads for {root}")
    threads = sorted(
        threads, key=lambda t: (not t.get("settled"), t.get("updatedAt") or ""), reverse=True
    )[:CANDIDATES]

    def worktree(t):
        shown = _json("thread", "show", t["threadId"], "--messages", "0") or {}
        path = shown.get("thread", {}).get("worktreePath")
        return t, (os.path.realpath(path) if path else None)

    with ThreadPoolExecutor(len(threads)) as pool:
        shown = list(pool.map(worktree, threads))  # keeps newest-first order
    for t, path in shown:
        if path == root:
            return t["threadId"]
    if root == main:
        for t, path in shown:
            if path is None:
                return t["threadId"]
    raise NoThread(f"no T3 thread works in {root}")


def thread_for(root: str) -> str:
    cache = config.state_file(root, "thread")
    try:
        with open(cache) as f:
            cached = f.read().strip()
        if cached:
            return cached
    except OSError:
        pass
    found = resolve(root)
    write_atomic(cache, found)
    return found


def forget(root: str) -> None:
    try:
        os.remove(config.state_file(root, "thread"))
    except OSError:
        pass


def send(root: str, text: str) -> None:
    thread = thread_for(root)
    out = subprocess.run(["t3", "thread", "send", thread, "-"], input=text, text=True,
                         capture_output=True)
    if out.returncode != 0:
        forget(root)  # the thread may be gone; look it up again next time
        raise RuntimeError(out.stderr.strip() or out.stdout.strip() or "t3 thread send failed")
