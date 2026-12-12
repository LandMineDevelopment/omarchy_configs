"""Private Omarchy activity ledger and migration review."""

import argparse
import fcntl
import json
import os
import sqlite3
import subprocess
import sys
import time
from collections import defaultdict
from datetime import date, datetime, timedelta
from datetime import time as midnight
from pathlib import Path

import activity
import drift
from activity import duration

ROOT = drift.STATE / "omarchy-tracker"
RETENTION = 90
REFRESH = 300
MODES = ("active", "idle", "background")


def database(root=ROOT):
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    if root.is_symlink() or root.stat().st_uid != os.getuid():
        raise ValueError("Use a private, user-owned state directory")
    root.chmod(0o700)
    db = sqlite3.connect(root / "history.sqlite3", timeout=5)
    db.executescript("""
        PRAGMA journal_mode=WAL;
        CREATE TABLE IF NOT EXISTS spans(
            id INTEGER PRIMARY KEY, app TEXT, mode TEXT, start INTEGER, stop INTEGER);
        CREATE INDEX IF NOT EXISTS recent ON spans(stop);
        CREATE TABLE IF NOT EXISTS inventory(
            kind TEXT, name TEXT, value TEXT, since INTEGER, PRIMARY KEY(kind,name));
        CREATE TABLE IF NOT EXISTS changes(at INTEGER, kind TEXT, name TEXT, action TEXT);
        CREATE TABLE IF NOT EXISTS notes(app TEXT PRIMARY KEY, purpose TEXT);
        CREATE TABLE IF NOT EXISTS reviewed(name TEXT PRIMARY KEY, live TEXT, saved TEXT);
    """)
    return db


def stamp(ts):
    return datetime.fromtimestamp(ts).isoformat(" ", timespec="seconds") if ts else "–"


def day_start(day):
    return int(datetime.combine(day, midnight.min).timestamp())


def split_days(start, stop):
    while start < stop:
        day = date.fromtimestamp(start)
        end = min(stop, day_start(day + timedelta(days=1)))
        yield day.isoformat(), end - start
        start = end


def priorities(repo):
    def read(path):
        return {line for raw in path.read_text().splitlines() if (line := raw.split("#")[0].strip())}

    profile = repo / "profiles/omarchy"
    shared = read(repo / "packages.txt")
    core = read(profile / "packages.txt")
    later = read(profile / "later.txt")
    base = Path("/usr/share/omarchy/install/omarchy-base.packages")
    protected = shared | {"limine-snapper-sync", "pcsc-tools"} | (read(base) if base.is_file() else set())
    return protected, core, later


def suggest(active, days, observed, background):
    if days >= 5 or active >= 3 * 3600:
        return "frequent"
    if observed < 14:
        return "learning"
    if not active and background:
        return "background only"
    if not active:
        return "no focus seen"
    if days <= 1 and active < 900:
        return "rare"
    return "occasional"


def summary(db, repo, start, now):
    protected, core, later = priorities(repo)
    installed = dict(db.execute("SELECT name,since FROM inventory WHERE kind='package' AND value='gui'"))
    purposes = dict(db.execute("SELECT * FROM notes"))
    amounts = defaultdict(lambda: dict.fromkeys(MODES, 0))
    daily = defaultdict(lambda: defaultdict(int))
    visits, last = defaultdict(int), defaultdict(int)
    for app, mode, begin, end in db.execute(
        "SELECT app,mode,start,stop FROM spans WHERE stop>? AND start<?", (start, now)
    ):
        begin, end = max(start, begin), min(now, end)
        amounts[app][mode] += end - begin
        if mode == "active":
            visits[app] += 1
            last[app] = max(last[app], end)
            for day, seconds in split_days(begin, end):
                daily[app][day] += seconds
    days = sorted(day for day, seconds in daily["@desktop"].items() if seconds >= 1800)
    rows = []
    candidates = set(installed) - protected
    for app in sorted(candidates | (set(amounts) - {"@desktop"})):
        totals = amounts[app]
        observed = sum(day > date.fromtimestamp(installed.get(app, start)).isoformat() for day in days)
        use = suggest(totals["active"], len(daily[app]), observed, totals["background"])
        bucket = (
            "base"
            if app in protected
            else "core"
            if app in core
            else "later"
            if app in later
            else "unlisted"
            if app in candidates
            else "manual"
        )
        recommendation = ""
        if app in candidates:
            if use == "frequent" and bucket != "core":
                recommendation = "consider core"
            elif use in {"rare", "no focus seen"} and bucket != "later":
                recommendation = "consider later"
            elif use == "background only":
                recommendation = "check service"
        rows.append(
            dict(
                app=app,
                **totals,
                visits=visits[app],
                days=len(daily[app]),
                observed=observed,
                last_active=stamp(last[app]),
                usage=use,
                install=bucket,
                suggestion=recommendation,
                purpose=purposes.get(app, ""),
                daily=dict(daily[app]),
            )
        )
    rows.sort(key=lambda r: (-r["active"], -r["background"], r["app"]))
    updated = db.execute("SELECT max(stop) FROM spans WHERE app='@desktop'").fetchone()[0]
    return {
        "start": stamp(start),
        "end": stamp(now),
        "last_sample": stamp(updated),
        "collecting": bool(updated and 0 <= now - updated <= activity.HEARTBEAT * 2),
        "coverage_days": len(days),
        "desktop": amounts["@desktop"],
        "daily": dict(daily["@desktop"]),
        "apps": rows,
    }


def history(db, start):
    return [
        {"at": stamp(at), "kind": kind, "name": name, "action": action}
        for at, kind, name, action in db.execute(
            "SELECT * FROM changes WHERE at>=? ORDER BY at DESC,kind,name", (start,)
        )
    ]


def display(report):
    health = "receiving samples" if report["collecting"] else "no recent sample"
    print(
        f"{report['start']} to {report['end']}   ·   {health}   ·   {report['coverage_days']} qualifying days"
    )
    print(
        f"{'APP':26} {'ACTIVE':>9} {'IDLE':>9} {'BACK':>9}  FOCUS  DAYS  LAST ACTIVE       INSTALL   USAGE"
    )
    for row in report["apps"]:
        times = " ".join(f"{duration(row[m]):>9}" for m in MODES)
        print(
            f"{row['app']:26} {times} {row['visits']:6} {row['days']:5}  {row['last_active'][:16]:16}  "
            f"{row['install']:9} {row['usage']}",
            row["suggestion"],
            row["purpose"],
        )
    if not report["apps"]:
        print("Waiting for app inventory and the first completed interval.")
    if "drift" in report:
        print("\nDesktop preferences", json.dumps(report["theme"], ensure_ascii=False))
        print("\nLive files vs checkout")
        for name, state in report["drift"].items():
            print(f"  {state:12} {name}")
        print("\nRecent changes (latest 30, use changes for all)")
        for change in report["changes"][:30]:
            print(" ", *change.values())
        print("\nReview one tracked file with ./configctl capture PATH and git diff.")


def collect(db, repo):
    with (ROOT / "collector.lock").open("w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        recorder = activity.Recorder(db)
        refresh_at = 0
        aliases, executables = None, None
        for idle in activity.observations():
            now = int(time.time())
            if time.monotonic() >= refresh_at:
                try:
                    explicit, gui, aliases, executables = activity.packages()
                    drift.journal(db, drift.inventory(repo, explicit, gui), now)
                    from dashboard import publish

                    publish(summary(db, repo, day_start(date.today() - timedelta(days=29)), now), ROOT)
                except (OSError, RuntimeError, ValueError, subprocess.SubprocessError) as exc:
                    if aliases is None:
                        raise
                    print(f"Review refresh failed: {exc}", file=sys.stderr)
                with db:
                    cutoff = now - RETENTION * 86400
                    db.execute("DELETE FROM spans WHERE stop<?", (cutoff,))
                    db.execute("DELETE FROM changes WHERE at<?", (cutoff,))
                refresh_at = time.monotonic() + REFRESH
            try:
                states = activity.snapshot(aliases, executables, idle)
            except (OSError, TypeError, ValueError, subprocess.SubprocessError) as exc:
                # Drop the gap rather than attributing it to a stale foreground app.
                print(f"No desktop sample ({type(exc).__name__})", file=sys.stderr)
                recorder = activity.Recorder(db)
                continue
            recorder.sample(int(time.time()), states)


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    subs = parser.add_subparsers(dest="command", required=True)
    subs.add_parser("collect", help="run the login service")
    for name in ("report", "review", "timeline", "changes", "chart", "open"):
        sub = subs.add_parser(name)
        sub.add_argument("--days", type=int, default=1 if name == "timeline" else 30)
        if name not in {"chart", "open"}:
            sub.add_argument("--json", action="store_true")
        if name == "timeline":
            sub.add_argument("--app")
        if name == "review":
            sub.add_argument("--all", action="store_true", help="include acknowledged differences")
    note = subs.add_parser("note", help="record a private reason to keep an app")
    note.add_argument("app")
    note.add_argument("purpose", help="empty string clears it")
    subs.add_parser("capture", help="copy a reviewed tracked path into the checkout").add_argument("path")
    subs.add_parser("ack", help="remember a local exception until either copy changes").add_argument(
        "paths", nargs="+"
    )
    args = parser.parse_args()
    repo = Path(os.environ.get("OMARCHY_CONFIG_REPO", Path.home() / "omarchy-configs")).resolve()
    if args.command == "capture":
        drift.capture(repo, args.path)
        print("Copied into checkout only. Review git diff --", args.path)
        return
    db = database()
    if args.command == "collect":
        return collect(db, repo)
    if args.command == "ack":
        return drift.acknowledge(db, repo, args.paths)
    if args.command == "note":
        with db:
            if args.purpose:
                db.execute("INSERT OR REPLACE INTO notes VALUES(?,?)", (args.app, args.purpose))
            else:
                db.execute("DELETE FROM notes WHERE app=?", (args.app,))
        return
    if not 1 <= args.days <= RETENTION:
        parser.error(f"--days must be from 1 to {RETENTION}")
    now = int(time.time())
    start = day_start(date.today() - timedelta(days=args.days - 1))
    if args.command == "timeline":
        data = [
            {"start": stamp(max(start, a)), "stop": stamp(min(b, now)), "app": app, "state": mode}
            for a, b, app, mode in db.execute(
                """SELECT start,stop,app,mode FROM spans WHERE stop>? AND start<? AND app!='@desktop'
                       AND (? IS NULL OR app=?) ORDER BY start, app""",
                (start, now, args.app, args.app),
            )
        ]
    elif args.command == "changes":
        data = history(db, start)
    else:
        data = summary(db, repo, start, now)
        if args.command == "review":
            data.update(
                drift=drift.compare(repo, None if args.all else db),
                theme=drift.theme(),
                changes=history(db, start),
            )
        if args.command in {"chart", "open"}:
            from dashboard import publish

            chart = publish(data, ROOT)
            if args.command == "open":
                subprocess.run(["xdg-open", chart], check=True)
            else:
                print(chart)
            return
    if args.json:
        print(json.dumps(data, indent=2))
    elif isinstance(data, list):
        for row in data:
            print(*row.values())
        if not data:
            print("No records for this period.")
    else:
        display(data)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, RuntimeError, sqlite3.Error, subprocess.SubprocessError) as error:
        sys.exit(f"omarchy-tracker: {error}")
