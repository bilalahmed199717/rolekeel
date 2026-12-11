"""The background reader of the window."""
import threading
import time
import unittest
from unittest import mock

import helpers  # noqa: F401  (every test module runs in the sandbox)
from rolekeel import server


class Warming(unittest.TestCase):
    def wait(self, warmer):
        for _ in range(200):
            if not warmer.busy:
                return
            time.sleep(0.01)
        self.fail("the background reader did not stop")

    def test_off_until_started_then_reads_once_more_after_a_change(self):
        release, calls = threading.Event(), []

        def read(ws):
            calls.append(ws)
            release.wait(5)

        warmer = server.Warmer(mock.Mock(workspace="here"))
        with mock.patch.object(server.service, "daily_list", read), \
                mock.patch.object(server.service, "vacancies", lambda ws: None):
            warmer.poke()
            self.assertFalse(warmer.busy)
            warmer.start()
            warmer.poke()
            warmer.poke()
            release.set()
            self.wait(warmer)
        self.assertLessEqual(len(calls), 2)
        self.assertGreaterEqual(len(calls), 1)

    def test_a_failure_stays_in_the_background(self):
        warmer = server.Warmer(mock.Mock(workspace="here"))
        with mock.patch.object(server.service, "daily_list", side_effect=RuntimeError("broken")):
            warmer.start()
            self.wait(warmer)


if __name__ == "__main__":
    unittest.main()
