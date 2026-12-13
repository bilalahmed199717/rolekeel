# Rolekeel - Copyright (c) 2026 Bilal Ahmed Khanzada. Licence: Rolekeel Community Licence 0.4 (provisional, not legally reviewed), not MIT. See LICENSING.md.
# SPDX-License-Identifier: LicenseRef-Rolekeel-Community-0.4
"""One rule for every request: what may be asked, redirects included, and one paced request at a time per site."""
import email.message
import io
import subprocess
import sys
import threading
import time
import types
import unittest
import urllib.error
import urllib.request
import urllib.response
from datetime import date
from unittest import mock

import helpers  # noqa: F401  (the sandbox)
from rolekeel import access, boards, discovery, employers, forms, postings
from rolekeel.schema import WorkspaceError

RESTRICTED = ("https://www.linkedin.com/jobs/view/1", "https://de.indeed.com/viewjob?jk=1", "https://lnkd.in/abc",
              "https://www.stepstone.de/stellenangebote--x.html", "https://WWW.LINKEDIN.COM./jobs/view/1")


class Net:
    """Stands in for the network: answers by address, records every address asked."""

    def __init__(self, answers):
        self.answers, self.asked = answers, []

    def __call__(self, url, timeout=30):
        self.asked.append(url)
        if url.endswith("/robots.txt"):
            return self.answers.get(url, b"User-agent: *\nAllow: /\n")
        answer = self.answers[url]
        if isinstance(answer, Exception):
            raise answer
        return answer


class RestrictedSites(unittest.TestCase):
    def test_nothing_is_requested_robots_txt_included(self):
        net = Net({})
        for url in RESTRICTED:
            for way in (lambda: postings.fetch_page(url, net), lambda: postings.read("", url, get=net),
                        lambda: employers.detect_in_page(url, net), lambda: boards.fetch("rss", url, get=net)):
                with self.assertRaisesRegex(WorkspaceError, "does not allow automated reading"):
                    way()
        for feed in ("https://www.indeed.com/rss", "https://www.linkedin.com/jobs/feed"):  # not stored as a source
            with self.assertRaisesRegex(WorkspaceError, "does not allow automated reading"):
                forms.detect_source(feed)
        self.assertEqual(net.asked, [])

    def test_the_downloader_itself_refuses_them(self):
        with mock.patch("urllib.request.urlopen") as opened:
            with self.assertRaises(boards.Restricted):
                boards.download(RESTRICTED[0])
        opened.assert_not_called()

    def test_the_sources_rolekeel_reads_are_not_on_the_list(self):
        for address in boards._URLS.values():
            self.assertEqual(access.refusal(address.format("acme")), "", address)


DISGUISED = ("https://link%65din.com/x", "https://www.%69ndeed.com/x", "https://\uff4cinkedin.com/x",
             "https://www.linkedin\u3002com/x", "https://linkedin.com\\@example.org/x", "https://:@linkedin.com/x",
             "https://linkedin.com:443/x", "https://indeed.com%2e/x", "https://acme.indeedjobs.com/x")
NEAR_HOME = ("https://127.1/x", "https://0x7f.0.0.1/x", "https://017700000001/x", "https://2130706433/x",
             "https://192.168.1.1/x", "https://[::1]/x", "https://localhost./x", "https://printer\u3002local/x",
             "https://127\uff0e0\uff0e0\uff0e1/x", "https://127.0.0.1%2e/x")


class Disguises(unittest.TestCase):
    def test_no_spelling_of_a_refused_or_local_address_gets_through(self):
        net = Net({})
        for url in DISGUISED + NEAR_HOME:
            self.assertTrue(access.refusal(url), ascii(url))
            with self.assertRaises(WorkspaceError):
                postings.fetch_page(url, net)
            with mock.patch("urllib.request.urlopen") as opened:
                with self.assertRaises(WorkspaceError):
                    boards.download(url) if url in DISGUISED else postings.fetch_page(url)
            opened.assert_not_called()
        self.assertEqual(net.asked, [])

    def test_ordinary_addresses_with_other_letters_still_work(self):
        for url in ("https://jobs.m\u00fcnchen.example/x", "https://xn--mnchen-3ya.example/x",
                    "https://Jobs.Example.COM./x", "https://93.184.215.14/x"):
            self.assertEqual(access.refusal(url), "", ascii(url))


class Redirects(unittest.TestCase):
    START = "https://jobs.example.com/a"

    def test_a_redirect_to_a_refused_address_is_never_asked(self):
        for target in (RESTRICTED[0], "http://jobs.example.org/a", "https://127.0.0.1/a", "https://printer.local/a"):
            net = Net({self.START: boards.Moved(target)})
            with self.assertRaises(WorkspaceError):
                postings.fetch_page(self.START, net)
            self.assertEqual(net.asked, ["https://jobs.example.com/robots.txt", self.START], target)

    def test_the_robots_file_of_the_new_address_is_followed(self):
        other = "https://careers.example.org/b"
        net = Net({self.START: boards.Moved(other),
                   "https://careers.example.org/robots.txt": b"User-agent: *\nDisallow: /\n"})
        with self.assertRaisesRegex(WorkspaceError, "robots.txt"):
            postings.fetch_page(self.START, net)
        self.assertNotIn(other, net.asked)

    def test_a_permitted_redirect_is_followed_and_an_endless_one_is_not(self):
        other = "https://careers.example.org/b"
        net = Net({self.START: boards.Moved(other), other: b"the page"})
        self.assertEqual(postings.fetch_page(self.START, net), "the page")
        with self.assertRaisesRegex(WorkspaceError, "too many times"):
            postings.fetch_page(self.START, Net({self.START: boards.Moved(self.START)}))

    def test_a_robots_file_that_redirects_to_a_refused_site_gives_no_permission(self):
        def get(url, timeout=30):
            raise boards.Restricted("refused")
        self.assertFalse(boards.robots_allow(self.START, fetch=get))

    def test_the_downloader_turns_a_redirect_of_a_named_address_into_a_new_question(self):
        headers = email.message.Message()
        headers["Location"] = "/elsewhere"

        def urlopen(request, timeout=None):
            raise urllib.error.HTTPError(request.full_url, 302, "Found", headers, None)

        with mock.patch("urllib.request.urlopen", urlopen), mock.patch.object(boards, "_wait_turn", lambda url: None), \
                mock.patch.object(boards._reading, "named", True, create=True):
            with self.assertRaises(boards.Moved) as moved:
                boards.download(self.START)
        self.assertEqual(moved.exception.url, "https://jobs.example.com/elsewhere")

    def test_the_redirect_handler_of_every_download_checks_each_hop(self):
        opener = urllib.request._opener
        handler = next(h for h in opener.handlers if isinstance(h, boards._CheckedRedirects))
        request = urllib.request.Request("https://api.lever.co/v0/postings/x")

        def hop(url):
            return handler.redirect_request(request, None, 302, "Found", email.message.Message(), url)

        with mock.patch.object(boards, "_wait_turn", lambda url: None):
            for target in (RESTRICTED[1], "http://api.lever.co/x", "https://10.0.0.1/x"):
                with self.assertRaises(boards.Restricted):
                    hop(target)
            self.assertEqual(hop("https://api.eu.lever.co/v0/postings/x").full_url,
                             "https://api.eu.lever.co/v0/postings/x")
            with mock.patch.object(boards._reading, "named", True, create=True):
                self.assertIsNone(hop("https://api.eu.lever.co/v0/postings/x"))


class ThroughUrllib(unittest.TestCase):
    """Python's own redirect handling with our handler in it; only the connection itself is replaced."""

    START = "https://jobs.example.com/a"

    def open_with(self, answers):
        asked = []

        class Fake(urllib.request.HTTPSHandler):
            def https_open(self, request):
                url = request.full_url
                asked.append(url)
                code, headers, body = answers[url]
                message = email.message.Message()
                for key, value in headers.items():
                    message[key] = value
                response = urllib.response.addinfourl(io.BytesIO(body), message, url, code)
                response.msg = "OK" if code == 200 else "Found"
                return response

        opener = urllib.request.build_opener(Fake(), boards._CheckedRedirects())
        patches = (mock.patch("urllib.request.urlopen", opener.open),
                   mock.patch.object(boards, "_wait_turn", lambda url: None))
        for patch in patches:
            patch.start()
            self.addCleanup(patch.stop)
        return asked

    def test_a_source_follows_a_permitted_redirect_and_not_a_refused_one(self):
        other = "https://jobs.example.org/b"
        asked = self.open_with({self.START: (302, {"Location": other}, b""), other: (200, {}, b"list")})
        self.assertEqual(boards.download(self.START), b"list")
        self.assertEqual(asked, [self.START, other])
        asked = self.open_with({self.START: (301, {"Location": RESTRICTED[0]}, b"")})
        with self.assertRaises(boards.Restricted):
            boards.download(self.START)
        self.assertEqual(asked, [self.START])

    def test_a_named_address_is_judged_again_before_the_next_one_is_asked(self):
        robots = "https://jobs.example.com/robots.txt"
        other, closed = "https://careers.example.org/b", "https://careers.example.org/robots.txt"
        asked = self.open_with({robots: (200, {}, b""), self.START: (302, {"Location": other}, b""),
                                closed: (200, {}, b"User-agent: *\nDisallow: /\n")})
        with self.assertRaisesRegex(WorkspaceError, "robots.txt"):
            postings.fetch_page(self.START)
        self.assertEqual(asked, [robots, self.START, closed])


class SavedSource(helpers.WorkspaceCase):
    def test_a_saved_feed_on_a_refused_site_says_to_remove_it_and_asks_nothing(self):
        source = {"kind": "rss", "board": "https://www.indeed.com/rss"}
        with mock.patch("urllib.request.urlopen") as opened:
            summaries = discovery.run(self.ws, [source], [], today=date.today())
        opened.assert_not_called()
        self.assertIn("Remove this source", summaries[0]["error"])


ASK = """
import sys, time
sys.path.insert(0, sys.argv[1])
from rolekeel import boards
boards.SECONDS_BETWEEN = 0.5
def answer(url, timeout):
    start = time.time()
    time.sleep(0.4)
    print(start, time.time(), flush=True)
    return b""
boards._answer_of = answer
for _ in range(2):
    boards.download("https://jobs.example.com/x")
"""


class TwoPrograms(helpers.WorkspaceCase):
    def test_the_window_and_a_scheduled_search_share_one_pace_per_site(self):
        source = str(helpers.REPO / "src")
        programs = [helpers.spawn(self, [sys.executable, "-c", ASK, source], stdout=subprocess.PIPE,
                                  stderr=subprocess.PIPE, text=True) for _ in range(2)]
        spans = []
        for program in programs:
            out, err = program.communicate(timeout=90)
            self.assertEqual(program.returncode, 0, err[-500:])
            spans += [tuple(map(float, line.split())) for line in out.splitlines()]
        spans.sort()
        self.assertEqual(len(spans), 4)
        for (first, ended), (second, _) in zip(spans, spans[1:]):
            self.assertGreaterEqual(second, ended - 0.02, spans)  # never two at once
            self.assertGreaterEqual(second - first, 0.45, spans)  # and the pause between them


class OneAtATime(unittest.TestCase):
    def test_a_slow_answer_is_not_overlapped_by_the_next_request_to_the_same_site(self):
        under_way, most, lock = [0], [0], threading.Lock()

        def answer(url, timeout):
            with lock:
                under_way[0] += 1
                most[0] = max(most[0], under_way[0])
            time.sleep(0.05)
            with lock:
                under_way[0] -= 1
            return b""

        with mock.patch.object(boards, "SECONDS_BETWEEN", 0.01), mock.patch.dict(boards._asked, clear=True), \
                mock.patch.object(boards, "_answer_of", answer):
            threads = [threading.Thread(target=boards.download, args=("https://jobs.example.com/x",)) for _ in range(4)]
            for thread in threads:
                thread.start()
            for thread in threads:
                thread.join()
        self.assertEqual(most[0], 1)

    def test_the_pause_holds_when_a_thread_wakes_late(self):
        now, went = [1000.0], []

        def sleep(seconds):  # a busy machine: every sleep ends half a second late
            now[0] += seconds + 0.5

        clock = types.SimpleNamespace(monotonic=lambda: now[0], sleep=sleep)
        with mock.patch.object(boards, "SECONDS_BETWEEN", 0.08), mock.patch.dict(boards._asked, clear=True), \
                mock.patch.object(boards, "time", clock):
            for _ in range(4):
                boards._wait_turn("https://jobs.example.com/x")
                went.append(now[0])
        self.assertTrue(all(b - a >= 0.08 for a, b in zip(went, went[1:])), went)


if __name__ == "__main__":
    unittest.main()
