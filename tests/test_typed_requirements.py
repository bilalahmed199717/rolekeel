"""Typed requirements, competitiveness, [background] and the stored assessments. All postings are invented."""
import json
import tomllib
import unittest

from helpers import WorkspaceCase

from rolekeel import approvals, cache, datafolder, screening, service, shortlist
from rolekeel.ai import assessment
from rolekeel.schema import WorkspaceError, check_profile

BASE = {"years_experience": 2, "skills": ["SQL", "Excel"], "qualifications": ["BSc Business Informatics"],
        "work_authorisation": ["DE"], "location": {"country": "DE", "city": "Cologne", "relocate": "no"}}
STATED = {**BASE, "background": {"student": "no", "degree_level": "bachelor", "study_fields": ["business informatics"],
                                 "experience_complete": True, "licences": [],
                                 "experience": {"data analysis": 2, "sql": 2, "sap": 0}}}


def posting(*lines, title="Data Analyst", heading="Requirements", **fields):
    return {"company": "Example", "title": title, "country": "DE", "arrangement": "onsite",
            "description": "\n".join([heading, *("- " + line for line in lines)]), **fields}


def one(vacancy, profile, kind):
    found = [r for r in screening.assess(vacancy, profile)["requirements"] if r["type"] == kind]
    assert found, kind
    return found[0]


class Typed(unittest.TestCase):
    CASES = (("enrolment", "You are currently enrolled in a degree programme."),
             ("degree_level", "A completed master's degree is required."),
             ("study_field", "A degree in nursing."),
             ("experience_area", "You have experience in nursing."),
             ("licence", "A driving licence is required."),
             ("residence", "You must live in Hamburg."))

    def test_a_stated_absence_blocks_and_a_missing_fact_only_asks(self):
        for kind, line in self.CASES:
            with self.subTest(kind=kind):
                found = one(posting(line), STATED, kind)
                self.assertEqual((found["mandatory"], found["status"]), (True, "unmet"), found)
                self.assertIn(found["quote"], posting(line)["description"])
                self.assertEqual(screening.assess(posting(line), STATED)["decision"], screening.BLOCKED)
                silent = {"work_authorisation": ["DE"]}
                self.assertNotEqual(screening.assess(posting(line), silent)["decision"], screening.BLOCKED)

    def test_a_wish_never_changes_the_decision(self):
        for kind, line in self.CASES:
            with self.subTest(kind=kind):
                for vacancy in (posting(line, heading="Nice to have"), posting(line.rstrip(".") + " would be a plus.")):
                    result = screening.assess(vacancy, STATED)
                    self.assertEqual(result["decision"], screening.ELIGIBLE, result["reasons"])
                    self.assertFalse(any(r["mandatory"] for r in result["requirements"]), result["requirements"])

    def test_what_the_employer_offers_or_does_is_not_asked(self):
        vacancy = {**posting("SQL"), "description": "Requirements\n- SQL\nOur benefits:\n- Certification programmes\n"
                                                    "About us\nWe have experience in payroll."}
        self.assertEqual(screening.assess(vacancy, STATED)["decision"], screening.ELIGIBLE)
        for line in ("No previous experience required.", "Your salary is based on your experience.",
                     "You enjoy creating a great customer experience."):
            self.assertEqual(screening.assess(posting(line), STATED)["decision"], screening.ELIGIBLE, line)

    def test_related_experience_is_a_question_not_an_exclusion(self):
        found = one(posting("Experience in data engineering."), STATED, "experience_area")
        self.assertEqual(found["status"], "transferable")
        self.assertEqual(screening.assess(posting("Experience in data engineering."), STATED)["decision"], screening.REVIEW)

    def test_one_missing_skill_never_blocks(self):
        for profile in (BASE, STATED):
            self.assertNotEqual(screening.assess(posting("Kubernetes and Terraform."), profile)["decision"],
                                screening.BLOCKED)

    def test_another_route_to_the_degree_is_a_question(self):
        line = "A master's degree or equivalent practical experience."
        self.assertEqual(one(posting(line), STATED, "degree_level")["status"], "transferable")

    def test_a_degree_given_as_an_example_never_excludes(self):
        line = "Strong research background, e.g. a PhD or publications."
        self.assertNotEqual(screening.assess(posting(line), BASE)["decision"], screening.BLOCKED)
        self.assertNotEqual(screening.assess(posting(line), STATED)["decision"], screening.BLOCKED)

    def test_students(self):
        student = {**STATED, "background": {**STATED["background"], "student": "yes", "degree_level": "school"}}
        self.assertEqual(one(posting("x", title="Werkstudent Data"), student, "enrolment")["status"], "met")
        self.assertEqual(screening.assess(posting("A completed bachelor's degree."), student)["decision"], screening.BLOCKED)

    def test_weekly_hours(self):
        line = "You can work 38 hours per week."
        limited = {**STATED, "search": {"max_hours_per_week": 20}}
        self.assertEqual(screening.assess(posting(line), limited)["decision"], screening.BLOCKED)
        self.assertEqual(screening.assess(posting(line, title="Data Intern"), limited)["decision"], screening.REVIEW)
        self.assertEqual(screening.assess(posting(line), STATED)["decision"], screening.ELIGIBLE)

    def test_every_decision_has_a_reason_of_its_own_kind(self):
        lines = [line for _, line in self.CASES] + ["5 years of experience in data analysis.", "Fluent German required."]
        for policy in screening.POLICIES:
            for line in lines:
                result = screening.assess(posting(line), {**STATED, "screening": {"policy": policy}})
                severities = {severity for severity, _ in result["reasons"]}
                if result["decision"] == screening.BLOCKED:
                    self.assertIn("block", severities)
                elif result["decision"] == screening.REVIEW:
                    self.assertIn("review", severities)

    def test_competitiveness_never_decides(self):
        strong = screening.assess(posting("SQL and Excel.", "Experience in data analysis."), STATED)
        self.assertEqual((strong["decision"], strong["competitiveness"]["level"]), (screening.ELIGIBLE, "strong"))
        senior = screening.assess(posting("SQL.", title="Senior Data Analyst"), {**STATED, "years_experience": 1})
        self.assertEqual((senior["decision"], senior["competitiveness"]["level"]), (screening.ELIGIBLE, "weak"))
        self.assertEqual(screening.assess(posting("You like people."), STATED)["competitiveness"]["level"], "unknown")


class Background(unittest.TestCase):
    def test_it_is_checked(self):
        check_profile(STATED)
        for wrong in ({"student": "maybe"}, {"graduation": "2027"}, {"degree_level": "phd"}, {"study_fields": "law"},
                      {"experience_complete": "yes"}, {"experience": {"sql": "2"}}, {"experience": ["sql"]},
                      {"licence": []}):
            with self.subTest(wrong=wrong), self.assertRaises(WorkspaceError):
                check_profile({"background": wrong})

    def test_it_is_never_sent_to_a_model(self):
        vacancy = {**posting("SQL"), "id": "v1"}
        prompt = assessment.build_prompt(vacancy, STATED)
        for word in ("background", "study_fields", "experience_complete", "degree_level"):
            self.assertNotIn(word, prompt)


class Stored(WorkspaceCase):
    def path(self):
        return self.ws.root / cache.FOLDER / cache.NAME

    def test_lists_keep_answers_for_the_next_start_and_approval_reads_them_not(self):
        first = shortlist.build(self.ws)[0]
        data = json.loads(self.path().read_text(encoding="utf-8"))
        self.assertTrue(data["entries"])
        for entry in data["entries"].values():  # as if someone had edited the file
            entry["decision"], entry["reasons"] = "BLOCKED", [["block", "from the file"]]
        self.path().write_text(json.dumps(data), encoding="utf-8")
        screening._SEEN.clear()  # a restart
        self.assertEqual(shortlist.build(self.ws)[0], [])
        package = approvals.review(self.ws, self.CHOSEN)
        self.assertNotIn("from the file", package["blockers"])
        self.assertIn(self.CHOSEN, [item["id"] for item in first])

    def test_a_corrupt_file_is_harmless(self):
        first = shortlist.build(self.ws)[0]
        for text in ("{", "[]", '{"format": 1, "entries": []}', '{"format": 1, "entries": {"x": 1}}', "\udcff"):
            self.path().write_text(text, encoding="utf-8", errors="surrogatepass")
            screening._SEEN.clear()
            self.assertEqual(shortlist.build(self.ws)[0], first, text)
            json.loads(self.path().read_text(encoding="utf-8"))
        self.assertTrue(service.vacancies(self.ws)["items"])
        self.assertTrue(service.skill_gaps(self.ws)["postings"])

    def test_the_file_is_no_part_of_an_approval_and_survives_a_backup(self):
        before = approvals.review(self.ws, self.CHOSEN)["digest"]
        shortlist.build(self.ws)
        self.assertEqual(approvals.review(self.ws, self.CHOSEN)["digest"], before)
        archive = datafolder.backup(self.ws, self.tmp / "backups")
        restored = datafolder.restore(archive, self.tmp / "restored", self.ws.root)
        self.assertEqual(approvals.review(restored, self.CHOSEN)["digest"], before)
        self.assertEqual([i["id"] for i in shortlist.build(restored)[0]], [i["id"] for i in shortlist.build(self.ws)[0]])

    def test_the_guided_setup_keeps_the_background_table(self):
        text = self.ws.profile_path.read_text(encoding="utf-8")
        self.ws.profile_path.write_text(text + '\n[background]\nstudent = "no"\n[background.experience]\n'
                                               '"data analysis" = 2\n"sap" = 0\n', encoding="utf-8")
        service.save_setup(self.ws, service.setup_values(self.ws))
        saved = tomllib.loads(self.ws.profile_path.read_text(encoding="utf-8"))
        self.assertEqual(saved["background"], {"student": "no", "experience": {"data analysis": 2, "sap": 0}})


class FlexibleExperience(unittest.TestCase):
    def test_flexible_asks_where_the_others_exclude_on_an_area(self):
        vacancy = {"title": "Analyst", "description": "Requirements:\n- SAP experience is required"}
        profile = {"background": {"experience": {"sap": 0}, "experience_complete": True}, "languages": {"english": "c1"}}
        got = {p: screening.assess(vacancy, {**profile, "screening": {"policy": p}})["decision"]
               for p in ("flexible", "balanced", "strict")}
        self.assertEqual(got, {"flexible": "REVIEW", "balanced": "BLOCKED", "strict": "BLOCKED"})


if __name__ == "__main__":
    unittest.main()
