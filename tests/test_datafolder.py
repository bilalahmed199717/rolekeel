"""Choosing, moving, backing up and restoring the data folder. Fictional data in temporary folders only."""
import json
import os
import shutil
import unittest
import zipfile
from pathlib import Path
from unittest import mock

from helpers import WorkspaceCase, without_sandbox
from test_app import Served

from rolekeel import approvals, datafolder, settings, workspace
from rolekeel.schema import WorkspaceError


def listing(root):
    return {p.relative_to(root).as_posix(): p.read_bytes() for p in Path(root).rglob("*")
            if p.is_file() and p.suffix != ".lock"}


class Folders(WorkspaceCase):
    def setUp(self):
        super().setUp()
        self.away = self.ws.root.parent / "Andere Daten ü 名"
        self.addCleanup(settings.save, workspace="", export_folder="")

    def test_a_move_copies_everything_switches_and_leaves_the_old_folder(self):
        before = listing(self.ws.root)
        new = datafolder.switch(self.ws, str(self.away))
        self.assertEqual(listing(new.root), before)
        self.assertEqual(listing(self.ws.root), before)
        self.assertEqual(settings.load()["workspace"], str(new.root))
        self.assertEqual(workspace.default_path(), new.root)
        self.assertEqual(workspace.default_path(str(self.ws.root)), self.ws.root.resolve())

    def test_folders_that_cannot_hold_data_are_refused(self):
        busy = self.ws.root.parent / "busy"
        busy.mkdir()
        (busy / "holiday.txt").write_text("x", encoding="utf-8")
        for target in ("", "relative", str(self.ws.root), str(self.ws.root / "inside"), str(self.ws.root.parent),
                       str(busy), str(busy / "holiday.txt"), str(Path(__file__).parent), "C:\\" if os.name == "nt" else "/"):
            # without the sandbox, which would refuse some of these before the rule that is tested here
            with without_sandbox(), self.assertRaises(WorkspaceError, msg=target):
                datafolder.preview(self.ws, target)
        self.assertEqual((busy / "holiday.txt").read_text(encoding="utf-8"), "x")

    def test_backup_and_restore_round_trip_without_overwriting(self):
        backups = self.ws.root.parent / "backups"
        first = datafolder.backup(self.ws, str(backups))
        second = datafolder.backup(self.ws, str(backups))
        self.assertNotEqual(first, second)
        restored = datafolder.restore(first, str(self.away))
        self.assertEqual({k: v for k, v in listing(restored.root).items()}, listing(self.ws.root))
        with self.assertRaises(WorkspaceError):
            datafolder.restore(first, str(self.away))

    def test_an_unsafe_or_foreign_archive_is_not_unpacked(self):
        bad = self.ws.root.parent / "bad.zip"
        with zipfile.ZipFile(bad, "w") as archive:
            archive.writestr("rolekeel-backup.json", "{}")
            archive.writestr("workspace.json", "{}")
            archive.writestr("../escaped.txt", "x")
        with self.assertRaises(WorkspaceError):
            datafolder.restore(bad, str(self.away))
        self.assertFalse((self.ws.root.parent / "escaped.txt").exists())
        self.assertFalse(self.away.exists())

    def test_a_failed_move_or_restore_leaves_nothing_behind_and_can_be_repeated(self):
        saved = datafolder.backup(self.ws, str(self.ws.root.parent / "backups"))
        with mock.patch.object(shutil, "copy2", side_effect=OSError("disk full")):
            with self.assertRaises(WorkspaceError):
                datafolder.switch(self.ws, str(self.away))
        self.assertFalse(self.away.exists())
        with mock.patch.object(shutil, "copyfileobj", side_effect=OSError("disk full")):
            with self.assertRaises(WorkspaceError):
                datafolder.restore(saved, str(self.away))
        self.assertFalse(self.away.exists())
        self.assertEqual(datafolder.switch(self.ws, str(self.away)).root, self.away.resolve())

    def test_odd_files_are_kept_and_unsafe_targets_refused(self):
        (self.ws.documents / "old.tmp").write_text("x", encoding="utf-8")
        os.utime(self.ws.documents / "old.tmp", (0, 0))  # 1970: zip files begin at 1980
        saved = datafolder.backup(self.ws, str(self.ws.root.parent / "backups"))
        with zipfile.ZipFile(saved) as archive:
            self.assertIn("documents/old.tmp", archive.namelist())
        with self.assertRaises(WorkspaceError):
            datafolder.restore(saved, str(self.ws.documents / "inside"), self.ws.root)
        with mock.patch.dict(os.environ, {"ROLEKEEL_HOME": str(self.ws.root)}):
            with self.assertRaises(WorkspaceError):
                datafolder.preview(self.ws, str(self.away))

    def test_saving_a_copy_replaces_only_when_asked_and_never_inside_the_data(self):
        (self.ws.documents / self.CHOSEN / "cv.md").write_text("new", encoding="utf-8")
        target = self.ws.root.parent / "copy.md"
        target.write_text("old", encoding="utf-8")
        with self.assertRaises(WorkspaceError):
            datafolder.copy_out(self.ws, self.CHOSEN, "cv.md", target)
        self.assertEqual(datafolder.copy_out(self.ws, self.CHOSEN, "cv.md", target, replace=True).read_text(encoding="utf-8"), "new")
        with self.assertRaises(WorkspaceError):
            datafolder.copy_out(self.ws, self.CHOSEN, "cv.md", self.ws.profile_path, replace=True)

    def test_history_export_cannot_run_formulas(self):
        records = json.loads(self.ws.tracker_path.read_text(encoding="utf-8"))
        records.append({"id": "x", "company": "=cmd()", "title": "t", "status": "applied", "history": []})
        self.ws.tracker_path.write_text(json.dumps(records), encoding="utf-8")
        text = datafolder.export_history(self.ws, str(self.away)).read_text(encoding="utf-8-sig")
        self.assertIn("'=cmd()", text)


class StorageInTheWindow(Served):
    def setUp(self):
        super().setUp()
        self.addCleanup(settings.save, workspace="", export_folder="")
        self.choice = str(self.ws.root.parent / "moved data")
        self.app.pick = lambda kind, name: self.choice

    def test_a_path_in_a_request_is_ignored_and_a_move_needs_the_window_and_a_yes(self):
        self.assertEqual(self.own("/api/storage/move", {"path": self.choice})[0], 400)  # nothing was picked
        self.assertEqual(self.request("POST", "/api/storage/choose", body={"purpose": "data"})[0], 403)
        status, found = self.own("/api/storage/choose", {"purpose": "data", "path": "C:\\Windows"})
        self.assertEqual((status, found["preview"]["action"]), (200, "move"))
        self.answer = False
        self.assertEqual(self.own("/api/storage/move")[0], 400)
        self.assertFalse(Path(self.choice).exists())
        self.answer = True
        status, moved = self.own("/api/storage/move")
        self.assertEqual(status, 200, moved)
        self.assertEqual(Path(self.request("GET", "/api/storage")[1]["data"]), Path(self.choice).resolve())
        self.assertEqual(self.request("GET", "/api/overview")[0], 200)

    def test_an_approval_still_counts_after_a_move(self):
        review = self.request("GET", f"/api/vacancy/review?id={self.CHOSEN}")[1]
        answers = {q["key"]: "checked it on the posting" for q in review["questions"]}
        self.assertEqual(self.own("/api/vacancy/approve", {"id": self.CHOSEN, "digest": review["digest"],
                                                           "word": "APPROVE", "answers": answers})[0], 200)
        self.own("/api/storage/choose", {"purpose": "data"})
        self.assertEqual(self.own("/api/storage/move")[0], 200)
        self.assertTrue(self.request("GET", f"/api/vacancy?id={self.CHOSEN}")[1]["approved"])

    def test_without_a_dialog_nothing_can_be_chosen(self):
        self.app.pick = None
        self.assertEqual(self.own("/api/storage/choose", {"purpose": "data"})[0], 400)


if __name__ == "__main__":
    unittest.main()
