"""Everyday-workflow fixes: a labelled posting link, Yes/No for a right to work, a pointer for a CV with no facts, Add all."""
import unittest
from pathlib import Path

import helpers
from rolekeel import postings, service

JS = (Path(helpers.REPO) / "src" / "rolekeel" / "webui" / "app.js").read_text(encoding="utf-8")


class PastedLink(unittest.TestCase):
    TEXT = "Nurse\nEmployer: Acme Hospital\nLocation: Leeds, United Kingdom\nLink: https://example.com/jobs/12.\nMore text."

    def test_a_labelled_link_is_taken_as_the_posting_address(self):
        self.assertEqual(postings.from_text(self.TEXT)["url"], "https://example.com/jobs/12")

    def test_a_given_address_wins_and_a_stray_link_is_not_taken(self):
        self.assertEqual(postings.from_text(self.TEXT, "https://other.example/x")["url"], "https://other.example/x")
        self.assertNotIn("url", postings.from_text("Nurse\nSee https://example.com/about for the company."))
        self.assertNotIn("url", postings.from_text("Nurse\nLink: http://example.com/insecure"))


class LegalAnswers(unittest.TestCase):
    def package(self, kind, quote):
        return {"eligibility": {"requirements": [{"type": kind, "status": "unknown", "mandatory": True, "quote": quote}]},
                "conditions": [("k", 'Needed: "%s"' % quote)], "legal_bars": ()}

    def test_a_right_to_work_is_yes_or_no_only(self):
        kinds = service.question_kinds(self.package("authorisation", "Right to work in the UK"))
        self.assertEqual([c[0] for c in kinds["k"]["choices"]], ["yes", "no"])

    def test_other_requirements_keep_only_related(self):
        kinds = service.question_kinds(self.package("experience", "Experience of ward work"))
        self.assertEqual([c[0] for c in kinds["k"]["choices"]], ["yes", "partly", "no"])


class Screens(unittest.TestCase):
    def test_a_cv_with_no_facts_points_at_start_from_my_profile(self):
        self.assertIn('Open CV and press \\"Start from my profile\\"', JS)
        self.assertNotIn('" Add your facts under CV."', JS)

    def test_the_vacancy_page_asks_a_right_to_work_as_yes_or_no(self):
        self.assertIn('["authorisation", "residence"].includes(r.type)', JS)

    def test_the_cv_import_has_one_button_for_all_entries(self):
        self.assertIn('"Add all " + nodes.filter', JS)
        self.assertIn("node.post = item.known ? null : post", JS)

    def test_an_applied_vacancy_does_not_read_as_new_with_no_record(self):
        self.assertIn("Your own record of it is below.", JS)


if __name__ == "__main__":
    unittest.main()


class CityName(unittest.TestCase):
    def test_the_city_box_has_an_accessible_name(self):
        self.assertIn('autocomplete: "off", "aria-label": "City"', JS)


class SecondReadingSoon(unittest.TestCase):
    def test_every_source_with_a_shortest_interval_says_why_it_is_not_read_again(self):
        from rolekeel import boards, discovery
        for kind in boards.LEAST_SECONDS:
            self.assertIn(kind, discovery._TOO_SOON, kind)

    def test_a_second_reading_inside_the_interval_is_a_rest_note_and_not_a_crash(self):
        from rolekeel import discovery
        state = {"sources": {}}
        source = {"kind": "remotive", "board": "all"}
        self.assertIsNone(discovery._not_now(source, state))
        again = discovery._not_now(source, state)
        self.assertIn("resting_until", again)
        self.assertIn("six hours", again["why"])


class OfflineReading(helpers.WorkspaceCase):
    DEMO = False

    def test_a_reading_that_got_no_answer_does_not_start_the_waiting_time(self):
        from rolekeel import boards, discovery

        def offline(kind, board, **_):
            raise boards.SourceError("Could not read the source: no connection")
        health = {"read_at": 123.0}
        jobs, error = discovery._listing(self.ws, {"kind": "remotive", "board": "all"}, [], offline, health)
        self.assertIsNone(jobs)
        self.assertNotIn("read_at", health)

    def test_an_answer_with_an_error_status_keeps_the_waiting_time(self):
        from rolekeel import boards, discovery

        def refused(kind, board, **_):
            raise boards.SourceError("The source answered 429.", "refused")
        health = {"read_at": 123.0}
        discovery._listing(self.ws, {"kind": "remotive", "board": "all"}, [], refused, health)
        self.assertIn("read_at", health)
