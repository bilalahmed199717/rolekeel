"""A data folder that refuses writing, stale temporary files, backup and folder dialogs, the task definition, pypdf noise."""
import contextlib
import io
import logging
import os
import subprocess
import sys
import threading
import time
import types
import unittest
from pathlib import Path
from unittest import mock
from xml.etree import ElementTree

from helpers import WorkspaceCase

from rolekeel import datafolder, desktop, documents, sandbox, schedule, storage, storage_routes
from rolekeel.schema import WorkspaceError


class Unwritable(WorkspaceCase):
    def test_a_folder_that_refuses_gives_up_quickly_with_a_clear_message(self):
        target = self.ws.root / "notes.txt"
        with mock.patch.object(storage.os, "open", side_effect=PermissionError(13, "Permission denied")) as opened, \
                mock.patch.object(storage.time, "sleep") as slept:
            with self.assertRaises(storage.NotWritable) as caught:
                storage.write_text(target, "x")
        self.assertEqual(opened.call_count, storage.TRIES)
        self.assertEqual(slept.call_count, storage.TRIES - 1)
        text = str(caught.exception)
        self.assertIn(f"Rolekeel cannot write to the data folder {self.ws.root}: Permission denied.", text)
        self.assertIn("Choose another folder or fix its permissions", text)

    def test_the_command_line_shows_it_as_an_error_not_a_traceback(self):
        from rolekeel import cli
        err = io.StringIO()
        with mock.patch.object(storage, "write_text", side_effect=storage.not_writable(self.ws.root, PermissionError(13, "Permission denied"))), \
                contextlib.redirect_stderr(err):
            code = cli.main(["--workspace", str(self.ws.root), "daily", "--offline", "--save"])
        self.assertEqual(code, 2)
        self.assertIn("cannot write to the data folder", err.getvalue())

    def test_the_lock_file_and_appending_say_the_same(self):
        with mock.patch("builtins.open", side_effect=PermissionError(13, "Permission denied")):
            with self.assertRaises(storage.NotWritable):
                with storage.locked(self.ws.root / "x.json"):
                    pass
            with self.assertRaises(storage.NotWritable):
                storage.append_jsonl(self.ws.root / "x.jsonl", {"a": 1})

    @unittest.skipUnless(os.name == "nt" and os.environ.get("ROLEKEEL_ACL_TEST") == "1", "changes permissions of a scratch folder")
    def test_a_real_deny_acl_does_not_hang(self):
        folder = self.tmp / "denied"
        folder.mkdir()
        user = os.environ["USERNAME"]
        subprocess.run(["icacls", str(folder), "/deny", f"{user}:(OI)(CI)(WD)"], check=True, capture_output=True)
        self.addCleanup(subprocess.run, ["icacls", str(folder), "/remove:d", user], capture_output=True)
        started = time.monotonic()
        with self.assertRaises(storage.NotWritable):
            storage.write_text(folder / "a.txt", "x")
        self.assertLess(time.monotonic() - started, 5)

    def test_closing_does_not_wait_for_ever_for_a_stuck_write(self):
        app = types.SimpleNamespace(writing=threading.Lock(), shutdown=mock.Mock(), server_close=mock.Mock())
        app.writing.acquire()  # a write that never finishes
        started = time.monotonic()
        with mock.patch.object(desktop, "log") as note:
            desktop.close(app, wait=0.2)
        self.assertLess(time.monotonic() - started, 3)
        app.shutdown.assert_called_once()
        app.server_close.assert_called_once()
        self.assertIn("did not finish", note.call_args[0][0])

    def test_closing_releases_a_lock_it_took(self):
        app = types.SimpleNamespace(writing=threading.Lock(), shutdown=mock.Mock(), server_close=mock.Mock())
        desktop.close(app, wait=0.2)
        self.assertFalse(app.writing.locked())

    def test_a_second_start_beside_a_stuck_first_one_says_so(self):
        told = []
        with mock.patch.object(desktop, "log") as note, mock.patch("rolekeel.window._tell", told.append):
            desktop.tell_second_start("its window is not responding")
        self.assertIn("already running", told[0])
        self.assertIn("not responding", told[0])
        self.assertIn("second start", note.call_args[0][0])


class StaleTemporaryFiles(WorkspaceCase):
    def _old(self, path, seconds=3600):
        path.write_text("x", encoding="utf-8")
        past = time.time() - seconds
        os.utime(path, (past, past))

    def test_only_our_old_temporary_files_are_deleted(self):
        stale = self.ws.root / "profile.toml.a1b2c3d4.tmp"
        nested = self.ws.root / "last-good"
        nested.mkdir(exist_ok=True)
        deep = nested / "tracker.json.x_y_z012.tmp"
        fresh = self.ws.root / "facts.toml.zzzzzzzz.tmp"
        theirs = self.ws.root / "notes.tmp"
        self._old(stale)
        self._old(deep)
        self._old(theirs)
        fresh.write_text("x", encoding="utf-8")
        self.assertEqual(storage.clean_stale_temporary(self.ws.root), 2)
        self.assertEqual([stale.exists(), deep.exists(), fresh.exists(), theirs.exists()], [False, False, True, True])

    def test_a_left_over_file_is_not_counted_or_copied(self):
        (self.ws.root / "profile.toml.a1b2c3d4.tmp").write_text("x", encoding="utf-8")
        names = [name for _, name in datafolder._files(self.ws.root)]
        self.assertFalse([n for n in names if n.endswith(".tmp")])
        self.assertEqual(storage_routes.state(types.SimpleNamespace(workspace=self.ws, pick=None, picked={}))["files"],
                         len(names))
        target = self.tmp / "moved"
        datafolder.switch(self.ws, str(target))
        self.assertFalse(list(target.rglob("*.tmp")))

    def test_our_own_temporary_names_match_the_pattern(self):
        fd, path = storage._temp_file(self.tmp, "profile.toml.")
        os.close(fd)
        self.assertTrue(storage.is_temporary(Path(path).name))
        os.unlink(path)


class BackupFile(WorkspaceCase):
    def _server(self, path):
        return types.SimpleNamespace(workspace=self.ws, pick=lambda kind, name: str(path), picked={})

    def test_a_pdf_is_refused_as_a_backup_at_once(self):
        pdf = self.tmp / "cv.pdf"
        pdf.write_bytes(b"%PDF-1.4\n%fictional\n")
        server = self._server(pdf)
        with self.assertRaisesRegex(WorkspaceError, "not a Rolekeel backup"):
            storage_routes.choose(server, {"purpose": "restore-file"})
        self.assertNotIn("restore-file", server.picked)

    def test_a_real_backup_is_accepted(self):
        saved = datafolder.backup(self.ws, str(self.tmp / "backups"))
        server = self._server(saved)
        self.assertEqual(storage_routes.choose(server, {"purpose": "restore-file"})["chosen"], str(saved))


class FolderDialog(unittest.TestCase):
    def test_a_path_that_is_too_long_is_reported(self):
        with self.assertRaisesRegex(WorkspaceError, "too long for Windows"):
            desktop._answer(lambda: "C:\\" + "a" * 300)

    def test_a_dialog_that_failed_is_not_taken_for_a_cancel(self):
        def failing():
            logging.getLogger("pywebview").error("Error invoking dialog")
            return None
        with self.assertRaisesRegex(WorkspaceError, "too long for Windows"):
            desktop._answer(failing)

    def test_a_real_cancel_is_quiet(self):
        self.assertEqual(desktop._answer(lambda: None), "")
        self.assertEqual(desktop._answer(lambda: ("C:\\Fictional",)), "C:\\Fictional")


class TaskDefinition(WorkspaceCase):
    NS = "{http://schemas.microsoft.com/windows/2004/02/mit/task}"

    def _xml(self, at="08:17"):
        with mock.patch.object(schedule, "command", return_value=["C:\\Program Files\\Rolekeel\\Rolekeel.exe",
                                                                  "--workspace", "C:\\Data & Ü\\my data", "daily", "--save"]):
            return schedule.task_xml(self.ws, at)

    def test_battery_and_catch_up_switches_and_a_per_user_task(self):
        root = ElementTree.fromstring(self._xml().replace('encoding="UTF-16"', 'encoding="UTF-8"'))
        def find(path):
            return root.find("/".join(self.NS + part for part in path.split("/")))

        self.assertEqual(find("Settings/StartWhenAvailable").text, "true")
        self.assertEqual(find("Settings/DisallowStartIfOnBatteries").text, "false")
        self.assertEqual(find("Settings/StopIfGoingOnBatteries").text, "false")
        self.assertEqual(find("Principals/Principal/RunLevel").text, "LeastPrivilege")
        self.assertEqual(find("Principals/Principal/LogonType").text, "InteractiveToken")
        self.assertTrue(find("Triggers/CalendarTrigger/StartBoundary").text.endswith("T08:17:00"))
        self.assertEqual(find("Actions/Exec/Command").text, "C:\\Program Files\\Rolekeel\\Rolekeel.exe")
        self.assertIn("C:\\Data & Ü\\my data", find("Actions/Exec/Arguments").text)
        self.assertNotIn("Password", self._xml())

    def test_a_bad_time_is_refused(self):
        with self.assertRaises(WorkspaceError):
            schedule.task_xml(self.ws, "25:00")

    @unittest.skipUnless(os.name == "nt", "Task Scheduler is Windows only")
    def test_install_hands_the_definition_over_and_removes_the_file(self):
        seen = {}

        def run(arguments, **_):
            seen["arguments"] = arguments
            path = Path(arguments[arguments.index("/XML") + 1])
            seen["path"], seen["text"] = path, path.read_text(encoding="utf-16")
            return types.SimpleNamespace(returncode=0, stdout="", stderr="")

        with mock.patch.object(schedule, "installed_package", return_value=True):
            schedule.install(self.ws, "08:15", run=run)
        self.assertEqual(seen["arguments"][:5], ["schtasks", "/Create", "/F", "/TN", schedule.task_name(self.ws)])
        self.assertIn("<StartWhenAvailable>true</StartWhenAvailable>", seen["text"])
        self.assertFalse(seen["path"].exists())

    @unittest.skipUnless(os.name == "nt", "Task Scheduler is Windows only")
    def test_the_sandbox_still_refuses_the_real_scheduler(self):
        self.assertTrue(sandbox.active())
        with mock.patch.object(schedule, "installed_package", return_value=True), \
                mock.patch.object(subprocess, "run") as real:
            with self.assertRaisesRegex(WorkspaceError, "sandbox"):
                schedule.install(self.ws, "08:15")
        real.assert_not_called()


class PdfNoise(unittest.TestCase):
    def test_pypdf_lines_do_not_reach_standard_error(self):
        class Reader:
            def __init__(self, path):
                logging.getLogger("pypdf").warning("EOF marker not found")
                print("invalid pdf header", file=sys.stderr)
                raise ValueError("damaged")

        fake = types.ModuleType("pypdf")
        fake.PdfReader = Reader
        fake.errors = types.SimpleNamespace(DependencyError=type("DependencyError", (Exception,), {}))
        err = io.StringIO()
        with mock.patch.dict(sys.modules, {"pypdf": fake}), contextlib.redirect_stderr(err):
            with self.assertRaises(documents.Unreadable):
                documents._pdf(Path("fictional.pdf"))
        self.assertEqual(err.getvalue(), "")
        self.assertFalse(logging.getLogger("pypdf").disabled)


if __name__ == "__main__":
    unittest.main()
