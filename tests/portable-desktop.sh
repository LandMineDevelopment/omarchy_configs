#!/usr/bin/env bash
set -euo pipefail
repo=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)
root=$(mktemp -d)
trap 'rm -rf -- "$root"' EXIT
export HOME="$root/new home" XDG_CONFIG_HOME="$root/new home/.config"
export XDG_DATA_HOME="$root/new home/data" XDG_STATE_HOME="$root/new home/state"
export OMARCHY_CONFIG_REPO="$repo"
mkdir -p "$HOME"
cd "$repo"
./bootstrap.sh --profile omarchy --dry-run --package-set core > "$root/core"
./bootstrap.sh --profile omarchy --dry-run --package-set later > "$root/later"
./bootstrap.sh --profile omarchy --dry-run --install-packages > "$root/full"
[[ ! -d "$XDG_CONFIG_HOME" && ! -d "$XDG_DATA_HOME" ]]
grep '^Would install packages:' "$root/core" | grep -wq grok-bot
! grep '^Would install packages:' "$root/core" | grep -wq kdenlive
grep '^Would install packages:' "$root/later" | grep -wq kdenlive
! grep '^Would install packages:' "$root/later" | grep -wq grok-bot
grep '^Would install packages:' "$root/full" | grep -wq kdenlive
grep '^Would install packages:' "$root/full" | grep -wq grok-bot
if ./bootstrap.sh --profile arch --package-set later --dry-run >/dev/null 2>&1; then exit 1; fi
if ./bootstrap.sh --profile omarchy --package-set unknown --dry-run >/dev/null 2>&1; then exit 1; fi

./bootstrap.sh --profile omarchy > "$root/restore"
./bootstrap.sh --profile omarchy | grep 'already current' > /dev/null
[[ ! -e "$XDG_CONFIG_HOME/later.txt" && ! -e "$XDG_CONFIG_HOME/AGENTS.md" ]]
[[ ! -e "$XDG_DATA_HOME/applications/t3code.desktop" && ! -e "$HOME/.local/bin/t3code-nightly" ]]
[[ ! -e "$XDG_DATA_HOME/brave-night-sky" && ! -e "$XDG_STATE_HOME/omarchy-tracker" ]]
[[ ! -e "$HOME/.local/lib/primary-space" && ! -e "$XDG_CONFIG_HOME/uwsm/env.d/91-brave-primary-space" ]]
[[ -x "$HOME/.local/bin/omarchy-tracker" && -f "$XDG_CONFIG_HOME/systemd/user/omarchy-tracker.service" ]]
[[ -x "$HOME/.local/bin/omarchy-session-update" && -L "$HOME/.local/lib/omarchy-session/power-path/reboot" ]]
[[ "$(readlink "$HOME/.local/lib/omarchy-session/power-path/reboot")" == omarchy-system ]]
for app in grok-bot chatgpt; do
  grep -Fq "Exec=\"$XDG_DATA_HOME/" "$XDG_DATA_HOME/applications/$app.desktop"
done
grep -Fq "$XDG_DATA_HOME/brave-media-transparency/extension" "$XDG_CONFIG_HOME/brave-flags.conf"
"$HOME/.local/bin/omarchy-tracker" report --json | python -c 'import json,sys; d=json.load(sys.stdin); assert d["apps"]==[] and not d["collecting"]'
"$HOME/.local/bin/omarchy-tracker" chart >/dev/null
[[ -s "$XDG_STATE_HOME/omarchy-tracker/activity.html" ]]
./bootstrap.sh --profile omarchy --component t3-transparency --component night-sky > /dev/null
[[ -x "$HOME/.local/bin/t3code-nightly" && -f "$XDG_DATA_HOME/brave-night-sky/manifest.json" ]]
cmp local/share/brave-night-sky/backdrop.css "$XDG_DATA_HOME/brave-night-sky/backdrop.css"
for file in chat.css discord.js discord.css; do
  cmp "local/share/brave-night-sky/$file" "$XDG_DATA_HOME/brave-night-sky/$file"
done
for app in codex grok-bot; do
  cmp "local/share/$app-primary-space/launch.py" "$XDG_DATA_HOME/$app-primary-space/launch.py"
done
guard="$HOME/.local/lib/primary-space/omarchy-theme-set-browser"
env_file="$XDG_CONFIG_HOME/uwsm/env.d/91-brave-primary-space"
[[ -x $guard && -f $env_file ]]
(
  initial=$PATH
  source "$env_file"
  [[ $PATH == "$initial" ]]
  mkdir -p "$HOME/.local/share/brave-primary-space"
  echo sample > "$HOME/.local/share/brave-primary-space/Cached Theme.pak"
  source "$env_file"
  source "$env_file"
  [[ $PATH == "${guard%/*}:$initial" && $(command -v omarchy-theme-set-browser) == "$guard" ]]
)
grep -Fq "Exec=\"$HOME/.local/bin/t3code-nightly\" %U" "$XDG_DATA_HOME/applications/t3code.desktop"
python - "$XDG_DATA_HOME/brave-night-sky" <<'PY'
import json, sys
from pathlib import Path
base = Path(sys.argv[1])
m = json.loads((base / 'manifest.json').read_text())
files = list(m['icons'].values()) + [m['action']['default_popup'],m['background']['service_worker']]
for script in m['content_scripts']:
    files.extend(script.get('css', []) + script.get('js', []))
for path in files:
    assert (base / path).stat().st_size > 0, path
PY
./configctl theme >/dev/null
[[ ! -e "$XDG_CONFIG_HOME/omarchy/themes/primary-space" ]]
mkdir -p "$XDG_CONFIG_HOME/omarchy/themes/primary-space"
if ./configctl theme --apply >/dev/null 2>&1; then exit 1; fi
[[ -d "$XDG_CONFIG_HOME/omarchy/themes/primary-space" ]]
export HOME="$root/arch" XDG_CONFIG_HOME="$root/arch/.config" XDG_DATA_HOME="$root/arch/data"
mkdir -p "$HOME"
./bootstrap.sh --profile arch >/dev/null
[[ ! -e "$HOME/.local/bin/omarchy-tracker" && ! -e "$XDG_CONFIG_HOME/uwsm/env.d/90-session-power" ]]
[[ ! -e "$XDG_DATA_HOME/grok-bot-primary-space" && ! -e "$XDG_DATA_HOME/codex-primary-space" ]]
./bootstrap.sh --profile arch --component night-sky >/dev/null
[[ ! -e "$HOME/.local/lib/primary-space" && ! -e "$XDG_CONFIG_HOME/uwsm/env.d/91-brave-primary-space" ]]
cmp "$XDG_CONFIG_HOME/mimeapps.list" profiles/arch/mimeapps.list
echo 'Portable desktop checks passed.'
