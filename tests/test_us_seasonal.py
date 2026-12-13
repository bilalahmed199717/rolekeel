"""The U.S. Department of Labor's seasonal-jobs file. Every record here is invented."""
import io
import json
import unittest
import zipfile
from datetime import date, timedelta

import helpers  # noqa: F401  (puts the tests in their sandbox)

from rolekeel import boards, catalogue, duplicates, forms

LATER = (date.today() + timedelta(days=90)).strftime("%d-%b-%Y")
RECORD = {"caseNumber": "H-400-00000-000001", "tempneedJobtitle": "LANDSCAPE LABORER", "empBusinessName": "Example Lawns",
          "jobCity": "SPRINGFIELD", "jobState": "NY", "tempneedStart": LATER, "tempneedEnd": LATER, "wageFrom": "20.00",
          "wagePer": "Hour", "jobHoursTotal": "40", "jobMinexpmonths": "3", "jobMinspecialreq": "None",
          "jobDuties": "Mow and trim. Questions to pat@example.com or (212) 555-0100 or 2125550199.",
          "emppocEmail": "contact@example.com", "emppocPhone": "2125550111", "empFein": "00-0000000",
          "dateAcceptanceLtrIssued": "2026-12-01T00:00:00.000Z"}


def zipped(records):
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as archive:
        archive.writestr("day_h2b.json", json.dumps(records))
    return out.getvalue()


class SeasonalJobs(unittest.TestCase):
    def test_a_record_becomes_a_vacancy_without_anyones_contact_details(self):
        gone = dict(RECORD, caseNumber="H-400-00000-000002", tempneedStart="01-Jan-2020")
        asked = []

        def get(url, timeout):
            asked.append(url)
            if len(asked) == 1:
                raise boards.SourceError("404", "gone")  # today's file is not there yet
            return zipped([RECORD, gone])

        [job] = boards.fetch("us-seasonal", "all", get=get)
        self.assertEqual(len(asked), 2)
        self.assertEqual((job["title"], job["company"], job["location"], job["country"]),
                         ("Landscape Laborer", "Example Lawns", "Springfield, NY, United States", "US"))
        self.assertEqual(job["url"], "https://seasonaljobs.dol.gov/jobs/H-400-00000-000001")
        self.assertIn("$20.00 per hour", job["description"])
        self.assertIn("Experience required: 3 months", job["description"])
        everything = json.dumps(job)
        for private in ("pat@", "contact@", "555", "00-0000000"):
            self.assertNotIn(private, everything)

    def test_a_file_too_large_to_unpack_is_refused(self):
        limit, boards._SEASONAL_UNZIPPED = boards._SEASONAL_UNZIPPED, 10
        try:
            with self.assertRaises(boards.SourceError):
                boards.fetch("us-seasonal", "all", get=lambda url, timeout: zipped([RECORD]))
        finally:
            boards._SEASONAL_UNZIPPED = limit

    def test_the_search_by_hand_panel_names_it_too(self):
        offered = [s["kind"] for s in catalogue.automatic(["US"], ["trades"], ["landscape laborer"])]
        self.assertIn("us-seasonal", offered)
        self.assertNotIn("us-seasonal", [s["kind"] for s in catalogue.automatic(["US"], ["office"], ["data analyst"])])

    def test_jobs_filed_on_one_day_are_not_one_job(self):
        def job(number, company):
            return {"title": "Landscape Laborer", "company": company, "requisition_id": number,
                    "url": f"https://seasonaljobs.dol.gov/jobs/{number}", "description": "Mow."}

        first, other = job("H-400-26330-000001", "Example Lawns"), job("H-400-26330-000002", "Sample Gardens")
        self.assertIsNone(duplicates.compare(other, first)[0])
        self.assertEqual(duplicates.compare(dict(first), first)[0], "definitive")

    def test_its_address_is_recognised(self):
        self.assertEqual(forms.detect_source("https://seasonaljobs.dol.gov/jobs")["kind"], "us-seasonal")


if __name__ == "__main__":
    unittest.main()
