"""Remote feeds with their own terms, the catalogue of links to open yourself, posting import and careers detection."""
import json
import unittest
from pathlib import Path

import helpers  # noqa: F401  (puts src on the path)
from rolekeel import boards, catalogue, employers, forms, postings, service
from rolekeel.schema import WorkspaceError

PAGE = """<html><head><title>x</title><script type="application/ld+json">
{"@context":"https://schema.org","@graph":[{"@type":"JobPosting","title":"Registered Nurse",
"description":"<p>Care for patients on a ward.</p><ul><li>Registration</li></ul>","datePosted":"2026-12-01",
"employmentType":["FULL_TIME"],"hiringOrganization":{"@type":"Organization","name":"Example Hospital Group"},
"jobLocation":{"@type":"Place","address":{"addressLocality":"Leeds","addressCountry":"GB"}},
"baseSalary":{"@type":"MonetaryAmount","currency":"GBP","value":{"minValue":30000,"maxValue":36000,"unitText":"YEAR"}}}]}
</script></head><body>nothing else</body></html>"""


class RemoteFeeds(unittest.TestCase):
    def test_remotive_and_remoteok_shapes(self):
        remotive = {"jobs": [{"id": 5, "url": "https://remotive.com/remote-jobs/x-5", "title": "Support Agent",
                              "company_name": "Example", "description": "<p>Help customers.</p>", "job_type": "full_time",
                              "publication_date": "2026-12-08T21:48:02", "candidate_required_location": "Worldwide"}]}
        job = boards.fetch("remotive", "all", get=lambda url, timeout: json.dumps(remotive).encode())[0]
        self.assertEqual((job["title"], job["employment_type"], job["remote_countries"]),
                         ("Support Agent", "full-time", ["worldwide"]))
        remoteok = [{"last_updated": 1, "legal": "link back"},
                    {"id": "9", "position": "Writer", "company": "Example", "description": "<p>Write.\u00c2\u00a0Well.</p>",
                     "location": "Spain", "url": "https://remoteok.com/remote-jobs/9", "date": "2026-12-10T17:20:04+00:00"}]
        found = boards.fetch("remoteok", "all", get=lambda url, timeout: json.dumps(remoteok).encode())
        self.assertEqual([j["title"] for j in found], ["Writer"])  # the notice entry is not a job
        self.assertNotIn("\u00c2", found[0]["description"])

    def test_their_limits_and_credit_are_kept(self):
        self.assertGreaterEqual(boards.LEAST_SECONDS["remotive"], 6 * 3600)  # at most four reads a day
        self.assertIn("remotive", boards.CREDIT)
        self.assertIn("remoteok", boards.CREDIT)
        self.assertEqual(forms.detect_source("https://remotive.com/remote-jobs")["kind"], "remotive")


class Catalogue(helpers.WorkspaceCase):
    def test_every_entry_is_complete_and_dated(self):
        seen = set()
        for entry in catalogue.load():
            self.assertNotIn(entry["id"], seen)
            seen.add(entry["id"])
            self.assertTrue(entry["url"].startswith("https://"), entry["id"])
            self.assertTrue(entry["note"] and entry["kind"] and entry["countries"] and entry["professions"], entry["id"])
            self.assertRegex(entry["checked"], r"^\d{4}-\d{2}-\d{2}$")
            for group in entry["professions"]:
                self.assertTrue(group == "any" or group in catalogue.GROUPS or group in ("construction", "mechanics"), group)

    def test_a_nurse_in_britain_gets_the_register_and_the_service_not_a_remote_board(self):
        ids = [e["id"] for e in catalogue.links("United Kingdom", "nurse")]
        self.assertIn("nmc", ids)
        self.assertIn("nhs-jobs", ids)
        self.assertLess(ids.index("nmc"), ids.index("find-a-job"))  # profession first, general services after
        self.assertNotIn("usajobs", ids)

    def test_a_country_without_pages_says_so_and_still_offers_a_route(self):
        guide = catalogue.guide(self.ws, "ZZ", "electrician")
        section = guide["sections"][0]
        self.assertTrue(section["no_national_page"])
        self.assertTrue(section["self_help"] and section["employers"] and guide["steps"])
        self.assertEqual(guide["automatic"], [])  # nothing automatic is claimed for a trade

    def test_the_guide_names_automatic_sources_only_where_they_exist(self):
        found = catalogue.guide(self.ws, "SE", "any")["automatic"]  # "any": no profession is read from the profile
        self.assertEqual([i["kind"] for i in found], ["jobtech"])
        self.assertEqual(catalogue.guide(self.ws, "GB", "teacher")["automatic"][0]["kind"], "teaching-vacancies")

    def test_employer_types_exist_for_every_group_and_for_unknown_words(self):
        for group in catalogue.GROUPS:
            self.assertTrue(catalogue.employer_types(group), group)
        self.assertEqual(catalogue.employer_types("xyzzy"), catalogue.ANY_EMPLOYERS)


class PostingImport(helpers.WorkspaceCase):
    def test_json_ld_is_read(self):
        found = postings.read(PAGE)
        fields = found["fields"]
        self.assertEqual(found["source"], "json-ld")
        self.assertEqual((fields["title"], fields["company"], fields["country"], fields["employment_type"]),
                         ("Registered Nurse", "Example Hospital Group", "GB", "full-time"))
        self.assertEqual(fields["salary"], {"min": 30000, "max": 36000, "currency": "GBP", "period": "year"})
        self.assertEqual(found["missing"], [])

    def test_plain_text_with_labels(self):
        found = postings.read("Company: Example School\nTeacher of Maths\nLocation: Leeds\nTeach maths to ages 11 to 16.")
        self.assertEqual((found["fields"]["company"], found["fields"]["title"]), ("Example School", "Teacher of Maths"))

    def test_text_without_a_company_says_what_is_missing(self):
        self.assertEqual(postings.read("Plumber wanted\nFix pipes.")["missing"], ["company"])

    def test_a_page_without_job_data_gives_text_to_check(self):
        found = postings.read("<html><head><title>Cook - Example Cafe</title></head><body><p>Cook needed.</p></body></html>")
        self.assertEqual(found["source"], "text")
        self.assertIn("Cook needed", found["fields"]["description"])

    def test_a_duplicate_is_reported_and_added_only_after_confirmation(self):
        body = {"text": PAGE}
        first = service.read_posting(self.ws, body)
        self.assertIsNone(first["duplicate"])
        added = service.add_vacancy(self.ws, first["fields"])
        self.assertIn("id", added)
        stored = self.ws.vacancy(added["id"])
        self.assertEqual(stored["salary"]["currency"], "GBP")
        self.assertEqual(stored["employment_type"], "full-time")
        again = service.read_posting(self.ws, body)
        self.assertEqual(again["duplicate"]["id"], added["id"])
        self.assertIn("duplicate", service.add_vacancy(self.ws, again["fields"]))

    def test_fetching_respects_robots_and_refuses_local_addresses(self):
        for bad in ("http://example.com/x", "https://192.168.0.1/x", "https://localhost/x", "file:///etc/passwd"):
            with self.assertRaises(WorkspaceError):
                postings.fetch_page(bad, get=lambda url, timeout: b"")
        asked = []

        def get(url, timeout):
            asked.append(url)
            return b"User-agent: *\nDisallow: /jobs/" if url.endswith("robots.txt") else b"<html></html>"

        with self.assertRaises(WorkspaceError):
            postings.fetch_page("https://example.com/jobs/1", get=get)
        self.assertEqual(asked, ["https://example.com/robots.txt"])  # the page itself was never requested


class CareersDetection(unittest.TestCase):
    def test_an_employer_page_that_links_to_a_hiring_system(self):
        html = b'<html><a href="/about">About</a><a href="https://jobs.lever.co/examplecorp/abc">Jobs</a></html>'
        get = lambda url, timeout: b"" if url.endswith("robots.txt") else html  # noqa: E731
        found = employers.detect_in_page("https://www.example.com/careers", get=get)
        self.assertEqual((found["kind"], found["board"]), ("lever", "examplecorp"))
        self.assertIn("robots.txt", found["notice"])

    def test_a_page_with_nothing_readable_points_to_import(self):
        get = lambda url, timeout: b"" if url.endswith("robots.txt") else PAGE.encode()  # noqa: E731
        with self.assertRaises(WorkspaceError) as caught:
            employers.detect_in_page("https://www.example.com/careers", get=get)
        self.assertIn("Import a posting", str(caught.exception))

    def test_unsupported_hiring_systems_are_named_not_guessed(self):
        for address in ("https://jobs.smartrecruiters.com/Example", "https://example.wd3.myworkdayjobs.com/en/x"):
            with self.assertRaises(WorkspaceError) as caught:
                forms.detect_source(address)
            self.assertIn("Import a posting", str(caught.exception))


if __name__ == "__main__":
    unittest.main()
