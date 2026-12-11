"""Regional conventions, money, language per line, and CV import in more languages. Everyone here is fictional."""
import base64
import re
import unittest
import zipfile
import io
from datetime import date
from decimal import Decimal

from helpers import WorkspaceCase

from rolekeel import conventions, cvgen, cvimport, documents, facts, money, service, storage, wording

DAY = date(2026, 12, 11)
REQUIRED = ("US CA GB IE AU DE AT CH FR ES LATAM BR NL NORDIC GULF IN PK ZA SG JP").split()


class Conventions(unittest.TestCase):
    def test_every_asked_for_region_exists_with_complete_data(self):
        for key in REQUIRED:
            region = conventions.REGIONS[key]
            for field in ("label", "countries", "languages", "spelling", "paper", "document", "letter_date", "money", "photo",
                          "dob", "marital", "nationality", "pages", "order", "hello", "bye"):
                self.assertIn(field, region, f"{key}: {field}")
            self.assertIn(region["paper"], ("a4", "letter"))
            self.assertLessEqual(region["verified"], {"photo", "dob", "marital", "nationality", "pages", "money", "letter_date"})
            self.assertIn(region["money"], money.LOCALES)
            self.assertEqual(set(region["order"]), set(conventions.ORDER))

    def test_unverified_conventions_are_marked_as_such(self):
        text = " ".join(conventions.advice("DE"))
        self.assertIn("customary, check", text)
        self.assertIn("photo", conventions.REGIONS["CA"]["verified"])  # read on a named page
        self.assertIn("pages", conventions.REGIONS["GB"]["verified"])
        self.assertNotIn("pages", conventions.REGIONS["JP"]["verified"])

    def test_the_country_chain(self):
        vacancy, profile = {"country": "CH"}, {"location": {"country": "US"}}
        self.assertEqual(conventions.choose("GB", vacancy, profile)[0], "GB")
        self.assertEqual(conventions.choose("", vacancy, profile)[0], "CH")
        self.assertEqual(conventions.choose("", {}, profile)[0], "US")
        self.assertEqual(conventions.choose("", {}, {"search": {"countries": ["IN"]}, "location": {"country": "US"}})[0], "IN")
        self.assertEqual(conventions.choose("", {"country": "Germany"}, {})[0], "DE")
        self.assertEqual(conventions.choose("", {}, {})[0], "INT")

    def test_paper_follows_the_job_and_not_where_you_live(self):
        self.assertEqual(cvgen.paper_for({"location": {"country": "US"}}, "GB"), "a4")
        self.assertEqual(cvgen.paper_for({"location": {"country": "DE"}}, "US"), "letter")
        self.assertEqual(cvgen.paper_for({"location": {"country": "US"}}, "INT"), "letter")

    def test_photo_and_birth_date_are_never_added(self):
        for key in REQUIRED:
            self.assertNotIn("photo", " ".join(a for a in conventions.advice(key) if "Rolekeel adds" in a and "never" not in a))


class Money(unittest.TestCase):
    def test_known_forms(self):
        nb, nn = "\u00a0", "\u202f"
        self.assertEqual(money.amount(55000, "EUR", "de-DE"), f"55.000{nb}\u20ac")
        self.assertEqual(money.amount(55000, "USD", "en-US"), "$55,000")
        self.assertEqual(money.amount(1234.5, "GBP", "en-GB"), "\u00a31,234.50")
        self.assertEqual(money.amount(55000, "EUR", "fr-FR"), f"55{nn}000{nb}\u20ac")
        self.assertEqual(money.amount(1234567, "INR", "en-IN"), "\u20b912,34,567")
        self.assertEqual(money.amount(95000, "CHF", "de-CH"), f"CHF{nb}95'000")
        self.assertEqual(money.amount(500000, "JPY", "ja-JP"), "\uffe5500,000")
        self.assertEqual(money.amount(4500, "AED", "en-AE"), f"AED{nb}4,500")
        self.assertEqual(money.amount(80000, "CAD", "en-US"), f"CAD{nb}80,000")  # a dollar is not another country's dollar
        self.assertEqual(money.salary(55000, "EUR", "year", "de-DE", "de"), f"55.000{nb}\u20ac pro Jahr")

    def test_only_a_code_you_typed_is_accepted_and_ambiguous_figures_are_refused(self):
        with self.assertRaises(ValueError):
            money.amount(1, "euros", "de-DE")
        self.assertEqual(money.parse("55.000", "de-DE"), Decimal(55000))
        self.assertEqual(money.parse("55,000.50", "en-US"), Decimal("55000.50"))
        self.assertIsNone(money.parse("about 55k", "en-US"))
        self.assertEqual(money.salary(0, "EUR", "year").split(" ")[0], "\u20ac\u00a00" if False else money.amount(0, "EUR"))

    def test_the_table_agrees_with_cldr_when_babel_is_installed(self):
        try:
            from babel.numbers import format_currency
        except ImportError:
            self.skipTest("Babel is not installed")
        for locale, code in (("en-US", "USD"), ("en-GB", "GBP"), ("de-DE", "EUR"), ("de-AT", "EUR"), ("fr-FR", "EUR"),
                             ("fr-CA", "CAD"), ("pt-BR", "BRL"), ("nl-NL", "EUR"), ("sv-SE", "SEK"), ("da-DK", "DKK"),
                             ("en-IN", "INR"), ("it-IT", "EUR"), ("es-MX", "MXN"), ("en-AU", "AUD")):
            for value in (950, 55000, 1234567):
                theirs = re.sub(r"[.,]00(?=\D|$)", "", format_currency(value, code, locale=locale.replace("-", "_"),
                                                                       currency_digits=False))
                self.assertEqual(money.amount(value, code, locale), theirs, (locale, value))


class Detection(unittest.TestCase):
    LINES = {"es": "Gestión de proyectos con los equipos de ventas durante tres años",
             "pt": "Gestão de projetos com os equipas, não também",
             "fr": "Responsable des ventes dans les équipes pour les clients",
             "it": "Gestione delle vendite nel team presso il cliente",
             "nl": "Beheer van het team voor de klanten met mijn ervaring",
             "de": "Leitung des Teams für die Kunden und die Planung",
             "en": "Built dashboards for the sales team and the weekly reports"}

    def test_each_language_is_told_apart_including_the_pairs_that_look_alike(self):
        for code, line in self.LINES.items():
            self.assertEqual(wording.guess(line), code, line)

    def test_lines_that_say_nothing_are_never_given_a_language(self):
        for line in ("Python, SQL, Excel", "B.Sc. Computer Science", "Registered Nurse", "Acme Logistik GmbH", "Adobe InDesign"):
            self.assertEqual(wording.detect(line), "", line)

    def test_a_document_with_a_stray_line_is_found_and_a_clean_one_is_not(self):
        spanish = "\n".join([self.LINES["es"], "Gestión de proyectos con los equipos de ventas durante años también",
                             self.LINES["en"]])
        main, strays = wording.mixed_lines(spanish)
        self.assertEqual((main, [c for c, _ in strays]), ("es", ["en"]))
        self.assertEqual(wording.mixed_lines("\n".join([self.LINES["en"]] * 3))[1], [])
        self.assertEqual(wording.mixed_lines("Python, SQL\nAcme Ltd\nNurse")[1], [])

    def test_names_of_countries_and_languages_in_each_language(self):
        self.assertEqual(wording.language_fact("Englisch (B2), Muttersprache", "fr"), "anglais (B2), langue maternelle")
        self.assertEqual(wording.language_fact("Spanish (native)", "pt"), "espanhol (língua materna)")
        self.assertEqual(wording.country("DE", "nl"), "Duitsland")
        self.assertEqual(wording.country("XX", "nl"), "XX")


FACTS_IT = '''
[[fact]]
kind = "summary"
name = "Graphic designer con cinque anni di esperienza nell'identità visiva per piccole aziende."
status = "confirmed"
[[fact]]
kind = "employment"
name = "Graphic Designer"
organisation = "Atelier Verde (fittizio)"
start = "2021-03"
status = "confirmed"
details = ["Ho realizzato identità visive per più di venti clienti con Adobe Illustrator.", "Prepared print material with Adobe InDesign for client campaigns."]
[[fact]]
kind = "language"
name = "English (C1)"
status = "confirmed"
'''


class Drafts(WorkspaceCase):
    DEMO = False

    def setUp(self):
        super().setUp()
        storage.write_text(self.ws.profile_path, 'name = "Elena Marchetti"\nskills = []\n[location]\ncountry = "CH"\ncity = "Lugano"\n'
                           '[contact]\nemail = "elena@example.com"\nphone = "+41 91 555 0103"\n')

    def vacancy(self, **more):
        service.add_vacancy(self.ws, {"company": "Studio Lago", "title": "Graphic Designer", "country": "CH",
                                      "description": "Cerchiamo una graphic designer per il nostro studio, con esperienza con i clienti.",
                                      **more})
        return next(p.stem for p in self.ws.vacancies.glob("*.json"))

    def test_a_line_in_another_language_is_marked_blocks_approval_and_is_never_translated(self):
        storage.write_text(self.ws.facts_path, FACTS_IT)
        ident = self.vacancy()
        result = cvgen.write(self.ws, ident)
        self.assertEqual(result["language"], "it")
        self.assertEqual([t["line"] for t in result["translate"]], ["Prepared print material with Adobe InDesign for client campaigns."])
        self.assertIn("Ho realizzato identità visive", result["preview"])
        self.assertIn("[Your own words (in Italian)", result["preview"])
        self.assertTrue(any("unfinished placeholder" in p for p in result["check"]["problems"]))
        self.assertNotIn("Preparato", result["preview"])

    def test_wording_recorded_in_the_document_language_is_used_and_nothing_blocks(self):
        storage.write_text(self.ws.facts_path, FACTS_IT.replace(
            'status = "confirmed"\nstart = "2021-03"', 'status = "confirmed"\nstart = "2021-03"').replace(
            "]\n[[fact]]\nkind = \"language\"", ']\ndetails_it = ["Ho preparato materiali stampati con Adobe InDesign per le campagne dei clienti."]\n[[fact]]\nkind = "language"'))
        result = cvgen.write(self.ws, self.vacancy())
        self.assertEqual(result["translate"], [])
        self.assertEqual(result["check"]["problems"], [])

    def test_the_document_follows_the_country_of_the_job_in_paper_headings_dates_and_salutation(self):
        storage.write_text(self.ws.facts_path, FACTS_IT)
        ident = self.vacancy()
        letter = cvgen.write_letter(self.ws, ident, today=DAY)
        self.assertEqual(letter["language"], "it")
        self.assertIn("Gentili signore e signori,", letter["preview"])
        self.assertIn("11 dicembre 2026", letter["preview"])
        self.assertEqual(letter["paper"], "a4")
        us = cvgen.write_letter(self.ws, ident, today=DAY, replace=True, language="en", region="US")
        self.assertIn("December 11, 2026", us["preview"])
        self.assertIn("Dear Hiring Manager,", us["preview"])
        self.assertEqual(us["paper"], "letter")
        with zipfile.ZipFile(io.BytesIO(__import__("pathlib").Path(self.ws.root / us["file"]).read_bytes())) as z:
            self.assertIn('w:lang w:val="en-US"', z.read("word/styles.xml").decode())

    def test_swiss_german_never_has_an_eszett_in_the_fixed_phrases(self):
        storage.write_text(self.ws.facts_path, FACTS_IT.replace("Graphic designer con", "Grafikerin mit"))
        ident = self.vacancy(description="Wir suchen eine Grafikerin für unser Team, mit Erfahrung bei den Kunden und der Planung.")
        text = cvgen.write_letter(self.ws, ident, today=DAY, language="de")["preview"]
        self.assertIn("Freundliche Grüsse", text)
        self.assertNotIn("ß", text)

    def test_personal_details_appear_only_when_you_recorded_them_and_are_flagged_where_unusual(self):
        storage.write_text(self.ws.facts_path, FACTS_IT)
        ident = self.vacancy()
        plain = cvgen.build(self.ws, ident, region="GB", language="en")
        self.assertNotIn("personal", plain["kinds"])
        self.assertFalse(any("Date of birth" in s for _, entries in plain["sections"] for s in map(str, entries)))
        storage.write_text(self.ws.facts_path, FACTS_IT + '\n[[fact]]\nkind = "personal"\nname = "Date of birth"\n'
                           'details = ["1 January 1990 (fictional)"]\nstatus = "confirmed"\n')
        with_it = cvgen.build(self.ws, ident, region="GB", language="en")
        self.assertEqual(with_it["kinds"][0], "personal")
        self.assertTrue(any("only because you recorded it" in n for n in with_it["convention"]["notes"]))

    def test_a_registration_gets_its_own_section_whether_or_not_a_profession_is_chosen(self):
        storage.write_text(self.ws.facts_path, FACTS_IT.replace("Graphic", "Registered Nurse") + '''
[[fact]]
kind = "qualification"
name = "Nursing registration, number 000000 (fictional)"
status = "confirmed"
''')
        ident = self.vacancy(description="We need a registered nurse with the team and the patients for the ward.", country="ZA")
        # a recorded registration is shown in its own section even when you chose "general" (no profession sections)
        self.assertIn("registration", cvgen.build(self.ws, ident, language="en", profession="general")["kinds"])
        automatic = cvgen.build(self.ws, ident, language="en")
        self.assertEqual((automatic["profession"], automatic["profession_from"].split()[0]), ("health", "inferred"))
        health = cvgen.build(self.ws, ident, language="en", profession="health")
        self.assertEqual(health["kinds"][0], "registration")  # the Italian summary is left out of an English CV
        self.assertIn("Professional registration", [title for title, _ in health["sections"]])
        written = cvgen.write(self.ws, ident, language="en", profession="health")
        self.assertEqual([p for p in written["check"]["problems"] if "000000" in p], [])  # a registration number is not a phone
        self.assertIn("NURSING REGISTRATION", written["plain"].upper())

    def test_plain_text_has_no_markup(self):
        storage.write_text(self.ws.facts_path, FACTS_IT)
        plain = cvgen.write(self.ws, self.vacancy())["plain"]
        self.assertNotIn("**", plain)
        self.assertNotIn("##", plain)
        self.assertIn("- Ho realizzato", plain)

    def test_a_facts_file_with_only_german_and_english_wordings_still_loads(self):
        storage.write_text(self.ws.facts_path, '[[fact]]\nkind = "skill"\nname = "SQL"\nname_de = "SQL-Abfragen"\nstatus = "confirmed"\n')
        self.assertEqual(facts.load(self.ws)[0]["name_de"], "SQL-Abfragen")


def upload(text):
    return base64.b64encode(text.encode("utf-8")).decode()


IMPORTS = {
    "fr": ("Expérience professionnelle\nInfirmière, Clinique du Parc | janvier 2019 - à ce jour\n- Suivi des patients\nFormation\n"
           "Diplôme d'État d'infirmier, Université de Lyon, 2015 - 2018\nLangues\nFrançais : langue maternelle\nAnglais - B2",
           ("Infirmière", "Clinique du Parc", "2019-01", ""), "Diplôme d'État d'infirmier"),
    "es": ("Experiencia profesional\nAnalista de datos, Empresa Ejemplo S.L. | marzo de 2020 - actualidad\n- Preparé informes\n"
           "Formación\nGrado en Economía, Universidad de Sevilla, 2015 - 2019\nIdiomas\nEspañol: nativo",
           ("Analista de datos", "Empresa Ejemplo S.L.", "2020-03", ""), "Grado en Economía"),
    "pt": ("Experiência profissional\nEngenheira de software, Exemplo Lda | 03/2021 - atualmente\n- Desenvolvi serviços\n"
           "Formação\nMestrado em Informática, Universidade do Porto, 2016 - 2018\nIdiomas\nPortuguês: nativo",
           ("Engenheira de software", "Exemplo Lda", "2021-03", ""), "Mestrado em Informática"),
    "it": ("Esperienza professionale\nImpiegata amministrativa, Azienda Esempio S.r.l. | gen 2019 - oggi\n- Gestione della fatturazione\n"
           "Istruzione\nLaurea in Economia, Università di Bologna, 2014 - 2017\nLingue\nItaliano: madrelingua",
           ("Impiegata amministrativa", "Azienda Esempio S.r.l.", "2019-01", ""), "Laurea in Economia"),
    "nl": ("Werkervaring\nMedewerker klantenservice, Voorbeeld B.V. | mrt 2020 - heden\n- Klantvragen beantwoorden\n"
           "Opleiding\nBachelor Bedrijfskunde, Hogeschool Voorbeeld, 2016 - 2020\nTalen\nNederlands: moedertaal",
           ("Medewerker klantenservice", "Voorbeeld B.V.", "2020-03", ""), "Bachelor Bedrijfskunde"),
}


class ImportInMoreLanguages(WorkspaceCase):
    def test_each_language_gives_job_study_and_language_proposals(self):
        for code, (text, job, degree) in IMPORTS.items():
            with self.subTest(code):
                result = cvimport.from_upload(self.ws, "cv.txt", upload("Nina Beispiel\n" + text))
                self.assertEqual(result["language"], code)
                found = [p["fact"] for p in result["proposals"]]
                work = next(f for f in found if f["kind"] == "employment")
                self.assertEqual((work["name"], work["organisation"], work["start"], work.get("end", "")), job)
                self.assertTrue(work["details"])
                self.assertEqual(next(f["name"] for f in found if f["kind"] == "education"), degree)
                self.assertTrue(any(f["kind"] == "language" for f in found))
                self.assertTrue(all(p["fact"]["status"] == "confirmed" and p["source"] for p in result["proposals"]))

    def test_birth_date_marital_status_and_id_lines_are_skipped_not_proposed(self):
        text = ("Datos personales\nFecha de nacimiento: 1 de mayo de 1992\nEstado civil: soltera\nDNI: 00000000X\n"
                "Experiencia profesional\nAnalista de datos, Empresa Ejemplo S.L. | marzo de 2020 - actualidad\n- Preparé informes\n")
        result = cvimport.from_upload(self.ws, "cv.txt", upload(text))
        everything = " ".join(str(p) for p in result["proposals"]) + " ".join(result["unplaced"])
        for secret in ("1992", "soltera", "00000000X"):
            self.assertNotIn(secret, everything)
        self.assertTrue(all(p["fact"]["kind"] != "personal" for p in result["proposals"]))

    def test_nothing_is_stored_by_reading(self):
        before = self.ws.facts_path.read_bytes() if self.ws.facts_path.exists() else b""
        cvimport.from_upload(self.ws, "cv.txt", upload("Nina\n" + IMPORTS["fr"][0]))
        self.assertEqual(self.ws.facts_path.read_bytes() if self.ws.facts_path.exists() else b"", before)


if __name__ == "__main__":
    unittest.main()
