# review-bridge

Review a [T3 Code](https://t3.codes) thread's changes in [Leaf](https://github.com/DeepanshuMishraa/leaf)
and nvim, and send comments straight back to the thread.

> An unofficial personal project. Not affiliated with, endorsed by, or maintained by T3 Tools,
> Inc. "T3 Code" refers to their product, which this works alongside.

- **cmd/ctrl+o in T3** (Open in → "Zed") opens a review window for the thread's worktree.
  With several commits since the base branch you get a picker (whole branch, uncommitted, or
  one commit at a time); otherwise Leaf opens the branch diff.
- **In Leaf:** `c` comment, `@` send one comment to the thread, `S` send all as one review,
  `w` mark a file viewed, `i` split/unified, `e` open the line in nvim, `q` back to the picker.
- **File links in T3 chat** open the repo's nvim at the line (Diffview if the file has changes).
- Comments sent while reviewing one commit say which commit, since their line numbers are that
  commit's.

## How it fits together

```
T3 "Open in → Zed" ─▶ zed = bin/t3-open
                         folder ─▶ review window: bin/t3-leaf-review ─▶ leaf diff …
                         file   ─▶ nvim (one per repo, reused over a socket)
Leaf thinks it runs in Herdr; libexec/herdr answers:
   send-text ─▶ t3 thread send <the worktree's thread>   (in the background)
   split/run ─▶ t3-open in edit mode (nvim at the line)
```

T3 only offers editors it recognises by command name, so `t3-open` is installed as `zed`
(it answers `--version` with "Zed …" to pass T3's check). Leaf only knows how to reach an agent
in Rex, tmux or Herdr panes; the fake `herdr` turns that into `t3 thread send`. The thread is
the one whose worktree is the repo (in the main checkout: the most recently active local
thread), found once per window with `t3 thread list/show` and cached.

## Pluggable parts

Chosen in `~/.config/review-bridge/config.ini`, or detected from what's installed (`auto`):

```ini
[tools]
terminal = auto   ; alacritty | ghostty
wm = auto         ; niri | paneru | none
```

| Part | Backends | Job |
| --- | --- | --- |
| terminal (`review_bridge/terminals.py`) | alacritty, ghostty | open a window with a fixed title running a command |
| wm (`review_bridge/wms.py`) | niri (by pid, then title), paneru (by title), none | bring an open window into view |
| desktop app updater (`review_bridge/update.py`) | AppImage, self-updating app | keep the app and `t3` CLI on one release |
| clipboard / notifications (`review_bridge/tools.py`) | wl-copy, xclip, pbcopy / notify-send, osascript | report a send that failed |

Adding one is a class with `available()` and `open()`/`focus()`, added to `BACKENDS`.
Tested: alacritty, niri, AppImage (Linux). Written but untested: ghostty, paneru, the
self-updating app path (macOS).

## Install

Needs: `python3` (3.9+), `git`, [`leaf`](https://github.com/DeepanshuMishraa/leaf), `fzf`,
`nvim`, and the standalone `t3` CLI (`curl -fsSL https://t3.codes/install.sh | sh`; the desktop
app's own `t3` launcher works but takes ~0.6s longer per call).

```sh
./install.py --dry-run   # see what it would do
./install.py
```

Then in T3, pick **Zed** under "Open in", and add this repo to nvim as a plugin
(`vim.pack.add({ '<this repo's git URL>' })`, or `vim.opt.rtp:prepend('<path>')`).
Diffview is optional; without it files open plainly.

`t3-update [version]` updates the desktop app (AppImage) and the CLI together.

## Caveats

- On macOS, T3 prefers a real `Zed.app` over the `zed` command, so with Zed installed this
  route isn't reachable.
- `e` in Leaf needs Leaf 0.21.2 or newer.
- This drives Leaf's private Herdr calls; a Leaf release could change them. A failed send shows
  a notification and copies the text to the clipboard.
- Leaf 0.21.x reads jj repos through git, so jj works when it shares a `.git` (colocated).
