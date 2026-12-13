"""Exercise the actual packaged resources without editing the installation."""
import hashlib
import json
from pathlib import Path
import re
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
            for name, entry in node["files"].items():
                key = parent + '/' + name
                if "files" in entry:
                    yield from walk(entry, key)
                elif 'offset' in entry:
                    stream.seek(body + int(entry['offset']))
                    data = stream.read(entry['size'])
                    actual = hashlib.sha256(data).hexdigest()
                    if actual != entry['integrity']['hash']:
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

    def test_package_and_reload(self):
        with tempfile.TemporaryDirectory() as root, patch.object(launch, 'CACHE', Path(root)):
            app, command = launch.build()
            self.assertEqual(launch.build()[0], app)
            self.assertIn(b'"$@"', command)
            source = inspect_archive(launch.APP / launch.RESOURCE)
            result = inspect_archive(app / launch.RESOURCE)
            self.assertEqual(source.keys(), result.keys())
            changed = [k for k in source if source[k] != result[k]]
            self.assertEqual(len(changed), 2)
            changed.remove('/dist/electron-main/main-core.cjs')
            self.assertRegex(changed[0], r'^/dist/renderer/assets/index-[\w-]+\.css$')
            theme = Path(root) / 'alternate.css'
            theme.write_bytes(launch.THEME.read_bytes() + b'\n')
            with patch.object(launch, 'THEME', theme):
                newer, _ = launch.build()
                self.assertNotEqual(app, newer)
                self.assertFalse(app.exists())
                self.assertTrue((newer / launch.EXE).is_file())

    def test_dark_surfaces_do_not_dim_ink(self):
        css = launch.THEME.read_text()
        self.assertIn("background-color: rgb(0 0 0 / 45%)", css)
        self.assertNotRegex(css, r'\bopacity:\s*(?!1\b)\S')
        ink = re.findall(r'--sand-(?:text|icon)-\w+:\s*(\S+) ', css)
        self.assertIn("--cursor-placeholder-opacity: 1 !important", css)
        self.assertIn(".ProseMirror p.is-editor-empty:first-child::before", css)
        self.assertEqual(len(ink), 8)
        for color in ink:
            self.assertRegex(color, r'^#(?:[0-9a-f]{3}|[0-9a-f]{6})$')

    def test_window_options_are_scoped_and_guarded(self):
        window = (b'function fn(e){return e.isMac?{frame:!0}:e.isWindows?'
                  b'{frame:!1,titleBarOverlay:f(e)}:{frame:!1,titleBarStyle:"default"}}'
                  b'class Theme{getWindowBackgroundColor(){return '
                  b'color({theme:t[this.resolveTheme()],key:"chrome"})}}')
        result = launch.transparent_windows(window)
        self.assertEqual(result.count(b'transparent:!0'), 1)
        self.assertIn(b'titleBarStyle:"default",transparent:!0', result)
        self.assertIn(b'this.resolveTheme()==="dark"?"#00000000":color(', result)
        for invalid in (window + window, window.replace(b'isMac', b'other'),
                        window.replace(b'key:"chrome"', b'key:"settings"'), result):
            with self.assertRaises(ValueError):
                launch.transparent_windows(invalid)

    def test_package_refresh(self):
        # Simulate a package replacement on a temporary snapshot only.
        with tempfile.TemporaryDirectory() as root:
            package = Path(root) / 'Grok Bot'
            subprocess.run(['cp', '-a', '--reflink=auto', launch.APP, package], check=True)
            original = inspect_archive(launch.APP / launch.RESOURCE)
            with patch.object(launch, 'APP', package), patch.object(launch, 'CACHE', Path(root) / 'cache'):
                old, _ = launch.build()
                replaced = package / launch.RESOURCE
                replaced.touch()
                current, _ = launch.build()
                self.assertNotEqual(old, current)
                self.assertTrue((current / launch.EXE).is_file())
                self.assertFalse(old.exists())
                self.assertEqual(inspect_archive(replaced), original)

    def test_unfamiliar_launcher_falls_back_with_arguments(self):
        with patch.object(launch, 'STOCK', launch.THEME), patch.object(launch.os, 'execv') as execute, \
             patch.object(launch.shutil, 'which', return_value=None), patch.object(launch.sys, 'argv', ['launch', 'grokbot://example']):
            launch.main()
            execute.assert_called_once_with(launch.STOCK, [str(launch.STOCK), 'grokbot://example'])

    def test_unknown_resource_format_is_rejected(self):
        with tempfile.TemporaryDirectory() as root:
            archive = Path(root) / 'app.asar'
            archive.write_bytes(bytes(16))
            with self.assertRaises(ValueError):
                launch.theme_archive(archive, b'')
            self.assertEqual(archive.read_bytes(), bytes(16))


if __name__ == '__main__':
    unittest.main()
