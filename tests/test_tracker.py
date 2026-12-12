import json
import subprocess
import sys
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path
from unittest.mock import patch

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "local/share/omarchy-tracker"))
import activity
import dashboard
import drift
import tracker


class Ledger(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.db = tracker.database(self.root / "state")
        self.addCleanup(self.db.close)
        self.recorder = activity.Recorder(self.db)

    def test_window_identity_and_privacy(self):
        clients = [
            {"mapped": True, "initialClass": "Editor", "title": "confidential", "address": "1"},
            {"mapped": True, "initialClass": "Editor", "address": "2"},
            {"mapped": True, "initialClass": "brave-private.example__person-Default", "address": "3"},
            {"mapped": False, "initialClass": "hidden"},
        ]
        for idle, locked, expected in [
            (False, False, "active"),
            (True, False, "idle"),
            (False, True, "idle"),
        ]:
            states = activity.windows(clients, "1", {"editor": "edit"}, {"tray", "edit"}, idle, locked)
            self.assertEqual(
                states,
                {"@desktop": expected, "edit": expected, "web/other": "background", "tray": "background"},
            )
        self.assertNotIn("active", activity.windows(clients, None, {}, set(), True, False).values())

    def test_launcher_comments_and_actions(self):
        launcher = self.root / "demo.desktop"
        launcher.write_text(
            "# About this app\n[Desktop Entry]\nExec=real\nTerminal=true\n"
            "[Desktop Action New]\nExec=wrong\n"
        )
        self.assertEqual(activity.desktop_entry(launcher), {"Exec": "real", "Terminal": "true"})

    def test_continuity_shutdown_and_suspend(self):
        for at, state in [
            (10, "active"),
            (15, "active"),
            (30, "idle"),
            (32, "background"),
            (40, "background"),
            (10000, "active"),
            (10010, "active"),
        ]:
            self.recorder.sample(at, {"photo": state})
        self.recorder.sample(10015, {})
        self.recorder.sample(10025, {"photo": "active"})
        self.recorder.sample(10030, {})
        self.assertEqual(
            self.db.execute("SELECT mode,start,stop FROM spans ORDER BY id").fetchall(),
            [
                ("active", 10, 30),
                ("idle", 30, 32),
                ("background", 32, 40),
                ("active", 10000, 10015),
                ("active", 10025, 10030),
            ],
        )
        self.assertEqual((self.root / "state").stat().st_mode & 0o777, 0o700)

    def test_midnight_and_reporting_window(self):
        now = tracker.day_start(date.today())
        self.assertEqual([amount for _, amount in tracker.split_days(now - 10, now + 15)], [10, 15])
        self.recorder.sample(now - 10, {"demo": "active"})
        self.recorder.sample(now + 15, {})
        rows = tracker.summary(self.db, REPO, now, now + 12)["apps"]
        self.assertEqual(rows[0]["active"], 12)
        self.assertEqual(rows[0]["days"], 1)

    def test_install_age_protected_packages_and_observed_days(self):
        start = tracker.day_start(date.today() - timedelta(days=16))
        old = {("package", app): "gui" for app in ("old-app", "brief-app", "headless", "ghostty")}
        drift.journal(self.db, old, start)
        now = tracker.day_start(date.today())
        drift.journal(self.db, old | {("package", "new-app"): "gui"}, now - 5)
        for offset in range(1, 16):
            t = tracker.day_start(date.today() - timedelta(days=offset))
            self.db.execute("INSERT INTO spans VALUES(NULL,'@desktop','active',?,?)", (t, t + 2400))
        self.db.execute("INSERT INTO spans VALUES(NULL,'headless','background',?,?)", (start, now))
        self.db.execute("INSERT INTO spans VALUES(NULL,'brief-app','active',?,?)", (start, start + 300))
        rows = {r["app"]: r for r in tracker.summary(self.db, REPO, start, now)["apps"]}
        self.assertEqual(rows["old-app"]["suggestion"], "consider later")
        self.assertEqual(rows["brief-app"]["usage"], "rare")
        self.assertEqual(rows["new-app"]["usage"], "learning")
        self.assertEqual(rows["headless"]["suggestion"], "check service")
        self.assertNotIn("ghostty", rows)
        self.assertEqual(tracker.suggest(800, 5, 5, 0), "frequent")
        self.assertEqual(tracker.suggest(120, 1, 13, 0), "learning")
        self.assertEqual(tracker.suggest(1800, 2, 14, 0), "occasional")

    def test_changes_are_incremental_and_have_no_contents(self):
        base = {("config", "demo"): "old", ("package", "image"): "gui"}
        for at in (1, 2):
            drift.journal(self.db, base, at)
        self.assertFalse(tracker.history(self.db, 0))
        drift.journal(
            self.db, {("config", "demo"): "sensitive", ("candidate", "new.desktop"): "metadata"}, 3
        )
        changes = tracker.history(self.db, 0)
        self.assertEqual({r["action"] for r in changes}, {"added", "removed", "changed"})
        self.assertNotIn("sensitive", json.dumps(changes))
        self.assertFalse(tracker.history(self.db, 4))

    def test_chart_escapes_private_notes(self):
        self.db.execute("INSERT INTO notes VALUES('demo','</script><img src=x>')")
        self.recorder.sample(10, {"demo": "active"})
        self.recorder.sample(15, {})
        report = tracker.summary(self.db, REPO, 10, 15)
        dest = dashboard.publish(report, self.root)
        self.assertEqual(dest.stat().st_mode & 0o777, 0o600)
        self.assertNotIn("<img src=x>", dest.read_text())
        self.assertIn("&lt;img", dest.read_text())

    def test_capture_boundary(self):
        repo = self.root / "review"
        live = self.root / "live"
        repo.mkdir()
        live.mkdir()

        def git(*args):
            subprocess.run(["git", "-C", repo, *args], check=True)

        git("init", "-q")
        (repo / "components.conf").write_text("example|example|demo.conf\n")
        path = repo / "demo.conf"
        path.write_text("old\n")
        git("add", "components.conf", "demo.conf")
        git("-c", "user.name=Test", "-c", "user.email=test@example.invalid", "commit", "-qm", "base")
        source = live / path.name
        source.symlink_to(repo / "components.conf")
        with patch.object(drift, "CONFIG", live):
            for invalid in ("demo.conf", "../demo.conf", "untracked.conf", "components.conf"):
                with self.assertRaises(ValueError):
                    drift.capture(repo, invalid)
            source.unlink()
            for text in ('{"token":"private"}', "api_key=private", str(Path.home() / "local")):
                source.write_text(text)
                with self.assertRaises(ValueError):
                    drift.capture(repo, "demo.conf")
            source.write_text("new\n")
            self.assertEqual(drift.compare(repo), {"demo.conf": "differs"})
            drift.acknowledge(self.db, repo, ["demo.conf"])
            self.assertFalse(drift.compare(repo, self.db))
            path.write_text("changed in repo\n")
            self.assertTrue(drift.compare(repo, self.db))
            path.write_text("old\n")
            source.write_text("changed locally\n")
            self.assertTrue(drift.compare(repo, self.db))
            source.write_text("new\n")
            drift.capture(repo, "demo.conf")
            self.assertEqual(path.read_text(), "new\n")
            self.assertFalse(drift.compare(repo))
            source.write_text("again\n")
            with self.assertRaises(ValueError):
                drift.capture(repo, "demo.conf")
            self.assertEqual(path.read_text(), "new\n")
            self.assertEqual(drift.git(repo, "diff", "--cached", "--name-only"), "")


if __name__ == "__main__":
    unittest.main()
