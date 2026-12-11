"""The privacy scan's narrow allow-list: exact (file, address) pairs of third-party licence notices only.

Addresses are assembled from parts so this file does not itself trip the scan.
"""
import sys
import tempfile
import unittest
from pathlib import Path

import helpers  # noqa: F401

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import privacy_scan  # noqa: E402

ZLIB_FILE = "scripts/windows/licences/zlib.txt"
NOTICES = "src/rolekeel/legal/THIRD_PARTY_NOTICES.txt"
JLOUP = "jloup" + "@" + "gzip.org"
MADLER = "madler" + "@" + "alumni.caltech.edu"
JSEWARD = "jseward" + "@" + "acm.org"
STRANGER = "someone" + "@" + "gmail.com"


class AllowList(unittest.TestCase):
    def scan(self, relative, text):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / relative
            path.parent.mkdir(parents=True)
            path.write_text(text, encoding="utf-8")
            old, privacy_scan.ROOT = privacy_scan.ROOT, Path(folder)
            try:
                return privacy_scan.scan(path)
            finally:
                privacy_scan.ROOT = old

    def test_listed_pairs_pass(self):
        self.assertEqual(self.scan(ZLIB_FILE, f"{JLOUP} {MADLER}"), [])
        self.assertEqual(self.scan(NOTICES, f"{JLOUP} {MADLER} {JSEWARD}"), [])

    def test_unlisted_address_in_a_listed_file_is_reported(self):
        for name in (ZLIB_FILE, NOTICES):
            found = self.scan(name, f"{JLOUP} {STRANGER}")
            self.assertEqual(len(found), 1)
            self.assertIn("e-mail address", found[0])

    def test_listed_address_in_another_file_is_reported(self):
        self.assertEqual(len(self.scan("docs/other.txt", JLOUP)), 1)
        self.assertEqual(len(self.scan("scripts/windows/licences/other.txt", JLOUP)), 1)

    def test_pair_is_not_valid_in_a_file_it_was_not_listed_for(self):
        self.assertEqual(len(self.scan(ZLIB_FILE, JSEWARD)), 1)

    def test_other_checks_stay_active_in_a_listed_file(self):
        found = self.scan(ZLIB_FILE, JLOUP + " C:" + "\\Users\\x ref J" + "12")
        self.assertEqual(len(found), 2)

    def test_the_list_holds_only_exact_pairs(self):
        self.assertEqual(len(privacy_scan.ALLOWED_EMAILS), 7)
        for path, address in privacy_scan.ALLOWED_EMAILS:
            self.assertNotIn("*", path + address)
            self.assertTrue(path.endswith(".txt"))


if __name__ == "__main__":
    unittest.main()
