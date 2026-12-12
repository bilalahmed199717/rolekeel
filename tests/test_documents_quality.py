"""CV import, the composed cover letter and wording by language. All people and employers are fictional."""
import base64
import json
import re
import unittest
from datetime import date

from helpers import WorkspaceCase

from rolekeel import approvals, cvgen, cvimport, documents, forms, letters, service, storage, wording
from rolekeel.schema import WorkspaceError

DAY = date(2026, 12, 10)
CV = """Kim Beispiel
kim@example.com | +49 30 000000

Berufserfahrung
Sachbearbeiterin Einkauf
Beispielwerk GmbH
03/2022 - heute
- Bestellungen in SAP angelegt
- Lieferantengespräche vorbereitet

Experience
Analyst, Example Traders Ltd | January 2019 – February 2022
- Prepared monthly reports in Excel

Education
B.Sc. Economics, Example University, 2015 - 2018

Skills
Tools: SAP, Excel

Sprachkenntnisse
Deutsch: Muttersprache
Englisch - gut (B1)

Interessen
Klettern
"""


def upload(text):
    return base64.b64encode(text.encode("utf-8")).decode()


class Import(WorkspaceCase):
    def found(self, text=CV, name="cv.txt"):
        return cvimport.from_upload(self.ws, name, upload(text))

    def test_english_and_german_sections_become_proposals_with_their_source_lines(self):
        result = self.found()
        facts = [p["fact"] for p in result["proposals"]]
        jobs = [(f["name"], f.get("organisation"), f.get("start"), f.get("end"), f.get("details"))
                for f in facts if f["kind"] == "employment"]
        self.assertEqual(jobs, [
            ("Sachbearbeiterin Einkauf", "Beispielwerk GmbH", "2022-03", None,
             ["Bestellungen in SAP angelegt", "Lieferantengespräche vorbereitet"]),
            ("Analyst", "Example Traders Ltd", "2019-01", "2022-02", ["Prepared monthly reports in Excel"])])
        self.assertEqual([f["name"] for f in facts if f["kind"] == "language"],
                         ["Deutsch (Muttersprache)", "Englisch (gut, B1)"])
        self.assertEqual([f["name"] for f in facts if f["kind"] == "skill"], ["SAP", "Excel"])
        self.assertIn("Klettern", result["unplaced"])
        flat = re.sub(r"\s+", " ", CV)
        for proposal in result["proposals"]:
            for line in proposal["source"]:  # nothing that is not in the file
                self.assertIn(line.lstrip("- "), flat)
        self.assertNotIn("kim@example.com", str(result))

    def test_reading_stores_nothing_and_leaves_the_package_as_it_was(self):
        before = self.ws.facts_path.read_bytes(), approvals.digest(self.ws, self.CHOSEN)
        self.found()
        self.assertEqual((self.ws.facts_path.read_bytes(), approvals.digest(self.ws, self.CHOSEN)), before)

    def test_one_confirmed_fact_is_added_and_an_earlier_approval_no_longer_counts(self):
        old = approvals.review(self.ws, self.CHOSEN)
        text = storage.read_user_text(self.ws.facts_path)
        fact = {**self.found()["proposals"][0]["fact"], "status": "verified", "evidence": "x"}
        cvimport.add(self.ws, fact)
        new = storage.read_user_text(self.ws.facts_path)
        self.assertTrue(new.startswith(text.rstrip("\n")))  # your comments stay
        self.assertEqual(new.count("[[fact]]"), text.count("[[fact]]") + 1)
        self.assertNotIn("verified", new[len(text.rstrip("\n")):])
        self.assertNotEqual(approvals.review(self.ws, self.CHOSEN)["digest"], old["digest"])
        with self.assertRaises(WorkspaceError):
            cvimport.add(self.ws, fact)
        with self.assertRaises(WorkspaceError):
            cvimport.add(self.ws, [fact])
        self.assertTrue(self.found()["proposals"][0]["known"])

    def test_a_job_title_with_employer_words_is_not_read_as_the_employer(self):
        text = ("Berufserfahrung\n2015 bis 2018\nSchool Teacher\nGymnasium Am Park\n- Unterricht\n"
                "03/2019 - heute\nStadtplaner\nPlanungsbüro Nordlicht\n- Pläne\n"
                "2012 - 2014: Company Secretary  Brightwater Holdings\n- Minutes\n")
        jobs = [(p["fact"]["name"], p["fact"].get("organisation")) for p in self.found(text)["proposals"]]
        self.assertEqual(jobs, [("School Teacher", "Gymnasium Am Park"), ("Stadtplaner", "Planungsbüro Nordlicht"),
                                ("Company Secretary", "Brightwater Holdings")])
        unsure = self.found("Experience\n2019 - 2020\nBarista\nBlue Cup\n- Coffee\n")["proposals"][0]
        self.assertTrue(unsure["doubts"])

    def test_a_word_table_keeps_date_and_job_together(self):
        cell = lambda *lines: "<w:tc>" + "".join(f"<w:p><w:r><w:t>{x}</w:t></w:r></w:p>" for x in lines) + "</w:tc>"
        body = ("<w:p><w:r><w:t>Berufserfahrung</w:t></w:r></w:p><w:tbl><w:tr>" + cell("08/2019 – 02/2022")
                + cell("Pflegefachfrau", "Klinikum Beispiel") + "</w:tr></w:tbl>")
        path = self.tmp / "lebenslauf.docx"
        import zipfile
        with zipfile.ZipFile(path, "w") as archive:
            archive.writestr("word/document.xml", '<w:document xmlns:w="http://schemas.openxmlformats.org/'
                             f'wordprocessingml/2006/main"><w:body>{body}</w:body></w:document>')
        fact = cvimport.propose(cvimport.lines_of(path))["proposals"][0]["fact"]
        self.assertEqual((fact["name"], fact["organisation"], fact["start"], fact["end"]),
                         ("Pflegefachfrau", "Klinikum Beispiel", "2019-08", "2022-02"))

    def test_unsupported_and_damaged_files_are_refused(self):
        for name, data in (("cv.png", "x"), ("cv.docx", "not a zip"), ("cv.txt", "")):
            with self.assertRaises(WorkspaceError):
                self.found(data, name)


class Letter(WorkspaceCase):
    def add(self, ident, title, description, **more):
        service.add_vacancy(self.ws, {"company": "Acme", "title": title, "description": description, **more})
        return ident

    def facts(self, text):
        storage.write_text(self.ws.facts_path, text)

    GERMAN = ("Du arbeitest mit SQL und Python für unser Team und du bist bei uns willkommen. Tableau ist ein Plus. "
              "Kubernetes ist ein Plus.")

    def test_every_word_comes_from_the_facts_the_posting_or_the_letter_form(self):
        for ident, language in ((self.CHOSEN, "en"), (self.add("acme-datenanalyst", "Datenanalyst", self.GERMAN), "de")):
            result = cvgen.letter(self.ws, ident, today=DAY)
            allowed = " ".join([
                self.ws.facts_path.read_text(encoding="utf-8"), self.ws.profile_path.read_text(encoding="utf-8"),
                (self.ws.vacancies / f"{ident}.json").read_text(encoding="utf-8"), *letters.TEXT[language].values(),
                *(wording.country(c, language) for c in ("DE",)), "December Dezember heute present",
                "Englisch Deutsch Muttersprache I also Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov",
                *letters._MONTHS[language], *letters._FROM.values(), *letters._TO.values(),
                *letters._UNTIL_NOW.values(), *letters._EARLIER.values()])
            known = {w.casefold() for w in re.findall(r"[^\W\d_]+", allowed)}
            written = " ".join(block[1] for block in result["blocks"])
            self.assertEqual({w for w in re.findall(r"[^\W\d_]+", written) if w.casefold() not in known}, set())
            for never in ("Tableau", "Kubernetes", "Salesforce"):
                self.assertNotIn(never, written)

    def test_a_skill_is_named_only_when_a_quoted_line_shows_it(self):
        ident = self.add("acme-analyst", "Analyst", "Python, Git and Excel daily.")
        result = cvgen.letter(self.ws, ident, today=DAY)
        written = " ".join(block[1] for block in result["blocks"])
        self.assertIn("Python", written)
        self.assertNotRegex(written, r"\b(Git|Excel)\b")  # only in the skills list: no line of work shows them
        self.assertIn("I cleaned order data with Python and SQL.", written)
        self.assertTrue(any("Git" in note for note in result["notes"]))

    def test_german_form_and_a_marked_place_instead_of_an_english_line(self):
        ident = self.add("acme-datenanalyst-m-w-d", "Datenanalyst (m/w/d)", self.GERMAN)
        path = self.ws.vacancies / f"{ident}.json"
        storage.write_json(path, {**json.loads(path.read_text(encoding="utf-8")), "requisition_id": "K-7"})
        result = cvgen.write_letter(self.ws, ident, today=DAY)
        text = result["preview"]
        for part in ("Berlin, 10. Dezember 2026", "Bewerbung als Datenanalyst, Kennziffer K-7", "Guten Tag,",
                     "\n\nich bewerbe mich um die ausgeschriebene Stelle", "Mit freundlichen Grüßen\n\n", "Anlage: Lebenslauf"):
            self.assertIn(part, text)
        self.assertNotIn("Damen und Herren", text)
        self.assertNotIn("Cleaned order data", text)
        self.assertEqual(len(result["to_complete"]), 2)
        self.assertTrue(any("placeholder" in p for p in result["check"]["problems"]))

    def test_your_german_wording_is_used_and_each_open_place_holds_back_approval(self):
        self.facts('''
[[fact]]
kind = "employment"
name = "Data Assistant"
name_de = "Datenassistenz"
organisation = "Fernlicht GmbH"
status = "confirmed"
start = "2025-01"
details = ["Cleaned order data with Python and SQL."]
details_de = ["Bestelldaten mit Python und SQL bereinigt."]

[[fact]]
kind = "language"
name = "English (B2)"
status = "confirmed"
''')
        ident = self.add("acme-datenanalyst", "Datenanalyst", self.GERMAN)
        result = cvgen.write_letter(self.ws, ident, today=DAY)
        for part in ("Seit Januar 2025 bin ich als Datenassistenz bei Fernlicht GmbH tätig.",
                     "Bestelldaten mit Python und SQL bereinigt", "Ihre Ausschreibung nennt Python und SQL",
                     "Englisch (B2)"):
            self.assertIn(part, result["preview"])
        self.assertEqual(len(result["to_complete"]), 1)
        package = approvals.review(self.ws, ident)
        self.assertTrue(any("placeholder" in b for b in package["blockers"]))
        draft = cvgen.build(self.ws, ident)
        self.assertIn("Datenassistenz", str(draft["sections"]))
        self.assertIn("Bestelldaten", str(draft["sections"]))

    def test_the_new_wording_entries_survive_the_facts_form_and_are_watched(self):
        self.facts('[[fact]]\nkind = "skill"\nname = "Welding"\nname_de = "Schweißen"\nstatus = "unsupported"\n')
        forms.save_facts(self.ws, {"facts": forms.fact_list(self.ws)["facts"]})
        self.assertIn("Schweißen", storage.read_user_text(self.ws.facts_path))
        folder = self.ws.documents / self.CHOSEN
        (folder / "note.md").write_text("Ich kann Schweißen.", encoding="utf-8")
        problems = documents.check(self.ws, self.CHOSEN, self.ws.profile())["problems"]
        self.assertTrue(any("Schweißen" in p for p in problems))


class Wording(unittest.TestCase):
    def test_only_fixed_names_change_language(self):
        self.assertEqual(wording.language_fact("German (native)", "de"), "Deutsch (Muttersprache)")
        self.assertEqual(wording.language_fact("Englisch (fließend)", "en"), "English (fluent)")
        self.assertEqual(wording.country("DE", "en"), "Germany")
        self.assertEqual(wording.country("ZZ", "de"), "ZZ")

    def test_a_past_tense_gets_I_and_nothing_else_is_reworded(self):
        self.assertEqual(letters.first_person("Led a team of 4.", "en", False), "I led a team of 4.")
        self.assertEqual(letters.first_person("Responsible for billing", "en", True), "I am responsible for billing.")
        self.assertEqual(letters.first_person("Managed a team", "en", False), "I managed a team.")
        for line in ("Maintainer of a library", "Advanced reporting in Excel", "SAP rollout", "Automated test suite",
                     "Managed services for clients"):
            self.assertEqual(letters.first_person(line, "en", False), "")
        self.assertEqual(letters.first_person("Team geführt", "de", False), "")


if __name__ == "__main__":
    unittest.main()
