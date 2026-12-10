"""CV templates, the cover letter skeleton, follow-up figures and skill fit. All people and employers are fictional."""
import unittest
import zipfile
from datetime import date
from xml.dom.minidom import parseString

from helpers import WorkspaceCase

from rolekeel import analytics, cvgen, documents, service, skills, storage
from rolekeel.schema import WorkspaceError

DAY = date(2026, 12, 10)


class Documents(WorkspaceCase):
    def test_every_template_and_paper_gives_a_readable_document_with_real_styles(self):
        for template in cvgen.TEMPLATES:
            for paper in cvgen.PAPERS:
                result = cvgen.write(self.ws, self.CHOSEN, replace=True, template=template, paper=paper)
                path = self.ws.root / result["file"]
                with zipfile.ZipFile(path) as archive:
                    for name in archive.namelist():
                        parseString(archive.read(name))
                    body = archive.read("word/document.xml").decode()
                self.assertIn('w:val="Heading1"', body)
                self.assertIn('w:val="ListBullet"', body)
                text = documents.read(path)[0]
                self.assertIn("Built a weekly sales dashboard in Power BI.", text)
                self.assertNotIn("•", text)  # bullets are list numbering, not typed characters
                self.assertEqual(result["check"]["problems"], [])

    def test_a_long_heading_puts_its_period_on_its_own_line(self):
        text = storage.read_user_text(self.ws.facts_path)
        text += ('\n[[fact]]\nkind = "project"\nname = "' + "A very long project name " * 4 + '"\nstatus = "confirmed"\n'
                 'start = "2025-01"\nend = "2025-06"\n')
        storage.write_text(self.ws.facts_path, text)
        result = cvgen.write(self.ws, self.CHOSEN)
        lines = documents.read(self.ws.root / result["file"])[0].splitlines()
        self.assertIn("Jan 2025 \u2013 Jun 2025", lines)

    def test_unknown_template_or_paper_writes_nothing(self):
        for options in ({"template": "fancy"}, {"paper": "a5"}):
            with self.assertRaises(WorkspaceError):
                cvgen.write(self.ws, self.CHOSEN, replace=True, **options)
        self.assertFalse((self.ws.documents / self.CHOSEN / "cv-draft.docx").exists())
        self.assertEqual(cvgen.paper_for({"location": {"country": "US"}}), "letter")

    def test_requirements_without_evidence_are_reported_and_never_written(self):
        service.add_vacancy(self.ws, {"company": "Acme", "title": "Analyst", "description": "SQL and Docker daily."})
        storage.write_text(self.ws.profile_path,
                           storage.read_user_text(self.ws.profile_path).replace('"Git"]', '"Git", "Docker"]'))
        result = cvgen.write(self.ws, "acme-analyst")
        rows = {r["requirement"]: r for r in result["requirements"]}
        self.assertEqual((rows["SQL"]["status"], rows["Docker"]["status"]), ("in_cv", "profile_only"))
        self.assertIn("SQL", rows["SQL"]["facts"])
        self.assertNotIn("Docker", documents.read(self.ws.root / result["file"])[0])
        self.assertTrue(any("Docker" in line for line in result["report"]))

    def test_projects_are_limited_but_never_the_ones_with_a_named_skill(self):
        text = storage.read_user_text(self.ws.facts_path)
        for number in range(7):
            skill = "SQL" if number > 4 else "painting"
            text += (f'\n[[fact]]\nkind = "project"\nname = "Project {number}"\nstatus = "confirmed"\n'
                     f'details = ["Did {skill}."]\n')
        storage.write_text(self.ws.facts_path, text)
        draft = cvgen.build(self.ws, self.CHOSEN)
        shown = [e["line"] for title, entries in draft["sections"] if title == "Projects" for e in entries]
        self.assertTrue({"Project 5", "Project 6"} <= set(shown))
        self.assertEqual(len(shown) + len(draft["left_out"]), 7)

    def test_the_letter_holds_only_facts_and_blocks_approval_until_completed(self):
        result = cvgen.write_letter(self.ws, self.CHOSEN, today=DAY)
        text = documents.read(self.ws.root / result["file"])[0]
        self.assertIn("10 December 2026", text)
        self.assertIn("Data Assistant", text)
        self.assertIn(cvgen.LETTER_BLANK, text)
        self.assertTrue(any("placeholder" in p for p in result["check"]["problems"]))
        with self.assertRaises(WorkspaceError):
            cvgen.write_letter(self.ws, self.CHOSEN)


def row(number, status="applied", source="", answered="", applied="2026-10-01"):
    history = [{"date": applied, "status": "applied"}]
    if status != "applied":
        history.append({"date": answered, "status": status})
    return {"id": str(number), "company": "A", "title": "B", "status": status, "source": source, "history": history}


class Figures(unittest.TestCase):
    def test_response_times_skip_undated_and_need_a_sample_for_a_median(self):
        rows = [row(1, "rejected", answered="2026-10-11"), row(2, "rejected"), row(3, "interview", answered="2026-10-05")]
        times = analytics.summary(rows, today=DAY)["response_times"]
        self.assertEqual((times["counted"], times["median_days"], times["shortest"], times["longest"]), (2, None, 4, 10))
        self.assertEqual(analytics.summary(rows * 5, today=DAY)["response_times"]["median_days"], 7)

    def test_source_spellings_that_shorten_twice_still_group(self):
        data = analytics.summary([row(1, source="Indeed - Germany"), row(2, source="Stepstone Deutschland Germany")],
                                 today=DAY)
        self.assertEqual(set(data["response_times"]["by_source"]), set(data["by_source"]))

    def test_stalled_follow_up_and_comparisons_only_with_enough(self):
        few = analytics.summary([row(1), row(2, "interview", answered="2026-10-05")], today=DAY)
        self.assertEqual([p["id"] for p in few["stalled"]], ["2"])
        self.assertTrue(any("too few to compare" in line for line in few["recommendations"]))
        rows = [row(n, "rejected", "Board A", "2026-10-20") for n in range(10)]
        rows += [row(n + 10, source="Board B") for n in range(10)]
        text = "\n".join(analytics.report(analytics.summary(rows, today=DAY)))
        self.assertIn("Board A has 10 responses in 10 applications, Board B has 0 in 10", text)


class Fit(WorkspaceCase):
    def test_fit_counts_by_lane_and_marks_small_samples(self):
        service.add_vacancy(self.ws, {"company": "Acme", "title": "Analyst", "description": "Python and SQL."})
        found = skills.fit(self.ws)
        lane = next(r for r in found["lanes"] if r["lane"] == skills.NO_LANE)
        self.assertFalse(lane["enough"])
        self.assertIn("acme-analyst", [r["id"] for r in found["closest"]])
        data = skills.gaps(self.ws)
        self.assertEqual(data["fit"]["lanes"], found["lanes"])
        self.assertTrue(skills.report(data))

    def test_a_posting_that_names_no_skill_has_no_coverage(self):
        for path in self.ws.vacancies.glob("*.json"):
            path.unlink()
        service.add_vacancy(self.ws, {"company": "Acme", "title": "Helper", "description": "Friendly people."})
        self.assertIsNone(skills.fit(self.ws)["lanes"][0]["coverage"])


if __name__ == "__main__":
    unittest.main()
