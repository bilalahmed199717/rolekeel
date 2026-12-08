"""Postings clearly outside the countries you search are not imported; anything uncertain is."""
import unittest
from datetime import date

from helpers import WorkspaceCase

from rolekeel import discovery, places

PROFILE = {"search": {"countries": ["DE", "nordics"]}, "regions": {"nordics": ["SE"]}, "location": {"country": "DE"}}


class Reading(unittest.TestCase):
    def test_clearly_elsewhere(self):
        wanted = places.searched(PROFILE)
        for location in ("San Francisco, CA", "London", "New York, NY / Austin, TX", "Remote - US", "Bengaluru, India",
                         "Paris, France", "Toronto"):
            self.assertTrue(places.outside({"location": location}, wanted), location)

    def test_here_or_uncertain_is_kept(self):
        wanted = places.searched(PROFILE)
        for location in ("Berlin", "München, Germany", "Berlin, DE", "London or Berlin", "Remote", "Remote - Europe",
                         "EMEA", "Smalltown", "London; Smalltown", "Stockholm", "", "Hybrid"):
            self.assertFalse(places.outside({"location": location}, wanted), location)

    def test_a_remote_employers_seat_is_not_a_restriction(self):
        wanted = places.searched(PROFILE)
        self.assertFalse(places.outside({"location": "Remote", "arrangement": "remote", "country": "US"}, wanted))
        self.assertTrue(places.outside({"location": "HQ", "country": "US"}, wanted))

    def test_nothing_is_filtered_when_you_did_not_say_where(self):
        self.assertEqual(places.searched({"location": {"country": "DE"}}), set())
        self.assertFalse(places.outside({"location": "London"}, set()))


class Importing(WorkspaceCase):
    def setUp(self):
        super().setUp()
        self.stored = {}
        text = self.ws.profile_path.read_text(encoding="utf-8")
        self.ws.profile_path.write_text(text + """
[search]
countries = ["DE"]
""", encoding="utf-8")

    def run_source(self, source):
        jobs = [{"company": "Acme", "title": "Data Analyst", "description": "Data.", "location": place,
                 "requisition_id": str(n)} for n, place in enumerate(("Berlin", "Austin, TX", "Somewhere"), start=1)]
        state = discovery.load(self.ws)
        return discovery.run_source(self.ws, source, [], state, self.stored, date(2026, 12, 8), fetch=lambda *a, **k: jobs)

    def test_counted_not_imported_and_the_source_can_opt_out(self):
        summary = self.run_source({"kind": "greenhouse", "board": "acme"})
        self.assertEqual((len(summary["added"]), summary["elsewhere"]), (2, 1))
        summary = self.run_source({"kind": "greenhouse", "board": "acme", "anywhere": True})
        self.assertEqual((len(summary["added"]), summary["elsewhere"]), (1, 0))  # the one left out before


if __name__ == "__main__":
    unittest.main()
