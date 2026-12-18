"""Offline tests use a disposable cache and never open the application."""
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import launch


def inspect_archive(path):
    with path.open('rb') as stream:
        _, length, _, size = struct.unpack('<4I', stream.read(16))
        tree = json.loads(stream.read(size))
        body = 8 + length

        def walk(node, parent):
            for name, entry in node['files'].items():
                key = parent + '/' + name
                if 'files' in entry:
                    yield from walk(entry, key)
                elif 'offset' in entry:
                    stream.seek(body + int(entry['offset']))
                    data = stream.read(entry['size'])
                    digest = entry['integrity']
                    block = digest['blockSize']
                    blocks = [hashlib.sha256(data[i:i+block]).hexdigest() for i in range(0,len(data),block)]
                    if not blocks:
                        blocks = [hashlib.sha256(b'').hexdigest()]
                    actual = hashlib.sha256(data).hexdigest()
                    if actual != digest['hash'] or blocks != digest['blocks']:
                        raise ValueError('Integrity mismatch in ' + key)
                    yield key, actual

        return dict(walk(tree, ''))


class LauncherTest(unittest.TestCase):
    def test_chat_follows_active_primary_space(self):
        base = launch.THEME.read_bytes()
        with tempfile.TemporaryDirectory() as root, patch.object(launch, 'CURRENT', Path(root)):
            name = Path(root) / 'theme.name'
            chat = Path(root) / 'theme/chat.css'
            chat.parent.mkdir()
            name.write_text('primary-space\n')
            self.assertEqual(launch.stylesheet(), base)
            chat.write_bytes(b'/* shared chat */')
            self.assertEqual(launch.stylesheet(), base + b'\n' + chat.read_bytes())
            name.write_text('another-theme\n')
            self.assertEqual(launch.stylesheet(), base)

    def test_package_and_refresh(self):
        with tempfile.TemporaryDirectory(dir=launch.HERE) as root:
            package = Path(root) / 'installed'
            subprocess.run(['cp', '-a', '--reflink=auto', launch.APP, package], check=True)
            with patch.object(launch, 'APP', package), patch.object(launch, 'CACHE', Path(root) / 'cache'):
                source = inspect_archive(package / launch.RESOURCE)
                native = inspect_archive(package / launch.WINDOWS)
                app, command = launch.build()
                self.assertEqual(app, launch.build()[0])
                self.assertIn(b'"$@"', command)
                self.assertIn(b'${platform_flags[@]}',command)
                self.assertIn(b'${user_flags[@]}',command)
                result = inspect_archive(app / launch.RESOURCE)
                self.assertEqual(source.keys(), result.keys())
                changed = [k for k in source if source[k] != result[k]]
                self.assertEqual(len(changed), 1)
                self.assertRegex(changed[0], r'^/webview/assets/async/[\w-]+\.css$')
                windows = inspect_archive(app / launch.WINDOWS)
                self.assertEqual(native.keys(), windows.keys())
                changed = [k for k in native if native[k] != windows[k]]
                self.assertEqual(len(changed), 1)
                self.assertRegex(changed[0], r'^/\.vite/build/early-bootstrap-[\w-]+\.js$')
                (package / launch.WINDOWS).touch()
                newer, _ = launch.build()
                self.assertNotEqual(newer,app)
                self.assertFalse(app.exists())
                self.assertEqual(inspect_archive(package / launch.RESOURCE), source)
                self.assertEqual(inspect_archive(newer / launch.RESOURCE), result)
                self.assertEqual(inspect_archive(package / launch.WINDOWS), native)
                self.assertEqual(inspect_archive(newer / launch.WINDOWS), windows)

    def test_transparency_scoped_to_main_and_detached(self):
        color = (b'function bg({platform:p,appearance:a,opaqueWindowSurfaceEnabled:r,'
                 b'prefersDarkColors:n}){return r?{backgroundColor:n?"black":"white"}:{}}')
        overlay = b'{titleBarStyle:"hidden",titleBarOverlay:chrome(i)}'
        options = (b'function options(o,t){switch(t){case"primary":if("win32"===o||"linux"===o)return'
                   + overlay + b';case"detached":return' + overlay + b';case"secondary":return{}}}')
        themed = launch.transparent_windows(color + options)
        self.assertEqual(themed.count(b'transparent:"linux"===o,'), 2)
        self.assertIn(b'if("linux"===p&&("primary"===a||"detached"===a))return{backgroundColor:"#00000000"', themed)
        self.assertTrue(themed.endswith(b'case"secondary":return{}}}'))
        for changed in (color + color + options, color + options.replace(b'detached', b'popup'), options):
            with self.assertRaises(ValueError):
                launch.transparent_windows(changed)

    def test_unrecognized_package_fallback(self):
        with patch.object(launch, 'STOCK', launch.THEME), patch.object(launch.os, 'execv') as execute, \
             patch.object(launch.shutil, 'which', return_value=None), patch.object(launch.sys, 'argv', ['launch', 'codex://test']):
            launch.main()
            execute.assert_called_once_with(launch.STOCK, [str(launch.STOCK), 'codex://test'])

    def test_reject_bad_header(self):
        with tempfile.TemporaryDirectory(dir=launch.HERE) as root:
            archive = Path(root) / 'webview.asar'
            archive.write_bytes(bytes(16))
            with self.assertRaises(ValueError):
                launch.theme_archive(archive, b'')
            self.assertEqual(archive.read_bytes(), bytes(16))


if __name__ == '__main__':
    unittest.main()
