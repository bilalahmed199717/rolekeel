"""Defects an independent tester reported. Fictional people and postings only."""
import unittest

from helpers import WorkspaceCase

from rolekeel import analytics, cvgen, documents, facts, screening, storage
from rolekeel.rules import other

try:
    import phonenumbers
except ImportError:
    phonenumbers = None

DATES = ["05/2017 – 02/2021", "04/2021 - 03/2026", "06.2013 - 03.2017", "09/2015 — 08/2018", "05-2017 - 02-2021",
         "2017 - 2021", "2019 to 2021", "(2015-2018)", "2012/13 - 2016/17", "01.04.2019 - 31.03.2021",
         "1.9.15 - 31.7.18", "01.04. - 31.07.2019", "05 - 08/2019", "05/17 - 02/21", "2019-04-01 - 2021-03-31",
         "08/09/2015 - 09/10/2018", "03/2020 bis 04/2022", "01/2019–heute", "seit 06.2013", "12.03.1990",
         "WS 2015/16 - SS 2019", "Seit 06.2013 - 03.2017, 20 Stunden", "04/2021 - 03/2026\t05/2017 – 02/2021"]
# wrong numbers, with the region whose national format each is written in
WRONG = [("030 23125123", "DE"), ("0170/9876543", "DE"), ("+49 30 2017 2021", "DE"), ("0049 30 23125123", "US"),
         ("05/2017 – 02/2021 030 23125123", "GB"), ("2017 - 2021 0170 9876543", "AT"), ("030 2019 2021", "DE"),
         ("0170 2019 2021", "DE"), ("Tel. 05/2017: 0170-9876543", "DE"), ("020 7946 0958", "GB")]
OWN = "491701234567"


class Dates(unittest.TestCase):
    def test_a_date_is_no_telephone_number(self):
        for region in ("DE", "AT", "CH", "GB", "US", "IN", ""):
            for text in DATES:
                with self.subTest(region=region, text=text):
                    self.assertEqual(documents._wrong_phones(text, OWN, region), [])

    def test_international_numbers_are_still_reported(self):
        for text in ("05/2017 - 02/2021 +49 30 000000","0049 170 9876543 (2017 - 2021)"):
            self.assertTrue(documents._wrong_phones(text, OWN, "DE"), text)

    @unittest.skipUnless(phonenumbers, "optional phonenumbers library")
    def test_national_numbers_are_still_reported(self):
        for text, region in WRONG:
            with self.subTest(text=text, region=region):
                self.assertTrue(documents._wrong_phones(text, OWN, region))


class RegistrationNumbers(unittest.TestCase):
    """Fictional registration and licence numbers hold runs of 00 and are not telephone numbers."""
    NUMBERS = ["Registration: NMW0001234567", "AHPRA NMW0001234567 (current)", "Reg. no 0001234567",
               "AHPRA registration number: 0001 0012 3456", "Licence no. 0012 3456 7890", "NMC PIN 00123456",
               "Registriernummer 0001234567", "Registered nurse, MED0001234567, Sydney", "Approbation Nr. 0012345678"]
    PHONES = ["Tel 0049 30 23125123", "Registration NMW0001234567, Tel 0049 30 23125123", "TEL0049 30 23125123",
              "Registration 0001234567 and phone 0049 170 9876543", "Mobile: 0061 412 345 678",
              "AHPRA NMW0001234567\n+61 412 345 678", "Tel. +61 2 9876 5432"]

    def test_a_registration_number_is_no_telephone_number(self):
        for region in ("AU", "DE", "GB", ""):
            for text in self.NUMBERS:
                with self.subTest(region=region, text=text):
                    self.assertEqual(documents._wrong_phones(text, OWN, region), [])

    def test_a_wrong_telephone_number_is_still_reported(self):
        for text in self.PHONES:
            with self.subTest(text=text):
                self.assertTrue(documents._wrong_phones(text, OWN, "AU"))


class Requirements(unittest.TestCase):
    NURSE = {"qualifications": ["Gesundheits- und Krankenpflegerin (examiniert)"], "years_experience": 8,
             "languages": {"german": "native", "english": "b2"}}

    def read(self, description, profile, **vacancy):
        return screening.assess({"title": "Leitung", "company": "Example", "description": description, **vacancy},
                                profile)

    def status(self, description, profile, kind="certification"):
        return [r["status"] for r in self.read(description, profile)["requirements"] if r["type"] == kind]

    def test_a_further_training_is_not_shown_by_the_profession(self):
        for line in ("Examinierte Pflegefachkraft mit Weiterbildung zur Pflegedienstleitung (zwingend erforderlich)",
                     "Weiterbildung zur Pflegedienstleitung (zwingend erforderlich)",
                     "Zertifikat Pflegedienstleitung (zwingend erforderlich)",
                     "Fachweiterbildung Intensivpflege erforderlich"):
            with self.subTest(line=line):
                self.assertEqual(self.status("Dein Profil\n- " + line, self.NURSE), ["unknown"])
        held = {**self.NURSE, "qualifications": [*self.NURSE["qualifications"], "Weiterbildung Pflegedienstleitung"]}
        self.assertEqual(self.status("Dein Profil\n- Weiterbildung zur Pflegedienstleitung erforderlich", held), ["met"])
        assistant = {**self.NURSE, "qualifications": ["Pflegehelferin"]}
        self.assertEqual(self.status("Dein Profil\n- Examinierte Pflegefachkraft", assistant), ["unknown"])

    def test_an_offer_elsewhere_or_a_no_changes_nothing_else(self):
        line = ("Examinierte Pflegefachkraft mit Weiterbildung zur Pflegedienstleitung (zwingend erforderlich), "
                "Möglichkeit zur Teilzeit")
        self.assertEqual(self.status("Dein Profil\n- " + line, self.NURSE), ["unknown"])
        for line in ("Keine Weiterbildung zur Pflegedienstleitung erforderlich", "CIPD Level 5 is not required"):
            with self.subTest(line=line):
                self.assertEqual(self.status("Dein Profil\n- " + line, self.NURSE), [])

    def test_every_wording_of_a_nurse_counts(self):
        for held in ("Krankenschwester", "Ausbildung Altenpflege", "Examen Gesundheits- und Krankenpflege",
                     "Pflegefachmann"):
            with self.subTest(held=held):
                found = self.status("Dein Profil\n- Examinierte Pflegefachkraft", {"qualifications": [held]})
                self.assertEqual(found, ["met"])

    def test_years_in_a_field_are_not_years_of_leading_it(self):
        profile = {"qualifications": ["Krankenschwester"], "years_experience": 8}
        for line, kind in (("Erfahrung als Pflegedienstleitung erforderlich", "experience_area"),
                           ("5 Jahre Erfahrung als Pflegedienstleitung", "experience_years")):
            with self.subTest(line=line):
                self.assertNotIn("met", self.status("Dein Profil\n- " + line, profile, kind))

    def test_nursing_experience_is_not_experience_of_leading_it(self):
        profile = {**self.NURSE, "background": {"experience": {"Pflege": 8}}}
        found = self.status("Dein Profil\n- Erfahrung als Pflegedienstleitung erforderlich", profile, "experience_area")
        self.assertNotIn("met", found)

    def test_a_qualification_level_counts(self):
        asked = "Requirements\n- CIPD Level 7 qualification is essential"
        for held, status in (("CIPD Level 3 Certificate", "unknown"), ("CIPD", "unknown"),
                             ("CIPD Level 7 Advanced Diploma", "met")):
            with self.subTest(held=held):
                self.assertEqual(self.status(asked, {"qualifications": [held]}), [status])

    def test_one_of_two_named_qualifications_is_enough(self):
        asked = "Requirements\n- ACCA or CIMA qualified is essential"
        self.assertEqual(self.status(asked, {"qualifications": ["ACCA"]}), ["met"])
        self.assertEqual(self.status(asked, {"qualifications": ["AAT"]}), ["unknown"])

    def test_welsh_is_read(self):
        for levels, status in (({"english": "native"}, "unknown"), ({"english": "native", "welsh": "none"}, "unmet"),
                               ({"english": "native", "welsh": "c2"}, None)):
            found = self.status("Fluent Welsh is essential.", {"languages": levels}, "language")
            self.assertEqual(found[:1], [status] if status else [], levels)

    def test_years_in_an_area_do_not_contradict_the_total(self):
        result = self.read("Requirements\n- 5 years of experience in employee relations", {"years_experience": 8})
        said = " ".join(text for _, text in result["reasons"])
        self.assertIn("8 years altogether, not how many", said)
        self.assertNotIn("does not say how many you have", str(result["requirements"]))

    def test_plain_german_is_recognised(self):
        advert = ("Pflegefachkraft gesucht. Aufgaben: Grundpflege, Behandlungspflege, Dokumentation, "
                  "Medikamentengabe, Wundversorgung, Angehörigenberatung, Tourenplanung. Profil: abgeschlossene "
                  "Ausbildung, Führerschein Klasse B, Teamfähigkeit, Zuverlässigkeit, Einfühlungsvermögen. "
                  "Angebot: Tarifvergütung, Jahressonderzahlung, Betriebsrente, Dienstwagen, Fortbildungen.")
        found = other.readability(advert, {"german": "native"}, screening.rules.LANGUAGE_RULES)
        self.assertEqual(found, [])

    def test_hybrid_in_the_wording(self):
        profile = {"search": {"arrangements": ["hybrid"]}}
        said = str(self.read("HR role (hybrid, 2 days in office).", profile)["reasons"])
        self.assertNotIn("does not say whether", said)
        self.assertIn("does not say whether", str(self.read("We run a hybrid cloud.", profile)["reasons"]))

    def test_a_job_board_footer_asks_for_no_english(self):
        text = "Wir suchen Verstärkung.\nFind more English Speaking Jobs in United Kingdom on Arbeitnow"
        said = str(self.read(text, {"languages": {"german": "native", "english": "none"}})["reasons"])
        self.assertNotIn("English", said)
        text = "We need support.\nFind more German Speaking Jobs in Germany on Arbeitnow"
        said = str(self.read(text, {"languages": {"english": "native", "german": "none"}})["reasons"])
        self.assertNotIn("German", said)


class Cv(WorkspaceCase):
    def test_the_german_cv_passes_its_own_document_check(self):
        storage.write_text(self.ws.facts_path, '''
[[fact]]
kind = "employment"
name = "Analystin"
organisation = "Beispiel GmbH"
start = "2017-05"
end = "2021-02"
status = "confirmed"

[[fact]]
kind = "education"
name = "BSc Informatik"
start = "2013-06"
end = "2017-03"
status = "confirmed"
''')
        made = cvgen.write(self.ws, self.CHOSEN, language="de")
        self.assertIn("Mai 2017 – Februar 2021", made["preview"])
        self.assertEqual([p for p in made["check"]["problems"] if "phone" in p], [])

    def test_native_is_not_printed_in_capitals(self):
        self.assertEqual(facts.level_label("native"), "native")
        self.assertEqual(facts.level_label("b2"), "B2")

    def test_a_fact_recorded_in_capitals_is_printed_as_a_word(self):
        storage.write_text(self.ws.facts_path, '''
[[fact]]
kind = "language"
name = "English (NATIVE)"
status = "confirmed"
''')
        preview = cvgen.write(self.ws, self.CHOSEN)["preview"]
        self.assertIn("English (native)", preview)
        self.assertNotIn("NATIVE", preview)

    def test_newest_education_comes_first(self):
        written = [{"kind": "education", "name": "Abitur"}, {"kind": "education", "name": "BSc Nursing"},
                   {"kind": "education", "name": "MSc Health Management"}]
        self.assertEqual([f["name"] for f in cvgen._newest(written)],
                         ["MSc Health Management", "BSc Nursing", "Abitur"])
        dated = [{"kind": "education", "name": name, "start": start, "end": end} for name, start, end in
                 (("first", "10.2009", "09.2012"), ("third", "09/2018", "06/2020"), ("second", "2013", "Mar 2016"))]
        self.assertEqual([f["name"] for f in cvgen._newest(dated)], ["third", "second", "first"])


class Insights(unittest.TestCase):
    def test_a_category_read_from_the_title_is_not_missing(self):
        records = [{"id": str(n), "title": title, "status": "applied", "history": []}
                   for n, title in enumerate(("Nurse", "Nurse", "Pilot"))]
        data = analytics.summary(records, category_of=lambda title: "care" if title == "Nurse" else None)
        self.assertEqual(data["missing"]["category"], 1)
        self.assertEqual(data["by_category"]["care"]["applications"], 2)


if __name__ == "__main__":
    unittest.main()
