"""Findings of the window re-test, round six (D4 to D13): dates in a CV, lists of places, repeated rows, a country from
the location line, letters per region, and the language of a short posting. All names and data are invented."""
import sys
import unittest
from datetime import date

from helpers import WorkspaceCase

from rolekeel import conventions, cvgen, cvimport, letters, places, postings, rules, screening, service, storage
from rolekeel.rules import geography

DAY = date(2026, 12, 11)
EU = set(places._STRICT["eu"])
EEA = set(places._STRICT.get("eea", EU | {"NO", "IS", "LI"}))
UK = {"GB"}

# (line, start, end): a period at the start of a CV entry, in the seven languages and the common forms
PERIODS = """03/2021 - présent|2021-03|
03/2021 – présent|2021-03|
mars 2021 - présent|2021-03|
mars 2021 – aujourd'hui|2021-03|
depuis mars 2021|2021-03|
depuis 03/2021|2021-03|
de mars 2021 à ce jour|2021-03|
de mars 2019 à juin 2021|2019-03|2021-06
du 01/03/2019 au 30/06/2021|2019-03|2021-06
janvier 2020 – décembre 2022|2020-01|2022-12
01/2020 — 12/2022|2020-01|2022-12
mayo 2020 - actualidad|2020-05|
desde mayo 2020 hasta la actualidad|2020-05|
de mayo de 2020 a junio de 2022|2020-05|2022-06
de enero de 2018 a la fecha|2018-01|
mar 2020 - atual|2020-03|
desde março de 2020 até o presente|2020-03|
de março de 2020 a junho de 2022|2020-03|2022-06
março de 2020 – atualmente|2020-03|
marzo 2020 - oggi|2020-03|
da marzo 2020 a oggi|2020-03|
dal marzo 2019 al giugno 2021|2019-03|2021-06
03/2020 - ad oggi|2020-03|
maart 2020 - heden|2020-03|
sinds maart 2020|2020-03|
van maart 2019 tot juni 2021|2019-03|2021-06
03/2020 – nu|2020-03|
marzec 2020 - obecnie|2020-03|
03.2020 - obecnie|2020-03|
od marca 2020 do czerwca 2022|2020-03|2022-06
od marca 2020 do dziś|2020-03|
seit März 2020|2020-03|
März 2020 - heute|2020-03|
03.2020 – heute|2020-03|
von März 2019 bis Juni 2021|2019-03|2021-06
ab März 2020 bis heute|2020-03|
from March 2019 to June 2021|2019-03|2021-06
since March 2020|2020-03|
March 2020 – Present|2020-03|
Mar 2020 – to date|2020-03|
2019 - 2021|2019|2021
2019 – current|2019|
från mars 2019 till juni 2021|2019-03|2021-06
sedan mars 2020|2020-03|
2020-03 - présent|2020-03|
enero 2019 hasta marzo 2020|2019-01|2020-03
1. März 2019 – 30. Juni 2021|2019-03|2021-06
03/2021, présent|2021-03|
Sept. 2018 - Dec. 2020|2018-09|2020-12
juil. 2018 - août 2020|2018-07|2020-08
""".splitlines()

PLACES = [
 ("You must live in the UK or an EU country.", UK|EU),
 ("You must live in the EU or the UK.", UK|EU),
 ("You must be based in the UK or EU.", UK|EU),
 ("Applicants must reside in the EU or UK.", UK|EU),
 ("Candidates must live in the United States, Canada or Mexico.", {"US","CA","MX"}),
 ("You must be located in the United States, Canada, or Mexico.", {"US","CA","MX"}),
 ("We can only hire people based in the EEA or Switzerland.", EEA|{"CH"}),
 ("Remote work is possible from the EU or the UK.", UK|EU),
 ("Remote within the UK or an EU country.", UK|EU),
 ("Remote - UK or EU only", UK|EU),
 ("Remote (EU or UK)", UK|EU),
 ("You must live in the UK and the EU.", UK|EU),
 ("You must live in any EU country or the UK.", UK|EU),
 ("You must live in one of the EU countries or the UK.", UK|EU),
 ("Sie müssen im Vereinigten Königreich oder in einem EU-Land wohnen.", UK|EU),
 ("Du lebst in Deutschland oder in der EU.", {"DE"}|EU),
 ("Du musst in der Schweiz oder im EWR leben.", EEA|{"CH"}),
 ("Vous devez résider au Royaume-Uni ou dans un pays de l'UE.", UK|EU),
 ("Vous devez habiter en France ou au Canada.", {"FR","CA"}),
 ("Candidats résidant en Belgique ou dans l'Union européenne.", EU),
 ("Debes vivir en el Reino Unido o en un país de la UE.", UK|EU),
 ("Debes residir en México o en España.", {"MX","ES"}),
 ("Solo para candidatos residentes en España o en la UE.", EU),
 ("Deve residir no Reino Unido ou em um país da UE.", UK|EU),
 ("Deve residir no Brasil ou em Portugal.", {"BR","PT"}),
 ("Apenas candidatos residentes em Portugal ou na UE.", EU),
 ("Devi risiedere nel Regno Unito o in un paese dell'UE.", UK|EU),
 ("Devi risiedere in Italia o in Svizzera.", {"IT","CH"}),
 ("Solo per candidati residenti in Italia o nell'UE.", EU),
 ("Je moet in het Verenigd Koninkrijk of in een EU-land wonen.", UK|EU),
 ("Je moet in Nederland of België wonen.", {"NL","BE"}),
 ("Alleen kandidaten die in Nederland of de EU wonen.", EU),

 ("Wohnsitz in Deutschland oder einem anderen EU-Land erforderlich.", {"DE"}|EU),
 ("Nur Bewerber mit Wohnsitz in Österreich oder der Schweiz.", {"AT","CH"}),
 ("Sie müssen in Deutschland, Österreich oder der Schweiz wohnen.", {"DE","AT","CH"}),
 ("Candidates must live in France and Belgium.", {"FR","BE"}),
 ("Applicants must be based in the US or Canada.", {"US","CA"}),
 ("Applicants must be resident in the US, UK or Ireland.", {"US","GB","IE"}),
 ("Remote - Spain or Portugal", {"ES","PT"}),
 ("Remote (Germany, Austria and Switzerland)", {"DE","AT","CH"}),
 ("Remote work is possible from Brazil or Argentina.", {"BR","AR"}),
 ("Les candidats doivent résider en France ou en Suisse.", {"FR","CH"}),
 ("Vous devez résider en France, en Belgique ou au Luxembourg.", {"FR","BE","LU"}),
 ("Télétravail possible depuis la France ou la Belgique.", {"FR","BE"}),
 ("Trabajo remoto desde España o Portugal.", {"ES","PT"}),
 ("Debes residir en Argentina, Chile o Uruguay.", {"AR","CL","UY"}),
 ("Debes vivir en la UE o en el Reino Unido.", UK|EU),
 ("Trabalho remoto no Brasil ou em Portugal.", {"BR","PT"}),
 ("Deve residir no Brasil, em Portugal ou na Espanha.", {"BR","PT","ES"}),
 ("Lavoro da remoto in Italia o in Spagna.", {"IT","ES"}),
 ("Devi risiedere in Italia, in Francia o in Germania.", {"IT","FR","DE"}),
 ("Remote werken vanuit Nederland of België.", {"NL","BE"}),
 ("Je moet in Nederland, België of Duitsland wonen.", {"NL","BE","DE"}),
 ("Je moet in de EU of het Verenigd Koninkrijk wonen.", UK|EU),
]

COUNTRY_LINES = [
 ("Registered Nurse\nAcme Care\nLocation: Manchester, United Kingdom\nWe are hiring.", "GB"),
 ("Product Designer\nAcme\nLocation: Dubai, United Arab Emirates\nShort text.", "AE"),
 ("Role: Analyst\nLocation: Manchester, UK", "GB"),
 ("Analyst\nLocation - Dubai, UAE", "AE"),
 ("Analyst\nLocation: Remote, United States", "US"),
 ("Analyst\nLocation: Toronto, Canada", "CA"),
 ("Analyst\nLocation: Sydney, NSW, Australia", "AU"),
 ("Analyst\nLocation: Austin, TX", "US"),
 ("Analyst\nLocation: London", ""),
 ("Analyst\nLocation: Remote (UK or EU only)", ""),
 ("Analyst\nLocation: Remote, UK or Ireland", ""),
 ("Analyst\nLocation: Manchester, United Kingdom; Leeds, United Kingdom", "GB"),
 ("Analyst\nLocation: Paris, France; Berlin, Germany", ""),
 ("Datenanalyst\nOrt: Berlin, Deutschland", "DE"),
 ("Datenanalyst\nStandort: Wien, Österreich", "AT"),
 ("Datenanalyst\nArbeitsort: Zürich, Schweiz", "CH"),
 ("Analyste\nLieu: Lyon, France", "FR"),
 ("Analyste\nLieu de travail : Montréal, Canada", "CA"),
 ("Analista\nUbicación: Madrid, España", "ES"),
 ("Analista\nUbicación: Ciudad de México, México", "MX"),
 ("Analista\nLocalização: São Paulo, Brasil", "BR"),
 ("Analista\nLocalização: Lisboa, Portugal", "PT"),
 ("Analista\nSede: Milano, Italia", "IT"),
 ("Analista\nSede: Roma, Italy", "IT"),
 ("Analist\nLocatie: Utrecht, Nederland", "NL"),
 ("Analist\nLocatie: Antwerpen, België", "BE"),
 ("Analityk\nLokalizacja: Kraków, Polska", "PL"),
 ("Analityk\nLokalizacja: Warszawa, Polska", "PL"),
 ("Analyst\nLocation: Mumbai, India", "IN"),
 ("Analyst\nLocation: Singapore", "SG"),
 ("Nurse\nAcme Care · Manchester, United Kingdom · Full-time\nGreat job.", "GB"),
 ("Nurse\nFounded in Paris, France we love care.", ""),
 ("Nurse\nManchester, United Kingdom\nGreat job.", "GB"),
 ("Dubai, United Arab Emirates\nSales Manager\nWe sell.", "AE"),
 ("Analyst\nLocation: Hanover, MA", "US"),
 ("Analyst\nLocation: Cairo, Egypt", "EG"),
 ("Analyst\nLocation: Lagos, Nigeria", "NG"),
 ("Analyst\nLocation: Tokyo, Japan", "JP"),
 ("Analyst\nLocation: 東京, 日本", "JP"),
 ("Analyst\nLocation: Riyadh, Saudi Arabia", "SA"),
]

SHORT_POSTINGS = [  # (text, 1 when its language can be told)  # (text, should be recognised)
 ("Hotel Receptionist, Dubai. Welcome guests at the front desk of our five star hotel in Dubai Marina. Check-in, check-out, reservations, concierge. Salary AED 6000 plus accommodation. Apply with your CV.", 1),
 ("Sales Executive Dubai. Real estate agency in Downtown Dubai seeks sales executive. Commission, visa, medical insurance, flight tickets. Experience in UAE market preferred. Send CV to hr.", 1),
 ("Barista - Dubai Mall. Coffee shop. Full time. Training provided. Staff meals. Visa and accommodation provided. Shifts: morning, evening.", 1),
 ("Accountant, Abu Dhabi. IFRS, Excel, SAP. Month end close, reconciliations, VAT returns, payroll. Bachelor degree in accounting. Immediate joiner. Visa provided by company.", 1),
 ("Driver wanted in Dubai. Valid UAE driving licence. Company vehicle. Salary AED 3500, overtime, accommodation, food.", 1),
 ("Marketing Manager - Dubai, United Arab Emirates. Lead campaigns, brand, social media, events, agencies. Budget responsibility. MBA preferred. Competitive package, tax free salary.", 1),
 ("Nurse, Manchester. NHS trust. Band 5. Registered nurse with NMC pin. Ward based, shifts, relocation support. Closing date Friday.", 1),
 ("Software Engineer, Berlin. Python, Django, PostgreSQL, Docker, AWS. Hybrid. Salary 70k. Visa sponsorship available. Team of ten engineers, product company, fintech startup.", 1),
 ("Chef de partie, Paris. Restaurant gastronomique. Cuisine française, équipe de dix personnes, service du soir. Salaire selon expérience. Logement possible.", 1),
 ("Verkäufer Hamburg. Modehaus Innenstadt, Vollzeit, Kundenberatung, Kasse, Warenpflege. Bezahlung nach Tarif, Weiterbildung, Mitarbeiterrabatt, unbefristet.", 1),
 ("Cocinero Madrid. Restaurante céntrico, jornada completa, cocina mediterránea, equipo joven, contrato indefinido, buen ambiente, salario según convenio.", 1),
 ("Cozinheiro Lisboa. Restaurante no centro, tempo inteiro, cozinha portuguesa, equipa jovem, contrato sem termo, bom ambiente, salário conforme tabela.", 1),
 ("Cameriere Roma. Ristorante in centro, tempo pieno, cucina italiana, squadra giovane, contratto indeterminato, buon ambiente, stipendio da tabella.", 1),
 ("Kok Amsterdam. Restaurant in het centrum, fulltime, Nederlandse keuken, jong team, vast contract, goede sfeer, salaris volgens cao.", 1),
 ("Warehouse operative, Leeds. Pick, pack, scan. Forklift licence helpful. Early shifts, weekends, overtime, pension, canteen. Agency work, immediate start.", 1),
 ("Dental Assistant, Dubai Healthcare City. Chairside assistance, sterilisation, patient records. DHA licence. Salary AED 4500, accommodation, annual flight.", 1),
 ("Teacher of Mathematics, Sharjah. British curriculum school. IGCSE and A level. Housing allowance, flights, medical, tuition for children. QTS preferred.", 1),
 ("Electrician Dubai Industrial City. Maintenance, wiring, panels, inspections. Trade test, 3 years UAE experience, valid driving licence, own tools.", 1),
 ("Customer Service Agent, Dubai. Call centre, inbound calls, complaints, email, chat. Arabic or English. Shifts, transport, medical insurance, visa.", 1),
 ("Project Engineer Dubai. Civil works, site supervision, drawings, BOQ, subcontractors. Autocad, Primavera. Degree in civil engineering, ten years experience.", 1),
 ("Sales Executive. Dubai. Real estate. Commission. Visa. Medical insurance. Flight tickets. Furnished accommodation. Annual leave. Bonus. Showroom. Property. Leads. Clients. Negotiation. Closing. Targets. CRM. Arabic. Hindi. Urdu. Russian.", 1),
 ("Dubai. Hotel. Front desk. Housekeeping. Bellman. Concierge. Spa therapist. Waiter. Bartender. Chef. Pastry. Steward. Laundry. Security. Driver. Gardener. Visa. Accommodation. Transport. Meals. Tips. Overtime. Uniform.", 1),
 ("Job: Receptionist. Company: Gulf Trading LLC. Location: Dubai, United Arab Emirates. Salary: AED 4,000. Hours: 9-6. Benefits: visa, insurance, ticket. Contact: hr@example.com. Deadline: 30 June.", 1),
 ("Finance Manager - Dubai - AED 25,000 - CPA - IFRS - ERP - budgeting - forecasting - audit - treasury - FP&A - reporting - banking - cash flow - consolidation - tax - team leadership - Big 4 background.", 1),
 ("Dubai warehouse supervisor. Inventory, dispatch, forklift, safety, WMS, KPIs, team of 20. Visa, accommodation, transport. Jebel Ali. Immediate. Salary 5500 AED.", 1),
 ("Graphic Designer needed. Dubai Silicon Oasis. Photoshop, Illustrator, InDesign, Figma, Premiere. Portfolio required. Visa, insurance, bonus. Full-time. Six-month probation. Start ASAP. Dubai.", 1),
 ("Lifeguard Dubai. Pool, beach, first aid, CPR, rescue, swimming, fitness. Certificate required. Shift work. Resort. Visa, meals, uniform, transport, accommodation, tips.", 1),
 ("Pharmacist, Dubai. DHA licence, retail pharmacy, dispensing, counselling, stock, insurance claims, inventory, compliance. Visa, flight, accommodation, medical.", 1),
 ("Kuukausi palkka työpaikka haetaan hakemus vapaa-aika työnantaja yritys toimisto kaupunki tehtävä vuosi päivä Kuukausi palkka työpaikka haetaan hakemus vapaa-aika työnantaja yritys toimisto kaupunki tehtävä vuosi päivä", 0),
 ("Munkahely kereset felvétel iroda város feladat vállalat jelentkezés önéletrajz állás megbízás szabadság fizetés munkaidő Munkahely kereset felvétel iroda város feladat vállalat jelentkezés önéletrajz állás megbízás szabadság fizetés munkaidő", 0),
 ("Lorem ipsum dolor sit amet consectetur adipiscing elit sed do eiusmod tempor incididunt ut labore et dolore magna aliqua Lorem ipsum dolor sit amet consectetur adipiscing elit sed do eiusmod tempor incididunt ut labore et dolore magna aliqua", 0),
]

LEVELS = {"english": "c1", "german": "c1"}
PERSON = {"location": {"country": "DE", "relocate": "no"}, "work_authorisation": ["DE"],
          "languages": {"english": "c1", "german": "c1"}, "search": {"countries": ["DE"]}}


class CvPeriods(unittest.TestCase):
    def test_every_period_is_read_with_its_start_and_end(self):
        for case in PERIODS:
            line, start, *end = case.split("|")
            with self.subTest(line):
                found = cvimport._dates(line + " Acme")
                self.assertIsNotNone(found)
                self.assertEqual((found[0], found[1], found[2]), (start, (end or [""])[0], "Acme"))

    def test_a_french_entry_keeps_its_dates_and_its_town_is_not_left_over(self):
        lines = [("EXPÉRIENCE PROFESSIONNELLE", False), ("Ingénieur logiciel", False), ("Acme SARL, Montréal", False),
                 ("03/2021 - présent", False), ("Développement d'API pour les clients", True)]
        found = cvimport.propose(lines)["proposals"]
        (job,) = [p for p in found if p["fact"]["kind"] == "employment"]
        self.assertEqual((job["fact"]["start"], job["fact"].get("end", "")), ("2021-03", ""))
        self.assertFalse([d for d in job["doubts"] if "no dates" in d])
        self.assertNotIn("03/2021", " ".join(job["doubts"]))

    def test_a_word_that_only_looks_like_a_month_is_no_period(self):
        for text in ("Marketing 2020 plan", "Marketing 2021 budget", "Mars rover 2020"):
            with self.subTest(text):
                self.assertIsNone(cvimport._dates(text))


class ListsOfPlaces(unittest.TestCase):
    def test_a_list_of_countries_and_regions_is_read_whole(self):
        for text, want in PLACES:
            with self.subTest(text):
                got = set()
                for kind, where, *_ in geography._read("", "", text):
                    if where and where != geography.WORLD:
                        got |= where
                self.assertEqual(got, want)

    def test_a_region_beside_a_country_is_not_reduced_to_the_country(self):
        vacancy = {"company": "Example Co", "title": "Analyst", "description": "You must live in the UK or an EU country."}
        (row,) = [r for r in screening.assess(vacancy, PERSON)["requirements"] if r["type"] == "residence"]
        self.assertEqual(row["status"], "met")  # Germany is in the EU
        self.assertIn("EU", row["why"])


class OneRowPerStatement(unittest.TestCase):
    def test_the_same_statement_in_the_location_and_the_title_is_one_row(self):
        vacancy = {"company": "Example Co", "title": "Analyst", "description": "Good role.\nRemote (UK or EU only)",
                   "location": "Location: Remote (UK or EU only)", "arrangement": "remote"}
        result = screening.assess(vacancy, PERSON)
        self.assertEqual(len([r for r in result["requirements"] if r["type"] == "residence"]), 1)
        self.assertEqual(len([t for s, t in result["reasons"] if "Applicants may be in" in t]), 1)

    def test_two_different_requirements_stay_two_rows(self):
        vacancy = {"company": "Example Co", "title": "Analyst",
                   "description": "You must have the right to work in the UK.\nYou must live in the UK."}
        types = [r["type"] for r in screening.assess(vacancy, PERSON)["requirements"]]
        self.assertIn("authorisation", types)
        self.assertIn("residence", types)

    def test_an_authorisation_row_without_answer_controls_is_not_shown_next_to_the_real_one(self):
        vacancy = {"company": "Example Co", "title": "Registered Nurse", "location": "Manchester",
                   "description": "Nurse for our clinic in Manchester. You must have the right to work in the UK."}
        rows = [r for r in screening.assess(vacancy, PERSON)["requirements"] if r["type"] == "authorisation"]
        self.assertTrue(rows)
        for row in rows:
            self.assertTrue(row.get("answerable") or row["status"] != "unknown" or row.get("fact"), row)

    def test_tidy_keeps_a_row_that_asks_something_and_drops_one_that_only_reports(self):
        from rolekeel.rules import compare
        asked = {"type": "authorisation", "status": "unknown", "quote": "Right to work in the UK", "why": "asked",
                 "answerable": True, "answers": ["yes", "partly", "no"], "mandatory": True}
        bare = {"type": "authorisation", "status": "unknown", "quote": "", "why": "No country given", "mandatory": True}
        self.assertEqual(compare.tidy([bare, asked]), [asked])
        self.assertEqual(compare.tidy([dict(asked, fact="work_authorisation")]), [dict(asked, fact="work_authorisation")])


class CountryFromTheLocationLine(unittest.TestCase):
    def test_the_country_is_read_from_a_city_and_country_line(self):
        for text, want in COUNTRY_LINES:
            with self.subTest(text):
                self.assertEqual(postings.from_text(text).get("country", ""), want)

    def test_an_unlabelled_line_needs_a_known_town(self):
        self.assertEqual(postings.from_text("Nurse\nFounded in Paris, France we love care.").get("country", ""), "")

    def test_a_posting_page_with_json_ld_but_no_address_country_gets_it_from_the_locality(self):
        page = ('<script type="application/ld+json">{"@type": "JobPosting", "title": "Nurse", "description": "Care work.", '
                '"hiringOrganization": {"name": "Acme Care"}, "jobLocation": {"address": {"addressLocality": '
                '"Manchester, United Kingdom"}}}</script>')
        self.assertEqual(postings.from_page(page)["fields"].get("country"), "GB")


class Letters(WorkspaceCase):
    DEMO = False
    FACTS = '''
[[fact]]
kind = "employment"
name = "Designer"
organisation = "Atelier Verde (fictional)"
start = "2021-03"
status = "confirmed"
details = ["Prepared print material for client campaigns."]
'''

    def setUp(self):
        super().setUp()
        storage.write_text(self.ws.profile_path, 'name = "Elena Marchetti"\nskills = []\n[location]\ncountry = "CH"\ncity = "Lugano"\n'
                           '[contact]\nemail = "elena@example.com"\nphone = "+41 91 555 0103"\n')
        storage.write_text(self.ws.facts_path, self.FACTS)
        service.add_vacancy(self.ws, {"company": "Studio Lago", "title": "Designer", "country": "BR",
                                      "description": "Procuramos um designer para a nossa equipe, com experiência com clientes."})
        self.ident = next(p.stem for p in self.ws.vacancies.glob("*.json"))

    def text(self, language, region):
        return "\n".join(t for _, t in cvgen.letter(self.ws, self.ident, today=DAY, language=language, region=region)["blocks"])

    def test_a_brazilian_letter_is_not_written_in_european_portuguese(self):
        text = self.text("pt", "BR")
        self.assertIn("Venho me candidatar", text)
        self.assertIn("trajetória", text)
        for european in ("candidatar-me", "percurso", "Línguas"):
            self.assertNotIn(european, text)

    def test_a_portuguese_letter_keeps_the_european_phrases(self):
        text = self.text("pt", "PT")
        self.assertIn("Venho candidatar-me", text)
        self.assertNotIn("me candidatar à", text)

    def test_spanish_in_latin_america_and_in_spain(self):
        latin, spain = self.text("es", "LATAM"), self.text("es", "ES")
        self.assertIn("Postulación al puesto", latin)
        self.assertIn("postularme", latin)
        self.assertIn("Candidatura al puesto", spain)
        self.assertNotIn("postularme", spain)

    def test_french_in_canada_says_entrevue_and_in_france_entretien(self):
        self.assertIn("entrevue", self.text("fr", "CA"))
        self.assertNotIn("entrevue", self.text("fr", "FR"))
        self.assertIn("entretien", self.text("fr", "FR"))

    def test_an_english_letter_names_its_enclosure_by_the_local_document(self):
        self.assertIn("Enclosure: Resume", self.text("en", "US"))
        self.assertIn("Enclosure: CV", self.text("en", "GB"))
        self.assertIn("December 11, 2026", self.text("en", "US"))
        self.assertIn("11 December 2026", self.text("en", "AU"))

    def test_the_variants_are_marked_customary_check(self):
        for region in ("BR", "PT", "LATAM", "CA"):
            self.assertIn("customary, check", " ".join(conventions.REGIONS[region]["notes"]), region)

    def test_every_variant_only_overrides_phrases_the_base_text_has(self):
        for tag, words in letters.VARIANTS.items():
            base = letters.TEXT[tag.split("-")[0]] if tag != "en-resume" else letters.TEXT["en"]
            self.assertLessEqual(set(words), set(base), tag)


class ShortPostings(unittest.TestCase):
    def test_a_short_posting_of_nouns_is_recognised_and_gibberish_is_not(self):
        for text, known in SHORT_POSTINGS:
            with self.subTest(text[:50]):
                said = [m for _, m in rules.language_reasons(text, LEVELS)
                        if "not recognised" in m or "appears to be in" in m or "not read" in m or "script" in m]
                self.assertEqual(not said, bool(known), said)


if __name__ == "__main__":
    unittest.main()
