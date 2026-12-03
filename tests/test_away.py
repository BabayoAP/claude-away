import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import away  # noqa: E402


def run(*argv):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = away.main(list(argv))
    return code, out.getvalue()


class AwayTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.home = Path(self.tmp.name) / "home"
        self.proj = Path(self.tmp.name) / "proj"
        self.proj.mkdir()
        subprocess.run(["git", "init", "-q", str(self.proj)], check=True)
        subprocess.run(["git", "-C", str(self.proj), "-c", "user.name=t", "-c", "user.email=t@t",
                        "commit", "-q", "--allow-empty", "-m", "init"], check=True)
        os.environ["AWAY_HOME"] = str(self.home)
        os.environ["AWAY_DRY_RUN"] = "1"

    def tearDown(self):
        os.environ.pop("AWAY_HOME", None)
        os.environ.pop("AWAY_DRY_RUN", None)
        self.tmp.cleanup()

    def commit(self):
        subprocess.run(["git", "-C", str(self.proj), "-c", "user.name=t", "-c", "user.email=t@t",
                        "commit", "-q", "--allow-empty", "-m", "work"], check=True)

    def test_start_arms_deadman_and_logs(self):
        code, out = run("start", "--project", str(self.proj), "--hours", "2")
        self.assertEqual(code, 0)
        self.assertIn("shutdown", out.lower())
        st = away.load()
        self.assertEqual(st["hours"], 2.0)
        self.assertTrue(st["shutdown"])
        self.assertTrue((self.proj / ".away" / "run-log.md").exists())

    def test_no_shutdown_run_never_schedules(self):
        _, out = run("start", "--project", str(self.proj), "--no-shutdown")
        self.assertNotIn("/s", out)
        _, out = run("finish")
        self.assertIn("leaving the PC on", out)

    def test_stop_hook_blocks_while_active(self):
        run("start", "--project", str(self.proj))
        d = away.stop_decision(away.load(), {})
        self.assertEqual(d["decision"], "block")
        self.assertIn("DECISIONS_NEEDED.md", d["reason"])

    def test_stop_hook_allows_when_done_or_no_run(self):
        self.assertIsNone(away.stop_decision(None, {}))
        run("start", "--project", str(self.proj))
        run("finish", "--no-shutdown")
        self.assertIsNone(away.stop_decision(away.load(), {}))

    def test_stop_hook_allows_with_background_work(self):
        run("start", "--project", str(self.proj))
        self.assertIsNone(away.stop_decision(away.load(), {"background_tasks": [{"id": "1"}]}))

    def test_idle_escalates_to_wrap_up_then_lets_stop(self):
        run("start", "--project", str(self.proj))
        reasons = []
        for _ in range(away.LET_STOP_AFTER):
            d = away.stop_decision(away.load(), {})
            reasons.append(d["reason"] if d else None)
        self.assertIn("continue", reasons[0])
        self.assertIn("wrap-up now", reasons[away.WRAP_UP_AFTER - 1])
        self.assertIsNone(reasons[-1])

    def test_progress_resets_idle_count(self):
        run("start", "--project", str(self.proj))
        for _ in range(away.WRAP_UP_AFTER - 1):
            away.stop_decision(away.load(), {})
        self.commit()
        d = away.stop_decision(away.load(), {})
        self.assertNotIn("wrap-up now", d["reason"])
        self.assertEqual(away.load()["idle_stops"], 1)

    def test_stale_run_is_ignored(self):
        run("start", "--project", str(self.proj))
        st = away.load()
        st["started"] = "2020-01-01T00:00+00:00"
        away.save(st)
        self.assertIsNone(away.stop_decision(away.load(), {}))

    def test_audit_due_cycle(self):
        _, out = run("audit-due", "--project", str(self.proj))
        self.assertTrue(out.startswith("DUE"))
        run("audit-done", "--project", str(self.proj))
        _, out = run("audit-due", "--project", str(self.proj))
        self.assertTrue(out.startswith("NOT DUE"), out)
        for _ in range(3):
            self.commit()
        _, out = run("audit-due", "--project", str(self.proj), "--commits", "3")
        self.assertIn("3 commits", out)

    def test_audit_due_by_age(self):
        rec = self.proj / ".away" / "last-audit.json"
        rec.parent.mkdir()
        rec.write_text(json.dumps({"date": "2020-01-01T00:00+00:00", "commit": ""}))
        _, out = run("audit-due", "--project", str(self.proj))
        self.assertIn("days ago", out)
        self.assertTrue(out.startswith("DUE"))

    def test_cancel_marks_done(self):
        run("start", "--project", str(self.proj))
        run("cancel")
        self.assertTrue(away.load()["done"])

    def test_stop_hook_cli_reads_stdin(self):
        run("start", "--project", str(self.proj))
        env = dict(os.environ)
        r = subprocess.run([sys.executable, str(Path(away.__file__)), "stop-hook"], input="{}",
                           capture_output=True, text=True, env=env)
        self.assertEqual(json.loads(r.stdout)["decision"], "block")


if __name__ == "__main__":
    unittest.main()
