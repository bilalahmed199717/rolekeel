"""The three screening policies, relevance, and the rules that came with them. All sentences are made up."""
import json
import unittest

from helpers import WorkspaceCase

from rolekeel import screening, shortlist
from rolekeel.schema import WorkspaceError, check_profile

POLICIES = screening.POLICIES
GRADUATE = {"years_experience": 2, "skills": ["Python", "SQL", "Power BI", "Excel"],
            "qualifications": ["B.Sc. Business Informatics"], "work_authorisation": ["DE"],
            "location": {"country": "DE"}, "languages": {"german": "c1", "english": "b2"}}


def vacancy(title, description="", **more):
    return {"company": "Example GmbH", "title": title, "description": description, "country": "DE", **more}


def assess(posting, policy=None, **profile):
    me = {**GRADUATE, **profile}
    if policy:
        me["screening"] = {"policy": policy}
    return screening.assess(posting, me)


def decisions(posting, **profile):
    return [assess(posting, policy, **profile)["decision"] for policy in POLICIES]


class PolicyTest(unittest.TestCase):
    LARGE = vacancy("Data Analyst", "Requirements\nAt least 6 years of experience in data analysis.")

    def test_balanced_is_the_default_and_only_strict_blocks_a_confirmed_mandatory_gap(self):
        self.assertEqual(decisions(self.LARGE), ["ELIGIBLE", "REVIEW", "BLOCKED"])
        self.assertEqual(assess(self.LARGE)["decision"], "REVIEW")
        self.assertEqual(assess(self.LARGE)["experience_gap"], 4)

    def test_the_older_setting_still_loads_and_policy_wins_over_it(self):
        old = {"experience_shortfall": "block"}
        check_profile({**GRADUATE, "screening": old})
        self.assertEqual(screening.policy_of({"screening": old}), "strict")
        self.assertEqual(screening.policy_of({"screening": {"experience_shortfall": "review"}}), "balanced")
        self.assertEqual(screening.policy_of({"screening": {**old, "policy": "flexible"}}), "flexible")
        with self.assertRaises(WorkspaceError):
            check_profile({"screening": {"policy": "relaxed"}})

    def test_a_wish_for_experience_never_blocks(self):
        wished = vacancy("Data Analyst", "Nice to have\n6 years of experience in data analysis.")
        self.assertEqual(decisions(wished), ["ELIGIBLE"] * 3)

    def test_unknown_years_never_block(self):
        unknown = {k: v for k, v in GRADUATE.items() if k != "years_experience"}
        for policy in POLICIES:
            found = screening.assess(self.LARGE, {**unknown, "screening": {"policy": policy}})
            self.assertNotEqual(found["decision"], "BLOCKED")
            self.assertEqual(found["experience_gap"], 0)

    def test_early_career_is_not_excluded_for_fewer_years(self):
        posting = vacancy("Junior Data Analyst", "Requirements\nAt least 3 years of experience in data analysis.")
        for policy in ("flexible", "balanced"):
            self.assertNotEqual(assess(posting, policy, years_experience=0)["decision"], "BLOCKED")

    def test_no_policy_relaxes_another_block(self):
        posting = vacancy("Data Analyst", "Native English is required.")
        self.assertEqual(decisions(posting), ["BLOCKED"] * 3)


class RelevanceTest(unittest.TestCase):
    def test_levels(self):
        for title, level in (("Data Analyst", "on"), ("Werkstudent Marketing", "adjacent"),
                             ("Pflegefachkraft (m/w/d)", "unrelated"), ("Mitarbeiter (m/w/d)", "unknown")):
            self.assertEqual(assess(vacancy(title))["relevance"]["level"], level, title)

    def test_a_general_role_word_names_no_field(self):
        wind = vacancy("Projektmanager (m/w/d) Windenergie")
        self.assertEqual(assess(wind)["relevance"]["level"], "unrelated")
        text = "Planung im Anlagenbau, Baustellen und Elektrotechnik."
        self.assertEqual(assess(vacancy("Projektmanager", text))["relevance"]["level"], "unrelated")
        self.assertEqual(assess(vacancy("Projektmanager", "Viel Abwechslung."))["relevance"]["level"], "adjacent")

    def test_an_empty_profile_is_unknown_not_unrelated(self):
        found = screening.assess(vacancy("Pflegefachkraft"), {})
        self.assertEqual(found["relevance"]["level"], "unknown")

    def test_it_never_changes_the_decision(self):
        found = assess(vacancy("Pflegefachkraft"))
        self.assertEqual((found["decision"], found["relevance"]["level"]), ("ELIGIBLE", "unrelated"))

    def test_target_titles_count_and_are_part_of_the_cache_key(self):
        posting = vacancy("Erzieher")
        self.assertEqual(assess(posting)["relevance"]["level"], "unrelated")
        self.assertEqual(screening.assess(posting, GRADUATE, titles=["Erzieher"])["relevance"]["level"], "on")


class OtherFieldTest(unittest.TestCase):
    PLANT = vacancy("Projektleiter (m/w/d) Anlagenbau",
                    "Das bringen Sie mit\nAbgeschlossenes technisches Studium oder vergleichbar\n"
                    "Berufserfahrung: Erfahrung im Anlagenbau oder einem verwandten Gebiet\nWas wir bieten\nObst")

    def test_experience_in_a_far_field_is_a_question_and_the_role_is_unrelated(self):
        # a requirement that is not met is a question under every policy; only the number of years depends on it
        self.assertEqual(decisions(self.PLANT), ["REVIEW", "REVIEW", "REVIEW"])
        self.assertEqual(assess(self.PLANT)["relevance"]["level"], "unrelated")

    def test_an_engineer_is_not_asked(self):
        found = assess(self.PLANT, qualifications=["B.Eng. Maschinenbau"], skills=[], years_experience=5)
        self.assertEqual(found["decision"], "ELIGIBLE")

    def test_the_offer_section_ends_the_requirements(self):
        listed = screening.requirement_lines("Anforderungen\nSQL\nWas wir dir bieten\nErfahrung im Anlagenbau")
        self.assertEqual(listed, {"SQL"})


class WordingTest(unittest.TestCase):
    def test_or_above_is_a_minimum_not_a_choice(self):
        posting = vacancy("Data Analyst", "You have English skills at C1 level or above.")
        found = assess(posting, languages={"english": "a2"})
        self.assertEqual(found["decision"], "BLOCKED")

    def test_german_wording_for_german(self):
        for line in ("Deutsch in Wort und Schrift (C2)", "Du kommunizierst sehr gut auf Deutsch",
                     "Sehr gute schriftliche Ausdrucksweise in Deutsch"):
            self.assertEqual(assess(vacancy("Data Analyst", line), languages={"german": "none"})["decision"],
                             "BLOCKED", line)

    def test_a_level_does_not_reach_across_a_slash(self):
        found = assess(vacancy("Data Analyst", "Deutsch in Wort und Schrift (C2) / Englisch mind. B2"),
                       languages={"german": "c2", "english": "b2"})
        self.assertNotIn("block", [severity for severity, _ in found["reasons"]])
        self.assertFalse([text for _, text in found["reasons"] if "more English" in text])

    def test_a_language_named_in_german(self):
        found = assess(vacancy("Data Analyst", "Du sprichst Französisch auf C2-Niveau."))
        self.assertEqual(found["decision"], "REVIEW")
        self.assertIn("Französisch auf C2", found["reasons"][0][1])
        self.assertEqual(assess(vacancy("Data Analyst", "Wir lieben französische Küche."))["decision"], "ELIGIBLE")

    def test_staff_averages_and_licence_age_are_not_experience(self):
        for line in ("Unser Team hat durchschnittlich 11 Jahre Erfahrung.",
                     "Führerschein Klasse B seit mindestens 4 Jahren"):
            self.assertEqual(assess(vacancy("Data Analyst", line), "strict",
                                    qualifications=["BSc Business Informatics", "driving licence"])["decision"],
                             "ELIGIBLE", line)


class OrderTest(WorkspaceCase):
    DEMO = False

    def test_another_field_goes_last_and_a_gap_lowers_priority(self):
        self.ws.profile_path.write_text(
            'name = "Test"\nyears_experience = 2\nskills = ["SQL"]\nqualifications = ["BSc Business Informatics"]\n'
            'work_authorisation = ["DE"]\n', encoding="utf-8")
        for name, title, text in (("a-nurse", "Pflegefachkraft", "Schichtdienst auf der Station."),
                                  ("b-gap", "Data Analyst", "At least 6 years of experience in data analysis."),
                                  ("c-gap", "Data Analyst", "Nice to have: SQL")):
            (self.ws.vacancies / f"{name}.json").write_text(
                json.dumps(vacancy(title, text, company=name)), encoding="utf-8")
        items, _ = shortlist.build(self.ws)
        self.assertEqual([item["id"] for item in items], ["c-gap", "b-gap", "a-nurse"])


if __name__ == "__main__":
    unittest.main()
