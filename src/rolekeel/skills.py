"""Which skills the postings you could apply to keep asking for, and which of them you do not list.

A mention is counted, not a verified requirement. The vocabulary is a short list shipped with the program
(demo_data/skills.txt, one skill per line with other spellings after "|"), your own skills, and your fact registry.
"""
import re

from . import discovery, facts, screening, tracker
from .rules.common import PREFERRED, sentences
from .schema import WorkspaceError
from .workspace import demo_resource


def vocabulary(ws=None, profile=None):
    """-> {display name: [spellings]}"""
    found = {}
    for line in demo_resource("skills.txt").read_text(encoding="utf-8").splitlines():
        if line.strip() and not line.startswith("#"):
            names = [n.strip() for n in line.split("|") if n.strip()]
            found[names[0]] = names
    known = {n.casefold(): key for key, names in found.items() for n in names}
    extra = [(s, []) for s in (profile or {}).get("skills", [])]
    if ws is not None:
        extra += [(f["name"], f.get("also", [])) for f in facts.load(ws) if f["kind"] == "skill"]
    for name, also in extra:
        key = known.get(name.casefold())
        if key is None:
            key = name
            found[key], known[name.casefold()] = [name], name
        found[key] += [a for a in also if a not in found[key]]
    return found


def _pattern(names):
    # one-letter names such as "R" count only in capitals, so that ordinary words are not read as skills
    parts = [re.escape(n) if len(n) <= 2 else f"(?i:{re.escape(n)})" for n in sorted(names, key=len, reverse=True)]
    return re.compile(rf"(?<![\w+#.-])(?:{'|'.join(parts)})(?![\w+#-])")


def mentioned(text, words):
    """-> the skills a text names."""
    return [key for key, names in words.items() if _pattern(names).search(text)]


def held(ws, profile, words):
    """Skills your profile or claimable facts list."""
    mine = {str(s).casefold() for s in profile.get("skills", [])}
    for fact in facts.load(ws):
        if fact["status"] in facts.CLAIMABLE:
            mine |= {n.casefold() for n in [fact["name"], *fact.get("also", [])]}
    return {key for key, names in words.items() if mine & {n.casefold() for n in names}}


def gaps(ws, lane=None, limit=15):
    """Counts over vacancies you could still consider (not blocked, not dismissed), including ones you applied to."""
    profile = ws.profile()
    words = vocabulary(ws, profile)
    mine = held(ws, profile, words)
    state = discovery.load(ws)["vacancies"]
    demand, preferred_only, seen = {}, {}, 0
    for vacancy_id in ws.vacancy_ids():
        entry = state.get(vacancy_id, {})
        if entry.get("dismissed") or lane and entry.get("lane") != lane:
            continue
        try:
            vacancy = ws.vacancy(vacancy_id)
        except (WorkspaceError, ValueError):
            continue
        if screening.assess(vacancy, profile)["decision"] == screening.BLOCKED:
            continue
        seen += 1
        parts = sentences(f"{vacancy['title']}. {vacancy['description']}")
        plain = " . ".join(p for p in parts if not PREFERRED.search(p))
        soft = " . ".join(p for p in parts if PREFERRED.search(p))
        strong = set(mentioned(plain, words))
        for key in strong:
            demand[key] = demand.get(key, 0) + 1
        for key in set(mentioned(soft, words)) - strong:
            preferred_only[key] = preferred_only.get(key, 0) + 1

    def ranked(keys):
        rows = [{"skill": k, "postings": demand.get(k, 0), "as_preferred": preferred_only.get(k, 0)} for k in keys]
        return sorted(rows, key=lambda r: (-r["postings"], -r["as_preferred"], r["skill"].casefold()))[:limit]

    asked = set(demand) | set(preferred_only)
    return {"postings": seen, "missing": ranked(asked - mine), "yours": ranked(asked & mine),
            "unused": sorted(mine - asked, key=str.casefold)[:limit],
            "applications": len(tracker.records(ws) or [])}


def report(data):
    n = data["postings"]
    if not n:
        return ["No postings to read yet. Run: rolekeel daily, or add vacancies."]
    lines = [f"Across {n} posting(s) you could still consider:", "Asked for and not in your records:"]
    if not data["missing"]:
        lines.append("  nothing from the skill list")
    for row in data["missing"]:
        extra = f", {row['as_preferred']} as nice-to-have" if row["as_preferred"] else ""
        lines.append(f"  {row['skill']:<24} {row['postings']}/{n}{extra}")
    lines.append("Asked for and already yours: " + (", ".join(f"{r['skill']} {r['postings']}" for r in data["yours"]) or "none"))
    if n < 20:
        lines.append("Few postings so far: treat this as a hint, not a trend.")
    lines.append("A mention is counted, not a checked requirement. Learn a skill because the work interests you and recurs.")
    return lines
