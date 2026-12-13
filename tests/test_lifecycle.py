"""Nothing of a test or a tester is left running; nothing opens on your screen in test mode; short memory gets a plain
message and never a damaged file."""
import json
import os
import subprocess
import sys
import threading
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

import helpers
from helpers import REPO, ROOT, WorkspaceCase, spawn, start_server

from rolekeel import lifecycle, sandbox, server, storage, window
from rolekeel.workspace import Workspace

SLEEP = [sys.executable, "-c", "import time; time.sleep(300)"]


def app_environment(ws_root, **more):
    env = dict(os.environ)
    env.update(ROLEKEEL_SANDBOX=str(ROOT), ROLEKEEL_CONFIG_DIR=str(ROOT / "config"), ROLEKEEL_HOME=str(ws_root),
               PYTHONPATH=str(REPO / "src"), PYTHONUNBUFFERED="1", **more)
    env.pop("ROLEKEEL_ALLOW_BROWSER", None)
    return env


def alive(pid):
    return lifecycle.Parent(pid).alive()


class WatchingTheParent(WorkspaceCase):
    def test_a_process_that_ended_is_not_alive_and_a_running_one_is(self):
        process = spawn(self, SLEEP)
        self.assertTrue(alive(process.pid))
        process.kill()
        process.wait(10)
        self.assertFalse(alive(process.pid))

    def test_the_app_ends_within_seconds_after_the_process_that_started_it(self):
        launcher = spawn(self, SLEEP)
        app = spawn(self, [sys.executable, "-m", "rolekeel", "app", "--no-window", "--port", "0",
                           "--exit-with-parent", str(launcher.pid)],
                    env=app_environment(self.ws.root), stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        self.assertIn("running", app.stdout.readline())
        self.assertIsNone(app.poll())
        launcher.kill()
        launcher.wait(10)  # collect it: outside Windows an uncollected process still counts as there
        gone = time.monotonic()
        app.wait(15)
        self.assertLess(time.monotonic() - gone, 6)

    def test_a_parent_that_is_already_gone_ends_the_app_at_once(self):
        launcher = spawn(self, SLEEP)
        launcher.kill()
        launcher.wait(10)
        app = spawn(self, [sys.executable, "-m", "rolekeel", "app", "--no-window", "--port", "0",
                           "--exit-with-parent", str(launcher.pid)],
                    env=app_environment(self.ws.root), stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        app.wait(90)  # start-up included, which is slow on hosted macOS runners

    def test_without_a_sandbox_or_the_flag_nothing_is_watched(self):
        with helpers.without_sandbox():
            self.assertIsNone(lifecycle.parent_to_watch())
            self.assertIsNone(lifecycle.idle_minutes())
            self.assertIsNone(lifecycle.watched_start(object(), lambda: None))

    def test_in_test_mode_the_starter_is_followed_and_the_idle_limit_can_be_set(self):
        self.assertEqual(lifecycle.parent_to_watch(), os.getppid())
        self.assertEqual(lifecycle.idle_minutes(), 30)
        with mock.patch.dict(os.environ, {lifecycle.IDLE_VARIABLE: "2"}):
            self.assertEqual(lifecycle.idle_minutes(), 2)

    def test_a_server_nobody_calls_ends_after_the_idle_limit(self):
        stopped = threading.Event()
        fake = mock.Mock(last_seen=time.monotonic() - 600)
        fake.job.snapshot.return_value = {"running": False}
        thread = lifecycle.guard(fake, stopped.set, idle=1, interval=0.05, hard_exit=False)
        self.assertTrue(stopped.wait(5))
        thread.join(5)

    def test_a_running_search_is_not_cut_off_by_the_idle_limit(self):
        stopped = threading.Event()
        fake = mock.Mock(last_seen=time.monotonic() - 600)
        fake.job.snapshot.return_value = {"running": True}
        thread = lifecycle.guard(fake, stopped.set, idle=1, interval=0.05, hard_exit=False)
        self.assertFalse(stopped.wait(0.5))
        fake.job.snapshot.return_value = {"running": False}  # the search is over: now it may close
        self.assertTrue(stopped.wait(5))
        thread.join(5)
        fake.job.snapshot.return_value = {"running": False}


class NothingOpensOnTheScreenInTestMode(WorkspaceCase):
    def test_no_browser_folder_or_box_opens_in_test_mode(self):
        with mock.patch("webbrowser.open") as browser, mock.patch("subprocess.Popen") as popen, \
                mock.patch.object(window, "app_browser", return_value="x"), mock.patch("os.startfile", create=True) as folder:
            window.open_window("http://127.0.0.1:1/#x")
            window.open_folder(self.ws.root)
            self.assertFalse(window.confirm("Approve?") if window.confirm else False)
            window._tell("a message")
        browser.assert_not_called()
        popen.assert_not_called()
        folder.assert_not_called()

    def test_with_the_allowance_the_browser_start_works_as_before(self):
        with mock.patch.dict(os.environ, {lifecycle.ALLOW_VARIABLE: "1"}), mock.patch.object(window, "app_browser", return_value=None), \
                mock.patch("webbrowser.open") as browser:
            window.open_window("http://127.0.0.1:1/#x")
        browser.assert_called_once()

    def test_a_person_without_a_sandbox_still_gets_the_fallback_window(self):
        with helpers.without_sandbox(), mock.patch.object(window, "app_browser", return_value=None), \
                mock.patch("webbrowser.open") as browser:
            window.open_window("http://127.0.0.1:1/#x")
        browser.assert_called_once()

    def test_the_dialogs_of_the_start_answer_as_if_cancelled(self):
        from rolekeel import desktop
        self.assertEqual(desktop._ask_recovery(self.tmp), "")
        self.assertFalse(desktop._ask_upgrade("x"))
        self.assertEqual(desktop._choose_folder("x"), "")
        pick = desktop._picker(mock.Mock(), mock.Mock())
        self.assertEqual(pick("folder", "x"), "")


class ShortOfMemory(WorkspaceCase):
    def setUp(self):
        super().setUp()
        patch = mock.patch.object(lifecycle, "trim_caches")  # emptying every cache here would hide or expose other tests' state
        self.trimmed = patch.start()
        self.addCleanup(patch.stop)
        self.app = start_server(self, self.ws, token="t")

    def get(self, path):
        import http.client
        connection = http.client.HTTPConnection("127.0.0.1", self.app.server_address[1], timeout=20)
        self.addCleanup(connection.close)
        connection.request("GET", path, headers={"X-Rolekeel-Token": "t"})
        response = connection.getresponse()
        return response.status, json.loads(response.read())

    def test_a_memory_error_is_a_plain_message_and_the_server_keeps_going(self):
        with mock.patch.dict(server.GET, {"/api/ping": mock.Mock(side_effect=MemoryError)}):
            status, body = self.get("/api/ping")
        self.assertEqual(status, 503)
        self.assertEqual(body["error"], lifecycle.NOT_ENOUGH_MEMORY)
        self.assertNotIn("Traceback", json.dumps(body))
        self.assertEqual(self.get("/api/overview")[0], 200)
        self.trimmed.assert_called()

    def test_windows_out_of_memory_codes_count_as_memory_errors(self):
        error = OSError(0, "x")
        error.winerror = 8
        self.assertTrue(lifecycle.is_memory_error(error))
        self.assertFalse(lifecycle.is_memory_error(OSError(5, "denied")))

    def test_a_memory_error_between_writing_and_renaming_leaves_the_old_file_whole(self):
        from rolekeel import approvals, tracker
        for name, write in (("records", lambda: storage.write_json(self.ws.tracker_path, {"records": []})),
                            ("facts", lambda: storage.write_text(self.ws.facts_path, "x = 1\n")),
                            ("profile", lambda: storage.write_text(self.ws.profile_path, "name = 'x'\n"))):
            with self.subTest(name):
                target = {"records": self.ws.tracker_path, "facts": self.ws.facts_path, "profile": self.ws.profile_path}[name]
                before = target.read_bytes() if target.exists() else None
                with mock.patch("os.replace", side_effect=MemoryError), self.assertRaises(MemoryError):
                    write()
                self.assertEqual(target.read_bytes() if target.exists() else None, before)
                self.assertEqual([p for p in self.ws.root.rglob("*.tmp")], [])

    def test_a_memory_error_while_appending_an_approval_adds_no_half_line(self):
        path = self.ws.approvals_path
        before = path.read_bytes() if path.exists() else b""
        with mock.patch("json.dumps", side_effect=MemoryError), self.assertRaises(MemoryError):
            storage.append_jsonl(path, {"kind": "x"})
        self.assertEqual(path.read_bytes() if path.exists() else b"", before)

    def test_a_memory_error_during_a_backup_or_restore_leaves_no_half_file(self):
        from rolekeel import datafolder, storage_routes
        folder = self.tmp / "backups"
        folder.mkdir()
        self.app.picked["backup"] = folder
        real_write = __import__("zipfile").ZipFile.write

        def fail_after_first(archive, *args, **kwargs):
            real_write(archive, *args, **kwargs)
            raise MemoryError

        with mock.patch("zipfile.ZipFile.write", fail_after_first), self.assertRaises(MemoryError):
            storage_routes.backup(self.app, {})
        self.assertEqual(list(folder.glob("*.zip")), [])
        self.app.picked["backup"] = folder
        good = datafolder.backup(self.ws, folder)
        before = {p.name: p.read_bytes() for p in self.ws.root.rglob("*") if p.is_file()}
        self.app.picked.update({"restore-file": good, "restore-folder": self.tmp / "restored"})
        real_open = datafolder.zipfile.ZipFile.open

        def fail_on_open(archive, *args, **kwargs):
            raise MemoryError

        with mock.patch.object(datafolder.zipfile.ZipFile, "open", fail_on_open), \
                mock.patch.object(storage_routes, "_confirm"), mock.patch.object(storage_routes, "_idle"), \
                self.assertRaises(MemoryError):
            storage_routes.restore(self.app, {})
        self.assertFalse((self.tmp / "restored").exists())
        self.assertEqual({p.name: p.read_bytes() for p in self.ws.root.rglob("*") if p.is_file()}, before)

    def test_the_cli_says_it_plainly(self):
        from rolekeel import cli
        import contextlib
        import io
        err = io.StringIO()
        with mock.patch.object(cli, "command_list", side_effect=MemoryError), contextlib.redirect_stderr(err), \
                mock.patch.object(cli, "parser") as parser:
            parser.return_value.parse_args.return_value = mock.Mock(function=mock.Mock(side_effect=MemoryError), workspace=None, upgrade_data=False)
            self.assertEqual(cli.main([]), 2)
        self.assertIn(lifecycle.NOT_ENOUGH_MEMORY, err.getvalue())

    def test_the_reading_waits_visibly_and_then_goes_on(self):
        from rolekeel import reading, screening
        reader = reading.Reader(self.ws, threshold=0)
        calls = []

        def assess(*args, **kwargs):
            calls.append(1)
            if len(calls) == 1:
                raise MemoryError
            return {}

        with mock.patch.object(screening, "assess", assess), mock.patch.object(time, "sleep", lambda s: None):
            reader.total = 1
            reader.running = True
            reader._read("data-analyst-lumen", {}, [], threading.Event())
        self.assertEqual(len(calls), 2)
        self.assertEqual(reader.chunk, 1)
        reader.short_of_memory = True
        self.assertIn("not enough free memory", reader.progress()["line"])

    def test_a_low_start_is_said_once_and_runs_reduced(self):
        notices = []
        from rolekeel import upgrade
        low = {"free_mb": 150, "commit_free_mb": 500, "limit_free_mb": None}
        before = list(upgrade.NOTICES)
        self.addCleanup(lambda: (setattr(lifecycle, "reduced", False), setattr(lifecycle, "low_memory_notice", ""),
                                 upgrade.NOTICES.__setitem__(slice(None), before)))
        with mock.patch.object(lifecycle, "memory", return_value=low):
            first = lifecycle.check_memory(notices.append)
            second = lifecycle.check_memory(notices.append)
        self.assertTrue(lifecycle.reduced)
        self.assertEqual(first, second)
        self.assertEqual(len(notices), 1)
        self.assertEqual(upgrade.NOTICES.count(first), 1)
        self.assertIn("150 MB", first)


class TheWindowNeedsMemory(WorkspaceCase):
    def start(self, room):
        import types
        from rolekeel import desktop, upgrade
        before = list(upgrade.NOTICES)
        self.addCleanup(lambda: upgrade.NOTICES.__setitem__(slice(None), before))
        shown = []
        with mock.patch.dict(sys.modules, {"webview": types.SimpleNamespace()}), \
                mock.patch.object(desktop, "webview2_version", return_value="1"), \
                mock.patch.object(desktop, "already_running", return_value=False), \
                mock.patch.object(desktop, "_open_workspace", return_value=self.ws), \
                mock.patch.object(desktop, "show", side_effect=lambda *a, **k: shown.append("window")), \
                mock.patch.object(desktop, "show_in_browser", side_effect=lambda *a, **k: shown.append("browser")), \
                mock.patch.object(lifecycle, "room_mb", return_value=room), \
                mock.patch.object(lifecycle, "check_memory", return_value=""):
            self.assertEqual(desktop.main([]), 0)
        return shown, [n for n in upgrade.NOTICES if n not in before]

    def test_with_little_free_memory_the_engine_is_not_started_and_the_person_is_told(self):
        shown, notices = self.start(120)
        self.assertEqual(shown, ["browser"])
        self.assertIn("120 MB", notices[0])
        self.assertIn("your data was not touched", notices[0].lower())

    def test_with_enough_memory_the_window_opens_as_before(self):
        self.assertEqual(self.start(2000)[0], ["window"])
        self.assertEqual(self.start(None)[0], ["window"])


@unittest.skipUnless(os.name == "nt", "Windows paths")
class TestModeFailsClosed(unittest.TestCase):
    """A fictional home stands in for the real one; nothing real is named or opened."""

    def setUp(self):
        self.base = Path(tempfile.mkdtemp(prefix="fail-closed-", dir=os.path.realpath(ROOT)))  # unique on any clock
        self.home = self.base / "fakehome"
        (self.home / ".rolekeel").mkdir(parents=True)
        self.box = self.base / "sandbox"
        self.box.mkdir()
        self.env = mock.patch.dict(os.environ, {"USERPROFILE": str(self.home), "HOME": str(self.home),
                                                "ROLEKEEL_SANDBOX": str(self.box),
                                                "ROLEKEEL_CONFIG_DIR": str(self.box / "config")})
        self.env.start()
        self.addCleanup(self.env.stop)
        os.environ.pop("ROLEKEEL_HOME", None)

    def refused(self, home):
        with mock.patch.dict(os.environ, {"ROLEKEEL_HOME": str(home)}):
            with self.assertRaises(sandbox.SandboxError):
                sandbox.verify_locations()
        sandbox.refused.clear()

    def test_the_default_places_are_inside_the_sandbox_and_start(self):
        sandbox.verify_locations()

    def test_the_fake_real_data_folder_is_refused_by_name_case_and_short_name(self):
        real = self.home / ".rolekeel"
        self.refused(real)
        self.refused(str(real).upper())
        self.refused(str(real).lower())
        import ctypes
        buffer = ctypes.create_unicode_buffer(500)
        if ctypes.windll.kernel32.GetShortPathNameW(str(self.home), buffer, 500) and buffer.value:
            self.refused(Path(buffer.value) / ".rolekeel")

    def test_a_junction_into_it_is_refused(self):
        link = self.box / "link"
        made = subprocess.run(["cmd", "/c", "mklink", "/J", str(link), str(self.home / ".rolekeel")], capture_output=True)
        if made.returncode:
            self.skipTest("a junction could not be made here")
        self.refused(link)
        self.refused(link / "workspace")

    def test_a_substituted_drive_onto_the_fake_home_is_refused(self):
        letter = next((c for c in "ZYXWVUTSRQ" if not os.path.exists(f"{c}:\\")), None)
        if not letter or subprocess.run(["subst", f"{letter}:", str(self.home)], capture_output=True).returncode:
            self.skipTest("a drive could not be substituted here")
        self.addCleanup(subprocess.run, ["subst", f"{letter}:", "/D"], capture_output=True)
        self.refused(Path(f"{letter}:\\.rolekeel"))
        self.assertEqual(os.path.normcase(sandbox.final(f"{letter}:\\.rolekeel")), os.path.normcase(self.home / ".rolekeel"))
        # a sandbox named through the drive is the same sandbox as the real folder behind it
        self.assertEqual(os.path.normcase(sandbox.final(f"{letter}:\\")), os.path.normcase(self.home))

    def test_a_sandbox_that_is_the_home_or_holds_it_is_refused(self):
        for given in (self.home, self.base):
            with mock.patch.dict(os.environ, {"ROLEKEEL_SANDBOX": str(given)}):
                with self.assertRaises(sandbox.SandboxError):
                    sandbox.root()
            sandbox.refused.clear()

    def test_the_start_is_refused_with_one_line_and_a_nonzero_code_and_nothing_is_made(self):
        from rolekeel import cli
        import contextlib
        import io
        shown = io.StringIO()
        with mock.patch.dict(os.environ, {"ROLEKEEL_HOME": str(self.home / ".rolekeel")}), contextlib.redirect_stderr(shown):
            self.assertEqual(cli.main(["app", "--no-window", "--port", "0"]), 2)
        sandbox.refused.clear()
        self.assertEqual(len(shown.getvalue().strip().splitlines()), 1)
        self.assertEqual(sorted(p.name for p in (self.home / ".rolekeel").iterdir()), [])

    def test_the_older_data_check_is_skipped_outside_the_sandbox(self):
        from rolekeel import desktop, upgrade
        with mock.patch("rolekeel.workspace.default_path", return_value=self.home / ".rolekeel"), \
                mock.patch.object(upgrade, "state", side_effect=AssertionError("looked")):
            self.assertTrue(desktop._take_over(lambda t: True, lambda t: None))


if __name__ == "__main__":
    unittest.main()
