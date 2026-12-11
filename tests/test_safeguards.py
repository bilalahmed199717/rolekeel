"""Approval, document, storage and workspace safeguards."""
import io
import threading
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest import mock

from helpers import REPO, WorkspaceCase, without_sandbox

from rolekeel import approvals, cli, documents, duplicates, storage, tracker
from rolekeel.workspace import Workspace, WorkspaceError


def run_cli(*argv):
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = cli.main(list(argv))
    return code, out.getvalue(), err.getvalue()


class RealWorkspaceApproval(WorkspaceCase):
    """A normal (non-demo) workspace, where nothing may be simulated."""

    DEMO = False

    def setUp(self):
        super().setUp()
        self.ws.add_vacancy("v1", {"company": "Acme", "title": "Analyst", "country": "DE", "description": "English."})
        self.cv = self.ws.documents / "v1" / "cv.md"
        storage.write_text(self.cv, "Mira Solberg\nmira.solberg@example.com\nPython\n")

    def approve(self):
        approvals.approve(self.ws, "v1", approvals.review(self.ws, "v1")["line"])

    def test_the_unchanged_demo_person_cannot_be_approved(self):
        text = self.ws.profile_path.read_text().replace("Jonas Testfall", "Mira Solberg")
        storage.write_text(self.ws.profile_path, text)
        self.assertIn("fictional demo person", " ".join(approvals.review(self.ws, "v1")["blockers"]))

    def test_simulated_approval_is_refused(self):
        with self.assertRaises(WorkspaceError):
            approvals.approve(self.ws, "v1", "x", simulated=True)

    def test_a_forged_simulated_record_does_not_count(self):
        storage.append_jsonl(self.ws.approvals_path, {"kind": "approval", "vacancy": "v1", "simulated": True,
                                                      "digest": approvals.digest(self.ws, "v1")})
        with self.assertRaises(WorkspaceError):
            approvals.record_submitted(self.ws, "v1")

    def test_wrong_line_approves_nothing(self):
        for line in ("yes", "APPROVE v1", "APPROVE v1 000000000000"):
            with self.assertRaises(WorkspaceError):
                approvals.approve(self.ws, "v1", line)
        self.assertEqual(storage.read_jsonl(self.ws.approvals_path), [])

    def test_one_approval_records_one_submission(self):
        self.approve()
        approvals.record_submitted(self.ws, "v1")
        self.assertEqual(tracker.records(self.ws)[0]["status"], "applied")
        with self.assertRaises(WorkspaceError):
            approvals.record_submitted(self.ws, "v1")

    def test_an_approval_counts_only_for_the_exact_approved_content(self):
        original = self.cv.read_bytes()
        self.approve()
        self.cv.write_bytes(original + b"changed")
        with self.assertRaises(WorkspaceError):
            approvals.record_submitted(self.ws, "v1")
        self.cv.write_bytes(original)  # byte-identical again, so it is the approved package
        approvals.record_submitted(self.ws, "v1")

    def test_any_change_needs_a_new_approval(self):
        changes = (lambda: storage.write_text(self.cv, self.cv.read_text() + "more\n"),
                   lambda: storage.write_text(self.cv.with_name("extra.md"), "new file\n"),
                   lambda: storage.write_text(self.ws.profile_path, self.ws.profile_path.read_text() + "\n# edit\n"))
        for change in changes:
            self.approve()
            change()
            with self.assertRaises(WorkspaceError):
                approvals.record_submitted(self.ws, "v1")

    def test_approve_command_refuses_without_a_terminal(self):
        with mock.patch("sys.stdin", io.StringIO(approvals.review(self.ws, "v1")["line"] + "\n")):
            code, _, err = run_cli("approve", "v1", "-w", str(self.ws.root))
        self.assertEqual(code, 2)
        self.assertIn("interactive terminal", err)
        self.assertEqual(storage.read_jsonl(self.ws.approvals_path), [])

    def test_approve_command_records_what_a_person_types_at_a_terminal(self):
        line = approvals.review(self.ws, "v1")["line"]

        class Terminal(io.StringIO):
            def isatty(self):
                return True

        screen = Terminal()
        with mock.patch("sys.stdin", Terminal()), mock.patch("builtins.input", return_value=line), redirect_stdout(screen):
            code = cli.main(["approve", "v1", "-w", str(self.ws.root)])
        self.assertEqual(code, 0)
        self.assertIn("Approved.", screen.getvalue())
        self.assertEqual([r["simulated"] for r in storage.read_jsonl(self.ws.approvals_path)], [False])

    def test_status_command_cannot_mark_applied(self):
        with self.assertRaises(SystemExit):
            run_cli("status", "v1", "applied", "-w", str(self.ws.root))

    def test_document_problems_stop_approval(self):
        for text, expected in (("write to other@elsewhere.example\n", "does not match"),
                               ("+49 170 1234567\n", "phone number"),
                               ("Dear [company name]\n", "placeholder"),
                               ("I use Tableau daily\n", "never_claim")):
            with self.subTest(expected=expected):
                storage.write_text(self.cv, text)
                result = documents.check(self.ws, "v1", self.ws.profile())
                self.assertIn(expected, " ".join(result["problems"]))
                with self.assertRaises(WorkspaceError):
                    approvals.approve(self.ws, "v1", approvals.review(self.ws, "v1")["line"])

    def test_unreadable_tracker_blocks_approval_and_is_not_overwritten(self):
        storage.write_text(self.ws.tracker_path, "{broken")
        self.assertIn("unreadable", " ".join(approvals.review(self.ws, "v1")["blockers"]))
        with self.assertRaises(WorkspaceError):
            tracker.save(self.ws, self.ws.vacancy("v1"), "seen")
        self.assertEqual(self.ws.tracker_path.read_text(), "{broken")


class Boundaries(WorkspaceCase):
    def test_blocked_and_rejected_vacancies_are_not_approvable(self):
        for vacancy_id in ("reporting-nordwind", "bi-developer-brightmoor"):
            self.assertTrue(approvals.review(self.ws, vacancy_id)["blockers"], vacancy_id)

    def test_ids_cannot_escape_the_workspace(self):
        for bad in ("../x", "a/b", "A", "", ".hidden", "x" * 70):
            with self.assertRaises(WorkspaceError):
                self.ws.vacancy(bad)

    def test_personal_workspace_inside_the_source_tree_is_refused(self):
        target = REPO / "my-data-should-never-be-here"
        with without_sandbox(), self.assertRaisesRegex(WorkspaceError, "source folder"):
            Workspace.create(target)
        self.assertFalse(target.exists())

    def test_demo_workspace_inside_the_source_tree_is_refused_too(self):
        target = REPO / "my-data-demo-should-never-be-here"
        with without_sandbox():
            with self.assertRaisesRegex(WorkspaceError, "source folder"):
                Workspace.create(target, demo=True)
            with self.assertRaisesRegex(WorkspaceError, "source folder"):
                Workspace.open(target)
        self.assertFalse(target.exists())

    def test_existing_data_is_never_overwritten(self):
        with self.assertRaises(WorkspaceError):
            Workspace.create(self.ws.root)
        with self.assertRaises(WorkspaceError):
            self.ws.add_vacancy(self.CHOSEN, {"company": "a", "title": "b", "description": "c"})

    def test_output_shows_no_absolute_paths(self):
        code, out, err = run_cli("review", self.CHOSEN, "-w", str(self.ws.root))
        self.assertEqual(code, 0)
        # only the command the person is asked to type repeats the folder they chose
        shown = "\n".join(row for row in (out + err).splitlines() if "--workspace" not in row)
        self.assertNotIn(str(self.tmp), shown)

    def test_workspace_option_works_before_or_after_the_command(self):
        for argv in (("-w", str(self.ws.root), "list"), ("list", "-w", str(self.ws.root))):
            code, out, _ = run_cli(*argv)
            self.assertEqual(code, 0)
            self.assertIn("data-analyst-lumen", out)

    def test_list_shows_an_earlier_rejection(self):
        _, out, _ = run_cli("list", "-w", str(self.ws.root))
        line = next(row for row in out.splitlines() if row.startswith("bi-developer-brightmoor"))
        self.assertIn("PREVIOUSLY_REJECTED", line)

    def test_review_shows_stored_advice_and_a_complete_approve_command(self):
        storage.write_json(self.ws.assessments / f"{self.CHOSEN}.json",
                           {"source": "test", "fit": "strong", "summary": "Advice text."})
        _, out, _ = run_cli("review", self.CHOSEN, "-w", str(self.ws.root))
        self.assertIn("Advice text.", out)
        self.assertIn(f'--workspace "{self.ws.root}"', out)

    def test_demo_runs_and_sends_nothing(self):
        with mock.patch("socket.socket.connect", side_effect=AssertionError("network used")):
            code, out, _ = run_cli("demo", "-w", str(self.tmp / "demo"))
        self.assertEqual(code, 0)
        for expected in ("Refused: there is no approval", "reply rejected", "the package changed", "ALREADY_APPLIED"):
            self.assertIn(expected, out)
        lines = [row.strip() for row in out.splitlines() if row.strip().startswith("APPROVE ")]
        self.assertEqual(len(set(lines)), 2, "the changed package needs its own approval line")


class NewUserMistakes(WorkspaceCase):
    """Each case was found by trying the tool as a new user."""

    DEMO = False

    def setUp(self):
        super().setUp()
        self.ws.add_vacancy("v1", {"company": "Acme", "title": "Analyst", "country": "DE", "description": "English."})
        self.cv = self.ws.documents / "v1" / "cv.md"

    def problems(self):
        return " ".join(documents.check(self.ws, "v1", self.ws.profile())["problems"])

    def test_different_query_parameters_are_different_vacancies(self):
        first = {"company": "Acme", "title": "Analyst", "url": "https://jobs.example.com/view?jk=aaa111"}
        for other in ("view?jk=bbb222", "view?vacancy=222"):
            second = {"company": "Other", "title": "Cook", "url": "https://jobs.example.com/" + other}
            self.assertEqual(duplicates.compare(second, first)[0], None)
        tracked = {"company": "Acme", "title": "Analyst", "url": first["url"] + "&utm_source=x&ref=y"}
        self.assertEqual(duplicates.compare(tracked, first)[0], "definitive")

    def test_an_outcome_cannot_be_reset_to_seen(self):
        tracker.save(self.ws, self.ws.vacancy("v1"), "interview")
        with self.assertRaises(WorkspaceError):
            tracker.save(self.ws, self.ws.vacancy("v1"), "seen")
        self.assertEqual(tracker.records(self.ws)[0]["status"], "interview")

    def test_utf16_documents_are_not_silently_passed(self):
        self.cv.write_text("TODO other@elsewhere.example", encoding="utf-16")
        self.assertIn("UTF-8", self.problems())

    def test_empty_and_system_files_are_not_a_package(self):
        storage.write_text(self.cv, "")
        (self.cv.parent / "desktop.ini").write_text("[x]")
        self.assertIn("No documents", self.problems())

    def test_correct_phone_followed_by_years_or_repeated_on_lines(self):
        storage.write_text(self.cv, "+49 30 000000 (2019-2023)\n+49 (30) 000000\n0049 30 000000\n")
        self.assertNotIn("phone", self.problems())

    def test_misspelt_or_mistyped_profile_entries_are_errors(self):
        original = self.ws.profile_path.read_text()
        for old, new in (("never_claim =", "never_claims ="), ("work_authorisation =", "work_authorization ="),
                         ('skills = ["Python", "SQL", "Excel", "Power BI", "Git"]', 'skills = "SQL"'),
                         ("years_experience = 1.0", 'years_experience = "3 years"')):
            storage.write_text(self.ws.profile_path, original.replace(old, new))
            with self.subTest(new=new), self.assertRaises(WorkspaceError):
                self.ws.profile()
        with self.assertRaises(WorkspaceError):
            self.ws.add_vacancy("v2", {"company": "a", "title": "b", "description": "c", "required_skills": "SQL"})

    def test_unreadable_input_names_the_file(self):
        bad = self.tmp / "vacancy.json"
        storage.write_text(bad, '{"company": "a",\n "description": "two\nlines"}')
        code, _, err = run_cli("add", "v3", str(bad), "-w", str(self.ws.root))
        self.assertEqual(code, 2)
        self.assertIn("vacancy.json is not valid JSON", err)
        code, _, err = run_cli("add", "v3", str(self.tmp / "missing.json"), "-w", str(self.ws.root))
        self.assertIn("missing.json", err)


class Storage(WorkspaceCase):
    def test_failed_write_keeps_the_old_file(self):
        path = self.tmp / "f.txt"
        storage.write_text(path, "old")
        with mock.patch("os.replace", side_effect=OSError("disk")):
            with self.assertRaises(OSError):
                storage.write_text(path, "new")
        self.assertEqual(path.read_text(), "old")
        self.assertEqual(list(self.tmp.glob("*.tmp")), [])

    def test_lock_is_exclusive(self):
        path, results = self.tmp / "state", []

        def second():
            try:
                with storage.locked(path, timeout=0.1):
                    results.append("acquired")
            except PermissionError:
                results.append("busy")

        with storage.locked(path):
            thread = threading.Thread(target=second)
            thread.start()
            thread.join()
        self.assertEqual(results, ["busy"])

    def test_concurrent_tracker_writes_lose_nothing(self):
        before = len(tracker.records(self.ws))
        threads = [threading.Thread(target=tracker.save, args=(self.ws, {"id": f"t{i}", "company": "c", "title": "t"},
                                                              "seen")) for i in range(8)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        self.assertEqual(len(tracker.records(self.ws)), before + 8)


if __name__ == "__main__":
    unittest.main()
