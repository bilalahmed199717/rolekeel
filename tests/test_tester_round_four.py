"""Findings from a fourth tester round. All people, employers and postings are invented."""
import json

from helpers import WorkspaceCase
from rolekeel import approvals, boards, discovery, history, places, screening, service, shortlist, storage
from rolekeel.schema import WorkspaceError

FOOTER = "Find more English Speaking Jobs in United Kingdom on Arbeitnow"


def posting(url, location="Bath", description="We need an analyst.", **more):
    return {"company": "Example", "title": "Data Analyst", "url": url, "location": location,
            "description": description, **more}


class SourceCountry(WorkspaceCase):
    def test_only_what_the_source_shows(self):
        for job, country in (
                (posting("https://www.arbeitnow.co.uk/jobs/a"), "GB"),
                (posting("https://www.arbeitnow.nl/jobs/a", "Utrecht"), "NL"),
                (posting("https://www.arbeitnow.ch/jobs/a", "Basel"), "CH"),
                (posting("https://www.arbeitnow.com/jobs/a", description=f"SQL.\n{FOOTER}"), "GB"),
                (posting("https://www.arbeitnow.com/jobs/a"), None),
                (posting("https://www.arbeitnow.co.uk/jobs/a", "Berlin"), None),  # it disagrees with itself
                (posting("https://www.arbeitnow.nl/jobs/a", description=FOOTER), None),
                (posting("https://careers.example.co.uk/a", description=FOOTER), None)):
            with self.subTest(job=job):
                self.assertEqual(places.with_source_country(job).get("country"), country)

    def test_a_new_reading_records_it(self):
        entry = {"slug": "a", "company_name": "Example", "title": "Analyst", "location": "Bath", "description": "SQL",
                 "url": "https://www.arbeitnow.co.uk/jobs/a"}
        self.assertEqual(boards.parse("arbeitnow", "germany", {"data": [entry]})[0]["country"], "GB")

    def test_a_stored_one_is_judged_the_same_way_and_its_file_is_left_alone(self):
        self.ws.add_vacancy("stored-uk", posting("https://www.arbeitnow.co.uk/jobs/a"))
        path = self.ws.vacancies / "stored-uk.json"
        before = path.read_bytes()
        self.assertEqual(self.ws.vacancy("stored-uk")["country"], "GB")
        self.assertEqual(path.read_bytes(), before)
        storage.write_text(self.ws.root / "sources.toml",
                           '[target]\ncountries = ["DE"]\n\n[[source]]\nkind = "arbeitnow"\nboard = "germany"\n')
        state = discovery.load(self.ws)
        state["vacancies"]["stored-uk"] = {"source": "arbeitnow:germany"}
        storage.write_json(self.ws.root / "discovery.json", state)
        items, left = shortlist.build(self.ws)
        self.assertNotIn("stored-uk", [item["id"] for item in items])
        self.assertEqual(left["outside your countries"], 1)
        state["vacancies"]["stored-uk"]["kept_on"] = "2026-01-01"  # you took it in yourself
        storage.write_json(self.ws.root / "discovery.json", state)
        self.assertIn("stored-uk", [item["id"] for item in shortlist.build(self.ws)[0]])


class NewReading(WorkspaceCase):
    def test_a_search_for_germany_leaves_the_british_posting_out(self):
        entries = [{"slug": slug, "company_name": "Example " + slug, "title": "Data Analyst", "location": town,
                    "description": "SQL", "url": f"https://www.arbeitnow.{top}/jobs/{slug}"}
                   for slug, town, top in (("a", "Bath", "co.uk"), ("b", "Berlin", "com"))]
        storage.write_text(self.ws.root / "sources.toml",
                           '[target]\ncountries = ["DE"]\n\n[[source]]\nkind = "arbeitnow"\nboard = "germany"\n')
        made = discovery.run(self.ws, [{"kind": "arbeitnow", "board": "germany"}], [], everything=True,
                             fetch=lambda *a, **k: boards.parse("arbeitnow", "germany", {"data": entries}))[0]
        state = discovery.load(self.ws)["vacancies"]
        self.assertEqual([state[i]["source"] for i in made["added"]], ["arbeitnow:germany"])
        self.assertEqual([self.ws.vacancy(i)["location"] for i in made["added"]], ["Berlin"])


class History(WorkspaceCase):
    CSV = ("Job title,Date applied,Company,Notes\n"
           "Analyst,2026-01-05,Example One,rejected by phone\n"
           "Clerk,,Example Two,\n")

    def file(self):
        path = self.tmp / "past.csv"
        path.write_text(self.CSV, encoding="utf-8")
        return path

    def test_a_date_applied_is_taken_as_applied_and_said(self):
        found = history.run(self.ws, self.file(), dry_run=True)
        self.assertEqual(([e["status"] for e in found["added"]], found["assumed"]), (["applied"], [1]))
        self.assertEqual(found["errors"], [(2, "'status' is empty")])
        shown = service.import_history(self.ws, "past.csv", self.CSV, True)
        self.assertEqual(shown["assumed"], 1)
        done = service.import_history(self.ws, "past.csv", self.CSV, False, True, {"added": 1, "errors": 1})
        self.assertEqual(len(done["added"]), 1)

    def test_without_a_preview_it_has_to_be_asked_for(self):
        self.CSV = "Job title,Date applied,Company\nAnalyst,2026-01-05,Example One\n"
        with self.assertRaisesRegex(WorkspaceError, "--assume-applied"):
            history.run(self.ws, self.file())
        self.assertEqual(len(history.run(self.ws, self.file(), assume_applied=True)["added"]), 1)


class SentPackage(WorkspaceCase):
    def send(self):
        ident = self.CHOSEN
        package = approvals.review(self.ws, ident)
        approvals.approve(self.ws, ident, package["line"], simulated=True,
                          answers={key: "I checked this myself" for key, _ in package["conditions"]})
        approvals.record_submitted(self.ws, ident)
        return ident, self.ws.documents / ident

    def test_what_was_added_or_changed_later_is_marked_and_the_added_one_can_go(self):
        ident, folder = self.send()
        first = sorted(service.vacancy_detail(self.ws, ident)["sent"]["marks"])
        (folder / "later.txt").write_text("Written afterwards.", encoding="utf-8")
        with open(folder / first[0], "a", encoding="utf-8") as handle:
            handle.write("\nOne more line.\n")
        for found in (service.vacancy_detail(self.ws, ident)["sent"], service.approval_review(self.ws, ident)["sent"]):
            self.assertTrue(found["known"])
            self.assertEqual((found["marks"]["later.txt"], found["marks"][first[0]]), ("added", "changed"))
        with self.assertRaisesRegex(WorkspaceError, "record of what you sent"):
            service.remove_document(self.ws, ident, first[0])
        service.remove_document(self.ws, ident, "later.txt")
        (folder / first[0]).unlink()
        self.assertEqual(service.vacancy_detail(self.ws, ident)["sent"]["missing"], [first[0]])

    def test_an_older_record_without_file_digests(self):
        ident, folder = self.send()
        lines = [json.loads(x) for x in self.ws.approvals_path.read_text(encoding="utf-8").splitlines()]
        for record in lines:
            record.pop("files", None)
        # as an earlier build would have written it, with the copy it keeps beside it
        for path in (self.ws.approvals_path, self.ws.root / storage.COPIES / "approvals.jsonl"):
            path.write_text("".join(json.dumps(x) + "\n" for x in lines), encoding="utf-8")
        (folder / "later.txt").write_text("Written afterwards.", encoding="utf-8")
        found = approvals.sent(self.ws, ident)
        self.assertEqual((found["known"], found["marks"].pop("documents/" + ident + "/later.txt")), (True, "added"))
        self.assertEqual(set(found["marks"].values()), {"approved"})
        first = self.ws.root / next(iter(found["marks"]))
        first.write_text("Rewritten.", encoding="utf-8")
        self.assertEqual(approvals.sent(self.ws, ident), {"known": False, "marks": {}, "missing": []})


ASKED = ("Requirements\n- Weiterbildung zur Pflegedienstleitung is essential\n"
         "- CIPD Level 7 qualification is essential")
TOGETHER = "Requirements\n- Weiterbildung zur Pflegedienstleitung and CIPD Level 7 qualification are essential"


class Qualifications(WorkspaceCase):
    def open_ones(self, description, profile=None):
        result = screening.assess({"title": "Manager", "company": "Example", "description": description, "country": "DE"},
                                  profile or {"work_authorisation": ["DE"]})
        asked = [r for r in result["requirements"] if r["type"] == "certification"]
        return result, asked

    def test_each_has_its_own_line_and_open_point(self):
        for description in (ASKED, TOGETHER):
            with self.subTest(description=description):
                result, asked = self.open_ones(description)
                said = [text for severity, text in result["reasons"] if "is asked" in text]
                self.assertEqual((len(asked), len(said), len(set(said))), (2, 2, 2))
                self.assertNotIn("more)", " ".join(said))
        result, asked = self.open_ones("Requirements\n- ACCA or CIPD Level 7 qualification is essential")
        self.assertEqual(len(asked), 1)

    def test_an_answer_settles_one_of_two_in_the_same_line(self):
        self.ws.add_vacancy("two", {"company": "Example", "title": "Manager", "description": TOGETHER, "country": "DE"})
        asked = [r for r in service.vacancy_detail(self.ws, "two")["requirements"] if r["type"] == "certification"]
        self.assertEqual(len({r["ask"] for r in asked}), 2)
        service.answer_requirement(self.ws, "two", "certification", asked[0]["ask"], "partly")
        after = [r for r in service.vacancy_detail(self.ws, "two")["requirements"] if r["type"] == "certification"]
        self.assertEqual([r.get("answered") for r in after], ["partly", None])

    def test_one_demand_is_one_row(self):
        for job in ({"description": "Requirements\n- CIPD Level 7 qualification is essential",
                     "required_qualifications": ["CIPD Level 7"]},
                    {"description": "Requirements\n- CIPD Level 7 Diploma in Human Resource Management is essential"}):
            with self.subTest(job=job):
                result = screening.assess({"title": "Manager", "company": "Example", **job}, {})
                asked = [r["type"] for r in result["requirements"] if r["type"] != "authorisation"]
                self.assertEqual(asked, ["certification"])
        _, asked = self.open_ones("Requirements\n- CIPD Level 7 and CMI Level 7 are essential")
        self.assertEqual(len(asked), 2)

    def test_listed_qualifications_are_separate_too(self):
        result = screening.assess({"title": "Clerk", "company": "Example", "description": "Office work.",
                                   "required_qualifications": ["PDL", "CIPD Level 7"]}, {})
        self.assertEqual(sum("Required qualifications" in text for _, text in result["reasons"]), 2)


class Strength(WorkspaceCase):
    def test_not_strong_while_a_required_qualification_is_open(self):
        profile = {"years_experience": 8, "skills": ["SQL", "Python"], "work_authorisation": ["DE"],
                   "qualifications": ["BSc Informatics"], "background": {"degree_level": "bachelor"}}
        base = "Requirements\n- Good SQL knowledge is required\n- Python is required\n- A bachelor degree is required"
        level = lambda text: screening.assess({"title": "Analyst", "company": "Example", "description": text,
                                               "country": "DE"}, profile)["competitiveness"]["level"]
        self.assertEqual(level(base), "strong")
        self.assertEqual(level(base + "\n- CIPD Level 7 qualification is essential"), "fair")


class Wording(WorkspaceCase):
    def test_a_native_level_is_not_shouted(self):
        for text in ("German is a plus.", "Fluent German is required.", "Good English is required."):
            result = screening.assess({"title": "Clerk", "company": "Example", "description": text},
                                      {"languages": {"german": "native", "english": "native"}})
            self.assertNotIn("NATIVE", str(result["reasons"]))
