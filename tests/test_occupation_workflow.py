"""Conditions of the job, ordering across professions, and one reading per posting."""
import unittest
from unittest import mock

import helpers  # noqa: F401  (every test module runs in the sandbox)
from rolekeel import occupations, screening, shortlist
from rolekeel.rules import compare

NURSE = {"years_experience": 4, "qualifications": ["Pflegefachfrau"], "languages": {"german": "native"},
         "location": {"country": "DE"}, "work_authorisation": ["DE"], "employment_types": ["full-time"],
         "background": {"study_fields": ["nursing"], "licences": ["driving licence B"]}}


def asked(description, profile=NURSE, kind=None):
    found = compare.requirements({"title": "Pflegefachkraft", "company": "Example", "description": description}, profile)
    return [(r["type"], r["status"]) for r in found if r["mandatory"] and (kind is None or r["type"] == kind)]


class Conditions(unittest.TestCase):
    def test_short_shift_and_time_wordings_are_open_points(self):
        for line in ("Alternate weekends", "Bereitschaft zum Dreischichtdienst", "Dienstbeginn um 6 Uhr",
                     "Participation in the on-call rota"):
            self.assertEqual(asked(f"Requirements:\n- {line}", kind="hours"), [("hours", "unknown")], line)

    def test_pay_and_what_is_ruled_out_ask_nothing(self):
        for line in ("Zuschläge für Nacht- und Wochenendarbeit", "No weekend work", "Keine Nachtdienste",
                     "We pay an enhanced night rate"):
            self.assertEqual(asked(f"Requirements:\n- {line}", kind="hours"), [], line)

    def test_a_check_is_never_taken_as_missing(self):
        for line in ("Enhanced DBS disclosure", "Erweitertes Führungszeugnis", "Nachweis über Masernschutz"):
            self.assertEqual(asked(f"Requirements:\n- {line}", kind="certification"), [("certification", "unknown")], line)

    def test_registration_is_met_by_the_profession_and_otherwise_only_asked(self):
        self.assertEqual(asked("Requirements:\n- Examen in der Pflege", kind="licence"), [("licence", "met")])
        self.assertEqual(asked("Requirements:\n- Current NMC registration", kind="licence"), [("licence", "unknown")])

    def test_a_registration_is_never_taken_as_missing(self):
        teacher = {**NURSE, "qualifications": ["PGCE"], "background": {"study_fields": ["primary education"]}}
        self.assertEqual(asked("Requirements:\n- Qualified Teacher Status", teacher, "licence"), [("licence", "unknown")])

    def test_a_higher_class_covers_a_lower_one(self):
        driver = {**NURSE, "background": {"licences": ["driving licence C+E"]}}
        self.assertEqual(asked("Requirements:\n- Führerschein Klasse C", driver, "licence"), [("licence", "met")])

    def test_a_car_licence_is_not_a_lorry_licence(self):
        self.assertEqual(asked("Requirements:\n- Führerschein Klasse B", kind="licence"), [("licence", "met")])
        self.assertEqual(asked("Requirements:\n- Fahrerlaubnis der Klasse CE", kind="licence"), [("licence", "unmet")])


    def test_a_ceiling_or_a_range_is_not_a_minimum_above_your_limit(self):
        student = {**NURSE, "employment_types": ["working-student"], "search": {"max_hours_per_week": 15}}
        for line in ("Bis zu 20 Stunden wöchentlich", "up to 20 hours per week", "12 bis 20 Stunden wöchentlich"):
            self.assertEqual(asked(f"Requirements:\n- {line}", student, "hours"), [("hours", "unknown")], line)
        self.assertEqual(asked("Requirements:\n- 25 bis 30 Wochenstunden", student, "hours"), [("hours", "unmet")])

    def test_what_is_only_useful_is_not_required(self):
        driver = {**NURSE, "background": {"licences": []}}
        self.assertEqual(asked("A driving licence is useful for this post.", driver, "licence"), [])


class Routine(unittest.TestCase):
    LINES = "Requirements:\n- Alternate weekends\n- Enhanced DBS disclosure\n- Nachweis über Masernschutz"

    def screened(self, policy="balanced", description=LINES, confirmed=()):
        screening._SEEN.clear()
        profile = {**NURSE, "screening": {"policy": policy}, "confirmed": list(confirmed)}
        return screening.assess({"title": "Pflegefachkraft", "company": "Example", "country": "DE",
                                 "description": description}, profile)

    def test_they_are_listed_with_their_sentence_and_only_strict_stops_for_them(self):
        for policy, decision in (("flexible", "ELIGIBLE"), ("balanced", "ELIGIBLE"), ("strict", "REVIEW")):
            result = self.screened(policy)
            self.assertEqual(result["decision"], decision, policy)
            self.assertEqual(sum("Alternate weekends" in text for _, text in result["reasons"]), 1, policy)

    def test_the_command_line_shortlist_quotes_them(self):
        item = {"company": "Example", "title": "Pflegefachkraft", "decision": "ELIGIBLE", "verification": "unverified",
                "id": "x", "why": [], "meets": [], "uncertain": [], "confirm": ["Alternate weekends"], "next": "-"}
        self.assertIn('"Alternate weekends"', "\n".join(shortlist.report([item], {})))

    def test_what_you_cannot_meet_still_counts(self):
        no = {"employer": "Example", "type": "hours", "sentence": "Alternate weekends [duty]", "answer": "no"}
        self.assertEqual(self.screened(confirmed=[no])["decision"], "BLOCKED")
        self.assertEqual(self.screened(confirmed=[{**no, "answer": "yes"}])["decision"], "ELIGIBLE")

    def test_a_condition_of_the_job_in_the_same_posting_keeps_its_effect(self):
        for line in ("Current NMC registration", "Sachkundeprüfung nach § 34a und Führungszeugnis",
                     "A wound care certificate and a DBS check"):
            self.assertEqual(self.screened(description=f"Requirements:\n- {line}")["decision"], "REVIEW", line)


class Wordings(unittest.TestCase):
    def test_a_wish_is_not_a_demand(self):
        for line in ("Erste Erfahrung als Fahrer wäre gut", "Bankett-Erfahrung ist willkommen",
                     "Gern Vorerfahrung im U3-Bereich"):
            self.assertEqual(asked(f"Requirements:\n- {line}", kind="experience_area"), [], line)

    def test_the_same_recognition_or_licence_under_another_name(self):
        self.assertEqual(asked("Requirements:\n- Staatliche Anerkennung in einem dreijährigen Pflegeberuf",
                               kind="licence"), [("licence", "met")])
        driver = {**NURSE, "background": {"licences": ["Flurförderschein (Stapler)"]}}
        self.assertEqual(asked("Requirements:\n- Staplerschein", driver, "licence"), [("licence", "met")])


    def test_a_special_truck_certificate_is_asked_beside_the_basic_licence(self):
        driver = {**NURSE, "background": {"licences": ["Staplerschein"]}}
        found = asked("Requirements:\n- A reach truck training certificate on top of your basic forklift ticket", driver)
        self.assertIn(("certification", "unknown"), found)


class Order(unittest.TestCase):
    def test_your_own_field_stands_above_a_neighbour_and_a_senior_title_after_both(self):
        own, near, senior = ({"level": "on"}, {"level": "adjacent"}, {"level": "on", "seniority_gap": 3})
        self.assertLess(shortlist.tier(own), shortlist.tier(near))
        self.assertLess(shortlist.tier(near), shortlist.tier(senior))

    def test_professions_beyond_the_office_are_recognised(self):
        for title in ("Berufskraftfahrer (m/w/d)", "Radiographer", "Bäcker", "Archivist", "Policy Officer",
                      "Microbiologist", "Cover Supervisor"):
            self.assertTrue(occupations.families(title), title)


class OneReading(unittest.TestCase):
    def test_a_posting_is_read_once_whatever_titles_a_list_names(self):
        screening._SEEN.clear()
        vacancy = {"title": "Pflegefachkraft", "company": "Example", "description": "Requirements:\n- Alternate weekends"}
        with mock.patch.object(screening, "_assess", wraps=screening._assess) as read:
            first = screening.assess(vacancy, NURSE)
            second = screening.assess(vacancy, NURSE, titles=["Pflegefachkraft"])
        self.assertEqual(read.call_count, 1)
        self.assertEqual(first["reasons"], second["reasons"])


if __name__ == "__main__":
    unittest.main()
