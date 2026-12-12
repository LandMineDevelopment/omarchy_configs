"""Observe application identities, never persist window titles, URLs or argv."""

import contextlib
import json
import os
import re
import select
import shlex
import socket
import subprocess
import tempfile
import time
from pathlib import Path

HEARTBEAT = 20
PROTOCOL = "/usr/share/wayland-protocols/staging/ext-idle-notify/ext-idle-notify-v1.xml"
EVENTS = {b"activewindowv2", b"openwindow", b"closewindow", b"lockgroups", b"sessionlock"}
# Desktop IDs or executable names which differ from the installed package.
ALIASES = {
    "com.t3tools.t3code": "t3code",
    "t3-code": "t3code",
    "t3code": "t3code",
    "org.omarchy.cliamp": "cliamp",
    "codex-desktop": "openai-codex-desktop",
    "com.superwhisper.settings": "superwhisper-bin",
    "superwhisper": "superwhisper-bin",
    "brave": "brave-bin",
    "soffice.bin": "libreoffice-fresh",
    "org.omarchy.terminal": "foot",
    "chatgpt": "openai-codex-desktop",
}
WRAPPERS = {
    "env",
    "sh",
    "bash",
    "python",
    "python3",
    "java",
    "electron",
    "node",
    "flatpak",
    "gtk-launch",
    "xdg-open",
    "uwsm",
    "xdg-terminal-exec",
}


def desktop_entry(path):
    header = path.read_text(errors="replace").partition("[Desktop Entry]")[2].split("\n[", 1)[0]
    return dict(line.split("=", 1) for line in header.splitlines() if "=" in line)


def packages():
    explicit = set(subprocess.check_output(["pacman", "-Qqe"], text=True, timeout=15).split())
    files = sorted(Path("/usr/share/applications").glob("*.desktop"))
    owners = {}
    if not files or not explicit:
        raise RuntimeError("No installed desktop inventory")
    # Some user-installed launchers have no pacman owner. Keep the file name
    # in the response so one missing entry cannot misalign the others.
    result = subprocess.run(
        ["pacman", "-Qo", *files],
        check=False,
        capture_output=True,
        text=True,
        env=dict(os.environ, LC_ALL="C"),
        timeout=30,
    )
    for line in result.stdout.splitlines():
        path, sep, info = line.partition(" is owned by ")
        if sep:
            owners[Path(path)] = info.split()[0]
    if not owners or Path("/var/lib/pacman/db.lck").exists():
        raise RuntimeError("Cannot identify installed desktop packages")
    classes, executables, gui = {}, {}, set()
    for path, package in owners.items():
        fields = desktop_entry(path)
        if not fields or fields.get("Terminal", "").lower() == "true":
            continue
        classes[path.stem.lower()] = package
        if wmclass := fields.get("StartupWMClass"):
            classes[wmclass.lower()] = package
        try:
            command = shlex.split(fields.get("Exec", ""))
        except ValueError:
            command = []
        if (
            command
            and (exe := Path(command[0]).name.lower()) not in WRAPPERS
            and (exe not in {"foot", "ghostty", "kitty", "alacritty"} or exe == package)
        ):
            executables[exe] = package
        if fields.get("NoDisplay", "").lower() != "true" and package in explicit:
            gui.add(package)
    # Resolve web apps to their local launcher names. Chromium classes
    # can encode private hostnames, accounts or paths.
    data = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local/share"))
    for launcher in (data / "applications").glob("*.desktop"):
        if launcher.is_symlink() or not launcher.is_file():
            continue
        entry = desktop_entry(launcher)
        wm = entry.get("StartupWMClass", "").lower()
        if (
            wm
            and entry.get("Exec", "").startswith("omarchy-launch-webapp ")
            and re.fullmatch(r"[A-Za-z0-9_ +()-]{1,48}", launcher.stem)
        ):
            for prefix in ("chrome-", "brave-", "chromium-"):
                classes[prefix + wm.partition("-")[2]] = "web/" + launcher.stem
    executables.update(ALIASES)
    return explicit, gui, executables | classes | ALIASES, executables


def running(executables):
    """Include known desktop processes while their windows are closed to tray."""
    found = set()
    for proc in Path("/proc").iterdir():
        if not proc.name.isdigit():
            continue
        try:
            if proc.stat().st_uid == os.getuid():
                name = (proc / "exe").readlink().name.removesuffix(" (deleted)").lower()
                if name in executables:
                    found.add(executables[name])
        except OSError:  # Process ended, or the kernel forbids inspecting it.
            continue
    return found


def windows(clients, address, aliases, processes, idle, locked):
    states = dict.fromkeys(processes, "background")
    focus = None
    for client in clients:
        if not client.get("mapped"):
            continue
        name = (client.get("initialClass") or client.get("class") or "").lower()
        if name == "org.omarchy.screensaver":
            idle = True
            continue
        app = aliases.get(name) or aliases.get((client.get("class") or "").lower())
        if not app and name.startswith(("brave-", "chrome-", "chromium-", "msedge-", "crx_")):
            app = "web/other"
        if not app:
            # An unknown class is useful locally but is never a package to install.
            app = "window/" + (name if re.fullmatch(r"[a-z0-9_.+-]{1,80}", name) else "other")
        states[app] = "background"
        if address and client.get("address") == address:
            focus = app
    if focus:
        states[focus] = "idle" if idle or locked else "active"
    # Count actual observation time even on an empty workspace.
    states["@desktop"] = "idle" if idle or locked else "active"
    return states


def snapshot(aliases, executables, idle):
    raw = subprocess.check_output(
        ["hyprctl", "--batch", "j/locked ; j/activewindow ; j/clients"],
        timeout=4,
        text=True,
        stderr=subprocess.DEVNULL,
    )
    decoder = json.JSONDecoder()
    lock, remaining = decoder.raw_decode(raw.lstrip())
    tail = raw.lstrip()[remaining:].lstrip()
    active, remaining = decoder.raw_decode(tail)
    clients = json.loads(tail[remaining:])
    if (
        not isinstance(lock, dict)
        or not isinstance(lock.get("locked"), bool)
        or not isinstance(active, dict)
        or not isinstance(clients, list)
    ):
        raise TypeError("Incomplete Hyprland snapshot")
    return windows(clients, active.get("address"), aliases, running(executables), idle, lock["locked"])


class Recorder:
    """Extend a span only between consecutive live observations."""

    def __init__(self, db):
        self.db = db
        self.previous = {}
        self.start = None
        self.ids = {}

    def sample(self, now, states):
        if self.start is None or not 0 <= now - self.start <= HEARTBEAT * 2:
            self.ids.clear()
        elif now > self.start:
            with self.db:
                for app, mode in self.previous.items():
                    if app in self.ids:
                        self.db.execute("UPDATE spans SET stop=? WHERE id=?", (now, self.ids[app]))
                    else:
                        row = self.db.execute(
                            "INSERT INTO spans(app,mode,start,stop) VALUES(?,?,?,?)",
                            (app, mode, self.start, now),
                        )
                        self.ids[app] = row.lastrowid
        self.ids = {k: v for k, v in self.ids.items() if states.get(k) == self.previous[k]}
        self.start, self.previous = now, states


@contextlib.contextmanager
def seat_monitor():
    # Compile against the machine's protocol headers in a private temporary
    # directory. No binary, extra compositor plugin or privileged input access.
    with tempfile.TemporaryDirectory() as temp:
        for mode, output in [("client-header", "idle.h"), ("private-code", "protocol.c")]:
            subprocess.run(["wayland-scanner", mode, PROTOCOL, output], cwd=temp, check=True)
        subprocess.run(
            [
                "cc",
                "-O2",
                "-Wall",
                "-I.",
                Path(__file__).with_name("idle.c").resolve(),
                "protocol.c",
                "-lwayland-client",
                "-o",
                "seat",
            ],
            cwd=temp,
            check=True,
        )
        with subprocess.Popen([Path(temp) / "seat"], stdout=subprocess.PIPE, bufsize=0) as proc:
            try:
                if not select.select([proc.stdout], [], [], 5)[0] or proc.stdout.readline() != b"ready\n":
                    raise RuntimeError("Wayland idle monitor failed to start")
                # The running process keeps the executable mapped. Do not leave
                # compiler output behind on logout or an unexpected shutdown.
                for name in ("seat", "idle.h", "protocol.c"):
                    (Path(temp) / name).unlink()
                yield proc.stdout
            finally:
                proc.terminate()


def observations():
    path = Path(os.environ["XDG_RUNTIME_DIR"]) / "hypr" / os.environ["HYPRLAND_INSTANCE_SIGNATURE"]
    with seat_monitor() as seat, socket.socket(socket.AF_UNIX) as events:
        events.connect(str(path / ".socket2.sock"))
        idle, pending = False, b""
        while True:
            yield idle
            deadline = time.monotonic() + HEARTBEAT
            while (delay := deadline - time.monotonic()) > 0:
                ready, _, _ = select.select([events, seat], [], [], delay)
                if seat in ready:
                    value = seat.readline()
                    if value not in {b"active\n", b"idle\n"}:
                        raise RuntimeError("Lost Wayland idle monitor")
                    idle = value == b"idle\n"
                    break
                if events in ready:
                    chunk = events.recv(65536)
                    if not chunk:
                        raise RuntimeError("Hyprland disconnected")
                    *lines, pending = (pending + chunk).split(b"\n")
                    if any(line.partition(b">>")[0] in EVENTS for line in lines):
                        break


def duration(seconds):
    if seconds >= 3600:
        return f"{seconds // 3600}h {seconds % 3600 // 60:02}m"
    return f"{seconds // 60}m {seconds % 60:02}s" if seconds >= 60 else f"{seconds}s"
