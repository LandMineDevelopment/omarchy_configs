#!/usr/bin/python3
"""Run the installed Codex Desktop with a private, themed resource copy."""
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
APP = Path('/usr/lib/chatgpt')
STOCK = Path('/usr/bin/codex-desktop')
RESOURCE = Path('resources/webview.asar')
WINDOWS = Path('resources/app.asar')
THEME = HERE / 'dark.css'
CURRENT = Path.home() / '.local/state/omarchy/current'
CACHE = HERE / '.cache'


def transparent_windows(code):
    # Codex uses the same color helper at creation and on appearance updates.
    # Keep the stock opaque renderer palette, changing only the native canvas.
    fill = re.compile(rb'\{platform:([\w$]+),appearance:([\w$]+),opaqueWindowSurfaceEnabled:[\w$]+,'
                      rb'prefersDarkColors:[\w$]+\}\)\{(?=return [\w$]+\?\{backgroundColor:)')
    chrome = re.compile(rb'if\("win32"===([\w$]+)\|\|"linux"===\1\)return'
                        rb'(?=\{titleBarStyle:"hidden",titleBarOverlay:)')
    overlay = b'{titleBarStyle:"hidden",titleBarOverlay:'
    if len(fill.findall(code)) != 1 or len(chrome.findall(code)) != 1 or code.count(overlay) != 2:
        raise ValueError('Unrecognized Codex window options')
    main, detached, _ = code.split(overlay)
    if b'case"primary":' not in main[-550:] or b'case"detached":' not in detached:
        raise ValueError('Codex window roles changed')
    platform = chrome.search(code)[1]
    code = code.replace(overlay, b'{transparent:"linux"===' + platform + b',' + overlay[1:])
    return fill.sub(rb'\g<0>if("linux"===\1&&("primary"===\2||"detached"===\2))'
                    rb'return{backgroundColor:"#00000000",backgroundMaterial:null};', code)


def window_entry(files, read):
    bundles = files['.vite']['files']['build']['files']
    matches = []
    for name, entry in bundles.items():
        if name.startswith('early-bootstrap-') and name.endswith('.js'):
            code = read(entry)
            if b'applyWindowBackdrop(' in code and b'.setBackgroundColor(' in code:
                matches.append((entry, code))
    if len(matches) != 1:
        raise ValueError('Codex desktop bootstrap changed')
    entry, code = matches[0]
    return entry, transparent_windows(code)


def style_entry(files, read, css):
    webview = files['webview']['files']
    assets = webview['assets']['files']
    # Locate the shared stylesheet by semantics and verify the runtime
    # bundles for both windows still reference its content-hashed name.
    sheets = assets['async']['files']
    matches = []
    for name, entry in sheets.items():
        if name.endswith('.css') and entry['size'] > 100_000:
            sheet = read(entry)
            if all(v in sheet for v in (b'[data-app-shell-frame]', b'.electron-opaque body',
                                         b'--app-color-text-foreground', b'.sidebar-foreground')):
                matches.append((name, entry, sheet))
    if len(matches) != 1:
        raise ValueError('Codex shell stylesheet changed')
    name, entry, original = matches[0]
    for page in ('index.html', 'detached-window.html'):
        scripts = re.findall(rb'<script [^>]*src="/assets/([\w.-]+\.js)"', read(webview[page]))
        if not any(name.removesuffix('.css').encode() in read(assets[key.decode()]) for key in scripts):
            raise ValueError('Codex stylesheet loading changed')

    return entry, original + b'\n' + css


def theme_archive(path, css=None):
    """Append one replacement entry and retain the other records unchanged."""
    with path.open('rb') as src:
        tag, length, payload, size = struct.unpack('<4I', src.read(16))
        if tag != 4 or length != payload + 4 or not 0 < size <= payload - 4 < 16_777_216:
            raise ValueError('Unknown archive format')
        tree = json.loads(src.read(size))
        start = length + 8

        def read(entry):
            src.seek(start + int(entry['offset']))
            data = src.read(entry['size'])
            if len(data) != entry['size'] or hashlib.sha256(data).hexdigest() != entry['integrity']['hash']:
                raise ValueError('Unexpected resource contents')
            return data

        files = tree['files']
        entry, data = window_entry(files, read) if css is None else style_entry(files, read, css)
        digest = entry['integrity']
        block = digest['blockSize']
        if digest['algorithm'] != 'SHA256' or block <= 0:
            raise ValueError('Unsupported resource layout')
        digest['hash'] = hashlib.sha256(data).hexdigest()
        digest['blocks'] = [hashlib.sha256(data[i:i+block]).hexdigest() for i in range(0, len(data), block)]
        entry.update(offset=str(path.stat().st_size - start), size=len(data))
        header = json.dumps(tree, separators=(',', ':'), ensure_ascii=False).encode()
        padding = bytes(-len(header) % 4)
        payload = 4 + len(header) + len(padding)
        with path.with_suffix('.new').open('xb') as dst:
            dst.write(struct.pack('<4I', 4, payload + 4, payload, len(header)))
            dst.write(header + padding)
            src.seek(start)
            shutil.copyfileobj(src, dst, 1024 * 1024)
            dst.write(data)
    path.with_suffix('.new').replace(path)


def discard_old_copies(current):
    older = {p for p in CACHE.iterdir() if p != current and re.fullmatch(r'[0-9a-f]{64}', p.name)
             and (p / '.primary-space').is_file() and not p.is_symlink()}
    if not older:
        return
    # Keep versions that still have a running desktop, helper or CLI.
    for exe in Path('/proc').glob('[0-9]*/exe'):
        try:
            older.difference_update(exe.readlink().parents)
        except OSError:
            continue
    for path in older:
        shutil.rmtree(path)


def stylesheet():
    base = THEME.read_bytes()
    name = CURRENT / 'theme.name'
    chat = CURRENT / 'theme/chat.css'
    if chat.is_file() and name.is_file() and name.read_text().strip() == 'primary-space':
        return base + b'\n' + chat.read_bytes()
    return base


def build():
    css = stylesheet()
    launcher = STOCK.read_bytes()
    marker = b'exec /usr/lib/chatgpt/ChatGPT '
    if launcher.count(marker) != 1:
        raise ValueError('Unrecognized package launcher')

    def version():
        key = hashlib.sha256(css + launcher + Path(__file__).read_bytes())
        for path in (APP, APP / 'ChatGPT', APP / 'resources', APP / RESOURCE, APP / WINDOWS):
            st = path.stat()
            key.update(str((st.st_ino, st.st_size, st.st_ctime_ns)).encode())
        return key.hexdigest()

    CACHE.mkdir(mode=0o700, exist_ok=True)
    with (CACHE / 'lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        signature = version()
        dest = CACHE / signature
        if not dest.exists():
            with tempfile.TemporaryDirectory(dir=CACHE) as staging:
                clone = Path(staging) / 'app'
                subprocess.run(['cp','-a','--reflink=auto',APP,clone], check=True)
                theme_archive(clone / WINDOWS)
                theme_archive(clone / RESOURCE, css)
                if signature != version():
                    raise ValueError('Package updated during theme build')
                (clone / '.primary-space').touch()
                clone.rename(dest)
        if not os.access(dest / 'ChatGPT', os.X_OK) or not all(
                (dest / item).is_file() for item in (RESOURCE, WINDOWS, '.primary-space')):
            raise ValueError('Incomplete cache')
        discard_old_copies(dest)
    # Reuse the package's own flag handling, including native Wayland launch.
    return dest, launcher.replace(marker, b'exec "$CODEX_THEME_DIR/ChatGPT" ')


def main():
    try:
        dest, launcher = build()
        os.environ['CODEX_THEME_DIR'] = str(dest)
        os.execv('/bin/bash', ['bash', '-c', launcher, str(STOCK), *sys.argv[1:]])
    except (OSError, ValueError, KeyError, TypeError, struct.error, subprocess.CalledProcessError) as error:
        print(f'Codex theme unavailable ({error}). Using installed app.', file=sys.stderr)
        if shutil.which('notify-send'):
            subprocess.run(['notify-send', 'Codex Desktop', 'Theme unavailable. Opening the installed version.'], check=False)
        os.execv(STOCK, [str(STOCK), *sys.argv[1:]])


if __name__ == '__main__':
    main()
