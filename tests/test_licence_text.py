"""The one licence text: it carries no name or address of the standard text it was derived from (that text's own
condition for a changed version), every modification is marked and listed, and the generated diff is current."""
import importlib.util
import re
import unittest
from pathlib import Path

import helpers  # noqa: F401  (puts src on the path)

REPO = Path(__file__).resolve().parents[1]
LICENCE = REPO / "src" / "rolekeel" / "legal" / "COMMUNITY-LICENCE-0.4.txt"


def load_script():
    spec = importlib.util.spec_from_file_location("make_licence_diff", REPO / "scripts" / "make_licence_diff.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class LicenceText(unittest.TestCase):
    def test_the_text_does_not_use_the_name_or_address_of_the_standard_text(self):
        text = LICENCE.read_text(encoding="utf-8").lower()
        self.assertNotIn("polyform", text)
        self.assertNotIn("polyformproject", text)

    def test_every_modification_is_marked_listed_and_nothing_else_differs(self):
        script = load_script()
        self.assertEqual(script.problems(), [])
        rows, body = script.parts()
        marked = {m.group(2) for line in body for m in script.MARK.finditer(line)}
        self.assertEqual(marked, set(rows))
        self.assertEqual(len(rows), 22)

    def test_the_generated_diff_is_current(self):
        script = load_script()
        committed = (REPO / "docs" / "legal" / "diff-from-polyform.txt").read_bytes().decode("utf-8")
        self.assertEqual(committed, script.build(), "run: python -I scripts/make_licence_diff.py")

    def test_the_reference_copy_is_the_published_text(self):
        script = load_script()
        self.assertEqual(script.digest(script.REFERENCE),
                         "c0ea4a896d2c8c394b29f9427589996db826cd501c512279ff0ed3ef48fabbe5")

    def test_organisations_need_permission_and_the_individual_boundary_is_stated(self):
        text = " ".join(LICENCE.read_text(encoding="utf-8").split())
        for needle in ("Version 0.4 (provisional)", "Organisational use", "own device and account", "outside any task for the organization",
                       "does not accept outside code", "not in organisational use", "unofficial, changed version"):
            self.assertIn(needle, text)
        self.assertNotIn("An organization named", text)

    def test_the_provisional_status_stays_marked_and_keeps_the_boundary_and_the_policy(self):
        text = " ".join(LICENCE.read_text(encoding="utf-8").split())
        for needle in ("PROVISIONAL - NOT LEGALLY REVIEWED", "is NOT licensed under MIT", "8e7b8e3", "v0.1.0",
                       "Microsoft Distributable Code", "CLA.md", "friend or relative", "written permission", "Excluded Use",
                       "source-available, not open source"):
            self.assertIn(needle, text)
        self.assertNotRegex(text, r"\b(Strasse|Straße|street|Str\.)\b")
        self.assertIsNone(re.search(r"\b\d{5}\b", text.split("=== LICENCE TEXT BEGINS ===")[0]))  # no postcode


if __name__ == "__main__":
    unittest.main()
