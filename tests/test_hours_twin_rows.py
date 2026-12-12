"""The same hours stated in two sentences of one posting are one row, and one answer settles both."""
import unittest

import helpers  # noqa: F401  (puts src on the path)
from rolekeel import screening

DESCRIPTION = ("About the role: You support our data team for 15 to 20 hours per week while you study.\n\n"
               "Requirements:\n- Good knowledge of SQL\n- Ability to work 15 to 20 hours per week\n")
VACANCY = {"title": "Working Student Data", "company": "Example GmbH", "description": DESCRIPTION, "country": "DE",
           "location": "Berlin"}


def profile(**more):
    return {"name": "Test Person", "skills": ["SQL"], "languages": {"english": "B2"}, "location": {"country": "DE"},
            "years_experience": 1, "employment_types": ["working-student"], **more}


def hours(result):
    return [r for r in result["requirements"] if r["type"] == "hours"]


class HoursTwins(unittest.TestCase):
    def test_one_row_and_the_reasons_stay(self):
        result = screening.assess(VACANCY, profile())
        self.assertEqual(len(hours(result)), 1)
        self.assertTrue(hours(result)[0]["mandatory"])
        notes = [text for severity, text in result["reasons"] if "hours a week are stated" in text]
        self.assertEqual(len(notes), 2)  # screening itself reads both sentences: only the shown rows are tidied

    def test_one_answer_settles_both(self):
        for sentence in ("Ability to work 15 to 20 hours per week",
                         "About the role: You support our data team for 15 to 20 hours per week while you study"):
            result = screening.assess(VACANCY, profile(confirmed=[
                {"employer": "Example GmbH", "type": "hours", "sentence": sentence, "answer": "no"}]))
            (row,) = hours(result)
            self.assertEqual((row["status"], row["answered"]), ("unmet", "no"), sentence)
            self.assertFalse([t for _, t in result["reasons"] if "hours a week are stated" in t])

    def test_different_hours_stay_two_rows(self):
        text = VACANCY["description"].replace("Ability to work 15 to 20 hours per week", "Ability to work 30 hours per week")
        result = screening.assess({**VACANCY, "description": text}, profile())
        self.assertEqual(len(hours(result)), 2)


if __name__ == "__main__":
    unittest.main()
