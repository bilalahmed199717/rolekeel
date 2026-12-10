"""Which skills the postings you could apply to keep asking for, and which of them you do not list.

A mention is counted, not a verified requirement. The vocabulary is a short list shipped with the program
(demo_data/skills.txt, one skill per line with other spellings after "|"), your own skills, and your fact registry.
"""
import functools
import re

from . import cache, discovery, facts, screening, shortlist, tracker
from .rules import sections
from .rules.common import PREFERRED, sentences
from .schema import WorkspaceError
from .workspace import demo_resource

NO_LANE = "(no lane)"
MINIMUM = 5  # fewer postings than this are not compared
# names that are also ordinary words ("excel at", "the rest of the team") count only when written as the product is
_AS_WRITTEN = frozenset(("excel", "rest", "react", "spark", "spring"))
_NOT_ASKED = re.compile(r"\b(?:no|keine?)\b[^,]{0,40}\b(?:required|necessary|needed|erforderlich|notwendig|n(?:ö|oe)tig)\b|"
                        r"\b(?:not|nicht)\s+(?:required|necessary|needed|erforderlich|notwendig|n(?:ö|oe)tig)\b", re.I)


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


def add_names(words, names):
    """Add skill names (for example a vacancy's required_skills) that the vocabulary does not know yet. -> words"""
    known = {n.casefold() for spellings in words.values() for n in spellings}
    for name in names:
        name = str(name).strip()
        if name and name.casefold() not in known:
            known.add(name.casefold())
            words[name] = [name]
    return words


def _spelling(name):
    # one-letter names such as "R" count only in capitals, so that ordinary words are not read as skills
    if len(name) <= 2:
        return re.escape(name)
    if name.casefold() in _AS_WRITTEN:
        written = name.upper() if name.casefold() == "rest" else name.capitalize()
        return f"(?:{re.escape(written)}|{re.escape(name.upper())})(?! (?:at|in) (?:a|an)\\b)"
    return f"(?i:{re.escape(name)})"


@functools.lru_cache(maxsize=4000)
def _pattern(names):
    parts = [_spelling(n) for n in sorted(names, key=len, reverse=True)]
    return re.compile(rf"(?<![\w+#.&-])(?:{'|'.join(parts)})(?![\w+#&-])")


def mentioned(text, words):
    """-> the skills a text names."""
    low = text.casefold()  # a name that is nowhere in the text needs no pattern
    return [key for key, names in words.items()
            if any(n.casefold() in low for n in names) and _pattern(tuple(names)).search(text)]


def held(ws, profile, words):
    """Skills your profile or claimable facts list."""
    mine = {str(s).casefold() for s in profile.get("skills", [])}
    for fact in facts.load(ws):
        if fact["status"] in facts.CLAIMABLE:
            mine |= {n.casefold() for n in [fact["name"], *fact.get("also", [])]}
    return {key for key, names in words.items() if mine & {n.casefold() for n in names}}


def asked_in(vacancy, words):
    """-> (skills a posting asks for, skills it only calls nice to have). A sentence saying something is not needed
    counts as neither."""
    required = [f"{s}." for s in vacancy.get("required_skills", [])]
    parts = [p for p in sentences(f"{vacancy['title']}. {vacancy['description']}") if not _NOT_ASKED.search(p)]
    nice = sections.split(vacancy["description"])[1]
    soft = [p for p in parts if p in nice or PREFERRED.search(p)]
    strong = set(mentioned(" . ".join([p for p in parts if p not in soft] + required), words))
    return strong, set(mentioned(" . ".join(soft), words)) - strong


def _lane_names(ws):
    """-> a function (discovery state entry, vacancy) -> lane name."""
    lanes = []
    if (ws.root / "sources.toml").is_file():
        try:
            lanes = discovery.configuration(ws)[1]
        except WorkspaceError:
            pass  # reading sources reports it; here a vacancy then keeps only the lane it was found in

    def lane_of(entry, vacancy):
        return entry.get("lane") or (lanes and discovery.lane_of(vacancy["title"], {}, lanes)) or NO_LANE

    return lane_of


def _postings(ws, lane=None, blocked=None):
    """-> (words, yours, [posting]) over vacancies you could still consider (not blocked, not dismissed)."""
    profile = ws.profile()
    words = vocabulary(ws, profile)
    state = discovery.load(ws)["vacancies"]
    lane_of = _lane_names(ws)
    found = []
    titles = shortlist.target_titles(ws)  # as the other lists ask, so that stored assessments are shared
    with cache.opened(ws) as store:
        _open_postings(ws, lane, blocked, profile, titles, store, words, state, lane_of, found)
    mine = held(ws, profile, words)
    postings = []
    for vacancy_id, name, vacancy in found:
        strong, soft = asked_in(vacancy, words)
        postings.append({"id": vacancy_id, "company": vacancy["company"], "title": vacancy["title"], "lane": name,
                         "asked": strong, "preferred": soft})
    return words, mine, postings


def _open_postings(ws, lane, blocked, profile, titles, store, words, state, lane_of, found):
    for vacancy_id in ws.vacancy_ids():
        entry = state.get(vacancy_id, {})
        if entry.get("dismissed"):
            continue
        try:
            vacancy = ws.vacancy(vacancy_id)
        except (WorkspaceError, ValueError):
            continue
        name = lane_of(entry, vacancy)
        if lane and name != lane:
            continue
        if screening.assess(vacancy, profile, titles=titles, store=store)["decision"] == screening.BLOCKED:
            if blocked is not None:
                blocked.append(vacancy_id)
            continue
        found.append((vacancy_id, name, vacancy))
        add_names(words, vacancy.get("required_skills", []))


def _count(postings, field):
    counts = {}
    for posting in postings:
        for key in posting[field]:
            counts[key] = counts.get(key, 0) + 1
    return counts


def _ordered(counts):
    return sorted(counts, key=lambda k: (-counts[k], k.casefold()))


def _fit(mine, postings, minimum):
    lanes = []
    for name in sorted({p["lane"] for p in postings}):
        members = [p for p in postings if p["lane"] == name]
        demand = _count(members, "asked")
        asked = sum(demand.values())
        have = sum(n for k, n in demand.items() if k in mine)
        lanes.append({"lane": name, "postings": len(members), "asked_mentions": asked, "held_mentions": have,
                      "coverage": round(have / asked, 2) if asked else None, "enough": len(members) >= minimum,
                      "yours": [k for k in _ordered(demand) if k in mine][:5],
                      "missing": [k for k in _ordered(demand) if k not in mine][:5]})
    lanes.sort(key=lambda r: (not r["enough"], -(r["coverage"] if r["coverage"] is not None else -1),
                              -r["postings"], r["lane"]))
    closest = [{"id": p["id"], "company": p["company"], "title": p["title"], "lane": p["lane"],
                "asked": len(p["asked"]), "held": len(p["asked"] & mine),
                "missing": sorted(p["asked"] - mine, key=str.casefold)}
               for p in postings if len(p["asked"]) >= 2 and p["asked"] & mine]  # one named skill says little
    closest.sort(key=lambda r: (-r["held"] / r["asked"], -r["held"], r["id"]))
    return {"minimum": minimum, "lanes": lanes, "closest": closest[:5]}


def fit(ws, lane=None, minimum=MINIMUM):
    """Which lanes and postings your recorded skills cover best.

    -> {"minimum", "lanes": [{"lane", "postings", "asked_mentions", "held_mentions", "coverage" (0-1, or None when
    no skill is named), "enough", "yours", "missing"}], "closest": [{"id", "company", "title", "lane", "asked",
    "held", "missing"}]}. Lanes with fewer than `minimum` postings are marked and come last."""
    _, mine, postings = _postings(ws, lane)
    return _fit(mine, postings, minimum)


def _recommendations(n, missing, found):
    if not n:
        return []
    if n < MINIMUM:
        return [f"Only {n} posting(s) to read: too few to plan learning around. Add or fetch more first."]
    out = [f"{row['skill']} is asked for in {row['postings']} of {n} postings and is not in your records. "
           "If you already have it, record it as a fact; if not, it is a candidate to learn."
           for row in [r for r in missing if r["postings"] >= 2][:3]]
    ranked = [r for r in found["lanes"] if r["enough"] and r["coverage"] is not None and r["lane"] != NO_LANE]
    if len(ranked) > 1:
        best = ranked[0]
        out.append(f"Your recorded skills cover most in the lane {best['lane']}: {best['held_mentions']} of "
                   f"{best['asked_mentions']} skill mentions in {best['postings']} postings.")
    return out


def gaps(ws, lane=None, limit=15):
    """Counts over vacancies you could still consider (not blocked, not dismissed), including ones you applied to.

    -> {"postings", "missing": [{"skill", "postings", "as_preferred"}], "yours": [the same], "unused": [skill],
    "applications", "fit": see fit(), "recommendations": [text]}"""
    _, mine, postings = _postings(ws, lane)
    demand = _count(postings, "asked")
    preferred = _count(postings, "preferred")

    def ranked(keys):
        rows = [{"skill": k, "postings": demand.get(k, 0), "as_preferred": preferred.get(k, 0)} for k in keys]
        return sorted(rows, key=lambda r: (-r["postings"], -r["as_preferred"], r["skill"].casefold()))[:limit]

    asked = set(demand) | set(preferred)
    missing, found = ranked(asked - mine), _fit(mine, postings, MINIMUM)
    return {"postings": len(postings), "missing": missing, "yours": ranked(asked & mine),
            "unused": sorted(mine - asked, key=str.casefold)[:limit],
            "applications": len(tracker.records(ws) or []), "fit": found,
            "recommendations": _recommendations(len(postings), missing, found)}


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
    for row in data.get("fit", {}).get("lanes", []):
        if row["coverage"] is not None:
            few = "" if row["enough"] else "  (too few to compare)"
            lines.append(f"Lane {row['lane']}: {row['held_mentions']}/{row['asked_mentions']} skill mentions are yours "
                         f"in {row['postings']} posting(s){few}")
    lines += data.get("recommendations", [])
    lines.append("A mention is counted, not a checked requirement. Learn a skill because the work interests you and recurs.")
    return lines
