"""The policy table: every cell, the order Flexible <= Balanced <= Strict, and that the documentation shows it.

Every sentence below is invented for these tests."""
import itertools
import json
import os
import re
import unittest
from pathlib import Path

import helpers
from rolekeel import policy, screening

NO, ASK, OUT = None, "review", "block"
HARD = ("language", "enrolment", "authorisation", "residence", "licence", "certification", "hours")
BACKGROUND = ("degree_level", "study_field", "experience_area")
# (type, status) -> flexible, balanced, strict
EXPECTED = {
    **{(kind, "unmet"): (OUT, OUT, OUT) for kind in HARD},
    **{(kind, "unmet"): (ASK, OUT, OUT) for kind in BACKGROUND},
    ("experience_years", "unmet"): (ASK, ASK, OUT),
    **{(kind, "unmet"): (ASK, ASK, ASK) for kind in ("skill", "other")},
    **{(kind, status): (ASK, ASK, ASK) for kind in policy.TYPES for status in ("transferable", "unknown")},
    **{(kind, "met"): (NO, NO, NO) for kind in policy.TYPES},
}
STRICTNESS = {"ELIGIBLE": 0, "REVIEW": 1, "BLOCKED": 2}


class Table(unittest.TestCase):
    def test_every_cell(self):
        statuses = ("met", "unmet", "unknown", "transferable")
        self.assertEqual(set(itertools.product(policy.TYPES, statuses)), set(EXPECTED))
        for (kind, status), wanted in EXPECTED.items():
            for name, action in zip(policy.POLICIES, wanted):
                item = {"type": kind, "status": status, "mandatory": True}
                self.assertEqual(policy.severity(item, name), action, (kind, status, name))
                self.assertIsNone(policy.severity({**item, "mandatory": False}, name), (kind, status, name))

    def test_no_cell_is_listed_twice(self):
        self.assertEqual(sum(len(kinds) * len(statuses) for kinds, statuses, _ in policy.TABLE), len(policy.CELLS))

    def test_the_documentation_shows_the_same_table(self):
        text = (Path(helpers.__file__).resolve().parent.parent / "docs" / "CONFIGURATION.md").read_text(encoding="utf-8")
        words = {"-": NO, "review": ASK, "block": OUT}
        documented = {}
        for line in text.split("<!-- policy table -->")[1].split("<!-- end of policy table -->")[0].splitlines():
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            if len(cells) == 5 and cells[2] in words:
                kinds = re.findall(r"`(\w+)`", cells[0]) or policy.TYPES
                for kind, status in itertools.product(kinds, re.findall(r"`(\w+)`", cells[1])):
                    self.assertNotIn((kind, status), documented)
                    documented[kind, status] = tuple(words[c] for c in cells[2:])
        self.assertEqual(documented, {key: value for key, value in EXPECTED.items() if key[1] != "met"})


class Order(unittest.TestCase):
    """A stricter policy never gives a milder decision. ROLEKEEL_DEV_POSTINGS may name a folder of further postings
    ({"vacancy": ...} lists in JSON, with profiles.json beside them); the repository holds only invented ones."""

    LINES = ("At least 6 years of experience in data analysis.", "You have experience in sales.",
             "A completed master's degree is required.", "A degree in civil engineering is required.",
             "You are currently enrolled as a student.", "A driving licence is required.", "Knowledge of Kafka.",
             "Fluent German is required.", "You can work 38 hours per week.", "A certificate in first aid is required.",
             "Nice to have: a PhD.", "Several years of experience.")

    def check(self, vacancy, profile):
        found = [screening.assess(vacancy, {**profile, "screening": {"policy": name}})["decision"]
                 for name in policy.POLICIES]
        self.assertEqual(found, sorted(found, key=STRICTNESS.get), (vacancy.get("title"), found))

    def test_invented_postings(self):
        profiles = [{}, {"years_experience": 1, "skills": ["SQL"], "qualifications": ["BSc Business Informatics"],
                         "languages": {"german": "b1"}, "location": {"country": "DE", "relocate": "no"},
                         "background": {"student": "no", "experience_complete": True, "licences": [],
                                        "experience": {"data analysis": 1, "sales": 0}}}]
        for line, profile in itertools.product(self.LINES, profiles):
            self.check({"title": "Analyst", "company": "Example", "country": "DE",
                        "description": f"Requirements\n- {line}"}, profile)

    @unittest.skipUnless(os.environ.get("ROLEKEEL_DEV_POSTINGS"), "no development postings given")
    def test_development_postings(self):
        folder = Path(os.environ["ROLEKEEL_DEV_POSTINGS"])
        profiles = json.loads((folder / "profiles.json").read_text(encoding="utf-8"))["profiles"]
        for path in folder.glob("*.json"):
            data = json.loads(path.read_text(encoding="utf-8"))
            for posting in data if isinstance(data, list) else []:
                self.check(posting["vacancy"], profiles[posting["profile"]])


if __name__ == "__main__":
    unittest.main()
