"""Findings of the second window test: CV headings, language detection, profession, place lines, closings, folder names.

Everyone here is fictional.
"""
import base64
import json
import unittest

from helpers import FIXTURES, WorkspaceCase

from rolekeel import conventions, cvgen, cvimport, letters, postings, service, storage, tracker, wording

CORPUS = json.loads((FIXTURES / "line_corpus.json").read_text(encoding="utf-8"))


def lines(text):
    out = []
    for line in text.strip().splitlines():
        line = line.strip()
        if line.startswith("- "):
            out.append((line[2:], True))
        elif line:
            out.append((line, False))
    return out


def kinds(result):
    return [(p["fact"]["kind"], p["fact"]["name"]) for p in result["proposals"]]


class LanguageDetection(unittest.TestCase):
    """Measured on lines the detector was and was not tuned on. Before the change, on the same lines:
    guess() was right on 38/56 (dev), 40/56 (held-out), 34/56 (fresh) and wrong on 4, 3 and 4 of them (French read as
    German, Italian as Spanish, and so on); after: 56, 56 and 54 right and none wrong (the rest "unsure")."""

    def measure(self, half):
        right = wrong = unsure = 0
        for code, group in CORPUS[half].items():
            for line in group:
                found = wording.guess(line)
                right += found == code
                unsure += found == ""
                wrong += found not in ("", code)
        return right, wrong, unsure

    def test_no_line_of_any_group_is_taken_for_another_language(self):
        for half in ("dev", "heldout", "fresh"):
            with self.subTest(half):
                right, wrong, unsure = self.measure(half)
                self.assertEqual(wrong, 0, (half, right, wrong, unsure))

    def test_most_lines_of_the_unseen_groups_are_recognised(self):
        for half in ("heldout", "fresh"):
            right, wrong, unsure = self.measure(half)
            self.assertGreaterEqual(right, 50, (half, right, wrong, unsure))  # of 56

    def test_a_french_line_is_french_not_german(self):
        self.assertEqual(wording.guess("Gestion de la caisse et accueil des clients en magasin"), "fr")
        self.assertEqual(wording.guess("Suivi des dossiers administratifs des patients"), "fr")

    def test_a_line_that_says_nothing_is_unsure_not_wrong(self):
        for line in ("Python, SQL, Excel", "Acme GmbH", "Registered Nurse", "TESOL", "Maria Example"):
            self.assertEqual(wording.guess(line), "", line)

    def test_text_in_the_documents_language_is_never_flagged(self):
        for code, group in CORPUS["dev"].items():
            for line in group:
                self.assertFalse(wording._elsewhere(line, code, "en"), (code, line))
        self.assertTrue(wording._elsewhere(CORPUS["dev"]["de"][0], "fr", "fr"))


class FrenchDocument(WorkspaceCase):
    DEMO = False

    def test_a_french_cv_with_french_lines_has_no_marked_places(self):
        storage.write_text(self.ws.profile_path, 'name = "Claire Exemple"\nskills = []\n[location]\ncountry = "FR"\ncity = "Lyon"\n'
                           '[contact]\nemail = "claire@example.com"\nphone = "+33 1 23 45 67 89"\n')
        details = [line for line in CORPUS["dev"]["fr"][:4]]
        facts = ('[[fact]]\nkind = "employment"\nname = "Assistante de gestion"\norganisation = "Exemple SARL"\n'
                 'start = "2020-03"\nstatus = "confirmed"\ndetails = ' + json.dumps(details, ensure_ascii=False) + "\n")
        storage.write_text(self.ws.facts_path, facts)
        ident = service.add_vacancy(self.ws, {"company": "Studio Lac", "title": "Assistante de gestion", "country": "FR",
                                              "description": "Nous recherchons une assistante pour la gestion des clients dans notre équipe."})["id"]
        draft = cvgen.build(self.ws, ident, language="fr")
        self.assertEqual(draft["translate"], [])
        self.assertNotIn("[Your own words", cvgen.markdown(draft))
        self.assertIn("Gestion de la caisse", cvgen.markdown(draft))


class CvHeadings(unittest.TestCase):
    def test_teaching_experience_licences_and_registration_headings_are_known(self):
        cv = """
        Maria Example
        Summary
        Primary teacher in mixed-age classes.
        Teaching experience
        Class Teacher, Example Primary School | Sep 2019 - present
        - Taught literacy and numeracy
        Education
        B.Ed. Primary Education, Example University, 2012 - 2016
        Licences and certificates
        Licensure for Professional Teachers (LPT), 2016
        TESOL Certificate, 2018
        BLS, ACLS, PALS
        Registration and licences
        Registered Teacher - Example Teaching Council, No. 000000, 2016 - present
        """
        result = cvimport.propose(lines(cv))
        found = kinds(result)
        self.assertEqual([k for k, n in found if k == "summary"], ["summary"])
        self.assertIn(("employment", "Class Teacher"), found)
        self.assertIn(("education", "B.Ed. Primary Education"), found)
        names = [n for k, n in found if k == "qualification"]
        for expected in ("Licensure for Professional Teachers (LPT)", "TESOL Certificate", "BLS", "ACLS", "PALS"):
            self.assertIn(expected, names)
        self.assertTrue(any(n.startswith("Registered Teacher") for n in names))
        self.assertFalse([n for k, n in found if k == "education" and n != "B.Ed. Primary Education"])
        self.assertEqual(result["warnings"], [])

    def test_the_headings_of_every_pack_language_and_more_are_known(self):
        employment = ("Teaching experience", "Professional experience", "Work history", "Clinical placements",
                      "Berufserfahrung", "Lehrtätigkeit", "Expérience professionnelle", "Expérience d'enseignement",
                      "Experiencia docente", "Experiencia profesional", "Experiência profissional", "Experiência docente",
                      "Esperienza lavorativa", "Esperienza didattica", "Werkervaring", "Onderwijservaring",
                      "1. Work Experience", "PROFESSIONAL EXPERIENCE:", "Relevant Teaching Experience")
        for heading in employment:
            self.assertEqual(cvimport._heading(heading), "employment", heading)
        licences = ("Registration and licences", "Licences and certificates", "Registrations", "Professional registration",
                    "Approbation", "Zulassungen und Lizenzen", "Inscriptions et autorisations d'exercer",
                    "Registro profesional", "Registos e licenças", "Iscrizioni e abilitazioni", "Registraties en bevoegdheden",
                    "Licences & Registrations")
        for heading in licences:
            self.assertEqual(cvimport._heading(heading), "licence", heading)
        qualification = ("Certifications", "Training", "Professional development", "Weiterbildung", "Formation continue",
                         "Formación continua", "Formação contínua", "Formazione continua", "Bijscholing", "Qualifications")
        for heading in qualification:
            self.assertEqual(cvimport._heading(heading), "qualification", heading)
        for heading in ("Qualifications and Training", "Education and Training", "Ausbildung", "Formation", "Istruzione", "Opleiding"):
            self.assertIn(cvimport._heading(heading), ("education", "qualification"), heading)

    def test_a_job_title_that_holds_a_heading_word_is_not_a_heading(self):
        for line in ("Customer Experience Designer", "Senior Registration Officer, Example Clinic", "Training Manager"):
            self.assertIsNone(cvimport._heading(line), line)

    def test_each_language_files_licences_as_qualification_facts_not_education(self):
        cases = {"fr": "Inscriptions et autorisations d'exercer\nInfirmière diplômée d'État, ordre exemple, n° 000000, 2018\nFormation\nDiplôme d'État d'infirmier, Université de Lyon, 2015 - 2018",
                 "es": "Registro profesional\nEnfermera colegiada, Colegio Ejemplo, 2018\nFormación\nGrado en Enfermería, Universidad de Sevilla, 2014 - 2018",
                 "pt": "Registos e licenças\nCédula profissional de enfermeira, 2018\nFormação\nLicenciatura em Enfermagem, Universidade do Porto, 2014 - 2018",
                 "it": "Iscrizioni e abilitazioni\nAbilitazione professionale infermiere, 2018\nFormazione\nLaurea in Infermieristica, Università di Torino, 2014 - 2018",
                 "nl": "Registraties en bevoegdheden\nBIG-registratie verpleegkundige, 2018\nOpleiding\nBachelor Verpleegkunde, Hogeschool Voorbeeld, 2014 - 2018",
                 "de": "Zulassungen und Lizenzen\nApprobation als Krankenpflegerin, 2018\nAusbildung\nB.Sc. Pflege, Hochschule Beispiel, 2014 - 2018"}
        for code, text in cases.items():
            with self.subTest(code):
                found = kinds(cvimport.propose(lines("Nina Beispiel\n" + text)))
                self.assertEqual(len([n for k, n in found if k == "qualification"]), 1, found)
                self.assertEqual(len([n for k, n in found if k == "education"]), 1, found)

    def test_an_inline_licences_line_and_a_capitals_heading_do_not_merge_into_the_section_above(self):
        cv = """
        Skills
        SQL, Python
        Licences: LPT, TESOL
        Languages
        English: native
        MEMBERSHIPS AND HOBBIES
        Chess club
        """
        result = cvimport.propose(lines(cv))
        found = kinds(result)
        self.assertIn(("qualification", "LPT"), found)
        self.assertNotIn(("language", "Chess club"), found)
        self.assertIn("Chess club", result["unplaced"])
        self.assertTrue(any("MEMBERSHIPS AND HOBBIES" in w for w in result["warnings"]))

    def test_jobs_under_a_summary_are_split_off_and_the_person_is_told(self):
        cv = """
        Summary
        Senior analyst with a long record.
        Example Corp Ltd, Analyst | Jan 2018 - present
        - Built reports
        Sample Bank, Intern | Jan 2016 - Dec 2016
        - Filed documents
        """
        result = cvimport.propose(lines(cv))
        found = kinds(result)
        self.assertEqual([n for k, n in found if k == "summary"], ["Senior analyst with a long record."])
        self.assertEqual(len([1 for k, _ in found if k == "employment"]), 2)
        self.assertTrue(any("heading above them was probably not recognised" in w for w in result["warnings"]))
        jobs = [p for p in result["proposals"] if p["fact"]["kind"] == "employment"]
        self.assertTrue(all(any("found under the summary" in d for d in p["doubts"]) for p in jobs))

    def test_a_long_summary_or_one_with_dates_is_flagged(self):
        long = "Careful and organised. " * 20
        result = cvimport.propose(lines("Summary\n" + long))
        self.assertTrue(any("characters long" in w for w in result["warnings"]))
        dated = cvimport.propose(lines("Summary\nWorked in schools from 2015 to 2019 and from 2020 on."))
        self.assertTrue(any("contains dates" in w for w in dated["warnings"]))
        fine = cvimport.propose(lines("Summary\nPrimary teacher in mixed-age classes."))
        self.assertEqual(fine["warnings"], [])

    def test_the_headings_are_data(self):
        data = json.loads((cvimport.resources.files("rolekeel") / "data" / "cv_headings.json").read_text(encoding="utf-8"))
        self.assertEqual(set(data["sections"]), {"summary", "employment", "education", "project", "skill", "language",
                                                 "qualification", "licence", "skip"})
        names = [n for group in data["sections"].values() for n in group]
        self.assertEqual(len(names), len(set(names)), "a heading belongs to one kind")


class ProfessionFromFacts(WorkspaceCase):
    DEMO = False
    TITLES = {"health": ("Staff Nurse", "Krankenpflegerin", "Infirmière", "Enfermera", "Enfermeira", "Infermiere",
                         "Verpleegkundige", "Midwife", "Hebamme", "Médecin", "Physiotherapeut"),
              "education": ("Primary School Teacher", "Lehrerin", "Enseignant", "Profesora de primaria", "Professora",
                            "Insegnante", "Leraar basisonderwijs"),
              "trades": ("Electrician", "Elektriker", "Électricien", "Electricista", "Eletricista", "Elettricista", "Elektricien"),
              "tech": ("Software Engineer", "Softwareentwickler", "Développeur", "Desarrollador", "Desenvolvedor",
                       "Sviluppatore", "Ontwikkelaar")}

    def test_job_titles_in_the_pack_languages_name_the_profession(self):
        for profession, titles in self.TITLES.items():
            for title in titles:
                self.assertEqual(conventions.infer_profession([{"kind": "employment", "name": title}]), profession, title)

    def test_a_licence_counts_and_unclear_facts_stay_general(self):
        self.assertEqual(conventions.infer_profession([{"kind": "employment", "name": "Sales Assistant"},
                                                       {"kind": "qualification", "name": "Registered Nurse (RN)"}]), "health")
        self.assertEqual(conventions.infer_profession([{"kind": "employment", "name": "Sales Assistant"}]), "")
        self.assertEqual(conventions.infer_profession([{"kind": "skill", "name": "Nursing"}]), "")
        self.assertEqual(conventions.infer_profession([{"kind": "employment", "name": "Nursery school teacher"}]), "education")

    def setUp(self):
        super().setUp()
        storage.write_text(self.ws.profile_path, 'name = "Nina Example"\nskills = []\n[location]\ncountry = "GB"\ncity = "Leeds"\n'
                           '[contact]\nemail = "nina@example.com"\nphone = "+44 113 496 0000"\n')

    FACTS = '''
[[fact]]
kind = "employment"
name = "Staff Nurse"
organisation = "Example Trust"
start = "2020-01"
status = "confirmed"
details = ["Cared for patients on a surgical ward."]
[[fact]]
kind = "qualification"
name = "Registered Nurse (NMC)"
organisation = "Nursing and Midwifery Council"
details = ["PIN 00A0000A"]
status = "confirmed"
[[fact]]
kind = "other"
name = "Registered Nurse (NMC)"
organisation = "Nursing and Midwifery Council"
status = "confirmed"
[[fact]]
kind = "qualification"
name = "BLS"
status = "confirmed"
'''

    def vacancy(self):
        return service.add_vacancy(self.ws, {"company": "Example Trust", "title": "Staff Nurse", "country": "GB",
                                             "description": "We need a nurse for our ward team and patients."})["id"]

    def test_a_nurse_gets_the_health_sections_by_default_and_a_registration_prints_once(self):
        storage.write_text(self.ws.facts_path, self.FACTS)
        ident = self.vacancy()
        draft = cvgen.build(self.ws, ident)
        self.assertEqual((draft["profession"], draft["kinds"][0]), ("health", "registration"))
        text = cvgen.markdown(draft)
        self.assertEqual(text.count("Registered Nurse (NMC)"), 1)
        self.assertEqual(text.count("PIN 00A0000A"), 1)
        self.assertTrue(any("Clinical experience" in t for t, _ in draft["sections"]))
        written = cvgen.write(self.ws, ident, replace=True)
        self.assertEqual(written["plain"].count("Registered Nurse (NMC)"), 1)

    def test_a_licence_has_its_section_even_with_no_profession_and_choosing_general_is_possible(self):
        storage.write_text(self.ws.facts_path, self.FACTS.replace("Staff Nurse", "Sales Assistant"))
        ident = self.vacancy()
        auto = cvgen.build(self.ws, ident)
        self.assertEqual(auto["profession"], "health")  # the licence says so
        general = cvgen.build(self.ws, ident, profession="general")
        self.assertEqual(general["profession"], "")
        self.assertIn("registration", general["kinds"])

    def test_the_control_offers_what_was_found(self):
        storage.write_text(self.ws.facts_path, self.FACTS)
        options = service.document_options(self.ws, self.vacancy())
        self.assertEqual(options["inferred_profession"], "health")
        self.assertEqual(options["professions"][0][0], "")
        self.assertIn("Health and care", options["professions"][0][1])
        self.assertIn(["general", "General (no profession sections)"], options["professions"])


class PlaceClosingAndFolders(WorkspaceCase):
    DEMO = False

    def test_the_place_line_always_uses_the_country_name(self):
        for code, name in (("NZ", "New Zealand"), ("KE", "Kenya"), ("AU", "Australia"), ("ZA", "South Africa"),
                           ("PH", "Philippines"), ("DE", "Germany")):
            self.assertEqual(wording.country(code, "en"), name)
        self.assertEqual(wording.country("KE", "de"), "Kenia")
        self.assertEqual(wording.country("Kenya", "fr"), "Kenya")
        self.assertEqual(wording.country("XX", "en"), "XX")
        storage.write_text(self.ws.profile_path, 'name = "Wanjiru Example"\nskills = []\n[location]\ncountry = "KE"\ncity = "Nairobi"\n'
                           '[contact]\nemail = "w@example.com"\nphone = "+254 20 000 0000"\n')
        storage.write_text(self.ws.facts_path, '[[fact]]\nkind = "employment"\nname = "Teacher"\nstart = "2020-01"\nstatus = "confirmed"\n')
        ident = service.add_vacancy(self.ws, {"company": "Example School", "title": "Teacher", "description": "We need a teacher."})["id"]
        self.assertEqual(cvgen.build(self.ws, ident)["contact"][-1], "Nairobi, Kenya")

    def test_every_english_salutation_has_the_closing_that_goes_with_it(self):
        for key, region in conventions.REGIONS.items():
            hello, bye = region["hello"].get("en"), region["bye"].get("en")
            if not (hello and bye):
                continue
            if key in ("US", "CA"):
                self.assertEqual(bye, "Sincerely,", key)
            elif hello.startswith("Dear Sir or Madam"):
                self.assertEqual(bye, "Yours faithfully,", key)
            else:
                self.assertIn(bye, ("Yours sincerely,", "Kind regards,"), (key, hello, bye))
            if bye == "Yours faithfully,":
                self.assertTrue(hello.startswith("Dear Sir or Madam"), (key, hello))

    def test_a_trailing_full_stop_of_a_company_name_is_not_doubled(self):
        blocks, _ = letters.compose("en", title="Analyst", company="Example Inc.", place="", reference="",
                                    date_line="1 January 2026", experience=[], education=None, extras=[], tongues=[],
                                    vocabulary={}, asked=set())
        body = " ".join(text for kind, text in blocks if kind == "body")
        self.assertIn("at Example Inc.", body)
        self.assertNotIn("..", body)
        self.assertIn("...", letters._tidy("Wait... then Acme Inc.."))

    def test_folder_names_keep_the_letters_of_any_alphabet(self):
        self.assertEqual(wording.fold("condomínios"), "condominios")
        self.assertEqual(wording.fold("Müller Straße Ørsted Łódź"), "Muller Strasse Orsted Lodz")
        self.assertEqual(wording.fold("Москва"), "Moskva")
        self.assertEqual(wording.fold("Ελλάδα"), "Ellada")
        ident = service.add_vacancy(self.ws, {"company": "Gestão de Condomínios Lda", "title": "Técnico de manutenção",
                                              "description": "Vaga em Lisboa."})["id"]
        self.assertEqual(ident, "gestao-de-condominios-lda-tecnico-de-manutencao")
        from rolekeel import boards
        self.assertEqual(boards.slug({"company": "Café Zürich", "title": "Chef de cuisine", "requisition_id": "7"}),
                         "cafe-zurich-chef-de-cuisine-7")

    def test_recording_an_application_does_not_make_it_look_like_a_second_one(self):
        first = service.add_vacancy(self.ws, {"company": "Fjord Example", "title": "Analyst", "description": "SQL daily."})["id"]
        tracker.save(self.ws, self.ws.vacancy(first), "applied", on="2026-01-05")
        detail = service.vacancy_detail(self.ws, first)
        self.assertEqual((detail["duplicate"], detail["duplicate_evidence"]), ("NEW", []))
        self.assertFalse(any(b.startswith("Duplicate check") for b in detail["blockers"]))
        # another posting of the same job is still caught, and says which application it matches
        again = service.add_vacancy(self.ws, {"company": "Fjord Example", "title": "Analyst", "description": "SQL daily.",
                                              "confirm": True})["id"]
        other = service.vacancy_detail(self.ws, again)
        self.assertIn(other["duplicate"], ("ALREADY_APPLIED", "NEEDS_REVIEW"))
        self.assertTrue(other["duplicate_evidence"])


class PastedPosting(unittest.TestCase):
    def test_labels_in_the_seven_languages_are_read(self):
        cases = (("Company: Acme Ltd\nJob Title: Developer\nLocation: Leeds, UK\nWe build things.", ("Acme Ltd", "Developer", "Leeds, UK")),
                 ("Arbeitgeber: Beispiel GmbH\nStelle: Lagerist (m/w/d)\nOrt: Hamburg\nWir suchen", ("Beispiel GmbH", "Lagerist (m/w/d)", "Hamburg")),
                 ("Entreprise : Exemple SARL\nPoste : Infirmier\nLieu : Lyon\nDescription", ("Exemple SARL", "Infirmier", "Lyon")),
                 ("Empresa: Obras Ejemplo S.L.\nPuesto: Ingeniera de obra\nUbicación: Sevilla, España", ("Obras Ejemplo S.L.", "Ingeniera de obra", "Sevilla, España")),
                 ("Empresa: Exemplo Lda\nCargo: Enfermeiro\nLocalização: Porto", ("Exemplo Lda", "Enfermeiro", "Porto")),
                 ("Azienda: Esempio S.p.A.\nPosizione: Contabile\nSede: Milano", ("Esempio S.p.A.", "Contabile", "Milano")),
                 ("Bedrijf: Voorbeeld BV\nFunctie: Verpleegkundige\nLocatie: Utrecht", ("Voorbeeld BV", "Verpleegkundige", "Utrecht")))
        for text, (company, title, location) in cases:
            found = postings.from_text(text)
            self.assertEqual((found["company"], found["title"], found["location"]), (company, title, location), text)

    def test_a_plain_first_line_is_still_the_title_and_unlabelled_text_adds_no_company(self):
        found = postings.from_text("Warehouse Operative\nWe need people to pick and pack orders.")
        self.assertEqual(found["title"], "Warehouse Operative")
        self.assertNotIn("company", found)


if __name__ == "__main__":
    unittest.main()
