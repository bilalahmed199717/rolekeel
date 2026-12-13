"""What docs/SOURCES.md says Rolekeel does for its sources' conditions. No network."""
import json
import time
import unittest
from datetime import date
from unittest import mock

import helpers
from rolekeel import boards, discovery, employers


class Robots(unittest.TestCase):
    RULES = ("User-agent: *\nAllow: /\nDisallow: /feed$\nDisallow: /*?page=\n\n"
             "User-agent: otherbot\nDisallow: /\n")

    def allowed(self, path):
        return boards.robots_allow("https://example.com" + path, fetch=lambda url, timeout: self.RULES.encode())

    def test_wildcards_ends_and_the_longest_rule(self):
        self.assertEqual([self.allowed(p) for p in ("/feed", "/feed.xml", "/a?page=2", "/a?q=2")],
                         [False, True, False, True])


class Limits(unittest.TestCase):
    def test_requests_to_one_host_are_spaced(self):
        now, waited = [100.0], []

        def sleep(seconds):  # the clock moves only when somebody sleeps
            waited.append(seconds)
            now[0] += seconds

        with mock.patch.object(boards, "_asked", {}), mock.patch.object(boards.time, "monotonic", lambda: now[0]), \
                mock.patch.object(boards.time, "sleep", sleep):
            for url in ("https://a.example/1", "https://b.example/1", "https://a.example/2", "https://a.example/3"):
                boards._wait_turn(url)
        self.assertEqual(waited, [1.0, 1.0])  # the other host is not held up; each pause follows the last request


class JobicyOnceAnHour(helpers.WorkspaceCase):
    def test_a_second_reading_waits(self):
        asked = []

        def fetch(kind, board, company="", **_):
            asked.append(board)
            return boards.parse(kind, board, {"jobs": []})

        state, source = discovery.load(self.ws), {"kind": "jobicy", "board": "data"}
        read = lambda: discovery.run_source(self.ws, source, [], state, {}, date.today(), fetch=fetch)
        read()
        self.assertIn("at most once an hour", read()["why"])
        self.assertEqual(len(asked), 1)
        state["sources"]["jobicy:data"]["read_at"] = time.time() - 3601
        read()
        self.assertEqual(len(asked), 2)


class NeverSuggested(helpers.WorkspaceCase):
    def test_unclear_kinds_are_a_website_link_not_a_source(self):
        job = {"company": "Brightmoor", "title": "Analyst", "url": "https://boards.greenhouse.io/brightmoor/jobs/1"}
        source = {"kind": "jobtech", "board": "data"}
        (self.ws.root / "sources.toml").write_text('[[source]]\nkind = "jobtech"\nboard = "data"\n', encoding="utf-8")
        state = discovery.load(self.ws)
        state.setdefault("employers", {})[discovery.source_key(source)] = {
            "seen_on": "2026-03-10", "employers": employers.tally(self.ws, [job], source, [], set())}
        (self.ws.root / "discovery.json").write_text(json.dumps(state), encoding="utf-8")
        (found,) = employers.suggest(self.ws)
        self.assertEqual((found["careers"], found["website"]), (None, job["url"]))


if __name__ == "__main__":
    unittest.main()
