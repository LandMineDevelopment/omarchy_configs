#!/usr/bin/env bash
# Only an explicitly requested, pinned, clean personal theme may supply Lua.
set -euo pipefail
revision=e703421506fd0836a3a8b6900396ba6faf45a2dc
url=https://github.com/LandMineDevelopment/primary-space.git
source_dir="$HOME/.local/share/themes/primary-space"
link="$HOME/.config/omarchy/themes/primary-space"
wallpaper=primary-space1.jpg

fail() { printf '%s\n' "$*" >&2; exit 1; }
if (($# > 1)) || { (($#)) && [[ $1 != --apply ]]; }; then
  fail 'Usage: ./configctl theme [--apply]'
fi
printf 'Primary Space %s\nSource: %s\nPersonal theme link: %s\n' "$revision" "$source_dir" "$link"
if [[ -L "$link" ]]; then
  [[ "$(realpath -m -- "$link")" == "$(realpath -m -- "$source_dir")" ]] || fail "Preserving another theme link at $link"
elif [[ -e "$link" ]]; then
  fail "Preserving existing theme directory at $link"
fi

if [[ -e "$source_dir" || -L "$source_dir" ]]; then
  [[ -d "$source_dir/.git" && ! -L "$source_dir" ]] || fail 'Preserving an existing non-checkout.'
else
  printf 'Would clone %s at the reviewed revision.\n' "$url"
  if (($#)); then
    mkdir -p -- "$(dirname "$source_dir")"
    git clone --no-checkout -- "$url" "$source_dir"
    git -C "$source_dir" switch --detach "$revision"
  fi
fi
if [[ -d "$source_dir/.git" ]]; then
  [[ $(git -C "$source_dir" rev-parse HEAD) == "$revision" ]] || fail 'Different revision. Review the theme and pin before continuing.'
  changes=$(git -C "$source_dir" status --porcelain --untracked-files=all --ignored)
  [[ -z "$changes" ]] || fail 'Theme has local changes. Review them independently first.'
  [[ -f "$source_dir/backgrounds/$wallpaper" ]] || fail 'Missing background.'
  night_sky="$(dirname -- "${BASH_SOURCE[0]}")/../local/share/brave-night-sky"
  for sheet in backdrop.css chat.css; do
    cmp -s "$source_dir/$sheet" "$night_sky/$sheet" ||
      fail "Night Sky $sheet differs from the pinned Primary Space theme. Update both together."
  done
fi

if (($# == 0)); then
  printf 'Preview only. --apply trusts this personal theme including Lua and applies %s.\n' "$wallpaper"
  exit 0
fi
command -v omarchy >/dev/null || fail 'Run this in an Omarchy session.'
mkdir -p -- "$(dirname "$link")"
[[ -L "$link" ]] || ln -sT -- "$source_dir" "$link"
# A restore can precede the first UWSM login with the optional H6 theme.
source "$(dirname -- "${BASH_SOURCE[0]}")/../uwsm/env.d/91-brave-primary-space"
omarchy theme set primary-space
omarchy theme bg set "$HOME/.local/state/omarchy/current/theme/backgrounds/$wallpaper"
