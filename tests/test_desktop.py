"""The parts of the desktop start that need no window."""
import os
import sys
import unittest
from pathlib import Path
from unittest import mock

from helpers import WorkspaceCase, without_sandbox

from rolekeel import desktop, schedule, settings


class Desktop(WorkspaceCase):
    def test_a_separate_settings_folder_is_a_separate_instance(self):
        with mock.patch.dict(os.environ, {"ROLEKEEL_CONFIG_DIR": "x"}):
            self.assertNotEqual(desktop.instance_name(), desktop.APP_ID)
        with mock.patch.dict(os.environ, clear=True):
            self.assertEqual(desktop.instance_name(), desktop.APP_ID)

    def test_a_command_runs_without_a_console(self):
        with mock.patch.object(sys, "stdout", None), mock.patch.object(sys, "stderr", None):
            self.assertEqual(desktop.main(["--workspace", str(self.ws.root), "list"]), 0)

    def test_a_chosen_folder_that_is_gone_is_asked_about_not_recreated(self):
        gone = self.ws.root.parent / "gone"
        settings.save(workspace=gone)
        self.addCleanup(settings.save, workspace="")
        with mock.patch.dict(os.environ):
            os.environ.pop("ROLEKEEL_HOME", None)
            self.assertIsNone(desktop._open_workspace(ask=lambda path: ""))
            self.assertFalse(gone.exists())
            answers = [str(Path(__file__).parent), str(self.ws.root)]  # a refused folder, then the right one
            told = []
            with without_sandbox():  # the first folder is refused by the source rule, as for a person
                ws = desktop._open_workspace(ask=lambda path: answers.pop(0), tell=told.append)
        self.assertEqual((ws.root, len(told), settings.load()["workspace"]), (self.ws.root, 1, str(self.ws.root)))

    def test_the_browser_start_never_recreates_a_missing_folder(self):
        gone = self.ws.root.parent / "gone"
        settings.save(workspace=gone)
        self.addCleanup(settings.save, workspace="")
        with mock.patch.dict(os.environ), mock.patch.object(sys, "stdout", None), mock.patch.object(sys, "stderr", None):
            os.environ.pop("ROLEKEEL_HOME", None)
            self.assertNotEqual(desktop.main(["app", "--no-window"]), 0)
        self.assertFalse(gone.exists())

    def test_the_installed_app_schedules_its_own_program(self):
        with mock.patch.object(sys, "frozen", True, create=True), \
                mock.patch.object(sys, "executable", str(Path("app") / "rolekeel-cli.exe")):
            self.assertEqual(schedule.command(self.ws)[0], str(Path("app") / "Rolekeel.exe"))
            self.assertTrue(schedule.installed_package())


if __name__ == "__main__":
    unittest.main()
