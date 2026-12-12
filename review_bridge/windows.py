"""One window per repo and purpose: focus it if it's open, otherwise open it."""
from __future__ import annotations

import json
import os

from . import config, terminals, wms
from .tools import read_json, write_atomic


def title(kind: str, root: str) -> str:
    return f"{kind} · {os.path.basename(root)} · {config.repo_key(root)[:4]}"


def focus_existing(kind: str, root: str) -> bool:
    handle = read_json(config.state_file(root, f"{kind}.window"))
    return bool(handle) and wms.pick().focus(handle.get("pid"), title(kind, root))


def open_new(kind: str, root: str, argv: list[str], env: dict[str, str]) -> None:
    name = title(kind, root)
    pid = terminals.pick().open(name, root, argv, env)
    write_atomic(config.state_file(root, f"{kind}.window"), json.dumps({"pid": pid, "title": name}))
