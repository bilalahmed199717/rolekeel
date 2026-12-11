"""The daily shortlist: which stored vacancies deserve your time first, and why.

The order is fixed and visible: roles in another field go last; then a listing that names only other countries; then
how close the role is: your field before a neighbouring or unrecognised one, and a title far above your years after
both; then eligibility, doubt about having applied before, whether the vacancy was checked as open, your lane
priority, and one fit number (see `priority`: how close the role is to your field, how much of the posting's wording is of your field, years
you are short, the title's seniority, another kind of job than you asked for, competitiveness), then skills of yours the posting mentions, open questions, age. None of this is a probability of
success, and a model's advice never changes the order.
"""
import re
from datetime import date

from . import cache, discovery, duplicates, places, relevance, screening, tracker
from .location import expand
from .schema import WorkspaceError, code

_DONE = ("applied", "assessment", "interview", "offer", "rejected", "withdrawn")


def skills_mentioned(vacancy, profile):
    """Your skills that the posting names. A mention is evidence of overlap, not proof of a requirement."""
    text = f"{vacancy.get('title', '')}\n{vacancy.get('description', '')}"
    return [s for s in profile.get("skills", [])
            if len(s.strip()) > 1 and re.search(rf"(?<![\w+#]){re.escape(s.strip())}(?![\w+#])", text, re.I)]


def elsewhere(vacancy, profile):
    """Countries a listing names (location line, or a remote job's country), when none of them is where you live or may
    work. Used for the order and an open question only: that is not a statement about who may apply, so it never
    excludes."""
    remote = str(vacancy.get("arrangement") or "").lower() == "remote"
    if vacancy.get("remote_countries") or vacancy.get("country") and not remote:
        return []  # recorded facts are judged by screening
    named = places.named(vacancy.get("location"))
    if vacancy.get("country"):
        named.add(code(vacancy["country"]))
    mine = {code(c) for c in profile.get("work_authorisation", [])}
    mine.add(code(profile.get("location", {}).get("country")))
    return sorted(named) if named and not named & mine else []


def satisfied(vacancy, profile):
    """Requirements the records positively confirm. Silence in a posting confirms nothing."""
    found = []
    country = code(vacancy.get("country"))
    authorised = {code(c) for c in profile.get("work_authorisation", [])}
    arrangement = str(vacancy.get("arrangement") or "").lower()
    if arrangement == "remote" and vacancy.get("remote_countries"):
        allowed, _, worldwide = expand(vacancy.get("remote_countries"), profile.get("regions", {}))
        home = code(profile.get("location", {}).get("country"))
        if worldwide or home and home in allowed:
            found.append("remote work is open to where you live")
    elif country and country in authorised:
        found.append(f"your profile confirms work authorisation for {country}")
    levels = {k.lower(): str(v).upper() for k, v in profile.get("languages", {}).items()}
    for name, needed in (vacancy.get("required_languages") or {}).items():
        have = levels.get(name.lower(), "NONE")
        if screening.RANK[have.lower()] >= screening.RANK[str(needed).lower()]:
            found.append(f"{name.title()} {str(needed).upper()} (you: {screening.level_name(have.lower())})")
    held = {str(s).casefold() for s in profile.get("skills", [])}
    required = [s for s in vacancy.get("required_skills", []) if s.casefold() in held]
    if required:
        found.append("required skills you have: " + ", ".join(required))
    return found


def _age(entry, today):
    try:
        return (today - date.fromisoformat(entry.get("published") or entry.get("first_seen") or "")).days
    except ValueError:
        return None


def _next_step(ws, vacancy_id, vacancy, result, state, questions):
    if state != discovery.OPEN_NOW:
        if vacancy.get("url"):
            return (f"Check it is still open: rolekeel verify {vacancy_id}  (or open {vacancy['url']} and record "
                    "what you see with --seen open|closed)")
        return f"Find the posting and record what you see: rolekeel verify {vacancy_id} --seen open|closed"
    if result["decision"] == screening.REVIEW:
        return "Settle first: " + questions[0]
    documents = ws.documents / vacancy_id
    if not any(p.is_file() for p in documents.glob("*")):
        return f"Put your CV in documents/{vacancy_id}/ and run: rolekeel review {vacancy_id}"
    return f"rolekeel review {vacancy_id}"


def target_titles(ws):
    """The job titles you search for in sources.toml: [target] and your lanes."""
    try:
        return discovery.search_titles(ws, lanes=discovery.configuration(ws)[1])
    except WorkspaceError:
        return []


# fit points: relevance is 0-100, with 20 between "on", "adjacent" and "unknown"
YEAR_POINTS = 8         # per year of experience the posting asks for and you lack, at most five
TITLE_POINTS = 4        # per year you are short of what a senior or head title usually means, at most five
COMPETITIVENESS_POINTS = {"strong": 6, "weak": -6}


OUT_OF_REACH = 2  # years short of a senior or head title from which it comes after the roles at your level


def tier(fit):
    """0 your field, 1 next to it or not recognised, and 2 more when the title is far above your years. A job that
    is open and eligible but in a neighbouring field must not stand above your own work with a question to settle."""
    return (fit["level"] != relevance.ON) + 2 * (fit.get("seniority_gap", 0) >= OUT_OF_REACH)


def priority(result):
    """How far up a vacancy belongs, from a `screening.assess` result. It orders; it never excludes."""
    fit = result["relevance"]
    return (relevance.fit_points(fit)
            - YEAR_POINTS * min(result["experience_gap"], 5)
            - TITLE_POINTS * min(fit.get("seniority_gap", 0), 5)
            + COMPETITIVENESS_POINTS.get((result.get("competitiveness") or {}).get("level"), 0))


def build(ws, today=None, lane=None):
    """-> (ordered items, counts of what was left out and why)."""
    today = today or date.today()
    profile, history, state = ws.profile(), tracker.records(ws), discovery.load(ws)
    lanes, titles = discovery.lane_order(ws), target_titles(ws)
    status = {r.get("id"): r.get("status") for r in history or []}
    seen_before = None if history is None else duplicates.Index(history)
    left_out = {"already handled": 0, "dismissed": 0, "closed": 0, "blocked": 0, "applied before": 0, "unreadable": 0}
    items = []
    try:
        outside = discovery.outside_search(ws)
    except (WorkspaceError, ValueError):  # an unreadable sources.toml is reported where it is read
        outside = lambda vacancy, entry: False
    with cache.opened(ws) as store:
        assess = lambda vacancy: screening.assess(vacancy, profile, titles=titles, store=store)
        _collect(ws, today, lane, items, left_out, assess, profile, state, lanes, status, seen_before, outside)
    items.sort(key=lambda item: item["order"])
    return items, {k: v for k, v in left_out.items() if v}


def _collect(ws, today, lane, items, left_out, assess, profile, state, lanes, status, seen_before, outside):
    for vacancy_id in ws.vacancy_ids():
        try:
            vacancy = ws.vacancy(vacancy_id)
        except (ValueError, WorkspaceError):
            left_out["unreadable"] += 1
            continue
        entry = state["vacancies"].get(vacancy_id, {})
        if lane and entry.get("lane") != lane:
            continue
        if status.get(vacancy_id) in _DONE:
            left_out["already handled"] += 1
            continue
        if entry.get("dismissed"):
            left_out["dismissed"] += 1
            continue
        if outside(vacancy, entry):
            left_out["outside your countries"] = left_out.get("outside your countries", 0) + 1
            continue
        verification = discovery.verification(entry, today)
        if verification == discovery.CLOSED:
            left_out["closed"] += 1
            continue
        result = assess(vacancy)
        if result["decision"] == screening.BLOCKED:
            left_out["blocked"] += 1
            continue
        duplicate = duplicates.check(vacancy, seen_before)
        if duplicate["decision"] in duplicates.BLOCKING:
            left_out["applied before"] += 1
            continue
        questions = [text for severity, text in result["reasons"] if severity == "review"]
        if duplicate["decision"] == duplicates.NEEDS_REVIEW:
            seen = ", ".join(str(e[0]) for e in duplicate["evidence"]) or duplicate.get("note", "")
            questions.append(f"You may have applied to this before ({seen}).")
        away = elsewhere(vacancy, profile)
        if away:
            questions.insert(0, f"Its location names {', '.join(away)}: not where you live or may work.")
        if verification == discovery.INACCESSIBLE:
            questions.append("The source could not be read at the last check, so it may or may not still be open.")
        elif verification == discovery.UNVERIFIED:
            questions.append("Nobody has checked that this is still open.")
        elif verification == discovery.OPEN_STALE:
            questions.append(f"Last confirmed open on {entry.get('checked_on')}.")
        skills, age = skills_mentioned(vacancy, profile), _age(entry, today)
        fit, gap = result["relevance"], result["experience_gap"]
        why = []
        if entry.get("found_by"):
            why.append(f"not one of your job titles, taken because {entry['found_by']}")
        if entry.get("lane"):
            why.append(f"lane '{entry['lane']}'")
        if skills:
            why.append("the posting mentions " + ", ".join(skills[:6]))
        if fit["level"] != relevance.UNKNOWN:
            why.append({relevance.ON: "in your field", relevance.ADJACENT: "next to your field",
                        relevance.UNRELATED: "in another field"}[fit["level"]])
        if fit.get("seniority_gap"):
            why.append(f"{fit['seniority']} title")
        if fit.get("other_kind"):
            why.append(fit["other_kind"])
        strength = (result.get("competitiveness") or {}).get("level")
        if strength in COMPETITIVENESS_POINTS:
            why.append(f"{strength} competitiveness")
        if gap:
            why.append(f"asks {gap:g} more year(s) of experience than you have")
        if verification in (discovery.OPEN_NOW, discovery.OPEN_STALE):
            why.append(f"confirmed open on {entry.get('checked_on')}")
        if age is not None:
            why.append(f"{'published' if entry.get('published') else 'first seen'} {age} day(s) ago")
        order = (fit["level"] == relevance.UNRELATED, bool(away), tier(fit), result["decision"] != screening.ELIGIBLE,
                 duplicate["decision"] == duplicates.NEEDS_REVIEW,
                 [discovery.OPEN_NOW, discovery.OPEN_STALE, discovery.UNVERIFIED, discovery.INACCESSIBLE].index(verification),
                 lanes.get(entry.get("lane"), len(lanes)), -priority(result), -len(skills), len(questions),
                 age if age is not None else 10 ** 6, vacancy_id)
        items.append({"id": vacancy_id, "company": vacancy["company"], "title": vacancy["title"],
                      "url": vacancy.get("url", ""), "decision": result["decision"], "verification": verification,
                      "relevance": fit, "experience_gap": gap,
                      "why": why, "meets": satisfied(vacancy, profile), "uncertain": questions,
                      "notes": [text for severity, text in result["reasons"] if severity == "note"],
                      "confirm": list(dict.fromkeys(r["quote"] for r in result["requirements"] if r.get("routine")
                                                    and r["mandatory"] and r["status"] == "unknown")),
                      "next": _next_step(ws, vacancy_id, vacancy, result, verification, questions), "order": order})


def report(items, left_out, limit=5):
    lines = []
    for number, item in enumerate(items[:limit], start=1):
        lines.append(f"{number}. {item['company']} | {item['title']}")
        lines.append(f"   {item['decision']} · {item['verification']} · id {item['id']}")
        lines.append("   Why      : " + ("; ".join(item["why"]) or "nothing in the records speaks for it yet"))
        lines.append("   Confirmed: " + ("; ".join(item["meets"]) or "nothing positively confirmed"))
        for text in item["uncertain"][:3]:
            lines.append("   Open     : " + text)
        if len(item["uncertain"]) > 3:
            lines.append(f"   Open     : and {len(item['uncertain']) - 3} more (rolekeel screen {item['id']})")
        if item["confirm"]:  # listed, not decided: shifts and routine checks
            more = f"; and {len(item['confirm']) - 3} more (rolekeel screen {item['id']})" if len(item["confirm"]) > 3 else ""
            lines.append("   Confirm  : you can meet " + "; ".join(f'"{q[:90]}"' for q in item["confirm"][:3]) + "?" + more)
        lines.append("   Next     : " + item["next"])
    if not items:
        lines.append("Nothing to shortlist. Add vacancies (rolekeel add) or run your sources (rolekeel fetch).")
    elif len(items) > limit:
        lines.append(f"... and {len(items) - limit} more; use --limit to see them.")
    if left_out:
        lines.append("Left out: " + ", ".join(f"{count} {reason}" for reason, count in left_out.items()))
    return lines
