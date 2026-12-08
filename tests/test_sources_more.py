"""Recruitee, Workable and Arbeitnow: read from the documented shapes, with fictional data."""
import json
import unittest

import helpers  # noqa: F401  (puts src on the path)
from rolekeel import boards, forms

SAMPLES = {
    "recruitee": {"offers": [{"id": 7, "title": "Analyst", "careers_url": "https://example.recruitee.com/o/analyst",
                              "company_name": "Example", "description": "<p>Reports.</p>", "requirements": "<p>SQL</p>",
                              "hybrid": True, "published_at": "2026-12-01 10:00:00 UTC",
                              "locations": [{"city": "Berlin", "country": "Germany", "country_code": "DE"}]}]},
    "workable": {"name": "Example", "jobs": [{"shortcode": "AB1", "title": "Analyst", "city": "Berlin",
                                              "country": "Germany", "telecommuting": True, "published_on": "2026-12-01",
                                              "url": "https://example.workable.com/jobs/1", "description": "<p>SQL</p>"}]},
    "arbeitnow": {"data": [{"slug": "analyst-1", "company_name": "Example", "title": "Analyst", "remote": False,
                            "description": "<p>SQL</p>", "url": "https://www.arbeitnow.com/jobs/analyst-1",
                            "location": "Berlin", "created_at": 1796756130}], "links": {"next": None}},
}


class NewSources(unittest.TestCase):
    def test_each_shape_becomes_a_vacancy(self):
        for kind, sample in SAMPLES.items():
            job = boards.fetch(kind, "example", get=lambda url, timeout, s=sample: json.dumps(s).encode())[0]
            self.assertEqual((job["title"], job["company"]), ("Analyst", "Example"), kind)
            self.assertIn("SQL", job["description"], kind)
            self.assertIn("Berlin", job["location"], kind)
            self.assertTrue(job["requisition_id"] and job["url"] and job["published"], kind)

    def test_arbeitnow_follows_next_pages_on_its_own_host_only(self):
        asked = []

        def get(url, timeout):
            asked.append(url)
            page = dict(SAMPLES["arbeitnow"])
            page["links"] = {"next": "https://www.arbeitnow.com/api/job-board-api?page=2" if len(asked) == 1
                             else "https://elsewhere.example/steal"}
            return json.dumps(page).encode()

        self.assertEqual(len(boards.fetch("arbeitnow", "germany", get=get)), 2)
        self.assertEqual(len(asked), 2)
        self.assertNotIn("arbeitnow", boards.COMPLETE)

    def test_every_offered_kind_is_one_the_reader_knows(self):
        self.assertEqual({k for k, _ in forms.SOURCE_KINDS}, set(boards.KINDS))
        for address, kind in (("https://example.recruitee.com/o/x", "recruitee"),
                              ("apply.workable.com/example/", "workable"), ("https://www.arbeitnow.com/", "arbeitnow")):
            self.assertEqual(forms.detect_source(address)["kind"], kind)


if __name__ == "__main__":
    unittest.main()
