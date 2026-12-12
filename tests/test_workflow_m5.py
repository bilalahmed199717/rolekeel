"""Workflow fixes: company and town from a header line, a default backup folder and a one-dialog restore, damaged versus
foreign backups, plain network errors, the cover-letter marks filled in the window, one search button, second start."""
import re
import socket
import ssl
import subprocess
import types
import unittest
import urllib.error
import zipfile
from datetime import date
from pathlib import Path
from unittest import mock

from helpers import REPO, WorkspaceCase
from test_app import Served

from rolekeel import boards, cvgen, datafolder, desktop, documents, letterplaces, letters, postings, service, storage
from rolekeel.schema import WorkspaceError

APP_JS = (REPO / "src" / "rolekeel" / "webui" / "app.js").read_text(encoding="utf-8")


class HeaderLine(unittest.TestCase):
    def read(self, text):
        return postings.read(text)

    def test_company_and_town_come_from_a_header_line_as_a_suggestion(self):
        found = self.read("Werkstudent Data Analytics (m/w/d)\nNordlicht Software GmbH, Berlin\nAbout the role: you help us.")
        self.assertEqual((found["fields"]["company"], found["fields"]["location"]), ("Nordlicht Software GmbH", "Berlin"))
        self.assertEqual(found["suggested"]["fields"], ["company", "location"])
        self.assertIn("Nordlicht Software GmbH, Berlin", found["suggested"]["line"])
        self.assertNotIn("_suggested", found["fields"])

    def test_the_other_pack_languages_and_forms(self):
        for text, company, town in (("Développeur\nDupont SARL, Lyon\nNous recherchons", "Dupont SARL", "Lyon"),
                                    ("Contable\nGrupo Sol S.L. - Madrid\nBuscamos", "Grupo Sol S.L.", "Madrid"),
                                    ("Webontwikkelaar\nJansen B.V. in Amsterdam\nWij zoeken", "Jansen B.V.", "Amsterdam"),
                                    ("Developer\nBlue Co. in Berlin\nx", "Blue Co.", "Berlin"),
                                    ("Sales Manager bei Rhein AG, Köln\nText", "Rhein AG", "Köln"),
                                    ("Sales Manager at Northwind Ltd - Manchester, United Kingdom\nWe hire.", "Northwind Ltd", "Manchester, United Kingdom")):
            fields = self.read(text)["fields"]
            self.assertEqual((fields.get("company"), fields.get("location")), (company, town), text)

    def test_nothing_is_guessed_without_a_legal_form_or_a_known_town(self):
        for text in ("Role\nWe are Foo GmbH and we love people.\nMore.", "Role\nAcme, Berlin\nText", "Role\nWij zijn Jansen B.V. Amsterdam.\nx"):
            self.assertNotIn("company", self.read(text)["fields"], text)
        fields = self.read("Role\nMüller GmbH, Team Berlin Nord\nText")["fields"]
        self.assertEqual(fields.get("company"), "Müller GmbH")
        self.assertNotIn("location", fields)

    def test_a_labelled_line_wins_and_is_not_called_a_suggestion(self):
        found = self.read("Role\nCompany: Real Name Ltd\nLocation: Leeds, UK\nAcme Solutions GmbH, Berlin\n")
        self.assertEqual(found["fields"]["company"], "Real Name Ltd")
        self.assertEqual(found["suggested"], {})

    def test_the_window_says_where_the_suggestion_came_from(self):
        self.assertIn('Suggested from the line', APP_JS)


class PlainNetworkErrors(unittest.TestCase):
    def failing(self, error):
        with mock.patch.object(boards.urllib.request, "urlopen", side_effect=error), mock.patch.object(boards, "_wait_turn"):
            with self.assertRaises(boards.SourceError) as caught:
                boards.download("https://example.invalid/jobs")
        return str(caught.exception)

    def test_no_system_code_reaches_the_person(self):
        refused = urllib.error.URLError(ConnectionRefusedError(10061, "[WinError 10061] No connection could be made because the target machine actively refused it"))
        for error in (refused, urllib.error.URLError(socket.gaierror(11001, "getaddrinfo failed")),
                      urllib.error.URLError(TimeoutError("timed out")), urllib.error.URLError(ssl.SSLError("bad certificate")),
                      ConnectionResetError(10054, "[WinError 10054] reset")):
            text = self.failing(error)
            self.assertTrue(text.startswith("Could not read the source"), text)
            self.assertNotRegex(text, r"WinError|errno|\d{5}|getaddrinfo")
            self.assertIn("try again later", text)

    def test_the_wording_names_the_cause_in_plain_words(self):
        self.assertIn("did not accept the connection", self.failing(urllib.error.URLError(ConnectionRefusedError(10061, "x"))))
        self.assertIn("no internet connection", self.failing(urllib.error.URLError(socket.gaierror(11001, "getaddrinfo failed"))))
        self.assertIn("too long", self.failing(urllib.error.URLError(TimeoutError("timed out"))))


class BackupFiles(WorkspaceCase):
    def make(self, name, entries=None, raw=None):
        path = self.tmp / name
        if raw is not None:
            path.write_bytes(raw)
        else:
            with zipfile.ZipFile(path, "w") as z:
                for entry, data in (entries or {}).items():
                    z.writestr(entry, data)
        return path

    def good(self):
        folder = self.tmp / "backups"
        return datafolder.backup(self.ws, folder)

    def test_damaged_is_told_apart_from_foreign(self):
        good = self.good()
        damaged = self.tmp / "damaged.zip"
        damaged.write_bytes(good.read_bytes()[:-40])  # an interrupted copy: the end of the archive is missing
        with self.assertRaises(WorkspaceError) as cut:
            datafolder.check_backup_file(damaged)
        self.assertIn("damaged", str(cut.exception))
        pdf = self.make("paper.zip", raw=b"%PDF-1.7 not a zip at all")
        with self.assertRaises(WorkspaceError) as foreign:
            datafolder.check_backup_file(pdf)
        self.assertIn("not a Rolekeel backup", str(foreign.exception))
        self.assertNotIn("damaged", str(foreign.exception))
        other = self.make("photos.zip", {"holiday.jpg": b"x"})
        with self.assertRaises(WorkspaceError) as archive:
            datafolder.check_backup_file(other)
        self.assertIn("different kind of archive", str(archive.exception))
        datafolder.check_backup_file(good)

    def test_a_backup_that_breaks_while_it_is_unpacked_is_damaged_and_leaves_nothing(self):
        good = self.good()
        data = bytearray(good.read_bytes())
        with zipfile.ZipFile(good) as z:
            member = next(i for i in z.infolist() if i.file_size > 50 and i.filename not in ("workspace.json",))
        at = member.header_offset + 30 + len(member.filename.encode()) + 5  # inside the stored data
        data[at] ^= 0xFF
        broken = self.tmp / "broken.zip"
        broken.write_bytes(bytes(data))
        target = self.tmp / "restored"
        with self.assertRaises(WorkspaceError) as caught:
            datafolder.restore(broken, target, self.ws.root)
        self.assertIn("damaged", str(caught.exception))
        self.assertFalse(target.exists() and any(target.iterdir()))


class DefaultFolders(Served):
    def setUp(self):
        super().setUp()
        patch = mock.patch.object(datafolder, "_documents", return_value=self.tmp / "Documents")
        patch.start()
        self.addCleanup(patch.stop)

    def test_the_first_backup_is_one_click_and_one_question_into_a_named_default_folder(self):
        state = self.request("GET", "/api/storage")[1]
        default = Path(state["backup_default"])
        self.assertEqual(default.name, "Rolekeel backups")
        self.assertFalse(state["backup_default_exists"])
        self.assertFalse(default.exists())  # named, not made, until the button is pressed
        status, reply = self.own("/api/storage/backup")
        self.assertEqual(status, 200, reply)
        self.assertEqual(len(self.asked), 1)
        self.assertIn(str(default), self.asked[0])
        self.assertTrue(Path(reply["saved"]).is_file())
        self.assertTrue(Path(reply["saved"]).parent == default)
        status, reply = self.own("/api/storage/backup")  # the folder exists now: no question
        self.assertEqual((status, len(self.asked)), (200, 1))

    def test_no_means_nothing_is_made(self):
        self.answer = False
        default = Path(self.request("GET", "/api/storage")[1]["backup_default"])
        status, reply = self.own("/api/storage/backup")
        self.assertEqual(status, 400)
        self.assertFalse(default.exists())

    def test_a_path_in_the_request_is_never_used(self):
        outside = self.tmp / "elsewhere"
        status, reply = self.own("/api/storage/backup", {"folder": str(outside), "path": str(outside)})
        self.assertFalse(outside.exists())

    def test_the_default_is_refused_inside_the_data_folder(self):
        with mock.patch.object(datafolder, "default_backup_folder", return_value=self.ws.root / "backups"):
            status, reply = self.own("/api/storage/backup")
        self.assertEqual(status, 400)
        self.assertIn("outside the data folder", reply["error"])

    def test_a_chosen_folder_still_wins_and_needs_no_question(self):
        chosen = self.tmp / "mine"
        self.app.picked["backup"] = chosen
        status, reply = self.own("/api/storage/backup")
        self.assertEqual((status, self.asked), (200, []))
        self.assertEqual(Path(reply["saved"]).parent, chosen)

    def test_onedrive_is_said_in_the_question(self):
        synced = self.tmp / "OneDrive" / "Documents" / "Rolekeel backups"
        with mock.patch.object(datafolder, "default_backup_folder", return_value=synced):
            self.own("/api/storage/backup")
        self.assertIn("OneDrive", self.asked[0])

    def test_restore_needs_one_dialog_and_one_question(self):
        good = datafolder.backup(self.ws, self.tmp / "b")
        self.app.picked["restore-file"] = good
        state = self.request("GET", "/api/storage")[1]
        target = Path(state["restore_default"])
        self.assertFalse(target.exists())
        self.assertEqual(target.parent, self.ws.root.parent)
        status, reply = self.own("/api/storage/restore")
        self.assertEqual(status, 200, reply)
        self.assertEqual(Path(reply["data"]), target)
        self.assertEqual(len(self.asked), 1)
        self.assertIn(str(target), self.asked[0])

    def test_the_screen_enables_the_buttons_without_a_chosen_folder(self):
        self.assertNotIn("disabled: !picked.backup", APP_JS)
        self.assertIn("restore_default", APP_JS)


class LetterMarks(WorkspaceCase):
    DEMO = False

    def setUp(self):
        super().setUp()
        from test_letters_v2 import FACTS, PROFILE, POSTING
        storage.write_text(self.ws.profile_path, PROFILE)
        storage.write_text(self.ws.facts_path, FACTS)
        service.add_vacancy(self.ws, {"company": "Greenfield Analytics (fictional)", "title": "Working Student Data", "country": "GB",
                                      "location": "Leeds", "required_skills": ["Excel"], "description": POSTING})
        self.ident = sorted(self.ws.vacancies.glob("*.json"))[-1].stem

    def draft(self):
        return cvgen.write_letter(self.ws, self.ident, today=date(2026, 12, 11), replace=True, language="en")

    def placeholders(self):
        return [p for p in documents.check(self.ws, self.ident, self.ws.profile())["problems"] if "placeholder" in p]

    def test_an_empty_mark_is_filled_with_exactly_your_words(self):
        self.draft()
        shown = letterplaces.places(self.ws, self.ident)["places"]
        self.assertEqual(len(shown), 1)
        self.assertEqual(shown[0]["suggested"], "")
        words = "I study environmental science and want to work with real data in a team."
        done = letterplaces.fill(self.ws, self.ident, shown[0]["index"], words)
        self.assertEqual(done["places"], [])
        self.assertEqual(self.placeholders(), [])
        text, _ = documents.read(self.ws.documents / self.ident / letterplaces.FILE)
        self.assertIn(words, text)
        self.assertNotIn("Your own words", text)
        with zipfile.ZipFile(self.ws.documents / self.ident / letterplaces.FILE) as z:
            self.assertIsNone(z.testzip())
            self.assertIn("word/styles.xml", z.namelist())

    def test_a_saved_paragraph_is_edited_then_confirmed_and_replaces_the_mark_and_itself(self):
        letters.save_motivation(self.ws, "Data", "I want to learn how data work is done in a team.", "student, GB", "en")
        self.draft()
        shown = letterplaces.places(self.ws, self.ident)["places"][0]
        self.assertEqual(shown["suggested"], "I want to learn how data work is done in a team.")
        self.assertTrue(self.placeholders())  # still marked until you confirm it
        letterplaces.fill(self.ws, self.ident, shown["index"], "I want to learn how a small team uses data every day.")
        text, _ = documents.read(self.ws.documents / self.ident / letterplaces.FILE)
        self.assertIn("a small team uses data every day", text)
        self.assertNotIn("how data work is done", text)
        self.assertNotIn("Suggested from your saved paragraph", text)
        self.assertEqual(self.placeholders(), [])

    def test_a_short_text_a_mark_or_a_stale_place_changes_nothing(self):
        self.draft()
        path = self.ws.documents / self.ident / letterplaces.FILE
        before = path.read_bytes()
        index = letterplaces.places(self.ws, self.ident)["places"][0]["index"]
        for text in ("", "short", "[Your own words: again] and more words here", "I am TODO about this job very much"):
            with self.assertRaises(WorkspaceError):
                letterplaces.fill(self.ws, self.ident, index, text)
        with self.assertRaises(WorkspaceError):
            letterplaces.fill(self.ws, self.ident, 0, "This is a long enough sentence of mine.")  # not a marked place
        with self.assertRaises(WorkspaceError):
            letterplaces.fill(self.ws, self.ident, 9999, "This is a long enough sentence of mine.")
        self.assertEqual(path.read_bytes(), before)

    def test_only_the_drafted_letter_of_a_vacancy_is_ever_touched(self):
        with self.assertRaises(WorkspaceError):
            letterplaces.places(self.ws, self.ident)  # no draft yet
        with self.assertRaises(WorkspaceError):
            letterplaces.places(self.ws, "../" + self.ident)

    def test_the_review_screen_shows_the_editor_instead_of_a_dead_end(self):
        self.assertIn("r.blockers.some(OWN_WORDS_PROBLEM) ? letterPlaces(id, onDirty)", APP_JS)
        self.assertNotIn("Fill them in Word, save", APP_JS)


class ApprovalKeepsBothSafeguards(WorkspaceCase):
    def test_the_typed_word_and_the_system_box_are_both_still_required(self):
        source = (REPO / "src" / "rolekeel" / "server.py").read_text(encoding="utf-8")
        self.assertIn("server.confirm(question)", source)
        self.assertIn("record_approval(ws, vacancy_id, body.get(\"digest\"), answers)", source)
        self.assertIn('str(body.get("word", "")).strip() != CONFIRM_WORD', (REPO / "src" / "rolekeel" / "service.py").read_text(encoding="utf-8"))


class OneSearchButton(unittest.TestCase):
    def test_today_has_one_find_button_and_it_has_one_name(self):
        today = APP_JS[APP_JS.index("function stepsCard"):APP_JS.index("async function todayScreen")]
        self.assertNotIn("Find jobs now", today)
        self.assertIn("findInside", APP_JS)
        self.assertIn("steps?.findInside ? null", APP_JS)


class SecondStart(unittest.TestCase):
    def window(self, **state):
        calls = []
        front = {"now": state.get("front", 7)}

        def set_foreground(handle):
            calls.append("foreground")
            if state.get("allowed", True):
                front["now"] = handle
            return 1

        def attach(a, b, on):
            calls.append(("attach", on))
            return 1

        def bring(handle):
            calls.append("top")
            if state.get("attach_helps"):
                front["now"] = handle

        user = types.SimpleNamespace(IsIconic=lambda h: state.get("iconic", False), IsWindowVisible=lambda h: state.get("visible", True),
                                     ShowWindow=lambda h, how: calls.append(("show", how)), SetForegroundWindow=set_foreground,
                                     GetForegroundWindow=lambda: front["now"], GetWindowThreadProcessId=lambda h, p: 55,
                                     AttachThreadInput=attach, BringWindowToTop=bring, FlashWindow=lambda h, on: calls.append("flash"))
        return user, calls

    def test_a_minimised_window_is_restored_and_brought_to_the_front(self):
        user, calls = self.window(iconic=True)
        self.assertTrue(desktop.bring_forward(user, 99, lambda: 1))
        self.assertIn(("show", 9), calls)

    def test_a_hidden_window_is_shown(self):
        user, calls = self.window(visible=False)
        self.assertTrue(desktop.bring_forward(user, 99, lambda: 1))
        self.assertIn(("show", 5), calls)

    def test_when_windows_refuses_the_front_the_input_is_borrowed_and_released(self):
        user, calls = self.window(allowed=False, attach_helps=True)
        self.assertTrue(desktop.bring_forward(user, 99, lambda: 1))
        self.assertEqual([c for c in calls if isinstance(c, tuple) and c[0] == "attach"], [("attach", True), ("attach", False)])

    def test_when_nothing_helps_the_taskbar_button_flashes(self):
        user, calls = self.window(allowed=False)
        self.assertFalse(desktop.bring_forward(user, 99, lambda: 1))
        self.assertIn("flash", calls)


class FailureButtons(unittest.TestCase):
    def test_a_message_that_names_a_screen_gets_its_button(self):
        self.assertIn('"Open CV"', APP_JS)
        self.assertIn("A message that tells you to open a screen gets the button for it.", APP_JS)


if __name__ == "__main__":
    unittest.main()
