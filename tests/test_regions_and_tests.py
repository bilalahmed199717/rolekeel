"""Profession words in more languages, pages for career changers, the UK note, answers to test results and years for
"A and B" requirements. Every person and posting here is made up."""
import unittest

from helpers import WorkspaceCase
from rolekeel import catalogue, forms, occupations, relevance, screening, service, storage
from rolekeel.rules import compare

PROFILE = ('name = "Test Person"\nskills = ["Python", "Django"]\nqualifications = []\nwork_authorisation = ["CA"]\n'
           'years_experience = 6\n[location]\ncountry = "CA"\ncity = "Toronto"\n[languages]\nenglish = "c1"\n'
           '[background]\n[background.experience]\n"Python backend" = 6\n')


class WordsTest(unittest.TestCase):
    def test_trade_and_care_words_in_pack_languages(self):
        for title, family in (("Elektryk", occupations.ELECTRICAL), ("Elektromechanik", occupations.ELECTRICAL),
                              ("Electricista industrial", occupations.ELECTRICAL), ("Plombier chauffagiste", occupations.BUILDING),
                              ("Murarz", occupations.CONSTRUCTION), ("Cuidador de idosos", occupations.HEALTH),
                              ("Auxiliar de ayuda a domicilio", occupations.HEALTH), ("Maestra de primaria", occupations.EDUCATION),
                              ("Ambassadeur du bonheur client", occupations.CUSTOMER)):
            self.assertIn(family, occupations.families(title), title)

    def test_a_degree_in_education_names_the_field_of_teaching(self):
        for text in ("Secondary Education", "BSEd English", "Primary Education", "PGCE Secondary Mathematics"):
            self.assertIn(occupations.EDUCATION, occupations.families(text), text)
        self.assertNotIn(occupations.EDUCATION, occupations.families("Customer Education Delivery Manager"))

    def test_apprenticeship_and_placement_words(self):
        for title in ("Work Placement Year", "Lehrling Elektriker", "Learnership: Accounting", "Practicante de marketing"):
            self.assertEqual(occupations.seniority(title), occupations.ENTRY, title)
            self.assertEqual(relevance.role_of(title), relevance.TRAINEE, title)
        self.assertEqual(relevance.role_of("Cleaner"), relevance.PRACTITIONER)


class PagesTest(unittest.TestCase):
    def test_a_clear_change_of_direction_gets_the_pages_for_it_and_a_staying_person_none(self):
        mover = {"years_experience": 9, "background": {"experience": {"warehouse": 9}}}
        self.assertEqual(catalogue.stage_of(mover, ["care assistant"]), {"career-change"})
        self.assertEqual(catalogue.stage_of(mover, ["forklift driver"]), set())
        self.assertEqual(catalogue.stage_of(mover, []), set())

    def test_new_pages_are_link_only_and_dated(self):
        known = set(catalogue.STAGES)
        for entry in catalogue.load():
            self.assertTrue(entry["url"].startswith("https://"), entry["id"])
            self.assertLessEqual(set(entry.get("stage", [])), known, entry["id"])
            if entry["id"].split("-")[0] in ("us", "au", "ca", "gb", "in", "ph", "ke", "ng", "br", "mx", "za", "int") and entry.get("checked") == "2026-12-12":
                self.assertTrue(entry["note"].startswith("Link only"), entry["id"])
                self.assertIn(entry["status"], ("ok", "refused"), entry["id"])
        ids = {e["id"] for e in catalogue.links("US", "any", stage={"student"})}
        self.assertIn("us-pathways", ids)
        self.assertNotIn("us-pathways", {e["id"] for e in catalogue.links("US", "any")})
        self.assertIn("ng-trcn", {e["id"] for e in catalogue.links("NG", "education")})


class UkNoteTest(WorkspaceCase):
    def test_the_health_service_note_is_for_people_who_search_in_the_uk(self):
        storage.write_text(self.ws.profile_path, PROFILE)
        self.assertFalse(forms.sources(self.ws)["uk"])
        storage.write_text(self.ws.profile_path, PROFILE.replace('country = "CA"', 'country = "GB"').replace('"CA"', '"GB"'))
        self.assertTrue(forms.sources(self.ws)["uk"])


class AnswersTest(WorkspaceCase):
    VACANCY = {"title": "Backend Developer", "company": "Acme", "location": "Canada", "arrangement": "remote",
               "description": "We need 5+ years of experience with Python and Django. IELTS 7 is required. Remote in Canada."}

    def setUp(self):
        super().setUp()
        storage.write_text(self.ws.profile_path, PROFILE)

    def test_a_test_result_can_be_answered_and_the_answer_settles_the_line(self):
        item = next(r for r in screening.assess(self.VACANCY, self.ws.profile())["requirements"] if r.get("fact") == "test_scores")
        self.assertTrue(item["answerable"])
        self.assertEqual(item["answers"], ["yes", "no"])
        profile = self.ws.profile()
        profile["confirmed"] = [{"employer": "Acme", "type": item["type"], "sentence": item["quote"], "answer": "yes"}]
        after = screening.assess(self.VACANCY, profile)
        self.assertFalse([r for r in after["requirements"] if r.get("fact") == "test_scores"])
        shown = [r for r in after["requirements"] if r.get("answered") == "yes"]
        self.assertTrue(shown and shown[0]["status"] == "met" and shown[0]["quote"] == item["quote"])
        profile["confirmed"][0]["answer"] = "no"
        again = screening.assess(self.VACANCY, profile)
        self.assertEqual(again["decision"], "BLOCKED")

    def test_test_results_are_kept_in_the_profile_as_numbers(self):
        values = dict(service.setup_values(self.ws), test_scores={"IELTS": "6.5"})
        service.save_setup(self.ws, values)
        self.assertEqual(self.ws.profile()["test_scores"], {"ielts": 6.5})
        covered = screening.assess({**self.VACANCY, "description": "IELTS 6 is required."}, self.ws.profile())
        self.assertNotIn("test_scores", covered["waiting_on"])
        with self.assertRaises(Exception):
            service.save_setup(self.ws, dict(values, test_scores={"IELTS": "high"}))

    def test_other_tests_are_read(self):
        for text, name in (("CELPIP 9 is required", "celpip"), ("PTE 58 required", "pte")):
            result = screening.assess({**self.VACANCY, "description": text}, self.ws.profile())
            self.assertIn("test_scores", result["waiting_on"], name)

    def test_years_for_two_parts_count_only_when_both_are_in_a_line_of_yours(self):
        vacancy = {**self.VACANCY, "description": "5+ years of experience with Python and Django. Remote in Canada."}
        found = [r for r in screening.assess(vacancy, self.ws.profile())["requirements"] if r["type"] == "experience_years"]
        self.assertEqual(found[0]["status"], "met")
        storage.write_text(self.ws.profile_path, PROFILE.replace('"Python", "Django"', '"Python"'))
        found = [r for r in screening.assess(vacancy, self.ws.profile())["requirements"]
                 if r["type"] in ("experience_years", "experience_area")]
        self.assertNotEqual(found[0]["status"], "met")


if __name__ == "__main__":
    unittest.main()
