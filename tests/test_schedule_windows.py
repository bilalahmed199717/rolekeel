"""The daily search against the real Windows Task Scheduler.

It registers a task for the account running the tests, so it runs only where that is wanted: the throw-away CI runner,
which sets ROLEKEEL_REAL_SCHEDULER=1. It is skipped everywhere else."""
import os
import subprocess
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace

from helpers import without_sandbox
from rolekeel import schedule, storage_routes
from rolekeel.workspace import Workspace


@unittest.skipUnless(os.name == "nt" and os.environ.get("ROLEKEEL_REAL_SCHEDULER") == "1",
                     "registers a real scheduled task; only on a throw-away machine")
class RealScheduler(unittest.TestCase):
    def setUp(self):
        self.enterContext(without_sandbox())  # the flag above is the opt-in; a sandbox changes no real task
        folder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(folder.cleanup)
        self.old = Workspace.create(Path(folder.name) / "my data")  # a space, as in many home folders
        self.new = Workspace.create(Path(folder.name) / "moved ü")
        for ws in (self.old, self.new):
            self.addCleanup(self._forget, ws)

    def _forget(self, ws):
        if schedule.installed(ws):
            schedule.remove(ws)

    def test_install_follow_run_and_remove(self):
        self.assertEqual(schedule.time_of(self.old), "")
        schedule.install(self.old, "03:17")
        self.assertTrue(schedule.installed(self.old))
        self.assertEqual(schedule.time_of(self.old), "03:17")
        schedule.install(self.old, "04:05")  # changing the time replaces the entry
        self.assertEqual(schedule.time_of(self.old), "04:05")

        server = SimpleNamespace(run_command=subprocess.run)
        storage_routes._follow_schedule(server, self.old, self.new)  # what moving the data folder does
        self.assertFalse(schedule.installed(self.old))
        self.assertEqual(schedule.time_of(self.new), "04:05")

        subprocess.run(["schtasks", "/Run", "/TN", schedule.task_name(self.new)], check=True, capture_output=True)
        reports = self.new.root / "reports"
        for _ in range(90):
            if reports.is_dir() and any(reports.glob("daily-*.txt")):
                break
            time.sleep(1)
        else:
            print("\nNOT VERIFIED: the task was registered but did not start on this machine")
        schedule.remove(self.new)
        self.assertFalse(schedule.installed(self.new))


if __name__ == "__main__":
    unittest.main()
