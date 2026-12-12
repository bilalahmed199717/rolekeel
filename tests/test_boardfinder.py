"""Finding an employer's own public job list by name: slugs, pacing, budget, refusals, and adding to sources.toml.

Everything is fictional and nothing touches the network: the fetch function is replaced, and urlopen fails the test."""
import contextlib
import io
import json
import tomllib
import unittest
from unittest import mock

import helpers
from rolekeel import boardfinder, boards, cli, discovery, server, service, storage
from rolekeel.schema import WorkspaceError


def greenhouse(*titles, company="Acme Robotics"):
    return json.dumps({"jobs": [{"id": i, "title": t, "content": "<p>Reports.</p>", "company_name": company,
                                 "absolute_url": f"https://example.invalid/{i}", "location": {"name": "Berlin"}}
                                for i, t in enumerate(titles, 1)]}).encode()


GONE = boards.SourceError("The source answered 404.", "gone")


def refused(code):
    return boards.SourceError(f"The source answered {code}.", "refused")


class Net:
    """A fake network: routes are (text in the address) -> bytes, or an exception to raise. Records every request."""

    def __init__(self, routes=None, default=GONE):
        self.routes, self.default, self.log = routes or {}, default, []
        self.now = 0.0
        self.sleeps = []

    # the clock and sleep given to the finder: sleeping moves the clock
    def clock(self):
        return self.now

    def sleep(self, seconds):
        self.sleeps.append(seconds)
        self.now += seconds

    def get(self, url, timeout=30):
        self.log.append((self.now, url))
        self.now += 0.2  # a request takes a little time
        for part, answer in self.routes.items():
            if part in url:
                if isinstance(answer, Exception):
                    raise answer
                return answer
        if isinstance(self.default, Exception):
            raise self.default
        return self.default

    def urls(self):
        return [u for _, u in self.log]


class NoNetwork(unittest.TestCase):
    def setUp(self):
        guard = mock.patch("urllib.request.urlopen", side_effect=AssertionError("a test reached the network"))
        guard.start()
        self.addCleanup(guard.stop)


class Variants(NoNetwork):
    def test_legal_forms_and_punctuation_go_and_the_slugs_are_few(self):
        self.assertEqual(boardfinder.variants("Acme Robotics GmbH"), ["acmerobotics", "acme-robotics", "acme"])
        self.assertEqual(boardfinder.variants("Foo B.V."), ["foo"])
        self.assertEqual(boardfinder.variants("IBM Inc."), ["ibm"])
        self.assertEqual(boardfinder.variants("Nordlicht Energy S.A."), ["nordlichtenergy", "nordlicht-energy", "nordlicht"])

    def test_accents_are_folded(self):
        self.assertEqual(boardfinder.variants("Café Zoë Ltd"), ["cafezoe", "cafe-zoe", "cafe"])
        self.assertEqual(boardfinder.variants("Müller Söhne AG")[0], "muellersoehne")

    def test_a_generic_or_short_first_word_is_not_tried_alone(self):
        self.assertEqual(boardfinder.variants("Global Systems LLC"), ["globalsystems", "global-systems"])
        self.assertEqual(boardfinder.variants("Zed Labs SE"), ["zedlabs", "zed-labs"])

    def test_too_short_or_empty_gives_nothing(self):
        for name in ("", "  ", "GmbH", "AG", "ab", "!!", "日本"):
            self.assertEqual(boardfinder.variants(name), [], name)
        for name in ("Acme Robotics Aerospace Holdings Group plc", "A B C D E F"):
            self.assertLessEqual(len(boardfinder.variants(name)), 3)

    def test_every_slug_is_a_valid_board_name(self):
        for name in ("Acme Robotics GmbH", "Müller & Söhne", "O'Neil (Germany) Ltd", "x.y Corp"):
            for slug in boardfinder.variants(name):
                self.assertTrue(boardfinder.clean_entry("greenhouse", slug)[2] == "", slug)
                self.assertGreaterEqual(len(slug), 3)


class Finding(NoNetwork):
    def find(self, net, names, **options):
        options.setdefault("clock", net.clock)
        options.setdefault("sleep", net.sleep)
        return boardfinder.find(names, get=net.get, **options)

    def test_found_empty_and_not_found_are_told_apart(self):
        net = Net({"boards-api.greenhouse.io/v1/boards/acmerobotics/": greenhouse("Data Analyst", "Cook", "Driver", "Nurse"),
                   "api.ashbyhq.com/posting-api/job-board/acmerobotics": json.dumps({"jobs": []}).encode(),
                   "acmerobotics.jobs.personio.de/robots.txt": b"User-agent: *\nAllow: /\n",
                   "acmerobotics.jobs.personio.de/xml": b"<workzag-jobs></workzag-jobs>"})
        result = self.find(net, ["Acme Robotics GmbH"], providers=["greenhouse", "lever", "ashby", "personio"], pause=0)
        (employer,) = result["employers"]
        found = {f["provider"]: f for f in employer["found"]}
        self.assertEqual(set(found), {"greenhouse", "ashby", "personio"})
        self.assertEqual((found["greenhouse"]["open"], found["greenhouse"]["board"]), (4, "acmerobotics"))
        self.assertEqual(found["greenhouse"]["titles"], ["Data Analyst", "Cook", "Driver"])
        self.assertEqual(found["greenhouse"]["company"], "Acme Robotics")
        self.assertEqual(found["ashby"]["open"], 0)  # found, no open jobs
        self.assertEqual(found["personio"]["open"], 0)
        lever = [t for t in employer["tried"] if t["provider"] == "lever" and t["board"] == "acmerobotics"][0]
        self.assertEqual(lever["result"], "not-found")
        self.assertEqual(result["stopped"], "")

    def test_a_provider_is_not_asked_again_for_an_employer_once_it_answered(self):
        net = Net({"/boards/acmerobotics/": greenhouse("Analyst")})
        result = self.find(net, ["Acme Robotics"], providers=["greenhouse"], pause=0)
        self.assertEqual(len(net.log), 1)
        self.assertEqual(result["requests"], 1)

    def test_not_found_and_errors_are_reported_per_employer_and_plainly(self):
        net = Net(default=boards.SourceError("Could not read the source: the site took too long to answer.", "unreachable"))
        net.routes["lever.co/v0/postings/zedlabs"] = b"not json at all"
        result = self.find(net, ["Zed Labs"], providers=["lever", "ashby"], pause=0)
        rows = {(t["provider"], t["board"]): t for t in result["employers"][0]["tried"]}
        self.assertEqual(rows[("lever", "zedlabs")]["result"], "not-read")
        self.assertEqual(rows[("ashby", "zedlabs")]["result"], "error")
        self.assertEqual(result["employers"][0]["found"], [])

    def test_requests_are_serial_and_at_least_the_pause_apart(self):
        net = Net()
        self.find(net, ["Acme Robotics", "Zed Labs"], providers=["greenhouse", "lever", "lever-eu", "ashby"], pause=1.0)
        self.assertGreater(len(net.log), 8)
        times = [t for t, _ in net.log]
        for before, after in zip(times, times[1:]):
            self.assertGreaterEqual(after - before - 0.2, 1.0 - 1e-9)  # 0.2 s was the request itself
        self.assertTrue(net.sleeps)

    def test_the_default_pause_is_at_least_a_second(self):
        self.assertGreaterEqual(boardfinder.PAUSE, 1.0)
        net = Net()
        result = self.find(net, ["Acme Robotics"], providers=["greenhouse"])
        self.assertEqual(result["pause"], boardfinder.PAUSE)

    def test_the_budget_stops_the_run_and_says_so(self):
        net = Net()
        result = self.find(net, ["Acme Robotics", "Zed Labs", "Nordlicht Energy"], budget=4, pause=0)
        self.assertEqual((len(net.log), result["requests"], result["stopped"]), (4, 4, "budget"))
        self.assertIn("budget", boardfinder.stopped_text(result))
        self.assertTrue(result["employers"][-1]["unchecked"])
        self.assertEqual(result["budget"], 4)

    def test_the_budget_counts_the_robots_request_of_personio(self):
        net = Net({"jobs.personio.de/robots.txt": b"User-agent: *\nAllow: /\n"})
        result = self.find(net, ["Acme Robotics"], providers=["personio"], budget=2, pause=0)
        self.assertEqual(result["requests"], 2)
        self.assertEqual(result["stopped"], "budget")

    def test_a_budget_outside_the_limits_is_refused(self):
        for bad in (0, -1, boardfinder.MOST_BUDGET + 1, True, "5"):
            with self.assertRaises(WorkspaceError):
                self.find(Net(), ["Acme"], budget=bad)

    def test_429_stops_that_provider_at_once(self):
        net = Net({"boards-api.greenhouse.io": refused(429)})
        result = self.find(net, ["Acme Robotics", "Zed Labs"], providers=["greenhouse", "lever"], pause=0)
        greenhouse_calls = [u for u in net.urls() if "greenhouse" in u]
        self.assertEqual(len(greenhouse_calls), 1)  # asked once, never again in the run
        self.assertEqual(result["refused"], {"greenhouse": 429})
        self.assertTrue(any("429" in line for line in boardfinder.refused_text(result)))
        self.assertTrue([u for u in net.urls() if "lever" in u])  # another provider goes on

    def test_403_stops_too_and_all_refused_ends_the_run(self):
        net = Net(default=refused(403))
        result = self.find(net, ["Acme Robotics", "Zed Labs"], providers=["greenhouse", "ashby"], pause=0)
        self.assertEqual(len(net.log), 2)
        self.assertEqual(result["stopped"], "refused")
        self.assertTrue(result["employers"][1]["unchecked"])

    def test_a_403_on_a_robots_file_is_not_taken_as_permission(self):
        net = Net({"jobs.personio.de/robots.txt": refused(403)})
        result = self.find(net, ["Acme Robotics"], providers=["personio"], pause=0)
        self.assertEqual(result["refused"], {"personio": 403})
        self.assertEqual(len(net.log), 1)

    def test_robots_txt_is_followed_for_personio(self):
        net = Net({"acmerobotics.jobs.personio.de/robots.txt": b"User-agent: *\nDisallow: /\n"})
        result = self.find(net, ["Acme Robotics"], providers=["personio"], pause=0)
        self.assertEqual(result["employers"][0]["tried"][0]["result"], "not-read")
        self.assertFalse([u for u in net.urls() if "/xml" in u and "acmerobotics" in u])

    def test_two_failed_connections_in_a_row_end_the_run(self):
        net = Net(default=boards.SourceError(
            "Could not read the source: no internet connection, or the address does not exist. Check your internet "
            "connection, then try again later.", "unreachable"))
        result = self.find(net, ["Acme Robotics", "Zed Labs"], providers=["greenhouse"], pause=0)
        self.assertEqual(result["stopped"], "no connection")
        self.assertEqual(len(net.log), 2)

    def test_lanes_count_the_titles_that_match(self):
        net = Net({"/boards/acmerobotics/": greenhouse("Cook", "Data Analyst", "Senior Data Analyst", "Driver")})
        lanes = [{"name": "data", "titles": ["data analyst"], "exclude_titles": ["senior"]}]
        result = self.find(net, ["Acme Robotics"], providers=["greenhouse"], pause=0, lanes=lanes)
        item = result["employers"][0]["found"][0]
        self.assertEqual((item["open"], item["matching"]), (4, 1))
        self.assertEqual(item["titles"][0], "Data Analyst")  # matching titles first
        again = self.find(Net({"/boards/acmerobotics/": greenhouse("Cook")}), ["Acme Robotics"], providers=["greenhouse"], pause=0)
        self.assertIsNone(again["employers"][0]["found"][0]["matching"])

    def test_the_default_reader_is_the_existing_one(self):
        with mock.patch.object(boards, "download", side_effect=GONE) as download:
            boardfinder.find(["Acme Robotics"], providers=["greenhouse"], pause=0)
        self.assertTrue(download.called)


class Writing(helpers.WorkspaceCase, NoNetwork):
    DEMO = False

    def setUp(self):
        super().setUp()
        NoNetwork.setUp(self)

    def sources(self):
        return self.ws.root / "sources.toml"

    def test_appending_keeps_the_text_and_is_idempotent(self):
        original = '# my sources\n[[lane]]\nname = "data"\ntitles = ["analyst"]\n\n[[source]]\nkind = "greenhouse"\nboard = "old-one"  # keep\n'
        self.sources().write_text(original, encoding="utf-8")
        first = boardfinder.append_sources(self.ws, [("lever", "acme", "Acme, found by name"), ("greenhouse", "OLD-ONE")])
        self.assertEqual(first["added"], [("lever", "acme")])
        self.assertEqual(first["skipped"][0][:2], ("greenhouse", "OLD-ONE"))
        text = self.sources().read_text(encoding="utf-8")
        self.assertTrue(text.startswith(original))
        self.assertIn('[[source]]\nkind = "lever"\nboard = "acme"', text)
        self.assertIn("# Acme, found by name", text)
        again = boardfinder.append_sources(self.ws, [("lever", "acme")])
        self.assertEqual((again["added"], len(again["skipped"])), ([], 1))
        self.assertEqual(self.sources().read_text(encoding="utf-8"), text)
        sources, lanes = discovery.configuration(self.ws)
        self.assertEqual([(s["kind"], s["board"]) for s in sources], [("greenhouse", "old-one"), ("lever", "acme")])

    def test_it_creates_the_file_and_keeps_a_copy_of_the_old_one(self):
        self.assertFalse(self.sources().exists())
        boardfinder.append_sources(self.ws, [("ashby", "zed-labs")])
        self.assertEqual(tomllib.loads(self.sources().read_text(encoding="utf-8"))["source"], [{"kind": "ashby", "board": "zed-labs"}])
        boardfinder.append_sources(self.ws, [("personio", "Nordlicht")])
        self.assertTrue(self.sources().with_name("sources.toml.bak").is_file())
        self.assertIn('board = "nordlicht"', self.sources().read_text(encoding="utf-8"))

    def test_a_file_with_only_a_filter_is_kept_and_extended(self):
        self.sources().write_text('[target]\ntitles = ["nurse"]', encoding="utf-8")
        boardfinder.append_sources(self.ws, [("lever-eu", "acme")])
        data = tomllib.loads(self.sources().read_text(encoding="utf-8"))
        self.assertEqual(data["target"], {"titles": ["nurse"]})
        self.assertEqual(data["source"][0]["kind"], "lever-eu")

    def test_only_the_five_kinds_and_valid_names_are_added(self):
        done = boardfinder.append_sources(self.ws, [("workable", "acme"), ("rss", "https://x.invalid/feed"),
                                                    ("greenhouse", "bad name!"), ("personio", "a.b"), ("nonsense", "x"),
                                                    ("greenhouse", "ok-1")])
        self.assertEqual(done["added"], [("greenhouse", "ok-1")])
        self.assertEqual(len(done["invalid"]), 5)
        self.assertTrue(all(reason for _, _, reason in done["invalid"]))
        self.assertNotIn("workable", self.sources().read_text(encoding="utf-8"))

    def test_a_broken_sources_file_is_not_touched(self):
        self.sources().write_text("[[source\nkind =", encoding="utf-8")
        with self.assertRaises(WorkspaceError):
            boardfinder.append_sources(self.ws, [("lever", "acme")])
        self.assertEqual(self.sources().read_text(encoding="utf-8"), "[[source\nkind =")

    def test_the_comment_cannot_break_out_of_its_line(self):
        boardfinder.append_sources(self.ws, [("lever", "acme", 'Evil\n[[source]]\nkind = "x"')])
        self.assertEqual(len(tomllib.loads(self.sources().read_text(encoding="utf-8"))["source"]), 1)


class Lists(NoNetwork):
    def test_every_plain_format(self):
        text = "\n".join([
            "# my list", "greenhouse acme-corp", "lever:zed-labs", "ashby,nordlicht", "personio\tFoo-Bar", "lever-eu; eu-one",
            "- greenhouse: yaml-one", "https://jobs.lever.co/from-address"])
        found, bad = boardfinder.parse_list(text)
        self.assertEqual(bad, [])
        self.assertEqual(found, [("greenhouse", "acme-corp"), ("lever", "zed-labs"), ("ashby", "nordlicht"),
                                 ("personio", "foo-bar"), ("lever-eu", "eu-one"), ("greenhouse", "yaml-one"),
                                 ("lever", "from-address")])

    def test_csv_with_a_header(self):
        found, bad = boardfinder.parse_list("kind,board\ngreenhouse,one\nlever,two\n")
        self.assertEqual((found, bad), ([("greenhouse", "one"), ("lever", "two")], []))

    def test_simple_yaml_with_ats_and_board_keys(self):
        text = "- ats: greenhouse\n  board: one\n- ats: lever\n  slug: two\n\nats: ashby\nboard: three\n- kind: personio\n  token: \"four\"\n"
        found, bad = boardfinder.parse_list(text)
        self.assertEqual(bad, [])
        self.assertEqual(found, [("greenhouse", "one"), ("lever", "two"), ("ashby", "three"), ("personio", "four")])

    def test_invalid_lines_are_reported_with_a_reason(self):
        found, bad = boardfinder.parse_list("greenhouse ok\nworkable acme\njustoneword\nlever bad/name\n- ats: ashby\n")
        self.assertEqual(found, [("greenhouse", "ok")])
        reasons = {n: why for n, _, why in bad}
        self.assertEqual(sorted(reasons), [2, 3, 4, 5])
        self.assertIn("workable", reasons[2])
        self.assertIn("kind and a board", reasons[5])


class Commands(helpers.WorkspaceCase, NoNetwork):
    DEMO = False

    def setUp(self):
        super().setUp()
        NoNetwork.setUp(self)

    def run_cli(self, *argv):
        buffer = io.StringIO()
        with contextlib.redirect_stdout(buffer):
            code = cli.main([*argv, "--workspace", str(self.ws.root)])
        return code, buffer.getvalue()

    def history(self, *companies):
        records = [{"id": f"h{i}", "company": c, "title": "Analyst", "status": "applied", "history": []}
                   for i, c in enumerate(companies)]
        storage.write_json(self.ws.tracker_path, records)

    def test_add_boards_reports_counts_and_reasons(self):
        listing = self.tmp / "boards.txt"
        listing.write_text("greenhouse one\ngreenhouse one\nworkable two\nlever three\nbroken\n", encoding="utf-8")
        code, text = self.run_cli("add-boards", str(listing))
        self.assertEqual(code, 0)
        self.assertIn("2 added, 1 skipped, 2 invalid.", text)
        self.assertIn("workable", text)
        data = tomllib.loads((self.ws.root / "sources.toml").read_text(encoding="utf-8"))
        self.assertEqual([(s["kind"], s["board"]) for s in data["source"]], [("greenhouse", "one"), ("lever", "three")])

    def test_find_boards_prints_blocks_and_changes_nothing_without_add(self):
        net = Net({"boards-api.greenhouse.io/v1/boards/acmerobotics/": greenhouse("Analyst", "Cook")})
        with mock.patch.object(boards, "download", net.get), mock.patch.object(boardfinder, "PAUSE", 0):
            code, text = self.run_cli("find-boards", "Acme Robotics GmbH", "--budget", "6")
        self.assertEqual(code, 0)
        self.assertIn("FOUND greenhouse board 'acmerobotics'", text)
        self.assertIn('[[source]]\nkind = "greenhouse"\nboard = "acmerobotics"', text)
        self.assertIn("2 open job(s)", text)
        self.assertFalse((self.ws.root / "sources.toml").exists())
        self.assertLessEqual(len(net.log), 6)

    def test_find_boards_with_add_appends_once(self):
        net = Net({"boards-api.greenhouse.io/v1/boards/acmerobotics/": greenhouse("Analyst")})
        with mock.patch.object(boards, "download", net.get), mock.patch.object(boardfinder, "PAUSE", 0):
            _, text = self.run_cli("find-boards", "Acme Robotics GmbH", "--add")
            self.assertIn("Added to sources.toml:", text)
            _, again = self.run_cli("find-boards", "Acme Robotics GmbH", "--add")
        self.assertIn("already one of your sources", again)
        self.assertIn("Nothing to add.", again)
        data = tomllib.loads((self.ws.root / "sources.toml").read_text(encoding="utf-8"))
        self.assertEqual(data["source"], [{"kind": "greenhouse", "board": "acmerobotics"}])

    def test_a_board_without_open_jobs_is_shown_but_not_added(self):
        net = Net({"/boards/acmerobotics/": greenhouse()})
        with mock.patch.object(boards, "download", net.get), mock.patch.object(boardfinder, "PAUSE", 0):
            _, text = self.run_cli("find-boards", "Acme Robotics", "--add")
        self.assertIn("found, no open jobs", text)
        self.assertFalse((self.ws.root / "sources.toml").exists())

    def test_names_are_needed(self):
        code = cli.main(["find-boards", "--workspace", str(self.ws.root)])
        self.assertEqual(code, 2)

    def test_from_history_skips_employers_that_already_have_a_source(self):
        self.history("Acme Corp GmbH", "Zed Labs Ltd", "Zed Labs", "Nordlicht Energy S.A.")
        (self.ws.root / "sources.toml").write_text(
            '[[source]]\nkind = "greenhouse"\nboard = "acme-corp"\n\n[[source]]\nkind = "lever"\nboard = "x"\ncompany = "Nordlicht Energy"\n',
            encoding="utf-8")
        names, skipped = boardfinder.history_employers(self.ws)
        self.assertEqual(names, ["Zed Labs Ltd"])
        self.assertEqual(sorted(skipped), ["Acme Corp GmbH", "Nordlicht Energy S.A."])

    def test_from_history_on_the_command_line(self):
        self.history("Acme Corp GmbH", "Zed Labs Ltd")
        (self.ws.root / "sources.toml").write_text('[[source]]\nkind = "greenhouse"\nboard = "acme-corp"\n', encoding="utf-8")
        net = Net({"/boards/zedlabs/": greenhouse("Analyst")})
        with mock.patch.object(boards, "download", net.get), mock.patch.object(boardfinder, "PAUSE", 0):
            _, text = self.run_cli("find-boards", "--from-history")
        self.assertIn("Left out, they already have a source: Acme Corp GmbH", text)
        self.assertFalse([u for u in net.urls() if "acme" in u])
        self.assertIn("Zed Labs Ltd", text)


class ServiceAndWindow(helpers.WorkspaceCase, NoNetwork):
    DEMO = False

    def setUp(self):
        super().setUp()
        NoNetwork.setUp(self)

    def test_the_service_reads_the_lanes_and_marks_what_is_already_a_source(self):
        (self.ws.root / "sources.toml").write_text(
            '[[lane]]\nname = "data"\ntitles = ["analyst"]\n\n[[source]]\nkind = "greenhouse"\nboard = "acmerobotics"\n', encoding="utf-8")
        net = Net({"/boards/acmerobotics/": greenhouse("Analyst", "Cook"), "api.lever.co/v0/postings/acmerobotics": b"[]"})
        result = service.find_boards(self.ws, "Acme Robotics GmbH\n\n  acme robotics  \n", 10, get=net.get, pause=0,
                                     providers=["greenhouse", "lever"])
        self.assertEqual(len(result["employers"]), 1)  # the same name twice is one
        found = {f["provider"]: f for f in result["employers"][0]["found"]}
        self.assertEqual((found["greenhouse"]["matching"], found["greenhouse"]["already"]), (1, True))
        self.assertFalse(found["lever"]["already"])
        self.assertIn('kind = "lever"', found["lever"]["block"])
        self.assertIn("Rolekeel asks at most 10 times, 0 seconds apart", result["asks"])
        self.assertIn("does not say that other programs may read it", result["notice"])
        self.assertEqual([(k, b) for k, b, _ in boardfinder.addable(result)], [])  # no open jobs on lever

    def test_nothing_is_written_by_a_search(self):
        net = Net({"/boards/acmerobotics/": greenhouse("Analyst")})
        service.find_boards(self.ws, ["Acme Robotics"], None, get=net.get, pause=0)
        self.assertFalse((self.ws.root / "sources.toml").exists())

    def test_too_many_names_and_an_empty_list_are_refused(self):
        with self.assertRaises(WorkspaceError):
            service.find_boards(self.ws, [f"Employer {n}" for n in range(boardfinder.MOST_NAMES + 1)], None, get=Net().get)
        with self.assertRaises(WorkspaceError):
            service.find_boards(self.ws, " \n ", None, get=Net().get)

    def test_only_one_search_runs_at_a_time(self):
        with service._FINDING:
            with self.assertRaisesRegex(WorkspaceError, "already running"):
                service.find_boards(self.ws, ["Acme Robotics"], None, get=Net().get)

    def test_add_through_the_service(self):
        done = service.add_boards(self.ws, [{"kind": "lever", "board": "acme"}, {"kind": "recruitee", "board": "x"}])
        self.assertEqual(done["added"], [("lever", "acme")])
        self.assertEqual(len(done["invalid"]), 1)

    def test_the_route_exists_and_the_window_offers_the_section(self):
        self.assertIn("/api/boards/find", server.POST)
        script = (helpers.REPO / "src" / "rolekeel" / "webui" / "app.js").read_text(encoding="utf-8")
        self.assertIn("Find an employer's own job page", script)
        self.assertIn("/api/boards/find", script)

    def test_the_sources_form_carries_the_wording_for_the_window(self):
        from rolekeel import forms
        finder = forms.sources(self.ws)["finder"]
        self.assertIn("Rolekeel asks at most 40 times, one second apart, only when you press the button.", finder["asks"])
        self.assertTrue(finder["notice"])
