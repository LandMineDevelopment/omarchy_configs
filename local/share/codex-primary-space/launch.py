#!/usr/bin/python3
"""Run the installed Codex Desktop with a private, CSS-only resource copy."""
import base64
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
THEME = HERE / 'dark.css'
BACKDROP = HERE.parent / 'themes/primary-space/backdrop.css'
WALLPAPER = HERE / 'primary-space1.jpg'
CACHE = HERE / '.cache'


def theme_archive(path, css):
    """Append one CSS record. Existing file offsets and all other contents stay intact."""
    with path.open('rb') as src:
        tag, length, payload, size = struct.unpack('<4I', src.read(16))
        if tag != 4 or length != payload + 4 or not 0 < size <= payload - 4 < 16_777_216:
            raise ValueError('Unknown archive format')
        tree = json.loads(src.read(size))
        webview = tree['files']['webview']['files']
        assets = webview['assets']['files']
        start = length + 8

        def read(entry):
            src.seek(start + int(entry['offset']))
            data = src.read(entry['size'])
            if len(data) != entry['size'] or hashlib.sha256(data).hexdigest() != entry['integrity']['hash']:
                raise ValueError('Unexpected resource contents')
            return data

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

        data = original + b'\n' + css
        digest = entry['integrity']
        if digest['algorithm'] != 'SHA256' or len(data) > digest['blockSize']:
            raise ValueError('Unsupported stylesheet layout')
        digest['hash'] = hashlib.sha256(data).hexdigest()
        digest['blocks'] = [digest['hash']]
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


def build():
    css = THEME.read_bytes()
    if BACKDROP.is_file():
        css += b'\n' + BACKDROP.read_bytes()
    image = WALLPAPER.read_bytes()
    if css.count(b'PRIMARY_SPACE_JPEG') != 1 or not image.startswith(b'\xff\xd8\xff'):
        raise ValueError('Wallpaper or stylesheet changed')
    css = css.replace(b'PRIMARY_SPACE_JPEG', b'data:image/jpeg;base64,' + base64.b64encode(image))
    launcher = STOCK.read_bytes()
    marker = b'exec /usr/lib/chatgpt/ChatGPT '
    if launcher.count(marker) != 1:
        raise ValueError('Unrecognized package launcher')

    def version():
        key = hashlib.sha256(css + launcher + Path(__file__).read_bytes())
        for path in (APP, APP / 'ChatGPT', APP / 'resources', APP / RESOURCE, APP / 'resources/app.asar'):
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
                theme_archive(clone / RESOURCE, css)
                if signature != version():
                    raise ValueError('Package updated during theme build')
                (clone / '.primary-space').touch()
                clone.rename(dest)
        if not os.access(dest / 'ChatGPT', os.X_OK) or not (dest / RESOURCE).is_file() or not (dest / '.primary-space').is_file():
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
