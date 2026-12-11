"""Measure how well requirements are read from fictional postings against written labels.

    python scripts/eval_requirements.py tests/fixtures/requirements/dev.json [--verbose] [--json out.json]

Labels say what a careful human reader finds in each posting (see tests/fixtures/requirements/README in the label
helpers of the corpus). Scores are per label type: recall (labelled items found), precision (items found that no label
asks for) and the share of language and qualification scenarios decided as written. The held-out file is read once per
release candidate: never tune rules against it.
"""
import argparse
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from rolekeel import screening  # noqa: E402
from rolekeel import rules  # noqa: E402
from rolekeel.rules import needs  # noqa: E402

# an area that starts with one of these is a fragment, not a field of work (independent of the rules under test)
_FRAGMENT_FIRST = frozenset("""the a an of in at on to with by for and or is are be was will would can could may might do does did
    way ways working work worked expected expect translate translating consumption e.g i.e etc such like including being having
    this that these those it its their our your you we they who which what when where how not no if as from into over under about
    able ability based driven defining new""".split())


def _fragment(area):
    words = re.findall(r"[^\W\d_][\w'.-]*", area.casefold())
    return not words or words[0].strip(".") in _FRAGMENT_FIRST or area.casefold().strip(" .") in ("e.g", "i.e", "etc")


def language_items(text):
    """-> [(language, cefr or None, mandatory)] from the best reader available."""
    if hasattr(rules, "language_needs"):
        return [(n["language"], n.get("level"), n["mandatory"]) for n in rules.language_needs(text)]
    found = []
    for module, name in ((screening.classify_german, "german"), (screening.classify_english, "english")):
        status, evidence = module(text)
        if status == "native":
            found.append((name, "native", True))
        elif status == "level":
            level = screening.rules.common.cefr_for(evidence, name)
            found.append((name, next((k for k, v in screening.RANK.items() if v == level), None), True))
    for severity, message in rules.language_reasons(text, {}):
        match = re.match(r"(\w+) (appears to be required|is mentioned but does not look required)", message)
        if match:
            found.append((match.group(1).lower(), None, match.group(2).startswith("appears")))
    return found


def read(posting):
    vacancy = {"title": posting["title"], "company": "Example", "country": "", "description": posting["description"]}
    items = list(needs.read(vacancy))
    result = screening.assess(vacancy, {})
    out = []
    for n in items:
        kind, m = n["type"], n["mandatory"]
        if kind == "experience_years" and n.get("years") is not None:
            out.append(("years", n["years"], m, " ".join(n.get("areas", ())).casefold() + " " + n["quote"].casefold()))
            for area in n.get("areas", ()):
                out.append(("area", area.casefold(), m, "from_years"))
        elif kind == "experience_area":
            for area in n["areas"]:
                out.append(("area", area.casefold(), m, ""))
        elif kind == "degree_level":
            out.append(("degree", n["level"], m, ""))
        elif kind == "study_field":
            out.append(("field", frozenset(n["fields"]), m, ""))
        elif kind == "licence" and n.get("name") == "professional registration":
            out.append(("registration", "", m, ""))
        elif kind == "licence":
            out.append(("licence", n["name"], m, n.get("class", "")))
        elif kind == "certification" and n.get("check"):
            out.append(("check", n["check"], m, ""))
        elif kind == "certification" and n.get("field"):
            out.append(("registration", "", m, ""))
        elif kind == "hours" and n.get("duty"):
            out.append(("shifts", "", m, ""))
        elif kind == "hours":
            out.append(("hours", (n["low"], n["high"]), m, ""))
        elif kind == "enrolment":
            out.append(("enrol", "", m, ""))
    if any(r["type"] == "authorisation" and r.get("quote") for r in result["requirements"]):
        out.append(("auth", "", True, ""))
    for lang, level, m in language_items(f"{posting['title']}. {posting['description']}"):
        out.append(("language", lang, m, level or ""))
    return out, items


def matches(label, got):
    t = label["t"]
    for g in got:
        kind, value, m, extra = g
        if kind != t:
            continue
        if t == "years" and value == label["n"] and m == label["m"] and (not label.get("kw") or label["kw"].casefold() in extra):
            return g
        if t == "area" and label["kw"].casefold() in value and m == label["m"]:
            return g
        if t == "degree" and value == label["level"] and m == label["m"]:
            return g
        if t == "field" and set(label["fam"]) <= set(value) and m == label["m"]:
            return g
        if t == "licence" and value == label["name"] and m == label["m"] and (not label.get("cls") or extra == label["cls"]):
            return g
        if t == "registration" and m == label["m"]:
            return g
        if t == "check" and value == label["name"] and m == label["m"]:
            return g
        if t == "hours" and value == (label["low"], label["high"]):
            return g
        if t in ("shifts", "enrol", "auth"):
            return g
        if t == "language" and value == label["lang"] and m == label["m"] and (
                not label.get("cefr") or not extra or extra == label["cefr"]):
            return g
    return None


def score(path, verbose=False):
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    tp, fn, fp = Counter(), Counter(), Counter()
    by_lang = defaultdict(lambda: [0, 0, 0])
    misses, spurious, fragments = [], [], []
    scenario = Counter()
    scenario_miss = []
    for posting in data["postings"]:
        got, items = read(posting)
        used = set()
        for label in posting["expect"]:
            hit = matches(label, got)
            if hit:
                tp[label["t"]] += 1
                by_lang[posting["lang"]][0] += 1
                used.add(id(hit))
            else:
                fn[label["t"]] += 1
                by_lang[posting["lang"]][1] += 1
                misses.append((posting["id"], label))
        labelled = {label["t"] for label in posting["expect"]}
        counted = {g[1] for g in got if g[0] == "area" and g[3] == "from_years"}
        for g in got:
            kind = g[0]
            if kind == "area" and (not posting["areas_exact"] or g[3] == "from_years" or g[1] in counted):
                continue
            if kind == "area" and _fragment(g[1]):
                fragments.append((posting["id"], g[1]))
            if id(g) in used or any(matches(label, [g]) for label in posting["expect"]):
                continue
            if kind in ("shifts", "enrol", "auth") and kind in labelled:
                continue
            fp[kind] += 1
            by_lang[posting["lang"]][2] += 1
            spurious.append((posting["id"], g[:3]))
        vacancy = {"title": posting["title"], "company": "Example", "country": "", "description": posting["description"]}
        for case in posting.get("scenarios", []):
            decision = screening.assess(vacancy, {"languages": case["languages"]})["decision"]
            ok = decision == "BLOCKED" if case["decision"] == "BLOCKED" else decision != "BLOCKED"
            scenario["language_ok" if ok else "language_wrong"] += 1
            if not ok:
                scenario_miss.append((posting["id"], case, decision))
    for case in data.get("qualifications", []):
        vacancy = {"title": "Role", "company": "Example", "country": "", "description": "Requirements\n- " + case["need"]}
        asked = [r for r in screening.assess(vacancy, case["profile"])["requirements"] if r["type"] == "degree_level"]
        status = asked[0]["status"] if asked else "none read"
        ok = status == "met" if case["expect"] == "met" else bool(asked) and status != "unmet"
        scenario["qualification_ok" if ok else "qualification_wrong"] += 1
        if not ok:
            scenario_miss.append(("qual", case["profile"]["qualifications"], case["need"], status))
    report = {"postings": len(data["postings"]), "languages": sorted({p["lang"] for p in data["postings"]})}
    total_tp, total_fn, total_fp = sum(tp.values()), sum(fn.values()), sum(fp.values())
    report["recall"] = round(total_tp / max(total_tp + total_fn, 1), 3)
    report["precision"] = round(total_tp / max(total_tp + total_fp, 1), 3)
    report["labels"] = total_tp + total_fn
    report["found_ok"], report["missed"], report["spurious"] = total_tp, total_fn, total_fp
    report["by_type"] = {t: {"found": tp[t], "missed": fn[t], "spurious": fp[t]} for t in sorted(set(tp) | set(fn) | set(fp))}
    report["by_language"] = {k: {"found": v[0], "missed": v[1], "spurious": v[2]} for k, v in sorted(by_lang.items())}
    report["garbled_areas"] = len(fragments)
    report["garbled_examples"] = fragments[:12]
    report["scenarios"] = dict(scenario)
    if verbose:
        report["misses"] = misses
        report["spurious_items"] = spurious
        report["scenario_misses"] = scenario_miss
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("file")
    parser.add_argument("--verbose", action="store_true")
    parser.add_argument("--json")
    args = parser.parse_args()
    result = score(args.file, args.verbose)
    text = json.dumps(result, ensure_ascii=False, indent=1, default=str)
    print(text)
    if args.json:
        Path(args.json).write_text(text, encoding="utf-8")
