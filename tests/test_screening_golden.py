"""Screening answers are byte-identical to the ones recorded before the speed work (fictional fixtures only).

Every posting of the fixture files is assessed under the three screening policies; a digest of the whole answer
(decision, reasons, requirements, relevance, competitiveness) is compared with tests/fixtures/screening_golden.json.
Regenerate it only for a deliberate change of a decision (print digests() into that file).
"""
import hashlib
import json
import tomllib
import unittest

import helpers  # noqa: F401  (puts src on the path)
from helpers import FIXTURES, REPO
from rolekeel import screening
from rolekeel.policy import POLICIES

GOLDEN = FIXTURES / "screening_golden.json"
KEYS = ("title", "description", "location", "country", "arrangement", "employment_type", "required_languages",
        "required_skills", "required_qualifications", "published")


def _load(name):
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


def cases():
    demo = tomllib.loads((REPO / "src/rolekeel/demo_data/profile.toml").read_text(encoding="utf-8"))
    found = []
    for name in ("requirements/dev.json", "requirements/heldout.json"):
        found += [(f"{name}:{p['id']}", p, None) for p in _load(name)["postings"]]
    for name in ("regulated/dev.json", "regulated/heldout.json", "regulated/heldout2.json"):
        data = _load(name)
        found += [(f"{name}:{p['id']}", p, data["profiles"].get(p.get("profile"))) for p in data["postings"]]
    for name in ("dev", "heldout", "third"):
        data = _load(f"geo_world_{name}.json")
        found += [(f"geo_{name}:{p['id']}", p, data["people"].get(next(iter(p.get("expect", {})), None)))
                  for p in data["postings"]]
    for path in sorted((REPO / "src/rolekeel/demo_data/vacancies").glob("*.json")):
        found.append((f"demo:{path.stem}", json.loads(path.read_text(encoding="utf-8")), None))
    return demo, found


def digests():
    demo, found = cases()
    out = {}
    for label, posting, own in found:
        vacancy = {k: posting[k] for k in KEYS if k in posting}
        vacancy.setdefault("title", "")
        vacancy.setdefault("description", "")
        for policy in POLICIES:
            profile = json.loads(json.dumps(own or demo))
            profile.setdefault("screening", {})["policy"] = policy
            answer = screening.assess(vacancy, profile, (), ["Data Analyst", "Software Developer"])
            out[f"{label}|{policy}"] = hashlib.sha256(
                json.dumps(answer, sort_keys=True, default=str).encode()).hexdigest()[:16]
    return out


class ScreeningGolden(unittest.TestCase):
    def test_every_answer_is_unchanged(self):
        found = digests()
        golden = json.loads(GOLDEN.read_text(encoding="utf-8"))
        self.assertEqual(sorted(golden), sorted(found))
        self.assertEqual([k for k in golden if golden[k] != found[k]], [])


if __name__ == "__main__":
    unittest.main()
