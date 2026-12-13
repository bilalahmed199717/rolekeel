# Rolekeel - Copyright (c) 2026 Bilal Ahmed Khanzada. Licence: Rolekeel Community Licence 0.4 (provisional, not legally reviewed), not MIT. See LICENSING.md.
# SPDX-License-Identifier: LicenseRef-Rolekeel-Community-0.4
"""What must not stand among the best matches: an open application, and a role that only mentions your field."""
import unittest

import helpers  # noqa: F401  (the sandbox)
from rolekeel import occupations, relevance, shortlist

PROFILE = {"skills": ["Python", "SQL", "Excel", "Power BI", "reporting"], "years_experience": 1,
           "background": {"study_fields": ["data science"], "student": "yes"}}
TEXT = ("We are looking for a junior colleague. Data analysis, data analytics, business intelligence and reporting with "
        "SQL, Excel and Power BI. Data analyst experience helps. Entry level, students welcome.")


def grade(title, titles=()):
    fit = relevance.relevance({"title": title, "description": TEXT}, PROFILE, titles)
    return shortlist.reach({"relevance": fit, "experience_gap": 0}, PROFILE, [])


class RankingNoise(unittest.TestCase):
    def test_a_job_with_your_field_in_its_title_stays_a_best_match(self):
        self.assertEqual(grade("Junior Data Analyst")[0], shortlist.BEST)

    def test_an_open_application_is_set_aside_and_says_why(self):
        for title in ("Unsolicited Application", "Initiativbewerbung (m/w/d)", "Join our Talent Pool"):
            found = grade(title)
            self.assertEqual(found[0], shortlist.ASIDE, title)
            self.assertIn("an open application, not a particular job", found[2], title)

    def test_a_role_that_only_mentions_your_field_is_worth_a_look_not_best(self):
        self.assertEqual(grade("Junior Demand Generation Specialist")[0], shortlist.WORTH)


class DataAsASubject(unittest.TestCase):
    def test_selling_or_editing_something_about_data_is_not_data_work(self):
        for title in ("Account Executive, Data 360", "AI Drama Video Editor", "Data Annotator", "Data Center Technician",
                      "Sales Manager Data Solutions"):
            self.assertNotIn(occupations.DATA, occupations.families(title), title)
        for title in ("Data Analyst", "Sales Data Analyst", "Master Data Specialist", "Account Manager Analytics"):
            self.assertIn(occupations.DATA, occupations.families(title), title)


if __name__ == "__main__":
    unittest.main()
