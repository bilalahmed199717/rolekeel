"""CV tailoring, analytics ranges and career directions. All people and employers are fictional."""
import unittest
from datetime import date

from helpers import WorkspaceCase

from rolekeel import analytics, careers, cvgen, documents, facts, followups, service, skills, storage, tracker
from rolekeel.schema import WorkspaceError

EXTRA = '''
[[fact]]
kind = "qualification"
name = "B.Sc. Computer Science"
organisation = "Example University (fictional)"
status = "confirmed"
start = "2021"
end = "2024"
details = ["Thesis on data cleaning with Python."]

[[fact]]
kind = "project"
name = "Library catalogue"
status = "confirmed"
details = ["Designed the pages.", "Wrote the Docker setup."]
'''


class Tailoring(WorkspaceCase):
    def add(self, ident, title, description, **more):
        service.add_vacancy(self.ws, {"company": "Acme", "title": title, "description": description, **more})
        return ident

    def extend(self, text=EXTRA):
        storage.write_text(self.ws.facts_path, storage.read_user_text(self.ws.facts_path) + text)

    def test_a_degree_is_education_and_leads_for_a_student_posting(self):
        self.extend()
        ident = self.add("acme-working-student-data", "Working Student Data", "You use Python and Docker.")
        draft = cvgen.build(self.ws, ident)
        titles = [title for title, _ in draft["sections"]]
        self.assertNotIn("Qualifications", titles)
        self.assertLess(titles.index("Education"), titles.index("Experience"))
        self.assertLess(titles.index("Projects"), titles.index("Experience") + 2)
        projects = dict(draft["sections"])["Projects"]
        self.assertEqual(projects[0]["details"][0], "Wrote the Docker setup.")

    def test_the_summary_is_only_assembled_from_facts_when_none_is_recorded(self):
        text = storage.read_user_text(self.ws.facts_path)
        start = text.index('[[fact]]\nkind = "summary"')
        storage.write_text(self.ws.facts_path, text[:start] + text[text.index("[[fact]]", start + 5):])
        draft = cvgen.build(self.ws, self.CHOSEN)
        line = dict(draft["sections"])["Profile"][0]["line"]
        self.assertTrue(line.startswith("Data Assistant at Fernlicht Studio (fictional) (2025 – 2026). Skills: "), line)
        self.assertTrue(any("summary" in note for note in draft["notes"]))

    def test_german_posting_gets_german_headings_and_keeps_your_words(self):
        ident = self.add("acme-datenanalyst", "Datenanalyst", "Du arbeitest mit SQL und Python für unser Team. "
                         "Wir bieten dir eine gute Einarbeitung und du bist bei uns willkommen.")
        result = cvgen.write(self.ws, ident)
        text = documents.read(self.ws.root / result["file"])[0]
        self.assertEqual(result["language"], "de")
        self.assertIn("Berufserfahrung", text)
        self.assertIn("Built a weekly sales dashboard in Power BI.", text)
        self.assertEqual(cvgen.build(self.ws, ident, language="en")["language"], "en")

    def test_coverage_separates_work_from_the_skills_list_and_marks_nice_to_have(self):
        ident = self.add("acme-analyst", "Analyst", "Python and Git daily. Tableau is a plus. No Java is required.")
        draft = cvgen.build(self.ws, ident)
        rows = {r["requirement"]: r for r in draft["requirements"]}
        self.assertEqual((rows["Python"]["where"], rows["Git"]["where"]), ("work", "listed"))
        self.assertTrue(rows["Tableau"]["preferred"])
        self.assertNotIn("Java", rows)
        self.assertEqual(draft["coverage"]["listed_only"], ["Git"])
        self.assertTrue(cvgen.report(draft)[0].startswith("Coverage: 2 of 3"))

    def test_ordinary_words_are_not_skills(self):
        words = skills.vocabulary()
        self.assertEqual(skills.mentioned("You excel at helping the rest of the team in R&D.", words), [])
        self.assertEqual(skills.mentioned("Excel, REST and R.", words), ["R", "REST", "Excel"])

    def test_degrees_are_told_from_certificates(self):
        for name in ("M.Sc. Data Science", "Bachelor of Arts", "Master's degree", "Abitur", "BSc Physics",
                     "Diploma in Nursing"):
            self.assertTrue(facts.is_degree(name), name)
        for name in ("Certified Scrum Master", "Master Data Management certificate", "AWS Cloud Practitioner"):
            self.assertFalse(facts.is_degree(name), name)


class Careers(WorkspaceCase):
    def setUp(self):
        super().setUp()
        for path in self.ws.vacancies.glob("*.json"):
            path.unlink()
        for number, wanted in enumerate(("SQL and Tableau", "Python and Tableau", "SQL and Docker",
                                         "SQL, Docker and Kubernetes", "Python and SQL"), start=1):
            service.add_vacancy(self.ws, {"company": f"Acme {number}", "title": "Data Analyst",
                                          "description": f"{wanted}."})

    def test_directions_unlocks_and_steps_come_from_the_postings(self):
        data = careers.recommend(self.ws)
        self.assertTrue(data["enough"])
        self.assertEqual([d["direction"] for d in data["directions"]], ["Data analysis and BI"])
        self.assertEqual((data["unlock"][0]["skill"], data["unlock"][0]["completes"]), ("Tableau", 2))
        self.assertEqual([(r["skill"], r["complete_after"]) for r in data["path"]],
                         [("Tableau", 3), ("Docker", 4)])  # Kubernetes: one posting only, no advice
        self.assertEqual(data["directions"][0]["ready"][0]["missing"], [])
        self.assertEqual({s["kind"] for s in data["steps"]}, {"apply", "learn"})
        self.assertTrue(careers.report(data))

    def test_applied_postings_are_not_suggested_and_few_postings_give_no_learning_advice(self):
        ident = "acme-5-data-analyst"
        tracker.save(self.ws, self.ws.vacancy(ident), "applied")
        data = careers.recommend(self.ws)
        self.assertNotIn(ident, [r["id"] for r in data["directions"][0]["ready"]])
        self.assertEqual(data["directions"][0]["applications"], 2)  # with the demo history's BI Developer
        for path in sorted(self.ws.vacancies.glob("*.json"))[2:]:
            path.unlink()
        data = careers.recommend(self.ws)
        self.assertFalse(data["enough"])
        self.assertNotIn("learn", {s["kind"] for s in data["steps"]})


class Ranges(unittest.TestCase):
    def test_small_groups_have_no_share_and_overlap_is_said(self):
        def row(number, source, answered):
            history = [{"date": "2026-10-01", "status": "applied"}]
            if answered:
                history.append({"date": "2026-10-09", "status": "rejected"})
            return {"id": str(number), "status": history[-1]["status"], "source": source, "history": history}

        rows = [row(n, "Board A", n < 4) for n in range(10)] + [row(n + 10, "Board B", n < 2) for n in range(10)]
        rows.append(row(99, "Board C", True))
        data = analytics.summary(rows, today=date(2026, 12, 10))
        self.assertIsNone(data["by_source"]["Board C"]["response_rate"])
        self.assertEqual(data["by_source"]["Board A"]["response_rate"], 0.4)
        self.assertFalse(data["comparisons"][0]["clear"])
        self.assertTrue(any("may well be chance" in line for line in data["recommendations"]))
        self.assertEqual(data["response_times"]["within"], {"7": 0, "14": 7, "30": 7})
        self.assertEqual(data["funnel"][1], {"stage": "any response", "count": 7, "of_previous": 0.33})
        self.assertEqual(analytics.interval(0, 10)[0], 0.0)



class Evidence(WorkspaceCase):
    add, extend = Tailoring.add, Tailoring.extend

    def test_an_employer_name_and_a_denial_are_not_evidence_of_a_skill(self):
        self.extend('''
[[fact]]
kind = "employment"
name = "Counter Assistant"
organisation = "Docker Bakery (fictional)"
status = "confirmed"
start = "2020-01"
end = "2020-06"
details = ["I have not used Kubernetes.", "Closed the till with no manual errors using Tableau."]
''')
        ident = self.add("acme-operations", "Operations", "Requirements\n- Docker, Kubernetes and Tableau are required.")
        draft = cvgen.build(self.ws, ident)
        rows = {r["requirement"]: r for r in draft["requirements"]}
        self.assertNotIn("Counter Assistant", rows["Docker"]["facts"])
        self.assertEqual(rows["Kubernetes"]["status"], "no_evidence")
        self.assertIn("using Tableau", rows["Tableau"]["evidence"][0])

    def test_conditions_are_shown_with_what_backs_them(self):
        self.extend()
        ident = self.add("acme-analyst", "Analyst", "Requirements\n- A degree in computer science is required.\n"
                         "- 5+ years of experience in logistics required.\n- A full driving licence is required.")
        rows = {r["kind"]: r for r in cvgen.build(self.ws, ident)["conditions"]}
        self.assertEqual((rows["studies"]["support"], rows["studies"]["facts"]), ("shown", ["B.Sc. Computer Science"]))
        self.assertIn(rows["experience"]["support"], ("related", "none"))  # years are never claimed as met
        self.assertEqual((rows["licence"]["support"], rows["licence"]["facts"]), ("none", []))

    def test_dates_are_written_in_the_language_and_the_letter_drops_the_advert_suffix(self):
        self.extend('''
[[fact]]
kind = "employment"
name = "Analyst"
status = "confirmed"
start = "2026-03"
details = ["Wrote SQL reports."]
''')
        ident = self.add("acme-datenanalyst-m-w-d", "Datenanalyst (m/w/d)", "Du arbeitest mit SQL und Python für unser Team und du "
                         "bist bei uns willkommen.")
        result = cvgen.write_letter(self.ws, ident, today=date(2026, 12, 10))
        self.assertIn("(03/2026 – heute)", result["preview"])
        self.assertNotIn("present", result["preview"])
        self.assertNotIn("(m/w/d)", result["preview"])
        self.assertTrue(any("No end date" in note for note in cvgen.build(self.ws, ident)["notes"]))


class Support(WorkspaceCase):
    add, extend = Tailoring.add, Tailoring.extend

    def rows(self, description, facts_text, profile_lines=""):
        self.extend(facts_text)
        path = self.ws.profile_path
        storage.write_text(path, storage.read_user_text(path).replace("skills = [", profile_lines + "skills = [", 1))
        ident = self.add("acme-analyst", "Analyst", description)
        return {r["kind"]: r for r in cvgen.build(self.ws, ident)["conditions"]}

    def test_a_profile_statement_does_not_turn_an_unrelated_entry_into_proof(self):
        rows = self.rows("Requirements\n- A degree in computer science is required.",
                         '\n[[fact]]\nkind = "education"\nname = "Abitur"\nstatus = "confirmed"\n',
                         'qualifications = ["B.Sc. Computer Science"]\n')
        self.assertNotEqual(rows["studies"]["support"], "shown")

    def test_a_lower_language_level_does_not_back_a_higher_one(self):
        path = self.ws.facts_path
        storage.write_text(path, storage.read_user_text(path).replace("English (B2)", "English (B1)"))
        rows = self.rows("Requirements\n- English at C1 level is required.", "")
        self.assertEqual(rows["language"]["support"], "short")


class Reading(unittest.TestCase):
    """Our own logic on hand-built requirements, independent of how screening reads a posting."""

    def test_levels_split_a_shared_sentence_and_ignore_what_they_do_not_know(self):
        words = {"SQL": ["SQL"], "Tableau": ["Tableau"]}
        quote = "SQL is required, ideally Tableau."
        found = skills.levels([{"type": "skill", "mandatory": True, "quote": quote},
                               {"type": "skill", "mandatory": False, "quote": quote},
                               {"type": "something_new", "mandatory": True, "quote": "Tableau"}, {}], words)
        self.assertEqual(found, ({"SQL"}, {"Tableau"}))

    def test_a_terse_german_posting_is_still_german(self):
        self.assertEqual(cvgen.language_of("SQL Kenntnisse erforderlich. Teilzeit möglich."), "de")
        self.assertEqual(cvgen.language_of("Data Clerk (m/w/d). SQL is required."), "en")

    def test_an_office_tool_a_sentence_demands_counts_as_required(self):
        words = skills.vocabulary()
        vacancy = {"title": "Clerk", "description": "Excel is required. We use PowerPoint."}
        self.assertEqual(skills.demand(vacancy, [], words)[2], {"Excel"})


class FollowUps(WorkspaceCase):
    TODAY = date(2026, 12, 10)

    def row(self, ident, applied="2026-10-01", status="applied", note=""):
        return {"id": ident, "company": "Acme", "title": "Analyst", "status": status,
                "history": [{"date": applied, "status": "applied", "note": note}]}

    def test_only_dated_open_applications_are_due_and_refusals_are_kept(self):
        rows = [self.row("old"), self.row("new", "2026-12-08"), self.row("undated", ""),
                self.row("no", note="Do not follow up"), self.row("closed", status="rejected"),
                self.row("done", note="followed up on the phone")]
        found = followups.plan(rows, self.TODAY, 14, {"done": {"sent": ["2026-11-01"]}})
        self.assertEqual([p["id"] for p in found["due"]], ["old"])
        self.assertEqual([p["id"] for p in found["undated"]], ["undated"])
        self.assertEqual([p["id"] for p in found["held"]], ["no", "done"])

    def test_your_choice_is_stored_and_applies_to_the_figures(self):
        tracker.save(self.ws, self.ws.vacancy(self.CHOSEN), "applied", on="2026-10-01")
        due = lambda: [p["id"] for p in service.statistics(self.ws)["follow_up"]]
        self.assertIn(self.CHOSEN, due())
        followups.mark(self.ws, self.CHOSEN, "stop")
        self.assertNotIn(self.CHOSEN, due())
        followups.mark(self.ws, self.CHOSEN, "resume")
        self.assertIn(self.CHOSEN, due())
        followups.mark(self.ws, self.CHOSEN, "done")
        self.assertNotIn(self.CHOSEN, due())
        tracker.save(self.ws, self.ws.vacancy(self.CHOSEN), "interview", on="2026-10-05")
        stalled = lambda: [p["id"] for p in service.statistics(self.ws)["stalled"]]
        followups.mark(self.ws, self.CHOSEN, "stop")
        self.assertNotIn(self.CHOSEN, stalled())
        with self.assertRaises(WorkspaceError):
            followups.mark(self.ws, "nothing-here", "stop")
        storage.write_text(self.ws.root / followups.FILE, "{broken")
        with self.assertRaises(WorkspaceError):
            service.statistics(self.ws)


class Honesty(unittest.TestCase):
    def test_what_the_figures_leave_out_is_said(self):
        rows = [{"id": "a", "status": "applied", "origin": "imported", "history": [{"date": "", "status": "applied"}]},
                {"id": "b", "status": "withdrawn", "history": [{"date": "2026-10-01", "status": "withdrawn"}]}]
        data = analytics.summary(rows, today=date(2026, 12, 10))
        self.assertEqual(data["overall"]["applications"], 1)
        text = " ".join(data["caveats"])
        for words in ("no application date", "own import", "not counted", "not a pattern"):
            self.assertIn(words, text)


if __name__ == "__main__":
    unittest.main()
