"""A posting is read again only when something screening reads has changed, and only once when asked for twice at once.

Every name here is invented."""
import re
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

import helpers
from rolekeel import screening

PROFILE = {"name": "Test Person", "years_experience": 2, "skills": ["SQL"], "languages": {"english": "c1"},
           "location": {"country": "DE"}, "work_authorisation": ["DE"]}
VACANCY = {"title": "Analyst", "company": "Example", "country": "DE", "description": "Requirements\n- SQL"}


class Reuse(unittest.TestCase):
    def setUp(self):
        screening._SEEN.clear()

    def reads(self, *profiles, **options):
        with mock.patch.object(screening, "_assess", wraps=screening._assess) as read:
            for profile in profiles:
                screening.assess(VACANCY, profile, **options)
            return read.call_count

    def test_a_new_name_or_contact_reads_nothing_again(self):
        changed = {**PROFILE, "name": "Other", "notes": "x", "contact": {"email": "a@example.com"}, "never_claim": ["x"]}
        self.assertEqual(self.reads(PROFILE, changed), 1)

    def test_every_field_that_is_read_reads_again(self):
        for name in screening.PROFILE_READ:
            screening._SEEN.clear()
            value = {"years_experience": 7, "skills": ["Rust"], "work_authorisation": ["AT"], "location": {},
                     "languages": {}, "qualifications": ["x"], "rules": [], "needs_sponsorship": ["US"],
                     "citizenships": ["DE"], "contract_types": ["employee"], "employment_types": ["full-time"]}
            changed = {**PROFILE, name: value.get(name, {"changed": 1})}
            with mock.patch.object(screening, "_assess", return_value={}) as read:
                screening.assess(VACANCY, PROFILE)
                screening.assess(VACANCY, changed)
            self.assertEqual(read.call_count, 2, name)

    def test_the_list_of_fields_covers_what_the_readers_use(self):
        package = Path(helpers.__file__).resolve().parent.parent / "src" / "rolekeel"
        files = [*(package / "rules").glob("*.py"), *(package / name for name in (
            "screening.py", "relevance.py", "competitiveness.py", "location.py", "preferences.py", "places.py"))]
        used = set()
        for path in files:
            text = path.read_text(encoding="utf-8")
            used.update(re.findall(r"""profile(?:\.get\(|\[)["']([a-z_]+)["']""", text))
        self.assertEqual(used - set(screening.PROFILE_READ), set())

    def test_two_requests_at_once_read_once(self):
        original = screening._assess

        def slow(*args):
            time.sleep(0.05)
            return original(*args)

        with mock.patch.object(screening, "_assess", side_effect=slow) as read:
            threads = [threading.Thread(target=screening.assess, args=(VACANCY, PROFILE)) for _ in range(6)]
            for thread in threads:
                thread.start()
            for thread in threads:
                thread.join()
        self.assertEqual(read.call_count, 1)


if __name__ == "__main__":
    unittest.main()
