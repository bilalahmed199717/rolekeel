"""The local server behind the desktop window: who may talk to it, and what it can and cannot do."""
import base64
import http.client
import json
import os
import threading
import time
import types
import unittest

from helpers import WorkspaceCase

from rolekeel import discovery, server, service, storage
from rolekeel.workspace import Workspace


class Served(WorkspaceCase):
    def setUp(self):
        super().setUp()
        self.asked, self.answer, self.opened, self.commands, self.registered = [], True, [], [], False
        self.app = server.create(self.ws, port=0, token="secret-token", report=lambda text: None,
                                 confirm=lambda text: self.asked.append(text) or self.answer, opener=self.opened.append,
                                 run_command=self.run_command, imap=self.imap)
        threading.Thread(target=self.app.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True).start()
        self.addCleanup(self.app.server_close)
        self.addCleanup(self.app.shutdown)
        self.port = self.app.server_address[1]

    def request(self, method, path, body=None, headers=None, token="secret-token"):
        connection = http.client.HTTPConnection("127.0.0.1", self.port, timeout=20)
        self.addCleanup(connection.close)
        sent = {"X-Rolekeel-Token": token} if token else {}
        if body is not None:
            sent["Content-Type"] = "application/json"
            body = json.dumps(body)
        connection.request(method, path, body=body, headers={**sent, **(headers or {})})
        response = connection.getresponse()
        raw = response.read()
        kind = response.getheader("Content-Type", "")
        return response.status, json.loads(raw) if kind.startswith("application/json") else raw, response


    def run_command(self, arguments, **_):
        """Stands in for Task Scheduler: nothing is ever registered by a test."""
        self.commands.append(arguments)
        return types.SimpleNamespace(returncode=0 if arguments[1] != "/Query" or self.registered else 1,
                                     stdout="", stderr="")

    def imap(self, host):
        raise OSError("no mail server in tests")

    def own(self, path, body=None):
        return self.request("POST", path, body=body or {}, headers={"Origin": f"http://127.0.0.1:{self.port}"})[:2]


# opt in: it flashes a box on the screen
@unittest.skipUnless(os.name == "nt" and os.environ.get("ROLEKEEL_TEST_DIALOG"), "set ROLEKEEL_TEST_DIALOG=1 on Windows")
class RealConfirmationBox(unittest.TestCase):
    """The real box, answered by the test: it appears, "No" is preselected, and "No" means no."""

    def test_no_is_preselected_and_respected(self):
        import ctypes

        from rolekeel import window

        user32 = ctypes.windll.user32
        answers, seen = [], {}
        asking = threading.Thread(target=lambda: answers.append(window.confirm("Rolekeel test. Closes by itself.")),
                                  daemon=True)
        asking.start()
        for _ in range(300):
            handle = user32.FindWindowW("#32770", "Rolekeel: please confirm")
            if handle:
                seen["default"] = user32.SendMessageW(handle, 0x0400, 0, 0) & 0xFFFF  # DM_GETDEFID
                seen["topmost"] = bool(user32.GetWindowLongW(handle, -20) & 0x8)  # WS_EX_TOPMOST
                user32.PostMessageW(handle, 0x0111, 7, 0)  # the "No" button
                break
            time.sleep(0.02)
        asking.join(timeout=10)
        if not seen:
            self.skipTest("no desktop to show a box on")
        self.assertEqual((seen, answers), ({"default": 7, "topmost": True}, [False]))


class WhoMayAsk(Served):
    def test_data_needs_the_secret(self):
        for token in (None, "wrong"):
            self.assertEqual(self.request("GET", "/api/overview", token=token)[0], 401)
            self.assertEqual(self.request("POST", "/api/history/undo", body={}, token=token)[0], 401)
        self.assertEqual(self.request("GET", "/api/overview")[0], 200)

    def test_another_host_or_origin_is_refused(self):
        self.assertEqual(self.request("GET", "/api/overview", headers={"Host": "evil.example"})[0], 403)
        self.assertEqual(self.request("POST", "/api/history/undo", body={},
                                      headers={"Origin": "https://evil.example"})[0], 403)

    def test_only_json_changes_are_accepted(self):
        status = self.request("POST", "/api/vacancy/dismiss", body={"id": self.CHOSEN},
                              headers={"Content-Type": "text/plain"})[0]
        self.assertEqual(status, 415)

    def test_pages_carry_a_strict_policy_and_nothing_else_is_served(self):
        status, page, response = self.request("GET", "/", token=None)
        self.assertEqual(status, 200)
        self.assertIn("script-src 'self'", response.getheader("Content-Security-Policy"))
        self.assertNotIn(b"secret-token", page)
        for path in ("/../profile.toml", "/profile.toml", "/api/approve", "/static/../service.py"):
            self.assertEqual(self.request("GET", path)[0], 404, path)

    def test_nothing_submits_or_sends_and_submitted_needs_an_approval(self):
        self.assertFalse(any(word in route for route in (*server.POST, *server.OWN_WINDOW)
                             for word in ("apply", "send", "submit/")))
        status, reply, _ = self.request("POST", "/api/vacancy/submitted", body={"id": self.CHOSEN})
        self.assertEqual(status, 400)
        self.assertIn("approval", reply["error"])


class Approving(Served):
    def review(self):
        return self.request("GET", f"/api/vacancy/review?id={self.CHOSEN}")[1]

    def approve(self, body=None, origin=True, token="secret-token", **changes):
        review = self.review()
        body = body or {"id": self.CHOSEN, "digest": review["digest"], "word": "APPROVE",
                        "answers": {q["key"]: "checked it on the posting" for q in review["questions"]}, **changes}
        headers = {"Origin": f"http://127.0.0.1:{self.port}"} if origin is True else {"Origin": origin} if origin else {}
        return self.request("POST", "/api/vacancy/approve", body=body, headers=headers, token=token)[:2]

    def ledger(self):
        return storage.read_jsonl(self.ws.approvals_path)

    def test_a_reviewed_package_is_approved_once_confirmed(self):
        self.assertIn("cv.md", [d["name"] for d in self.review()["documents"]])
        self.assertEqual(self.approve()[0], 200)
        self.assertEqual(len(self.asked), 1)
        self.assertEqual((self.ledger()[-1]["via"], self.ledger()[-1]["simulated"]), ("window", False))
        self.assertTrue(self.review()["approved"])
        self.assertEqual(self.request("POST", "/api/vacancy/submitted", body={"id": self.CHOSEN})[0], 200)

    def test_refusals_never_reach_the_ledger(self):
        for name, result in {"another site": self.approve(origin="https://evil.example"),
                             "no origin": self.approve(origin=None),
                             "no secret": self.approve(token=None),
                             "no word": self.approve(word="approve"),
                             "another package": self.approve(digest="0" * 64)}.items():
            self.assertGreaterEqual(result[0], 400, name)
        self.assertEqual(self.asked, [])
        self.answer = False
        self.assertEqual(self.approve()[0], 400)
        self.assertEqual(len(self.asked), 1)
        self.assertEqual(self.ledger(), [])

    def test_a_change_after_the_review_voids_it(self):
        review = self.review()
        (self.ws.documents / self.CHOSEN / "cv.md").write_text("changed", encoding="utf-8")
        status, reply = self.approve(digest=review["digest"])
        self.assertEqual(status, 400)
        self.assertIn("changed", reply["error"])
        self.assertEqual(self.ledger(), [])

    def test_a_change_while_the_dialog_is_open_is_refused_by_the_engine(self):
        def change_then_agree(text):
            (self.ws.documents / self.CHOSEN / "cv.md").write_text("swapped", encoding="utf-8")
            return True

        self.app.confirm = change_then_agree
        self.assertEqual(self.approve()[0], 400)
        self.assertEqual(self.ledger(), [])

    def test_open_questions_must_be_answered_and_blockers_cannot_be(self):
        text = self.ws.profile_path.read_text(encoding="utf-8").replace('english = "b2"', 'english = "b1"')
        self.ws.profile_path.write_text(text.replace('work_authorisation = ["DE"]', "work_authorisation = []"),
                                        encoding="utf-8")
        self.assertTrue(self.review()["questions"])
        self.assertEqual(self.approve(answers={})[0], 400)
        self.assertEqual(self.ledger(), [])
        self.ws.profile_path.write_text(text + '\n[exclude]\nemployers = ["Lumen Harbor Analytics (fictional)"]\n',
                                        encoding="utf-8")
        self.assertTrue(self.review()["blockers"])
        self.assertEqual(self.approve()[0], 400)
        self.assertEqual(self.ledger(), [])

    def test_a_request_cannot_ask_for_a_simulated_approval(self):
        self.assertEqual(self.approve(simulated=True)[0], 200)
        self.assertFalse(self.ledger()[-1]["simulated"])

    def test_opening_documents_uses_the_workspace_folder_only(self):
        headers = {"Origin": f"http://127.0.0.1:{self.port}"}
        self.assertEqual(self.request("POST", "/api/vacancy/open", body={"id": "../.."}, headers=headers)[0], 400)
        self.assertEqual(self.request("POST", "/api/vacancy/open", body={"id": self.CHOSEN}, headers=headers)[0], 200)
        self.assertEqual(self.opened, [self.ws.documents / self.CHOSEN])


class WhatItDoes(Served):
    def test_screens_work_on_the_demo(self):
        for path in ("overview", "shortlist", "vacancies", "applications", "stats", "profile", "setup", "sources"):
            status, reply, _ = self.request("GET", f"/api/{path}")
            self.assertEqual(status, 200, (path, reply))
        status, detail, _ = self.request("GET", f"/api/vacancy?id={self.CHOSEN}")
        self.assertEqual((status, detail["decision"]), (200, "ELIGIBLE"))
        self.assertEqual(self.request("GET", "/api/vacancy?id=../profile")[0], 400)

    def test_a_vacancy_and_its_document_can_be_added(self):
        status, reply, _ = self.request("POST", "/api/vacancy/add",
                                        body={"company": "Acme", "title": "Analyst", "description": "English."})
        self.assertEqual(status, 200, reply)
        upload = {"id": reply["id"], "name": "cv.md", "content": base64.b64encode(b"Skills\n").decode()}
        self.assertEqual(self.request("POST", "/api/vacancy/document", body=upload)[0], 200)
        for name in ("../../profile.toml", "x.exe", ".hidden.md"):
            status = self.request("POST", "/api/vacancy/document", body={**upload, "name": name})[0]
            self.assertEqual(status, 400, name)
        self.assertTrue(self.ws.profile_path.read_text(encoding="utf-8").startswith("#"))

    def test_an_invalid_setting_is_not_saved(self):
        before = self.ws.profile_path.read_text(encoding="utf-8")
        status, reply, _ = self.request("POST", "/api/profile", body={"text": "nmae = 'x'\n"})
        self.assertEqual(status, 400)
        self.assertIn("unknown entry", reply["error"])
        self.assertEqual(self.ws.profile_path.read_text(encoding="utf-8"), before)
        self.assertEqual(self.request("POST", "/api/sources", body={"text": "[[source]]\nkind='x'\n"})[0], 400)
        self.assertFalse((self.ws.root / "sources.toml").exists())


class Ports(WorkspaceCase):
    def test_a_second_window_gets_its_own_port(self):
        first = server.create(self.ws)
        self.addCleanup(first.server_close)
        second = server.create(self.ws)
        self.addCleanup(second.server_close)
        self.assertNotEqual(first.server_address[1], second.server_address[1])


class GuidedSetup(WorkspaceCase):
    def test_setup_fills_a_new_profile_and_keeps_other_settings(self):
        ws = Workspace.create(self.tmp / "new")
        self.assertFalse(service.overview(ws)["profile_filled"])
        text = ws.profile_path.read_text(encoding="utf-8").replace('employers = []', 'employers = ["Never Co"]')
        storage.write_text(ws.profile_path, text)
        values = {**service.setup_values(ws), "name": 'Ana "A" Example', "country": "DE", "years_experience": "2",
                  "skills": ["SQL", " "], "languages": {"English": "C1"}, "work_authorisation": ["DE"]}
        service.save_setup(ws, values)
        profile = ws.profile()
        self.assertEqual((profile["name"], profile["skills"], profile["languages"]),
                         ('Ana "A" Example', ["SQL"], {"english": "c1"}))
        self.assertEqual(profile["exclude"]["employers"], ["Never Co"])
        self.assertTrue((ws.root / "profile.toml.bak").is_file())
        self.assertTrue(service.overview(ws)["profile_filled"])


if __name__ == "__main__":
    unittest.main()


class Forms(Served):
    def post(self, path, **body):
        return self.request("POST", path, body=body)[:2]

    def get(self, path):
        return self.request("GET", path)[1]

    def test_sources_are_added_from_a_pasted_address_and_removed(self):
        status, found = self.post("/api/sources/detect", address="https://boards.greenhouse.io/examplecorp/jobs/1")
        self.assertEqual(status, 200)
        self.assertIn("one request per search", found.pop("notice"))  # the terms notice for this kind of page
        self.assertEqual(found, {"kind": "greenhouse", "board": "examplecorp"})
        self.assertEqual(self.post("/api/sources/detect", address="https://www.linkedin.com/jobs")[0], 400)
        lanes = [{"name": "main", "titles": ["analyst"]}]
        self.assertEqual(self.post("/api/sources/form", sources=[found], lanes=lanes)[0], 200)
        saved = self.get("/api/sources/form")
        self.assertEqual((saved["sources"], saved["lanes"]), ([found], lanes))
        self.assertEqual(self.post("/api/sources/form", sources=[{"kind": "nonsense", "board": "x"}])[0], 400)
        self.assertEqual(self.get("/api/sources/form")["sources"], [found])
        self.assertEqual(self.post("/api/sources/form", sources=[], lanes=[])[0], 200)
        self.assertEqual(self.get("/api/sources/form")["sources"], [])

    def test_a_posting_is_read_and_the_guide_answers_without_any_request(self):
        status, found = self.post("/api/vacancy/read", text="Company: Example School\nTeacher of Maths\nTeach maths.")
        self.assertEqual((status, found["fields"]["title"], found["missing"]), (200, "Teacher of Maths", []))
        self.assertEqual(self.post("/api/vacancy/read", text="")[0], 400)
        guide = self.get("/api/sources/guide?country=IE&profession=nurse")
        self.assertIn("nmbi", [e["id"] for e in guide["sections"][0]["links"]])
        self.assertIn("guide", self.get("/api/sources/overview"))

    def test_facts_are_saved_from_a_form_and_a_bad_one_changes_nothing(self):
        fact = {"kind": "skill", "name": 'SQL "reporting"', "status": "confirmed", "details": ["weekly report"]}
        self.assertEqual(self.post("/api/facts/form", facts=[fact])[0], 200)
        self.assertEqual(self.get("/api/facts/form")["facts"][0]["name"], 'SQL "reporting"')
        before = self.ws.facts_path.read_bytes()
        self.assertEqual(self.post("/api/facts/form", facts=[{"kind": "skill"}])[0], 400)
        self.assertEqual(self.ws.facts_path.read_bytes(), before)

    def test_an_evidence_file_makes_a_fact_verifiable(self):
        content = base64.b64encode(b"certificate").decode()
        status, saved = self.post("/api/facts/evidence", name="..\\..\\cert.pdf", content=content)
        self.assertEqual((status, saved), (200, {"evidence": "evidence/cert.pdf"}))
        self.assertEqual(self.post("/api/facts/evidence", name="cert.pdf", content=content)[0], 400)
        self.assertEqual(self.post("/api/facts/evidence", name="run.exe", content=content)[0], 400)
        fact = {"kind": "skill", "name": "SQL", "status": "verified", "evidence": saved["evidence"]}
        self.assertEqual(self.post("/api/facts/form", facts=[fact])[0], 200)

    def test_setup_keeps_what_the_form_does_not_send(self):
        values = self.get("/api/setup")
        self.assertEqual(self.post("/api/setup", **{**values, "search_countries": ["DE"],
                                                    "exclude_titles": ["night shift"]})[0], 200)
        values = self.get("/api/setup")
        del values["exclude_titles"]
        self.assertEqual(self.post("/api/setup", **values)[0], 200)
        self.assertEqual(self.get("/api/setup")["exclude_titles"], ["night shift"])

    def test_the_review_shows_each_document_as_text(self):
        documents = self.request("GET", f"/api/vacancy/review?id={self.CHOSEN}")[1]["documents"]
        self.assertTrue(documents)
        self.assertTrue(all(isinstance(d["text"], str) and isinstance(d["note"], str) for d in documents))

    def test_a_vacancy_is_corrected_dismissed_and_restored(self):
        status, _ = self.post("/api/vacancy/edit", id=self.CHOSEN, country="DE", remote_countries=["DE", "AT"],
                              sponsorship="not_offered")
        self.assertEqual(status, 200)
        vacancy = self.ws.vacancy(self.CHOSEN)
        self.assertEqual((vacancy["remote_countries"], vacancy["sponsorship"]), (["DE", "AT"], "not_offered"))
        self.assertEqual(self.post("/api/vacancy/edit", id=self.CHOSEN, country="Germany please")[0], 400)
        self.assertEqual(self.post("/api/vacancy/edit", id=self.CHOSEN, title=" ")[0], 400)
        self.assertEqual(self.post("/api/vacancy/dismiss", id=self.CHOSEN)[0], 200)
        self.assertEqual(self.post("/api/vacancy/restore", id=self.CHOSEN)[0], 200)
        self.assertNotIn("dismissed", discovery.load(self.ws)["vacancies"].get(self.CHOSEN, {}))


class Machine(Served):
    def test_a_scheduled_task_needs_this_window_and_a_confirmation(self):
        self.assertEqual(self.request("POST", "/api/schedule/install", body={"time": "08:00"})[0], 403)
        self.answer = False
        self.assertEqual(self.own("/api/schedule/install", {"time": "08:00"})[0], 400)
        self.assertEqual(self.commands, [])
        self.assertEqual(self.own("/api/schedule/install", {"time": "25:99"})[0], 400)
        self.assertEqual(len(self.asked), 1)

    def test_discovery_runs_in_the_background_and_reports_progress(self):
        feed = self.ws.root / "jobs.json"
        feed.write_text(json.dumps([{"company": "Example", "title": "Analyst", "description": "Reports."}]),
                        encoding="utf-8")
        (self.ws.root / "sources.toml").write_text(f'[[source]]\nkind = "file"\nboard = {json.dumps(str(feed))}\n',
                                                   encoding="utf-8")
        self.assertEqual(self.request("POST", "/api/discovery/start", body={})[0], 200)
        for _ in range(500):
            state = self.request("GET", "/api/discovery/status")[1]
            if not state["running"]:
                break
            time.sleep(0.02)
        self.assertEqual((state["running"], state["error"], state["done"], len(state["sources"])), (False, "", 1, 1))

    def test_the_mail_password_is_not_kept(self):
        status, reply = self.own("/api/mail/check", {"host": "imap.example.org", "user": "a@example.org",
                                                     "password": "app-password-123"})
        self.assertNotEqual(status, 200)
        self.assertNotIn("app-password-123", json.dumps(reply))
        for path in self.ws.root.rglob("*"):
            if path.is_file():
                self.assertNotIn(b"app-password-123", path.read_bytes(), path.name)

    def test_the_window_can_be_closed_from_itself_only(self):
        self.assertEqual(self.request("POST", "/api/quit", body={})[0], 403)
