# Rolekeel - Copyright (c) 2026 Bilal Ahmed Khanzada. Licence: Rolekeel Community Licence 0.4 (provisional, not legally reviewed), not MIT. See LICENSING.md.
# SPDX-License-Identifier: LicenseRef-Rolekeel-Community-0.4
"""Location lines as employer job boards write them, in many countries, and the look-alikes that must stay open."""
import unittest

import helpers  # noqa: F401  (the sandbox)
from rolekeel import places
from rolekeel.rules import geography


def read(line):
    return [(one["status"], one["countries"]) for one in places.resolve(line)]


class CountryLists(unittest.TestCase):
    def test_a_list_of_countries_is_read_to_its_end(self):
        self.assertEqual(places.named("Canada,  France,  UK,  USA"), {"CA", "FR", "GB", "US"})
        long = "Antigua and Barbuda, Argentina, Australia, Austria, Bahrain, Belgium, Brazil, Canada, Denmark, India"
        self.assertIn("IN", places.named(long))
        for line in ("Canada, France, UK, USA, Worldwide", "Canada, France, UK, USA, anywhere"):
            self.assertEqual(places.named(line), set(), line)
        mixed = "APAC, LATAM, Canada, China, USA"
        self.assertEqual(places.named(mixed), set())
        self.assertIn("IN", places.restriction(mixed))
        for line in ("Atlanta, Georgia, US", "Dover, DE", "Berlin, Germany", "Austin, TX, USA"):
            self.assertNotEqual(places.named(line), {"GE", "US"}, line)
            self.assertFalse(places._country_list(line), line)


class PartlyReadLists(unittest.TestCase):
    def test_a_list_with_an_unread_item_never_excludes(self):
        for line in ("Dublin, United States, Canada, United Kingdom, Germany",
                     "USA, Canada, United Kingdom, Australia, Germany, Republic of Ireland",
                     "LATAM, USA, Canada, UK, Australia, Germany, Republic of Ireland"):
            self.assertEqual(places.restriction(line), set(), line)
            job = {"location": line, "arrangement": "remote", "title": "Analyst", "description": "Analysis."}
            self.assertFalse(places.outside(job, {"IE"}), line)
            self.assertEqual(geography.elsewhere(job, {"IE"}), "", line)
        self.assertFalse(places.partly_read("Canada, France, United Kingdom"))


class BoardFormats(unittest.TestCase):
    def test_country_code_country_first_office_word_and_street_address(self):
        for line, country in (("DE-Berlin", "DE"), ("GB-London", "GB"), ("IN-Bengaluru", "IN"), ("CA-Toronto", "CA"),
                              ("India, Hyderabad", "IN"), ("India, Delhi NCR", "IN"), ("Mannheim Büro", "DE"),
                              ("Otto-Ostrowski-Straße 7, 10249 Berlin", "DE"),
                              ("21 Ha'Arba'a St., 20th floor, Tel Aviv", "IL")):
            self.assertEqual(read(line), [("resolved", [country])], line)
        self.assertEqual({c for _, found in read("US-SF-HQ, US-NYC, US-CHI") for c in found}, {"US"})

    def test_a_state_code_or_a_second_country_is_not_read_as_the_country_in_front(self):
        for line in ("CA-San Francisco", "DE-Dover", "Georgia, Atlanta", "Germany, UK, USA", "3 Locations"):
            self.assertNotIn(read(line), ([("resolved", ["CA"])], [("resolved", ["DE"])], [("resolved", ["GE"])]), line)


if __name__ == "__main__":
    unittest.main()
