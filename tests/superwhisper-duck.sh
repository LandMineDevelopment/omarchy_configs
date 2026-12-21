#!/usr/bin/env bash
# Use a private graph without a session manager, hardware or microphone.
set -euo pipefail
policy="$(cd -- "$(dirname -- "$0")/.." && pwd)/wireplumber/superwhisper-duck.lua"
runtime=$(mktemp -d)
export XDG_RUNTIME_DIR="$runtime" PIPEWIRE_RUNTIME_DIR="$runtime" PIPEWIRE_REMOTE=pipewire-0
pipewire >"$runtime/log" 2>&1 &
server=$!
cleanup() {
  if [[ -n ${helper:-} ]]; then kill "$helper" 2>/dev/null || true; fi
  kill "$server" 2>/dev/null || true
  wait || true
  rm -rf -- "$runtime"
}
trap cleanup EXIT
for _ in {1..100}; do
  [[ -S "$runtime/pipewire-0" ]] && break
  sleep .02
done
[[ -S "$runtime/pipewire-0" ]] || { cat "$runtime/log" >&2; exit 1; }

create() {
  pw-cli create-node adapter "{ factory.name=support.null-audio-sink node.name=$1
    media.class=Stream/$2/Audio object.linger=true audio.position=[ FL FR ] }"
  pw-dump | jq -er --arg name "$1" '.[] | select(.info.props["node.name"] == $name) | .id'
}
expect_levels() {
  local result
  for _ in {1..100}; do
    result=$(pw-dump | jq -c --argjson id "$1" '.[] | select(.id == $id)
      | .info.params.Props[0] | [.channelVolumes, .softVolumes, .mute]')
    if [[ -n "$result" ]] && jq -e --argjson expected "$2" '. == $expected' <<<"$result" >/dev/null; then
      return 0
    fi
    sleep .02
  done
  printf 'Node %s expected %s, got %s\n' "$1" "$2" "$result" >&2
  exit 1
}

original='[[1.0,1.0],[1.0,1.0],false]'
ducked='[[1.0,1.0],[0.008,0.008],false]'
browser=$(create browser Output)
muted=$(create muted Output)
pw-cli set-param "$muted" Props '{ mute: true }' >/dev/null
wpexec "$policy" &
helper=$!
mic=$(create superwhisper-capture Input)
expect_levels "$browser" "$ducked"
expect_levels "$muted" '[[1,1],[1,1],true]'
pw-cli destroy "$browser"
browser=$(create browser Output)
expect_levels "$browser" "$ducked"
pw-cli destroy "$mic"
expect_levels "$browser" "$original"
expect_levels "$muted" '[[1,1],[1,1],true]'

# Preserve changes to the user's balance while recording.
mic=$(create superwhisper-capture Input)
expect_levels "$browser" "$ducked"
pw-cli set-param "$browser" Props '{ channelVolumes: [ 0.125 0.5 ] }' >/dev/null
expect_levels "$browser" '[[0.125,0.5],[0.001,0.004],false]'
pw-cli destroy "$mic"
expect_levels "$browser" '[[0.125,0.5],[0.125,0.5],false]'

# Exercise the service's interrupted-exit path while recording.
mic=$(create superwhisper-capture Input)
expect_levels "$browser" '[[0.125,0.5],[0.001,0.004],false]'
kill "$helper"
wait "$helper" || true
unset helper
timeout 4 wpexec "$policy" '{ cleanup = true }'
expect_levels "$browser" '[[0.125,0.5],[0.125,0.5],false]'
