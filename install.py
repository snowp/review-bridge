#!/usr/bin/env python3
"""Install review-bridge for this user: `./install.py [--dry-run]`. Safe to re-run.

Links the commands into ~/.local/bin (plus `zed` -> t3-open, the name T3 Code looks for),
copies a Leaf config if there is none, and moves anything it replaces into
~/.local/state/review-bridge/backup-<time>/.
"""
from __future__ import annotations

import os
import shutil
import sys
import time

REPO = os.path.dirname(os.path.realpath(__file__))
HOME = os.path.expanduser("~")
BIN = os.path.join(HOME, ".local", "bin")
LINKS = {
    "t3-open": "bin/t3-open",
    "zed": "bin/t3-open",
    "t3-leaf-review": "bin/t3-leaf-review",
    "t3-update": "bin/t3-update",
}
# Files from the setup this repo replaced.
LEGACY = [os.path.join(BIN, "t3-nvim"), os.path.join(HOME, ".local", "share", "t3-leaf")]
LEAF_CONFIG = os.path.join(
    os.environ.get("XDG_CONFIG_HOME") or os.path.join(HOME, ".config"), "leaf", "config.toml"
)

dry = "--dry-run" in sys.argv
backup_dir = os.path.join(HOME, ".local", "state", "review-bridge",
                          time.strftime("backup-%Y%m%d-%H%M%S"))


def act(message: str, fn=None) -> None:
    print(("would " if dry else "") + message)
    if not dry and fn:
        fn()


def backup(path: str) -> None:
    def move():
        os.makedirs(backup_dir, exist_ok=True)
        shutil.move(path, os.path.join(backup_dir, os.path.basename(path)))
    act(f"move {path} to {backup_dir}/", move)


def main() -> None:
    os.makedirs(BIN, exist_ok=True)
    for name, rel in LINKS.items():
        link, target = os.path.join(BIN, name), os.path.join(REPO, rel)
        if os.path.islink(link) and os.path.realpath(link) == target:
            continue
        if os.path.lexists(link):
            backup(link)
        act(f"link {link} -> {target}", lambda: os.symlink(target, link))

    for path in LEGACY:
        if os.path.lexists(path):
            backup(path)

    if not os.path.exists(LEAF_CONFIG):
        def copy():
            os.makedirs(os.path.dirname(LEAF_CONFIG), exist_ok=True)
            shutil.copy(os.path.join(REPO, "leaf", "config.toml"), LEAF_CONFIG)
        act(f"copy leaf/config.toml to {LEAF_CONFIG}", copy)

    if BIN not in os.environ.get("PATH", "").split(os.pathsep):
        print(f"\nnote: {BIN} isn't on PATH; T3 Code finds `zed` through your login shell's PATH.")
    if os.path.isdir("/Applications/Zed.app"):
        print("\nnote: Zed.app is installed. T3 Code on macOS prefers the app bundle over the "
              "`zed` command, so its Zed entry won't reach t3-open.")
    for tool in ("leaf", "fzf", "nvim", "t3"):
        if not shutil.which(tool):
            print(f"note: `{tool}` isn't installed; see README.md")
    print(f"""
nvim: add this repo as a plugin, e.g. with vim.pack:
  vim.pack.add({{ 'https://<your-remote>/review-bridge' }})
or while developing it: vim.opt.rtp:prepend('{REPO}')""")


if __name__ == "__main__":
    main()
