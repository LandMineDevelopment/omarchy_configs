"""Local inventory and explicit, tracked-file-only capture into a review checkout."""

import hashlib
import os
import re
import stat
import subprocess
import tempfile
from pathlib import Path

HOME = Path.home()
CONFIG = Path(os.environ.get("XDG_CONFIG_HOME", HOME / ".config"))
DATA = Path(os.environ.get("XDG_DATA_HOME", HOME / ".local/share"))
STATE = Path(os.environ.get("XDG_STATE_HOME", HOME / ".local/state"))
THEME = CONFIG / "omarchy/themes/primary-space"
TEMPLATES = {
    "brave-flags.conf",
    "local/share/applications/chatgpt.desktop",
    "local/share/applications/t3code.desktop",
    "local/share/applications/t3code-url-handler.desktop",
    "local/share/applications/grok-bot.desktop",
}


def git(repo, *args):
    return subprocess.check_output(
        ["git", "-C", repo, "--literal-pathspecs", *args], text=True, timeout=20
    ).rstrip("\n")


def files(repo):
    # Only Omarchy payloads from the index. An ignored file, a new launcher
    # or an unreviewed directory can never become a capture source.
    if not (repo / "components.conf").is_file() or not (repo / ".git").exists():
        raise ValueError(f"Missing config checkout at {repo}. Set OMARCHY_CONFIG_REPO.")
    result = {}
    for key in git(repo, "ls-files", "-z").split("\0"):
        if not key or key.startswith(("tests/", "profiles/", "system/", "lib/")):
            continue
        if "/" not in key and not key.endswith((".conf", ".list", ".toml")):
            continue
        if key == "components.conf":
            continue
        if key.startswith("local/share/"):
            result[key] = DATA / key.removeprefix("local/share/")
        elif key.startswith(("local/bin/", "local/lib/")):
            result[key] = HOME / ("." + key)
        else:
            result[key] = CONFIG / key
    return result


def portable(key, contents):
    if key in TEMPLATES:
        contents = contents.replace(os.fsencode(DATA) + b"/", b"@DATA@/")
        contents = contents.replace(os.fsencode(HOME) + b"/", b"@HOME@/")
        contents = re.sub(rb"(?m)^Exec=(@DATA@/\S+/launch\.py) %U$", rb'Exec="\1" %U', contents)
        contents = contents.rstrip(b"\n") + b"\n"
    return contents


def signature(path, key):
    try:
        info = path.lstat()
        if stat.S_ISLNK(info.st_mode):
            return "link:" + hashlib.sha256(os.fsencode(path.readlink())).hexdigest()
        if not stat.S_ISREG(info.st_mode) or info.st_size > 8 * 1024 * 1024:
            return "unsupported"
        return ("x:" if info.st_mode & 0o111 else "-:") + hashlib.sha256(
            portable(key, path.read_bytes())
        ).hexdigest()
    except FileNotFoundError:
        return "missing"
    except PermissionError:
        return "unreadable"


def candidates():
    # Detect new entry points and overrides using metadata only, never glob
    # through browser profiles, editors' history, caches or agent data.
    patterns = {
        CONFIG: (
            "*",
            "hypr/*.lua",
            "omarchy/plugins/*/*",
            "omarchy/hooks/*.d/*",
            "omarchy/themed/*.tpl",
            "omarchy/defaults/*",
            "uwsm/env.d/*",
            "autostart/*.desktop",
            "systemd/user/*.service",
            "systemd/user/*.timer",
            "systemd/user/*.service.d/*.conf",
            "wireplumber/wireplumber.conf.d/*.conf",
        ),
        HOME / ".local/bin": ("*",),
        DATA: (
            "applications/*.desktop",
            "omarchy-session/scripts/omarchy-session",
            "*transparen*/*",
            "*primary-space*/*",
            "brave-*/*",
            "brave-*/extension/*",
            "brave-*/plugin/*",
        ),
    }
    for root, globs in patterns.items():
        for glob in globs:
            for path in root.glob(glob):
                name = path.name
                if name.startswith(".") or re.search(r"\.(bak|back|lock|log|sample|tmp|pyc)(\.|$)", name):
                    continue
                try:
                    info = path.lstat()
                except FileNotFoundError:
                    continue
                if stat.S_ISDIR(info.st_mode):
                    if root == CONFIG and glob == "*":
                        yield path, "directory"
                elif stat.S_ISREG(info.st_mode) or stat.S_ISLNK(info.st_mode):
                    yield path, str(info.st_mtime_ns) + ":" + str(info.st_size)


def theme():
    result = {}
    result["font"] = subprocess.check_output(
        ["fc-match", "monospace", "-f", "%{family}"], text=True, timeout=5
    ).split(",")[0]
    current = HOME / ".local/state/omarchy/current"
    for name in ("theme.name", "icons.name", "background", "../defaults/editor"):
        path = current / name
        if path.is_symlink():
            value = path.readlink().name
        elif path.is_file() and path.stat().st_size < 128:
            value = path.read_text().strip()
        else:
            value = "papercraft" if name == "icons.name" else "missing"
        result[path.name] = value
    if (THEME / ".git").exists():
        result["primary-space"] = git(THEME, "rev-parse", "HEAD")
        for line in git(THEME, "status", "--porcelain", "-uall").splitlines():
            result["theme change " + line[3:]] = line[:2] + ":" + signature(THEME / line[3:], "")
    else:
        result["primary-space"] = "unversioned" if THEME.exists() else "missing"
    return result


def inventory(repo, explicit, gui):
    entries = {("package", p): "gui" if p in gui else "other" for p in explicit}
    entries.update({("theme", name): value for name, value in theme().items()})
    paths = files(repo)
    entries.update({("config", key): signature(path, key) for key, path in paths.items()})
    known = set(paths.values())
    for path, metadata in candidates():
        if path not in known:
            entries["candidate", str(path).replace(str(HOME) + "/", "~/")] = metadata
    return entries


def journal(db, entries, now):
    with db:
        old = {
            (kind, name): value for kind, name, value in db.execute("SELECT kind,name,value FROM inventory")
        }
        for key in old.keys() | entries.keys():
            if old.get(key) == entries.get(key):
                continue
            if old:
                action = "added" if key not in old else "removed" if key not in entries else "changed"
                db.execute("INSERT INTO changes VALUES(?,?,?,?)", (now, *key, action))
            if key in entries:
                db.execute(
                    """INSERT INTO inventory VALUES(?,?,?,?)
                    ON CONFLICT(kind,name) DO UPDATE SET value=excluded.value""",
                    (*key, entries[key], now),
                )
            else:
                db.execute("DELETE FROM inventory WHERE kind=? AND name=?", key)


def acknowledge(db, repo, paths):
    tracked = files(repo)
    with db:
        for key in paths:
            if key not in tracked:
                raise ValueError(f"Unknown deployed path: {key}")
            db.execute(
                "INSERT OR REPLACE INTO reviewed VALUES(?,?,?)",
                (key, signature(tracked[key], key), signature(repo / key, key)),
            )


def compare(repo, db=None):
    reviewed = (
        {}
        if db is None
        else {name: (live, saved) for name, live, saved in db.execute("SELECT * FROM reviewed")}
    )
    result = {}
    for key, live in files(repo).items():
        actual = signature(live, key)
        saved = signature(repo / key, key)
        if actual != saved and reviewed.get(key) != (actual, saved):
            result[key] = (
                "missing"
                if actual == "missing"
                else "review link"
                if (live.is_symlink() or (repo / key).is_symlink())
                else "differs"
            )
    return result


def capture(repo, key):
    live = files(repo).get(key)
    target = repo / key
    if not live or not live.is_file() or not target.is_file():
        raise ValueError("Specify one existing tracked payload from review")
    if repo.resolve() == CONFIG.resolve() or target.samefile(live):
        raise ValueError("Run capture from a separate review checkout")
    if target.resolve() != target.absolute() or live.resolve() != live.absolute():
        raise ValueError("Review symlinks manually")
    if git(repo, "status", "--porcelain", "--", key):
        raise ValueError("Destination has uncommitted changes")
    if live.stat().st_size > 8 * 1024 * 1024:
        raise ValueError("Review large payload manually")
    payload = portable(key, live.read_bytes())
    if os.fsencode(HOME) + b"/" in payload:
        raise ValueError("Replace literal home paths with portable references manually")
    if b"\0" in payload or re.search(
        rb"""(?i)PRIVATE KEY-----|(?:password|api[_-]?key|secret|token)["']?\s*[:=]\s*\S+""", payload
    ):
        raise ValueError("Possible private or binary material. Review manually")
    with tempfile.NamedTemporaryFile(dir=target.parent, delete=False) as out:
        out.write(payload)
    pending = Path(out.name)
    try:
        pending.chmod(0o755 if live.stat().st_mode & 0o111 else 0o644)
        pending.replace(target)
    finally:
        pending.unlink(missing_ok=True)
