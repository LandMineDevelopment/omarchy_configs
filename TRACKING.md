# Omarchy Activity

Open **Omarchy Activity** in the launcher or run `omarchy-tracker open`.
Select any application to see its daily active time. Search by name or purpose
and filter by install priority. The private chart is regenerated every five
minutes and whenever you open it. Reload a tab left open to read the latest file.

## Install or move

Keep the Git checkout at `~/omarchy-configs`. The collector uses it to look up
the reviewed file list and install priorities. For a different location set
`OMARCHY_CONFIG_REPO` to its absolute path for both your shell and the systemd
user service. Running `./configctl` always uses its own checkout.

```sh
cd ~/omarchy-configs
./bootstrap.sh --profile omarchy --component tracker --dry-run
./bootstrap.sh --profile omarchy --component tracker
systemctl --user daemon-reload
systemctl --user enable --now omarchy-tracker.service
systemctl --user status omarchy-tracker.service
```

Start inside a Hyprland session with UWSM. The service uses Python 3.10+,
Git, pacman, fontconfig and Hyprland with JSON lock status. A small helper
uses Wayland input-idle notifications v2, independent of media inhibitors.
The service compiles it in a private temporary directory with GCC,
wayland-scanner and wayland-protocols. No privileged input access, background
web server or Python package installation is required. Allow one 20-second
sample for the timeline to populate. For an update, review a component dry
run with `--overwrite`, apply that same component with backups, reload systemd
and restart the service. No historical database is required for migration.

## Everyday commands

```sh
omarchy-tracker report --days 7
omarchy-tracker timeline --app brave-bin --days 1
omarchy-tracker note kdenlive "Occasional video editing"
omarchy-tracker changes --days 7
omarchy-tracker review --json
omarchy-tracker chart
```

`report`, `review`, `timeline` and `changes` accept `--json`. The reporting window
uses local calendar days including today, up to 90 days. The default is 30 days,
except the timeline defaults to today. Times in JSON totals are seconds. Use
the exact reported app ID for notes and filters. An empty note clears it.
Notes explain why you keep something without reading documents or guessing
intent. Notes stay private until you change them.

| Measurement | Interpretation |
| --- | --- |
| Active | The focused app while unlocked, until 60 seconds without input. This approximates attention. Reading or watching a video may count as idle. |
| Idle | A focused window left idle or locked. If lock removes focus there is no focused app. |
| Background | Other open apps plus recognized user desktop processes, including some tray apps. Concurrent apps overlap. |
| Visits and days | Continuous periods of active focus and distinct local dates with active focus. Returning after idle starts a new visit. |
| Last active | End of the most recent recorded active interval in the selected period. |

Window events prompt new samples. A 20-second heartbeat checks other running apps
and lock state. Multiple windows of one app count once. A restart, failed sample
or gap over 40 seconds breaks the interval, so time asleep is not extrapolated.
Very short focus changes, processes without recognizable desktop entries, some
AppImages and background jobs can be missed. A terminal normally counts as the
terminal. Commands inside it are private. Known Omarchy web apps use launcher
names and unknown Chromium web app identifiers are grouped. Unmapped windows
remain local. The initial minute after starting assumes activity until the idle
notification arrives.

## Deciding what to reinstall

The package audit includes explicitly installed graphical apps even if never
seen in focus. Base packages, shared requirements and hardware tools are
protected from automatic low-use suggestions. The tracker never changes the
manifests, installs packages, removes software or pushes Git changes.

| Label | Rule within the selected period |
| --- | --- |
| Frequent | Five active days or three active hours. Consider for the first pass. |
| Learning | Fewer than 14 qualifying days since first observing this installation. |
| Background only | Running time with zero active time. Check its service or tray role. |
| No focus seen | No active or background observation. Verify identity and use before deferring. |
| Rare | At most one active day and under 15 minutes active. Consider a later install. |
| Occasional | Remaining observed use. |

A qualifying day has at least 30 minutes of unlocked, active desktop time.
The first observed installation day is excluded from low-use decisions.
Initial package lists are hand-curated. They do not represent prior usage.
Review them periodically. Add a reason with `note` for essential occasional
tools. These notes are context, not an automatic override.

## A short agent review

```sh
cd ~/omarchy-configs
./configctl review --json
./configctl capture hypr/looknfeel.lua
git diff -- hypr/looknfeel.lua
```

The last two lines illustrate an intentional change. Only capture a file
after reviewing its current contents. The command refuses untracked targets,
links, dirty destinations, literal home paths and some common secret patterns.
Always inspect the actual patch. `./configctl ack PATH` remembers an intentional
difference locally until either fingerprint changes. `./configctl review --all`
shows even acknowledged differences. Follow [AGENTS.md](AGENTS.md) for delivery.

Five-minute snapshots track explicit package additions/removals, deployed
file signatures, theme revision and settings, and candidate names and metadata
for launchers, scripts, Hyprland overrides, hooks, user services, shell plugins
and app-specific theme sources. The first snapshot is a baseline. A change
between two snapshots can be missed. A candidate is a lead for inspection,
never a file to publish automatically. A file change does not identify its author.
Use the commit message for attribution and rationale.

## Privacy and troubleshooting

History and the offline chart live under
`${XDG_STATE_HOME:-~/.local/state}/omarchy-tracker` in a user-only directory.
The collector retains 90 days of intervals and change records, plus current
inventory, review decisions and notes. It stores app identifiers, timings and
local file metadata. It discards window titles and does not record keystrokes,
command arguments, screenshots, browsing history or configuration bodies.
The tracker has no network upload. Reports and the HTML file contain personal
information. Keep the entire directory out of Git.

```sh
systemctl --user stop omarchy-tracker
systemctl --user start omarchy-tracker
journalctl --user -u omarchy-tracker -n 20
systemctl --user disable --now omarchy-tracker
```

Use stop and start to pause and resume. Disable turns off future recording.
To start fresh, stop the unit, move the private state directory to a protected
backup location and start the unit again. A stale last sample means the
collector may be stopped, locked out of Hyprland IPC or missing dependencies.
Check its status and user journal. If only the configuration review is stale,
verify the checkout exists and `./configctl review` succeeds there.
