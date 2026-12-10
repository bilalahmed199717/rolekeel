"""German writes "SQL-Kenntnisse": the hyphen must not hide the skill. Invented sentences only."""
import unittest

import helpers
from rolekeel import screening, skills


class Hyphenated(unittest.TestCase):
    def test_the_skill_is_still_named(self):
        words = {"SQL": ["SQL"], "Python": ["Python"]}
        for text in ("Sehr gute SQL-Kenntnisse", "SQL-Erfahrung ist erforderlich", "Python- und SQL-Kenntnisse"):
            self.assertIn("SQL", skills.mentioned(text, words), text)
        self.assertEqual(skills.mentioned("Betreuung eines SQL-Servers", words), [])

    def test_screening_reads_it(self):
        vacancy = {"title": "Analyst", "company": "Example", "country": "DE",
                   "description": "Ihr Profil:\n- Sehr gute SQL-Kenntnisse"}
        asked = [r for r in screening.assess(vacancy, {"skills": ["SQL"]})["requirements"] if r["type"] == "skill"]
        self.assertEqual([r["status"] for r in asked], ["met"])


if __name__ == "__main__":
    unittest.main()
