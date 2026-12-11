"""Defects found by testing the program end to end. Every company, person and posting here is invented."""
import re
import unittest
from unittest import mock
from pathlib import Path

from helpers import WorkspaceCase

import rolekeel
from rolekeel import cvgen, discovery, places, screening
from rolekeel.rules import compare, geography, needs, other

WEB = Path(rolekeel.__file__).parent / "webui"
HOME = {"location": {"country": "DE", "city": "Leipzig", "relocate": "no"}, "work_authorisation": ["DE"],
        "languages": {"german": "native", "english": "c1"}, "search": {"countries": ["DE"]}}


def job(description="SQL.", **extra):
    return {"company": "Example Works", "title": "Data Analyst", "description": description, **extra}


def asked(description, **profile):
    return compare.requirements(job(description), {**HOME, **profile})


class Window(unittest.TestCase):
    def test_no_function_is_declared_twice(self):
        for script in WEB.glob("*.js"):
            names = re.findall(r"^(?:async )?function\s+(\w+)\s*\(", script.read_text(encoding="utf-8"), re.M)
            self.assertEqual(sorted({n for n in names if names.count(n) > 1}), [], script.name)


class LimitedElsewhere(unittest.TestCase):
    def test_a_location_line_of_other_regions(self):
        for line in ("LATAM", "APAC", "Americas", "LATAM, Canada, USA", "APAC, USA"):
            with self.subTest(line):
                found = job(location=line, arrangement="remote")
                self.assertTrue(geography.elsewhere(found, {"DE"}))
                self.assertEqual(screening.assess(found, HOME)["decision"], screening.BLOCKED)
        self.assertFalse(geography.elsewhere(job(location="EMEA, LATAM, USA", arrangement="remote"), {"DE"}))

    def test_the_posting_names_another_region(self):
        for text in ("We are seeking contractors located in LATAM.",
                     "This is a contract for candidates located in LATAM who work in English.",
                     "This role will be based remotely in the Americas region."):
            with self.subTest(text):
                self.assertTrue(geography.elsewhere(job(text, location="Remote", arrangement="remote"), {"DE"}))
        both = job("This role will be based remotely in EMEA or the Americas regions.", arrangement="remote")
        self.assertFalse(geography.elsewhere(both, {"DE"}))

    def test_a_privacy_notice_opens_nothing(self):
        text = ("We are seeking contractors located in LATAM. If you are located in the European Economic Area, "
                "data protection laws give you the right to see your data.")
        self.assertTrue(geography.elsewhere(job(text, location="Remote", arrangement="remote"), {"DE"}))

    def test_a_state_after_the_town(self):
        self.assertEqual(places.named("Berlin, CT"), {"US"})
        self.assertEqual(places.named("Hanover, MA"), {"US"})
        self.assertEqual(places.named("Berlin, DE"), {"DE", "US"})

    def test_work_in_an_office_abroad(self):
        found = screening.assess(job("SQL, 20 Stunden pro Woche im Büro.", location="Wien", country="AT"), HOME)
        self.assertEqual(found["decision"], screening.BLOCKED)


class Reading(unittest.TestCase):
    def test_a_bonus_requires_no_language(self):
        found = other.reasons("Bonus if fluent in French, German, or Dutch.", {"german": "native"}, {"german"})
        self.assertEqual({severity for severity, _ in found}, {"note"})

    def test_a_change_is_not_shift_work(self):
        self.assertEqual(asked("You will lead a fundamental shift in business operations."), [])

    def test_no_area_made_of_leftover_words(self):
        for text in ("You must help pave the way with experience to scale.",
                     "Candidates: figures may be adjusted based on experience.",
                     "You will grow with experience in if you apply."):
            with self.subTest(text):
                self.assertEqual([n for n in needs.read(job(text)) if n["type"] == "experience_area"], [])

    def test_one_of_the_examples_is_enough(self):
        found = asked("Requirements:\n- Programming (e.g., Python, Java, C++), and SQL", skills=["Python"],
                      background={"experience_complete": True})
        self.assertEqual(sorted((r["status"], r["why"]) for r in found if r["type"] == "skill"),
                         [("met", "you list Python"), ("unmet", "not in your profile: SQL")])

    def test_a_skill_asked_before_still_counts_among_the_examples(self):
        found = asked("Python is required. Programming (e.g., Python, Java, C++) is required.", skills=["Python"],
                      background={"experience_complete": True})
        self.assertEqual({r["status"] for r in found if r["type"] == "skill"}, {"met"})

    def test_permanent_nights_and_the_hours_are_two_questions(self):
        found = asked("Pflegefachkraft ausschließlich für Dauernachtwache, 20 Stunden pro Woche.", employment_types=["part-time"])
        self.assertEqual(len([r for r in found if r["type"] == "hours"]), 2)
        self.assertTrue(any("permanent night" in r["why"] for r in found))

    def test_each_check_once_and_answered_by_a_recorded_fact(self):
        text = ("Nachweis über Masernschutz und erweitertes Führungszeugnis erforderlich. "
                "Ein Führungszeugnis ist vor Arbeitsbeginn vorzulegen.")
        found = [r for r in asked(text, shown_facts=["Erweitertes Führungszeugnis vorhanden"])
                 if r["type"] == "certification"]
        self.assertEqual(sorted((r["why"].split(":")[0], r["status"]) for r in found),
                         [("measles protection", "unknown"), ("your qualifications show it", "met")])


class Facts(WorkspaceCase):
    def test_recorded_papers_reach_screening(self):
        self.ws.facts_path.write_text('[[fact]]\nkind = "qualification"\nname = "Masernschutz nachgewiesen"\n'
                                      'status = "confirmed"\n', encoding="utf-8")
        self.assertEqual(self.ws.profile()["shown_facts"], ["Masernschutz nachgewiesen"])


class Letter(WorkspaceCase):
    def test_a_list_of_countries_is_no_address(self):
        for line in ("Albania, Andorra, Austria, Germany", "Anywhere", "Germany, United Kingdom", "Remote (EMEA)"):
            self.assertEqual(cvgen._letter_place(line), "", line)
        self.assertEqual(cvgen._letter_place("Berlin, Berlin, Germany"), "Berlin, Germany")

    def test_a_board_number_or_address_is_no_reference(self):
        typed = job(requisition_id="REF-7")
        self.assertEqual(cvgen._letter_reference(self.ws, "typed", typed), "REF-7")
        self.assertEqual(cvgen._letter_reference(self.ws, "typed", job(requisition_id="https://example.com/j/7")), "")
        state = {"vacancies": {"fetched": {"source": "jobicy:data"}}}
        with mock.patch.object(discovery, "load", return_value=state):
            self.assertEqual(cvgen._letter_reference(self.ws, "fetched", job(requisition_id="159374")), "")

    def test_a_title_the_board_cut(self):
        long = "Senior Full-Stack Developer for Payment Platforms - Java and Vue.js I Remote wit"
        self.assertEqual(cvgen._letter_title(job() | {"title": long}),
                         "Senior Full-Stack Developer for Payment Platforms - Java and Vue.js")
        cut = "Coordinator for Warehouse Robotics Rollouts and Continuous Improvement Programmes"[:80]
        found = {"title": cut, "url": "https://himalayas.app/companies/example/jobs/x"}
        self.assertIn("[Your own words", cvgen._letter_title(found))


if __name__ == "__main__":
    unittest.main()
