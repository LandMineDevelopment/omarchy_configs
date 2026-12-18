Local T3 Code background transparency

Launch normally from the T3 Code desktop icon. The custom launcher is
`~/.local/bin/t3code-nightly`; use `--stock` to open the official AppImage.

The official update target remains
`~/.local/share/t3code/T3-Code.AppImage`. The launcher extracts a separate
cached copy and patches main-window rendering and the post-update relaunch.
T3 Code’s desktop launcher override keeps protocol links routed through the custom launcher.
Normal launches retain the existing profile, histories, projects, authentication,
and repositories. The main background is 50% opaque. Text stays solid.

The AppImage updater still installs the official release at the same path.
After installation, a separate user service runs the launcher. The launcher
waits for the old Electron process to exit, then prepares and runs the patched
copy of the new release. Launches from the desktop icon, protocol handler, and
session restore all use the same launcher. The Omarchy palette is published
separately in `~/.t3/userdata/themes/omarchy.json` and survives AppImage replacement.
The original updater handles the restart if the destination changes, the
launcher path is missing, or the service cannot start.

If an upstream release changes the guarded main-window or update-restart call
sites, the launcher logs the incompatibility and opens the official AppImage.
Review the patch before restoring transparency on that release.

To open the stock AppImage intentionally, first quit T3 and then run
`~/.local/bin/t3code-nightly --stock`.

Run `python -B test_launcher.py` and `node --test test_window.cjs` to check
the update paths. Run `~/.local/bin/t3code-nightly --prepare` to verify the
installed release without opening a window.

The launcher uses a 20% tint for messages and the composer. Primary Space
clears that tint on sent messages so pale gold text floats on the canvas.
Replies are white. Primary Space supplies a 90% black root color for the
launcher's 50% mix, giving 45% black behind the conversation. Hyprland blurs the wallpaper once and
keeps the whole window at full opacity.
