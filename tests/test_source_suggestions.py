"""A retired source, adverts given only in part, boards named by posting links, and what is suggested to whom."""
import tempfile
import unittest
from datetime import date
from pathlib import Path

import helpers  # noqa: F401  (every test module runs in the sandbox)
from rolekeel import boards, discovery, employers, forms, screening, titles
from rolekeel.schema import WorkspaceError
from rolekeel.workspace import Workspace

NURSE = {"years_experience": 3, "skills": ["nursing"], "location": {"country": "GB"}, "work_authorisation": ["GB"]}


class RetiredNhsJobs(unittest.TestCase):
    """A source saved by an earlier build stays in the file, says why it is not read, and nothing is requested."""

    def workspace(self, folder):
        Path(folder, "sources.toml").write_text('[[source]]\nkind = "nhs-jobs"\nboard = "staff nurse"\n',
                                                encoding="utf-8")
        return Workspace(folder)

    def test_the_saved_source_is_kept_and_never_requested(self):
        def never(*args, **kwargs):
            raise AssertionError("a retired source was requested")

        with tempfile.TemporaryDirectory() as folder:
            ws = self.workspace(folder)
            (source,), lanes = discovery.configuration(ws)
            state = {"schema": 1, "vacancies": {"x": {"source": "nhs-jobs:staff nurse", "status": "open"}}, "sources": {}}
            summary = discovery.run_source(ws, source, lanes, state, {}, date(2026, 12, 11), fetch=never)
            self.assertIn("no longer reads NHS Jobs", summary["error"])
            self.assertEqual(state["vacancies"]["x"]["status"], "open")
            self.assertIn({"kind": "nhs-jobs", "label": "No longer read: nhs-jobs"}, forms.sources(ws)["kinds"])
        self.assertEqual(boards.check_one("nhs-jobs", "staff nurse", "C1", get=never)[0], boards.UNVERIFIED)
        with self.assertRaisesRegex(boards.SourceError, "no longer reads"):
            boards.fetch("nhs-jobs", "staff nurse", get=never)

    def test_it_is_neither_offered_nor_added(self):
        self.assertNotIn("nhs-jobs", boards.KINDS)
        with self.assertRaisesRegex(WorkspaceError, "by hand"):
            forms.detect_source("https://www.jobs.nhs.uk/candidate/search/results?keyword=nurse")

    def test_an_advert_stored_in_part_is_still_never_eligible(self):
        job = {"title": "Staff Nurse", "company": "Example Trust", "country": "GB",
               "description": "We are looking for a nurse to join ...\n" + boards.SUMMARY_ONLY}
        self.assertEqual(screening.assess(job, NURSE)["decision"], screening.REVIEW)


class Boards(unittest.TestCase):
    def test_workable_lists_a_job_once_for_all_its_places(self):
        item = {"title": "Nurse", "shortcode": "AB", "description": "x", "url": "https://apply.workable.com/j/AB"}
        (job,) = boards.parse("workable", "a", {"name": "A", "jobs": [
            {**item, "city": "Hudson", "country": "United States"}, {**item, "city": "Leeds", "country": "United Kingdom"}]})
        self.assertEqual(job["location"], "Hudson, United States; Leeds, United Kingdom")
        self.assertNotIn("country", job)

    def test_recruitee_says_what_a_refusal_means(self):
        def get(url, timeout):
            if url.endswith("robots.txt"):
                return b""
            raise boards.SourceError("The source answered 401.", "refused")

        with self.assertRaisesRegex(boards.SourceError, "token"):
            boards.fetch("recruitee", "acme", get=get)

    def test_addresses(self):
        self.assertEqual(forms.detect_source("https://acme.workable.com/jobs/1"), {"kind": "workable", "board": "acme"})
        with self.assertRaisesRegex(WorkspaceError, "does not name the employer"):
            forms.detect_source("https://apply.workable.com/j/F4ED9607F0")

    def test_a_german_employer_name_matches_its_board_address(self):
        job = {"url": "https://mueller.jobs.personio.de/job/1"}
        self.assertEqual(employers._careers(job, "Müller GmbH")["board"], "mueller")


class Suggestions(unittest.TestCase):
    def suggest(self, title, country="United Kingdom"):
        with tempfile.TemporaryDirectory() as folder:
            Path(folder, "sources.toml").write_text(f'[target]\ntitles = ["{title}"]\ncountries = ["{country}"]\n',
                                                    encoding="utf-8")
            return [s["kind"] for s in discovery.suggest_sources(Workspace(folder))]

    def test_remote_boards_are_not_suggested_for_work_on_the_spot(self):
        self.assertEqual(self.suggest("nurse"), [])
        self.assertEqual(self.suggest("data analyst"), ["himalayas", "remotive", "remoteok"])

    def test_students_are_also_offered_their_field(self):
        found = [s["title"] for s in titles.suggest({"skills": ["marketing"], "employment_types": ["internship"]})]
        self.assertIn("Marketing Intern", found)
        self.assertTrue(titles.words_match("Marketing Intern", "Pflichtpraktikum Marketing (m/w/d)"))

    def test_communication_with_stakeholders_is_not_public_relations(self):
        self.assertNotIn("PR Manager", [s["title"] for s in titles.suggest({"skills": ["stakeholder communication"]})])
        self.assertEqual(titles.suggest({"skills": ["customer care"]}), [])
        self.assertTrue(titles.words_match("data analyst", "Praktikum Data Analytics"))


if __name__ == "__main__":
    unittest.main()
