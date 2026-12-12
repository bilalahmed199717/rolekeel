"""Career stage in the order, the employer seen before versus the same vacancy, and notes that are not questions.

All people and employers are fictional; no test uses the network."""
import unittest
from datetime import date

from helpers import WorkspaceCase

from rolekeel import discovery, duplicates, shortlist, storage

DAY = date(2030, 3, 4)
HISTORY = [{"id": "p1", "company": "Fictional Works GmbH", "title": "Data Analyst", "status": "rejected",
            "applied_on": "2030-01-10", "origin": "imported"},
           {"id": "p2", "company": "Fictional Works", "title": "Support Engineer", "status": "applied",
            "applied_on": "2030-02-01", "origin": "imported"}]


class EmployerHistory(unittest.TestCase):
    def test_an_employer_seen_before_is_reported_with_its_own_numbers(self):
        found = duplicates.employer_history({"company": "Fictional Works AG", "title": "Cook"}, HISTORY)
        self.assertEqual((found["count"], found["last_on"], found["last_status"]), (2, "2030-02-01", "applied"))

    def test_another_employer_and_an_unreadable_history_report_nothing(self):
        self.assertIsNone(duplicates.employer_history({"company": "Other Studio", "title": "Cook"}, HISTORY))
        self.assertIsNone(duplicates.employer_history({"company": "Fictional Works", "title": "Cook"}, None))

    def test_a_seen_status_alone_is_not_an_application(self):
        self.assertIsNone(duplicates.employer_history({"company": "Fictional Works"}, [{"company": "Fictional Works", "status": "seen"}]))


class Stage(WorkspaceCase):
    DEMO = False

    def add(self, vacancy_id, **fields):
        data = {"company": vacancy_id, "title": "Analyst", "country": "DE", "description": "English.", **fields}
        self.ws.add_vacancy(vacancy_id, data)

    def build(self, profile):
        storage.write_text(self.ws.profile_path, profile)
        items, _ = shortlist.build(self.ws, today=DAY)
        return {i["id"]: i for i in items}

    def test_a_student_sees_a_posting_for_students_before_one_that_says_nothing(self):
        by = self.build('name = "Test Person"\nemployment_types = ["working-student"]\n[background]\nstudent = "yes"\n')
        self.add("plain", company="Fictional One", title="Data Analyst")
        self.add("student", company="Fictional Two", title="Working Student Data Analyst")
        by = self.build('name = "Test Person"\nemployment_types = ["working-student"]\n[background]\nstudent = "yes"\n')
        self.assertLess(by["student"]["order"], by["plain"]["order"])

    def test_someone_experienced_is_not_ordered_by_stage(self):
        self.add("plain", company="Fictional One", title="Data Analyst")
        self.add("student", company="Fictional Two", title="Working Student Data Analyst")
        by = self.build('name = "Test Person"\nyears_experience = 8\n')
        self.assertEqual(by["student"]["order"][4], by["plain"]["order"][4])  # the stage part is level for them

    def test_the_employer_is_named_as_seen_before_without_a_question(self):
        self.add("job", company="Fictional Works", title="Warehouse Planner")
        self.ws.tracker_path.write_text(__import__("json").dumps(HISTORY), encoding="utf-8")
        by = self.build('name = "Test Person"\n')
        item = by["job"]
        self.assertEqual(item["employer_history"]["count"], 2)
        self.assertTrue(any("applied to this employer 2 time" in t for t in item["reasons_plain"]["against"]))
        self.assertFalse(any("applied to this employer" in q for q in item["uncertain"]))


class IncomeLane(Stage):
    """A lane marked kind = "income" names a kind of job, not the person's occupation."""
    PROFILE = ('name = "Test Person"\nemployment_types = ["working-student"]\n[background]\nstudent = "yes"\n'
               'study_fields = ["data science"]\n')

    def setup_lanes(self, kind):
        (self.ws.root / "sources.toml").write_text(
            '[target]\ncountries = ["DE"]\ntitles = ["data analyst"]\n\n'
            f'[[lane]]\nname = "cash"\ntitles = ["working student"]\nkind = "{kind}"\n\n'
            '[[source]]\nkind = "greenhouse"\nboard = "fictionalco"\nlane = "cash"\n', encoding="utf-8")

    def lane_state(self, *ids):
        state = discovery.load(self.ws)
        for vacancy_id in ids:
            state["vacancies"].setdefault(vacancy_id, {})["lane"] = "cash"
        discovery._store(self.ws, state)

    def test_an_income_lane_job_in_another_field_is_not_called_in_your_field(self):
        self.setup_lanes("income")
        self.add("cash", company="Fictional Cafe", title="Working Student Barista")
        self.add("career", company="Fictional Data", title="Data Analyst")
        self.lane_state("cash")
        by = self.build(self.PROFILE)
        self.assertEqual(by["cash"]["track"], "income")
        self.assertEqual(by["career"]["track"], "career")
        self.assertNotIn("in your field", by["cash"]["why"])
        self.assertLess(by["career"]["order"], by["cash"]["order"])  # the career track comes first, whatever the grades

    def test_a_posting_that_only_mentions_the_lane_in_its_text_is_not_an_income_job(self):
        self.setup_lanes("income")
        self.add("arch", company="Fictional Cloud", title="Solutions Architect", description="We hire a working student too.")
        self.lane_state("arch")
        self.assertEqual(self.build(self.PROFILE)["arch"]["track"], "career")

    def test_the_income_track_stays_visible_beside_a_short_career_list(self):
        from rolekeel import service
        self.setup_lanes("income")
        self.add("cash", company="Fictional Cafe", title="Working Student Barista")
        for n in range(3):
            self.add(f"c{n}", company=f"Fictional Data {n}", title="Data Analyst")
        self.lane_state("cash")
        self.build(self.PROFILE)
        items, left = shortlist.build(self.ws, today=DAY)
        shown = service._compose(self.ws, items, left, 2)["items"]
        self.assertEqual([i["track"] for i in shown].count("career"), 2)
        self.assertIn("income", [i["track"] for i in shown])

    def test_a_career_lane_keeps_the_old_reading(self):
        self.setup_lanes("career")
        self.add("cash", company="Fictional Cafe", title="Working Student Barista")
        self.lane_state("cash")
        by = self.build(self.PROFILE)
        self.assertEqual(by["cash"]["track"], "career")

    def test_an_unknown_lane_kind_is_refused(self):
        self.setup_lanes("sideline")
        with self.assertRaises(Exception):
            discovery.configuration(self.ws)


class BestMatches(Stage):
    PROFILE = ('name = "Test Person"\nemployment_types = ["working-student"]\nskills = ["Python", "SQL"]\n'
               '[background]\nstudent = "yes"\nstudy_fields = ["data science"]\n')

    def test_best_needs_a_signal_for_someone_starting_out(self):
        (self.ws.root / "sources.toml").write_text('[target]\ncountries = ["DE"]\ntitles = ["data analyst"]\n\n[[source]]\nkind = "greenhouse"\nboard = "fictionalco"\n', encoding="utf-8")
        self.add("plain", company="Fictional One", title="Reporting Specialist", description="You build dashboards with SQL and Python.")
        self.add("student", company="Fictional Two", title="Working Student Data Reporting", description="You build dashboards with SQL and Python.")
        self.add("title", company="Fictional Three", title="Data Analyst", description="You build dashboards with SQL and Python.")
        by = self.build(self.PROFILE)
        self.assertEqual(by["student"]["bucket"], "best matches")
        self.assertNotEqual(by["plain"]["bucket"], "best matches")


class Notes(WorkspaceCase):
    DEMO = False

    def test_a_standing_permit_condition_and_a_foreign_language_posting_are_notes_not_answers(self):
        self.assertEqual(shortlist.question_kind("Your permission to work in DE has conditions: student permit"), "check")
        self.assertEqual(shortlist.question_kind("The posting is written in German, which your profile does not list."), "check")
        self.assertEqual(shortlist.question_kind("Weekly hours are not stated; your limit in DE is 20."), "check")
        self.assertEqual(shortlist.question_kind("Are you willing to have a background check?"), "answer")


if __name__ == "__main__":
    unittest.main()
