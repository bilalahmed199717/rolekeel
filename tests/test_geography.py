""""Remote" is not "remote worldwide": what a posting says about where, read in English and German. All data invented."""
import json
import unittest
from datetime import date

from helpers import FIXTURES, WorkspaceCase

from rolekeel import discovery, location, screening, shortlist
from rolekeel.rules import geography

DAY = date(2026, 12, 8)
PERSON = {"location": {"country": "DE", "relocate": "no"}, "work_authorisation": ["DE"],
          "languages": {"english": "c1", "german": "c1"}, "search": {"countries": ["DE"]}}


def posting(case):
    fields = {k: case[k] for k in ("location", "country", "arrangement") if case.get(k)}
    return {"company": "Example Co", "title": case.get("title", "Analyst"), "description": case["description"], **fields}


def verdict(vacancy, profile=PERSON):
    """excluded: blocked, or outside the search; question: something about the place is to be checked; else open."""
    found = location.reasons(vacancy, profile) + geography.findings(vacancy, profile)[0]
    zone = [r for r in screening.assess(vacancy, profile)["reasons"] if "time zone" in r[1]]
    if any(s == "block" for s, _ in found) or geography.elsewhere(vacancy, {"DE"}):
        return "excluded"
    return "question" if any(s == "review" for s, _ in found + zone) else "open"


class Wordings(unittest.TestCase):
    def test_every_fixture(self):
        for case in json.loads((FIXTURES / "geography_cases.json").read_text(encoding="utf-8")):
            with self.subTest(case["id"], text=case["description"]):
                self.assertEqual(verdict(posting(case)), case["expect"])

    def test_the_reason_quotes_the_posting(self):
        vacancy = posting({"description": "Remote within the UK.", "location": "Remote", "arrangement": "remote"})
        self.assertIn('"Remote within the UK"', geography.elsewhere(vacancy, {"DE"}))
        reasons = screening.assess(vacancy, PERSON)["reasons"]
        self.assertTrue([t for s, t in reasons if s == "block" and "Remote within the UK" in t], reasons)

    def test_right_to_work_is_listed_as_a_requirement_met_or_not(self):
        for country, status in (("Germany", "met"), ("the UK", "unknown")):
            vacancy = posting({"description": f"You must have the right to work in {country}."})
            (item,) = [r for r in screening.assess(vacancy, PERSON)["requirements"] if r["type"] == "authorisation" and "right to work in" in r["quote"]]
            self.assertEqual((item["status"], item["mandatory"], country in item["quote"]), (status, True, True))


class GermanyOnly(WorkspaceCase):
    JOBS = [("1", "Berlin", "DE", "", "Data work."),
            ("2", "London", "GB", "remote", "Data work, remote."),
            ("3", "Amsterdam", "NL", "remote", "Data work, remote."),
            ("4", "Remote", "", "remote", "Data work. Remote within the UK."),
            ("5", "Remote", "", "remote", "Data work. Work from anywhere in the world."),
            ("6", "Remote", "", "remote", "Data work.")]

    def setUp(self):
        super().setUp()
        text = self.ws.profile_path.read_text(encoding="utf-8")
        self.ws.profile_path.write_text(text + '\n[search]\ncountries = ["DE"]\n', encoding="utf-8")

    def read(self):
        jobs = [{"company": "Acme", "title": f"Data Analyst {n}", "description": d, "location": place, "country": country,
                 "arrangement": arrangement, "requisition_id": n} for n, place, country, arrangement, d in self.JOBS]
        jobs = [{k: v for k, v in job.items() if v} for job in jobs]
        state = discovery.load(self.ws)
        summary = discovery.run_source(self.ws, {"kind": "greenhouse", "board": "acme"}, [], state, {}, DAY,
                                       fetch=lambda *a, **k: jobs)
        discovery._store(self.ws, state)
        return summary

    def test_import_left_out_stored_and_shortlist(self):
        (self.ws.root / "sources.toml").write_text('[[source]]\nkind = "greenhouse"\nboard = "acme"\n', encoding="utf-8")
        summary = self.read()
        self.assertEqual((len(summary["added"]), summary["elsewhere"]), (3, 3))
        away = discovery.left_out(self.ws)["elsewhere"]
        self.assertEqual(sorted(r["title"][-1] for r in away), ["2", "3", "4"])
        self.assertTrue(all(r["reason"] and not r["stored"] for r in away))

        wanted = away[0]["id"]  # your own choice to take it in anyway stands
        self.assertEqual(discovery.keep(self.ws, [wanted], DAY)["added"], [wanted])
        self.assertIn(wanted, [i["id"] for i in shortlist.build(self.ws, today=DAY)[0]])

        # a posting stored earlier, from a source, is judged the same way and shown with its reason
        stored = summary["added"][0]
        (self.ws.vacancies / f"{stored}.json").write_text(json.dumps({**self.ws.vacancy(stored), "location": "London",
                                                            "country": "GB", "arrangement": "remote"}), encoding="utf-8")
        items, counts = shortlist.build(self.ws, today=DAY)
        self.assertNotIn(stored, [i["id"] for i in items])
        self.assertEqual(counts.get("outside your countries"), 1)
        self.assertIn(stored, [r["id"] for r in discovery.left_out(self.ws)["elsewhere"] if r["stored"]])


if __name__ == "__main__":
    unittest.main()
