"""Damaged records and their recovery, rolling copies, earlier application dates and the order of a status history.
Fictional data in temporary folders only."""
import contextlib
import io
import tempfile
import unittest
import zipfile
from datetime import date, timedelta
from pathlib import Path

from helpers import WorkspaceCase
from test_app import Served

from rolekeel import analytics, approvals, appstate, cli, datafolder, discovery, followups, history, recovery, service, settings, storage, tracker
from rolekeel.schema import WorkspaceError
from rolekeel.workspace import Workspace


def ago(days):
    return (date.today() - timedelta(days=days)).isoformat()


class Records(WorkspaceCase):
    DEMO = False

    def setUp(self):
        super().setUp()
        self.add("one", "Alder Analytics")

    def add(self, vacancy_id, company):
        self.ws.add_vacancy(vacancy_id, {"company": company, "title": "Data Analyst", "country": "DE",
                                         "description": "We need SQL and English."})
        storage.write_text(self.ws.documents / vacancy_id / "cv.md", "Jonas Testfall\nSQL reporting.\n")

    def approve(self, vacancy_id="one"):
        package = approvals.review(self.ws, vacancy_id)
        answers = {key: "checked on the posting" for key, _ in package["conditions"]}
        return approvals.approve(self.ws, vacancy_id, package["line"], answers=answers)

    def names(self):
        return [item["name"] for item in recovery.problems(self.ws)]


DAMAGE = {"zero bytes": b"", "cut off": b'{"schema": 1, "vaca', "wrong shape": b'{"vacancies": [], "sources": 3}',
          "a list": b"[1, 2]", "not text": b"\xff\xfe\x00"}


class SearchRecords(Records):
    def setUp(self):
        super().setUp()
        discovery.dismiss(self.ws, "one", "not for me")
        self.path = self.ws.root / "discovery.json"

    def test_every_kind_of_damage_keeps_the_screens_and_refuses_writes(self):
        for kind, data in DAMAGE.items():
            with self.subTest(kind):
                self.path.write_bytes(data)
                self.assertEqual(self.names(), ["discovery.json"])
                overview = service.overview(self.ws)
                self.assertTrue(any("discovery.json" in p and "lost" in p for p in overview["problems"]))
                service.daily_list(self.ws)
                service.vacancies(self.ws)
                service.source_overview(self.ws)
                self.assertEqual(service.vacancy_detail(self.ws, "one")["dismissed"], "not for me")  # the last good copy
                self.assertTrue(any("discovery.json" in b for b in approvals.review(self.ws, "one")["blockers"]))
                for write in (lambda: discovery.dismiss(self.ws, "one"), lambda: discovery.restore(self.ws, "one"),
                              lambda: discovery.record_observation(self.ws, "one", discovery.CLOSED),
                              lambda: discovery.verify(self.ws, ["one"]), lambda: discovery.keep(self.ws, ["x"]),
                              lambda: discovery.run(self.ws, [], [])):
                    with self.assertRaisesRegex(WorkspaceError, "discovery.json is damaged"):
                        write()
                self.assertEqual(self.path.read_bytes(), data)  # looking and refusing changed nothing

    def test_recovery_keeps_the_damaged_file_and_restores_the_copy(self):
        self.path.write_bytes(b"{bad")
        done = recovery.recover(self.ws, "discovery.json")
        self.assertEqual((self.ws.root / done["moved_to"]).read_bytes(), b"{bad")
        self.assertEqual(discovery.load(self.ws, strict=True)["vacancies"]["one"]["dismissed"], "not for me")
        self.assertEqual(self.names(), [])
        with self.assertRaisesRegex(WorkspaceError, "not damaged"):
            recovery.recover(self.ws, "discovery.json")

    def test_without_a_copy_it_starts_empty_and_says_so(self):
        for copy in (self.ws.root / "last-good").glob("discovery.json*"):
            copy.unlink()
        self.path.write_bytes(b"")
        self.assertIn("starts empty", recovery.problems(self.ws)[0]["message"])
        recovery.recover(self.ws, "discovery.json")
        self.assertEqual(discovery.load(self.ws, strict=True)["vacancies"], {})
        self.assertEqual(self.names(), [])


class Ledger(Records):
    def setUp(self):
        super().setUp()
        self.add("two", "Birch Systems")
        self.approve("two")
        approvals.record_submitted(self.ws, "two")
        self.approve("one")
        self.path = self.ws.approvals_path
        self.good = self.path.read_bytes()

    def test_an_unreadable_ledger_means_nothing_is_approved(self):
        for data in (b"", b"{bad\n", self.good[:-5], self.good + b"[1]\n", b"\xff\n", None):
            with self.subTest(data=data and data[-12:]):
                if data is None:
                    self.path.unlink()
                else:
                    self.path.write_bytes(data)
                detail = service.vacancy_detail(self.ws, "one")
                self.assertFalse(detail["approved"])
                self.assertTrue(any("approvals.jsonl" in b for b in detail["blockers"]))
                self.assertFalse(service.approval_review(self.ws, "one")["approved"])
                for refused in (self.approve, lambda: approvals.record_submitted(self.ws, "one"),
                                lambda: service.remove_document(self.ws, "two", "cv.md")):
                    with self.assertRaises((WorkspaceError, ValueError)):
                        refused()
                self.assertEqual(self.path.read_bytes() if self.path.exists() else None, data)
                self.assertEqual([r["id"] for r in tracker.records(self.ws)], ["two"])

    def test_recovery_brings_back_submissions_but_never_an_approval(self):
        self.path.write_bytes(self.good[:-5])
        recovery.recover(self.ws, "approvals.jsonl")
        self.assertEqual([(r["kind"], r["vacancy"]) for r in approvals.ledger(self.ws)], [("submitted", "two")])
        self.assertFalse(service.vacancy_detail(self.ws, "one")["approved"])
        with self.assertRaisesRegex(WorkspaceError, "Refused"):
            approvals.record_submitted(self.ws, "one")
        with self.assertRaisesRegex(WorkspaceError, "already recorded"):
            approvals.record_submitted(self.ws, "two")
        self.assertEqual(recovery.problems(self.ws), [])
        self.approve("one")
        approvals.record_submitted(self.ws, "one")

    def test_an_emptied_ledger_recovers_once(self):
        self.path.write_bytes(b"")
        recovery.recover(self.ws, "approvals.jsonl")
        self.assertEqual(recovery.problems(self.ws), [])
        self.assertEqual([r["kind"] for r in approvals.ledger(self.ws)], ["submitted"])

    def test_a_ledger_cut_between_two_lines_does_not_revive_a_used_approval(self):
        self.approve("one")
        approvals.record_submitted(self.ws, "one")
        lines = self.path.read_bytes().splitlines(keepends=True)
        self.path.write_bytes(b"".join(lines[:-1]))  # the last "submitted" is gone, its approval is still there
        self.assertFalse(service.vacancy_detail(self.ws, "one")["approved"])
        with self.assertRaisesRegex(WorkspaceError, "lost or changed entries"):
            approvals.record_submitted(self.ws, "one")
        recovery.recover(self.ws, "approvals.jsonl")
        self.assertEqual(sorted(r["vacancy"] for r in approvals.ledger(self.ws)), ["one", "two"])

    def test_a_missing_last_newline_does_not_glue_records_together(self):
        self.path.write_bytes(self.good.rstrip(b"\n"))
        storage.append_jsonl(self.path, {"kind": "approval", "vacancy": "x"})
        self.assertEqual(len(approvals.ledger(self.ws)), len(self.good.splitlines()) + 1)


class OtherRecords(Records):
    def test_history_is_restored_from_the_copy(self):
        tracker.save(self.ws, self.ws.vacancy("one"), "seen")
        before = self.ws.tracker_path.read_bytes()
        for data in (b"", b"[{", b'{"id": 1}', b'[{"history": 5}]', None):
            with self.subTest(data=data):
                if data is None:
                    self.ws.tracker_path.unlink()
                else:
                    self.ws.tracker_path.write_bytes(data)
                self.assertIsNone(tracker.records(self.ws))
                self.assertEqual(self.names(), ["tracker.json"])
                service.overview(self.ws)
                service.vacancies(self.ws)
                service.vacancy_detail(self.ws, "one")
                recovery.recover(self.ws, "tracker.json")
                self.assertEqual(self.ws.tracker_path.read_bytes(), before)

    def test_submissions_missing_from_a_restored_history_are_named(self):
        self.approve()
        approvals.record_submitted(self.ws, "one")
        for copy in (self.ws.root / "last-good").glob("tracker.json*"):
            copy.unlink()
        self.ws.tracker_path.write_bytes(b"x")
        self.assertIn("record them again by hand: one", recovery.recover(self.ws, "tracker.json")["message"])

    def test_settings_files_come_back_only_from_a_copy(self):
        service.save_facts_text(self.ws, '[[fact]]\nkind = "skill"\nname = "SQL"\nstatus = "confirmed"\n')
        self.ws.facts_path.write_bytes(b"[[fact]")
        recovery.recover(self.ws, "facts.toml")
        self.assertIn(b'name = "SQL"', self.ws.facts_path.read_bytes())
        self.ws.profile_path.write_bytes(b"")
        self.assertEqual([(p["name"], p["can_recover"]) for p in recovery.problems(self.ws)], [("profile.toml", False)])
        self.ws.profile_path.write_bytes(b"name = ")
        item = recovery.problems(self.ws)[0]
        self.assertEqual((item["name"], item["can_recover"]), ("profile.toml", False))
        self.assertRegex(item["message"], "line 1, column|end of document")
        with self.assertRaisesRegex(WorkspaceError, "text editor"):
            recovery.recover(self.ws, "profile.toml")
        self.assertEqual(self.ws.profile_path.read_bytes(), b"name = ")

    def test_saved_searches_and_the_marker(self):
        appstate.save_search(self.ws, {"name": "Berlin", "query": {"text": "berlin"}})
        (self.ws.root / "app.json").write_bytes(b"{")
        self.ws.marker_path.write_bytes(b"")
        self.assertEqual(self.names(), ["workspace.json", "app.json"])
        self.assertEqual(len(service.overview(self.ws)["damaged"]), 2)
        for name in ("workspace.json", "app.json"):
            recovery.recover(self.ws, name)
        self.assertFalse(self.ws.is_demo)
        self.assertEqual(appstate.load(self.ws)["searches"][0]["name"], "Berlin")

    def test_damaged_choices_are_shown_from_the_copy_and_not_written_over(self):
        appstate.save_search(self.ws, {"name": "Berlin", "query": {}})
        path = self.ws.root / "app.json"
        path.write_bytes(b"{half")
        self.assertEqual(appstate.load(self.ws)["searches"][0]["name"], "Berlin")
        for write in (lambda: appstate.set_notify(self.ws, {"on": False}),
                      lambda: appstate.save_search(self.ws, {"name": "x", "query": {}}),
                      lambda: appstate.remove_search(self.ws, {"name": "Berlin"})):
            with self.assertRaisesRegex(WorkspaceError, "app.json is damaged"):
                write()
        self.assertEqual(path.read_bytes(), b"{half")

    def test_writing_over_a_damaged_file_keeps_it(self):
        self.ws.facts_path.write_bytes(b"[[half")
        storage.write_text(self.ws.facts_path, "")
        self.assertEqual([p.read_bytes() for p in (self.ws.root / "damaged").iterdir()], [b"[[half"])

    def test_only_known_records_can_be_recovered(self):
        for name in ("../x", "vacancies/one.json", ""):
            with self.assertRaises(WorkspaceError):
                recovery.recover(self.ws, name)


class RollingCopies(Records):
    def test_they_are_bounded_and_only_important_records_have_them(self):
        folder = self.ws.root / "last-good"
        tracker.save(self.ws, self.ws.vacancy("one"), "seen")
        for number in range(1, 10):
            storage.write_text(folder / f"tracker.json.2020-01-0{number}", "[]")
        for path in folder.glob(f"tracker.json.{date.today().isoformat()}"):
            path.unlink()
        before = self.ws.tracker_path.read_bytes()
        for _ in range(3):
            tracker.save(self.ws, self.ws.vacancy("one"), "seen")
        dated = sorted(p.name for p in folder.glob("tracker.json.2*"))
        self.assertEqual(len(dated), storage.KEPT)
        self.assertEqual((folder / dated[-1]).read_bytes(), before)  # how the day began
        self.assertEqual((folder / "tracker.json").read_bytes(), self.ws.tracker_path.read_bytes())
        self.assertEqual({p.name.split(".")[0] for p in folder.iterdir()} - set("tracker workspace".split()), set())


class DataFolder(Records):
    def test_move_backup_and_restore_carry_the_copies_and_what_was_set_aside(self):
        self.addCleanup(settings.save, workspace="", export_folder="")
        discovery.dismiss(self.ws, "one")
        (self.ws.root / "discovery.json").write_bytes(b"{")
        recovery.recover(self.ws, "discovery.json")
        service.remove_document(self.ws, "one", "cv.md")
        service.vacancies(self.ws)  # leaves cache/ behind
        self.assertTrue((self.ws.root / "cache").is_dir())

        def files(root):
            return {p.relative_to(root).as_posix(): p.read_bytes() for p in root.rglob("*")
                    if p.is_file() and p.suffix != ".lock"}

        everything = files(self.ws.root)
        for start in ("last-good/discovery.json", "damaged/discovery.json.", "removed/one/cv.md"):
            self.assertTrue(any(n.startswith(start) for n in everything), start)
        saved = datafolder.backup(self.ws, str(self.tmp / "backups"))
        with zipfile.ZipFile(saved) as archive:
            names = set(archive.namelist()) - {"rolekeel-backup.json"}
        self.assertEqual(names, {n for n in everything if not n.startswith("cache/")})
        self.assertEqual(files(datafolder.switch(self.ws, str(self.tmp / "moved")).root), everything)
        restored = datafolder.restore(saved, str(self.tmp / "restored"))
        self.assertEqual(files(restored.root), {n: everything[n] for n in names})
        self.assertEqual(recovery.problems(restored), [])
        self.assertTrue(datafolder.export_history(restored, str(self.tmp / "export")).is_file())


class SubmissionDates(Records):
    def test_an_earlier_day_is_recorded_and_the_ledger_keeps_the_moment(self):
        self.approve()
        for bad in (ago(-1), "yesterday"):
            with self.assertRaises(WorkspaceError):
                approvals.record_submitted(self.ws, "one", on=bad)
        self.assertEqual(len(approvals.ledger(self.ws)), 1)  # the approval was not used up
        approvals.record_submitted(self.ws, "one", on=ago(30))
        self.assertEqual(tracker.applied_date(tracker.records(self.ws)[0]), ago(30))
        self.assertTrue(approvals.ledger(self.ws)[-1]["at"].startswith(str(date.today().year)))

    def test_a_later_correction_is_noted_and_leaves_the_ledger_alone(self):
        self.approve()
        approvals.record_submitted(self.ws, "one")
        ledger = self.ws.approvals_path.read_bytes()
        service.correct_applied_date(self.ws, "one", ago(20))
        record = tracker.records(self.ws)[0]
        self.assertEqual(tracker.applied_date(record), ago(20))
        self.assertEqual(record["corrections"], [{"date": ago(0), "field": "applied_on", "from": ago(0), "to": ago(20)}])
        self.assertEqual(record["history"][0]["date"], ago(0))
        self.assertEqual(self.ws.approvals_path.read_bytes(), ledger)
        self.assertEqual(service.vacancy_detail(self.ws, "one")["applied_on"], ago(20))
        service.set_status(self.ws, "one", "interview", on=ago(5))
        for bad in (ago(2), ago(-1), ago(20), ""):
            with self.assertRaises(WorkspaceError):
                service.correct_applied_date(self.ws, "one", bad)
        self.add("two", "Birch Systems")
        with self.assertRaisesRegex(WorkspaceError, "No application"):
            service.correct_applied_date(self.ws, "two", ago(1))

    def test_a_corrected_import_survives_taking_the_import_back(self):
        path = self.tmp / "past.csv"
        storage.write_text(path, "company,title,status\nDune Retail,Analyst,applied\n")
        history.run(self.ws, path)
        service.correct_applied_date(self.ws, tracker.records(self.ws)[0]["id"], ago(40))
        self.assertEqual(history.undo(self.ws)[:2], (0, 1))


class StatusOrder(Records):
    def save(self, status, days=0, **more):
        return tracker.save(self.ws, self.ws.vacancy("one"), status, on=ago(days), **more)

    def refused(self, status, days, said):
        before = self.ws.tracker_path.read_bytes()
        with self.assertRaisesRegex(WorkspaceError, said):
            self.save(status, days)
        self.assertEqual(self.ws.tracker_path.read_bytes(), before)

    def test_impossible_entries_are_refused(self):
        self.refused("interview", -1, "future")
        self.save("applied", 20)
        self.refused("interview", 21, "cannot be dated before")
        self.save("rejected", 10)
        self.refused("interview", 5, "reopened")
        self.assertEqual(self.save("offer", 10)["status"], "rejected")  # the same day: the ending stays
        self.save("interview", 15)  # filling in what happened before the rejection
        self.assertEqual(tracker.records(self.ws)[0]["status"], "rejected")
        self.refused("withdrawn", 18, "later step")

    def test_a_reopened_or_mistaken_ending_can_be_said(self):
        self.save("applied", 20)
        self.save("rejected", 10)
        self.assertEqual(self.save("interview", 12, reopened=True)["status"], "interview")
        self.assertEqual(self.save("offer", 1)["status"], "offer")
        self.save("rejected", 1)
        self.refused("interview", 0, "reopened")

    def test_the_application_cannot_follow_its_outcome(self):
        self.save("interview", 5)
        self.refused("applied", 0, "cannot have been sent after")
        self.assertEqual(self.save("applied", 9)["status"], "interview")

    def test_imported_history_stays_as_it_is_and_still_takes_new_entries(self):
        odd = [{"id": "one", "company": "c", "title": "t", "status": "interview", "origin": "imported",
                "history": [{"date": "", "status": "applied"}, {"date": "2999-01-01", "status": "rejected"},
                            {"date": "soon", "status": "interview"}]}]
        storage.write_json(self.ws.tracker_path, odd)
        self.assertEqual(tracker.records(self.ws), odd)
        analytics.summary(tracker.records(self.ws))
        self.save("offer", 1)
        self.assertEqual(tracker.records(self.ws)[0]["history"][:3], odd[0]["history"])


class RecordsInTheWindow(Served):
    def test_recovery_needs_the_window_and_a_yes(self):
        self.own("/api/vacancy/dismiss", {"id": self.CHOSEN})
        path = self.ws.root / "discovery.json"
        path.write_bytes(b"{")
        status, overview, _ = self.request("GET", "/api/overview")
        self.assertEqual((status, [d["name"] for d in overview["damaged"]]), (200, ["discovery.json"]))
        for screen in ("vacancies", "shortlist", f"vacancy?id={self.CHOSEN}", "sources", "skills", "careers",
                       "sources/form", "sources/overview", "discovery/left-out", "stats", "applications"):
            self.assertEqual(self.request("GET", "/api/" + screen)[0], 200, screen)
        body = {"name": "discovery.json"}
        self.assertEqual(self.request("POST", "/api/storage/recover", body=body)[0], 403)
        self.answer = False
        self.assertEqual(self.own("/api/storage/recover", body)[0], 400)
        self.assertEqual(path.read_bytes(), b"{")
        self.answer = True
        self.assertEqual(self.own("/api/storage/recover", body)[0], 200)
        self.assertIn("lost", self.asked[-1])
        self.assertEqual(self.request("GET", "/api/overview")[1]["damaged"], [])

    def test_dates_through_the_window(self):
        review = self.request("GET", f"/api/vacancy/review?id={self.CHOSEN}")[1]
        answers = {q["key"]: "checked it on the posting" for q in review["questions"]}
        self.own("/api/vacancy/approve", {"id": self.CHOSEN, "digest": review["digest"], "word": "APPROVE",
                                          "answers": answers})
        post = lambda path, **body: self.request("POST", path, body={"id": self.CHOSEN, **body})[0]
        self.assertEqual(post("/api/vacancy/submitted", date=ago(8)), 200)
        self.assertEqual(post("/api/vacancy/applied-date", date=ago(9)), 200)
        self.assertEqual(post("/api/vacancy/status", status="rejected", date=ago(3)), 200)
        self.assertEqual(post("/api/vacancy/status", status="interview", date=ago(1)), 400)
        self.assertEqual(post("/api/vacancy/status", status="interview", date=ago(1), reopened=True), 200)


class FollowUpChoices(WorkspaceCase):
    def test_damaged_choices_never_bring_a_reminder_back(self):
        tracker.save(self.ws, {"id": "old", "company": "Example", "title": "Analyst"}, "applied", on=ago(40))
        followups.mark(self.ws, "old", "stop")
        self.assertEqual(service.overview(self.ws)["follow_up"], 0)
        (self.ws.root / "followups.json").write_text("{", encoding="utf-8")
        self.assertEqual(service.overview(self.ws)["follow_up"], 0)
        recovery.recover(self.ws, "followups.json")
        self.assertEqual(service.overview(self.ws)["follow_up"], 0)
        self.assertTrue(followups.load(self.ws)["old"]["stop"])


class CommandLine(unittest.TestCase):
    def test_a_damaged_record_is_listed_and_recovered(self):
        with tempfile.TemporaryDirectory() as folder, contextlib.redirect_stdout(io.StringIO()) as shown:
            root = Path(folder) / "ws"
            cli.main(["init", "--workspace", str(root)])
            (root / "tracker.json").write_text("[", encoding="utf-8")
            cli.main(["recover", "--workspace", str(root)])
            cli.main(["recover", "tracker.json", "--workspace", str(root)])
            self.assertIn("tracker.json recovered", shown.getvalue())
            self.assertEqual(recovery.problems(Workspace.open(str(root))), [])


if __name__ == "__main__":
    unittest.main()
