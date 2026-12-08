"""Requirement wording added after measuring on real postings. The sentences here are written for the tests."""
import unittest

import helpers  # noqa: F401  (puts src/ on the path)

from rolekeel import places, screening
from rolekeel.rules.common import sentences

STUDENT = {"name": "Test", "years_experience": 1, "qualifications": ["BSc Computer Science"],
           "work_authorisation": ["DE"], "location": {"country": "DE", "relocate": "maybe"},
           "languages": {"english": "c1", "german": "none"}}
ABROAD = {**STUDENT, "work_authorisation": ["IN"], "location": {"country": "IN", "relocate": "no"}}


def decide(profile, description="", **vacancy):
    return screening.assess({"company": "Acme", "title": "Analyst", "description": description, "country": "DE",
                             **vacancy}, profile)


def blocked(profile, description="", **vacancy):
    return decide(profile, description, **vacancy)["decision"] == screening.BLOCKED


class German(unittest.TestCase):
    def test_plain_demands(self):
        for text in ("Du sprichst und schreibst sehr gut Deutsch.", "Sie beherrschen die deutsche Sprache sicher.",
                     "Du sprichst Deutsch auf muttersprachlichem Niveau bzw. mindestens C1.",
                     "Full working proficiency in German.", "C1 level in both English and German.",
                     "We hire a Support Agent (German speaker)."):
            self.assertTrue(blocked(STUDENT, text), text)

    def test_not_a_demand(self):
        for text in ("Du sprichst Englisch, Deutsch ist ein Plus.", "We serve German-speaking markets.",
                     "Ideally you are a German speaker."):
            self.assertFalse(blocked(STUDENT, text), text)

    def test_abbreviations_do_not_split_a_sentence(self):
        self.assertEqual(len(sentences("Gehalt ca. 3000 bzw. mehr, inkl. Bonus. Zweiter Satz.")), 2)


class Enrolment(unittest.TestCase):
    TEXT = "You are currently enrolled in a Bachelor's or Master's programme."

    def test_blocks_only_someone_who_is_not_studying(self):
        self.assertTrue(blocked(STUDENT, self.TEXT))
        studying = {**STUDENT, "qualifications": ["BSc Computer Science", "MSc Data Science student"]}
        self.assertFalse(blocked(studying, self.TEXT))
        self.assertFalse(blocked({**STUDENT, "employment_types": ["working-student"]}, "Du studierst Informatik."))

    def test_graduates_welcome_is_only_a_question(self):
        self.assertFalse(blocked(STUDENT, "You are currently enrolled or have recently graduated."))
        self.assertFalse(blocked(STUDENT, "Our employees are enrolled in a pension plan."))


class Places(unittest.TestCase):
    def test_remote_limited_to_places_without_you(self):
        for line in ("Germany, Remote", "Remote | Europe", "Home based - EMEA"):
            self.assertTrue(blocked(ABROAD, arrangement="remote", location=line), line)
        for line in ("Remote", "Remote - Worldwide", "APAC, Remote", "Remote, India", "Remote, Smalltown"):
            self.assertFalse(blocked(ABROAD, arrangement="remote", location=line), line)

    def test_a_remote_line_that_includes_you_is_not_a_question(self):
        result = decide(STUDENT, arrangement="remote", location="Germany (Remote)")
        self.assertEqual(result["decision"], screening.ELIGIBLE, result["reasons"])

    def test_a_region_alone_stays_a_question(self):
        self.assertEqual(decide(STUDENT, arrangement="remote", location="Home based - EMEA")["decision"], screening.REVIEW)

    def test_regions_are_read_generously(self):
        self.assertIn("CH", places.restriction("Remote, EU"))
        self.assertEqual(places.restriction("Remote, Anywhere"), set())

    def test_right_to_work_that_is_not_yours(self):
        self.assertTrue(blocked(STUDENT, "You must have the right to work full-time in Australia.", country="AU"))
        self.assertFalse(blocked(STUDENT, "You must have the right to work in Germany or Austria."))
        self.assertFalse(blocked(STUDENT, "The right to work in Australia is preferred.", country="AU"))


class Experience(unittest.TestCase):
    TEXT = "About us\nWe have 20 years in the market.\nWhat you bring\n- 5+ years of experience with data pipelines\n"
    CHOICE = {**STUDENT, "screening": {"experience_shortfall": "block"}}

    def test_a_requirements_section_makes_it_mandatory_when_you_choose_exclusion(self):
        self.assertTrue(blocked(self.CHOICE, self.TEXT))
        self.assertFalse(blocked(STUDENT, self.TEXT))
        self.assertFalse(blocked(self.CHOICE, self.TEXT.replace("What you bring", "Nice to have")))


if __name__ == "__main__":
    unittest.main()
