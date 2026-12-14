"""Starts that ask nothing do not take over old data, and going back to the previous version (program and data).

Fictional data from the fixtures made with the old code (see test_upgrade). The installer's copy of the replaced program
is imitated here in the same format its script writes (and the script itself is run in WindowsInstallerScript)."""
import hashlib
import io
import json
import os
import subprocess
import sys
import zipfile
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock, skipUnless

from helpers import REPO

from rolekeel import approvals, cli, datafolder, rollback, settings, tracker, upgrade
from rolekeel.schema import WorkspaceError
from rolekeel.workspace import Workspace
from test_upgrade import Old, everything

PROGRAM = {"runtime/pythonw.exe": b"old program", "runtime/Lib/rolekeel/__init__.py": b"VERSION = '0.1'\n",
           "setup_rolekeel.py": b"old setup", "READ ME FIRST.txt": b"read me", "rolekeel-install.txt": b"marker"}
ONE_LINE = "This data folder is from an older version; open Rolekeel once to upgrade it (your data is untouched)"


def keep_program(files=PROGRAM, version="0.1", kind="script package"):
    """What keep-previous-program.ps1 leaves behind."""
    folder = rollback.program_copy_folder()
    folder.mkdir(parents=True, exist_ok=True)
    archive = folder / rollback.PROGRAM_ZIP
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as handle:
        handle.writestr("runtime/", b"")
        for name, content in files.items():
            handle.writestr(name, content)
    (folder / rollback.PROGRAM_MANIFEST).write_text(json.dumps({
        "schema": 1, "kind": kind, "version": version, "made_at": "2026-12-12T10:00:00", "installed_in": "X:\\old",
        "zip_sha256": hashlib.sha256(archive.read_bytes()).hexdigest(), "zip_bytes": archive.stat().st_size,
        "files": {n: hashlib.sha256(c).hexdigest() for n, c in files.items()}, "folders": ["runtime"]}), encoding="utf-8")
    return folder


def run_cli(*argv):
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = cli.main(list(argv))
    return code, out.getvalue(), err.getvalue()


def all_files(*folders):
    """{path: bytes} of everything under the folders, which are expected to exist or not."""
    found = {}
    for folder in folders:
        for path in sorted(Path(folder).rglob("*")) if Path(folder).exists() else []:
            found[str(path)] = None if path.is_dir() else path.read_bytes()
    return found


class Refusing(Old):
    """Command line, daily run and browser start: no take-over, no write of any kind."""

    def untouched(self):
        self.assertEqual(everything(self.root), self.before)
        self.assertEqual(all_files(self.tmp / "cfg"), {})  # no copy, no log entry, no setting

    def test_opening_old_data_without_the_flag_refuses_with_one_line_and_writes_nothing(self):
        with self.assertRaises(WorkspaceError) as error:
            Workspace.open(self.root)
        self.assertEqual(str(error.exception).split(". Or add")[0], ONE_LINE)
        self.untouched()

    def test_every_kind_of_command_refuses_and_nothing_is_written(self):
        for argv in (["tracker"], ["list"], ["daily", "--offline"], ["stats"], ["review", "alpha-analyst"],
                     ["approve", "beta-engineer"], ["app", "--no-window"], ["status", "alpha-analyst", "interview"]):
            code, out, err = run_cli("--workspace", str(self.root), *argv)
            self.assertEqual(code, 2, argv)
            self.assertIn(ONE_LINE, err)
            self.assertEqual(out, "")
        self.untouched()

    def test_the_scheduled_command_line_cannot_carry_the_flag_and_refuses_too(self):
        from rolekeel import schedule
        line = " ".join(str(p) for p in schedule.command(Workspace.open(self.root, upgrade_old=False)))
        self.assertNotIn("upgrade", line)
        code, _, err = run_cli("--workspace", str(self.root), "daily", "--save")
        self.assertEqual(code, 2)
        self.assertIn(ONE_LINE, err)
        self.untouched()

    def test_the_flag_takes_over_after_a_verified_copy_and_only_then(self):
        seen = {}

        def at_the_pause(name):
            if name == "after-backup":
                seen["unchanged"] = everything(self.root) == self.before
                seen["copy"] = [p for p in upgrade.backup_places(self.root)[0].glob("*.zip")]

        with mock.patch.object(upgrade, "_checkpoint", at_the_pause):
            code, out, err = run_cli("--upgrade-data", "--workspace", str(self.root), "tracker")
        self.assertEqual(code, 0)
        self.assertTrue(seen["unchanged"] and len(seen["copy"]) == 1)  # the copy existed before the first change
        self.assertEqual(upgrade.state(self.root), "current")
        self.assertIn("checked copy", err)

    def test_the_flag_after_the_command_works_as_well(self):
        code, _, _ = run_cli("tracker", "--workspace", str(self.root), "--upgrade-data")
        self.assertEqual(code, 0)
        self.assertEqual(upgrade.state(self.root), "current")

    def test_the_flag_without_a_possible_copy_changes_nothing(self):
        with mock.patch.object(upgrade, "_write_copy", side_effect=upgrade.UpgradeBlocked("no space")):
            code, _, err = run_cli("--upgrade-data", "--workspace", str(self.root), "tracker")
        self.assertEqual(code, 2)
        self.assertEqual(everything(self.root), self.before)

    def test_installer_commands_and_data_use_still_do_not_take_over(self):
        Workspace.open(self.root, upgrade_old=False)  # schedule refresh/remove
        datafolder.start_at(str(self.root))
        self.assertEqual(everything(self.root), self.before)

    def test_new_and_current_data_open_without_any_question(self):
        upgrade.take_over(self.root)
        Workspace.open(self.root)
        Workspace.create(self.tmp / "fresh")
        Workspace.open(self.tmp / "fresh")

    def test_a_damaged_mark_is_still_only_copied(self):
        (self.root / "workspace.json").write_text("{not json", encoding="utf-8")
        Workspace.open(self.root)
        self.assertEqual((self.root / "workspace.json").read_text(), "{not json")


class GoingBack(Old):
    def setUp(self):
        super().setUp()
        self.install = self.tmp / "apps" / "Rolekeel"
        self.install.mkdir(parents=True)
        keep_program()
        self.result = upgrade.run(self.root)  # the upgrade: copy, then the stamp
        self.current = Workspace.open(self.root)
        # work in the new version after the upgrade
        self.current.add_vacancy("omega-new", {"company": "Omega GmbH", "title": "Analyst", "description": "d", "country": "DE",
                                               "location": "Berlin", "url": "https://example.invalid/omega"})
        (self.current.documents / "alpha-analyst" / "after.md").write_text("made after the upgrade", encoding="utf-8")
        tracker.save(self.current, self.current.vacancy("gamma-intern"), "applied", "after the upgrade")

    def check(self):
        return rollback.check(self.root, self.install)

    def test_the_check_says_yes_and_what_would_be_missing_in_plain_words(self):
        before = all_files(self.tmp)
        result = self.check()
        self.assertTrue(result["ok"], result["reasons"])
        text = " ".join(rollback.report(result))
        self.assertIn("YES", text)
        for part in ("1 vacancy added", "1 document added", "1 application record changed", "after the upgrade"):
            self.assertIn(part, text)
        self.assertEqual(result["lost"]["total"], 3)
        self.assertEqual(all_files(self.tmp), before)  # read only: not one file made, changed or removed

    def test_no_changes_since_the_upgrade_says_so(self):
        upgrade.NOTICES.clear()
        other = self.tmp / "o2"
        from test_upgrade import lay_out
        lay_out(other, self.VERSION)
        keep_program()
        upgrade.run(other)
        result = rollback.check(other, self.install)
        self.assertTrue(result["ok"])
        self.assertEqual(result["lost"]["total"], 0)
        self.assertIn("nothing would be missing", " ".join(result["lines"]))

    def apply(self, **more):
        return rollback.apply(self.root, self.install, "ROLL BACK", **more)

    def test_going_back_end_to_end(self):
        current_before = everything(self.root)
        settings_before = (settings.folder() / "settings.json").read_bytes() if (settings.folder() / "settings.json").exists() else None
        done = self.apply()
        # the current data and settings were not touched
        self.assertEqual(everything(self.root), current_before)
        self.assertEqual((settings.folder() / "settings.json").read_bytes() if (settings.folder() / "settings.json").exists() else None, settings_before)
        # the data as it was before the upgrade: every file, folder and byte, and not stamped
        restored = Path(done["data"])
        self.assertEqual(everything(restored), self.before)
        self.assertEqual(restored.parent, self.root.parent)
        self.assertNotEqual(restored, self.root)
        # the previous program: new folder next to the installation, every file as it was kept
        program = Path(done["program"])
        self.assertEqual(program.parent, self.install.parent)
        self.assertEqual(program.name, "Rolekeel previous version")
        for name, content in PROGRAM.items():
            self.assertEqual((program / name).read_bytes(), content)
        self.assertTrue(self.install.is_dir())  # the current installation is still there
        # the plain text file and the launcher
        text = Path(done["readme"]).read_text(encoding="utf-8")
        for part in ("WHAT ROLEKEEL DID", "How to undo", str(restored), "was not opened for writing", "delete these two folders"):
            self.assertIn(part, text)
        self.assertIn(f'ROLEKEEL_HOME={restored}', (program / rollback.LAUNCHER).read_text(encoding="utf-8"))
        # a fresh checked copy of the CURRENT data holds what was made after the upgrade
        safety = Path(done["safety"])
        self.assertIn("before-rollback", safety.name)
        with zipfile.ZipFile(safety) as archive:
            self.assertIn("vacancies/omega-new.json", archive.namelist())
            self.assertEqual(archive.read("documents/alpha-analyst/after.md"), b"made after the upgrade")
            listed = json.loads(archive.read(upgrade.MANIFEST))["sha256"]
        self.assertEqual(listed["documents/alpha-analyst/after.md"], hashlib.sha256(b"made after the upgrade").hexdigest())
        # and nothing could have been deleted: the first safety copy is still there
        self.assertTrue(Path(self.result["backup"]).is_file())

    def test_the_restored_folder_is_old_data_the_current_version_can_take_over_again(self):
        done = self.apply()
        restored = Path(done["data"])
        self.assertEqual(upgrade.state(restored), "old")
        with self.assertRaises(WorkspaceError):
            Workspace.open(restored)  # not by a start that asks nothing
        again = upgrade.run(restored)  # roll forward: the usual copy first, then the stamp
        self.assertEqual(again["status"], "upgraded")
        self.assertEqual({k: v for k, v in everything(restored).items() if k != "workspace.json"},
                         {k: v for k, v in self.before.items() if k != "workspace.json"})
        self.assertEqual(len(tracker.records(Workspace.open(restored))), 2)  # the records of before the upgrade

    def test_a_second_rollback_makes_new_folders_and_overwrites_nothing(self):
        first = self.apply()
        second = self.apply()
        self.assertNotEqual(first["data"], second["data"])
        self.assertNotEqual(first["program"], second["program"])
        self.assertEqual(everything(Path(first["data"])), self.before)
        self.assertTrue(Path(first["program"]).is_dir() and Path(second["program"]).is_dir())

    def test_the_words_are_required(self):
        before = all_files(self.tmp)
        for typed in ("", "yes", "roll back", "ROLL BACK NOW"):
            with self.assertRaises(rollback.Refused):
                rollback.apply(self.root, self.install, typed)
        self.assertEqual(all_files(self.tmp), before)

    def test_a_killed_run_leaves_the_current_version_and_data_untouched(self):
        current = everything(self.root)
        for step in ("rollback-after-backup", "rollback-after-data", "rollback-program-unpacked"):
            def die(name, step=step):
                if name == step:
                    raise SystemExit("killed")

            with mock.patch.object(upgrade, "_checkpoint", die), self.assertRaises(SystemExit):
                self.apply()
            self.assertEqual(everything(self.root), current, step)
            names = [p.name for p in self.root.parent.iterdir()] + [p.name for p in self.install.parent.iterdir()]
            self.assertFalse([n for n in names if n.startswith("old-before-upgrade") and not n.endswith(".partial") and step != "rollback-program-unpacked"], (step, names))
            self.assertFalse([n for n in os.listdir(self.install.parent) if n.endswith("previous version")], (step, names))
            self.assertTrue(self.install.is_dir())
        # after the kills a normal run still works and does not trip over what was left
        done = self.apply()
        self.assertEqual(everything(Path(done["data"])), self.before)

    def test_the_log_records_a_rollback_and_never_mistakes_it_for_an_upgrade(self):
        self.apply()
        self.assertEqual(rollback.last_upgrade(self.root)["backup"], self.result["backup"])
        self.assertEqual(upgrade.history()[-1]["state"], "done-rollback")

    # ---------------------------------------------------------------- damaged or missing
    def refused(self, why):
        result = self.check()
        self.assertFalse(result["ok"])
        self.assertIn("NO", " ".join(rollback.report(result)))
        self.assertIn(why, " ".join(result["reasons"]))
        before = all_files(self.tmp)
        with self.assertRaises(rollback.Refused):
            self.apply()
        self.assertEqual(all_files(self.tmp), before)  # nothing made, not even a safety copy

    def test_a_missing_data_copy_refuses(self):
        Path(self.result["backup"]).unlink()
        self.refused("not there any more")

    def test_a_damaged_data_copy_refuses(self):
        path = Path(self.result["backup"])
        with zipfile.ZipFile(path) as source:
            items = [(e, source.read(e)) for e in source.infolist()]
        with zipfile.ZipFile(path, "w") as sink:
            for entry, data in items:
                sink.writestr(entry, data.replace(b"interview", b"offer!!!!") if entry.filename == "tracker.json" else data)
        self.refused("damaged")

    def test_a_truncated_data_copy_refuses(self):
        path = Path(self.result["backup"])
        path.write_bytes(path.read_bytes()[:200])
        self.refused("damaged")

    def test_no_program_copy_refuses(self):
        folder = rollback.program_copy_folder()
        (folder / rollback.PROGRAM_ZIP).unlink()
        (folder / rollback.PROGRAM_MANIFEST).unlink()
        self.refused("No copy of the previous program")

    def test_a_damaged_program_copy_refuses(self):
        archive = rollback.program_copy_folder() / rollback.PROGRAM_ZIP
        data = bytearray(archive.read_bytes())
        data[len(data) // 3] ^= 0xFF
        archive.write_bytes(bytes(data))
        self.refused("damaged or incomplete")

    def test_a_program_copy_whose_list_was_changed_refuses(self):
        path = rollback.program_copy_folder() / rollback.PROGRAM_MANIFEST
        manifest = json.loads(path.read_text(encoding="utf-8"))
        manifest["files"]["setup_rolekeel.py"] = "0" * 64
        path.write_text(json.dumps(manifest), encoding="utf-8")
        self.refused("damaged or incomplete")

    def test_not_running_from_an_installation_refuses(self):
        result = rollback.check(self.root, None)
        self.assertFalse(result["ok"])
        self.assertIn("not running from an installation", " ".join(result["reasons"]))

    def test_data_that_no_upgrade_changed_has_nothing_to_put_back_but_the_program_can_still_be_unpacked(self):
        fresh = Workspace.create(self.tmp / "fresh")
        result = rollback.check(fresh.root, self.install)
        self.assertTrue(result["ok"])
        self.assertIn("not changed by an upgrade", " ".join(result["lines"]))

    def test_data_that_no_upgrade_changed_is_copied_as_it_is_and_the_program_unpacked(self):
        fresh = Workspace.create(self.tmp / "fresh")
        before = all_files(fresh.root)
        done = rollback.apply(fresh.root, self.install, rollback.CONFIRM)
        self.assertEqual(all_files(fresh.root), before)  # the current data is only read
        copy = Path(done["data"])
        self.assertIn("-for-previous-version-", copy.name)
        self.assertEqual(everything(copy), everything(fresh.root))
        self.assertTrue(Path(done["program"], "setup_rolekeel.py").is_file())
        self.assertIn("No upgrade had changed your data", Path(done["readme"]).read_text(encoding="utf-8-sig"))

    # ---------------------------------------------------------------- the command line and the window
    def test_the_command_line_check_and_apply(self):
        code, out, _ = run_cli("--workspace", str(self.root), "rollback", "--check", "--install-dir", str(self.install))
        self.assertEqual(code, 0)
        self.assertIn("YES", out)
        with mock.patch("sys.stdin", io.StringIO("")):  # no terminal
            code, out, err = run_cli("--workspace", str(self.root), "rollback", "--apply", "--install-dir", str(self.install))
        self.assertEqual(code, 2)  # no typed words: not confirmed
        self.assertIn("Not confirmed", err)
        code, out, _ = run_cli("--workspace", str(self.root), "rollback", "--apply", "--confirm", "ROLL BACK",
                               "--install-dir", str(self.install))
        self.assertEqual(code, 0)
        self.assertIn("how to undo it", out.lower())
        code, out, _ = run_cli("--workspace", str(self.root), "rollback", "--check", "--install-dir", str(self.install / "nope" / "x"))
        self.assertEqual(code, 1)
        self.assertIn("NO", out)

    def test_the_command_line_needs_one_of_the_two(self):
        code, _, err = run_cli("--workspace", str(self.root), "rollback")
        self.assertEqual(code, 2)

    def test_the_window_routes_check_and_need_the_confirm_box(self):
        from rolekeel import storage_routes

        class Server:
            workspace = self.current
            confirm = None
            asking = __import__("threading").Lock()
            writing = __import__("threading").RLock()
            job = mock.Mock(snapshot=lambda: {"running": False})

        server = Server()
        with mock.patch.object(rollback, "installed_in", return_value=self.install):
            checked = storage_routes.rollback_check(server, {})
            self.assertTrue(checked["ok"])
            self.assertTrue(checked["text"][0].startswith("YES"))
            server.confirm = lambda question: False  # the person says no
            before = all_files(self.tmp)
            with self.assertRaises(WorkspaceError):
                storage_routes.rollback_apply(server, {})
            self.assertEqual(all_files(self.tmp), before)
            asked = []
            server.confirm = lambda question: asked.append(question) or True
            done = storage_routes.rollback_apply(server, {})
        self.assertIn("nothing is changed or deleted", asked[0])
        self.assertEqual(everything(Path(done["data"])), self.before)


@skipUnless(os.name == "nt", "the installer script is a Windows PowerShell script")
class WindowsInstallerScript(Old):
    """keep-previous-program.ps1 itself, on a fictional installed folder."""
    SCRIPT = REPO / "scripts" / "windows" / "keep-previous-program.ps1"

    def run_script(self, app, version="0.1", kind="script package"):
        return subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-File", str(self.SCRIPT),
                               "-App", str(app), "-Dest", str(rollback.program_copy_folder()), "-Version", version, "-Kind", kind],
                              capture_output=True, text=True)

    def installed(self, name="Programme ü"):
        app = self.tmp / name / "Rolekeel"
        for rel, content in {**PROGRAM, "unins000.exe": b"uninstaller", "runtime/Lib/ünï.txt": b"unicode name"}.items():
            (app / rel).parent.mkdir(parents=True, exist_ok=True)
            (app / rel).write_bytes(content)
        (app / "empty folder").mkdir()
        return app

    def test_the_script_keeps_one_verified_copy_that_the_program_accepts(self):
        app = self.installed()
        before = all_files(app)
        run = self.run_script(app)
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertEqual(all_files(app), before)  # the installed folder is not touched
        copy = rollback.program_copy()
        self.assertTrue(copy["valid"], copy["problem"])
        self.assertEqual((copy["version"], copy["kind"]), ("0.1", "script package"))
        self.assertEqual(copy["files"], len(PROGRAM) + 1)  # the uninstaller is left out, the unicode name is kept
        names = [p.name for p in rollback.program_copy_folder().iterdir()]
        self.assertEqual(sorted(names), ["previous-program.json", "previous-program.zip"])  # no partial or .old left
        install = self.tmp / "apps" / "Rolekeel"
        install.mkdir(parents=True)
        unpacked = rollback.unpack_program(install)
        self.assertEqual((unpacked / "runtime" / "Lib" / "ünï.txt").read_bytes(), b"unicode name")
        self.assertTrue((unpacked / "empty folder").is_dir())
        self.assertFalse((unpacked / "unins000.exe").exists())

    def test_the_next_upgrade_replaces_the_copy_and_a_failure_keeps_the_earlier_one(self):
        self.assertEqual(self.run_script(self.installed()).returncode, 0)
        first = (rollback.program_copy_folder() / rollback.PROGRAM_ZIP).read_bytes()
        second = self.installed("second")
        (second / "newer.txt").write_bytes(b"a file the first one did not have")
        self.assertEqual(self.run_script(second, version="0.2").returncode, 0)
        self.assertEqual(rollback.program_copy()["version"], "0.2")
        self.assertTrue((first != (rollback.program_copy_folder() / rollback.PROGRAM_ZIP).read_bytes()))
        kept = all_files(rollback.program_copy_folder())
        failed = self.run_script(self.tmp / "no such folder", version="0.3")
        self.assertNotEqual(failed.returncode, 0)
        self.assertEqual(all_files(rollback.program_copy_folder()), kept)  # the earlier copy is as it was
        self.assertTrue(rollback.program_copy()["valid"])
