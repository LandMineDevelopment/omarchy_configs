# Grok Bot · Primary Space

The user desktop entry at ~/.local/share/applications/grok-bot.desktop starts
launch.py. It keeps the normal Grok Bot account, history, application ID, URL
arguments and package launcher options. A disposable cache copy changes the
dark stylesheet and enables Electron background transparency for the main
window and chat popouts. The packaged files stay unchanged.

Keep the Grok Bot window at full opacity in ~/.config/hypr/looknfeel.lua.
The dark stylesheet matches Ghostty and T3 with 45% black over the
wallpaper blurred by Primary Space in Hyprland. Text and
icon colors are solid, and menus and dialogs have their own darker surfaces.
Use the background percentage in dark.css to adjust the amount of wallpaper
that shows through. Whole-window opacity fades the text too.

With Primary Space active, the launcher also loads Omarchy's current
`theme/chat.css`. Your words appear in pale gold and replies appear in white
directly over the wallpaper. The cache key includes both stylesheets.

Edit dark.css to refine the palette. Fully quit Grok Bot and reopen it from
the app menu to pick up changes. An existing instance keeps its current theme.

## Updates and recovery

Update grok-bot normally through the package manager. The next menu launch
builds from the current installation when the package files or theme change.
Old inactive copies are removed on later launches. The generated files in
~/.cache/grok-bot-primary-space are disposable after the app has quit.

The launcher checks internal CSS variables and the two window styles it
changes. If it cannot recognize the archive, the window options or the
stylesheet, it reports the problem and starts /usr/bin/grok-bot.
A future release may change its color names or rendering behavior. To bypass
the theme for any reason, fully quit the app and run /usr/bin/grok-bot.
For a permanent rollback, move ~/.local/share/applications/grok-bot.desktop
out of the applications directory, then reopen Grok Bot from the menu.
The packaged entry in /usr/share/applications is unchanged.

Run python3 -B -m unittest -v test_launch from this directory to check the
stylesheet, archive integrity, cache refresh and fallback with disposable files.
