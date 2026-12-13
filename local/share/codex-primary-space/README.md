# Codex Desktop · Primary Space

Launch `launch.py` from the Codex Desktop menu entry. Quit the existing
instance first. The stock profile, URL arguments, Wayland options and
Codex settings remain in use.

The dark window displays a bundled copy of the Primary Space wallpaper
beneath a black tint. The frame filters this wallpaper once using the
personal theme's `~/.local/share/themes/primary-space/backdrop.css`.
Changes to that file rebuild the private copy at launch. Without it,
`dark.css` provides the same default filter. This is a fixed backdrop.
Other windows and changes
to the desktop wallpaper do not show through. Primary and secondary text,
sidebar labels, and placeholder colors are solid. Keep the Hyprland
opacity for the `chatgpt` class at 1 in every focus state. The theme does
not change light mode, forced colors or the opacity of any window.

## Maintenance

Keep updating `openai-codex-desktop` normally. Nothing in the installation
is edited. On the next launch after an update, the launcher builds a
private copy in the adjacent `.cache` directory and appends `dark.css` to
the shell stylesheet there. It uses the package's own launcher for flags.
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

The attached wallpaper is licensed under the MIT terms in
`wallpaper-LICENSE`. To select a different wallpaper, replace
`primary-space1.jpg` with a JPEG and fully relaunch Codex.

## Offline checks

From this directory run `python -B -m unittest -v test_launch`. This checks
the installed archive and a disposable copy, verifies hashes and offsets,
simulates a package refresh and tests fallback. For the optional Chromium
smoke test, run `NODE_PATH=/usr/lib/node_modules/@playwright/cli/node_modules node test_style.cjs`.
It checks a local fixture with synthetic text, controls and media.
