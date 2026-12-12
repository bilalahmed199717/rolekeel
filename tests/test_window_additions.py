import unittest

import helpers  # noqa: F401  (puts src on the path)
from helpers import WorkspaceCase
from rolekeel import appstate, cvgen, documents, location, notify
from rolekeel.schema import WorkspaceError


class SavedSearches(WorkspaceCase):
    def test_saved_replaced_removed_and_damaged_file(self):
        appstate.save_search(self.ws, {"name": "Mine", "query": {"text": "data", "other": "x"}})
        found = appstate.save_search(self.ws, {"name": "mine", "query": {"sort": "newest"}})["searches"]
        self.assertEqual(found, [{"name": "mine", "query": {"sort": "newest"}}])
        self.assertEqual(appstate.remove_search(self.ws, {"name": "MINE"})["searches"], [])
        with self.assertRaises(WorkspaceError):
            appstate.save_search(self.ws, {"name": " ", "query": {}})
        (self.ws.root / "app.json").write_text("{broken", encoding="utf-8")
        self.assertEqual(appstate.load(self.ws), {"searches": [], "notify": True, "links": []})


class Notification(unittest.TestCase):
    def test_only_counts_are_said(self):
        self.assertEqual(notify.summary([]), "")
        said = notify.summary([{"added": ["acme-secret-role"], "error": ""}, {"added": [], "error": "<boom>"}])
        self.assertEqual(said, "1 new job found. 1 job source could not be read.")

    def test_text_is_not_part_of_the_command(self):
        calls = []

        def run(command, **options):
            calls.append((command, options["env"]["ROLEKEEL_TOAST"]))
            return type("Done", (), {"returncode": 0})()

        if notify.available():
            self.assertTrue(notify.send("<a> & 'b'", run=run))
            self.assertNotIn("'b'", " ".join(calls[0][0]))
            self.assertIn("&lt;a&gt; &amp;", calls[0][1])


class TownNames(unittest.TestCase):
    """The town's country is read from the place list alone: no country, language or employer is a default."""

    def vacancy(self, line):
        return {"company": "X", "title": "Analyst", "description": "About the role.\n\nRequirements:\n- SQL\n- Reporting\n\nWe offer a team.", "location": line}

    def test_a_bare_town_confirms_only_when_it_is_clear(self):
        self.assertEqual(location.inferred_country(self.vacancy("Hamburg")), "DE")  # the only one in the list
        self.assertEqual(location.inferred_country(self.vacancy("London")), "GB")  # by far the largest of its name
        self.assertEqual(location.inferred_country(self.vacancy("Nowhereville Zzz")), "")
        self.assertEqual(location.inferred_country(self.vacancy("Birmingham")), "")  # two countries of similar size
        self.assertEqual(location.inferred_country(self.vacancy("Birmingham, AL")), "US")


class CoverLetterBlank(unittest.TestCase):
    def test_both_languages_hold_back_approval(self):
        for blank in (cvgen.LETTER_BLANK, cvgen.LETTER_BLANK_DE):
            self.assertTrue(documents.PLACEHOLDER.search(blank))


if __name__ == "__main__":
    unittest.main()
