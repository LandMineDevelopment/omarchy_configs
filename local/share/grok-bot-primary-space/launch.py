#!/usr/bin/python3
"""Theme the installed Grok Bot in a private, disposable copy."""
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

APP = Path('/opt/Grok Bot')
STOCK = Path('/usr/bin/grok-bot')
RESOURCE = Path('resources/app.asar')
THEME = Path(__file__).with_name('dark.css')
CURRENT = Path.home() / '.local/state/omarchy/current'
CACHE = Path.home() / '.cache/grok-bot-primary-space'
EXE = 'grok-bot'


def transparent_windows(code):
    # These two options belong to the main window and chat popouts. Do not
    # change global BrowserWindow defaults or other panels such as sign-in.
    chrome = b'{frame:!1,titleBarStyle:"default"}'
    dark_fill = b'getWindowBackgroundColor(){return '
    if code.count(chrome) != 1 or code.count(dark_fill) != 1:
        raise ValueError('Unrecognized Grok Bot window options')
    before = code.split(chrome)[0][-180:]
    color = code.split(dark_fill)[1].split(b'}', 1)[0]
    if (b'.isMac?' not in before or b'.isWindows?' not in before or
            b'titleBarOverlay:' not in before or b'this.resolveTheme()' not in color or
            b'key:"chrome"' not in color):
        raise ValueError('Grok Bot window style changed')
    code = code.replace(chrome, b'{frame:!1,titleBarStyle:"default",transparent:!0}')
    return code.replace(dark_fill, dark_fill + b'this.resolveTheme()==="dark"?"#00000000":')


def theme_archive(path, css):
    # Append only the new stylesheet and window options. All other entries
    # retain their original offsets, bytes and integrity records.
    with path.open('rb') as src:
        tag, length, payload, size = struct.unpack('<4I', src.read(16))
        if tag != 4 or length != payload + 4 or not 0 < size <= payload - 4 < 16_777_216:
            raise ValueError('Unknown archive format')
        tree = json.loads(src.read(size))
        renderer = tree['files']['dist']['files']['renderer']['files']
        assets = renderer['assets']['files']
        start = length + 8

        def read(entry):
            src.seek(start + int(entry['offset']))
            data = src.read(entry['size'])
            if len(data) != entry['size'] or hashlib.sha256(data).hexdigest() != entry['integrity']['hash']:
                raise ValueError('Unexpected resource contents')
            return data

        html = read(renderer['index.html'])
        names = re.findall(rb'href="\./assets/(index-[\w-]+\.css)"', html)
        if len(names) != 1:
            raise ValueError('Main stylesheet changed')
        entry = assets[names[0].decode()]
        original = read(entry)
        if not all(token in original for token in (b'--sand-bg-pane:', b'--sand-text-primary:', b'--sand-fill-bubble-agent:')):
            raise ValueError('Grok Bot theme variables changed')
        core = tree['files']['dist']['files']['electron-main']['files']['main-core.cjs']
        changes = [(entry, original + b'\n' + css), (core, transparent_windows(read(core)))]
        offset = path.stat().st_size - start
        for entry, data in changes:
            digest = entry['integrity']
            if digest['algorithm'] != 'SHA256' or len(data) > digest['blockSize']:
                raise ValueError('Unsupported app resource layout')
            digest['hash'] = hashlib.sha256(data).hexdigest()
            digest['blocks'] = [digest['hash']]
            entry.update(offset=str(offset), size=len(data))
            offset += len(data)
        header = json.dumps(tree, separators=(',', ':'), ensure_ascii=False).encode()
        padding = bytes(-len(header) % 4)
        payload = 4 + len(header) + len(padding)
        with path.with_suffix('.new').open('xb') as dst:
            dst.write(struct.pack('<4I', 4, payload + 4, payload, len(header)))
            dst.write(header + padding)
            src.seek(start)
            shutil.copyfileobj(src, dst, 1024 * 1024)
            for _, data in changes:
                dst.write(data)
    path.with_suffix('.new').replace(path)


def discard_old_copies(current):
    # Never remove a version while one of its processes could still be using it.
    older = {p for p in CACHE.iterdir() if p != current and re.fullmatch(r'[0-9a-f]{64}', p.name)
             and (p / '.primary-space').is_file() and not p.is_symlink()}
    if not older:
        return
    for executable in Path('/proc').glob('[0-9]*/exe'):
        try:
            older.discard(executable.readlink().parent)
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
    # Preserve the packaged launch options, user flags and protocol arguments.
    launcher = STOCK.read_bytes()
    marker = b'GROK_BOT_BIN="/opt/Grok Bot/grok-bot"'
    if launcher.count(marker) != 1:
        raise ValueError('Unrecognized package launcher')
    def version():
        key = hashlib.sha256(css + launcher + Path(__file__).read_bytes())
        for path in (APP, APP / EXE, APP / RESOURCE, APP / 'resources'):
            st = path.stat()
            key.update(str((st.st_ino, st.st_size, st.st_ctime_ns)).encode())
        return key.hexdigest()

    CACHE.mkdir(mode=0o700, parents=True, exist_ok=True)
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
        if not os.access(dest / EXE, os.X_OK) or not (dest / RESOURCE).is_file() or not (dest / '.primary-space').is_file():
            raise ValueError('Incomplete cache')
        discard_old_copies(dest)
    return dest, launcher.replace(marker, b'GROK_BOT_BIN="$GROK_THEME_DIR/grok-bot"\nunset GROK_THEME_DIR')


def main():
    try:
        dest, launcher = build()
        os.environ['GROK_THEME_DIR'] = str(dest)
        os.execv('/bin/bash', ['bash', '-c', launcher, str(STOCK), *sys.argv[1:]])
    except (OSError, ValueError, KeyError, TypeError, struct.error, subprocess.CalledProcessError) as error:
        print(f'Grok Bot theme unavailable ({error}). Using the installed application.', file=sys.stderr)
        if shutil.which('notify-send'):
            subprocess.run(['notify-send', 'Grok Bot', 'Theme unavailable. Opening the installed version.'], check=False)
        os.execv(STOCK, [str(STOCK), *sys.argv[1:]])


if __name__ == '__main__':
    main()
