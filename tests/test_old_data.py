"""A data folder written by an earlier version (commit 68139b9, fictional data) opens and works unchanged.

fixtures/data_folder_68139b9.json (file name -> content) was made with that version's own code: an approved application not yet sent, a sent
one, a dismissed vacancy, imported history, a saved search, facts and a removed document."""
import json
import unittest

from helpers import FIXTURES, WorkspaceCase

from rolekeel import approvals, datafolder, discovery, service, tracker
from rolekeel.workspace import Workspace


class DataFromAnEarlierVersion(WorkspaceCase):
    def setUp(self):
        super().setUp()
        root = self.tmp / "old"
        files = json.loads((FIXTURES / "data_folder_68139b9.json").read_text(encoding="utf-8"))
        for name, content in files.items():
            path = root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content.encode("utf-8"))
        for name in ("assessments", "prompts"):  # empty folders of the layout
            (root / name).mkdir(exist_ok=True)
        self.ws = Workspace.open(root, upgrade_old=True)  # what the window does after its question

    def files(self):
        return {p.relative_to(self.ws.root).as_posix(): p.read_bytes() for p in self.ws.root.rglob("*")
                if p.is_file() and p.suffix != ".lock" and p.parts[-2] != "cache"}

    def test_it_opens_and_looking_changes_nothing(self):
        before = self.files()
        overview = service.overview(self.ws)
        self.assertEqual((overview["problems"], overview["damaged"], overview["applications"]), ([], [], 3))
        service.daily_list(self.ws)
        service.vacancies(self.ws)
        service.applications(self.ws)
        service.statistics(self.ws)
        for vacancy_id in self.ws.vacancy_ids():
            service.vacancy_detail(self.ws, vacancy_id)
            service.approval_review(self.ws, vacancy_id)
        self.assertEqual(self.files(), before)

    def test_what_was_approved_sent_and_dismissed_still_counts(self):
        self.assertTrue(service.vacancy_detail(self.ws, "approved-open")["approved"])
        self.assertTrue(service.vacancy_detail(self.ws, "sent-one")["submitted"])
        self.assertEqual(service.vacancy_detail(self.ws, "dismissed-one")["dismissed"], "not for me")
        dates = {r["company"]: tracker.applied_date(r) for r in tracker.records(self.ws)}
        self.assertEqual((dates["Dune Retail"], dates["Elm Labs"]), ("", "2026-01-10"))

    def test_it_goes_on_working(self):
        approvals.record_submitted(self.ws, "approved-open")
        self.assertEqual(tracker.records(self.ws)[-1]["status"], "applied")
        discovery.restore(self.ws, "dismissed-one")
        self.assertEqual(service.overview(self.ws)["problems"], [])
        saved = datafolder.backup(self.ws, str(self.tmp / "backups"))
        self.assertTrue(saved.is_file())


if __name__ == "__main__":
    unittest.main()
