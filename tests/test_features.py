"""CV drafts, skill gaps, read-only mail and scheduling: what each does, and what it must never do."""
import base64
import contextlib
import io
import os
import subprocess
import sys
import tempfile
import time
import types
import unittest
import zipfile
from datetime import date
from email.message import EmailMessage
from pathlib import Path
from unittest import mock
from xml.dom.minidom import parseString

from helpers import REPO, WorkspaceCase

from rolekeel import cli, cvgen, facts, mail, schedule, server, service, skills, storage, tracker, window
from rolekeel.schema import WorkspaceError
from test_app import Served


def message(subject, body, sender="Talent <jobs@example.com>", when="Mon, 07 Dec 2026 10:00:00 +0100"):
    item = EmailMessage()
    item["From"], item["Subject"], item["Date"] = sender, subject, when
    item.set_content(body)
    return item


def run_cli(ws, *arguments):
    output = io.StringIO()
    with contextlib.redirect_stdout(output), contextlib.redirect_stderr(output):
        code = cli.main(["--workspace", str(ws.root), *arguments])
    return code, output.getvalue()


class CvDraft(WorkspaceCase):
    def test_only_recorded_facts_appear(self):
        facts_text = storage.read_user_text(self.ws.facts_path)
        storage.write_text(self.ws.facts_path, facts_text + '\n[[fact]]\nkind = "skill"\nname = "Kubernetes"\n'
                                                            'status = "unsupported"\n')
        draft = cvgen.build(self.ws, self.CHOSEN)
        text = cvgen.markdown(draft)
        self.assertNotIn("Kubernetes", text)
        self.assertIn("Kubernetes", draft["excluded"])
        self.assertIn("Built a weekly sales dashboard in Power BI.", text)
        self.assertNotIn("**English", text)

    def test_the_document_is_valid_and_never_overwritten_unasked(self):
        result = cvgen.write(self.ws, self.CHOSEN)
        path = self.ws.root / result["file"]
        with zipfile.ZipFile(path) as archive:
            for name in archive.namelist():
                parseString(archive.read(name))
        self.assertEqual(result["check"]["problems"], [])
        path.write_bytes(b"my edits")
        with self.assertRaises(WorkspaceError):
            cvgen.write(self.ws, self.CHOSEN)
        self.assertEqual(path.read_bytes(), b"my edits")
        cvgen.write(self.ws, self.CHOSEN, replace=True)
        self.assertNotEqual(path.read_bytes(), b"my edits")

    def test_without_facts_there_is_no_draft_and_a_start_never_overwrites(self):
        self.ws.facts_path.unlink()
        with self.assertRaises(WorkspaceError):
            cvgen.build(self.ws, self.CHOSEN)
        self.assertGreater(facts.starter(self.ws), 0)
        self.assertTrue(cvgen.build(self.ws, self.CHOSEN)["sections"])
        with self.assertRaises(WorkspaceError):
            facts.starter(self.ws)


class SkillGaps(WorkspaceCase):
    def test_a_missing_skill_is_counted_and_preferred_is_kept_apart(self):
        service.add_vacancy(self.ws, {"company": "Acme", "title": "Analyst",
                                      "description": "You use Tableau daily. English. Docker is a plus."})
        data = skills.gaps(self.ws)
        rows = {row["skill"]: row for row in data["missing"]}
        self.assertEqual((rows["Tableau"]["postings"], rows["Docker"]["postings"], rows["Docker"]["as_preferred"]), (1, 0, 1))
        self.assertNotIn("Python", rows)

    def test_short_names_are_not_read_out_of_ordinary_words(self):
        words = {"R": ["R"], "Go": ["Go"]}
        self.assertEqual(skills.mentioned("We go further for our team.", words), [])
        self.assertEqual(skills.mentioned("Experience with R and Go.", words), ["R", "Go"])


class Mail(WorkspaceCase):
    def setUp(self):
        super().setUp()
        tracker.save(self.ws, self.ws.vacancy(self.CHOSEN), "applied", on="2026-12-01")
        self.company = self.ws.vacancy(self.CHOSEN)["company"].replace(" (fictional)", "")

    def test_kinds(self):
        for text, kind in (
                ("Unfortunately we will not be moving forward with your application.", "rejected"),
                ("Leider müssen wir Ihnen eine Absage erteilen.", "rejected"),
                ("We would like to invite you to an interview next week.", "interview"),
                ("Please complete the online test by Friday. Complete the assessment here.", "assessment"),
                ("Thank you for your application.", "received"),
                ("If you are selected, we will invite you to an interview.", ""),
                ("Our newsletter: ten interview tips.", "")):
            self.assertEqual(mail.classify(text), kind, text)

    def test_suggestions_change_nothing(self):
        before = self.ws.tracker_path.read_bytes()
        found, counts = mail.suggestions(self.ws, [
            message(f"Your application at {self.company}", "We would like to invite you to an interview."),
            message("Update", "Unfortunately we will not be moving forward.", sender="x@example.org")])
        self.assertEqual([(s["id"], s["suggested"]) for s in found], [(self.CHOSEN, "interview")])
        self.assertEqual((counts["read"], counts["ambiguous"]), (2, 1))
        self.assertEqual(self.ws.tracker_path.read_bytes(), before)

    def test_saved_files_and_the_command_line(self):
        folder = self.tmp / "mail"
        folder.mkdir()
        item = message(f"{self.company}: your application", "Unfortunately we will not be moving forward.")
        (folder / "one.eml").write_bytes(item.as_bytes())
        code, output = run_cli(self.ws, "mail", str(folder))
        self.assertEqual(code, 0, output)
        self.assertIn("applied -> rejected?", output)
        self.assertIn("Nothing was changed", output)

    def test_the_mailbox_is_opened_read_only_and_nothing_is_marked(self):
        calls = []
        raw = message("Hello", "Thank you for your application.").as_bytes()

        class Server:
            def __init__(self, host):
                calls.append(("connect", host))

            def login(self, user, password):
                calls.append(("login", user))

            def select(self, box, readonly=False):
                calls.append(("select", box, readonly))
                return "OK", [b"1"]

            def search(self, charset, *criteria):
                calls.append(("search", *criteria))
                return "OK", [b"7"]

            def fetch(self, number, what):
                calls.append(("fetch", what))
                if "SIZE" in what:
                    return "OK", [b"7 (RFC822.SIZE %d)" % len(raw)]
                return "OK", [(b"7 (BODY[] {n}", raw), b")"]

            def logout(self):
                calls.append(("logout",))

        found = list(mail.read_imap("imap.example", "me@example.com", "pw", days=7, connect=Server,
                                    today=date(2026, 12, 8)))
        self.assertEqual(len(found), 1)
        self.assertIn(("select", "INBOX", True), calls)
        self.assertIn(("search", "SINCE", "01-Dec-2026"), calls)
        self.assertEqual([c[1] for c in calls if c[0] == "fetch"], ["(RFC822.SIZE)", "(BODY.PEEK[])"])
        self.assertEqual(calls[-1], ("logout",))


class Scheduling(WorkspaceCase):
    def test_showing_registers_nothing_and_the_time_is_checked(self):
        with mock.patch("subprocess.run") as run:
            self.assertTrue(schedule.describe(self.ws, "07:30"))
            run.assert_not_called()
        for bad in ("7:30", "25:00", "08:00 & calc"):
            with self.assertRaises(WorkspaceError):
                schedule.describe(self.ws, bad)

    @unittest.skipUnless(os.name == "nt", "Task Scheduler is Windows only")
    def test_install_and_remove_name_the_same_task(self):
        calls = []

        def run(arguments, **_):
            calls.append(arguments)
            return types.SimpleNamespace(returncode=0, stdout="", stderr="")

        with mock.patch.object(schedule, "installed_package", return_value=True), \
                mock.patch.object(schedule, "command", return_value=["pythonw", "-m", "rolekeel", "daily", "--save"]):
            schedule.install(self.ws, "08:15", run=run)
        schedule.remove(self.ws, run=run)
        name = schedule.task_name(self.ws)
        self.assertEqual([c[1] for c in calls], ["/Create", "/Delete"])
        self.assertTrue(all(name in c for c in calls))

    def test_a_saved_daily_run_leaves_a_report(self):
        code, output = run_cli(self.ws, "daily", "--offline", "--save")
        self.assertEqual(code, 0, output)
        report = self.ws.root / "reports" / f"daily-{date.today().isoformat()}.txt"
        self.assertIn("Shortlist", report.read_text(encoding="utf-8"))


class SingleFile(unittest.TestCase):
    def test_the_one_file_build_runs_with_its_packaged_examples(self):
        with tempfile.TemporaryDirectory() as folder:
            built = subprocess.run([sys.executable, str(REPO / "scripts" / "build_app.py"), folder],
                                   capture_output=True, text=True, check=True).stdout.strip()
            create = ("import sys; sys.path.insert(0, sys.argv[1]); from rolekeel.workspace import Workspace; "
                      "Workspace.create(sys.argv[2], demo=True)")
            workspace = str(Path(folder) / "ws")
            subprocess.run([sys.executable, "-I", "-B", "-c", create, built, workspace], check=True)
            done = subprocess.run([sys.executable, "-I", "-B", built, "--workspace", workspace, "cv", "data-analyst-lumen"],
                                  capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(done.returncode, 0, done.stderr)
            self.assertTrue((Path(workspace) / "documents" / "data-analyst-lumen" / "cv-draft.docx").is_file())


class WindowStart(unittest.TestCase):
    def test_an_error_without_a_console_is_shown(self):
        def failing(arguments):
            self.assertEqual(arguments, ["app", "--quit-when-closed"])
            print("error: broken workspace", file=sys.stderr)
            return 2

        with mock.patch.object(cli, "main", failing), mock.patch.object(window, "_tell") as tell:
            self.assertEqual(window.main(), 2)
        tell.assert_called_once_with("error: broken workspace")


class ClosingItself(Served):
    def test_the_server_stops_once_the_window_is_gone_but_not_while_it_calls(self):
        # a tick of 0.3 s: a sleep over three ticks counts as "the computer slept", which a busy runner reached at 0.05
        watcher = server.stop_when_unused(self.app, minutes=0.01, pause=0.3)
        for _ in range(6):
            time.sleep(0.2)
            self.assertEqual(self.request("GET", "/api/ping")[0], 200)
        self.assertTrue(watcher.is_alive())
        watcher.join(timeout=10)
        self.assertFalse(watcher.is_alive())


class NewScreens(Served):
    def test_skills_cv_facts_schedule_and_mail(self):
        for path in ("skills", "facts", "schedule"):
            status, reply, _ = self.request("GET", f"/api/{path}")
            self.assertEqual(status, 200, (path, reply))
        status, reply, _ = self.request("POST", "/api/vacancy/cv", body={"id": self.CHOSEN})
        self.assertEqual(status, 200, reply)
        self.assertTrue(reply["file"].endswith("cv-draft.docx"))
        self.assertEqual(self.request("POST", "/api/vacancy/cv", body={"id": "../x"})[0], 400)
        status, reply, _ = self.request("POST", "/api/mail/suggest", body={
            "name": "a.eml", "content": base64.b64encode(message("Hi", "Hello").as_bytes()).decode()})
        self.assertEqual((status, reply["counts"]["read"]), (200, 1))
        self.assertEqual(self.request("POST", "/api/mail/suggest", body={"name": "a.exe", "content": ""})[0], 400)

    def test_saving_facts_never_touches_evidence_files(self):
        proof = self.ws.root / "evidence" / "degree.pdf"
        proof.parent.mkdir()
        outside = self.tmp / "outside.txt"
        for evidence in (proof.resolve(), "evidence/degree.pdf", outside):
            proof.write_bytes(b"the real certificate")
            outside.write_bytes(b"not yours to change")
            text = ('[[fact]]\nkind = "education"\nname = "BSc"\nstatus = "verified"\n'
                    f"evidence = '{evidence}'\n")
            status = self.request("POST", "/api/facts", body={"text": text})[0]
            self.assertEqual(status, 400 if evidence == outside else 200, evidence)
            self.assertEqual(proof.read_bytes(), b"the real certificate")
            self.assertEqual(outside.read_bytes(), b"not yours to change")

    def test_invalid_facts_are_not_saved(self):
        before = self.ws.facts_path.read_bytes()
        status = self.request("POST", "/api/facts", body={"text": '[[fact]]\nkind = "skill"\n'})[0]
        self.assertEqual(status, 400)
        self.assertEqual(self.ws.facts_path.read_bytes(), before)
        current = self.request("GET", "/api/facts")[1]["text"]
        self.assertEqual(self.request("POST", "/api/facts", body={"text": current})[0], 200)


if __name__ == "__main__":
    unittest.main()
