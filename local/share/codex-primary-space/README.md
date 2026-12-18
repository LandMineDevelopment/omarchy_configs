# Codex Desktop · Primary Space

Launch `launch.py` from the Codex Desktop menu entry. Quit the existing
instance first. The stock profile, URL arguments, Wayland options and
Codex settings remain in use.

On Linux, the main and detached chat windows show the real desktop. Hyprland
blurs the wallpaper once and the dark theme adds a single 45% black tint.
The wallpaper stays aligned when windows move or tile. Keep the Hyprland
opacity for `chatgpt` at 1 in every focus state so text and controls stay
solid. Light mode and forced colors use Codex's own surfaces.

With Primary Space active, the launcher also loads Omarchy's current
`theme/chat.css`. Your words appear in pale gold and replies appear in white
directly over the wallpaper. Relaunch after a theme change. The cache key
includes both stylesheets.

## Maintenance

Keep updating `openai-codex-desktop` normally. Nothing in the installation
is edited. On the next launch after an update, the launcher builds a
private copy in the adjacent `.cache` directory. Only that copy gets
transparent Linux window options in `app.asar` and the `dark.css` styling
in `webview.asar`. It uses the package's own launcher for flags.
Old copies are pruned when no processes use them. The cache is disposable
once Codex and its helpers have quit.

If the package format or stylesheet changes beyond recognition, the
launcher reports the problem and opens the installed version. A future
release could also change individual styles or reject the cached app.
For the stock version, quit Codex and run `/usr/bin/codex-desktop`.
To undo this menu customization, restore the following line in the
user's existing `~/.local/share/applications/chatgpt.desktop` entry.

```ini
Exec=/usr/bin/codex-desktop %U
```

## Offline checks

From this directory run `python -B -m unittest -v test_launch`. This checks
both installed archives and a disposable copy, verifies hashes and offsets,
simulates a package refresh and tests fallback. For the optional Chromium
smoke test, run `NODE_PATH=/usr/lib/node_modules/@playwright/cli/node_modules node test_style.cjs`.
It checks a local fixture with synthetic text, controls and media.
