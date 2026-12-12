"""The speed work of the readers changes no answer, and a list built while postings are still being read never shows an
unread posting as fitting. Every name and posting here is invented."""
import hashlib
import json
import random
import sys
import threading
import time
import tomllib
import unittest

import helpers
from rolekeel import reading, screening, service, shortlist
from rolekeel.workspace import Workspace

SENTENCES = (
    "You have a degree in computer science or a related field.",
    "At least 3 years of experience in data analysis.",
    "Good knowledge of SQL and Python is required.",
    "Very good English, German is a plus.",
    "Fließende Deutschkenntnisse (C1) sind erforderlich.",
    "Vous avez une expérience de 5 ans minimum dans la vente.",
    "Registration with the NMC is required.",
    "A valid driving licence (class B) is required.",
    "Shift work including weekends and nights.",
    "Ability to work 20 hours per week.",
    "You must live in Germany and have the right to work in the EU.",
    "This role is remote within the UK only.",
    "We offer flexible hours and a friendly team.",
    "Nice to have: Power BI, Tableau.",
    "Candidates must be currently enrolled as a student.",
    "PGCE or QTS is essential.",
    "First aid certificate and a clean DBS check.",
    "Experience in private equity, M&A or consulting.",
    "Master's degree in engineering is mandatory.",
    "Sponsorship is not available for this position.",
    "Our company was founded in 2010 and is a leading provider of software.",
    "Apply now and join us.",
)
TITLES = ("Data Analyst", "Software Engineer (m/w/d)", "Werkstudent Marketing", "Registered Nurse", "Sales Manager",
          "Teaching Assistant", "Electrician", "Backend Developer")


def synthetic(count, seed=7):
    chooser = random.Random(seed)
    postings = []
    for number in range(count):
        parts = chooser.sample(SENTENCES, chooser.randint(4, 9))
        head = chooser.choice(("Requirements:", "Your profile:", "What you bring:", ""))
        postings.append({"title": chooser.choice(TITLES), "company": f"Company {number} Ltd",
                         "location": chooser.choice(("Hamburg", "Berlin", "Leeds", "Remote (UK only)", "Lyon")),
                         "country": chooser.choice(("DE", "GB", "FR")),
                         "description": "Role overview\n" + head + "\n" + "\n".join("- " + p for p in parts)
                         + f"\nReference {number}."})
    return postings


def digest(answer):
    return hashlib.sha256(json.dumps(answer, sort_keys=True, default=str).encode()).hexdigest()[:16]


def memoised_functions():
    found = []
    for name, module in list(sys.modules.items()):
        # the readers of the rules only: other caches (area's gazetteer) fill tables of their own when they are built
        if name.startswith("rolekeel.rules") and module is not None:
            for attribute, value in list(vars(module).items()):
                if hasattr(value, "cache_clear") and hasattr(value, "__wrapped__") and getattr(value, "__module__", "") == name:
                    found.append((module, attribute, value))
    return found


class SameAnswers(unittest.TestCase):
    def test_remembering_what_postings_share_changes_no_answer(self):
        """The same postings, once with every `lru_cache` of the readers in place and once with all of them taken
        away (each reading done from scratch), give the same answers, in any order."""
        postings = synthetic(250)
        profile = tomllib.loads((helpers.REPO / "src/rolekeel/demo_data/profile.toml").read_text(encoding="utf-8"))
        titles = ["Data Analyst", "Software Developer"]
        wrapped = memoised_functions()
        self.assertTrue(wrapped)
        screening._SEEN.clear()
        for _, _, function in wrapped:
            function.cache_clear()
        remembered = [digest(screening.assess(p, profile, (), titles)) for p in postings]
        again = [digest(screening.assess(p, profile, (), titles)) for p in reversed(postings)][::-1]  # warm, other order
        screening._SEEN.clear()
        try:
            for module, attribute, function in wrapped:
                setattr(module, attribute, function.__wrapped__)
            plain = [digest(screening.assess(p, profile, (), titles)) for p in postings]
        finally:
            for module, attribute, function in wrapped:
                setattr(module, attribute, function)
            screening._SEEN.clear()
        self.assertEqual(remembered, plain)
        self.assertEqual(remembered, again)
        self.assertGreater(len(set(remembered)), 15)  # the postings are not all alike

    def test_a_prepared_key_is_the_key_of_assess(self):
        profile = {"name": "Test", "skills": ["SQL"], "languages": {"english": "c1"}, "location": {"country": "DE"}}
        titles = ["Data Analyst"]
        prepared = screening.Prepared(profile, titles)
        for posting in synthetic(20, seed=3):
            self.assertEqual(prepared.key(posting), screening._keys(posting, profile, (), titles)[2])

    def test_peek_finds_what_assess_read_and_nothing_else(self):
        screening._SEEN.clear()
        posting, profile = synthetic(1)[0], {"name": "T", "languages": {"english": "c1"}}
        self.assertIsNone(screening.peek(posting, profile))
        answer = screening.assess(posting, profile)
        self.assertEqual(screening.peek(posting, profile), answer)


class WhileReading(helpers.WorkspaceCase):
    COUNT = 40

    def setUp(self):
        super().setUp()
        for number, posting in enumerate(synthetic(self.COUNT, seed=11)):
            self.ws.add_vacancy(f"company-{number}-posting-{number}", posting)
        screening._SEEN.clear()
        self.addCleanup(reading.disable)
        self.addCleanup(screening._SEEN.clear)

    def reader(self):
        reader = reading.enable(self.ws)
        reader.threshold, reader.chunk, reader.pause = 5, 5, 0.0
        return reader

    def test_an_unread_posting_is_never_shown_as_fitting(self):
        reader = self.reader()
        hold, reached = threading.Event(), threading.Event()
        stops = []

        def before(index):
            if index >= 10:
                stops.append(index)
                reached.set()
                hold.wait(20)

        reader.before_chunk = before
        self.assertTrue(reader.sync())
        self.assertTrue(reached.wait(20))
        try:
            progress = reader.progress()
            self.assertTrue(progress["active"])
            self.assertIn("Reading", progress["line"])
            self.assertLess(progress["done"], progress["total"])
            today = service.daily_list(self.ws, None, 500)
            listed = today["items"]
            unread = today["unread"]
            self.assertGreater(today["unread_total"], 0)
            self.assertTrue(today["reading"]["active"])
            shown = {i["id"] for i in listed}
            self.assertFalse(shown & {u["id"] for u in unread})  # an unread posting is not among the shortlist
            # everything in the shortlist has been read: its answer is known
            profile, titles = self.ws.profile(), shortlist.target_titles(self.ws)
            for item in listed:
                self.assertIsNotNone(screening.peek(self.ws.vacancy(item["id"]), profile, titles=titles, store=reader.store))
            for row in unread:
                self.assertIsNone(screening.peek(self.ws.vacancy(row["id"]), profile, titles=titles, store=reader.store))
            # the table of vacancies marks every unread posting as such, and none as eligible
            rows = {r["id"]: r for r in service.vacancies(self.ws)["items"]}
            for row in unread:
                self.assertEqual(rows[row["id"]]["decision"], service.NOT_READ)
                self.assertTrue(rows[row["id"]]["unread"])
            self.assertTrue(all(r["decision"] == service.NOT_READ for r in rows.values() if r.get("unread")))
            self.assertTrue(all(not r.get("unread") for r in rows.values() if r["decision"] != service.NOT_READ))
        finally:
            hold.set()

    def test_when_the_reading_is_done_the_list_is_the_one_made_without_a_reader(self):
        reader = self.reader()
        done = threading.Event()
        reader.on_done = done.set
        self.assertTrue(reader.sync())
        self.assertTrue(done.wait(60))
        for _ in range(100):
            if not reader.busy():
                break
            time.sleep(0.02)
        self.assertFalse(reader.progress()["active"])
        with_reader = service.daily_list(self.ws, None, 500)
        self.assertNotIn("unread", with_reader)
        reading.disable()
        screening._SEEN.clear()
        plain = service.daily_list(self.ws, None, 500)
        self.assertEqual([i["id"] for i in with_reader["items"]], [i["id"] for i in plain["items"]])
        self.assertEqual(with_reader["total"], plain["total"])
        self.assertEqual(json.dumps(with_reader["items"], sort_keys=True, default=str),
                         json.dumps(plain["items"], sort_keys=True, default=str))

    def test_a_small_workspace_is_read_by_the_list_itself(self):
        reader = reading.enable(self.ws)  # the default threshold is above this workspace
        self.assertFalse(reader.sync())
        today = service.daily_list(self.ws, None, 50)
        self.assertNotIn("unread", today)
        self.assertNotIn("reading", today)


if __name__ == "__main__":
    unittest.main()
