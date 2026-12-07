import unittest

import helpers  # noqa: F401  (sets the import path)

from rolekeel import duplicates as d


def vacancy(**kw):
    return {"company": "Acme Robotics GmbH", "title": "Data Analyst (m/w/d)", "location": "Hamburg", **kw}


class Matching(unittest.TestCase):
    def decide(self, new, *history):
        return d.check(new, list(history))["decision"]

    def test_new(self):
        self.assertEqual(self.decide(vacancy()), d.NEW)

    def test_same_url_ignoring_tracking(self):
        old = vacancy(id="a", url="https://jobs.example.com/p/12345", status="applied")
        new = vacancy(title="Renamed role", url="http://www.jobs.example.com/p/12345/?utm_source=x")
        self.assertEqual(self.decide(new, old), d.ALREADY_APPLIED)

    def test_title_variants_at_the_same_employer_need_a_person(self):
        old = vacancy(company="Acme Robotics", title="Data Analyst in Hamburg", status="applied", id="a")
        self.assertEqual(self.decide(vacancy(), old), d.NEEDS_REVIEW)

    def test_rejected_is_remembered(self):
        old = vacancy(id="a", status="rejected", requisition_id="REQ-77")
        self.assertEqual(self.decide(vacancy(requisition_id="req-77"), old), d.PREVIOUSLY_REJECTED)

    def test_different_requisition_or_city_is_a_different_job(self):
        old = vacancy(id="a", status="applied", requisition_id="1111")
        self.assertEqual(self.decide(vacancy(requisition_id="2222"), old), d.NEW)
        old = vacancy(id="a", status="applied", location="Munich")
        self.assertEqual(self.decide(vacancy(), old), d.NEW)

    def test_parenthetical_legal_entity(self):
        self.assertTrue(d.employer_match("Northwind Insurance", "Northwind Insurance (Direct Cover AG)"))
        self.assertFalse(d.employer_match("Northwind Insurance", "Southwind Insurance AG"))

    def test_generic_word_alone_is_not_a_match(self):
        self.assertFalse(d.employer_match("Digital", "Acme Digital"))

    def test_unreadable_history_is_never_new(self):
        self.assertEqual(d.check(vacancy(), None)["decision"], d.NEEDS_REVIEW)


if __name__ == "__main__":
    unittest.main()
