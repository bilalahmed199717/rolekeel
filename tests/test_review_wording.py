"""Wording found by the focused release review."""
import unittest

import helpers  # noqa: F401  (every test module runs in the sandbox)
from rolekeel import screening


def decide(description, country="DE", **profile):
    me = {"work_authorisation": ["DE"], "years_experience": 1, "languages": {"english": "c1"}, **profile}
    vacancy = {"company": "Example (fictional)", "title": "Analyst", "country": country, "description": description}
    return screening.assess(vacancy, me)["decision"]


class Experience(unittest.TestCase):
    def test_demands_on_the_applicant_are_seen(self):
        for text in ("We are looking for someone with 5+ years of experience in analytics.",
                     "We require candidates with at least 5 years of experience.",
                     "Our ideal candidate has 7 years of experience.",
                     "Our client is seeking a candidate with 6 years of experience.",
                     "The company is looking for an engineer with 6 years of experience.",
                     "5+ years in a similar role.", "Minimum of 5 years in data analytics.",
                     "Five years of experience required."):
            self.assertEqual(decide(text), "REVIEW", text)

    def test_employer_history_is_still_ignored(self):
        self.assertEqual(decide("Our firm has 25 years of experience."), "ELIGIBLE")


class Languages(unittest.TestCase):
    def test_a_demand_is_not_cleared(self):
        for text, languages in (
                ("Fluent English required, previous experience not required.", {"english": "b1"}),
                ("Fluent French is required, a driving licence is not required.", {"english": "c1"}),
                ("Fluency in English and French (written or spoken) is required.", {"english": "native"}),
                ("Japanese is necessary for this role.", {"english": "c1"}),
                ("French is needed for this role.", {"english": "c1"}),
                ("Japanese is a requirement.", {"english": "c1"}),
                ("Very good German and English skills, French is a plus.", {"english": "c1"}),
                ("Applicants with no German skills will not be considered.", {"english": "c1"}),
                ("English B2 and German C1 are required.", {"english": "c1", "german": "b2"}),
                ("Native German speaker required.", {"english": "c1", "german": "c1"}),
                ("Fluency in English is required.", {"english": "a2"}),
                ("You must be fluent in written and spoken English.", {"english": "a2"})):
            self.assertNotEqual(decide(text, languages=languages), "ELIGIBLE", text)

    def test_negated_or_either_or_wording_does_not_block(self):
        for text in ("German isn't required.", "German is not essential.",
                     "You do not need to be fluent in German.", "Deutschkenntnisse sind kein Muss.",
                     "Fluent German or French required."):
            self.assertNotEqual(decide(text, languages={"english": "c1", "french": "native"}), "BLOCKED", text)

    def test_a_country_adjective_does_not_block(self):
        for text in ("Valid German work permit required.", "Knowledge of German labour law is required."):
            self.assertEqual(decide(text), "ELIGIBLE", text)
        # not a language demand; the licence itself is a question while the profile says nothing about one
        self.assertEqual(decide("A German driving licence is required."), "REVIEW")

    def test_citizenship_wording_is_not_a_language_block(self):
        self.assertNotEqual(decide("No German citizenship is needed for this position."), "BLOCKED")

    def test_native_of_another_language_is_not_native_english(self):
        self.assertEqual(decide("German native speaker with fluent English.",
                                languages={"english": "c1", "german": "native"}), "ELIGIBLE")
        self.assertEqual(decide("Fluent English and native Spanish.",
                                languages={"english": "c1", "spanish": "native"}), "ELIGIBLE")
        self.assertEqual(decide("Native English speaker required."), "BLOCKED")

    def test_plain_demands_still_block(self):
        for text in ("Fluent German is required.", "Fluent German is required, we do not offer relocation."):
            self.assertEqual(decide(text), "BLOCKED", text)


class Sponsorship(unittest.TestCase):
    def test_offers_and_neutral_wording_do_not_block(self):
        for text in ("If you do not have the right to work in the UK we can sponsor your visa.",
                     "Whether or not you need visa sponsorship, we encourage you to apply.",
                     "We welcome candidates with or without the need for visa sponsorship.",
                     "We do not require a degree and offer visa sponsorship.",
                     "No previous sponsorship sales experience is required."):
            self.assertEqual(decide(text, country="GB", needs_sponsorship=["GB"]), "REVIEW", text)

    def test_plain_refusals_still_block(self):
        for text in ("We cannot sponsor visas.", "If you require sponsorship, we cannot sponsor your visa.",
                     "We are unable to offer relocation and visa sponsorship."):
            self.assertEqual(decide(text, country="GB", needs_sponsorship=["GB"]), "BLOCKED", text)


if __name__ == "__main__":
    unittest.main()
