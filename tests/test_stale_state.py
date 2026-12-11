"""The window is told when what it shows is out of date, an approval that no longer counts above all."""
import unittest

from helpers import WorkspaceCase
from test_app import Served

from rolekeel import approvals, service


class Stamps(WorkspaceCase):
    def approve(self):
        package = approvals.review(self.ws, self.CHOSEN)
        approvals.approve(self.ws, self.CHOSEN, package["line"], simulated=True)

    def test_a_changed_document_changes_the_stamp_and_ends_the_approval(self):
        self.approve()
        memo = {}
        before = service.stamp(self.ws, self.CHOSEN, memo)
        self.assertEqual(service.stamp(self.ws, self.CHOSEN, memo), before)
        self.assertTrue(service.vacancy_detail(self.ws, self.CHOSEN)["approved"])
        cv = self.ws.documents / self.CHOSEN / "cv.md"
        cv.write_bytes(cv.read_bytes() + b"\n- Late edit\n")
        self.assertNotEqual(service.stamp(self.ws, self.CHOSEN, memo), before)
        self.assertFalse(service.vacancy_detail(self.ws, self.CHOSEN)["approved"])

    def test_a_damaged_record_changes_the_stamp_instead_of_failing(self):
        before = service.stamp(self.ws, self.CHOSEN)
        (self.ws.vacancies / f"{self.CHOSEN}.json").write_text("{", encoding="utf-8")
        self.assertNotEqual(service.stamp(self.ws, self.CHOSEN), before)

    def test_the_shortcut_files_do_not_count(self):
        before = service.stamp(self.ws)
        service.daily_list(self.ws)  # writes the cache
        (self.ws.root / "app.json").write_text("{}", encoding="utf-8")
        self.assertEqual(service.stamp(self.ws), before)
        (self.ws.root / "profile.toml").write_bytes((self.ws.root / "profile.toml").read_bytes() + b"\n")
        self.assertNotEqual(service.stamp(self.ws), before)


class OverTheWindow(Served):
    def test_the_stamp_needs_the_secret_and_follows_a_new_file(self):
        path = f"/api/stamp?id={self.CHOSEN}"
        self.assertEqual(self.request("GET", path, token=None)[0], 401)
        before = self.request("GET", path)[1]["stamp"]
        (self.ws.documents / self.CHOSEN / "note.txt").write_text("more", encoding="utf-8")
        self.assertNotEqual(self.request("GET", path)[1]["stamp"], before)


if __name__ == "__main__":
    unittest.main()
