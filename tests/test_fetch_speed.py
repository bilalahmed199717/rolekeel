"""Faster reading of many sources, and a record of how each source does. No test asks the network."""
import contextlib
import io
import json
import threading
import time
import types
import unittest
import urllib.error
import urllib.request
from datetime import date, timedelta
from unittest import mock

import helpers
from rolekeel import boards, cli, discovery, fetching, forms, server, sourcehealth
from rolekeel.schema import WorkspaceError

DAY = date(2030, 3, 4)
REAL_DOWNLOAD = boards.download  # the network is only reached through urllib's urlopen, which a test replaces


def job(number, title="Data Analyst"):
    return {"company": "Example", "title": f"{title} {number}", "description": "SQL", "requisition_id": str(number)}


def listing(*numbers):
    found = boards.Listing(job(n) for n in numbers)
    found.ids = frozenset(str(n) for n in numbers)
    return found


def no_network(*args, **kwargs):
    raise AssertionError("a test asked the network")


class Base(helpers.WorkspaceCase):
    def setUp(self):
        super().setUp()
        for target in ("rolekeel.boards.download", "urllib.request.urlopen"):
            patcher = mock.patch(target, no_network)
            patcher.start()
            self.addCleanup(patcher.stop)

    def settings(self, text=""):
        (self.ws.root / "sources.toml").write_text(text, encoding="utf-8")

    def run_(self, sources, fetch, **options):
        return discovery.run(self.ws, sources, [], DAY, fetch=fetch, **options)


def employers(count, kind="personio"):
    """Every personio board is a host of its own."""
    return [{"kind": kind, "board": f"firm{n:03d}"} for n in range(count)]


class Concurrency(Base):
    def test_workers_read_at_once_but_never_two_on_one_host(self):
        self.settings("[budget]\nworkers = 3\n")
        sources = [*employers(9), *[{"kind": "greenhouse", "board": f"gh{n}"} for n in range(5)]]
        lock, inside, peaks, total = threading.Lock(), {}, {}, [0, 0]

        def fetch(kind, board, **_):
            host = boards.host_of(kind, board)
            with lock:
                inside[host] = inside.get(host, 0) + 1
                total[0] += 1
                peaks[host] = max(peaks.get(host, 0), inside[host])
                total[1] = max(total[1], total[0])
            time.sleep(0.03)
            with lock:
                inside[host] -= 1
                total[0] -= 1
            return listing(1)

        summaries = self.run_(sources, fetch)
        self.assertEqual(len(summaries), 14)
        self.assertEqual(max(peaks.values()), 1)  # one host, one request at a time
        self.assertGreater(total[1], 1)  # but different hosts did overlap
        self.assertLessEqual(total[1], 3)  # and never more than `workers`

    def test_one_worker_reads_one_after_the_other_in_order(self):
        self.settings("[budget]\nworkers = 1\n")
        order, now = [], [0, 0]

        def fetch(kind, board, **_):
            now[0] += 1
            now[1] = max(now[1], now[0])
            order.append(board)
            time.sleep(0.01)
            now[0] -= 1
            return listing(1)

        sources = employers(5)
        summaries = self.run_(sources, fetch)
        self.assertEqual((order, now[1]), ([s["board"] for s in sources], 1))
        self.assertEqual([s["source"] for s in summaries], [f"personio:{s['board']}" for s in sources])

    def test_the_order_of_the_summaries_does_not_depend_on_who_finishes_first(self):
        sources = employers(8)
        delays = {s["board"]: 0.12 - 0.015 * n for n, s in enumerate(sources)}  # the first is the slowest

        def fetch(kind, board, **_):
            time.sleep(delays[board])
            return listing(1)

        summaries = self.run_(sources, fetch)
        self.assertEqual([s["source"] for s in summaries], [f"personio:{s['board']}" for s in sources])

    def test_a_workers_value_out_of_range_is_refused(self):
        for bad in (9, -1, 100, True):
            with self.assertRaises(WorkspaceError):
                forms.save_sources(self.ws, {"sources": [{"kind": "greenhouse", "board": "q"}],
                                             "budget": {"workers": bad}})
        self.settings("[budget]\nworkers = 8\n[[source]]\nkind = \"greenhouse\"\nboard = \"q\"\n")
        self.assertEqual(discovery.budget(self.ws)["workers"], 8)
        self.assertEqual(discovery.FETCHING["workers"], 4)

    def test_saving_the_sources_form_keeps_the_reading_settings(self):
        self.settings("[budget]\nworkers = 2\nmin_hours = 12\nmin_hours_lever = 1\njobs = 5\n\n"
                      "[[source]]\nkind = \"greenhouse\"\nboard = \"q\"\n")
        forms.save_sources(self.ws, {"sources": [{"kind": "greenhouse", "board": "q"}], "budget": {"jobs": "7"}})
        found = discovery.saved_budget(self.ws)
        self.assertEqual((found["workers"], found["min_hours"], found["min_hours_lever"], found["jobs"]), (2, 12, 1, 7))

    def test_a_host_that_answers_429_is_left_alone_for_the_rest_of_the_search(self):
        sources = [{"kind": "greenhouse", "board": f"gh{n}"} for n in range(4)] + [{"kind": "lever", "board": "x"}]
        asked = []

        def fetch(kind, board, **_):
            asked.append(board)
            if board == "gh1":
                raise boards.SourceError("The source answered 429.", "refused")
            return listing(1)

        summaries = self.run_(sources, fetch)
        self.assertEqual(sorted(asked), ["gh0", "gh1", "x"])
        self.assertIn("429", summaries[2]["why"])
        self.assertIn("429", summaries[3]["why"])
        self.assertEqual(summaries[4]["listed"], 1)  # another host is not affected

    def test_prefetch_by_itself_obeys_workers_hosts_and_order(self):
        lock, inside, seen = threading.Lock(), {}, {"peak": 0, "host": 0}

        def make(host):
            def work():
                with lock:
                    inside[host] = inside.get(host, 0) + 1
                    seen["host"] = max(seen["host"], inside[host])
                    seen["peak"] = max(seen["peak"], sum(inside.values()))
                time.sleep(0.02)
                with lock:
                    inside[host] -= 1
                return host
            return work

        tasks = [(f"k{n}", f"h{n % 3}", make(f"h{n % 3}")) for n in range(12)]
        pool = fetching.Prefetch(tasks, 2).start()
        try:
            self.assertEqual([pool.result(f"k{n}") for n in range(12)], [f"h{n % 3}" for n in range(12)])
        finally:
            pool.close()
        self.assertEqual(seen["host"], 1)
        self.assertLessEqual(seen["peak"], 2)

    def test_a_task_that_raises_is_raised_where_it_is_asked_for_and_the_others_run(self):
        def boom():
            raise ValueError("no")

        pool = fetching.Prefetch([("a", "h1", boom), ("b", "h2", lambda: 2)], 2).start()
        try:
            self.assertEqual(pool.result("b"), 2)
            with self.assertRaises(ValueError):
                pool.result("a")
        finally:
            pool.close()

    def test_one_failing_source_never_stops_the_others(self):
        sources = employers(6)

        def fetch(kind, board, **_):
            if board == "firm001":
                raise boards.SourceError("down")
            if board == "firm003":
                raise RuntimeError("something nobody foresaw")
            return listing(1)

        summaries = self.run_(sources, fetch)
        self.assertEqual([bool(s["error"]) for s in summaries], [False, True, False, True, False, False])
        self.assertEqual([s["listed"] for s in summaries if not s["error"]], [1, 1, 1, 1])


class Spacing(Base):
    def test_two_threads_on_one_host_keep_the_pause_between_requests(self):
        # On a clock that only moves when somebody sleeps: what a busy machine does to real time says nothing about
        # the rule (tests/test_access.py covers threads that wake late).
        now, went, lock = [1000.0], [], threading.Lock()

        def sleep(seconds):
            with lock:
                now[0] += seconds

        def ask():
            boards._wait_turn("https://api.lever.co/v0/postings/x")
            with lock:
                went.append(boards._asked["api.lever.co"])

        clock = types.SimpleNamespace(monotonic=lambda: now[0], sleep=sleep)
        with mock.patch.object(boards, "SECONDS_BETWEEN", 0.08), mock.patch.dict(boards._asked, clear=True), \
                mock.patch.object(boards, "time", clock):
            threads = [threading.Thread(target=ask) for _ in range(4)]
            for thread in threads:
                thread.start()
            for thread in threads:
                thread.join()
            last = boards._asked["api.lever.co"]
        self.assertGreaterEqual(last - 1000.0, 3 * 0.08 - 1e-9)  # four requests, three pauses

    def test_arbeitnow_keeps_its_own_slower_pace_and_its_fifteen_minutes(self):
        self.assertEqual(boards.SLOWER["www.arbeitnow.com"], 5.0)
        self.assertEqual(boards.LEAST_SECONDS["arbeitnow"], 900)
        self.assertEqual(boards.PAGES["arbeitnow"], 14)
        self.assertEqual(boards.host_of("arbeitnow", "all"), "www.arbeitnow.com")


class Unchanged(Base):
    def source(self):
        return [{"kind": "greenhouse", "board": "q"}]

    def test_the_same_list_again_has_nothing_to_process(self):
        calls = []

        def fetch(kind, board, **_):
            calls.append(1)
            return listing(1, 2, 3)

        first = self.run_(self.source(), fetch, everything=True)[0]
        second = self.run_(self.source(), fetch, everything=True)[0]
        self.assertEqual(len(first["added"]), 3)
        self.assertEqual((len(calls), second["added"], second["listed"]), (2, [], 3))
        self.assertIn("same jobs", second["unchanged"])
        third = self.run_(self.source(), lambda *a, **k: listing(1, 2, 3, 4), everything=True)[0]
        self.assertEqual((len(third["added"]), "unchanged" in third), (1, False))

    def test_an_unchanged_list_still_confirms_the_jobs_open_today(self):
        self.run_(self.source(), lambda *a, **k: listing(1), everything=True)
        later, state = date(2030, 3, 9), discovery.load(self.ws)
        discovery._still_listed(state, "greenhouse:q", self.source()[0], later)
        entry = next(iter(state["vacancies"].values()))
        self.assertEqual((entry["checked_on"], entry["last_seen"]), (later.isoformat(),) * 2)

    def test_a_new_day_is_read_and_counted_even_when_the_list_is_the_same(self):
        self.run_(self.source(), lambda *a, **k: listing(1), everything=True)
        again = discovery.run(self.ws, self.source(), [], date(2030, 3, 5), fetch=lambda *a, **k: listing(1))[0]
        self.assertNotIn("unchanged", again)
        self.assertNotIn("resting_until", again)

    def test_changed_settings_read_the_same_list_again(self):
        self.run_(self.source(), lambda *a, **k: listing(1), everything=True)
        again = discovery.run(self.ws, self.source(), [{"name": "Other", "titles": ["Nurse"]}], DAY, everything=True,
                              fetch=lambda *a, **k: listing(1))[0]
        self.assertNotIn("unchanged", again)

    def test_a_304_is_nothing_to_process_and_the_request_was_conditional(self):
        sent = []

        class Answer:
            headers = {"ETag": '"v1"', "Last-Modified": "Mon, 04 Mar 2030 08:00:00 GMT"}

            def __enter__(self):
                return self

            def __exit__(self, *exc):
                return False

            def geturl(self):
                return "https://boards-api.greenhouse.io/v1/boards/q/jobs?content=true"

            def read(self, n=-1):
                return json.dumps({"jobs": [{"id": 7, "title": "Data Analyst", "content": "SQL",
                                             "company_name": "Example", "absolute_url": "https://example.test/7"}]}).encode()

        def urlopen(request, timeout=30):
            sent.append(dict(request.header_items()))
            if request.get_header("If-none-match"):
                raise urllib.error.HTTPError(request.full_url, 304, "Not Modified", {}, io.BytesIO(b""))
            return Answer()

        with mock.patch("urllib.request.urlopen", urlopen), mock.patch.object(boards, "_wait_turn", lambda url: None), \
                mock.patch.object(boards, "download", REAL_DOWNLOAD):
            first = self.run_(self.source(), boards.fetch, everything=True)[0]
            second = self.run_(self.source(), boards.fetch, everything=True)[0]
        self.assertEqual(len(first["added"]), 1)
        self.assertNotIn("If-none-match", sent[0])
        self.assertEqual(sent[1]["If-none-match"], '"v1"')
        self.assertEqual(sent[1]["If-modified-since"], "Mon, 04 Mar 2030 08:00:00 GMT")
        self.assertEqual((second["added"], second["listed"], second["error"]), ([], 1, ""))
        self.assertIn("nothing changed", second["unchanged"])
        self.assertEqual(discovery.load(self.ws)["sources"]["greenhouse:q"]["failures"], 0)

    def test_no_validators_are_kept_after_a_failed_reading(self):
        self.run_(self.source(), lambda *a, **k: listing(1), everything=True)
        self.run_(self.source(), lambda *a, **k: (_ for _ in ()).throw(boards.SourceError("down")), everything=True)
        health = discovery.load(self.ws)["sources"]["greenhouse:q"]
        self.assertTrue(health["last_error"])
        self.assertEqual(discovery._known_validators(self.source()[0], health, health["signature"]), {})


class Interval(Base):
    def source(self):
        return [{"kind": "greenhouse", "board": "q"}]

    def test_a_source_read_lately_is_not_downloaded_again_unless_forced(self):
        calls = []

        def fetch(kind, board, **_):
            calls.append(1)
            return listing(1)

        self.run_(self.source(), fetch)
        second = self.run_(self.source(), fetch)[0]
        self.assertEqual(len(calls), 1)
        self.assertIn("6 hours", second["why"])
        self.assertIn("resting_until", second)
        self.run_(self.source(), fetch, force=True)
        self.assertEqual(len(calls), 2)
        self.run_(self.source(), fetch, everything=True)
        self.assertEqual(len(calls), 3)

    def test_the_interval_passes_and_can_be_set_per_kind_or_off(self):
        calls = []

        def fetch(kind, board, **_):
            calls.append(kind)
            return listing(len(calls))

        self.run_(self.source(), fetch)
        later = time.time() + 7 * 3600
        with mock.patch.object(discovery.time, "time", lambda: later):
            self.run_(self.source(), fetch)
        self.assertEqual(len(calls), 2)  # more than 6 hours: read again
        self.settings("[budget]\nmin_hours = 24\nmin_hours_greenhouse = 0\n")
        self.run_(self.source(), fetch)
        self.run_(self.source(), fetch)
        self.assertEqual(len(calls), 4)  # this kind is not held back
        self.settings("[budget]\nmin_hours = 0\n")
        self.run_(self.source(), fetch)
        self.assertEqual(len(calls), 5)
        with self.assertRaises(WorkspaceError):
            forms.save_sources(self.ws, {"sources": self.source(), "budget": {"min_hours_greenhouse": "9999"}})

    def test_a_failed_source_is_not_held_back_by_the_interval(self):
        calls = []

        def fetch(kind, board, **_):
            calls.append(1)
            if len(calls) == 2:
                raise boards.SourceError("down")
            return listing(1)

        self.run_(self.source(), fetch)
        self.run_(self.source(), fetch, force=True)
        self.run_(self.source(), fetch)  # the last reading failed: it is not "read lately"
        self.assertEqual(len(calls), 3)

    def test_the_fetch_command_has_force_and_prints_the_resting_message(self):
        self.settings('[[source]]\nkind = "greenhouse"\nboard = "q"\n')
        calls = []

        class Answer:
            headers = {}

            def __enter__(self):
                return self

            def __exit__(self, *exc):
                return False

            def geturl(self):
                return "https://boards-api.greenhouse.io/v1/boards/q/jobs?content=true"

            def read(self, n=-1):
                return json.dumps({"jobs": [{"id": 7, "title": "Data Analyst", "content": "SQL",
                                             "company_name": "Example", "absolute_url": "https://example.test/7"}]}).encode()

        def urlopen(request, timeout=30):
            calls.append(request.full_url)
            return Answer()

        def command(*arguments):
            text = io.StringIO()
            with mock.patch("urllib.request.urlopen", urlopen), mock.patch.object(boards, "_wait_turn", lambda url: None), \
                    mock.patch.object(boards, "download", REAL_DOWNLOAD), mock.patch.object(discovery, "run", wraps=discovery.run) as spy, contextlib.redirect_stdout(text):
                cli.main(["--workspace", str(self.ws.root), "fetch", *arguments])
            return text.getvalue(), spy.call_args.kwargs

        first, _ = command()
        second, _ = command()
        forced, options = command("--force")
        self.assertIn("1 listed", first)
        self.assertIn("not read, resting until", second)
        self.assertEqual(len(calls), 2)  # the second command asked nothing
        self.assertTrue(options["force"])
        self.assertIn("unchanged", forced)  # read again, and the same jobs: nothing to process


class Health(Base):
    def row(self, **values):
        return {"last_checked": "2030-03-04", "last_ok": "2030-03-04", "consecutive_failures": 0, "listings": 50,
                "matching": 3, "first_ok": "2029-01-01", "recent": [], **values}

    def status(self, **values):
        return sourcehealth.status(self.row(**values), DAY)[0]

    def test_the_five_words(self):
        old = (DAY - timedelta(days=45)).isoformat()
        self.assertEqual(self.status(last_new_on=(DAY - timedelta(days=10)).isoformat()), "active")
        self.assertEqual(self.status(last_new_on=old), "quiet")
        self.assertEqual(self.status(consecutive_failures=3, last_error="down", last_error_kind="unreachable"),
                         "unreachable")
        self.assertEqual(self.status(consecutive_failures=2, last_error_kind="unreachable", last_new_on=old), "quiet")
        self.assertEqual(self.status(consecutive_failures=1, last_error_kind="gone", last_ok=""), "not found")
        flat = [{"on": "2030-03-0%d" % n, "listings": 50, "matching": 0, "added": 0} for n in range(1, 6)]
        self.assertEqual(self.status(last_new_on=old, recent=flat, matching=0), "unproductive")
        self.assertEqual(self.status(last_new_on=old, recent=flat[:4]), "quiet")  # fewer than five readings
        small = [{**r, "listings": 4} for r in flat]
        self.assertEqual(self.status(last_new_on=old, recent=small), "quiet")  # a small board may just have nothing
        self.assertEqual(self.status(first_ok=(DAY - timedelta(days=3)).isoformat()), "too early")
        self.assertEqual(sourcehealth.status({}, DAY)[0], "not read yet")

    def test_only_text_is_suggested_and_nothing_is_changed(self):
        sources = [{"kind": "greenhouse", "board": "q"}]
        self.settings('[[source]]\nkind = "greenhouse"\nboard = "q"\n')
        for _ in range(3):
            discovery.run(self.ws, sources, [], DAY, everything=True,
                          fetch=lambda *a, **k: (_ for _ in ()).throw(boards.SourceError("down")))
        report = sourcehealth.report(self.ws, DAY)
        row = report["sources"][0]
        self.assertEqual((row["status"], row["consecutive_failures"]), ("unreachable", 3))
        self.assertIn("pausing", row["advice"])
        self.assertEqual(discovery.configuration(self.ws)[0], sources)  # still configured, untouched

    def test_a_404_is_not_found(self):
        self.settings('[[source]]\nkind = "greenhouse"\nboard = "q"\n')
        discovery.run(self.ws, [{"kind": "greenhouse", "board": "q"}], [], DAY, everything=True,
                      fetch=lambda *a, **k: (_ for _ in ()).throw(boards.SourceError("404", "gone")))
        self.assertEqual(sourcehealth.report(self.ws, DAY)["sources"][0]["status"], "not found")

    def test_a_search_writes_the_record_and_a_new_job_dates_it(self):
        self.settings('[[source]]\nkind = "greenhouse"\nboard = "q"\n')
        source = [{"kind": "greenhouse", "board": "q"}]
        discovery.run(self.ws, source, [], DAY, everything=True, fetch=lambda *a, **k: listing(1, 2))
        later = DAY + timedelta(days=40)
        discovery.run(self.ws, source, [], later, everything=True, fetch=lambda *a, **k: listing(1, 2))
        data, notice = sourcehealth.load(self.ws)
        row = data["sources"]["greenhouse:q"]
        self.assertEqual(notice, "")
        self.assertEqual((row["last_new_on"], row["last_ok"], row["listings"], row["added"]),
                         (DAY.isoformat(), later.isoformat(), 2, 0))
        self.assertEqual(sourcehealth.report(self.ws, later)["sources"][0]["status"], "quiet")
        self.assertEqual(len(row["recent"]), 2)

    def test_a_damaged_file_is_started_again_with_a_notice(self):
        self.settings('[[source]]\nkind = "greenhouse"\nboard = "q"\n')
        path = self.ws.root / sourcehealth.NAME
        path.write_text("{ this is not json", encoding="utf-8")
        report = sourcehealth.report(self.ws, DAY)
        self.assertIn("started again", report["notice"])
        self.assertEqual(report["sources"][0]["status"], "not read yet")
        discovery.run(self.ws, [{"kind": "greenhouse", "board": "q"}], [], DAY, everything=True,
                      fetch=lambda *a, **k: listing(1))
        again = sourcehealth.report(self.ws, DAY)
        self.assertIn("started again", again["notice"])  # still said for a week
        json.loads(path.read_text(encoding="utf-8"))  # and the file is good now
        path.write_text("[1, 2]", encoding="utf-8")
        self.assertIn("started again", sourcehealth.load(self.ws)[1])

    def test_productivity_counts_the_best_two_lists_by_source(self):
        items = [{"source": "greenhouse:q", "bucket": "best matches"}, {"source": "greenhouse:q", "bucket": "worth a look"},
                 {"source": "greenhouse:q", "bucket": "a stretch"}, {"source": "lever:x", "bucket": "set aside"},
                 {"source": "lever:y", "bucket": "best matches"}, {"source": "", "bucket": "best matches"}]
        self.assertEqual(sourcehealth.productivity(items), {"greenhouse:q": 2, "lever:y": 1})
        self.settings('[[source]]\nkind = "greenhouse"\nboard = "q"\n')
        discovery.run(self.ws, [{"kind": "greenhouse", "board": "q"}], [], DAY, everything=True,
                      fetch=lambda *a, **k: listing(1))
        sourcehealth.record_productivity(self.ws, items, DAY)
        self.assertEqual(sourcehealth.report(self.ws, DAY)["sources"][0]["matches"], 2)

    def test_the_command_and_the_window_route_say_the_same(self):
        self.settings('[[source]]\nkind = "greenhouse"\nboard = "q"\n')
        discovery.run(self.ws, [{"kind": "greenhouse", "board": "q"}], [], DAY, everything=True,
                      fetch=lambda *a, **k: listing(1))
        text = io.StringIO()
        with contextlib.redirect_stdout(text):
            code = cli.main(["--workspace", str(self.ws.root), "source-health", "--json"])
        shown = json.loads(text.getvalue())
        self.assertEqual(code, 0)
        self.assertEqual(shown["sources"][0]["source"], "greenhouse:q")
        route = server.GET["/api/sources/health"](self.ws, {})
        self.assertEqual(route["sources"][0]["source"], "greenhouse:q")
        plain = io.StringIO()
        with contextlib.redirect_stdout(plain):
            cli.main(["--workspace", str(self.ws.root), "source-health"])
        self.assertIn("greenhouse q", plain.getvalue())


class Timing(Base):
    def test_150_sources_with_latency_are_faster_with_four_workers(self):
        sources = employers(40)

        def fetch(kind, board, **_):
            time.sleep(0.1)  # large enough to outweigh the fixed cost of a run on a slow machine
            return listing(1)

        started = time.monotonic()
        self.settings("[budget]\nworkers = 1\njobs = 1000\n")
        self.run_(sources, fetch)
        serial = time.monotonic() - started
        self.settings("[budget]\nworkers = 4\njobs = 1000\n")
        started = time.monotonic()
        self.run_(sources, fetch, force=True, everything=True)
        parallel = time.monotonic() - started
        self.assertLess(parallel, serial)


if __name__ == "__main__":
    unittest.main()
