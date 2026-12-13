# Rolekeel - Copyright (c) 2026 Bilal Ahmed Khanzada. Licence: Rolekeel Community Licence 0.4 (provisional, not legally reviewed), not MIT. See LICENSING.md.
# SPDX-License-Identifier: LicenseRef-Rolekeel-Community-0.4
"""What must not stand among the best matches: an open application, and a role that only mentions your field."""
import unittest

import helpers  # noqa: F401  (the sandbox)
from rolekeel import occupations, relevance, screening, shortlist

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


class OccupationFirst(unittest.TestCase):
    def test_your_kind_of_role_comes_before_the_same_field_and_both_before_a_neighbour(self):
        wanted = ["marketing assistant", "content writer"]
        close = [shortlist._closeness({"level": level, "from_text": text}, title, wanted) for level, text, title in (
            (relevance.ON, False, "Marketing Writer"), (relevance.ON, False, "Social Media Specialist"),
            (relevance.ON, True, "Relationship Manager"), (relevance.ADJACENT, False, "Office Assistant"))]
        self.assertEqual(close, [0, 1, 2, 3])

    def test_a_course_about_the_job_is_not_the_job(self):
        self.assertTrue(relevance.teaches_only("Trainer/Dozent for data analyst courses", ["data analyst"]))
        self.assertFalse(relevance.teaches_only("Maths Lecturer", ["maths lecturer"]))
        for title in ("Analytics Leader", "Data Expert"):
            self.assertEqual(occupations.seniority(title), occupations.SENIOR, title)


class ADegreeCoversSchool(unittest.TestCase):
    def test_a_degree_answers_a_school_leaving_certificate_but_not_named_subjects(self):
        person = {"qualifications": ["BSc"], "location": {"country": "GB"}, "work_authorisation": ["GB"]}
        job = {"title": "Administrator", "company": "Example", "country": "GB"}
        plain = screening.assess({**job, "description": "You need a school leaving certificate."}, person)
        self.assertNotIn("qualifications", plain["waiting_on"])
        subjects = screening.assess({**job, "description": "A school leaving certificate with mathematics at grade C is required."}, person)
        self.assertNotEqual(subjects["decision"], screening.BLOCKED)
        self.assertIn("qualifications", subjects["waiting_on"])


if __name__ == "__main__":
    unittest.main()
