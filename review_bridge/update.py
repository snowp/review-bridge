"""`t3-update [version]`: keep the T3 desktop app and the standalone `t3` CLI on one release.

The CLI talks to the server the desktop app runs, so they should match. Desktop backends:
  appimage  replace the AppImage with the release's, checked against latest-linux.yml
  self      the app updates itself (macOS); follow its version
"""
from __future__ import annotations

import base64
import glob
import hashlib
import json
import os
import re
import subprocess
import sys

REPO = "pingdotgg/t3code"
RELEASES = f"https://github.com/{REPO}/releases"


def curl(url: str) -> bytes:
    return subprocess.run(["curl", "-fsSL", url], capture_output=True, check=True).stdout


def latest() -> str:
    data = json.loads(curl(f"https://api.github.com/repos/{REPO}/releases/latest"))
    return data["tag_name"].lstrip("v")


def desktop_version() -> str | None:
    """The version the desktop app last started with, as the app records it."""
    path = os.path.expanduser("~/.t3/userdata/desktop-last-started-version")
    try:
        with open(path) as f:
            return f.read().strip() or None
    except OSError:
        return None


def cli_version() -> str | None:
    out = subprocess.run(["t3", "--version"], capture_output=True, text=True)
    m = re.search(r"v?(\d+\.\d+\.\d+\S*)", out.stdout)
    return m.group(1) if out.returncode == 0 and m else None


def numeric(version: str) -> tuple[int, ...]:
    return tuple(int(part) for part in re.findall(r"\d+", version)[:3])


class AppImage:
    name = "appimage"

    def __init__(self) -> None:
        found = glob.glob(os.path.expanduser("~/Applications/T3-Code*.AppImage"))
        self.path = found[0] if found else None

    def available(self) -> bool:
        return self.path is not None

    def update(self, version: str) -> bool:
        base = f"{RELEASES}/download/v{version}"
        manifest = curl(f"{base}/latest-linux.yml").decode()
        m = re.search(r"^sha512: (\S+)", manifest, re.M)
        if not m:
            raise SystemExit(f"no sha512 in latest-linux.yml for v{version}")
        part = self.path + ".part"
        try:
            subprocess.run(["curl", "-fL", "--progress-bar", f"{base}/T3-Code-x86_64.AppImage",
                            "-o", part], check=True)
            digest = hashlib.sha512()
            with open(part, "rb") as f:
                for chunk in iter(lambda: f.read(1 << 20), b""):
                    digest.update(chunk)
            if base64.b64encode(digest.digest()).decode() != m.group(1):
                raise SystemExit("checksum mismatch for the AppImage; kept the old one")
            os.chmod(part, 0o755)
            os.replace(part, self.path)  # a running app keeps its old copy until restarted
        finally:
            if os.path.exists(part):
                os.remove(part)
        return True


def main(argv: list[str]) -> None:
    explicit = argv[0].lstrip("v") if argv else None
    desktop = AppImage()
    if desktop.available():
        target = explicit or latest()
        current = desktop_version()
        if current == target:
            print(f"Desktop app: already {target}")
        else:
            print(f"Desktop app: {current or 'unknown'} -> {target}")
            desktop.update(target)
            print(f"Restart the T3 Code desktop app to run {target}.")
    else:
        # A self-updating app: the CLI follows whatever it runs.
        target = explicit or desktop_version() or latest()
        print(f"Desktop app updates itself; matching the CLI to {target}")

    cli = cli_version()
    if cli == target:
        print(f"t3 CLI: already {target}")
    else:
        print(f"t3 CLI: {cli or 'unknown'} -> {target}")
        cmd = ["t3", "update", target, "--yes"]
        if explicit or (cli and numeric(cli) > numeric(target)):
            cmd.append("--allow-downgrade")
        subprocess.run(cmd, check=True)


if __name__ == "__main__":
    main(sys.argv[1:])
