"""Finding the repository and what to compare it against (git, or jj that shares a .git)."""
from __future__ import annotations

import os
import subprocess

# The same bases Leaf's `diff --branch` tries, in its order.
BASES = ("origin/HEAD", "origin/main", "origin/master", "main", "master")


def git(root: str, *args: str) -> str | None:
    out = subprocess.run(["git", "-C", root, *args], capture_output=True, text=True)
    return out.stdout.strip() if out.returncode == 0 else None


def root_of(path: str) -> str:
    folder = path if os.path.isdir(path) else os.path.dirname(path)
    found = git(folder, "rev-parse", "--show-toplevel")
    if not found:
        out = subprocess.run(["jj", "root"], cwd=folder, capture_output=True, text=True) \
            if _have_jj() else None
        found = out.stdout.strip() if out and out.returncode == 0 else None
    return os.path.realpath(found or folder)


def main_checkout(root: str) -> str:
    """The main repo folder, for a path inside one of its git worktrees."""
    common = git(root, "rev-parse", "--path-format=absolute", "--git-common-dir")
    return os.path.realpath(os.path.dirname(common)) if common else root


def base(root: str) -> str | None:
    for candidate in BASES:
        if git(root, "rev-parse", "--verify", "--quiet", f"{candidate}^{{commit}}") is not None:
            return candidate
    return None


def _have_jj() -> bool:
    from .tools import have
    return have("jj")
