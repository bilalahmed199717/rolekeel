"""Requirements read from a posting's own words. Every sentence here is made up."""
import unittest

import helpers  # noqa: F401  (puts src/ on the path)

from rolekeel import screening

GRADUATE = {"years_experience": 2, "skills": ["SQL", "Excel"], "qualifications": ["BSc Business Informatics"],
            "work_authorisation": ["DE"], "employment_types": ["full-time"],
            "location": {"country": "DE", "relocate": "maybe"}, "languages": {"english": "c1", "german": "c1"}}
ABROAD = {**GRADUATE, "work_authorisation": ["RS"], "needs_sponsorship": ["DE"],
          "location": {"country": "RS", "relocate": "no"}, "search": {"arrangements": ["remote"]}}


def assess(text, profile=GRADUATE, **fields):
    vacancy = {"company": "Example", "title": "Analyst", "description": text, "country": "DE", **fields}
    return screening.assess(vacancy, profile)


def decide(text, profile=GRADUATE, **fields):
    return assess(text, profile, **fields)["decision"]


def speaking(**languages):
    return {**GRADUATE, "languages": languages}


class Languages(unittest.TestCase):
    def test_a_strong_demand_is_unmet_with_only_the_basics(self):
        for text in ("Fluent German is required.", "Sehr gute Deutsch- und Englischkenntnisse sind erforderlich.",
                     "Verhandlungssichere Deutschkenntnisse sind zwingend."):
            self.assertEqual(decide(text, speaking(german="a2", english="c1")), "BLOCKED", text)

    def test_wording_one_step_short_is_a_question_and_a_named_level_is_not(self):
        self.assertEqual(decide("Fluent German is required.", speaking(german="b2", english="c1")), "REVIEW")
        self.assertEqual(decide("German C2 is required.", speaking(german="c1", english="c1")), "BLOCKED")

    def test_each_level_belongs_to_its_language(self):
        mine = speaking(german="c1", english="b2")
        self.assertEqual(decide("English B2 and German C1 are required.", mine), "ELIGIBLE")
        self.assertEqual(decide("Erforderlich: Deutsch (C1/C2) sowie ordentliches Englisch.", mine),
                         "ELIGIBLE")

    def test_other_languages_block_only_when_your_profile_says_none(self):
        text = "Fluent Dutch is required."
        self.assertEqual(decide(text, speaking(english="c1", dutch="none")), "BLOCKED")
        self.assertEqual(decide(text, speaking(english="c1")), "REVIEW")
        self.assertEqual(decide("A native Spanish speaker is required: native Spanish required.",
                                speaking(english="c1", spanish="b1")), "BLOCKED")

    def test_people_of_a_nationality_are_not_a_language_demand(self):
        text = "Knowing German is a bonus. Lunch with our French colleagues is a nice way to practise a language."
        self.assertNotIn("French", str(assess(text)["reasons"]))


    def test_the_quality_word_belongs_to_its_language(self):
        basics = speaking(german="a2", english="c1")
        self.assertNotEqual(decide("Fluent English and basic German are required.", basics), "BLOCKED")


class Experience(unittest.TestCase):
    def test_years_in_a_field_your_profile_does_not_show(self):
        self.assertEqual(decide("At least 2 years of experience in payroll accounting."), "REVIEW")
        self.assertEqual(decide("At least 2 years of experience with SQL."), "ELIGIBLE")

    def test_several_years_without_a_number(self):
        for text in ("Du hast mehrjährige Berufserfahrung.", "You bring several years in a similar position."):
            self.assertEqual(decide(text), "REVIEW", text)

    def test_the_employers_own_history_is_not_a_demand(self):
        text = "Unser Haus hat seit mehr als 30 Jahren Erfahrung im Handel."
        self.assertEqual(decide(text), "ELIGIBLE")


class Conditions(unittest.TestCase):
    def test_a_licence_you_do_not_list_is_a_question(self):
        self.assertEqual(decide("Führerschein Klasse B ist erforderlich."), "REVIEW")
        holder = {**GRADUATE, "qualifications": ["BSc Business Informatics", "Driving licence B"]}
        self.assertEqual(decide("Führerschein Klasse B ist erforderlich.", holder), "ELIGIBLE")

    def test_a_study_field_that_is_not_yours(self):
        self.assertEqual(decide("Your profile\nA degree in psychology."), "REVIEW")
        self.assertEqual(decide("Your profile\nA degree in computer science or business."), "ELIGIBLE")
        self.assertEqual(decide("Your profile\nA degree in any discipline, such as psychology."), "ELIGIBLE")

    def test_required_skills_you_do_not_list(self):
        self.assertEqual(decide("Requirements\nKubernetes and Terraform.\nSQL."), "REVIEW")
        self.assertEqual(decide("Requirements\nSQL and Excel."), "ELIGIBLE")

    def test_enrolment_is_asked_about_never_assumed(self):
        text = "You are currently enrolled in a Bachelor's programme."
        self.assertEqual(decide(text), "REVIEW")
        self.assertEqual(decide(text, {**GRADUATE, "employment_types": []}), "REVIEW")


    def test_a_graduate_alternative_keeps_enrolment_a_question(self):
        text = "Du studierst Informatik oder hast dein Studium abgeschlossen."
        self.assertNotEqual(decide(text), "BLOCKED")


class Places(unittest.TestCase):
    def test_a_country_read_from_the_location_only_confirms(self):
        text = "Your profile\nSQL and Excel."
        self.assertEqual(decide(text, country="", location="Berlin"), "ELIGIBLE")
        for location in ("Berlin or London", "Remote, Berlin", "Springfield", "London"):
            self.assertEqual(decide(text, country="", location=location), "REVIEW", location)
        self.assertEqual(decide("Work with us.", country="", location="Berlin"), "REVIEW")  # nothing to go by

    def test_presence_is_needed_and_you_look_only_for_remote_work(self):
        text = "We expect you in our office on three days per week."
        self.assertEqual(decide(text, ABROAD), "BLOCKED")
        self.assertEqual(decide("We build software.", ABROAD), "REVIEW")

    def test_hiring_limited_to_listed_countries(self):
        text = "For this role we can only hire in the following places:\nGermany\nAustria"
        self.assertEqual(decide(text, ABROAD, arrangement="remote"), "BLOCKED")

    def test_what_must_not_exclude_someone_abroad(self):
        for text in ("We offer an internship in data analysis.", "We build tools for on-site service teams.",
                     "Our office opens three days per week to anyone; Homeoffice is possible."):
            self.assertNotEqual(decide(text, ABROAD), "BLOCKED", text)
        hiring = "We can only hire in the following places:\nUK\nUS"
        british = {**ABROAD, "location": {"country": "GB", "relocate": "no"}}
        self.assertNotEqual(decide(hiring, british, arrangement="remote", country=""), "BLOCKED")

    def test_worldwide_in_the_location_includes_you(self):
        self.assertEqual(decide("We build software.", ABROAD, arrangement="remote", location="Remote - Worldwide",
                                country=""), "ELIGIBLE")

    def test_a_time_zone_that_suits_you_is_a_note(self):
        self.assertEqual(decide("Working hours follow the CET time zone."), "ELIGIBLE")
        self.assertEqual(decide("You must overlap with PST working hours."), "REVIEW")


if __name__ == "__main__":
    unittest.main()
