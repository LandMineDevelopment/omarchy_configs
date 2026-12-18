#!/usr/bin/env bash
# Check the actual extension styles without a user profile or external pages.
set -euo pipefail
repo=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
sky="$repo/local/share/brave-night-sky"
cp "$sky"/{page,backdrop,discord}.css "$sky/contrast.js" "$tmp/"
cat >"$tmp/fields.html" <<'HTML'
<!doctype html>
<html data-night-sky="dark" data-sky-youtube data-sky-canvas>
<style>
  input,textarea,div,button,label { outline:none }
  [aria-invalid=true] { outline: 1px solid red }
  body, #app { background: #323437 }
  #wordsWrapper { --sub-color: #646669 }
  letter { color: var(--sub-color) }
  letter.correct { color: #d1d0c5 }
  letter.incorrect { color: #ca4754 }
  #caret { background: #e2b714 }
  #actions { background: #282828 }
  #actions > * { display: inline-block; width: 96px; height: 36px; border: 0; background: transparent; color: #555 }
  #chip span { display: block; background: #333; border-radius: 8px }
  #avatar img { border-radius: 50% }
  #custom { outline: 1px dashed cyan; border-radius: 22px }
</style>
<link rel="stylesheet" href="page.css">
<link rel="stylesheet" href="backdrop.css">
<link rel="stylesheet" href="discord.css">
<div id="app"><div id="wordsWrapper"><div id="words">
  <letter class="correct" id="typed">a</letter><letter class="incorrect" id="errorLetter">b</letter>
  <letter id="pending">c</letter><div id="caret"></div>
</div></div></div>
<input id="plain" data-sky-field="light"><textarea id="notes" data-sky-field="dark"></textarea>
<input id="readonly" data-sky-field="light" readonly><input id="disabled" data-sky-field="light" disabled>
<input id="error" data-sky-field="light" aria-invalid="true">
<section id="actions">
  <div id="chip" role="button" tabindex="0"><span>Gaming</span></div>
  <button id="avatar" aria-label="Account"><img width="32" height="32" alt=""></button>
  <button id="button">Download</button>
  <input id="custom" type="submit" value="Save">
</section>
<label id="label"><span>Title</span><input id="nested" data-sky-field="nested-light"></label>
<yt-searchbox id="host"><input type="file" hidden><div id="search" class="ytSearchboxComponentInputContainer">
  <div class="ytSearchboxComponentInputBox"><form><textarea id="q" data-sky-field="light"></textarea></form></div>
  <button id="go">Search</button>
</div></yt-searchbox>
<yt-searchbox id="alternate"><input id="alt-q" type="text" data-sky-field="light"></yt-searchbox>
<yt-searchbox id="empty"><input type="file"></yt-searchbox>
<div id="app-mount"><aside class="sidebarList_test" id="sidebar"></aside><div class="searchBar_test" id="discord"><input></div></div>
<script src="contrast.js"></script>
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
    const gray = 'rgb(50, 52, 55)';
    check(style('app').backgroundColor === gray, 'other sites keep their canvas');
    root.dataset.skySite = 'monkeytype.com';
    const clear = 'rgba(0, 0, 0, 0)';
    check(getComputedStyle(document.body).backgroundColor === clear, 'Monkeytype page');
    for (const id of ['app','wordsWrapper','words']) {
      check(style(id).backgroundColor === clear && style(id).boxShadow === 'none', 'floating ' + id);
    }
    check(style('pending').color === 'rgb(173, 181, 199)', 'untyped contrast');
    check(style('typed').color === 'rgb(209, 208, 197)', 'correct letter');
    check(style('errorLetter').color === 'rgb(202, 71, 84)', 'incorrect letter');
    check(style('caret').backgroundColor === 'rgb(226, 183, 20)', 'caret');
    delete root.dataset.skyCanvas;
    check(style('app').backgroundColor === gray && style('pending').color === 'rgb(100, 102, 105)', 'without wallpaper');
    delete root.dataset.skySite;
    root.dataset.skyCanvas = '';
    const gold = 'rgba(255, 204, 102, 0.58)';
    check(style('plain').outlineColor === gold && style('plain').outlineWidth === '1px', 'plain field');
    check(style('notes').outlineColor === 'rgb(137, 90, 8)', 'amber on light backgrounds');
    // Deliver visible controls synchronously before --dump-dom snapshots the page.
    window.IntersectionObserver = class {
      constructor(callback) { this.callback = callback; }
      observe(target) { this.callback([{target, isIntersecting: true}]); }
      disconnect() {}
    };
    const contrast = createSkyContrast(() => {});
    contrast.scan(element('actions'));
    contrast.check();
    for (const id of ['chip','avatar','button']) check(style(id).outlineStyle === 'none', id + ' outline');
    check(style('custom').outlineStyle === 'dashed', 'site outline');
    check(style('button').color === 'rgb(255, 255, 255)', 'button contrast');
    element('chip').focus();
    check(style('chip').outlineColor === 'rgb(255, 204, 102)' && style('chip').outlineWidth === '2px', 'chip focus');
    check(style('chip').borderRadius === '8px', 'rounded focus on a flat wrapper');
    element('button').focus();
    check(style('chip').outlineStyle === 'none' && style('button').outlineWidth === '2px', 'button focus');
    element('custom').focus();
    check(style('custom').borderRadius === '22px', 'site focus shape');
    contrast.stop();
    check(style('button').color === 'rgb(85, 85, 85)', 'restore button contrast');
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
