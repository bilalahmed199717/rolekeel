"""The test sandbox: outside it nothing is used, and nothing is used in its place."""
import contextlib
import io
import os
import subprocess
import sys
import unittest
from pathlib import Path
from unittest import mock

import helpers
from helpers import REPO, ROOT, WorkspaceCase
from test_app import Served

from rolekeel import cli, datafolder, desktop, history, mail, sandbox, schedule, settings, window
from rolekeel.schema import WorkspaceError
from rolekeel.workspace import Workspace, default_path


class Expected(WorkspaceCase):
    """Tests that provoke refusals on purpose say so."""

    def setUp(self):
        super().setUp()
        self.addCleanup(sandbox.refused.clear)
        self.box = self.tmp / "box"
        self.outside = self.tmp / "outside"
        self.outside.mkdir()

    def sandboxed(self, **more):
        env = {sandbox.VARIABLE: str(self.box), **more}
        patch = mock.patch.dict(os.environ, env)
        patch.start()
        self.addCleanup(patch.stop)
        for name in ("ROLEKEEL_CONFIG_DIR", "ROLEKEEL_HOME"):
            if name not in more:
                os.environ.pop(name, None)


class Paths(Expected):
    def test_what_is_not_named_stays_inside(self):
        self.sandboxed()
        self.assertEqual(settings.folder(), self.box / "config")
        self.assertEqual(default_path(), self.box / "workspace")

    def test_a_data_folder_outside_is_refused_however_it_is_named(self):
        self.sandboxed()
        for named in (str(self.outside), "~", "~/.rolekeel", str(self.box / ".." / "outside")):
            self.assertRaisesRegex(sandbox.SandboxError, "outside the test sandbox", default_path, named)
        with mock.patch.dict(os.environ, {"ROLEKEEL_HOME": str(self.outside)}):
            self.assertRaises(sandbox.SandboxError, Workspace.create)
        self.assertRaises(sandbox.SandboxError, Workspace, self.outside)
        self.assertEqual(list(self.outside.iterdir()), [])

    def test_a_stored_folder_outside_is_refused_not_replaced(self):
        self.sandboxed()
        settings.save(workspace=self.outside)
        self.assertRaises(sandbox.SandboxError, Workspace.open)
        self.assertRaises(sandbox.SandboxError, Workspace.create)
        self.assertFalse((self.box / "workspace").exists())

    def test_a_settings_folder_outside_is_refused_not_ignored(self):
        self.sandboxed(ROLEKEEL_CONFIG_DIR=str(self.outside))
        for action in (settings.folder, settings.load, default_path):
            self.assertRaises(sandbox.SandboxError, action)
        self.assertRaises(sandbox.SandboxError, settings.save, workspace=self.box)
        self.assertEqual(list(self.outside.iterdir()), [])

    def test_a_sandbox_that_holds_your_own_folders_is_not_one(self):
        for wrong in ("", "relative", str(Path.home()), Path.home().anchor, str(Path.home() / ".rolekeel" / "x")):
            with mock.patch.dict(os.environ, {sandbox.VARIABLE: wrong}):
                self.assertRaises(sandbox.SandboxError, sandbox.root)

    def test_backup_restore_move_export_and_copies_stay_inside(self):
        self.sandboxed()
        ws = Workspace.create(self.box / "ws", demo=True)
        for action in (lambda: datafolder.backup(ws, self.outside), lambda: datafolder.switch(ws, str(self.outside)),
                       lambda: datafolder.start_at(str(self.outside)),
                       lambda: datafolder.export_history(ws, self.outside),
                       lambda: datafolder.restore(self.outside / "b.zip", self.box / "new"),
                       lambda: datafolder.copy_out(ws, self.CHOSEN, "cv.md", self.outside / "cv.md")):
            self.assertRaises(sandbox.SandboxError, action)
        archive = datafolder.backup(ws, self.box / "backups")
        self.assertRaises(sandbox.SandboxError, datafolder.restore, archive, self.outside)
        self.assertEqual(list(self.outside.iterdir()), [])

    def test_files_you_name_are_read_from_inside_only(self):
        self.sandboxed()
        (self.outside / "x.csv").write_text("company,title\n", encoding="utf-8")
        self.assertRaises(sandbox.SandboxError, history.read_rows, self.outside / "x.csv")
        self.assertRaises(sandbox.SandboxError, lambda: list(mail.read_saved(self.outside)))

    def test_a_file_source_outside_is_not_read(self):
        self.sandboxed()
        sandbox.check_sources([{"kind": "file", "board": str(self.box / "x.json")}, {"kind": "jobicy", "board": "data"}])
        self.assertRaises(sandbox.SandboxError, sandbox.check_sources,
                          [{"kind": "file", "board": str(self.outside / "x.json")}])
        (self.outside / "x.json").write_text("[]", encoding="utf-8")
        ws = Workspace.create(self.box / "ws", demo=True)
        (ws.root / "sources.toml").write_text(
            f'[[source]]\nkind = "file"\nboard = "{(self.outside / "x.json").as_posix()}"\n', encoding="utf-8")
        with contextlib.redirect_stderr(io.StringIO()) as shown:
            self.assertEqual(cli.main(["-w", str(ws.root), "fetch"]), 2)
        self.assertIn("outside the test sandbox", shown.getvalue())

    def test_the_desktop_app_keeps_its_own_files_inside(self):
        self.sandboxed()
        self.assertEqual(desktop.data_folder_for_web_view(), self.box / "config" / "webview")
        self.assertEqual(desktop.log_file(), self.box / "config" / "logs" / "rolekeel.log")
        self.assertNotEqual(desktop.instance_name(), desktop.APP_ID)
        self.assertRaises(sandbox.SandboxError, window.open_folder, self.outside)
        with mock.patch.dict(os.environ, {"ROLEKEEL_CONFIG_DIR": str(self.outside)}):
            self.assertRaises(sandbox.SandboxError, desktop.log_file)
            desktop.log("not written")
        self.assertEqual(list(self.outside.iterdir()), [])

    @unittest.skipUnless(os.name == "nt", "automatic registration exists on Windows only")
    def test_the_real_task_scheduler_is_left_alone(self):
        self.assertRaisesRegex(WorkspaceError, "sandbox", schedule.remove, self.ws)

    def test_temporary_copies_stay_inside(self):
        with sandbox.temporary() as folder:
            self.assertIn(ROOT, Path(folder).resolve().parents)


class PrivateFolders(Expected):
    def test_a_marked_folder_is_refused_with_or_without_a_sandbox(self):
        private = self.tmp / "private"
        (private / "sub").mkdir(parents=True)
        (private / sandbox.MARKER).write_bytes(b"")
        for path in (private, private / "sub", private / "sub" / "new", private / "tracker.json"):
            self.assertRaisesRegex(sandbox.SandboxError, "marked as private", sandbox.check, path)
        self.assertRaises(sandbox.SandboxError, Workspace.create, private / "data")
        self.assertRaises(sandbox.SandboxError, datafolder.check_folder, private / "sub")
        with mock.patch.dict(os.environ):
            del os.environ[sandbox.VARIABLE]
            self.assertRaises(sandbox.SandboxError, Workspace.create, private / "data")
        with mock.patch.dict(os.environ, {sandbox.VARIABLE: str(private / "sub")}):
            self.assertRaises(sandbox.SandboxError, default_path)
        with mock.patch.dict(os.environ, {sandbox.VARIABLE: str(private / "not-yet")}):
            self.assertRaisesRegex(sandbox.SandboxError, "marked as private", sandbox.root)
        self.assertFalse((private / "not-yet").exists())

    def test_more_markers_can_be_named_and_the_built_in_one_stays(self):
        private = self.tmp / "private"
        (private / "notes").mkdir(parents=True)
        (private / "notes" / "keep-out.txt").write_bytes(b"")
        sandbox.check(private)
        with mock.patch.dict(os.environ, {sandbox.MARKERS_VARIABLE: os.pathsep.join(["absent", "notes/keep-out.txt"])}):
            self.assertRaises(sandbox.SandboxError, sandbox.check, private)
            (private / sandbox.MARKER).write_bytes(b"")
            self.assertRaises(sandbox.SandboxError, sandbox.check, private)


class Window(Served):
    def test_a_folder_picked_outside_the_sandbox_is_refused(self):
        self.addCleanup(sandbox.refused.clear)
        box = self.tmp / "ws"
        with mock.patch.dict(os.environ, {sandbox.VARIABLE: str(box)}):
            for purpose in ("data", "backup", "export", "restore-folder", "restore-file"):
                self.app.pick = lambda kind, name: str(self.tmp)
                status, answer = self.own("/api/storage/choose", {"purpose": purpose})
                self.assertEqual(status, 400, purpose)
                self.assertIn("outside the test sandbox", answer["error"])
        self.assertEqual(self.app.picked, {})


class Programs(Expected):
    """The programs as testers start them, with a made-up user folder that has to stay empty."""

    def run_program(self, *arguments, entry=("-m", "rolekeel"), **more):
        self.home = self.tmp / "home"
        self.home.mkdir(exist_ok=True)
        env = {**os.environ, "PYTHONPATH": str(REPO / "src"), "PYTHONDONTWRITEBYTECODE": "1",
               "HOME": str(self.home), "USERPROFILE": str(self.home), "APPDATA": str(self.home / "roaming"),
               "LOCALAPPDATA": str(self.home / "local"), sandbox.VARIABLE: str(self.box), **more}
        for name in ("ROLEKEEL_CONFIG_DIR", "ROLEKEEL_HOME"):
            if name not in more:
                env.pop(name, None)
        return subprocess.run([sys.executable, *entry, *arguments], env=env, capture_output=True, text=True,
                              timeout=120, cwd=self.tmp)

    def test_the_command_line_stays_inside_without_further_settings(self):
        for arguments in (("init",), ("list",), ("demo",)):
            done = self.run_program(*arguments)
            self.assertEqual(done.returncode, 0, done.stderr)
        self.assertTrue((self.box / "workspace" / "workspace.json").is_file())
        self.assertEqual(list(self.home.iterdir()), [])

    def test_the_command_line_refuses_what_is_outside(self):
        inside = str(self.box / "ws")
        cases = [(("-w", str(self.outside), "init"), {}), (("-w", "~", "list"), {}),
                 (("init",), {"ROLEKEEL_HOME": str(self.outside)}),
                 (("init",), {"ROLEKEEL_CONFIG_DIR": str(self.outside)}),
                 (("data", "--use", str(self.outside)), {})]
        self.assertEqual(self.run_program("-w", inside, "init").returncode, 0)
        for arguments, env in cases:
            done = self.run_program(*arguments, **env)
            self.assertEqual(done.returncode, 2, (arguments, env, done.stdout, done.stderr))
            self.assertIn("outside the test sandbox", done.stderr)
        self.assertEqual((list(self.outside.iterdir()), list(self.home.iterdir())), ([], []))

    def test_the_desktop_program_refuses_in_the_same_way(self):
        entry = ("-c", "import sys; from rolekeel import desktop; sys.exit(desktop.main(sys.argv[1:]))")
        done = self.run_program("-w", str(self.outside), "init", entry=entry)
        self.assertEqual(done.returncode, 2, done.stderr)
        self.assertIn("outside the test sandbox", done.stderr)
        self.assertEqual(list(self.home.iterdir()), [])


class TheSuiteItself(unittest.TestCase):
    def test_every_test_module_loads_the_sandbox(self):
        for path in sorted(Path(__file__).parent.glob("test_*.py")):
            self.assertRegex(path.read_text(encoding="utf-8"), r"(?m)^(from helpers import|import helpers)",
                             path.name)

    def test_leaving_the_sandbox_is_noticed(self):
        self.assertFalse(helpers.strays(ROOT / "a", writing=True))
        self.assertTrue(helpers.strays(REPO / "a", writing=True))
        self.assertFalse(helpers.strays(REPO / "a", writing=False))
        self.assertTrue(helpers.strays(Path.home() / ".rolekeel" / "profile.toml", writing=False))
        self.assertEqual(sandbox.root(), ROOT)


if __name__ == "__main__":
    unittest.main()
