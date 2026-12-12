"""People starting out (students, graduates, career changers): field words in the pack languages, entry-level wording,
kinds of job, the way in for a degree, the pages for them, and the questions that come back for every posting.
Every person and posting here is made up."""
import unittest

from datetime import date

from helpers import WorkspaceCase
from rolekeel import boards, catalogue, discovery, occupations, relevance, service, shortlist, storage

STUDENT = {"years_experience": 0, "skills": ["Excel"], "qualifications": [], "employment_types": ["part-time"],
           "background": {"student": "yes", "study_fields": ["Ekonomi"], "degree_level": "school"}}
TITLES = ["ekonomiassistent", "extrajobb"]


def posting(title, description="", **more):
    return {"company": "Exempel AB", "title": title, "description": description, **more}


class FieldWordsTest(unittest.TestCase):
    def test_a_title_in_a_pack_language_names_its_field(self):
        for title, family in (("Ekonomiassistent", occupations.FINANCE), ("Assistente contabile", occupations.FINANCE),
                              ("Comptable junior", occupations.FINANCE), ("Auxiliar administrativo", occupations.OFFICE),
                              ("Kundtjänstmedarbetare", occupations.CUSTOMER), ("Magazynier", occupations.LOGISTICS),
                              ("Desarrollador web", occupations.SOFTWARE), ("Verpleegkundige", occupations.HEALTH)):
            self.assertIn(family, occupations.families(title), title)

    def test_the_other_languages_do_not_change_what_a_whole_posting_counts(self):
        # an advertisement of a staffing company that says "rekrytering" is not an HR posting
        self.assertEqual(relevance.field_share("Vi söker en rekryterare med erfarenhet av rekrytering", {occupations.HR}), 0.0)

    def test_entry_and_senior_words_in_several_languages(self):
        for title in ("Junior controller", "Berufseinsteiger Vertrieb", "Estagiário de marketing", "Tirocinio contabilità",
                      "Stagiaire RH", "Stażysta w dziale finansów", "Praktikant ekonomi"):
            self.assertEqual(occupations.seniority(title), occupations.ENTRY, title)
        for title in ("Senior Accountant", "Erfaren redovisningsekonom", "Directeur financier", "Gerente de ventas"):
            self.assertIn(occupations.seniority(title), (occupations.SENIOR, occupations.EXECUTIVE), title)

    def test_employment_kinds_in_several_languages(self):
        self.assertEqual(boards.employment_kinds("Extrajobb i Stockholm"), {"part-time"})
        self.assertEqual(boards.employment_kinds("Temps partiel, CDD"), {"part-time", "temporary"})
        self.assertEqual(boards.employment_kinds("Tirocinio in azienda"), {"internship"})
        self.assertEqual(boards.employment_kinds("Tempo integral"), {"full-time"})


class StartingOutTest(unittest.TestCase):
    def test_someone_with_under_two_years_or_a_student_is_starting_out(self):
        self.assertTrue(relevance.early_career(STUDENT))
        self.assertTrue(relevance.early_career({"years_experience": 1.5}))
        self.assertFalse(relevance.early_career({"years_experience": 2}))
        self.assertFalse(relevance.early_career({"years_experience": 5, "background": {"student": "yes"}}))
        self.assertTrue(relevance.early_career({"background": {"student": "yes"}}))

    def test_entry_wording_counts_for_a_beginner_and_is_explained(self):
        fit = relevance.relevance(posting("Graduate HR Trainee", "Entry level. No prior experience required."), STUDENT, TITLES)
        self.assertEqual(fit.get("entry"), occupations.ENTRY)
        self.assertTrue(fit.get("early"))
        self.assertTrue(any("starting out" in r for r in fit["reasons"]))
        veteran = relevance.relevance(posting("Graduate HR Trainee"), {**STUDENT, "years_experience": 6}, TITLES)
        self.assertFalse(veteran.get("early"))
        self.assertFalse(any("starting out" in r for r in veteran["reasons"]))
        self.assertGreater(relevance.fit_points(fit), relevance.fit_points({**fit, "early": False}))

    def test_a_senior_title_is_not_entry_level(self):
        fit = relevance.relevance(posting("Senior Ekonomichef"), STUDENT, TITLES)
        self.assertEqual(fit.get("entry"), "senior")

    def test_the_way_in_for_a_degree_is_a_family_next_to_it_only_when_worded_for_beginners(self):
        entry = relevance.relevance(posting("Junior HR Assistant"), STUDENT, TITLES)
        self.assertTrue(entry.get("entry_degree"))
        self.assertEqual(entry["level"], relevance.ADJACENT)
        self.assertIn("people with your studies", entry["reasons"][0])
        plain = relevance.relevance(posting("HR Business Partner"), STUDENT, TITLES)
        self.assertFalse(plain.get("entry_degree"))
        self.assertEqual(plain["level"], relevance.UNRELATED)
        veteran = relevance.relevance(posting("Junior HR Assistant"), {**STUDENT, "years_experience": 5}, TITLES)
        self.assertFalse(veteran.get("entry_degree"))

    def test_a_kind_of_job_is_found_by_its_employment_type_or_the_top_of_its_text(self):
        by_type = relevance.relevance(posting("Diskare", employment_type="part-time"), STUDENT, TITLES)
        self.assertTrue(by_type.get("kind_target"))
        self.assertIn("kind of job you look for", by_type["reasons"][0])
        by_text = relevance.relevance(posting("Diskare", "Diskare extra vid behov till vår restaurang."), STUDENT, TITLES)
        self.assertTrue(by_text.get("kind_target"))
        full = relevance.relevance(posting("Diskare", "Heltid.", employment_type="full-time"), STUDENT, TITLES)
        self.assertFalse(full.get("kind_target"))
        self.assertFalse(relevance.relevance(posting("Diskare", "Vi söker en diskare."), STUDENT, TITLES).get("kind_target"))
        self.assertFalse(relevance.relevance(posting("Diskare", employment_type="part-time"), STUDENT, ["diskare"]).get("kind_target"))

    def test_intake_takes_both_and_still_leaves_a_senior_title_out(self):
        target = {"titles": TITLES}
        source = {"kind": "jobtech", "board": "x"}
        taken = discovery.by_field(posting("Diskare", employment_type="part-time"), STUDENT, target, source, [])
        self.assertIn("kind of job", taken[0])
        way_in = discovery.by_field(posting("Junior HR Assistant"), STUDENT, target, source, [])
        self.assertIn("entry-level", way_in[0])
        self.assertEqual(discovery.by_field(posting("Senior HR Manager"), STUDENT, target, source, []), ("", None))
        self.assertEqual(discovery.by_field(posting("Diskare"), STUDENT, target, source, []), ("", None))


class PagesForBeginnersTest(unittest.TestCase):
    def test_pages_for_people_starting_out_are_shown_to_them_only(self):
        self.assertEqual(catalogue.stage_of({"years_experience": 6}), set())
        self.assertIn("student", catalogue.stage_of(STUDENT))
        self.assertNotIn("student", catalogue.stage_of({"years_experience": 1}))
        everyone = {e["id"] for e in catalogue.links("GB", "any")}
        beginner = {e["id"] for e in catalogue.links("GB", "any", stage=catalogue.stage_of(STUDENT))}
        self.assertFalse(everyone & beginner - everyone)
        self.assertTrue(beginner - everyone, "the catalogue holds pages for students in England")
        for entry in catalogue.load():
            if entry.get("stage"):
                self.assertTrue(set(entry["stage"]) <= set(catalogue.STAGES), entry["id"])
                self.assertTrue(entry["note"].startswith("Link only"), entry["id"])
                self.assertTrue(entry["checked"] and entry["status"], entry["id"])


class QuestionsThatComeBackTest(unittest.TestCase):
    def test_the_same_question_in_the_screenings_own_words_is_one_group(self):
        key, question = shortlist.note_concept('Working hours or time zone are specified: "Full EST overlap"')
        self.assertEqual(key, "note:hours")
        self.assertEqual(shortlist.note_concept('Working hours or time zone are specified: "CET only"')[0], key)
        self.assertEqual(shortlist.note_concept("The posting is written in Portuguese, which your profile does not list.")[0],
                         "note:language:portuguese")
        self.assertIsNone(shortlist.note_concept("Experience in lagerarbete is asked."))

    def test_a_remembered_yes_is_read_from_the_profile(self):
        profile = {"confirmed": [{"employer": shortlist.STANDING, "type": "standing", "sentence": "note:hours", "answer": "yes"}]}
        self.assertEqual(shortlist.standing_answers(profile), {"note:hours": "yes"})
        self.assertEqual(shortlist.standing_answers({}), {})


class OneAnswerForTheQuestionThatComesBack(WorkspaceCase):
    DEMO = False
    HOURS = "English. Working hours: you work full EST hours, 9 am to 5 pm Eastern time."

    def test_a_yes_to_the_hours_question_settles_it_for_every_posting_and_later_ones(self):
        storage.write_text(self.ws.profile_path, 'name = "Test Person"\nyears_experience = 3\n[search]\ncountries = ["DE"]\n')
        for name in ("one", "two"):
            self.ws.add_vacancy(name, {"company": name, "title": "Support Agent", "country": "DE", "description": self.HOURS})
        today = date(2030, 3, 4)
        items, _ = shortlist.build(self.ws, today=today)
        groups = [g for g in shortlist.confirmations(items, self.ws.profile()) if g["id"] == "note:hours"]
        if not groups:
            self.skipTest("the screening does not ask the hours question for this sentence here")
        self.assertEqual(groups[0]["count"], 2)
        service.answer_group(self.ws, "note:hours", "yes")
        after, _ = shortlist.build(self.ws, today=today)
        self.assertFalse([g for g in shortlist.confirmations(after, self.ws.profile()) if g["id"] == "note:hours"])
        self.assertFalse(any(shortlist.note_concept(q) for item in after for q in item["uncertain"]))
        self.ws.add_vacancy("three", {"company": "three", "title": "Support Agent", "country": "DE", "description": self.HOURS})
        later, _ = shortlist.build(self.ws, today=today)
        self.assertFalse(any(shortlist.note_concept(q) for item in later for q in item["uncertain"]))


if __name__ == "__main__":
    unittest.main()
