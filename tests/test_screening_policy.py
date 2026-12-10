"""The policy table, years per area, one item per term, facts still to be given, and the stored assessments.

Every sentence below is invented for these tests."""
import copy
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

import helpers  # noqa: F401  (puts src on the path)
from rolekeel import cache, screening
from rolekeel.rules import compare

FACTS = {
    "years_experience": 6, "skills": ["SQL", "Excel"], "qualifications": ["BSc Business Informatics"],
    "languages": {"english": "c1", "german": "b2"}, "work_authorisation": ["DE"],
    "location": {"country": "DE", "city": "Munich", "relocate": "no"},
    "background": {"student": "no", "degree_level": "bachelor", "study_fields": ["business informatics"],
                   "experience_complete": True, "licences": [],
                   "experience": {"data analysis": 5, "reporting": 1, "sales": 0}},
}


def run(*lines, profile=FACTS, policy="balanced", **vacancy):
    posting = {"title": "Analyst", "company": "Example", "country": "DE",
               "description": "Requirements\n" + "\n".join(f"- {line}" for line in lines), **vacancy}
    return screening.assess(posting, {**profile, "screening": {"policy": policy}})


def decisions(*lines, **options):
    return [run(*lines, policy=policy, **options)["decision"] for policy in screening.POLICIES]


class PolicyTable(unittest.TestCase):
    def item(self, kind, status, **extra):
        item = {"type": kind, "status": status, "mandatory": True, **extra}
        return [compare.severity(item, policy) for policy in screening.POLICIES]

    def test_every_row(self):
        for kind in ("language", "enrolment", "authorisation", "residence", "licence", "certification"):
            self.assertEqual(self.item(kind, "unmet"), ["block", "block", "block"], kind)
        for kind in ("degree_level", "study_field", "experience_area"):
            self.assertEqual(self.item(kind, "unmet"), ["review", "block", "block"], kind)
            self.assertEqual(self.item(kind, "transferable"), ["note", "review", "review"], kind)
        self.assertEqual(self.item("experience_years", "unmet"), ["note", "review", "block"])
        self.assertEqual(self.item("skill", "unmet"), ["note", "note", "review"])
        self.assertEqual(self.item("experience_years", "unknown"), ["review"] * 3)
        self.assertEqual(self.item("skill", "unknown"), ["review"] * 3)
        self.assertEqual(self.item("degree_level", "met"), [None] * 3)
        self.assertEqual(compare.severity({"type": "skill", "status": "unmet", "mandatory": True}, "flexible", True),
                         "review")

    def test_wished_for_never_counts(self):
        self.assertEqual(self.item("licence", "unmet") and
                         compare.severity({"type": "licence", "status": "unmet", "mandatory": False}, "strict"), None)

    def test_the_three_policies_differ(self):
        self.assertEqual(decisions("You have experience in sales."), ["REVIEW", "BLOCKED", "BLOCKED"])
        self.assertEqual(decisions("At least 9 years of professional experience."), ["ELIGIBLE", "REVIEW", "BLOCKED"])


class YearsInAnArea(unittest.TestCase):
    def years(self, line, **changes):
        profile = copy.deepcopy(FACTS)
        profile.update(changes)
        return [(r["type"], r["status"]) for r in run(line, profile=profile)["requirements"]
                if r["type"].startswith("experience")]

    def test_the_area_years_count_not_the_total(self):
        self.assertEqual(self.years("At least 4 years of experience in reporting."), [("experience_years", "unmet")])
        self.assertEqual(self.years("At least 4 years of experience in data analysis."), [("experience_years", "met")])

    def test_one_of_a_choice_is_enough(self):
        self.assertEqual(self.years("At least 4 years of experience in reporting or data analysis."),
                         [("experience_years", "met")])

    def test_none_in_the_area_is_one_item_about_the_area(self):
        self.assertEqual(self.years("At least 3 years of experience in sales."), [("experience_area", "unmet")])

    def test_without_a_total_the_largest_area_is_a_lower_bound_and_areas_are_not_added(self):
        self.assertEqual(self.years("At least 5 years of professional experience.", years_experience=None),
                         [("experience_years", "met")])
        # 5 + 1 years in two areas do not make 8
        self.assertEqual(self.years("At least 8 years of professional experience.", years_experience=None),
                         [("experience_years", "unknown")])


class OneItemPerTerm(unittest.TestCase):
    def test_a_tool_asked_as_experience_is_one_item(self):
        got = [r for r in run("You have SAP experience.", "Good SAP knowledge is required.")["requirements"]
               if "SAP" in r["why"]]
        self.assertEqual(len(got), 1, got)

    def test_words_that_name_no_area_are_not_asked(self):
        for line in ("Erste Berufserfahrung bringst du mit.", "Praxiserfahrung ist erforderlich.",
                     "Du bist neugierig, erste Erfahrungen in diesem Bereich zu sammeln."):
            self.assertEqual([r for r in run(line)["requirements"] if r["type"] == "experience_area"], [], line)


class FactsStillToGive(unittest.TestCase):
    def test_the_profile_key_is_named(self):
        profile = {"location": {"country": "DE"}, "work_authorisation": ["DE"]}
        found = run("You are currently enrolled as a student.", "A driving licence is required.",
                    "At least 3 years of experience.", "Fluent English is required.", profile=profile)
        self.assertEqual(found["waiting_on"], ["background.licences", "background.student", "languages",
                                               "years_experience"])

    def test_nothing_is_waited_for_when_the_facts_are_there(self):
        self.assertEqual(run("A driving licence is required.")["waiting_on"], [])


class OutOfReach(unittest.TestCase):
    def where(self, line, **vacancy):
        return run(line, location="Hamburg", **vacancy)["decision"]

    def test_only_a_stated_presence_excludes(self):
        self.assertEqual(self.where("You work on site with the team."), "BLOCKED")
        self.assertEqual(self.where("You spend 3 days per week in our office, otherwise remote."), "BLOCKED")
        self.assertEqual(self.where("You enjoy working with people."), "REVIEW")


class WhatIsNotAsked(unittest.TestCase):
    def asked(self, *lines, **vacancy):
        return {(r["type"], r["mandatory"]) for r in run(*lines, **vacancy)["requirements"]}

    def test_a_certificate_you_need_not_bring(self):
        self.assertNotIn(("certification", True), self.asked("No medical certificate is required when you are sick."))

    def test_a_certificate_you_must_bring_is_still_asked(self):
        for line in ("An ISO 27001 auditor certification is required.",
                     "A Weiterbildung with an IHK Zertifikat is required."):
            self.assertIn(("certification", True), self.asked(line), line)

    def test_an_advanced_stage_of_studies_asks_for_a_student(self):
        self.assertIn(("enrolment", True), self.asked("Du befindest dich im fortgeschrittenen Studium."))

    def test_the_employer_describing_itself(self):
        got = self.asked("Founded by two PhDs with extensive engineering and business experience.",
                         "Acme is a bootstrapped company with 8 years in market.")
        self.assertEqual({kind for kind, _ in got} & {"study_field", "experience_area", "experience_years"}, set())

    def test_studying_as_one_way_in_among_others(self):
        for line in ("You have a Bachelor or Master (or ongoing studies).",
                     "Du studierst Marketing oder du suchst ein Orientierungspraktikum."):
            self.assertNotIn(("enrolment", True), self.asked(line), line)

    def test_basic_tool_knowledge_is_noted_not_asked_about(self):
        line = "First knowledge of Kafka, e.g. from a course, is expected."
        self.assertEqual(run(line)["decision"], "ELIGIBLE")
        # without a complete list the tool is unknown, and unknown is still a question
        open_list = copy.deepcopy(FACTS)
        del open_list["background"]["experience_complete"]
        self.assertEqual(run(line, profile=open_list)["decision"], "REVIEW")


class WhereAndWhat(unittest.TestCase):
    def test_a_country_written_on_the_location_line_settles_the_permit(self):
        listed = run("You enjoy numbers.", country="", location="Austria, Germany, United Kingdom")
        self.assertEqual(listed["decision"], "ELIGIBLE")
        self.assertEqual(run("You enjoy numbers.", country="", location="Austria, Spain")["decision"], "REVIEW")

    def test_leading_people_you_have_never_led_is_a_question(self):
        profile = copy.deepcopy(FACTS)
        profile["background"]["experience"]["people management"] = 0
        self.assertEqual(run("You enjoy numbers.", profile=profile, title="Teamleiter Reporting")["decision"], "REVIEW")

    def test_unpaid_or_commission_only_is_a_question(self):
        profile = {**FACTS, "employment_types": ["full-time"]}
        self.assertEqual(run("You enjoy numbers.", profile=profile, title="Volunteer Analyst")["decision"], "REVIEW")
        self.assertEqual(run("This is a commission only position.", profile=profile)["decision"], "REVIEW")


class StoredAssessments(unittest.TestCase):
    def test_both_programs_of_one_build_use_the_same_key(self):
        with tempfile.TemporaryDirectory() as folder:
            Path(folder, cache.STAMP).write_text("one build", encoding="utf-8")
            keys = []
            for program in ("Rolekeel.exe", "rolekeel-cli.exe"):
                Path(folder, program).write_bytes(program.encode())
                with mock.patch.object(sys, "frozen", True, create=True), \
                        mock.patch.object(sys, "executable", str(Path(folder, program))):
                    cache.rules_version.cache_clear()
                    keys.append(cache.rules_version())
            cache.rules_version.cache_clear()
        self.assertEqual(keys[0], keys[1])

    def test_threads_saving_together_lose_nothing(self):
        answer = run("A driving licence is required.")
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder, "cache", "assessments.json")
            stores = [cache.Store(path) for _ in range(8)]
            for number, store in enumerate(stores):
                store.replace(str(number), answer)
            threads = [threading.Thread(target=store.save) for store in stores]
            for thread in threads:
                thread.start()
            for thread in threads:
                thread.join()
            fresh = cache.Store(path)
            self.assertEqual([n for n in range(8) if fresh.get(str(n))], list(range(8)))
            self.assertEqual(list(path.parent.glob("*.tmp")), [])


if __name__ == "__main__":
    unittest.main()
