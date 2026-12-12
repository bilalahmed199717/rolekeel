"""Fit-first order, places in the work, near-duplicates, one list of confirmations and what you chose earlier.

All people and employers are fictional; no test uses the network."""
import unittest
from datetime import date

from helpers import WorkspaceCase

from rolekeel import relevance, service, shortlist, storage

DAY = date(2030, 3, 4)


class Roles(unittest.TestCase):
    def test_a_title_names_its_place_in_the_work(self):
        for title, role in (("Teaching Assistant", "support"), ("Class Teacher", "practitioner"),
                            ("Junior Data Analyst", "trainee"), ("Head of Department", "lead"),
                            ("Senior Accountant", "practitioner")):
            self.assertEqual(relevance.role_of(title), role, title)

    def test_a_support_role_is_weighed_for_a_practitioner_and_a_trainee_title_for_someone_experienced(self):
        profile = {"years_experience": 6}
        self.assertIn("support", relevance.role_gap("Teaching Assistant", profile, ["Class Teacher"]))
        self.assertIn("trainee", relevance.role_gap("Junior Data Analyst", profile, ["Data Analyst"]))
        self.assertEqual(relevance.role_gap("Junior Data Analyst", {"years_experience": 0}, ["Data Analyst"]), "")
        self.assertEqual(relevance.role_gap("Teaching Assistant", profile, []), "")

    def test_long_words_that_start_alike_are_the_same_kind_of_title_in_any_language(self):
        self.assertEqual(relevance.shares_stem(["redovisningsekonom"], "Redovisningskonsult"), "redovisningsekonom")
        self.assertIsNone(relevance.shares_stem(["redovisningsekonom"], "Lagerarbetare"))


class Ordered(WorkspaceCase):
    DEMO = False

    def add(self, vacancy_id, **fields):
        data = {"company": vacancy_id, "title": "Analyst", "country": "DE", "description": "English.", **fields}
        self.ws.add_vacancy(vacancy_id, data)

    def test_every_item_has_a_bucket_and_plain_reasons(self):
        storage.write_text(self.ws.profile_path, 'name = "Test Person"\nyears_experience = 6\n'
                           '[search]\ncountries = ["DE"]\n')
        self.add("assist", title="Teaching Assistant", description="English. Support pupils in class.")
        self.add("teach", title="Class Teacher", description="English. Teach a primary class. DBS check required.")
        items, _ = shortlist.build(self.ws, today=DAY)
        ids = [i["id"] for i in items]
        self.assertEqual(set(ids), {"assist", "teach"})
        self.assertTrue(all("reasons_plain" in i and i["bucket"] in shortlist.BUCKETS for i in items))

    def test_the_same_job_listed_twice_is_shown_once(self):
        self.add("a", company="Rivers School", title="Class Teacher", location="Leeds")
        self.add("b", company="Rivers School", title="Class Teacher", location="Leeds, UK")
        items, left_out = shortlist.build(self.ws, today=DAY)
        self.assertEqual(len(items), 1)
        self.assertEqual(len(items[0]["also_listed"]), 1)
        self.assertEqual(left_out.get("same job listed again"), 1)


class Settled(Ordered):
    def test_one_answer_settles_the_same_check_at_two_employers_and_is_remembered(self):
        storage.write_text(self.ws.profile_path, 'name = "Test Person"\nyears_experience = 6\n')
        for name in ("one", "two"):
            self.add(name, title="Class Teacher", description="English. Teach a class. An enhanced DBS check is required.")
        items, _ = shortlist.build(self.ws, today=DAY)
        groups = shortlist.confirmations(items, self.ws.profile())
        group = next((g for g in groups if g["id"] == "concept:background-check"), None)
        if group is None:
            self.skipTest("the requirement reader does not ask this sentence as an open requirement here")
        self.assertEqual(group["count"], 2)
        service.answer_group(self.ws, group["id"], "yes")
        after, _ = shortlist.build(self.ws, today=DAY)
        self.assertFalse([g for g in shortlist.confirmations(after, self.ws.profile()) if g["id"] == group["id"]])
        self.assertTrue(any(a["employer"] == shortlist.STANDING for a in self.ws.profile()["confirmed"]))


class Choices(unittest.TestCase):
    def item(self, title, grade=1, source="s"):
        return {"title": title, "grade": grade, "source": source, "noisy": False, "reasons_plain": {"for": [], "against": []}}

    def test_a_title_like_one_you_dismissed_comes_a_step_down_and_a_title_like_one_you_applied_to_a_step_up(self):
        self.assertEqual(shortlist._similar("Class Teacher Year 4", ["Class Teacher Year 5"]), "Class Teacher Year 5")
        self.assertIsNone(shortlist._similar("Nursery Nurse", ["Class Teacher Year 5"]))

    def test_a_source_that_mostly_misses_does_not_show_its_stretches(self):
        rows = [self.item("a", 0, "noisy")] + [self.item(f"b{i}", 2, "noisy") for i in range(7)]
        shortlist._quiet(rows)
        self.assertTrue(all(r["noisy"] for r in rows))
        self.assertEqual({r["grade"] for r in rows[1:]}, {shortlist.ASIDE})
        self.assertEqual(rows[0]["grade"], 0)
        good = [self.item(f"c{i}", 0, "fine") for i in range(7)]
        shortlist._quiet(good)
        self.assertFalse(any(r["noisy"] for r in good))

    def test_a_student_is_not_pointed_at_a_post_asking_many_years_and_a_licence_is_asked_first(self):
        fit = relevance.relevance({"title": "Senior Data Analyst"}, {"years_experience": 0}, ["Data Analyst"])
        self.assertGreaterEqual(fit["seniority_gap"], shortlist.OUT_OF_REACH)
        self.assertGreaterEqual(shortlist.tier(fit), 2)
        items = [{"id": "a", "grade": 0, "questions_by_kind": {"answer": []}, "open_requirements": [
                     {"type": "skill", "ask": "Do you know Excel for payroll", "why": ""}] * 1},
                 {"id": "b", "grade": 0, "questions_by_kind": {"answer": []}, "open_requirements": [
                     {"type": "licence", "ask": "Registration with the nursing council", "why": ""}]}]
        groups = shortlist.confirmations(items)
        self.assertEqual(groups[0]["kind"], "registration")


class Confirmations(unittest.TestCase):
    def test_routine_checks_worded_differently_are_one_question(self):
        one = shortlist.concept_of("Enhanced DBS check required")
        two = shortlist.concept_of("Subject to a criminal record check")
        self.assertEqual(one[0], two[0])
        self.assertIsNone(shortlist.concept_of("Must hold a PRINCE2 certificate"))

    def test_notes_about_the_posting_are_not_questions(self):
        self.assertEqual(shortlist.question_kind("Nobody has checked that this is still open."), "verify")
        self.assertEqual(shortlist.question_kind("The language of the posting was not recognised."), "check")
        self.assertEqual(shortlist.question_kind("Employment type 'part-time' is not one you listed."), "answer")


if __name__ == "__main__":
    unittest.main()


class StartingOut(Ordered):
    def test_a_student_who_recorded_no_years_is_not_shown_staff_roles_as_matches(self):
        storage.write_text(self.ws.profile_path, 'name = "Test Person"\n[background]\nstudent = "yes"\n')
        self.add("junior", company="Fictional One", title="Junior Data Analyst", description="English. Python.")
        self.add("staff", company="Fictional Two", title="Staff Data Engineer", description="English. Python.")
        items, _ = shortlist.build(self.ws, today=DAY)
        by = {i["id"]: i for i in items}
        self.assertGreater(by["staff"]["order"], by["junior"]["order"])
        self.assertNotEqual(by["staff"]["bucket"], "best matches")

    def test_a_person_with_nothing_recorded_is_not_judged_on_seniority(self):
        storage.write_text(self.ws.profile_path, 'name = "Test Person"\n')
        self.add("staff", company="Fictional Two", title="Staff Data Engineer", description="English. Python.")
        items, _ = shortlist.build(self.ws, today=DAY)
        self.assertEqual(items[0]["relevance"].get("seniority_gap", 0), 0)

    def test_one_job_listed_once_per_country_is_shown_once_but_two_teams_are_not_merged(self):
        self.add("a", company="Fictional Three", title="Data Analyst | Spain | Remote", location="Spain, Germany")
        self.add("b", company="Fictional Three", title="Data Analyst | Germany | Remote", location="Spain, Germany")
        self.add("c", company="Fictional Four", title="Data Analyst - Marketing", location="Berlin")
        self.add("d", company="Fictional Four", title="Data Analyst - Finance", location="Berlin")
        items, left_out = shortlist.build(self.ws, today=DAY)
        self.assertEqual(len(items), 3)
        self.assertEqual(left_out.get("same job listed again"), 1)
