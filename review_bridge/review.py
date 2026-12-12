"""`t3-leaf-review`: the review window's loop. Runs inside the window t3-open opened.

With more than one commit since the base, a picker (fzf) offers the whole branch,
uncommitted changes, or one commit; `q` in Leaf comes back to it and esc closes the window.
Otherwise Leaf opens the branch diff (or uncommitted changes, with no base) directly.
"""
from __future__ import annotations

import os
import subprocess
import sys

from . import config, repo
from .tools import write_atomic

PREVIEW = """case {1} in
  branch) git log --oneline "$FORK"..HEAD; echo; git diff --stat "$FORK" ;;
  working) git status --short ;;
  *) git show --stat --format='%h %s%n%an, %ar%n%n%b' {1} ;;
esac"""


def leaf(*args: str) -> None:
    subprocess.run(["leaf", "diff", *args])


def commits(root: str, fork: str) -> list[tuple[str, str]]:
    out = repo.git(root, "log", "--format=%h%x09%s", f"{fork}..HEAD") or ""
    return [tuple(line.split("\t", 1)) for line in out.splitlines() if "\t" in line]


def main() -> None:
    root = os.path.realpath(os.environ.get("REVIEW_BRIDGE_ROOT") or os.getcwd())
    ctx_file = config.state_file(root, "context")
    set_context = lambda text: write_atomic(ctx_file, text)
    set_context("")

    base = repo.base(root)
    fork = repo.git(root, "merge-base", base, "HEAD") if base else None
    if not fork:
        os.execvp("leaf", ["leaf", "diff"])
    if len(commits(root, fork)) <= 1:
        os.execvp("leaf", ["leaf", "diff", "--branch"])

    reviewed: set[str] = set()
    pos = 1
    while True:
        listed = commits(root, fork)
        dirty = " + uncommitted" if repo.git(root, "status", "--porcelain") else ""
        rows = [("branch", f"Whole branch ({len(listed)} commits{dirty})"),
                ("working", "Uncommitted changes")]
        rows += [(sha, f"{'✓' if sha in reviewed else ' '} {sha}  {subject}") for sha, subject in listed]
        pick = subprocess.run(
            ["fzf", "--delimiter=\t", "--with-nth=2", "--no-sort", "--layout=reverse",
             "--info=hidden", "--with-shell=bash -c", f"--bind=load:pos({pos})",
             f"--header=leaf · {os.path.basename(root)} vs {base}   enter: review · esc: close",
             "--preview-window=down,40%,wrap", f"--preview={PREVIEW}"],
            input="".join(f"{key}\t{label}\n" for key, label in rows),
            stdout=subprocess.PIPE, text=True, env={**os.environ, "FORK": fork},
        )
        if pick.returncode != 0:
            return
        key = pick.stdout.split("\t", 1)[0]
        pos = next((i + 1 for i, (k, _) in enumerate(rows) if k == key), 1)
        if key == "branch":
            leaf("--branch")
        elif key == "working":
            leaf()
        else:
            subject = dict(listed).get(key, "")
            set_context(f"commit {key} ({subject})")
            leaf(f"{key}^!")
            set_context("")
            reviewed.add(key)
            pos += 1  # land on the next commit


if __name__ == "__main__":
    main()
