"""Taking over data written by Rolekeel 0.1: a checked copy first, one stamp second, nothing else changed.

fixtures/data_folder_v010.json (fictional) was made with the old code itself: once with the v0.1.0 tag, once with the
last script-package commit. Each has a sent application, one approved but not yet sent, a tracker with notes, a
non-text document, an assessment, a prompt and an empty documents folder."""
import io
import json
import os
import unittest
from unittest import mock

from helpers import FIXTURES, WorkspaceCase

from rolekeel import approvals, datafolder, desktop, service, tracker, upgrade
from rolekeel.schema import WorkspaceError
from rolekeel.workspace import Workspace

VERSIONS = json.loads((FIXTURES / "data_folder_v010.json").read_text(encoding="utf-8"))


def lay_out(root, version):
    spec = VERSIONS[version]
    for name, content in spec["files"].items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content.encode("utf-8"))
    for name in spec["folders"]:
        (root / name).mkdir(parents=True, exist_ok=True)


def refuse_the_stamp():
    """Only the data folder's own workspace.json cannot be written; the log next to the settings can."""
    real = upgrade.storage._replace

    def replace(path, text):
        if path.name == "workspace.json":
            raise PermissionError(13, "Access is denied")
        return real(path, text)

    return mock.patch.object(upgrade.storage, "_replace", replace)


def everything(root):
    """{path: bytes}, with None for a folder."""
    return {p.relative_to(root).as_posix(): (None if p.is_dir() else p.read_bytes())
            for p in sorted(root.rglob("*")) if not p.name.endswith(".lock")}


class Old(WorkspaceCase):
    VERSION = "v0.1.0"
    APPROVAL, APPROVAL_TEXT = "void", "the approval no longer counts"  # what this version does with an approved, unsent package

    def setUp(self):
        super().setUp()
        upgrade.NOTICES.clear()
        for patch in (mock.patch.dict(os.environ, {"ROLEKEEL_CONFIG_DIR": str(self.tmp / "cfg")}),  # its own copies
                      mock.patch("sys.stderr", io.StringIO())):  # the notice is also printed
            patch.start()
            self.addCleanup(patch.stop)
        self.root = self.tmp / "old"
        lay_out(self.root, self.VERSION)
        self.before = everything(self.root)

    def only_the_mark_changed(self):
        after = everything(self.root)
        self.assertEqual({k: v for k, v in after.items() if k != "workspace.json"},
                         {k: v for k, v in self.before.items() if k != "workspace.json"})
        return json.loads(after["workspace.json"])


class TakingOver(Old):
    def test_the_copy_is_complete_and_verified_before_anything_is_written(self):
        seen = {}

        def at_the_pause(name):
            if name == "after-backup":
                seen["unchanged"] = everything(self.root) == self.before  # nothing written yet, not even a test file
                seen["copies"] = sorted(p.name for p in upgrade.backup_places(self.root)[0].glob("*"))

        with mock.patch.object(upgrade, "_checkpoint", at_the_pause):
            result = upgrade.run(self.root)
        self.assertTrue(seen["unchanged"])
        self.assertEqual(len(seen["copies"]), 1)  # the copy exists, and no .partial is left
        self.assertTrue(seen["copies"][0].endswith(".zip"))
        self.assertEqual(result["status"], "upgraded")

    def test_only_the_version_mark_changes_and_every_record_reads_the_same(self):
        records = tracker.records(Workspace.open(self.root, upgrade_old=False))
        result = upgrade.run(self.root)
        mark = self.only_the_mark_changed()
        self.assertEqual((mark["schema"], mark["format"], mark["demo"]), (1, upgrade.FORMAT, False))
        self.assertEqual(mark["upgrade_backup"], result["backup"].rsplit("\\", 1)[-1].rsplit("/", 1)[-1])
        ws = Workspace.open(self.root)
        self.assertEqual(tracker.records(ws), records)
        self.assertEqual(len(records), 2)
        self.assertEqual(ws.vacancy_ids(), ["alpha-analyst", "beta-engineer", "delta-unicode", "gamma-intern"])
        self.assertEqual(upgrade.state(self.root), "current")

    def test_a_second_start_does_nothing(self):
        upgrade.run(self.root)
        after_first = everything(self.root)
        self.assertEqual(upgrade.run(self.root)["status"], "current")
        self.assertEqual(everything(self.root), after_first)
        self.assertEqual(len(list(upgrade.backup_places(self.root)[0].glob("*.zip"))), 1)

    def test_the_copy_restores_to_exactly_the_old_data(self):
        result = upgrade.run(self.root)
        restored = datafolder.restore(result["backup"], self.tmp / "back", self.root)
        mine = {k: v for k, v in everything(restored.root).items() if k != "workspace.json"}
        theirs = {k: v for k, v in self.before.items() if k != "workspace.json"}
        self.assertEqual(mine, theirs)  # every file and every empty folder
        # the restored folder was opened as old data and taken over again, like any other old folder
        self.assertEqual(upgrade.state(restored.root), "current")

    def test_a_copy_that_was_tampered_with_is_refused_and_nothing_is_created(self):
        result = upgrade.run(self.root)
        zipped = self.tmp / "tampered.zip"
        import zipfile
        with zipfile.ZipFile(result["backup"]) as source, zipfile.ZipFile(zipped, "w") as sink:
            for entry in source.infolist():
                data = source.read(entry)
                if entry.filename == "tracker.json":
                    data = data.replace(b"interview", b"offer")
                sink.writestr(entry, data)
        with self.assertRaises(WorkspaceError):
            datafolder.restore(zipped, self.tmp / "nope", self.root)
        self.assertFalse((self.tmp / "nope").exists() and any((self.tmp / "nope").iterdir()))

    def test_pending_approvals_are_reported_and_kept_in_the_history(self):
        result = upgrade.run(self.root)
        self.assertEqual(result["pending"], ["beta-engineer"])
        text = upgrade.notice(result)
        self.assertNotIn("may need", text)  # exact, not "may"
        self.assertIn("beta-engineer", text)
        self.assertEqual(result["pending_status"], {"beta-engineer": self.APPROVAL})
        self.assertIn(self.APPROVAL_TEXT, text)
        if self.APPROVAL == "void":  # and recording it as sent really is refused, so the notice is not a guess
            with self.assertRaises(WorkspaceError):
                approvals.record_submitted(Workspace.open(self.root), "beta-engineer")
        ledger = approvals.ledger(Workspace.open(self.root))
        self.assertEqual([r["kind"] for r in ledger], ["approval", "submitted", "approval"])  # nothing erased

    def test_the_notice_says_how_to_go_back(self):
        text = upgrade.notice(upgrade.run(self.root))
        for part in ("checked copy", "0.1.0", "restore", "refuse"):
            self.assertIn(part, text)

    def test_the_window_takes_over_after_its_question_and_shows_the_notice(self):
        upgrade.take_over(self.root)  # what the window does after OK
        Workspace.open(self.root)
        self.assertEqual(upgrade.state(self.root), "current")
        self.assertEqual(len(upgrade.NOTICES), 1)
        self.assertEqual(service.overview(Workspace.open(self.root))["notices"], upgrade.NOTICES)

    def test_a_new_workspace_is_current_from_the_start(self):
        ws = Workspace.create(self.tmp / "fresh")
        self.assertEqual(upgrade.state(ws.root), "current")
        self.assertEqual(upgrade.run(ws.root)["status"], "current")


class TheScriptPackageBeforeTheDesktopApp(TakingOver):
    VERSION = "script-package-92f5652"
    APPROVAL, APPROVAL_TEXT = "valid", "the approval still matches the package exactly"


class WhenThingsGoWrong(Old):
    def test_killed_after_the_copy_nothing_is_lost_and_the_next_start_finishes(self):
        def die(name):
            if name == "after-backup":
                raise SystemExit("killed")

        with mock.patch.object(upgrade, "_checkpoint", die), self.assertRaises(SystemExit):
            upgrade.run(self.root)
        self.assertEqual(everything(self.root), self.before)  # exactly as it was
        self.assertEqual(upgrade.state(self.root), "old")
        self.assertEqual(upgrade.run(self.root)["status"], "upgraded")
        self.only_the_mark_changed()
        self.assertEqual(len(list(upgrade.backup_places(self.root)[0].glob("*.zip"))), 1)  # the first, verified again, is used
        self.assertEqual(list(upgrade.backup_places(self.root)[0].glob("*.partial")), [])

    def test_a_copy_that_no_longer_matches_is_not_reused(self):
        def die(name):
            if name == "after-backup":
                raise SystemExit("killed")

        with mock.patch.object(upgrade, "_checkpoint", die), self.assertRaises(SystemExit):
            upgrade.run(self.root)
        (self.root / "documents" / "alpha-analyst" / "cv.md").write_text("changed meanwhile\n", encoding="utf-8")
        upgrade.run(self.root)
        self.assertEqual(len(list(upgrade.backup_places(self.root)[0].glob("*.zip"))), 2)

    def test_a_folder_that_refuses_the_stamp_does_not_collect_copies_at_every_start(self):
        with refuse_the_stamp():
            upgrade.run(self.root)
            upgrade.run(self.root)
        self.assertEqual(len(list(upgrade.backup_places(self.root)[0].glob("*.zip"))), 1)

    def test_killed_while_writing_the_copy_leaves_the_data_alone(self):
        with mock.patch.object(upgrade.zipfile.ZipFile, "write", side_effect=KeyboardInterrupt), \
                self.assertRaises(KeyboardInterrupt):
            upgrade.run(self.root)
        self.assertEqual(everything(self.root), self.before)

    def test_a_file_that_cannot_be_read_means_no_change_and_a_clear_message(self):
        real = upgrade._hash

        def refuse(path):
            if path.name == "tracker.json":
                raise PermissionError(13, "Access is denied", str(path))
            return real(path)

        with mock.patch.object(upgrade, "_hash", refuse), self.assertRaises(upgrade.UpgradeBlocked) as caught:
            upgrade.run(self.root)
        self.assertIn("changed nothing", str(caught.exception))
        self.assertEqual(everything(self.root), self.before)
        self.assertIn("blocked", [r["state"] for r in upgrade.history()])

    def test_no_place_for_the_copy_means_no_change(self):
        with mock.patch.object(upgrade, "_write_copy", side_effect=upgrade.UpgradeBlocked("disk full")), \
                self.assertRaises(upgrade.UpgradeBlocked) as caught:
            upgrade.run(self.root)
        self.assertIn("nothing was changed", str(caught.exception))
        self.assertEqual(everything(self.root), self.before)

    def test_when_the_first_place_fails_the_next_one_is_used(self):
        real = upgrade._write_copy
        calls = []

        def first_fails(root, files, folders, folder, *rest):
            calls.append(folder)
            if len(calls) == 1:
                raise upgrade.UpgradeBlocked("first place refused")
            return real(root, files, folders, folder, *rest)

        with mock.patch.object(upgrade, "_write_copy", first_fails):
            result = upgrade.run(self.root)
        self.assertEqual(len(calls), 2)
        self.assertIn("Rolekeel backups", result["backup"])

    def test_a_folder_that_refuses_the_stamp_is_left_unchanged_with_its_copy(self):
        with refuse_the_stamp():
            result = upgrade.run(self.root)
        self.assertEqual(result["status"], "unchanged")
        self.assertEqual(everything(self.root), self.before)
        self.assertIn("nothing can be saved", upgrade.notice(result))
        self.assertTrue(upgrade.Path(result["backup"]).is_file())

    def test_something_that_changes_during_the_stamp_puts_the_old_mark_back(self):
        def change_a_record(name):
            if name == "after-marker":
                (self.root / "tracker.json").write_text("[]", encoding="utf-8")

        with mock.patch.object(upgrade, "_checkpoint", change_a_record), self.assertRaises(upgrade.UpgradeBlocked):
            upgrade.run(self.root)
        self.assertEqual(json.loads((self.root / "workspace.json").read_text()), json.loads(self.before["workspace.json"]))

    def test_data_of_a_later_version_is_refused(self):
        (self.root / "workspace.json").write_text('{"schema": 1, "format": 9}', encoding="utf-8")
        with self.assertRaises(WorkspaceError):
            upgrade.run(self.root)
        self.assertEqual((self.root / "workspace.json").read_text(), '{"schema": 1, "format": 9}')

    def test_a_damaged_mark_is_not_overwritten(self):
        (self.root / "workspace.json").write_text("{not json", encoding="utf-8")
        result = upgrade.run(self.root)
        self.assertEqual(result["status"], "damaged")
        self.assertEqual(everything(self.root), self.before | {"workspace.json": b"{not json"})  # folder untouched
        self.assertEqual(len(list(upgrade.backup_places(self.root)[0].glob("*.zip"))), 1)  # but copied first
        self.assertIn("damaged", upgrade.notice(result))
        Workspace.open(self.root)  # opening it (the window) copies again only if something changed; no stamp, no write
        self.assertEqual(everything(self.root), self.before | {"workspace.json": b"{not json"})

    def test_a_document_called_something_dot_lock_is_kept_in_the_copy(self):
        (self.root / "documents" / "alpha-analyst" / "notes.lock").write_text("mine", encoding="utf-8")
        files, _, _ = upgrade.snapshot(self.root)
        self.assertIn("documents/alpha-analyst/notes.lock", files)

    def test_choosing_an_old_folder_to_switch_to_does_not_write_a_test_file_into_it(self):
        mine = Workspace.create(self.tmp / "mine")
        with mock.patch.object(datafolder, "_check_writable", side_effect=AssertionError("wrote into old data")):
            plan = datafolder.preview(mine, str(self.root))
        self.assertEqual(plan["action"], "use")
        self.assertEqual(everything(self.root), self.before)

    def test_choosing_the_old_folder_in_the_installer_does_not_write_a_test_file_into_it(self):
        with mock.patch.object(datafolder, "_check_writable", side_effect=AssertionError("wrote into old data")):
            datafolder.start_at(str(self.root))
        self.assertEqual(everything(self.root), self.before)  # named only: the first start takes it over, after asking
        self.assertEqual(upgrade.state(self.root), "old")


class TheWindowStart(Old):
    def test_cancel_changes_nothing(self):
        with mock.patch("rolekeel.workspace.default_path", return_value=self.root):
            self.assertFalse(desktop._take_over(lambda text: False, print))
        self.assertEqual(everything(self.root), self.before)

    def test_ok_takes_it_over_after_naming_the_folder_and_the_copy_place(self):
        asked = []
        with mock.patch("rolekeel.workspace.default_path", return_value=self.root):
            self.assertTrue(desktop._take_over(lambda text: asked.append(text) or True, print))
        self.assertIn("checked copy", asked[0])
        self.assertIn("Nothing is moved, rewritten or deleted", asked[0])
        self.assertEqual(upgrade.state(self.root), "current")

    def test_a_copy_that_cannot_be_made_closes_with_a_message_and_changes_nothing(self):
        told = []
        with mock.patch("rolekeel.workspace.default_path", return_value=self.root), \
                mock.patch.object(upgrade, "_write_copy", side_effect=upgrade.UpgradeBlocked("no space")):
            self.assertFalse(desktop._take_over(lambda text: True, told.append))
        self.assertIn("did not open your data", told[0])
        self.assertEqual(everything(self.root), self.before)

    def test_current_data_is_not_asked_about(self):
        ws = Workspace.create(self.tmp / "fresh")
        with mock.patch("rolekeel.workspace.default_path", return_value=ws.root):
            self.assertTrue(desktop._take_over(lambda text: self.fail("asked"), print))

    def test_a_missing_folder_is_left_to_the_usual_start(self):
        with mock.patch("rolekeel.workspace.default_path", return_value=self.tmp / "gone"):
            self.assertTrue(desktop._take_over(lambda text: self.fail("asked"), print))
        self.assertFalse((self.tmp / "gone").exists())


class _Hook:
    def __iadd__(self, other):
        return self


class _FakeView:
    events = type("Events", (), {"closing": _Hook()})()


class _FakeWebview:
    FileDialog = type("FileDialog", (), {})

    def __init__(self, fail=None):
        self.fail = fail

    def create_window(self, *args, **kwargs):
        return _FakeView()

    def start(self, **kwargs):
        raise self.fail


class WhenTheWindowEngineIsBroken(WorkspaceCase):
    def test_a_runtime_that_cannot_start_is_reported_as_such_and_closes_the_server_cleanly(self):
        with self.assertRaises(desktop.ViewFailed):
            desktop.show(_FakeWebview(RuntimeError("0x80070002")), self.ws)

    def test_the_simulated_failure_works_only_in_a_sandbox_and_by_name(self):
        with mock.patch.dict(os.environ, {"ROLEKEEL_SIMULATE_WEBVIEW2": "broken"}):
            self.assertTrue(desktop._simulated_failure())
            with self.assertRaises(desktop.ViewFailed):
                desktop.show(_FakeWebview(AssertionError("must not be reached")), self.ws)

    def test_the_message_names_the_download_and_says_the_data_is_safe(self):
        text = desktop.view_notice("was not found")
        for part in ("https://developer.microsoft.com/microsoft-edge/webview2/", "not touched", "data --restore"):
            self.assertIn(part, text)


class RestoreChecksHashes(WorkspaceCase):
    def test_a_backup_made_by_the_app_still_restores(self):
        saved = datafolder.backup(self.ws, str(self.tmp / "b"))
        restored = datafolder.restore(saved, self.tmp / "r", self.ws.root)
        self.assertEqual(sorted(restored.vacancy_ids()), sorted(self.ws.vacancy_ids()))


if __name__ == "__main__":
    unittest.main()
