"""Himalayas, preferred places, freshness, source health and employers. Fictional employers, no network."""
import json
import unittest
from datetime import date, timedelta

import helpers  # noqa: F401  (puts src on the path)
from helpers import WorkspaceCase
from rolekeel import area, boards, discovery, employers, forms, shortlist

DAY = date(2026, 3, 10)


def stamp(day):
    return int((day - date(1970, 1, 1)).total_seconds())


def remote_job(number, **changes):
    return {"title": "Data Analyst", "companyName": "Quillfeather", "description": "<p>SQL reports.</p>",
            "applicationLink": f"https://himalayas.app/companies/quillfeather/jobs/{number}",
            "guid": f"https://himalayas.app/companies/quillfeather/jobs/{number}", "employmentType": "Full Time",
            "locationRestrictions": ["Germany", "Poland"], "pubDate": stamp(DAY - timedelta(2)),
            "expiryDate": stamp(DAY + timedelta(30)), "minSalary": 40000, "maxSalary": None, "currency": "EUR",
            "salaryPeriod": "annual", **changes}


class Himalayas(unittest.TestCase):
    def test_shape(self):
        job, open_to_all = boards.parse("himalayas", "x", {"jobs": [remote_job(1),
                                                                     remote_job(2, locationRestrictions=[])]})
        self.assertEqual((job["remote_countries"], job["arrangement"], job["employment_type"]),
                         (["DE", "PL"], "remote", "full-time"))
        self.assertEqual(job["salary"], {"min": 40000, "currency": "EUR", "period": "year"})
        self.assertEqual((job["published"], job["expires"]), ("2026-03-08", "2026-04-09"))
        self.assertEqual((open_to_all["location"], open_to_all["remote_countries"]), ("Worldwide", ["worldwide"]))
        (unmapped,) = boards.parse("himalayas", "x", {"jobs": [remote_job(3, locationRestrictions=["Atlantis"])]})
        self.assertNotIn("remote_countries", unmapped)

    def test_one_search_request_without_a_page_number(self):
        asked = []

        def get(url, timeout):
            asked.append(url)
            return json.dumps({"jobs": [remote_job(n) for n in range(20)]}).encode()

        self.assertEqual(len(boards.fetch("himalayas", "data analyst", get=get)), 20)
        self.assertEqual(asked, ["https://himalayas.app/jobs/api/search?q=data+analyst&sort=recent"])
        self.assertNotIn("himalayas", boards.COMPLETE)
        self.assertEqual(forms.detect_source("https://himalayas.app/jobs?q=data+analyst"),
                         {"kind": "himalayas", "board": "data analyst"})


class Places(WorkspaceCase):
    def far(self, location, **job):
        return area.outside({"location": location, **job}, area.load(self.ws))

    def test_radius(self):
        saved = area.save(self.ws, ["Lisbon"], 50)
        self.assertEqual((saved["active"], saved["resolved"][0]["country"]), (True, "PT"))
        self.assertTrue(self.far("Porto, Portugal"))
        self.assertFalse(self.far("Amadora"))
        self.assertFalse(self.far("Porto or Lisbon"))
        self.assertTrue(self.far("Madrid (hybrid)"))
        self.assertGreater(area.distance_km({"location": "Porto"}, saved), 200)

    def test_doubt_never_excludes(self):
        area.save(self.ws, ["Lisbon, PT"], 20)
        for line in ("", "Little Nowhere", "Porto, Little Nowhere or Elsewhere Village", "Portugal", "Remote - Porto",
                     "Porto, Madrid or Xyzzy"):
            self.assertFalse(self.far(line), line)
        self.assertFalse(self.far("Porto", arrangement="remote"))
        self.assertFalse(self.far("Porto", country="US", location_note=""))  # no such town known there

    def test_countries_and_regions_are_not_towns(self):
        area.save(self.ws, ["Lisbon"], 20)
        for line in ("Mexico", "Panama", "Washington", "Florida", "Virginia", "Brandenburg", "Victoria", "Bavaria",
                     "Mexico City or Peru", "Porto; Germany", "Kansas City, Kansas or Texas"):
            self.assertFalse(self.far(line), line)
        for line in ("Berlin", "Berlin, Germany", "Madrid", "New York"):
            self.assertTrue(self.far(line), line)

    def test_an_unknown_preferred_place_filters_nothing(self):
        saved = area.save(self.ws, ["Lisbon", "Xyzzy Village"], 50)
        self.assertEqual((saved["active"], saved["unknown"]), (False, ["Xyzzy Village"]))
        self.assertFalse(self.far("Porto"))
        (self.ws.root / "area.toml").write_text("places = 3", encoding="utf-8")
        self.assertTrue(area.load(self.ws)["problem"])
        self.assertFalse(area.save(self.ws, [])["places"])


class Running(WorkspaceCase):
    BOARD = {"kind": "himalayas", "board": "data"}

    def read(self, jobs, day=DAY, source=None):
        def fetch(kind, board, company=""):
            if jobs is None:
                raise boards.SourceError("The source answered 503.")
            return boards.parse(kind, board, {"jobs": jobs})

        source = source or self.BOARD
        return discovery.run_source(self.ws, source, [], self.state, {}, day, fetch=fetch)

    def setUp(self):
        super().setUp()
        self.state = discovery.load(self.ws)

    def test_gone_is_a_note_and_expiry_closes(self):
        added = self.read([remote_job(1), remote_job(2)])["added"]
        first, second = sorted(added, key=lambda i: self.state["vacancies"][i]["requisition_id"])
        self.read([remote_job(2)], DAY + timedelta(1))
        entry = self.state["vacancies"][first]
        self.assertEqual((entry["status"], entry["gone_since"]), (discovery.OPEN, "2026-03-11"))
        found = discovery.freshness(entry, DAY + timedelta(1))
        self.assertEqual((found["label"], found["age_days"], found["age_from"]), ("gone", 3, "published"))
        self.read([remote_job(1), remote_job(2)], DAY + timedelta(2))
        self.assertNotIn("gone_since", entry)
        renewed = remote_job(2, expiryDate=stamp(DAY + timedelta(60)))
        self.read([renewed], DAY + timedelta(40))
        entry = self.state["vacancies"][second]
        self.assertEqual((entry["status"], entry["expires"]), (discovery.OPEN, "2026-05-09"))
        self.read([remote_job(9)], DAY + timedelta(70))
        self.assertEqual(entry["status"], discovery.CLOSED)

    def test_expired_and_far_listings_are_counted_not_imported(self):
        summary = self.read([remote_job(1, expiryDate=stamp(DAY - timedelta(1)))])
        self.assertEqual((summary["added"], summary["expired"]), ([], 1))
        area.save(self.ws, ["Lisbon"])
        onsite = {"title": "Analyst", "company": "Quillfeather", "description": "SQL", "location": "Porto",
                  "requisition_id": "7"}
        summary = discovery.run_source(self.ws, {"kind": "file", "board": "f"}, [], self.state, {}, DAY,
                                       fetch=lambda *a, **k: [onsite])
        self.assertEqual((summary["added"], summary["out_of_area"]), ([], 1))
        summary = discovery.run_source(self.ws, {"kind": "file", "board": "f", "anywhere": True}, [], self.state, {},
                                       DAY, fetch=lambda *a, **k: [onsite])
        self.assertEqual(len(summary["added"]), 1)

    def test_freshness_labels(self):
        for days, label in ((0, "new"), (10, "recent"), (20, "ageing"), (60, "old")):
            entry = {"first_seen": (DAY - timedelta(days)).isoformat()}
            self.assertEqual(discovery.freshness(entry, DAY)["label"], label)
        self.assertEqual(discovery.freshness({}, DAY)["label"], "unknown")
        self.assertTrue(shortlist)  # old entries without the new keys stay readable

    def test_health(self):
        (self.ws.root / "sources.toml").write_text('[[source]]\nkind = "himalayas"\nboard = "data"\n', encoding="utf-8")
        status = lambda day=DAY: discovery.source_health(self.ws, day)["sources"][0]
        self.assertEqual(status()["status"], "never run")
        sources, lanes = discovery.configuration(self.ws)

        def run(jobs, day):
            def fetch(kind, board, company=""):
                if jobs is None:
                    raise boards.SourceError("The source answered 503.")
                return boards.parse(kind, board, {"jobs": jobs})
            discovery.run(self.ws, sources, lanes, today=day, everything=True, fetch=fetch)

        run([remote_job(1)], DAY)
        self.assertEqual((status()["status"], status()["new"], status()["found"]), ("ok", 1, 1))
        run(None, DAY + timedelta(1))
        row = status(DAY + timedelta(1))
        self.assertEqual((row["status"], row["failures"], row["new"], row["last_success"]), ("failing", 1, 0, "2026-03-10"))
        run(None, DAY + timedelta(2))
        self.assertEqual(status(DAY + timedelta(2))["status"], "resting")
        self.assertEqual(status(DAY + timedelta(3))["status"], "failing")
        run([], DAY + timedelta(3))
        self.assertEqual(status(DAY + timedelta(3))["status"], "empty")
        (self.ws.root / "sources.toml").write_text("[[source]]", encoding="utf-8")
        self.assertTrue(discovery.source_health(self.ws)["problem"])

    def test_employers_from_a_job_board(self):
        text = '[[source]]\nkind = "himalayas"\nboard = "data"\n'
        (self.ws.root / "sources.toml").write_text(text, encoding="utf-8")
        link = '<p>SQL. <a href="https://boards.greenhouse.io/quillfeather/jobs/5">Apply</a></p>'
        other = "<p>See https://jobs.lever.co/somebodyelse today</p>"
        self.read([remote_job(1, description=link), remote_job(2),
                   remote_job(3, companyName="Marrowby", description=other)])
        discovery._store(self.ws, self.state)
        found = {r["company"]: r for r in employers.suggest(self.ws)}
        self.assertEqual((found["Quillfeather"]["openings"], found["Quillfeather"]["website"]),
                         (2, "https://boards.greenhouse.io/quillfeather/jobs/5"))
        self.assertIsNone(found["Quillfeather"]["careers"])  # greenhouse is never suggested as a source
        self.assertEqual(found["Marrowby"]["website"], "")  # an address naming someone else is not offered
        self.assertIn("SQL", found["Quillfeather"]["your_skills"])
        (self.ws.root / "sources.toml").write_text(
            text + '[[source]]\nkind = "greenhouse"\nboard = "quillfeather"\n', encoding="utf-8")
        self.assertNotIn("Quillfeather", [r["company"] for r in employers.suggest(self.ws)])


if __name__ == "__main__":
    unittest.main()
