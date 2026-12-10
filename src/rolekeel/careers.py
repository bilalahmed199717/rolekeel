"""Which role directions your records support, which skills would open more of your stored postings, and what to do.

Counts over the postings in your workspace and your own facts, nothing else. A direction is your lane where you
defined lanes, otherwise a family read from the posting's title. "Opens" means: every skill from the list that the
posting asks for would then be in your records. It is not a promise about eligibility, and no cause is inferred.
"""
import re

from . import analytics, facts, occupations, skills, tracker

MINIMUM = skills.MINIMUM
REPEATED = 2  # no learning advice from a single posting
NAMED = 2    # a posting naming fewer skills than this says too little to be "covered"
PATH = 3     # how many skills the learning path may hold
OTHER = "Other titles"
# first match wins, so the narrower families come first
FAMILIES = tuple((name, re.compile(pattern, re.I)) for name, pattern in (
    ("Data engineering", r"data engineer|dateningenieur|analytics engineer|\betl\b|data ?warehouse|data platform"),
    ("Data science and machine learning", r"data scien|machine learning|\bml\b|\bai\b|\bki\b|deep learning"),
    ("Data analysis and BI", r"data analy|datenanaly|business intelligence|\bbi\b|reporting|analytics"),
    ("IT support and operations", r"it[- ]support|help ?desk|service ?desk|1st[- ]level|2nd[- ]level|"
     r"system ?administrat|sys ?admin|it[- ]administrat|devops|cloud|netzwerk|network|fachinformatik"),
    ("Project and product", r"project manag|projektmanag|projektleit|product (?:owner|manager)|scrum|\bpmo\b"),
    ("Software development", r"developer|entwickl|software|programm|front[- ]?end|back[- ]?end|full[- ]?stack"),
    ("Marketing and content", r"marketing|\bseo\b|content|social media"),
))
_WORK = ("employment", "project", "education", "qualification")


def _capital(name):
    return name[:1].upper() + name[1:]


def family(title):
    """The narrow families above first; any other title by its occupation family."""
    found = next((name for name, pattern in FAMILIES if pattern.search(str(title))), None)
    if found:
        return found
    return next((_capital(name) for name in sorted(occupations.families(title))), OTHER)


def _pattern(name):
    return {**{_capital(k): v for k, v in occupations.FAMILIES.items()}, **dict(FAMILIES)}.get(name)


def _applied(records):
    """-> ids of vacancies you already applied to or closed (anything beyond 'seen')."""
    return {r.get("id") for r in records if r.get("status") not in (None, "", "seen")}


def _shown(claimable, words):
    """-> skills that a job, project, study or qualification entry of yours names."""
    text = "\n".join(" . ".join([f["name"], *f.get("details", [])]) for f in claimable if f["kind"] in _WORK)
    return set(skills.mentioned(text, words))


def _rank(counts, limit=None):
    return sorted(counts, key=lambda k: (-counts[k], k.casefold()))[:limit]


def _counts(postings):
    """-> {skill: postings asking for it}"""
    found = {}
    for posting in postings:
        for key in posting["asked"]:
            found[key] = found.get(key, 0) + 1
    return found


def _needed(posting):
    """What a posting demands; one that states no skill requirement is taken by the skills it names."""
    return posting["required"] or posting["asked"]


def _ready(postings, mine, applied, limit=5):
    rows = [{"id": p["id"], "company": p["company"], "title": p["title"], "asked": len(_needed(p)),
             "held": len(_needed(p) & mine), "missing": sorted(_needed(p) - mine, key=str.casefold),
             "required": bool(p["required"]), "open": p["open"],
             "also": sorted(p["asked"] - _needed(p) - mine, key=str.casefold)}
            for p in postings if p["id"] not in applied and len(p["asked"]) >= NAMED and len(_needed(p) - mine) <= 1]
    rows.sort(key=lambda r: (len(r["missing"]), -r["held"], r["id"]))
    return rows[:limit]


def _direction(name, source, members, mine, shown, applied, claimable, records):
    demand = _counts(members)
    asked = sum(demand.values())
    held = sum(n for k, n in demand.items() if k in mine)
    pattern = _pattern(name)
    sent = [r for r in analytics.applications(records)
            if (str(r.get("category") or "") == name if source == "your lane" else family(r.get("title")) == name)]
    return {"direction": name, "source": source, "postings": len(members), "enough": len(members) >= MINIMUM,
            "asked_mentions": asked, "held_mentions": held, "coverage": round(held / asked, 2) if asked else None,
            "strong": [{"skill": k, "postings": demand[k], "shown": k in shown}
                       for k in _rank(demand) if k in mine][:6],
            "missing": [{"skill": k, "postings": demand[k]} for k in _rank(demand) if k not in mine][:6],
            "ready": _ready(members, mine, applied),
            "your_titles": [f["name"] for f in claimable
                            if pattern and f["kind"] in ("employment", "project", "education")
                            and pattern.search(f["name"])],
            "applications": len(sent), "responses": sum(map(analytics.responded, sent))}


def _unlock(postings, mine):
    """-> (every missing skill with what it would open, a short path of skills picked one after another)."""
    counted = [{**p, "asked": _needed(p)} for p in postings if len(p["asked"]) >= NAMED]
    demand = _counts(postings)
    rows = [{"skill": k, "postings": n, "required": sum(k in p["required"] for p in postings),
             "completes": sum(p["asked"] - mine == {k} for p in counted),
             "directions": sorted({p["direction"] for p in postings if k in p["asked"]})}
            for k, n in demand.items() if k not in mine]
    rows.sort(key=lambda r: (-r["completes"], -r["postings"], r["skill"].casefold()))
    repeated = _counts(counted)  # postings that need the skill, not merely name it beside their requirements
    have, path = set(mine), []
    waiting = [p for p in counted if not p["asked"] <= have]
    while waiting and len(path) < PATH:
        wanted = _counts(waiting)
        options = [k for k in wanted if k not in have and repeated[k] >= REPEATED]
        if not options:
            break
        best = min(options, key=lambda k: (-sum(p["asked"] - have == {k} for p in waiting), -wanted[k], k.casefold()))
        have.add(best)
        opened = [p for p in waiting if p["asked"] <= have]
        waiting = [p for p in waiting if not p["asked"] <= have]
        path.append({"skill": best, "newly_complete": len(opened), "postings": demand[best],
                     "complete_after": len(counted) - len(waiting)})
    while path and not path[-1]["newly_complete"]:
        path.pop()
    return rows, path


def _steps(data, claimable, demand, mine, shown):
    steps = []

    def add(kind, text):
        steps.append({"kind": kind, "text": text})

    if not any(f["kind"] == "employment" or f["kind"] == "project" for f in claimable):
        add("records", "Your facts hold no job or project. Add the ones you really have: a CV and this advice can "
                       "only use what is recorded.")
    unshown = [k for k in _rank(demand) if k in mine and k not in shown][:3]
    if unshown:
        add("evidence", f"Postings ask for {', '.join(unshown)}, which you list but no job, project or study line "
                        "shows. If you used it there, add that line.")
    ready = [r for d in data["directions"] for r in d["ready"]]
    ready.sort(key=lambda r: (len(r["missing"]), -r["held"], r["id"]))
    for row in ready[:3]:
        lacking = f"; not in your records: {', '.join(row['missing'])}" if row["missing"] else ""
        what = "required" if row["required"] else "named"
        if row["also"]:
            lacking += f"; it also names {', '.join(row['also'])}, not in your records"
        add("apply", f"Look at {row['title']} at {row['company']}: {row['held']} of {row['asked']} {what} skills are "
                     f"yours{lacking}."
                     + (f" {row['open']} other requirement(s) are still open: check them first." if row["open"] else ""))
    if not data["enough"]:
        naming, total = data["basis"]["naming"], data["basis"]["postings"]
        add("more", f"Only {naming} posting(s) naming a skill to read (of {total} stored): add or fetch more before "
                    "you decide what to learn or which direction to take.")
        return steps
    for row in data["path"][:2]:
        add("learn", f"{row['skill']}: named in {row['postings']} of {data['basis']['postings']} posting(s); with the "
                     f"skills before it, {row['complete_after']} of {data['basis']['named_skills']} postings that name "
                     f"two or more skills would ask for none you lack ({row['newly_complete']} more than before it). "
                     "If you already have it, record it instead.")
    return steps


def recommend(ws):
    """-> {"enough", "basis": {"postings", "naming", "blocked",
    "named_skills", "facts"},
    "directions": [{"direction", "source": "your lane"|"title wording", "postings", "enough", "asked_mentions",
                    "held_mentions", "coverage" (0-1 or None), "strong": [{"skill", "postings", "shown"}],
                    "missing": [{"skill", "postings"}], "ready": [{"id", "company", "title", "asked", "held",
                    "missing", "required", "open", "also"}], "your_titles": [str], "applications", "responses"}],
    "unlock": [{"skill", "postings", "required", "completes", "directions"}],
    "path": [{"skill", "postings", "newly_complete", "complete_after"}], "steps": [{"kind", "text"}]}

    Directions with fewer than MINIMUM postings come last and are marked."""
    blocked = []
    words, mine, postings = skills._postings(ws, blocked=blocked)
    claimable = [f for f in facts.load(ws) if f["status"] in facts.CLAIMABLE]
    records = tracker.records(ws) or []
    applied, shown = _applied(records), _shown(claimable, words)
    groups = {}
    for posting in postings:
        lane = posting["lane"]
        source = "title wording" if lane == skills.NO_LANE else "your lane"
        posting["direction"] = family(posting["title"]) if lane == skills.NO_LANE else lane
        groups.setdefault((posting["direction"], source), []).append(posting)
    directions = [_direction(name, source, members, mine, shown, applied, claimable, records)
                  for (name, source), members in groups.items()]
    directions.sort(key=lambda d: (d["direction"] == OTHER, not d["enough"],
                                   -(d["coverage"] if d["coverage"] is not None else -1), -d["postings"],
                                   d["direction"]))
    unlock, path = _unlock(postings, mine)
    naming = sum(bool(p["asked"]) for p in postings)
    data = {"enough": naming >= MINIMUM,
            "basis": {"postings": len(postings), "naming": naming, "blocked": len(blocked),
                      "named_skills": sum(len(p["asked"]) >= NAMED for p in postings), "facts": len(claimable)},
            "directions": directions, "unlock": unlock[:10], "path": path}
    data["steps"] = _steps(data, claimable, _counts(postings), mine, shown) if postings else [
        {"kind": "more", "text": "No postings to read yet. Add vacancies or fetch your sources first."}]
    return data


def report(data):
    """The recommendations as lines of text."""
    basis = data["basis"]
    left = f"; {basis['blocked']} blocked by your profile are left out" if basis["blocked"] else ""
    lines = [f"Based on {basis['postings']} stored posting(s) and {basis['facts']} fact(s){left}."]
    if data["directions"]:
        lines.append("Directions:")
    for d in data["directions"]:
        share = f"{d['held_mentions']}/{d['asked_mentions']} skill mentions are yours" if d["asked_mentions"] \
            else "no skill from the list is named"
        few = "" if d["enough"] else "  (too few to compare)"
        lines.append(f"  {d['direction']}: {d['postings']} posting(s), {share}{few}")
    if data["unlock"]:
        lines.append("Missing skills, by how many postings each one alone would complete:")
        lines += [f"  {r['skill']:<24} completes {r['completes']}, named in {r['postings']}, required by {r['required']}"
                  for r in data["unlock"][:5]]
    if data["steps"]:
        lines.append("Next steps:")
        lines += [f"  - {s['text']}" for s in data["steps"]]
    lines.append("These come from reading the postings' wording, which can miss or misread things.")
    return lines
