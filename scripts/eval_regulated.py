"""Measure how regulated-profession requirements (registrations, licences, exams, vetting, attestations, driving
licences, right to work, residence) are read and matched, on fictional postings with written labels.

    python scripts/eval_regulated.py tests/fixtures/regulated/dev.json [--verbose]

A label is {"t": type(s), "kw": regular expression over the quoted line, "s": the status a careful reader gives}.
"s": "absent" says that no row of that type may quote the keyword. One produced row can satisfy one label.
Reported: recall (labels found), precision (licence, certification, authorisation and residence rows that a label
asks for), status accuracy of the found rows, and the harmful errors: a row that says "met" where the label says
otherwise, and a row that says "unmet" (which can block) where the label says otherwise. The held-out file is run once
per release candidate: never tune rules against it.
"""
import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from rolekeel import screening  # noqa: E402

SCOPED = ("licence", "certification", "authorisation", "residence")


def keyword(kw):
    """An acronym is matched as written, as a whole word ("PE" is not "people"); other words by their beginning."""
    parts = []
    for alt in kw.split("|"):
        acronym = re.fullmatch(r"[A-Z][A-Z0-9-]{1,7}", alt) is not None
        parts.append(re.compile(rf"(?<!\w){re.escape(alt)}(?!\w)" if acronym else rf"(?<!\w)(?:{alt})", 0 if acronym else re.I))
    return lambda text: any(p.search(text) for p in parts)


def evaluate(path, verbose=False):
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    total = {"labels": 0, "found": 0, "status_ok": 0, "rows": 0, "rows_asked": 0, "false_met": 0, "false_unmet": 0,
             "absent": 0, "absent_ok": 0, "unanswerable": 0, "unexpected_block": 0, "decisions": 0}
    failures, by_lang = [], {}
    for posting in data["postings"]:
        vacancy = {"company": "Example", "title": posting["title"], "country": posting["country"],
                   "arrangement": "onsite", "description": posting["description"]}
        result = screening.assess(vacancy, data["profiles"][posting["profile"]])
        used = set()
        total["decisions"] += 1
        if result["decision"] == "BLOCKED" and not any(e["s"] == "unmet" for e in posting["expect"]):
            total["unexpected_block"] += 1
            failures.append((posting["id"], "decision BLOCKED with no unmet label", "", "; ".join(t for sev, t in result["reasons"] if sev == "block")[:90]))
        counts = by_lang.setdefault(posting["lang"], {"labels": 0, "found": 0, "status_ok": 0})
        for label in posting["expect"]:
            types = label["t"].split("|")
            matcher = keyword(label["kw"])
            see = lambda r, matcher=matcher: matcher(f'{r["quote"]} {r.get("ask", "")}')
            if label["s"] == "absent":
                total["absent"] += 1
                clash = [r for r in result["requirements"] if r["type"] in types and see(r)]
                total["absent_ok"] += not clash
                if clash:
                    failures.append((posting["id"], f'must not read {label["t"]} /{label["kw"]}/', clash[0]["status"], clash[0]["quote"][:70]))
                continue
            total["labels"] += 1
            counts["labels"] += 1
            hit = next((i for i, r in enumerate(result["requirements"]) if i not in used and r["type"] in types and see(r)), None)
            if hit is None:
                failures.append((posting["id"], f'missing {label["t"]} /{label["kw"]}/ ({label["s"]})', "", ""))
                continue
            used.add(hit)
            row = result["requirements"][hit]
            total["found"] += 1
            counts["found"] += 1
            if row["status"] == "unknown" and row["mandatory"] and not row.get("answerable"):
                total["unanswerable"] += 1
                failures.append((posting["id"], f'open row not answerable /{label["kw"]}/', row["status"], row["quote"][:70]))
            if "m" in label and row["mandatory"] != label["m"]:
                failures.append((posting["id"], f'mandatory {row["mandatory"]} for /{label["kw"]}/', row["status"], row["quote"][:70]))
            if row["status"] == label["s"]:
                total["status_ok"] += 1
                counts["status_ok"] += 1
            else:
                total["false_met"] += row["status"] == "met"
                total["false_unmet"] += row["status"] == "unmet"
                failures.append((posting["id"], f'status {row["status"]} but {label["s"]} for /{label["kw"]}/', row["status"], row["quote"][:70]))
        for i, row in enumerate(result["requirements"]):
            # a row with no quote is a gap in the profile (no work permission listed), not a line of the posting
            if row["type"] in SCOPED and row["quote"]:
                total["rows"] += 1
                if i in used:
                    total["rows_asked"] += 1
                else:
                    failures.append((posting["id"], "extra row", row["status"], f'{row["type"]}: {row["quote"][:70]}'))
    pct = lambda a, b: f"{100 * a / b:.0f}%" if b else "n/a"
    print(f"{path}: {len(data['postings'])} postings, languages {sorted(by_lang)}")
    print(f"  recall {total['found']}/{total['labels']} = {pct(total['found'], total['labels'])}"
          f"   precision {total['rows_asked']}/{total['rows']} = {pct(total['rows_asked'], total['rows'])}"
          f"   status {total['status_ok']}/{total['found']} = {pct(total['status_ok'], total['found'])}")
    print(f"  false 'met' {total['false_met']}   false 'unmet' (can block) {total['false_unmet']}"
          f"   must-not-read ok {total['absent_ok']}/{total['absent']}"
          f"   BLOCKED without an unmet label {total['unexpected_block']}/{total['decisions']}"
          f"   open rows without an answer control {total['unanswerable']}")
    print("  by language: " + ", ".join(f"{k} {v['found']}/{v['labels']}" for k, v in sorted(by_lang.items())))
    if verbose:
        for f in failures:
            print("   ", *f)
    return total, failures


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("path")
    parser.add_argument("--verbose", action="store_true")
    args = parser.parse_args()
    evaluate(args.path, args.verbose)
