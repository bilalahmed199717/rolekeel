"""The local server behind the desktop window: who may talk to it, and what it can and cannot do."""
import base64
import http.client
import json
import threading
import unittest

from helpers import WorkspaceCase

from rolekeel import server, service, storage
from rolekeel.workspace import Workspace


class Served(WorkspaceCase):
    def setUp(self):
        super().setUp()
        self.app = server.create(self.ws, port=0, token="secret-token", report=lambda text: None)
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

    def test_there_is_no_way_to_approve(self):
        for path in ("/api/approve", "/api/vacancy/approve"):
            self.assertEqual(self.request("POST", path, body={"id": self.CHOSEN})[0], 404)
        self.assertFalse(any("approv" in route for route in server.POST))
        status, reply, _ = self.request("POST", "/api/vacancy/submitted", body={"id": self.CHOSEN})
        self.assertEqual(status, 400)
        self.assertIn("approval", reply["error"])


class WhatItDoes(Served):
    def test_screens_work_on_the_demo(self):
        for path in ("overview", "shortlist", "vacancies", "applications", "stats", "profile", "setup", "sources"):
            status, reply, _ = self.request("GET", f"/api/{path}")
            self.assertEqual(status, 200, (path, reply))
        status, detail, _ = self.request("GET", f"/api/vacancy?id={self.CHOSEN}")
        self.assertEqual((status, detail["decision"]), (200, "ELIGIBLE"))
        self.assertTrue(detail["approve_command"].startswith("rolekeel approve "))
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
