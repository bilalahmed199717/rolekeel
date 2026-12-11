"""Occupation families, seniority and shortlist order. All titles and profiles are made up."""
import unittest

import helpers  # noqa: F401  (every test module runs in the sandbox)
from rolekeel import careers, occupations, relevance, shortlist

MARKETING = {"years_experience": 1, "skills": ["Google Analytics"], "qualifications": ["BA Marketing"]}
MECHANIC = {"years_experience": 6, "skills": ["SAP", "forklift"], "qualifications": ["trained industrial mechanic"]}


def level(title, profile, titles=()):
    return relevance.relevance({"title": title}, profile, titles)["level"]


class FamilyTest(unittest.TestCase):
    def test_english_german_compounds_and_gender_forms(self):
        for title, name in (("Softwareentwickler:in (m/w/d)", occupations.SOFTWARE),
                            ("Mechatroniker*in", occupations.MECHANICAL),
                            ("Lagermitarbeiter (all genders)", occupations.LOGISTICS),
                            ("Finanzbuchhalter/-in", occupations.FINANCE),
                            ("Account Executive, Mid-Market", occupations.SALES)):
            self.assertIn(name, occupations.families(title), title)

    def test_where_the_work_is_done_does_not_decide_the_occupation(self):
        self.assertEqual(occupations.families("Qualitätsbeauftragte in der Pflege"), {occupations.HEALTH})
        self.assertEqual(occupations.families("Financial Crime Operations Analyst"), {occupations.FINANCE})
        self.assertNotIn(occupations.MARKETING, occupations.families("Kommunikationselektroniker Telekommunikation"))

    def test_an_unlisted_title_is_unknown(self):
        self.assertEqual(occupations.families("Zauberlehrling"), set())
        self.assertEqual(level("Zauberlehrling", MARKETING), "unknown")


class ProfileTest(unittest.TestCase):
    def test_a_tool_does_not_name_an_occupation(self):
        self.assertEqual(relevance.profile_families(MARKETING)[0], {occupations.MARKETING})
        self.assertNotIn(occupations.IT_OPS, relevance.profile_families(MECHANIC)[0])
        self.assertEqual(level("Elektroniker (m/w/d)", MECHANIC), "adjacent")
        self.assertEqual(level("Mechatroniker (m/w/d)", MECHANIC), "on")
        self.assertEqual(level("Account Executive", MECHANIC), "unrelated")

    def test_experience_counts_and_a_little_of_it_makes_a_neighbour(self):
        profile = {"qualifications": [], "background": {"experience": {"customer support": 3, "graphic design": 0.5,
                                                                       "sales": 0}}}
        self.assertEqual(level("Customer Success Manager", profile), "on")
        self.assertEqual(level("Grafiker", profile), "adjacent")
        self.assertEqual(level("Buchhalter", profile), "unrelated")

    def test_a_target_title_matches_in_any_word_order(self):
        self.assertEqual(level("Manager, Social Media (m/f/d)", MECHANIC, ["social media manager"]), "on")


class SeniorityTest(unittest.TestCase):
    def test_levels_from_the_title(self):
        for title, found in (("Junior Data Analyst", "entry"), ("Social Media Manager", "mid"),
                             ("(Senior) Analytics Engineer", "mid"), ("Senior Data Engineer", "senior"),
                             ("Teamleiter Lager", "senior"), ("Head of Data", "executive")):
            self.assertEqual(occupations.seniority(title), found, title)

    def test_it_is_a_separate_answer(self):
        found = relevance.relevance({"title": "Head of Marketing"}, MARKETING)
        self.assertEqual((found["level"], found["seniority"], found["seniority_gap"]), ("on", "executive", 6.0))
        self.assertEqual(relevance.relevance({"title": "Head of Marketing"}, {})["seniority_gap"], 0)


class PriorityTest(unittest.TestCase):
    def result(self, score=75, competitiveness="fair", gap=0, short=0):
        return {"relevance": {"score": score, "seniority_gap": short}, "experience_gap": gap,
                "competitiveness": {"level": competitiveness}}

    def test_competitiveness_and_seniority_order_review_jobs(self):
        order = [shortlist.priority(self.result(**more)) for more in
                 ({"competitiveness": "strong"}, {}, {"competitiveness": "weak"}, {"competitiveness": "weak", "short": 3})]
        self.assertEqual(order, sorted(order, reverse=True))


class CareersTest(unittest.TestCase):
    def test_titles_outside_the_narrow_families_get_an_occupation_family(self):
        self.assertEqual(careers.family("Data Engineer"), "Data engineering")
        self.assertEqual(careers.family("Buchhalter"), "Finance and accounting")
        self.assertEqual(careers.family("Zauberlehrling"), careers.OTHER)


if __name__ == "__main__":
    unittest.main()
