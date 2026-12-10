import json
import unittest

from helpers import FIXTURES

from rolekeel import screening

CORPUS = json.loads((FIXTURES / "german_requirements.json").read_text(encoding="utf-8"))
CLEARS = ("not_required", "not_mentioned", "preferred")


def german(text):
    return screening.classify_german(text)[0]


class GermanWording(unittest.TestCase):
    def test_mandatory_wording(self):
        for text in CORPUS["mandatory"]:
            with self.subTest(text=text):
                self.assertEqual(german(text), "mandatory")

    def test_optional_negated_or_either_language_is_never_mandatory(self):
        for text in CORPUS["never_mandatory"]:
            with self.subTest(text=text):
                self.assertNotEqual(german(text), "mandatory")

    def test_exact_classes(self):
        for status in ("preferred", "not_required", "ambiguous"):
            for text in CORPUS[status]:
                with self.subTest(status=status, text=text):
                    self.assertEqual(german(text), status)

    def test_unclear_wording_never_clears_a_vacancy(self):
        for text in CORPUS["never_cleared"]:
            with self.subTest(text=text):
                self.assertNotIn(german(text), CLEARS)

    def test_a_plus_in_one_line_does_not_soften_a_requirement_in_another(self):
        self.assertEqual(german("Power BI is a plus\nFluent German required"), "mandatory")


class Decisions(unittest.TestCase):
    PROFILE = {"languages": {"english": "b2", "german": "none"}, "work_authorisation": ["DE"], "years_experience": 1,
               "skills": ["Python", "SQL"], "employment_types": ["full-time"]}

    def assess(self, description="", profile=None, **vacancy):
        base = {"title": "Analyst", "description": description, "country": "DE"}
        return screening.assess({**base, **vacancy}, {**self.PROFILE, **(profile or {})})["decision"]

    def test_plain_vacancy_is_eligible(self):
        self.assertEqual(self.assess("Good English skills.", required_skills=["Python"]), "ELIGIBLE")

    def test_german_requirement_depends_on_the_profile(self):
        self.assertEqual(self.assess("Fluent German required."), "BLOCKED")
        self.assertEqual(self.assess("German B1 required.", {"languages": {"german": "b2"}}), "ELIGIBLE")
        self.assertEqual(self.assess("German C1 required.", {"languages": {"german": "b1"}}), "BLOCKED")

    def test_english(self):
        self.assertEqual(self.assess("Native English speaker required."), "BLOCKED")
        self.assertEqual(self.assess("C1 English is required."), "REVIEW")
        self.assertEqual(self.assess("C1 English is a plus."), "ELIGIBLE")
        self.assertEqual(self.assess("Excellent written and spoken English."), "ELIGIBLE")

    def test_unknown_or_missing_authorisation_is_reviewed_never_assumed(self):
        self.assertEqual(self.assess(country=""), "REVIEW")
        self.assertEqual(self.assess(country="GB"), "REVIEW")

    def test_experience_and_skills(self):
        self.assertEqual(self.assess("At least 5 years of experience."), "REVIEW")
        self.assertEqual(self.assess("5 years of experience preferred."), "ELIGIBLE")
        self.assertEqual(self.assess(required_skills=["Spark", "Scala", "SQL"]), "REVIEW")


if __name__ == "__main__":
    unittest.main()
