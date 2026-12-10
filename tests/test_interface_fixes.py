"""Findings of the interface audit: filters without a source, damaged files, input checks and removing a document."""
import base64
import types
import unittest
from datetime import date, timedelta
from pathlib import Path
from unittest import mock

from helpers import WorkspaceCase
from test_app import Served

from rolekeel import approvals, desktop, discovery, documents, facts, forms, server, service, storage, tracker, window
from rolekeel.schema import WorkspaceError


class FilterWithoutSources(WorkspaceCase):
    DEMO = False

    def test_a_filter_is_kept_without_any_source(self):
        forms.save_sources(self.ws, {"sources": [], "lanes": [], "target": {"titles": ["data analyst"]}})
        self.assertEqual(discovery.targeting(self.ws)["titles"], ["data analyst"])
        self.assertEqual(discovery.configuration(self.ws), ([], []))
        self.assertFalse(service.overview(self.ws)["has_sources"])
        self.assertEqual(service.overview(self.ws)["problems"], [])
        service.daily_list(self.ws)

    def test_removing_the_last_source_keeps_the_filter(self):
        forms.save_sources(self.ws, {"sources": [{"kind": "jobicy", "board": "data"}], "target": {"titles": ["nurse"]}})
        self.assertTrue(service.overview(self.ws)["has_sources"])
        forms.save_sources(self.ws, {"sources": [], "lanes": []})  # a caller that does not show the filter
        self.assertEqual(discovery.targeting(self.ws)["titles"], ["nurse"])
        self.assertFalse(service.overview(self.ws)["has_sources"])
        forms.save_sources(self.ws, {"sources": [], "lanes": [], "target": {}})
        self.assertFalse((self.ws.root / "sources.toml").exists())
        self.assertTrue((self.ws.root / "sources.toml.bak").exists())


class DamagedFiles(WorkspaceCase):
    def damage(self, name, text):
        path = self.ws.root / name
        path.write_text(text, encoding="utf-8")
        return path

    def named_in_overview(self, name):
        self.assertTrue(any(name in p for p in service.overview(self.ws)["problems"]), name)

    def test_search_records(self):
        self.damage("discovery.json", "{bad")
        self.named_in_overview("discovery.json")
        self.assertEqual(discovery.load(self.ws)["vacancies"], {})  # screens still open
        with self.assertRaisesRegex(WorkspaceError, "discovery.json is damaged"):
            discovery.load(self.ws, strict=True)  # nothing writes over it

    def test_sources_stop_only_the_search(self):
        self.damage("sources.toml", "[[source]\n")
        self.named_in_overview("sources.toml")
        service.daily_list(self.ws)
        service.statistics(self.ws)

    def test_facts_leave_the_vacancy_readable_and_block_approval(self):
        self.damage("facts.toml", "[[fact]")
        self.named_in_overview("facts.toml")
        detail = service.vacancy_detail(self.ws, self.CHOSEN)
        self.assertTrue(any("facts.toml" in b for b in detail["blockers"]))

    def test_approvals_are_named_and_never_skipped(self):
        self.damage("approvals.jsonl", "{bad\n")
        self.named_in_overview("approvals.jsonl")
        with self.assertRaisesRegex(ValueError, "approvals.jsonl is damaged at line 1"):
            approvals.ledger(self.ws)
        detail = service.vacancy_detail(self.ws, self.CHOSEN)
        self.assertTrue(any("approvals.jsonl is damaged at line 1" in b for b in detail["blockers"]))
        self.assertFalse(detail["approved"])


class TypedValues(WorkspaceCase):
    DEMO = False

    def test_email_and_years(self):
        before = self.ws.profile_path.read_bytes()
        for values, said in (({"email": "not-an-email"}, "not an e-mail address"),
                             ({"years_experience": -3}, "between 0 and 99")):
            with self.assertRaisesRegex(WorkspaceError, said):
                service.save_setup(self.ws, {"name": "Jonas Testfall", **values})
        self.assertEqual(self.ws.profile_path.read_bytes(), before)
        service.save_setup(self.ws, {"name": "Jonas Testfall", "email": "jonas@example.org"})

    def test_an_outcome_is_not_dated_before_the_application(self):
        self.ws.add_vacancy(self.CHOSEN, {"company": "Lumen", "title": "Analyst", "description": "SQL"})
        vacancy = self.ws.vacancy(self.CHOSEN)
        tracker.save(self.ws, vacancy, "applied")
        with self.assertRaisesRegex(WorkspaceError, "cannot be dated before"):
            service.set_status(self.ws, self.CHOSEN, "interview", on=(date.today() - timedelta(days=1)).isoformat())
        service.set_status(self.ws, self.CHOSEN, "interview", on=date.today().isoformat())

    def test_the_profile_start_is_offered_again_after_an_empty_list(self):
        forms.save_facts(self.ws, {"facts": []})
        service.start_facts(self.ws)
        self.assertTrue(facts.load(self.ws))
        self.assertTrue(self.ws.facts_path.with_name("facts.toml.bak").exists())
        with self.assertRaisesRegex(WorkspaceError, "already exists"):
            service.start_facts(self.ws)

    def test_an_import_error_names_your_file(self):
        with self.assertRaisesRegex(WorkspaceError, "mine.json"):
            service.import_history(self.ws, "mine.json", "not json", True)


class RemovingADocument(Served):
    def remove(self, name, **headers):
        return self.request("POST", "/api/vacancy/document/remove", body={"id": self.CHOSEN, "name": name},
                            headers=headers or None)[:2]

    def add(self, name, text):
        content = base64.b64encode(text.encode()).decode()
        return service.add_document(self.ws, self.CHOSEN, name, content)

    def test_it_is_moved_aside_not_deleted_and_the_package_changes(self):
        digest = approvals.review(self.ws, self.CHOSEN)["digest"]
        for text in ("first", "second"):
            self.add("note.txt", text)
            self.assertNotEqual(approvals.review(self.ws, self.CHOSEN)["digest"], digest)
            self.assertEqual(self.remove("note.txt")[0], 200)
        kept = self.ws.root / "removed" / self.CHOSEN
        self.assertEqual(sorted(p.read_text() for p in kept.iterdir()), ["first", "second"])
        self.assertNotIn("note.txt", [p.name for p in documents.folder_files(self.ws, self.CHOSEN)])
        self.assertEqual(approvals.review(self.ws, self.CHOSEN)["digest"], digest)

    def test_only_a_document_of_this_package(self):
        for name in ("../../profile.toml", "..", "", "missing.txt", None):
            self.assertEqual(self.remove(name)[0], 400, name)
        self.assertTrue(self.ws.profile_path.is_file())
        self.assertEqual(self.remove("cv.md", Origin="https://evil.example")[0], 403)

    def test_a_file_that_is_open_elsewhere_stays_and_says_so(self):
        with mock.patch.object(Path, "rename", side_effect=PermissionError(32, "in use")):
            status, reply = self.remove("cv.md")
        self.assertEqual(status, 400)
        self.assertIn("Close it", reply["error"])
        self.assertNotIn(str(self.ws.root), reply["error"])
        self.assertTrue((self.ws.documents / self.CHOSEN / "cv.md").is_file())

    def test_what_was_submitted_stays(self):
        storage.append_jsonl(self.ws.approvals_path, {"kind": "submitted", "vacancy": self.CHOSEN})
        status, reply = self.remove("cv.md")
        self.assertEqual(status, 400)
        self.assertIn("record of what you sent", reply["error"])
        self.assertTrue((self.ws.documents / self.CHOSEN / "cv.md").is_file())


class CraftedRequests(Served):
    def test_wrong_types_are_refused_not_crashed_on(self):
        self.app.pick = lambda kind, name: str(self.ws.root)
        origin = {"Origin": f"http://127.0.0.1:{self.port}"}
        for path, body in (("/api/storage/choose", {"purpose": []}), ("/api/storage/open", {"what": []}),
                           ("/api/area", {"places": [], "radius_km": float("inf")}),
                           ("/api/storage/choose", {"purpose": "backup"})):  # inside the data folder
            self.assertEqual(self.request("POST", path, body=body, headers=origin)[0], 400, path)
        self.assertNotIn("backup", self.app.picked)


class ClosingDuringASearch(WorkspaceCase):
    def test_the_page_has_asked_so_the_window_does_not_ask_again(self):
        asked, made = [], []

        class Closing(list):
            def __iadd__(self, handler):
                self.append(handler)
                return self

        closing = Closing()
        view = types.SimpleNamespace(events=types.SimpleNamespace(closing=closing), destroy=lambda: closing[0]())
        create = server.create

        def remember(*args, **kwargs):
            made.append(create(*args, **{**kwargs, "port": 0}))
            return made[0]

        def start(**_):
            made[0].job.update(running=True)
            closing[0]()  # the window's own close button: asks
            made[0].close_window()  # "Close Rolekeel" in the page, after its own question: does not ask

        webview = types.SimpleNamespace(create_window=lambda *a, **k: view, start=start)
        with mock.patch.object(server, "create", remember), \
                mock.patch.object(window, "confirm", lambda text: asked.append(text) or False), \
                mock.patch.object(server.Warmer, "start", lambda self: None):
            desktop.show(webview, self.ws)
        self.assertEqual(len(asked), 1)


if __name__ == "__main__":
    unittest.main()
