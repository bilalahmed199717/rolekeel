"""Wording that was read wrongly or not at all, one taxonomy for requirements and shortlist, and occupations outside
data, software and marketing. Every sentence and profile here is invented."""
import unittest

import helpers  # noqa: F401  (puts src on the path)
from rolekeel import occupations, screening
from rolekeel.rules import needs

NURSE = {"years_experience": 4, "skills": ["patient care", "wound care"], "qualifications": ["BSc Nursing"],
         "location": {"country": "DE", "city": "Hamburg", "relocate": "yes"}, "work_authorisation": ["DE"],
         "background": {"student": "no", "degree_level": "bachelor", "study_fields": ["nursing"],
                        "experience_complete": True, "experience": {"nursing": 4, "patient care": 4}}}


def read(line):
    return needs.read({"title": "Role", "description": f"Requirements\n- {line}"})


def areas(line):
    return list(dict.fromkeys(a for need in read(line) for a in need.get("areas", ())))


def assess(line, profile=NURSE, **vacancy):
    posting = {"title": "Role", "company": "Example", "country": "DE", "description": f"Requirements\n- {line}",
               **vacancy}
    return screening.assess(posting, profile)


class Wording(unittest.TestCase):
    def test_the_employer_is_not_part_of_the_area(self):
        self.assertEqual(areas("2+ years of experience in a sales development role at a SaaS company"),
                         ["sales development"])

    def test_what_is_done_to_something_is_not_part_of_the_area(self):
        self.assertEqual(areas("Experience designing and maintaining payment systems."), ["payment systems"])

    def test_years_of_an_activity_without_the_word_experience(self):
        self.assertEqual(areas("5+ years of in-house recruiting"), ["in-house recruiting"])

    def test_a_degree_written_as_one_word_and_the_end_of_studies(self):
        self.assertEqual([n["level"] for n in read("Abgeschlossenes Masterstudium.") if n["type"] == "degree_level"],
                         ["master"])
        self.assertIn("enrolment", [n["type"] for n in read("Du bist am Ende des Bachelorstudiums.")])

    def test_knowledge_the_word_list_does_not_name_is_still_asked(self):
        found = assess("Good knowledge of ward rostering software.")
        self.assertEqual(found["decision"], "REVIEW")
        self.assertEqual([r["type"] for r in found["requirements"]], ["skill"])
        self.assertEqual(assess("Good knowledge of wound care.")["decision"], "ELIGIBLE")

    def test_language_phrases_are_not_skills(self):
        self.assertEqual([n for n in read("Gute Deutschkenntnisse in Wort und Schrift.") if n["type"] == "skill"], [])

    def test_a_wish_in_brackets_after_a_language_never_excludes(self):
        speaker = {"languages": {"english": "native", "spanish": "none"}}
        self.assertNotEqual(assess("Fluency in Spanish (strongly preferred)", speaker)["decision"], "BLOCKED")

    def test_a_minimum_level_written_short_is_read(self):
        speaker = {"languages": {"german": "b2"}}
        self.assertEqual(assess("Kommunikation auf Deutsch (mind. C1-Niveau).", speaker)["decision"], "BLOCKED")

    def test_being_a_student_as_one_of_several_ways_asks_for_none(self):
        for line in ("Whether you're a student or a freelancer, you can join.",
                     "Du studierst, hast abgeschlossen oder bringst eine Ausbildung mit."):
            self.assertNotIn(("enrolment", True), [(n["type"], n["mandatory"]) for n in read(line)], line)

    def test_marketing_and_wordpress_are_skills(self):
        for line in ("Good knowledge of marketing automation.", "Good knowledge of WordPress."):
            self.assertIn("skill", [n["type"] for n in read(line)], line)

    def test_a_preferred_item_is_wished_for_in_years_too(self):
        found = assess("A bonus: 9 years of experience.")
        self.assertEqual(found["decision"], "ELIGIBLE")


class OneTaxonomy(unittest.TestCase):
    def test_german_asks_for_what_english_states(self):
        fitter = {"background": {"experience_complete": True, "experience": {"mechanical assembly": 4}}}
        found = assess("Erfahrung in der Montage.", fitter)
        self.assertEqual([r["status"] for r in found["requirements"] if r["type"] == "experience_area"], ["met"])

    def test_an_unlisted_word_is_unknown_never_unmet(self):
        found = assess("Experience with zorbing equipment.")
        self.assertEqual([r["status"] for r in found["requirements"]], ["unknown"])

    def test_one_incidental_word_of_an_occupation_excludes_nobody(self):
        analyst = {"background": {"experience_complete": True, "experience": {"data analysis": 3}}}
        for area in ("the competitive landscape", "high-quality content", "catering to enterprise clients",
                     "a hotel booking platform", "medication safety", "automotive electronics"):
            self.assertNotEqual(assess(f"Experience in {area}.", analyst)["decision"], "BLOCKED", area)
        self.assertNotIn(occupations.LOGISTICS, occupations.families("data warehouse design"))

    def test_another_occupation_with_a_complete_list_is_unmet(self):
        found = assess("Experience in software development.")
        self.assertEqual((found["decision"], [r["status"] for r in found["requirements"]]), ("BLOCKED", ["unmet"]))


class TownNames(unittest.TestCase):
    def test_a_town_whose_english_name_is_also_a_region_is_still_far(self):
        stays = {"location": {"country": "DE", "city": "Munich", "relocate": "no"}, "work_authorisation": ["DE"]}
        for place in ("Hanover", "Köln Stadtgebiet"):
            found = assess("You work on site with the team.", stays, location=place)
            self.assertEqual(found["decision"], "BLOCKED", place)


class OtherOccupations(unittest.TestCase):
    TITLES = {occupations.FINANCE: ("Bookkeeper", "Accounts Assistant", "Steuerfachangestellte (m/w/d)"),
              occupations.HEALTH: ("Healthcare Assistant", "Stationsleitung Intensivstation", "Physiotherapist"),
              occupations.HR: ("HR Assistant", "Talent Acquisition Specialist", "L&D Coordinator"),
              occupations.HOSPITALITY: ("Hotel Manager", "Housekeeper", "Chef de Partie"),
              occupations.EDUCATION: ("Teaching Assistant", "Nursery Practitioner", "Social Worker"),
              occupations.CONSTRUCTION: ("Painter", "Carpenter", "Bauzeichner")}

    def test_titles_are_recognised(self):
        for family, titles in self.TITLES.items():
            for title in titles:
                self.assertIn(family, occupations.families(title), title)

    def test_ward_work_is_health_not_office(self):
        self.assertEqual(occupations.families("medication administration"), {occupations.HEALTH})


if __name__ == "__main__":
    unittest.main()
