"""A data folder that refuses, stopping a search, a No to a legal bar, the guide's profession, and small window fixes."""
import errno
import json
import os
import re
import threading
import unittest
from pathlib import Path
from unittest import mock

import helpers
from rolekeel import approvals, boards, catalogue, datafolder, desktop, discovery, server, service, storage
from rolekeel.schema import WorkspaceError

WEBUI = Path(helpers.REPO) / "src" / "rolekeel" / "webui"


def denied(path="x"):
    return PermissionError(errno.EACCES, "Permission denied", path)


class RefusingFolder(helpers.WorkspaceCase):
    def setUp(self):
        super().setUp()
        storage._FOLDER.clear()
        storage._PROBED.clear()
        self.addCleanup(storage._FOLDER.clear)

    def test_one_message_names_the_real_folder_and_the_reason(self):
        text = storage.describe(self.ws.root, denied(self.ws.profile_path))
        self.assertTrue(text.startswith(f"Rolekeel cannot write to the data folder {self.ws.root}: Permission denied."))
        self.assertTrue(text.endswith("Choose another folder or fix its permissions."))
        self.assertNotIn("your profile", text)
        self.assertNotIn("profile.toml", text)

    def test_a_message_that_rolekeel_wrote_itself_is_left_alone(self):
        self.assertEqual(storage.describe(self.ws.root, PermissionError("A confirmation is already waiting.")),
                         "A confirmation is already waiting.")
        self.assertFalse(storage.is_folder_error(PermissionError("busy")))
        self.assertTrue(storage.is_folder_error(denied()))
        self.assertFalse(storage.is_folder_error(FileNotFoundError(errno.ENOENT, "missing", "x")))

    def test_a_folder_that_cannot_be_listed_is_refused_before_anything_is_read(self):
        with mock.patch("os.listdir", side_effect=denied(str(self.ws.root))):
            with self.assertRaises(storage.NotWritable) as caught:
                service.overview(self.ws)
        self.assertIn(str(self.ws.root), str(caught.exception))
        self.assertEqual(caught.exception.folder, str(self.ws.root))

    def test_the_overview_says_when_the_folder_cannot_be_written_and_a_probe_tells_when_it_is_fixed(self):
        self.assertEqual(service.overview(self.ws)["folder_problem"], "")
        storage._FOLDER.clear()
        with mock.patch("os.open", side_effect=denied()):
            problem = service.overview(self.ws)["folder_problem"]
        self.assertIn(f"Rolekeel cannot write to the data folder {self.ws.root}", problem)
        self.assertEqual(service.overview(self.ws)["folder_problem"], "")  # a bad folder is asked again each time
        with mock.patch("os.open", side_effect=denied()):  # a folder that was fine is asked again after a while
            self.assertEqual(service.overview(self.ws)["folder_problem"], "")
            with mock.patch.object(storage, "PROBE_EVERY", 0):
                self.assertIn("cannot write", service.overview(self.ws)["folder_problem"])
        self.assertEqual(list(self.ws.root.glob(".rolekeel-write-test*")), [])

    def test_opening_screens_does_not_depend_on_a_write(self):
        with mock.patch.object(storage, "write_text", side_effect=denied()), \
                mock.patch.object(storage, "write_json", side_effect=denied()), \
                mock.patch.object(storage, "append_jsonl", side_effect=denied()):
            service.overview(self.ws)
            service.vacancies(self.ws)
            service.daily_list(self.ws)
            service.applications(self.ws)

    def run_handler(self, action):
        """What the window is told when `action` runs inside the server."""
        sent = []
        handler = server.Handler.__new__(server.Handler)
        handler.server = mock.Mock(workspace=self.ws, report=lambda text: None)
        handler._send = lambda status, body, content_type="application/json": sent.append((status, body))
        handler._run(action)
        return sent[0]

    def test_the_server_maps_a_refusal_of_the_system_to_the_one_message(self):
        def refuse():
            raise denied(str(self.ws.root / "workspace.json"))
        status, body = self.run_handler(refuse)
        self.assertEqual(status, 403)
        self.assertEqual(body["folder"], str(self.ws.root))
        self.assertIn(f"Rolekeel cannot write to the data folder {self.ws.root}", body["error"])
        self.assertNotIn("Errno", body["error"])

    def test_a_not_writable_error_raised_deep_inside_is_mapped_the_same_way(self):
        def refuse():
            raise storage.not_writable(self.ws.root / "cache", denied())
        status, body = self.run_handler(refuse)
        self.assertEqual((status, body["folder"]), (403, str(self.ws.root)))

    def test_a_busy_message_is_still_a_busy_message(self):
        def busy():
            raise PermissionError("Wait until the job search has finished.")
        self.assertEqual(self.run_handler(busy), (409, {"error": "Wait until the job search has finished."}))

    def test_the_window_never_rewords_the_path_in_that_message(self):
        js = (WEBUI / "app.js").read_text(encoding="utf-8")
        self.assertIn("data.folder ? data.error", js)  # plain() would turn profile.toml in a path into "your profile"
        self.assertIn("Choose another data folder", js)
        self.assertIn("job.folder ? job.error", js)

    def test_a_folder_that_cannot_be_read_offers_a_new_empty_one_and_copies_nothing(self):
        target = self.tmp / "new-data"
        real = os.listdir

        def listdir(path="."):
            if str(path) == str(self.ws.root):
                raise denied(str(path))
            return real(path)
        with mock.patch("os.listdir", listdir):
            plan = datafolder.preview(self.ws, str(target))
            self.assertEqual((plan["action"], plan["files"]), ("new", 0))
            fresh = datafolder.switch(self.ws, str(target))
        self.assertEqual(fresh.root, target.resolve())
        self.assertTrue((target / "workspace.json").is_file())

    def test_starting_on_a_folder_that_refuses_asks_for_another_one(self):
        asked, told = [], []
        with mock.patch.object(datafolder, "is_workspace", side_effect=denied()), \
                mock.patch.object(datafolder, "start_at", return_value=self.ws):
            found = desktop._open_workspace(ask=lambda path: asked.append(path) or str(self.tmp / "other"),
                                            tell=told.append)
        self.assertEqual(len(asked), 1)
        self.assertIs(found, self.ws)

    def test_a_refusal_while_choosing_is_told_in_the_one_message(self):
        told = []
        with mock.patch.object(datafolder, "is_workspace", side_effect=denied()), \
                mock.patch.object(datafolder, "start_at", side_effect=[denied("C:/locked"), self.ws]):
            desktop._open_workspace(ask=lambda path: str(self.tmp / "other"), tell=told.append)
        self.assertEqual(len(told), 1)
        self.assertIn("Rolekeel cannot write to the data folder", told[0])
        self.assertNotIn("WinError", told[0])


class SlowFiles:
    """Postings in a file, as many as asked for: comparing them takes a while."""

    @staticmethod
    def write(folder, count, name="jobs.json"):
        rows = [{"company": f"Fictional Clinic {i % 7}", "title": f"Staff Nurse ({i})", "requisition_id": f"r{i}",
                 "description": "Registered nurse for a ward. " * 20, "location": "Toronto", "published": "2026-12-01"}
                for i in range(count)]
        path = Path(folder) / name
        path.write_text(json.dumps(rows), encoding="utf-8")
        return {"kind": "file", "board": str(path), "limit": 5}


class Stopping(helpers.WorkspaceCase):
    DEMO = False
    LANES = [{"name": "nursing", "titles": ["Staff Nurse"], "exclude_titles": []}]

    def test_a_stop_while_comparing_keeps_what_was_read_for_the_next_search(self):
        source = SlowFiles.write(self.tmp, 60)
        seen = []
        found = discovery.run(self.ws, [source], self.LANES, cancelled=lambda: len(seen) > 0,
                              phase=lambda what, n: seen.append(what))  # stopped as soon as the comparing begins
        (summary,) = found
        self.assertTrue(summary["stopped"])
        self.assertEqual(summary["listed"], 60)
        self.assertEqual(summary["added"], [])
        self.assertEqual(summary["waiting"], 60)
        self.assertEqual(len(discovery.waiting_rows(self.ws, discovery.source_key(source), __import__("datetime").date.today())), 60)
        self.assertTrue(discovery.load(self.ws)["last_search"]["stopped"])
        # the next search compares them without reading the file again
        again = discovery.run(self.ws, [source], self.LANES)
        self.assertFalse(again[0]["stopped"])
        self.assertGreater(len(again[0]["added"]), 0)

    def test_a_stop_in_the_middle_of_the_postings_leaves_none_out(self):
        source = SlowFiles.write(self.tmp, 60)
        calls = []

        def cancelled():
            calls.append(1)
            return len(calls) > 25
        (summary,) = discovery.run(self.ws, [source], self.LANES, cancelled=cancelled)
        self.assertTrue(summary["stopped"])
        today = __import__("datetime").date.today()
        waiting = len(discovery.waiting_rows(self.ws, discovery.source_key(source), today))
        # every posting is either taken in, kept to wait, or left out by the person's own filters: none is lost
        self.assertEqual(len(summary["added"]) + waiting + summary["left_out"] + summary["duplicate"], 60)
        self.assertGreater(waiting, 0)

    def test_a_stop_between_sources_reads_no_further_one(self):
        sources = [SlowFiles.write(self.tmp, 5, f"{n}.json") for n in "abc"]
        seen = []
        found = discovery.run(self.ws, sources, self.LANES, progress=lambda done, total, key: seen.append(key),
                              cancelled=lambda: len(seen) >= 1)
        self.assertEqual(len(found), 1)

    def test_a_stop_between_pages_keeps_the_pages_read(self):
        pages = {1: ([{"id": "a"}], 2), 2: ([{"id": "b"}], 3), 3: ([{"id": "c"}], None)}
        order = []

        def read(token):
            order.append(token)
            if token == 2:
                boards.WATCH["stop"].set()
            entries, following = pages[token]
            return entries, following, None
        try:
            boards.WATCH["stop"].clear()
            entries, total, token, jumped, head = boards._walk(read, 1, None, 10, None, None, lambda x: x["id"])
        finally:
            boards.WATCH["stop"].clear()
        self.assertEqual(order, [1, 2])
        self.assertEqual([e["id"] for e in entries], ["a", "b"])
        self.assertEqual(token, 3)  # where the next search goes on

    def test_the_job_says_stopped_and_how_many_postings_were_kept_and_runs_again_at_once(self):
        source = SlowFiles.write(self.tmp, 40)
        discovery_sources = {"sources": [source], "lanes": self.LANES}
        (self.ws.root / "sources.toml").write_text(
            f'[[source]]\nkind = "file"\nboard = {json.dumps(source["board"])}\nlimit = 5\n\n'
            '[[lane]]\nname = "nursing"\ntitles = ["Staff Nurse"]\n', encoding="utf-8")
        job = server.Job()
        phases = []
        original = discovery.run

        def run_and_stop(ws, *args, **kwargs):
            def phase(what, n):
                job.cancel()
                kwargs["phase"](what, n)
            return original(ws, *args, **{**kwargs, "phase": phase})
        done = threading.Event()
        with mock.patch.object(discovery, "run", run_and_stop):
            job.start(self.ws, False, print)
            for _ in range(200):
                if not job.snapshot()["running"]:
                    break
                done.wait(0.05)
        state = job.snapshot()
        self.assertEqual((state["running"], state["stopped"], state["kept"]), (False, True, 40))
        self.assertEqual(state["error"], "")
        job.start(self.ws, True, print)  # at once, no "stopped unexpectedly"
        for _ in range(200):
            if not job.snapshot()["running"]:
                break
            done.wait(0.05)
        state = job.snapshot()
        self.assertEqual((state["stopped"], state["error"]), (False, ""))
        self.assertGreater(len(state["sources"][0]["added"]), 0)

    def test_the_window_says_stopped_in_words(self):
        js = (WEBUI / "app.js").read_text(encoding="utf-8")
        self.assertIn('"Stopped: kept "', js)
        self.assertIn("read so far", js)


class LegalBar(helpers.WorkspaceCase):
    DEMO = False

    def setUp(self):
        super().setUp()
        self.id = service.add_vacancy(self.ws, {"company": "Maple (fictional)", "title": "Support Agent", "country": "CA",
                                                "description": "Support agent in Toronto.\nYou must have the legal right to "
                                                               "work in Canada.\n"})["id"]
        (service.documents_folder(self.ws, self.id) / "cv.md").write_text("# Jonas Testfall\n\nSupport work.\n", encoding="utf-8")

    def legal_row(self):
        return next(r for r in service.vacancy_detail(self.ws, self.id)["requirements"]
                    if r["type"] in approvals.LEGAL_BARS and r["quote"])

    def test_a_no_on_the_vacancy_page_does_not_end_in_a_dead_end(self):
        row = self.legal_row()
        service.answer_requirement(self.ws, self.id, row["type"], row.get("ask") or row["quote"], "no")
        self.assertEqual(self.legal_row()["answered"], "no")
        package = approvals.review(self.ws, self.id)
        self.assertEqual(package["blockers"], [])  # was: "cannot be approved yet"
        self.assertEqual(len(package["legal_bars"]), 1)
        review = service.approval_review(self.ws, self.id)
        question = next(q for q in review["questions"] if q["key"] in package["legal_bars"])
        self.assertTrue(question["legal"])
        self.assertEqual([c[0] for c in question["choices"]], ["no"])  # nothing to answer but the acknowledgement

    def test_the_no_can_be_approved_only_with_the_understood_sentence(self):
        row = self.legal_row()
        service.answer_requirement(self.ws, self.id, row["type"], row.get("ask") or row["quote"], "no")
        review = service.approval_review(self.ws, self.id)
        (key,) = approvals.review(self.ws, self.id)["legal_bars"]
        answers = {q["key"]: "Checked the posting and my papers." for q in review["questions"]}
        answers[key] = "No, I do not meet this."
        body = {"digest": review["digest"], "word": service.CONFIRM_WORD, "answers": answers}
        with self.assertRaises(WorkspaceError) as refused:
            service.check_approval(self.ws, self.id, body)
        self.assertIn("legal requirement", str(refused.exception))
        line = approvals.approval_line(self.id, review["digest"])
        with self.assertRaises(WorkspaceError) as engine:  # the terminal's way in asks for it too
            approvals.approve(self.ws, self.id, line, answers=answers)
        self.assertIn(approvals.UNDERSTOOD, str(engine.exception))
        body["answers"][key] = "No, I do not meet this. " + service.UNDERSTOOD
        service.check_approval(self.ws, self.id, body)
        approvals.approve(self.ws, self.id, line, answers=body["answers"])
        self.assertTrue(service.approval_review(self.ws, self.id)["approved"])

    def test_a_no_to_something_that_is_not_a_legal_bar_stays_a_blocker(self):
        other = service.add_vacancy(self.ws, {"company": "Maple (fictional)", "title": "Support Lead", "country": "CA",
                                              "description": "Support lead in Toronto.\nBachelor's degree required.\n"})["id"]
        row = next((r for r in service.vacancy_detail(self.ws, other)["requirements"] if r.get("answerable")), None)
        if row is None:
            self.skipTest("no answerable row")
        service.answer_requirement(self.ws, other, row["type"], row.get("ask") or row["quote"], "no")
        self.assertEqual(approvals.review(self.ws, other)["legal_bars"], [])


class SmallFixes(helpers.WorkspaceCase):
    def test_short_words_in_the_table_are_not_broken_in_the_middle(self):
        css = (WEBUI / "app.css").read_text(encoding="utf-8")
        self.assertRegex(css, r'td\[data-label="Needed\?"\] > div[^{]*\{[^}]*white-space: nowrap')

    def test_a_file_source_that_is_not_json_says_what_a_file_source_is(self):
        xml = self.tmp / "feed0.xml"
        xml.write_text('<?xml version="1.0"?><rss version="2.0"></rss>', encoding="utf-8")
        with self.assertRaises(WorkspaceError) as caught:
            boards.from_file(xml)
        text = str(caught.exception)
        self.assertIn("a file source must be a JSON file", text)
        self.assertIn("kind \"file\"", text)
        self.assertIn("rss", text)
        self.assertNotIn("is not a readable JSON file", text)
        bad = self.tmp / "x.json"
        bad.write_text("{nope", encoding="utf-8")
        with self.assertRaises(WorkspaceError) as caught:
            boards.from_file(bad)
        self.assertIn("not valid JSON", str(caught.exception))
        other = self.tmp / "y.json"
        other.write_text('{"a": 1}', encoding="utf-8")
        with self.assertRaises(WorkspaceError) as caught:
            boards.from_file(other)
        self.assertIn("not a list of vacancies", str(caught.exception))

    def test_a_search_that_read_nothing_is_not_called_a_first_job_search_that_is_done(self):
        js = (WEBUI / "app.js").read_text(encoding="utf-8")
        self.assertIn("Boolean(overview.last_discovery)", js)
        self.assertIn("never (the search on", js)

    def test_a_refused_source_leaves_the_reading_date_empty_and_the_search_note_says_it_failed(self):
        bad = self.tmp / "bad.xml"
        bad.write_text("<rss/>", encoding="utf-8")
        discovery.run(self.ws, [{"kind": "file", "board": str(bad)}], [])
        state = service.overview(self.ws)
        self.assertEqual(state["last_search"]["failed"], 1)
        self.assertEqual(state["last_discovery"], "")


class GuideProfession(helpers.WorkspaceCase):
    DEMO = False

    def person(self, jobs=(), qualifications=(), titles=None, country="GB"):
        text = self.ws.profile_path.read_text(encoding="utf-8")
        text = re.sub(r'^skills = .*$', 'skills = []', text, flags=re.M)
        self.ws.profile_path.write_text(text, encoding="utf-8")
        facts = "".join(f'[[fact]]\nkind = "{kind}"\nname = "{name}"\nstatus = "confirmed"\n\n'
                        for kind, name in [*(("employment", j) for j in jobs), *(("qualification", q) for q in qualifications)])
        self.ws.facts_path.write_text(facts, encoding="utf-8")
        if titles:
            (self.ws.root / "sources.toml").write_text(
                '[[source]]\nkind = "file"\nboard = "x.json"\n\n[[lane]]\nname = "main"\ntitles = ' + json.dumps(titles) + "\n",
                encoding="utf-8")

    def ids(self, guide, country):
        section = next(s for s in guide["sections"] if s["country"] == country)
        return [e["id"] for e in section["links"]]

    def test_a_nurse_is_read_from_the_jobs_and_licences_and_sees_her_own_register_first(self):
        self.person(jobs=["Registered Nurse"], qualifications=["NMC registration"])
        guide = catalogue.guide(self.ws, "GB", "")
        self.assertEqual(guide["groups"], ["health"])
        self.assertIn("Registered Nurse", guide["read_from"])
        self.assertEqual(guide["sections"][0]["label"], "Health and care")
        ids = self.ids(guide, "GB")
        self.assertEqual(ids[0], "nmc")
        self.assertNotIn("gmc", ids)

    def test_a_licence_alone_names_the_profession(self):
        self.person(qualifications=["NMC registration (UK)"])
        self.assertEqual(catalogue.inferred(self.ws)[0], ["health"])
        self.person(qualifications=["PGCE"])
        self.assertEqual(catalogue.inferred(self.ws)[0], ["education"])

    def test_a_teacher_never_sees_a_nursing_board_and_does_see_the_education_authorities(self):
        self.person(jobs=["Secondary school teacher"])
        guide = catalogue.guide(self.ws, "Singapore, United Arab Emirates", "")
        sg, ae = self.ids(guide, "SG"), self.ids(guide, "AE")
        self.assertNotIn("sg-snb", sg)
        self.assertEqual(sg[0], "sg-moe")
        self.assertEqual(ae[:2], ["ae-khda", "ae-moe"])

    def test_any_occupation_lists_only_what_is_for_any_occupation(self):
        self.person()
        guide = catalogue.guide(self.ws, "Singapore", "")
        self.assertEqual(guide["groups"], [])
        self.assertEqual(guide["sections"][0]["label"], "any occupation")
        self.assertNotIn("sg-snb", self.ids(guide, "SG"))
        self.assertNotIn("sg-moe", self.ids(guide, "SG"))
        self.assertIn("sg-mom", self.ids(guide, "SG"))

    def test_what_was_typed_wins_over_what_is_read(self):
        self.person(jobs=["Registered Nurse"])
        guide = catalogue.guide(self.ws, "GB", "electrician")
        self.assertEqual(guide["groups"], ["trades"])
        self.assertEqual(guide["read_from"], [])

    def test_the_education_authorities_are_in_the_catalogue_with_a_date_and_a_status(self):
        found = {e["id"]: e for e in catalogue.load()}
        for key in ("ae-khda", "ae-moe", "sg-moe"):
            self.assertEqual(found[key]["kind"], "education authority")
            self.assertEqual(found[key]["professions"], ["education"])
            self.assertRegex(found[key]["checked"], r"^\d{4}-\d\d-\d\d$")
            self.assertTrue(found[key]["status"])
        self.assertTrue(found["ae-khda"]["unconfirmed"])  # a plain request could not read its content


if __name__ == "__main__":
    unittest.main()
