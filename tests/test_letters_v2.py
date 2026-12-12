"""Cover letters: a saved motivation paragraph is only a suggestion in the marked place, the contact is named only when
the posting names one, short work experience leads with studies, and a letter stays on one page."""
import unittest
import zipfile
from datetime import date

from helpers import WorkspaceCase  # noqa: F401  (also puts src/ on the path)
from rolekeel import cvgen, documents, letters, service, storage
from rolekeel.schema import WorkspaceError

DAY = date(2026, 12, 11)
PROFILE = ('name = "Noor Haddad"\nskills = []\n[location]\ncountry = "GB"\ncity = "Leeds"\n'
           '[contact]\nemail = "noor@example.com"\nphone = "+44 20 5550 0121"\n')
FACTS = '''
[[fact]]
kind = "education"
name = "B.Sc. Environmental Science"
organisation = "Northgate University (fictional)"
start = "2023-10"
status = "confirmed"
details = ["Coursework in statistics and field sampling."]
[[fact]]
kind = "employment"
name = "Intern"
organisation = "Greenfield Lab (fictional)"
start = "2025-07"
end = "2025-09"
status = "confirmed"
details = ["Collected water samples at river sites.", "Entered the results into Excel sheets."]
[[fact]]
kind = "project"
name = "Campus recycling survey"
start = "2025-02"
end = "2025-05"
status = "confirmed"
details = ["Analysed the survey answers in Excel and wrote a short summary."]
[[fact]]
kind = "skill"
name = "Excel"
status = "confirmed"
'''
POSTING = ("We are looking for a working student to support our team with Excel and data analysis. "
           "You study environmental science. Docker and Kubernetes experience is a plus.")


class Letters(WorkspaceCase):
    DEMO = False

    def setUp(self):
        super().setUp()
        storage.write_text(self.ws.profile_path, PROFILE)
        storage.write_text(self.ws.facts_path, FACTS)

    def vacancy(self, description=POSTING, **more):
        service.add_vacancy(self.ws, {"company": "Greenfield Analytics (fictional)", "title": "Working Student Data",
                                      "country": "GB", "location": "Leeds", "required_skills": ["Excel"],
                                      "description": description} | more)
        return sorted(self.ws.vacancies.glob("*.json"), key=lambda f: f.stat().st_mtime_ns)[-1].stem

    def draft(self, ident, **more):
        return cvgen.write_letter(self.ws, ident, today=DAY, replace=True, language="en", **more)

    # -- the saved paragraph
    def test_a_saved_paragraph_is_offered_unchanged_but_the_mark_still_blocks_approval(self):
        letters.save_motivation(self.ws, "Data", "I want to learn how data work is done in a team.", "student, GB", "en")
        ident = self.vacancy()
        result = self.draft(ident)
        self.assertEqual(result["suggested"]["name"], "Data")
        self.assertIn("I want to learn how data work is done in a team.", result["plain"])
        self.assertTrue(result["to_complete"] and "saved paragraph" in result["to_complete"][0])
        self.assertTrue(any("unfinished placeholder" in p for p in result["check"]["problems"]))
        # deleting the mark is the confirmation for this application
        path = self.ws.root / result["file"]
        with zipfile.ZipFile(path) as z:
            xml = z.read("word/document.xml").decode("utf-8")
        mark = result["to_complete"][0]
        self.assertIn(mark.replace("&", "&amp;"), xml)
        rewritten = path.with_name("edited.docx")
        with zipfile.ZipFile(path) as source, zipfile.ZipFile(rewritten, "w") as target:
            for item in source.namelist():
                data = source.read(item)
                if item == "word/document.xml":
                    data = data.decode("utf-8").replace(mark.replace("&", "&amp;"), "").encode("utf-8")
                target.writestr(item, data)
        rewritten.replace(path)
        self.assertEqual([p for p in documents.check(self.ws, ident, self.ws.profile())["problems"] if "placeholder" in p], [])

    def test_a_paragraph_in_another_language_or_with_no_fitting_tag_is_not_offered(self):
        letters.save_motivation(self.ws, "Deutsch", "Ich arbeite gern mit Daten und möchte im Team lernen.", "student", "de")
        letters.save_motivation(self.ws, "Nurse", "I want to care for people on a ward.", "nurse, hospital", "en")
        result = self.draft(self.vacancy())
        self.assertIsNone(result["suggested"])
        self.assertIn(letters.BLANK, result["plain"])

    def test_the_best_matching_paragraph_wins_and_a_paragraph_without_tags_is_only_general(self):
        letters.save_motivation(self.ws, "General", "I like analysis work.", "", "en")
        letters.save_motivation(self.ws, "Fits", "Environmental data is what I study and want to work on.", "environmental, student", "en")
        self.assertEqual(self.draft(self.vacancy())["suggested"]["name"], "Fits")

    def test_the_store_keeps_your_text_and_refuses_an_empty_or_unknown_one(self):
        rows = letters.save_motivation(self.ws, "A", "Plain text, [with brackets].", "x", "en")
        self.assertEqual(rows[0]["text"], "Plain text, [with brackets].")
        with self.assertRaises(WorkspaceError):
            letters.save_motivation(self.ws, "B", "  ", "x", "en")
        with self.assertRaises(WorkspaceError):
            letters.save_motivation(self.ws, "B", "text", "x", "xx")
        self.assertEqual(letters.motivation_route(self.ws, {"action": "remove", "paragraph": rows[0]["id"]})["paragraphs"], [])

    # -- the contact
    def test_the_salutation_names_a_contact_only_when_the_posting_labels_one(self):
        self.assertEqual(letters.named_contact("Contact: Ms Hanna Berg"), ("Ms", "Hanna Berg"))
        self.assertEqual(letters.named_contact("Ansprechpartnerin: Frau Ute Lang\n"), ("Frau", "Ute Lang"))
        self.assertEqual(letters.named_contact("Contact: Priya Nair"), ("", "Priya Nair"))
        for none in ("Contact: our recruiting team", "Contact: HR Team", "Please contact us at jobs@example.com", "Hanna Berg"):
            self.assertEqual(letters.named_contact(none), ("", ""), none)
        self.assertEqual(letters.salutation("en", "Ms", "Hanna Berg"), "Dear Ms Berg,")
        self.assertEqual(letters.salutation("en", "", "Priya Nair"), "Dear Priya Nair,")  # a first name tells no gender
        text = self.draft(self.vacancy(POSTING + " Contact: Ms Hanna Berg."))["plain"]
        self.assertIn("Dear Ms Berg,", text)
        self.assertIn("Yours sincerely,", text)
        self.assertNotIn("Berg", self.draft(self.vacancy("Excel work. Please apply online.", title="Data Assistant"))["plain"])

    # -- students
    def test_short_experience_leads_with_the_studies_and_never_claims_what_is_not_there(self):
        text = self.draft(self.vacancy())["plain"]
        self.assertLess(text.index("My current studies"), text.index("Greenfield Lab"))
        self.assertNotIn("Docker", text)
        self.assertNotIn("Kubernetes", text)
        self.assertIn("Your posting mentions Excel", text)

    def test_a_long_relevant_career_keeps_the_work_first(self):
        storage.write_text(self.ws.facts_path, FACTS + '''
[[fact]]
kind = "employment"
name = "Data Analyst"
organisation = "Old Firm (fictional)"
start = "2018-01"
status = "confirmed"
details = ["Built Excel reports for the finance team."]
''')
        text = self.draft(self.vacancy(title="Data Analyst"))["plain"]
        self.assertLess(text.index("Old Firm"), text.index("My current studies"))

    # -- one page
    def test_a_letter_is_shortened_to_one_page_and_says_so(self):
        long = "\n".join(f'[[fact]]\nkind = "employment"\nname = "Role {n}"\norganisation = "Org {n}"\nstart = "20{10 + n}-01"\n'
                         f'end = "20{11 + n}-01"\nstatus = "confirmed"\ndetails = [' +
                         ", ".join(f'"Analysed Excel reports number {n} {k} for the finance team and the board every month, ' + "and explained the figures to the managers of each branch in a short meeting " * 5 + '"'
                                   for k in range(6)) + "]\n" for n in range(6))
        storage.write_text(self.ws.facts_path, long)
        result = self.draft(self.vacancy())
        words = len(result["plain"].split())
        self.assertLessEqual(words, letters.WORD_BUDGET + 60, words)  # the budget plus the address block and the closing
        self.assertTrue(any("one page" in n for n in result["notes"]))

    def test_every_language_and_variant_has_the_phrases_the_letter_uses(self):
        keys = set(letters.TEXT["en"]) - {"employer", "at"}
        for code, words in letters.TEXT.items():
            self.assertFalse({"more_skills", "blank", "gap", "close", "bye"} - set(words), code)
            self.assertTrue(set(letters._SALUTATION[code]) == {"m", "f", "dr", ""}, code)
            self.assertIn("{surname}", letters._SALUTATION[code]["m"])
        for tag, words in letters.VARIANTS.items():
            self.assertFalse(set(words) - set(letters.TEXT["en"]) - {"enclosure"}, tag)
        self.assertTrue(keys)

    def test_plain_wording_is_checked_in_every_language(self):
        self.assertEqual(letters.inflated("I am a passionate team player.", "en"), ["passionate", "team player"])
        self.assertEqual(letters.inflated("Ich bin leidenschaftlich und hochmotiviert.", "de"), ["hochmotiviert", "leidenschaftlich"])
        for code in letters.TEXT:
            self.assertIn(code, letters.CLICHES)


if __name__ == "__main__":
    unittest.main()
