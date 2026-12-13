#!/usr/bin/env bash
# Check the actual extension styles without a user profile or external pages.
set -euo pipefail
repo=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
cp "$repo"/local/share/brave-night-sky/{page,backdrop,discord}.css "$tmp/"
cat >"$tmp/fields.html" <<'HTML'
<!doctype html>
<html data-night-sky="dark" data-sky-youtube data-sky-canvas>
<style>
  input,textarea,div,button,label { outline:none }
  [aria-invalid=true] { outline: 1px solid red }
</style>
<link rel="stylesheet" href="page.css">
<link rel="stylesheet" href="backdrop.css">
<link rel="stylesheet" href="discord.css">
<input id="plain" data-sky-field="light"><textarea id="notes" data-sky-field="dark"></textarea>
<input id="readonly" data-sky-field="light" readonly><input id="disabled" data-sky-field="light" disabled>
<input id="error" data-sky-field="light" aria-invalid="true"><button id="button" data-sky-button="light">Go</button>
<label id="label"><span>Title</span><input id="nested" data-sky-field="nested-light"></label>
<yt-searchbox id="host"><input type="file" hidden><div id="search" class="ytSearchboxComponentInputContainer">
  <div class="ytSearchboxComponentInputBox"><form><textarea id="q" data-sky-field="light"></textarea></form></div>
  <button id="go" data-sky-button="light">Search</button>
</div></yt-searchbox>
<yt-searchbox id="alternate"><input id="alt-q" type="text" data-sky-field="light"></yt-searchbox>
<yt-searchbox id="empty"><input type="file"></yt-searchbox>
<div id="app-mount"><aside class="sidebarList_test" id="sidebar"></aside><div class="searchBar_test" id="discord"><input></div></div>
<script>
  const element = id => document.getElementById(id);
  const style = id => getComputedStyle(element(id));
  function check(ok, message) { if (!ok) throw Error(message); }
  try {
    const root = document.documentElement;
    const filter = () => getComputedStyle(root, '::before').backdropFilter;
    check(filter() === 'blur(4.2px) saturate(1.31) brightness(0.6)', 'wallpaper filter');
    root.style.setProperty('--ns-radius', '2.1px');
    check(filter().startsWith('blur(2.1px)'), 'zoom compensation');
    root.style.removeProperty('--ns-radius');
    delete root.dataset.skyCanvas;
    check(filter() === 'none', 'no canvas');
    root.dataset.skyCanvas = '';
    const gold = 'rgba(255, 204, 102, 0.58)';
    check(style('plain').outlineColor === gold && style('plain').outlineWidth === '1px', 'plain field');
    check(style('notes').outlineColor === 'rgb(137, 90, 8)', 'amber on light backgrounds');
    check(style('button').outlineColor !== gold, 'button');
    check(style('error').outlineColor === 'rgb(255, 0, 0)', 'invalid field');
    for (const id of ['readonly','disabled','nested','host','q','go','alt-q','empty']) check(style(id).outlineStyle === 'none', id);
    check(style('alternate').outlineColor === gold, 'alternate YouTube search');
    check(style('label').outlineColor === gold && style('label').outlineOffset === '3px', 'floating label');
    check(style('search').outlineColor === gold, 'shared search outline');
    element('q').focus();
    check(style('q').outlineStyle === 'none' && style('search').outlineWidth === '2px', 'search focus');
    element('nested').focus();
    check(style('nested').outlineStyle === 'none' && style('label').outlineWidth === '2px', 'label focus');
    document.documentElement.dataset.nightSky = 'discord';
    check(filter().startsWith('blur(4.2px)'), 'Discord backdrop');
    check(style('sidebar').backgroundColor === 'rgba(0, 0, 0, 0)', 'no second Discord tint');
    check(style('discord').opacity === '1', 'opaque controls');
    check(style('discord').boxShadow.includes(gold), 'Discord search');
    delete document.documentElement.dataset.nightSky;
    check(filter() === 'none', 'disabled backdrop');
    check(style('plain').outlineStyle === 'none', 'disabled extension');
    document.body.textContent = 'field-test-passed';
  } catch (error) { document.body.textContent = 'Failure: ' + error.message; }
</script>
HTML
export HOME="$tmp" XDG_CONFIG_HOME="$tmp/config" XDG_CACHE_HOME="$tmp/cache"
"${BROWSER_BIN:-brave}" --headless=new --user-data-dir="$tmp/profile" --no-first-run \
  --disable-background-networking --disable-component-update --disable-extensions \
  --disable-gpu --dump-dom "file://$tmp/fields.html" >"$tmp/result" 2>"$tmp/browser.log" || {
  cat "$tmp/browser.log" >&2
  exit 1
}
grep -q '<body>field-test-passed' "$tmp/result" || { cat "$tmp/result" >&2; exit 1; }
echo "Night Sky field checks passed."
