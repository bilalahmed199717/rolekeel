"""What you do while sources are read, "only my job titles", and Arbeitnow's pause between readings. No network."""
import threading
import time
import unittest

from helpers import WorkspaceCase
from rolekeel import boards, discovery, duplicates, forms
from test_targeting import DAY, job

SOURCE = {"kind": "greenhouse", "board": "q"}


class Meanwhile(WorkspaceCase):
    def setUp(self):
        super().setUp()
        (self.ws.root / "sources.toml").write_text('[[source]]\nkind = "greenhouse"\nboard = "q"\n', encoding="utf-8")
        first = [job(1, "Data Analyst"), job(2, "Reporting Analyst"), job(3, "Insights Analyst")]
        (summary,) = discovery.run(self.ws, [SOURCE], [], DAY, fetch=lambda *a, **k: [dict(j) for j in first], limit=2)
        self.first, self.second = sorted(summary["added"],
                                         key=lambda i: self.state()[i]["requisition_id"])
        (held,) = discovery.left_out(self.ws)["titles"]
        (self.held,) = held["ids"]

    def state(self):
        return discovery.load(self.ws)["vacancies"]

    def during_a_read(self, change, jobs=None, error=None):
        """Run discovery in another thread and call `change` while its source is being read."""
        reading, done, result = threading.Event(), threading.Event(), []

        def fetch(*args, **kwargs):
            reading.set()
            self.assertTrue(done.wait(20))
            if error:
                raise boards.SourceError(error)
            return [dict(j) for j in jobs]

        def work():
            try:
                result.append(discovery.run(self.ws, [SOURCE], [], DAY, everything=True, fetch=fetch))
            except BaseException as problem:
                result.append(problem)

        thread = threading.Thread(target=work)
        thread.start()
        try:
            self.assertTrue(reading.wait(20))
            started = time.monotonic()
            change()
            self.assertLess(time.monotonic() - started, 5, "an action waited for the source")
        finally:
            done.set()
            thread.join(20)
        if isinstance(result[0], BaseException):
            raise result[0]
        return result[0][0]

    def act(self):
        discovery.dismiss(self.ws, self.first, "not for me")
        discovery.record_observation(self.ws, self.second, discovery.CLOSED, DAY)
        self.assertEqual(discovery.keep(self.ws, [self.held], DAY)["added"], [self.held])
        self.ws.add_vacancy("by-hand", {"company": "Marrowby", "title": "Data Analyst", "description": "SQL",
                                        "url": "https://jobs.example.com/openings/5550001"})
        discovery.record_observation(self.ws, "by-hand", discovery.OPEN, DAY)

    def check_kept(self):
        state = self.state()
        self.assertEqual(state[self.first]["dismissed"], "not for me")
        self.assertEqual((state[self.second]["status"], state[self.second]["status_detail"]),
                         (discovery.CLOSED, "seen by you"))
        self.assertEqual(state[self.held]["kept_on"], DAY.isoformat())
        self.assertEqual(state["by-hand"]["status_detail"], "seen by you")

    def test_a_reading_is_merged_into_what_you_did_meanwhile(self):
        by_hand_too = job(9, "Data Analyst", company="Marrowby", url="https://jobs.example.com/openings/5550001")
        listing = [job(1, "Data Analyst"), job(2, "Reporting Analyst"), job(4, "Data Analyst II"), by_hand_too]
        summary = self.during_a_read(self.act, listing)
        self.check_kept()
        self.assertEqual((len(summary["added"]), summary["duplicate"]), (1, 1))  # only the new one; not yours again
        # job 3 was added by you during the read and is not in the listing: that reading does not close it
        self.assertEqual(self.state()[self.held]["status"], discovery.OPEN)

    def test_a_failed_reading_keeps_it_too(self):
        summary = self.during_a_read(self.act, error="The source answered 503.")
        self.assertTrue(summary["error"])
        self.check_kept()
        self.assertEqual(self.state()[self.first]["status"], discovery.INACCESSIBLE)

    def test_what_you_do_while_the_postings_are_judged_stays(self):
        add, imported = self.ws.add_vacancy, []

        def add_while_you_act(vacancy_id, data):
            add(vacancy_id, data)
            if not imported:  # the first import of the reading; `act` adds vacancies itself
                imported.append(vacancy_id)
                self.act()
                discovery.dismiss(self.ws, vacancy_id, "dismissed at once")

        self.ws.add_vacancy = add_while_you_act
        listing = [job(1, "Data Analyst"), job(2, "Reporting Analyst"), job(4, "Data Analyst II")]
        (summary,) = discovery.run(self.ws, [SOURCE], [], DAY, everything=True,
                                   fetch=lambda *a, **k: [dict(j) for j in listing])
        self.check_kept()
        self.assertEqual(summary["added"], imported)
        entry = self.state()[imported[0]]
        self.assertEqual((entry["dismissed"], entry["source"], entry["status"]),
                         ("dismissed at once", "greenhouse:q", discovery.OPEN))

    def test_what_you_add_while_the_postings_are_judged_is_not_imported_again(self):
        twin = job(5, "Data Analyst III", url="https://jobs.example.com/openings/5550002")
        add = self.ws.add_vacancy

        def add_while_you_add(vacancy_id, data):
            if "by-hand" not in self.ws.vacancy_ids():
                add("by-hand", {k: v for k, v in twin.items() if k != "requisition_id"})
            add(vacancy_id, data)

        self.ws.add_vacancy = add_while_you_add
        (summary,) = discovery.run(self.ws, [SOURCE], [], DAY, everything=True,
                                   fetch=lambda *a, **k: [job(4, "Data Analyst II", published="2030-01-02"), dict(twin)])
        self.assertEqual((len(summary["added"]), summary["duplicate"], summary["skipped"]), (1, 1, []))

    def test_check_now_works_during_a_read_and_stays(self):
        change = lambda: self.assertEqual(
            discovery.verify(self.ws, [self.first], DAY, check=lambda *a: (discovery.CLOSED, "gone"))[0][1],
            discovery.CLOSED)
        self.during_a_read(change, [job(1, "Data Analyst")])
        self.assertEqual(self.state()[self.first]["status"], discovery.CLOSED)

    def test_what_you_record_during_a_check_stays(self):
        def check(*args):
            discovery.record_observation(self.ws, self.first, discovery.CLOSED, DAY)  # the lock is free
            discovery.dismiss(self.ws, self.second)
            return discovery.OPEN, "listed"

        (result,) = discovery.verify(self.ws, [self.first], DAY, check=check)
        self.assertEqual(result[1], discovery.CLOSED)
        self.assertEqual(self.state()[self.first]["status_detail"], "seen by you")
        self.assertTrue(self.state()[self.second]["dismissed"])


class OnlyMyTitles(WorkspaceCase):
    JOBS = [job(1, "Data Analyst"), job(2, "Datenanalyst (m/w/d)"), job(3, "BI Developer")]
    SOURCES = '[[source]]\nkind = "greenhouse"\nboard = "q"\n'

    def read(self, text):
        (self.ws.root / "sources.toml").write_text(text, encoding="utf-8")
        sources, lanes = discovery.configuration(self.ws)
        return discovery.run(self.ws, sources, lanes, DAY, fetch=lambda *a, **k: [dict(j) for j in self.JOBS])[0]

    def titles(self, summary):
        return sorted(self.ws.vacancy(i)["title"] for i in summary["added"])

    def test_off_unless_chosen(self):
        summary = self.read('[target]\ntitles = ["data analyst"]\n' + self.SOURCES)
        self.assertEqual((len(summary["added"]), summary["by_field"]), (3, 1))

    def test_chosen_with_a_target_title(self):
        summary = self.read('[target]\ntitles = ["data analyst"]\nonly_my_titles = true\n' + self.SOURCES)
        self.assertEqual(self.titles(summary), ["Data Analyst", "Datenanalyst (m/w/d)"])
        self.assertEqual((summary["by_field"], [t["title"] for t in summary["left_out_titles"]]), (0, ["BI Developer"]))

    def test_chosen_with_lane_titles(self):
        summary = self.read('[target]\nonly_my_titles = true\n[[lane]]\nname = "data"\ntitles = ["data analyst"]\n'
                            + self.SOURCES)
        self.assertEqual(self.titles(summary), ["Data Analyst", "Datenanalyst (m/w/d)"])

    def test_forms_keep_it(self):
        forms.save_sources(self.ws, {"sources": [SOURCE], "target": {"titles": ["analyst"], "only_my_titles": True}})
        self.assertIs(discovery.targeting(self.ws)["only_my_titles"], True)
        forms.save_sources(self.ws, {"sources": [SOURCE]})  # a form that does not show the filter
        self.assertIs(forms.sources(self.ws)["target"]["only_my_titles"], True)
        forms.save_sources(self.ws, {"sources": [SOURCE], "target": {"titles": ["analyst"]}})  # the box unticked
        self.assertNotIn("only_my_titles", discovery.targeting(self.ws))


class ArbeitnowPause(WorkspaceCase):
    SOURCE = {"kind": "arbeitnow", "board": "germany"}

    def setUp(self):
        super().setUp()
        self.asked, self.error = 0, None

    def read(self):
        def fetch(*args, **kwargs):
            self.asked += 1
            if self.error:
                raise self.error
            return []

        return discovery.run(self.ws, [self.SOURCE], [], DAY, everything=True, fetch=fetch)[0]

    def test_a_second_search_says_why_nothing_was_read(self):
        self.read()
        again = self.read()
        self.assertEqual(self.asked, 1)
        self.assertIn("asked less than 15 minutes ago", again["why"])
        state = discovery.load(self.ws)
        state["sources"]["arbeitnow:germany"]["read_at"] = time.time() - 901
        discovery._store(self.ws, state)
        self.read()
        self.assertEqual(self.asked, 2)

    def test_a_reading_that_never_arrived_can_be_tried_again(self):
        self.error = boards.SourceError("Could not read the source: offline")
        self.read()
        self.read()
        self.assertEqual(self.asked, 2)

    def test_a_refused_reading_waits(self):
        self.error = boards.SourceError("The source answered 429.", "refused")
        self.read()
        why = self.read()["why"]
        self.assertIn("asked less than 15 minutes ago", why)
        self.assertNotIn("was read", why)  # nothing was
        self.assertEqual(self.asked, 1)


class IndexedDuplicates(unittest.TestCase):
    def test_has_agrees_with_comparing_everything(self):
        records = [{"company": "Acme GmbH", "title": "Analyst", "url": "https://acme.example/jobs/10001"},
                   {"company": "Acme", "title": "Engineer", "requisition_id": "R-77"},
                   {"company": "Brightmoor", "title": "Analyst", "url": "https://brightmoor.example/a?ref=x"}]
        probes = [{"company": "Acme", "title": "Other", "url": "http://www.acme.example/jobs/10001/"},
                  {"company": "Acme AG", "title": "Else", "requisition_id": "r-77"},
                  {"company": "Brightmoor", "title": "Analyst", "url": "https://brightmoor.example/a"},
                  {"company": "Acme", "title": "Analyst"}, {"company": "Nobody", "title": "Analyst",
                                                           "requisition_id": "R-77"}]
        index = duplicates.Index(records[:1])
        for record in records[1:]:
            index.add(record)
        for probe in probes:
            self.assertEqual(index.has(probe),
                             any(duplicates.compare(probe, r)[0] == "definitive" for r in records), probe)


if __name__ == "__main__":
    unittest.main()
