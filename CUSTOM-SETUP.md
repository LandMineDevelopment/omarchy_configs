# Custom setup and activation

These are source/configuration payloads, not a clone of the workstation's private state.
No browser profiles, authentication, agent histories, saved window sessions, databases,
AppImages, compiled compositor plugins, old backups, or private project services are included.

## App usage and configuration changes

The tracker component adds a launcher, a command and a systemd user unit on
Omarchy. See [TRACKING.md](TRACKING.md) for opt-in activation and review.
The same login continues to run the existing shell and idle plugin.
Ghostty, Superwhisper, the Folio column view and the KEF USB audio override
are tracked. The audio rule matches only the named speaker family.

## Shell and idle behavior

`omarchy/shell.json` uses the reviewed `kasey.idle` service plugin and
`kasey.codex-weekly` bar widget. Both plugin sources are included. The weekly widget
reads the existing Omarchy agent-usage collector's state, never credentials.
After reviewing a restore on Omarchy, load new unit files and enable the collector:

```sh
systemctl --user daemon-reload
systemctl --user enable --now codex-weekly-usage.timer
```

Codex must already be signed in on the destination. No account files are transferred.
The optional Owe theme-set hook refreshes an existing daemon through its local socket;
it does nothing when the daemon is absent.

## Workspace sessions and safe logout

The `sessions` component includes the locally modified GPL-licensed
[dataforxyz/omarchy-session](https://github.com/dataforxyz/omarchy-session) script,
source attribution, autosave watcher, local application restore helper, post-boot hook,
and logout/reboot/shutdown helper. Dependencies are Python 3.10+, Hyprland, UWSM,
libnotify and Omarchy. Terminal restoration additionally needs the relevant terminal.
The menu calls the helper through `$HOME` rather than a fixed username.

Load unit files with `systemctl --user daemon-reload`. The post-boot hook restores a
saved session before starting autosave; it does not enable a timer that could overwrite
the last session before restoration. A new installation has no session snapshot to
restore. Use `omarchy-session deps` and `omarchy-session --help` to inspect support.
No session is restored or window closed by bootstrap itself.

The updated restore recognizes installed desktop entries via python-gobject
and GioUnix, uses xdg-terminal-exec for Foot and lets Brave reopen its own
session at login. The Omarchy update entry uses `omarchy-session-update`.
The UWSM fragment puts the reviewed power wrappers on the graphical PATH.
An unqualified desktop reboot, shutdown or logout now attempts a workspace
save and graceful Brave exit first. Explicit command options pass through.
Check with `~/.local/bin/omarchy-session-update --dry-run`. Do not issue a
real power action for verification.

## Brave toolbar

Use the device color scheme and enable Ultra dark in Brave's Appearance
settings. Follow the [Primary Space installation notes](https://github.com/LandMineDevelopment/primary-space#brave)
to load H6 from `~/.local/share/brave-primary-space`. The optional theme uses
Brave's own tab clipping so the thin gold line stays continuous at any width.
The restore leaves browser profiles and machine policies alone.

Omarchy's managed `BrowserThemeColor` blocks H6 and gives even black a gray
active tab. On a personal installation the administrator can remove that one
key from `/etc/brave/policies/managed/color.json`, keeping
`{"BrowserColorScheme":"device"}`, and refresh policies in `brave://policy`.
Check the policy again if a system migration or a theme change resets H6.

With the optional `night-sky` component, the next UWSM login and
`./configctl theme --apply` recognize a locally loaded H6. A user command
skips the redundant browser retint only when Primary Space matches that
theme, Brave has the device-only policy and the other installed browsers
already have the expected black policy. Other calls go to the packaged
command. No privileged hook runs. To opt out, reset the theme in Brave and
move the local `brave-primary-space` directory aside. Run
`omarchy theme set t3code` for a T3-only refresh.

## Brave experimental transparency

The `brave-transparency` component archives the active extension 0.2.54 source,
its modified Dark Reader engine and license, Python native host/controller, shader,
C++ compositor plugin source and existing regression tests. The existing project
README and architecture notes document known media/scrolling limitations. This is an
experimental checkpoint, not a fully verified portable browser feature.

No compiled `.so`, private browser profile, native-host registration or running-plugin
state is transferred. Native host registration contains an absolute executable path
and must be generated for the destination user. The extension manifest's public key
is included to retain its origin identity; it is not a private key.

Build only against the destination's matching Hyprland headers using the included
`plugin/Makefile` (C++23 compiler, pkg-config, Hyprland development headers and
EGL/GLES/OpenGL libraries). Review ABI compatibility before loading. This capture has not built or loaded the plugin against the current compositor. Then inspect
`brave-transparency --help` and the project README for native-host registration and
activation. This repository never loads the compositor plugin or restarts Brave.
The browser flags reference the included extension source; effect activation requires
the native bridge and successfully built plugin.

The paused browser-source/native-alpha experiments and diagnostic probes are excluded;
they are not the installed runtime. The old Brave workaround rollback hook is archived
as `brave-wayland-autofix.reference`, not installed as an update hook, because its
unconditional launcher deletion can erase another custom browser launcher.

## Shared wallpaper treatment

Primary Space sets the Hyprland blur after Omarchy loads the bar and dock.
The common rule in `hypr/looknfeel.lua` keeps whole-window opacity at 100%
in every focus state. Ghostty, T3, Codex Desktop and Grok Bot use 45% black
over the real desktop wallpaper. Ghostty requests blur in the theme file.

Brave and Discord use Night Sky's first wallpaper with the same 45% default
dimming. The extension scales its blur with browser zoom. On Wayland, both
tiles can report the same origin. The personal theme writes a local
`tiles.json` in the unpacked extension directory when visible rectangles
change. Only geometry and focus and app-type flags are recorded. The worker
reads the file locally. It is outside the web-accessible resources. Do not
track or restore it. Without a matching rectangle, the image centers in
the pane. Custom wallpaper or dimming selections can differ from the desktop.

When updating the reviewed theme pin, copy both `backdrop.css` and `chat.css`
unchanged into `local/share/brave-night-sky/`. The extension must bundle its
own assets. `./configctl theme` checks both files against the pinned checkout.
Reload Hyprland after installing Night Sky if the theme was already active.

## Night Sky, Discord, Codex and Grok Bot

For all three chats on a new Omarchy desktop, finish the core restore and
the Hyprland step in [README.md](README.md#finish-an-omarchy-move). Include
the optional Night Sky component before applying the theme.

```sh
./bootstrap.sh --profile omarchy --component desktop --component codex-theme --component grok-theme --component night-sky
./configctl theme --apply
```

Use dark mode in the desktop apps. The launchers include the active Primary
Space `chat.css` on startup. It matches T3's pale gold sent text and white
replies without adding another tint. Code, menus and the composer retain
their own surfaces. The two launchers still work without the theme.

In Discord, Night Sky compares the rendered account avatar with message
avatars locally and applies the same tint to grouped messages in Cozy view.
It stores no identifiers and reads no message text. When the author can't
be identified, including shared default avatars or a missing group header,
the text stays white. Compact view can omit avatars.

The optional `night-sky` component captures the separate browser wallpaper
extension with Discord styles and a licensed Dark Reader build. Review
its access to HTTP and HTTPS pages before enabling it. Restore its files
with `./bootstrap.sh --component night-sky` and use the browser's Load
unpacked action on `~/.local/share/brave-night-sky`. Use one browser styling
extension at a time. No browser profile or site exceptions are copied.
Night Sky supplies a fixed backdrop without loading a compositor plugin.
On enabled pages, editable fields get a thin gold outline and brighter
keyboard focus. Search controls with a shared frame use one outline.
Night Sky adjusts button text contrast without drawing boxes around
chips, menu labels or avatars. The gold keyboard focus ring follows the
site's corners, with an 8px default for unstyled buttons.
On Monkeytype, the page and typing area show the wallpaper directly.
Night Sky brightens untyped letters and preserves the site’s typing feedback.
Brave's native address bar is outside the page. After updating these styles,
reload Night Sky in Brave's extensions manager and refresh pages when ready.
Run `bash tests/night-sky-fields.sh` for the styles in a temporary profile
and `node --test tests/night-sky-layout.cjs` for tile placement and zoom.
Run `NODE_PATH=/usr/lib/node_modules/@playwright/cli/node_modules node --test tests/chat-messages.cjs`
to check all three chat styles with local sample messages in Chromium.

The Omarchy `codex-theme` and `grok-theme` components install launchers and
source. The matching packages must be installed. Both use transparent
main windows. Hyprland keeps the foreground
opaque for readability. Launch from the menu after quitting the previous
instance. Both launchers work on disposable private copies, preserve the
installed package, and fall back to stock on unsupported versions.
See the [Codex](local/share/codex-primary-space/README.md) and
[Grok](local/share/grok-bot-primary-space/README.md) notes for tests and rollback.

## T3 Code transparency

On a new machine, install the official AppImage before opting into the local
launcher. The Omarchy installer migrates away from the old packaged T3 and
can remove existing T3 packages. Do not run this migration inside a session
that depends on them without planning that transition.

```sh
omarchy install ai t3 code nightly --no-launch
./bootstrap.sh --component t3-transparency --overwrite --dry-run
./bootstrap.sh --component t3-transparency --overwrite
```

The full restore excludes the override. The default protocol shim opens
`t3code.desktop` instead of assuming an old package path. The optional
launcher reads `~/.local/share/t3code/T3-Code.AppImage` and prepares a separate
cache with a translucent main window. The app's own updater keeps the original
target. Use `~/.local/bin/t3code-nightly --stock` to bypass the patch.
Select the Omarchy theme in T3 Code. Primary Space supplies the palette and
chat styles. The shared Hyprland rule lets the wallpaper blur behind the
translucent background while keeping the foreground opaque.
See [the launcher's notes](local/share/t3code-transparency/README.md).
No T3 process is restarted by bootstrap.

## Streaming and notifications

The `sunshine` component includes a brightness/idle helper and user-service cleanup
override. It depends on Sunshine, brightnessctl, jq and Omarchy. Display brightness is
hardware dependent. Wire its `start`/`stop` commands into Sunshine only after reviewing
the target machine; no Sunshine pairing, credentials or application-state JSON is copied.
The cleanup override uses systemd `%h` rather than a specific user's home.

`t3-agent-notify` is an optional CLI agent completion helper. It suppresses duplicate
alerts in T3-owned sessions and uses libnotify. Agent credential/configuration files
are excluded; integrate it with the destination agent's supported notification hooks.

## Deliberately separate

Primary Space is an independent theme repository. Generated active-theme state stays
outside this repository. Hardware drivers, Windows VM images and commands, Schemii
project launchers, Tailscale identity/routes, SSH keys, Sunshine pairing, private API
services, Kimi/agent accounts and browser data require separate installation or sign-in.
The old local T3 AppImage server unit and one-off cutover scripts are not portable
workstation services and are not restored.
