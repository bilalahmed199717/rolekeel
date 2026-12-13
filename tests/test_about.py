"""The licence screen: the licence stays marked provisional, and the earlier MIT text stays."""
import unittest
from pathlib import Path

import helpers  # noqa: F401  (puts src on the path)

from rolekeel import legal

REPO = Path(__file__).resolve().parents[1]


class About(unittest.TestCase):
    def test_the_screen_marks_the_licence_provisional_and_keeps_the_mit_text(self):
        about = legal.about()
        self.assertEqual(len(about["documents"]), 3)
        licence, mit, notices = (d["text"] for d in about["documents"])
        self.assertIn("PROVISIONAL - NOT LEGALLY REVIEWED", about["status"])
        self.assertIn("not open source", about["status"])
        self.assertIn("PROVISIONAL - NOT LEGALLY REVIEWED", licence)
        self.assertNotIn("NOT IN FORCE", licence)
        self.assertIn("is NOT licensed under MIT", licence.replace("\n", " ").replace("  ", " "))
        self.assertIn("Permission is hereby granted, free of charge", mit)
        self.assertIn(mit.strip(), (REPO / "LICENSE").read_text(encoding="utf-8"))
        for name in ("pywebview", "pyinstaller", "OpenSSL", "GeoNames", "InnoSetup", "zlib", "Unicode-CLDR"):
            self.assertIn(name, notices)


if __name__ == "__main__":
    unittest.main()
