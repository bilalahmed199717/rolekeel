"""The measure for the worldwide place and remote-scope rules: one verdict per (posting, person)."""
import json

from helpers import FIXTURES

from rolekeel import location, places
from rolekeel.rules import geography

EXCLUDED, QUESTION, OPEN = "excluded", "question", "open"


def verdict(vacancy, profile):
    """excluded: a block, or outside the places the person searches; question: something is to be checked; else open."""
    wanted = places.searched(profile)
    found = location.reasons(vacancy, profile) + geography.findings(vacancy, profile)[0]
    if any(s == "block" for s, _ in found) or geography.elsewhere(vacancy, wanted) or places.outside(vacancy, wanted):
        return EXCLUDED
    return QUESTION if any(s == "review" for s, _ in found) else OPEN


def posting(case):
    fields = {k: case[k] for k in ("location", "country", "arrangement") if case.get(k)}
    return {"company": "Example Co", "title": case.get("title", "Data analyst"), "description": case["description"], **fields}


def run(name):
    """-> [(posting id, person, expected, got)]"""
    data = json.loads((FIXTURES / name).read_text(encoding="utf-8"))
    out = []
    for case in data["postings"]:
        for person, expected in case["expect"].items():
            profile = {"languages": {"english": "c1"}, **data["people"][person]}
            out.append((case["id"], person, expected, verdict(posting(case), profile)))
    return out


def scores(rows):
    """Precision and recall for "excluded" and for "question": the share of the verdicts given that were right, and the
    share of the cases that should have had that verdict and did."""
    result = {}
    for label in (EXCLUDED, QUESTION):
        given = [r for r in rows if r[3] == label]
        wanted = [r for r in rows if r[2] == label]
        right = [r for r in given if r[2] == label]
        result[label] = {"precision": len(right) / len(given) if given else None,
                         "recall": len(right) / len(wanted) if wanted else None, "given": len(given), "wanted": len(wanted)}
    result["accuracy"] = sum(r[2] == r[3] for r in rows) / len(rows)
    result["cases"] = len(rows)
    return result
