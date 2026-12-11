"""Cut-off lists, hand-added duplicates, forgiving history import, country names and readable messages. No network."""
import json
import unittest
from datetime import date

import helpers
from rolekeel import boards, discovery, history, service, storage, tracker
from rolekeel.schema import WorkspaceError

DAY = date(2030, 12, 10)


def pages(total_pages, per_page=2, count=None, fail_on=0):
    """A fictional paged list -> (get, the addresses asked for)."""
    asked = []

    def get(url, timeout):
        asked.append(url)
        number = len(asked)
        if number == fail_on:
            raise boards.SourceError("The source answered 503.")
        data = [{"slug": f"job-{number}-{i}", "title": "Analyst", "company_name": "Example", "description": "SQL"}
                for i in range(per_page)]
        following = f"https://www.arbeitnow.com/api/job-board-api?page={number + 1}" if number < total_pages else None
        answer = {"data": data, "links": {"next": following}}
        if count:
            answer["meta"] = {"count": count}
        return json.dumps(answer).encode()

    return get, asked


class CutOff(unittest.TestCase):
    def test_a_longer_list_is_reported_with_its_size_when_the_source_gives_one(self):
        get, asked = pages(100, count=200)
        read = 2 * boards.PAGES["arbeitnow"]
        found = boards.fetch("arbeitnow", "germany", get=get)
        self.assertEqual((len(asked), found.cut), (boards.PAGES["arbeitnow"], {"read": read, "total": 200}))
        get, _ = pages(100)
        self.assertEqual(boards.fetch("arbeitnow", "germany", get=get).cut, {"read": read, "total": None})

    def test_a_whole_list_is_not_called_cut(self):
        get, asked = pages(13)
        found = boards.fetch("arbeitnow", "germany", get=get)
        self.assertEqual((len(asked), len(found), found.cut), (13, 26, None))

    def test_a_country_you_do_not_search_is_read_shallowly(self):
        get, asked = pages(100)
        boards.fetch("arbeitnow", "germany", get=get, countries=["SE"])
        self.assertEqual(len(asked), boards.AWAY_PAGES)

    def test_a_later_page_that_fails_keeps_the_earlier_ones(self):
        get, _ = pages(100, count=200, fail_on=3)
        found = boards.fetch("arbeitnow", "germany", get=get)
        self.assertEqual((len(found), found.cut), (4, {"read": 4, "total": 200}))

    def test_check_now_stops_at_the_page_that_holds_the_vacancy(self):
        get, asked = pages(100)
        self.assertEqual(boards.check_one("arbeitnow", "germany", "job-2-0", get=get)[0], boards.OPEN)
        self.assertEqual(len(asked), 2)

    def test_a_wrong_board_name_is_said_in_words(self):
        def get(url, timeout):
            raise boards.SourceError("The source answered 404.", "gone")

        with self.assertRaisesRegex(boards.SourceError, "no careers page named 'exampel'"):
            boards.fetch("lever", "exampel", get=get)


class Window(helpers.WorkspaceCase):
    JOB = {"company": "Fjord Example", "title": "Analyst", "description": "SQL daily.", "country": "Germany"}

    def test_the_same_job_added_by_hand_twice_is_asked_about(self):
        first = service.add_vacancy(self.ws, dict(self.JOB))["id"]
        self.assertEqual(self.ws.vacancy(first)["country"], "DE")
        count = len(self.ws.vacancy_ids())
        self.assertEqual(service.add_vacancy(self.ws, dict(self.JOB))["duplicate"]["id"], first)
        self.assertEqual(len(self.ws.vacancy_ids()), count)
        self.assertNotEqual(service.add_vacancy(self.ws, dict(self.JOB, confirm=True))["id"], first)

    def test_a_hand_added_job_has_no_source_to_check_and_history_is_named(self):
        vacancy_id = service.add_vacancy(self.ws, dict(self.JOB))["id"]
        tracker.save(self.ws, self.ws.vacancy(vacancy_id), "applied", on="2026-01-05")
        detail = service.vacancy_detail(self.ws, vacancy_id)
        self.assertFalse(detail["checkable"])
        # the screen never flags a vacancy against its own application; the history names it instead
        self.assertEqual(detail["duplicate_evidence"], [])
        self.assertEqual(detail["duplicate"], "NEW")
        self.assertFalse(any(b.startswith("Duplicate check") for b in detail["blockers"]))
        self.assertEqual(detail["history"][-1]["status"], "applied")
        self.assertFalse(discovery.checkable({}))

    def test_country_names_in_the_guided_setup(self):
        values = dict(service.setup_values(self.ws), country="Germany",
                      work_authorisation=["Germany", "United Kingdom", "PK SE"], needs_sponsorship=[])
        service.save_setup(self.ws, values)
        profile = self.ws.profile()
        self.assertEqual((profile["location"]["country"], profile["work_authorisation"]),
                         ("DE", ["DE", "GB", "PK", "SE"]))


class Import(helpers.WorkspaceCase):
    def write(self, text):
        path = self.tmp / "past.csv"
        storage.write_text(path, text)
        return path

    def test_common_headings_and_dates(self):
        path = self.write("Employer;Job title;Status;Date applied;Notes;Country\n"
                          "Acme;Analyst;applied;03.09.2030;called;Germany\n"
                          "Beta;Analyst;applied;13/09/2030;;DE\n"
                          "Gamma;Analyst;applied;03/09/2030;;DE\n")
        result = history.run(self.ws, path, dry_run=True, today=DAY)
        self.assertEqual([(e["applied_on"], e["note"], e["country"]) for e in result["added"]],
                         [("2030-09-03", "called", "DE"), ("2030-09-13", "", "DE")])
        self.assertEqual([row for row, _ in result["errors"]], [3])
        self.assertIn("two ways", result["errors"][0][1])

    def test_good_rows_only_when_asked_and_only_as_previewed(self):
        before = tracker.records(self.ws)
        path = self.write("company,title,status\nAcme,Analyst,applied\nBeta,Analyst,unsure\n")
        history.run(self.ws, path, today=DAY)
        self.assertEqual(tracker.records(self.ws), before)
        with self.assertRaisesRegex(WorkspaceError, "differ from the preview"):
            history.run(self.ws, path, today=DAY, skip_invalid=True, expected={"added": 2, "errors": 0})
        history.run(self.ws, path, today=DAY, skip_invalid=True, expected={"added": 1, "errors": 1})
        self.assertEqual(len(tracker.records(self.ws)), len(before) + 1)
        again = history.run(self.ws, path, today=DAY, dry_run=True)
        self.assertIn("already recorded: Acme, Analyst", again["skipped"][0][1])

class SearchSources(unittest.TestCase):
    """Totals as the two search services send them (fictional entries)."""

    def test_jobtech_and_himalayas_say_how_many_were_left(self):
        def answer(value):
            return lambda url, timeout: json.dumps(value).encode()

        hit = {"id": "1", "headline": "Analyst", "employer": {"name": "Example"}, "description": {"text": "SQL"}}
        found = boards.fetch("jobtech", "data", get=answer({"total": {"value": 17}, "hits": [hit]}))
        self.assertEqual(found.cut, {"read": 1, "total": 17})
        job = {"guid": "1", "title": "Analyst", "companyName": "Example", "description": "SQL"}
        found = boards.fetch("himalayas", "data", get=answer({"totalCount": 40, "jobs": [job]}))
        self.assertEqual(found.cut, {"read": 1, "total": 40})
        self.assertIsNone(boards.fetch("himalayas", "data", get=answer({"totalCount": 1, "jobs": [job]})).cut)


if __name__ == "__main__":
    unittest.main()
