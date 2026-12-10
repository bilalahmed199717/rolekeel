"""NHS Jobs, adverts given only in part, boards named by posting links, and what is suggested to whom."""
import tempfile
import unittest
from pathlib import Path

from rolekeel import boards, discovery, employers, forms, screening, titles
from rolekeel.schema import WorkspaceError
from rolekeel.workspace import Workspace

NHS = b"""<?xml version='1.0' encoding='UTF-8'?><nhsJobs><vacancyDetails><id>1</id><reference>C1-26-1</reference>
<title>Staff Nurse</title><description>We are looking for a nurse to join ...</description><employer>Example Trust</employer>
<type>Fixed-Term</type><salary>30000</salary><closeDate>2027-01-05</closeDate><postDate>2026-12-08T15:10:49.9</postDate>
<url>https://www.jobs.nhs.uk/candidate/jobadvert/C1-26-1</url><locations><location>Leeds, LS1 1AA</location>
<location>York, YO1 1AA</location></locations></vacancyDetails></nhsJobs>"""
NURSE = {"years_experience": 3, "skills": ["nursing"], "location": {"country": "GB"}, "work_authorisation": ["GB"]}


class NhsJobs(unittest.TestCase):
    def fetch(self):
        asked = []
        found = boards.fetch("nhs-jobs", "staff nurse", get=lambda url, timeout: asked.append(url) or NHS)
        return asked, found

    def test_reading(self):
        asked, (job,) = self.fetch()
        self.assertIn("keyword=staff%20nurse", asked[0])
        self.assertEqual((job["country"], job["requisition_id"], job["expires"], job["published"], job["employment_type"]),
                         ("GB", "C1-26-1", "2027-01-05", "2026-12-08", "temporary"))
        self.assertEqual(job["location"], "Leeds, LS1 1AA; York, YO1 1AA")
        self.assertIn(boards.SUMMARY_ONLY, job["description"])

    def test_an_advert_given_in_part_is_never_eligible(self):
        job = {k: v for k, v in self.fetch()[1][0].items() if k not in boards.META}
        self.assertEqual(screening.assess(job, NURSE)["decision"], screening.REVIEW)

    def test_one_advert_is_asked_for_by_its_reference(self):
        asked = []
        get = lambda url, timeout: asked.append(url) or NHS
        self.assertEqual(boards.check_one("nhs-jobs", "staff nurse", "C1-26-1", get=get)[0], boards.OPEN)
        self.assertIn("jobReference=C1-26-1", asked[0])
        self.assertEqual(boards.check_one("nhs-jobs", "staff nurse", "C9-26-9", get=get)[0], boards.UNVERIFIED)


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
        for address, found in (("https://acme.workable.com/jobs/1", {"kind": "workable", "board": "acme"}),
                               ("https://www.jobs.nhs.uk/candidate/search/results?keyword=staff%20nurse",
                                {"kind": "nhs-jobs", "board": "staff nurse"})):
            self.assertEqual(forms.detect_source(address), found)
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
        self.assertEqual(self.suggest("nurse"), ["nhs-jobs"])
        self.assertEqual(self.suggest("data analyst"), ["nhs-jobs", "himalayas"])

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
