"""Targeting, synonyms, the two public employment APIs, careers boards and relevance per source. No network."""
import json
import unittest
from datetime import date

import helpers  # noqa: F401  (puts src on the path)
from helpers import WorkspaceCase
from rolekeel import boards, discovery, employers, forms
from rolekeel.schema import WorkspaceError

DAY = date(2026, 3, 10)


def job(number, title, **more):
    return {"title": title, "company": "Quillfeather", "description": "SQL reports.", "requisition_id": str(number),
            **more}


HIT = {"id": "77", "headline": "Dataanalytiker", "webpage_url": "https://arbetsformedlingen.se/platsbanken/annonser/77",
       "description": {"text": "SQL."}, "employer": {"name": "Fjordlykta AB", "url": "http://plain.example"},
       "application_details": {"url": "https://fjordlykta.teamtailor.com/jobs/1/applications/new"},
       "workplace_address": {"municipality": "Uppsala", "country": "Sverige"}, "publication_date": "2026-03-08T10:00:00",
       "application_deadline": "2026-04-01T23:59:59", "working_hours_type": {"label": "Deltid"}}
SCHOOL = {"title": "Teacher of Maths", "url": "https://teaching-vacancies.service.gov.uk/jobs/teacher-of-maths-1",
          "description": "<p>Teach.</p>", "hiringOrganization": {"name": "Larkfield School"},
          "jobLocation": {"address": {"addressLocality": "Leeds"}}, "datePosted": "2026-03-09",
          "validThrough": "2026-03-30T12:00:00+00:00", "employmentType": ["FULL_TIME", "PART_TIME"]}


class Sources(unittest.TestCase):
    def test_platsbanken(self):
        asked = []

        def get(url, timeout):
            asked.append(url)
            return json.dumps({"hits": [HIT, {**HIT, "id": "78", "removed": True}]}).encode()

        (found,) = boards.fetch("jobtech", "data analyst", get=get)
        self.assertEqual(asked, ["https://jobsearch.api.jobtechdev.se/search?q=data+analyst&limit=100&sort=pubdate-desc"])
        self.assertEqual((found["location"], found["country"], found["employment_type"], found["expires"]),
                         ("Uppsala, Sweden", "SE", "part-time", "2026-04-01"))
        self.assertNotIn("plain.example", found["links"])

    def test_platsbanken_check(self):
        def answer(value):
            return lambda url, timeout: json.dumps(value).encode()

        self.assertEqual(boards.check_one("jobtech", "x", "77", get=answer({"id": "77"}))[0], boards.OPEN)
        self.assertEqual(boards.check_one("jobtech", "x", "77", get=answer({"id": "77", "removed": True}))[0],
                         boards.CLOSED)

        def gone(url, timeout):
            raise boards.SourceError("404", "gone")

        self.assertEqual(boards.check_one("jobtech", "x", "77", get=gone)[0], boards.UNVERIFIED)

    def test_teaching_vacancies_follows_next_on_the_same_host(self):
        asked = []

        def get(url, timeout):
            asked.append(url)
            following = "https://elsewhere.example/2" if asked[1:] else url + "?page=2"
            return json.dumps({"data": [SCHOOL], "links": {"next": following}}).encode()

        found = boards.fetch("teaching-vacancies", "england", get=get)
        self.assertEqual((len(asked), len(found)), (2, 2))
        self.assertEqual((found[0]["country"], found[0]["location"], found[0]["requisition_id"]),
                         ("GB", "Leeds, United Kingdom", "teacher-of-maths-1"))
        self.assertNotIn("employment_type", found[0])  # both are offered, so neither is claimed

    def test_stated_employment_types(self):
        for text, expected in (("FullTime", "full-time"), ("Full-time or part-time", ""), ("working_student", "working-student"),
                               ("Unbefristeter Arbeitsvertrag", ""), ("befristet", "temporary"),
                               ("Praktikum; Vollzeit", "internship")):
            self.assertEqual(boards._employment(text), expected, text)
        (found,) = boards.parse("ashby", "q", {"jobs": [{"title": "Analyst", "descriptionPlain": "x",
                                                         "employmentType": "PartTime", "id": "1"}]})
        self.assertEqual(found["employment_type"], "part-time")


class HimalayasCountries(unittest.TestCase):
    def test_one_request_per_country_and_no_repeats(self):
        asked = []

        def get(url, timeout):
            asked.append(url.partition("recent")[2])
            return json.dumps({"jobs": [{"title": "Analyst", "companyName": "Q", "description": "x",
                                         "guid": "1"}]}).encode()

        self.assertEqual(len(boards.fetch("himalayas", "data", get=get, countries={"DE", "AT"})), 1)
        boards.fetch("himalayas", "data", get=get, countries={"DE", "AT", "CH", "NL"})
        self.assertEqual(asked, ["&country=AT", "&country=DE", ""])


class Titles(unittest.TestCase):
    def test_german_and_english_names_and_gender_markers(self):
        for phrase, title in (("data analyst", "Datenanalyst (m/w/d)"), ("Datenanalyst", "Junior Data Analyst"),
                              ("software developer", "Softwareentwickler:in"), ("customer support", "Kundenservice"),
                              ("data analyst", "Data-Analyst*in"), ("working student", "Werkstudent/in IT"),
                              ("it support", "IT-Support Mitarbeiter"), ("nurse", "Pflegefachfrau")):
            self.assertTrue(discovery.off_target({"title": title}, {"titles": [phrase]}) == "", (phrase, title))
        for phrase, title in (("data analyst", "Data Engineer"), ("intern", "Interne Revision"),
                              ("sales", "Salesforce Developer")):
            self.assertEqual(discovery.off_target({"title": title}, {"titles": [phrase]}), "title", (phrase, title))

    def test_unknown_never_excludes(self):
        target = {"arrangements": ["remote"], "employment_types": ["internship"]}
        self.assertEqual(discovery.off_target({"title": "Analyst"}, target), "")
        self.assertEqual(discovery.off_target({"title": "Analyst", "arrangement": "onsite"}, target), "arrangement")
        self.assertEqual(discovery.off_target({"title": "Analyst", "employment_type": "full-time"}, target),
                         "employment_type")
        senior = {"exclude_titles": ["senior"]}
        self.assertEqual((discovery.off_target({"title": "(Senior) Analyst"}, senior),
                          discovery.off_target({"title": "Senior Analyst"}, senior)), ("", "title"))
        # the title outranks a field that employers often leave at its default
        self.assertEqual(discovery.off_target({"title": "Praktikum Analyse", "employment_type": "full-time"}, target), "")
        self.assertEqual(discovery.off_target({"title": "Werkstudent BI"}, {"employment_types": ["part-time"]}), "")


class Running(WorkspaceCase):
    def write(self, text):
        (self.ws.root / "sources.toml").write_text(text, encoding="utf-8")

    def run_once(self, jobs):
        sources, lanes = discovery.configuration(self.ws)
        return discovery.run(self.ws, sources, lanes, today=DAY, fetch=lambda *a, **k: boards.Listing(jobs))[0]

    def test_target_applies_when_importing(self):
        self.write('[target]\ntitles = ["data analyst"]\nexclude_titles = ["senior"]\ncountries = ["Germany"]\n'
                   'cities = ["Berlin"]\narrangements = ["remote", "hybrid", "onsite"]\n'
                   '[[source]]\nkind = "greenhouse"\nboard = "q"\n')
        summary = self.run_once([
            job(1, "Datenanalyst (m/w/d)", location="Berlin"), job(2, "Data Analyst", location="Little Nowhere"),
            job(3, "Senior Data Analyst", location="Berlin"), job(4, "Barista", location="Berlin"),
            job(5, "Data Analyst", location="Munich"), job(6, "Data Analyst", location="Madrid, Spain"),
            job(7, "Data Analyst", location="Munich", arrangement="remote")])
        self.assertEqual((len(summary["added"]), summary["off_target"], summary["out_of_area"], summary["elsewhere"]),
                         (3, 2, 1, 1))
        self.assertEqual(summary["off_target_why"], {"title": 2})
        self.assertEqual(discovery.source_health(self.ws, DAY)["sources"][0]["off_target"], 2)

        rows = discovery.source_relevance(self.ws, lambda vacancy: vacancy["location"] == "Berlin")
        self.assertEqual((rows[0]["imported"], rows[0]["on"], rows[0]["unrelated"], rows[0]["share"]), (3, 1, 2, 0.333))
        self.assertEqual(discovery.source_relevance(self.ws)[0]["imported"], 3)

    def test_a_mistake_is_reported(self):
        for line in ('arrangements = ["office"]', 'countries = ["Atlantis"]', "radius_km = 0", 'town = ["x"]'):
            self.write(f'[target]\n{line}\n[[source]]\nkind = "greenhouse"\nboard = "q"\n')
            with self.assertRaises(WorkspaceError, msg=line):
                discovery.configuration(self.ws)

    def test_the_form_keeps_what_it_does_not_show(self):
        source = {"kind": "greenhouse", "board": "q"}
        forms.save_sources(self.ws, {"sources": [source], "target": {"titles": ["analyst"], "radius_km": "30"}})
        forms.save_sources(self.ws, {"sources": [source]})
        self.assertEqual(forms.sources(self.ws)["target"], {"titles": ["analyst"], "radius_km": 30})
        forms.save_sources(self.ws, {"sources": [source], "target": {}})
        self.assertEqual(discovery.targeting(self.ws), {})

    def test_followable_boards_from_posting_links(self):
        self.write('[[source]]\nkind = "jobtech"\nboard = "data"\n')
        self.run_once([job(1, "Analyst", company="Fjordlykta AB",
                           links="https://fjordlykta.teamtailor.com/jobs/1"),
                       job(2, "Analyst", company="Brightmoor",
                           links="https://boards.greenhouse.io/embed/job_app?for=brightmoorcareers&token=1")])
        found = {e["company"]: e["careers"] for e in employers.suggest(self.ws)}
        self.assertEqual((found["Fjordlykta AB"]["kind"], found["Fjordlykta AB"]["board"]),
                         ("rss", "https://fjordlykta.teamtailor.com/jobs.rss"))
        self.assertEqual((found["Brightmoor"]["kind"], found["Brightmoor"]["board"]),
                         ("greenhouse", "brightmoorcareers"))

    def test_addresses(self):
        for address, expected in (
                ("https://boards-api.greenhouse.io/v1/boards/acme/jobs", ("greenhouse", "acme")),
                ("https://api.eu.lever.co/v0/postings/acme", ("lever-eu", "acme")),
                ("https://api.ashbyhq.com/posting-api/job-board/acme", ("ashby", "acme")),
                ("https://arbetsformedlingen.se/platsbanken/annonser?q=data", ("jobtech", "data")),
                ("teaching-vacancies.service.gov.uk/jobs", ("teaching-vacancies", "england"))):
            found = forms.detect_source(address)
            self.assertEqual((found["kind"], found["board"]), expected, address)


if __name__ == "__main__":
    unittest.main()
