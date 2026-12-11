"""The search budget, waiting postings, resumed pages, source terms and Recruitee's end date."""
import json
import unittest
from datetime import date, timedelta
from unittest import mock

import helpers
from rolekeel import boards, discovery, forms, service
from rolekeel.schema import WorkspaceError

DAY = date(2030, 1, 10)
BOARD = {"kind": "greenhouse", "board": "q"}


def job(number, title="Data Analyst"):
    return {"company": "Example", "title": f"{title} {number}", "description": "SQL", "requisition_id": str(number)}


def paged(pages, asked):
    """An Arbeitnow answer of `pages`: lists of numbers, newest first."""
    def get(url, timeout=30):
        number = int(url.partition("page=")[2] or 1)
        asked.append(number)
        entries = [{"slug": str(n), "company_name": "Example", "title": f"Analyst {n}", "description": "SQL",
                    "url": f"https://www.arbeitnow.com/jobs/{n}"} for n in pages[number - 1]]
        following = f"https://www.arbeitnow.com/api/job-board-api?page={number + 1}" if number < len(pages) else None
        return json.dumps({"data": entries, "links": {"next": following}}).encode()
    return get


class Waiting(helpers.WorkspaceCase):
    def run_once(self, jobs, **extra):
        return discovery.run(self.ws, [BOARD], [], DAY, everything=True, fetch=lambda *a, **k: list(jobs), **extra)[0]

    def test_what_found_no_room_is_taken_in_without_another_download(self):
        first = self.run_once([job(1), job(2), job(3)], limit=1)
        self.assertEqual((len(first["added"]), first["waiting"]), (1, 2))
        second = discovery.run(self.ws, [BOARD], [], DAY, everything=True, limit=5,
                               fetch=lambda *a, **k: [job(1), job(2), job(3)])[0]
        self.assertEqual((len(second["added"]), second["waiting"]), (2, 0))

    def test_a_whole_board_that_drops_a_waiting_posting_ends_its_wait(self):
        self.run_once([job(1), job(2), job(3)], limit=1)
        summary = self.run_once([job(1)])
        self.assertEqual((summary["added"], summary["waiting"]), ([], 0))

    def test_a_failed_reading_still_takes_in_what_waits(self):
        self.run_once([job(1), job(2), job(3)], limit=1)

        def fail(*a, **k):
            raise boards.SourceError("down", wait=60)

        summary = discovery.run(self.ws, [BOARD], [], DAY, everything=True, fetch=fail)[0]
        self.assertEqual((len(summary["added"]), summary["waiting"], summary["error"]), (2, 0, "down"))
        again = discovery.run(self.ws, [BOARD], [], DAY, everything=True, fetch=fail)[0]
        self.assertIn("asked not to be requested", again["why"])  # Retry-After is honoured

    def test_the_budget_of_a_search_comes_from_the_sources_file(self):
        (self.ws.root / "sources.toml").write_text(
            '[budget]\njobs = 2\n\n[[source]]\nkind = "greenhouse"\nboard = "q"\n', encoding="utf-8")
        summary = self.run_once([job(1), job(2), job(3)])
        self.assertEqual((len(summary["added"]), summary["waiting"]), (2, 1))
        forms.save_sources(self.ws, {"sources": [BOARD]})
        self.assertEqual(discovery.budget(self.ws)["jobs"], 2)  # saving the form keeps it

    def test_a_budget_out_of_range_is_refused(self):
        with self.assertRaises(WorkspaceError):
            forms.save_sources(self.ws, {"sources": [BOARD], "budget": {"pages": "1"}})


class Rest(helpers.WorkspaceCase):
    def test_a_resting_source_hands_over_what_waits_without_a_request(self):
        source = {"kind": "arbeitnow", "board": "germany", "anywhere": True}
        asked = []

        def fetch(*a, **k):
            asked.append(1)
            return [job(1), job(2), job(3)]

        discovery.run(self.ws, [source], [], DAY, fetch=fetch, limit=1)
        second = discovery.run(self.ws, [source], [], DAY, fetch=fetch, limit=5)[0]
        self.assertEqual((len(asked), len(second["added"]), second["waiting"]), (1, 2, 0))
        self.assertIn("resting_until", second)

    def test_a_source_there_was_no_time_for_goes_first_next_time(self):
        other, read, clock = {"kind": "greenhouse", "board": "r"}, [], [0]

        def fetch(kind, board, **_):
            read.append(board)
            clock[0] += 10 ** 6  # this reading takes longer than the whole search may
            return []

        with mock.patch.object(discovery.time, "monotonic", lambda: clock[0]):
            summaries = discovery.run(self.ws, [BOARD, other], [], DAY, fetch=fetch)
        self.assertEqual((read, summaries[1]["why"]), (["q"], "this search's time was up"))
        del read[:]
        discovery.run(self.ws, [BOARD, other], [], DAY, everything=True, fetch=fetch)
        self.assertEqual(read, ["r", "q"])


class Resume(unittest.TestCase):
    def test_jobicy_follows_its_cursor_and_keeps_the_age_of_it(self):
        pages = {"": ([9], "a"), "a": ([8], "b"), "b": ([7], "c"), "c": ([6], None)}
        asked = []

        def get(url, timeout=30):
            cursor = url.partition("&cursor=")[2]
            asked.append(cursor)
            numbers, following = pages[cursor]
            return json.dumps({"jobs": [{"id": n} for n in numbers], "nextCursor": following}).encode()

        first = boards.fetch("jobicy", "data", get=get, pages=2)
        self.assertEqual((asked, first.resume["next"]), (["", "a"], "b"))
        del asked[:]
        started = first.resume["at"] - 100
        second = boards.fetch("jobicy", "data", get=get, pages=2, resume={**first.resume, "at": started})
        self.assertEqual((asked, second.resume["next"], second.resume["at"]), (["", "b"], "c", started))

    def test_jobtech_pages_by_offset(self):
        asked = []

        def get(url, timeout=30):
            offset = int(url.partition("&offset=")[2] or 0)
            asked.append(offset)
            return json.dumps({"total": {"value": 250}, "hits": [{"id": str(n)} for n in
                                                                 range(offset, min(offset + 100, 250))]}).encode()

        first = boards.fetch("jobtech", "data", get=get, pages=2)
        self.assertEqual((asked, first.resume["next"]), ([0, 100], 200))
        del asked[:]
        second = boards.fetch("jobtech", "data", get=get, pages=2, resume=first.resume)
        self.assertEqual((asked, second.resume), ([0, 200], None))  # even two pages a search get to the end

    def test_the_next_search_reads_the_start_and_goes_on_where_the_last_stopped(self):
        pages = [[9, 8], [7, 6], [5, 4], [3, 2], [1]]
        asked = []
        first = boards.fetch("arbeitnow", "germany", get=paged(pages, asked), pages=3)
        self.assertEqual((asked, first.sliced, bool(first.resume)), ([1, 2, 3], False, True))
        del asked[:]
        second = boards.fetch("arbeitnow", "germany", get=paged(pages, asked), pages=3, resume=first.resume)
        self.assertEqual((asked, second.sliced), ([1, 3, 4], True))
        del asked[:]
        third = boards.fetch("arbeitnow", "germany", get=paged(pages, asked), pages=3, resume=second.resume)
        self.assertEqual((asked, third.resume), ([1, 4, 5], None))


class Terms(helpers.WorkspaceCase):
    SOURCE = {"kind": "arbeitnow", "board": "germany"}

    def test_arbeitnow_is_switched_on_only_with_a_yes(self):
        with self.assertRaisesRegex(WorkspaceError, "arbeitnow.com/terms"):
            forms.save_sources(self.ws, {"sources": [self.SOURCE]})
        with self.assertRaisesRegex(WorkspaceError, "confirm its terms"):
            service.save_sources_text(self.ws, '[[source]]\nkind = "arbeitnow"\nboard = "germany"\n')
        forms.save_sources(self.ws, {"sources": [self.SOURCE], "accept_terms": ["arbeitnow"]})
        forms.save_sources(self.ws, {"sources": [self.SOURCE]})  # a saved source is not asked again

    def test_recruitee_is_not_requested_from_its_end_date(self):
        self.assertEqual(boards.retired("recruitee", boards.RECRUITEE_ENDS - timedelta(days=1)), "")
        self.assertIn("10 February 2027", boards.notice("recruitee", date(2026, 12, 11)))
        self.assertIn("no longer reads", boards.retired("recruitee", boards.RECRUITEE_ENDS))
        with mock.patch.object(boards, "date") as clock:
            clock.today.return_value = boards.RECRUITEE_ENDS
            with self.assertRaisesRegex(boards.SourceError, "no longer reads"):
                boards.fetch("recruitee", "acme", get=lambda *a: self.fail("requested"))


class Removal(unittest.TestCase):
    def test_closed_himalayas_jobs_are_not_listed(self):
        self.assertTrue(discovery.removed({"source": "himalayas:x", "expires": "2030-01-01"}, DAY))
        self.assertFalse(discovery.removed({"source": "greenhouse:x", "status": discovery.CLOSED}, DAY))


if __name__ == "__main__":
    unittest.main()
