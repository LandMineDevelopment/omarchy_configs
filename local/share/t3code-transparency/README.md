Local T3 Code background transparency

Launch normally from the T3 Code desktop icon. The custom launcher is
`~/.local/bin/t3code-nightly`; use `--stock` to open the official AppImage.

The official update target remains
`~/.local/share/t3code/T3-Code.AppImage`. The launcher extracts a separate
cached copy and patches only its main-window rendering. T3 Code’s desktop launcher override keeps protocol links routed through the custom launcher.
Normal launches retain the existing profile, histories, projects, authentication,
and repositories. Background opacity is 50%; text keeps its original opacity.

The AppImage updater still installs the official release at the same path.
Its restart starts the custom launcher in a separate user service. The launcher
waits for the old Electron process to exit, then prepares and runs the patched
copy of the new release. Launches from the desktop icon, protocol handler, and
session restore all use the same launcher. The Omarchy palette is published
separately in ~/.t3/userdata/themes/omarchy.json and survives AppImage replacement.

If an upstream release changes the guarded main-window or update-restart call
sites, the launcher logs the incompatibility and opens the official AppImage.
Review the patch before restoring transparency on that release.

To open the stock AppImage intentionally, first quit T3 and then run
`~/.local/bin/t3code-nightly --stock`.

Verification: `python test_launcher.py` and `node --test test_window.cjs`.

Chat message bubbles and composer surfaces now use a 20% tint over the translucent base. Text remains at its original opacity. Composer banner layers reuse T3's glass-opacity variable to preserve its conditional layering and mode borders. Apply on next restart; no active sessions were restarted.
