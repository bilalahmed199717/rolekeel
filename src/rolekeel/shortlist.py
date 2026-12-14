"""The daily shortlist: which stored vacancies deserve your time first, and why.

The order is fixed and visible. First comes how well the role fits you (`reach`): your field before a neighbouring or
unrecognised one, and within it the roles that also match your place in the work (a teacher is not shown assistants
first), your level (nothing asking years you do not have, nothing far below the years you do have), the kind of job you
listed, and a place you could reach. Only then comes what must still be answered: a posting that asks you nothing goes
before one that asks something, and a note about the posting itself ("the language was not recognised", "nobody checked
that it is open") is not a question. Then eligibility, doubt about having applied before, your lane priority, one fit
number (see `priority`), skills of yours the posting mentions, age. Postings that are the same job listed twice are
shown once. None of this is a probability of success, and a model's advice never changes the order.

What you chose earlier moves a posting by one step at most: like one you applied to, it comes a step up; like one you
dismissed, a step down. The reason is always written beside it.
"""
import re
from datetime import date

from . import boards, cache, discovery, duplicates, places, relevance, screening, tracker
from .location import expand
from .schema import WorkspaceError, code, is_country_code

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
    if places.partly_read(vacancy.get("location")):
        return []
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
        skip = {t.casefold() for t in discovery.income_titles(ws)}
        return [t for t in discovery.search_titles(ws, lanes=discovery.configuration(ws)[1]) if t.casefold() not in skip]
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


# ------------------------------------------------------------------------------------------------------ how well it fits
BEST, WORTH, STRETCH, ASIDE = 0, 1, 2, 3
BEST_SHARE = 0.8  # of a posting's field words, the part that is in your fields, for "best" without a title or stage signal
BUCKETS = ("best matches", "worth a look", "a stretch", "set aside")
_VERIFY = re.compile(r"Nobody has checked|Last confirmed open|could not be read at the last check", re.I)
_CHECK = re.compile(r"language of the posting was not recognised|appears to be in [\w ]+\. There are no wording rules|"
                    r"Only the start of the advert|"
                    # a standing condition of the person's own permit, and a posting in a language that is not theirs: a note to
                    # follow up on the posting, not a question one answer settles; both stay REVIEW reasons
                    r"Your permission to work in [\w ]{1,40} has conditions|Weekly hours are not stated; your limit|"
                    r"is written in [\w ]+, which your profile does not list", re.I)
_KM = re.compile(r"about (\d[\d,.]*) km from you", re.I)
_EMPLOYMENT_TYPE = re.compile(r"Employment type '([\w -]+)' is not one you listed", re.I)


def question_kind(text):
    """"verify" (a state of the posting: nobody checked it is open), "check" (a note that only you can follow up: the
    posting's language is not read) or "answer" (something you can answer, once)."""
    return "verify" if _VERIFY.search(text) else "check" if _CHECK.search(text) else "answer"


def km_away(questions):
    found = [float(m.group(1).replace(",", "")) for q in questions for m in [_KM.search(q)] if m]
    return max(found) if found else None


NEAR_ENOUGH_KM = 100
BEYOND_COMMUTE_KM = 300  # far beyond a daily journey: for someone who will not move, it goes below what can be reached


def reach(result, profile, questions):
    """-> (grade 0-3, for, against): how well this fits your field, your place in the work, your level, the kind of job
    you listed and where you live. 0 fits; 1 fits with one thing to weigh; 2 a stretch; 3 another field. It orders and
    explains; it never excludes."""
    fit = result["relevance"]
    level = fit["level"]
    points = {relevance.ON: 0, relevance.ADJACENT: 1, relevance.UNKNOWN: 1, relevance.UNRELATED: 3}[level]
    weigh, years = [], profile.get("years_experience")
    mine = f"{float(years):g} year(s)" if years is not None else "your years"
    if fit.get("role_gap"):
        weigh.append((1, fit["role_gap"]))
    if fit.get("other_kind"):
        weigh.append((1, fit["other_kind"]))
    gap = result["experience_gap"]
    if gap >= 4:
        weigh.append((2, f"asks about {gap:g} years more than you have"))
    elif gap >= 2:
        weigh.append((1, f"asks about {gap:g} years more than you have"))
    seniority_gap = fit.get("seniority_gap", 0)
    if seniority_gap >= OUT_OF_REACH:
        weigh.append((2, f"a {fit['seniority']} title; you have {mine}"))
    elif seniority_gap > 0:
        weigh.append((1, f"a {fit['seniority']} title; you have {mine}"))
    km = km_away(questions)
    if km and km >= NEAR_ENOUGH_KM and str(profile.get("location", {}).get("relocate", "")) == "no":
        weigh.append((2 if km >= BEYOND_COMMUTE_KM else 1, f"about {km:g} km from you, and you will not move"))
    if fit.get("open_application"):
        weigh.append((4, "an open application, not a particular job"))
    total = points + sum(p for p, _ in weigh)
    grade = ASIDE if level == relevance.UNRELATED else BEST if total == 0 else WORTH if total == 1 else STRETCH if total <= 3 else ASIDE
    # "best" has to say something. Someone starting out: the title is one they look for, or the posting is worded for their
    # stage (professional relevance and stage together). Others: the title, or nearly all of what the posting asks for is in
    # their fields. A job that merely touches the field, with nothing against it, is "worth a look".
    if grade == BEST:
        strong = fit.get("title_match") or (fit.get("entry") == "entry" if fit.get("early") else fit.get("share", 0) >= BEST_SHARE)
        # a title that names no field ("Product Manager") whose text mentions yours touches it: not a best match
        if not strong or (fit.get("from_text") and not fit.get("title_match")):
            grade = WORTH
    good = []
    if fit.get("title_match"):
        good.append("its title matches one you look for")
    if fit.get("early") and fit.get("entry") == "entry":
        good.append("worded for people starting out, and you have under two years of experience")
    if level == relevance.ON:
        field = ", ".join(fit.get("fields", [])[:2])
        good.append("in your field" + (f" ({field})" if field else ""))
    elif level == relevance.ADJACENT:
        good.append("next to your field")
    elif level == relevance.UNKNOWN:
        good.append("its field could not be read; judged by your own words only")
    else:
        good.append("in another field")
    return grade, good, [text for _, text in weigh]


def _words(title):
    return {w for w in relevance._words(title) if len(w) >= 4}


def _similar(title, others):
    """The title in `others` that shares at least half the words, else None."""
    mine = _words(title)
    best, found = 0.0, None
    for other in others:
        theirs = _words(other)
        shared = mine & theirs
        score = len(shared) / max(1, len(mine | theirs))
        if shared and score >= 0.5 and (len(shared) >= 2 or mine == theirs) and score > best:
            best, found = score, other
    return found


def taste(ws, state, history):
    """-> (titles you applied to, titles you dismissed): what you chose, in your own records."""
    applied, dismissed = [], []
    for record in history or []:
        if record.get("status") in ("applied", "assessment", "interview", "offer"):
            try:
                applied.append(ws.vacancy(record.get("id"))["title"])
            except (WorkspaceError, ValueError, TypeError):
                if record.get("title"):
                    applied.append(str(record["title"]))
    for vacancy_id, entry in state["vacancies"].items():
        if entry.get("dismissed") and not str(entry["dismissed"]).startswith(GROUP_DISMISSAL):
            try:
                dismissed.append(ws.vacancy(vacancy_id)["title"])
            except (WorkspaceError, ValueError):
                pass
    return applied, dismissed


_REGION_WORDS = frozenset({"remote", "emea", "europe", "eu", "apac", "latam", "worldwide", "global"})


def _same_posting(item):
    """Two listings of one job (another source, another id) have the same employer, title and town."""
    town = re.split(r"[,;/(]", str(item["location"]))[0]
    title = str(item["title"])
    while True:  # "Engineer | Spain | Remote": the same job once per country
        tail = re.search(r"\s+[|\u2013\u2014-]\s+([^|\u2013\u2014-]{2,30})$", title)
        word = tail.group(1).strip() if tail else ""
        if not tail or not (is_country_code(places.country_code(word)) or word.casefold() in _REGION_WORDS):
            break
        title = title[:tail.start()]
    return (duplicates._fold(item["company"]).strip(), " ".join(re.findall(r"\w+", duplicates._fold(title))),
            duplicates._fold(town).strip())


def _stage(vacancy, profile):
    """0 a posting meant for someone at the person's career stage (a student or beginner is shown posts worded for
    beginners and the types of work they listed), 1 nothing said, 2 a senior posting. Nobody else is ordered by it."""
    if not relevance.early_career(profile):
        return 1
    signal = relevance.entry_signal(vacancy.get("title"), vacancy.get("description") or "")
    wanted = [str(t).casefold() for t in profile.get("employment_types", [])]
    kind = str(vacancy.get("employment_type") or "").casefold()
    return 0 if signal == "entry" or (kind and kind in wanted and kind != "full-time") else 2 if signal == "senior" else 1


def _closeness(fit, title, wanted):
    """How near the occupation is: 0 your field and your kind of role ("Growth Analyst" for a data analyst), 1 your field
    by its title, 2 your field only by the wording of the posting, 3 next to your field or unclear."""
    if fit["level"] != relevance.ON or relevance.teaches_only(title, wanted):
        return 3
    if fit.get("from_text"):
        return 2
    heads = {words[-1] for words in (re.findall(r"\w+", t.casefold()) for t in wanted) if words and len(words[-1]) >= 5}
    return 0 if any(word.endswith(head) for word in re.findall(r"\w+", str(title).casefold()) for head in heads) else 1


def _order(item):
    parts = item["_parts"]
    # the occupation comes before the career stage: an entry-level job next to your field is below a job in it, though a
    # posting for senior people stays below both
    return (parts["track"], item["grade"], parts["away"], parts["far"], parts["named"], parts["stage"] == 2, parts["close"],
            parts["stage"], parts["asks"], parts["decision"], parts["review"],
            parts["verification"], parts["lane"], parts["priority"], parts["skills"], parts["questions"], parts["age"], item["id"])


QUIET_BELOW = 0.2   # a source of which at most this share of the postings fits you well is noisy
QUIET_FROM = 6      # ...once it has given at least this many postings


def build(ws, today=None, lane=None, unread=None, store=None):
    """-> (ordered items, counts of what was left out and why).

    With `unread` (a list) and a `store`, nothing is read here: a posting that has not been read yet is put in `unread`
    (as a short row) and is neither shown as a recommendation nor counted as left out."""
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
    if unread is not None:
        prepared = screening.Prepared(profile, titles)
        assess = lambda vacancy: screening.peek(vacancy, profile, titles=titles, store=store, prepared=prepared)
        _collect(ws, today, lane, items, left_out, assess, profile, state, lanes, status, seen_before, outside, unread)
    else:
        with cache.opened(ws) as store:
            assess = lambda vacancy: screening.assess(vacancy, profile, titles=titles, store=store)
            _collect(ws, today, lane, items, left_out, assess, profile, state, lanes, status, seen_before, outside)
    _choices(ws, state, history, items)
    _collapse(items, left_out)
    _quiet(items)
    for item in items:
        item["bucket"] = BUCKETS[item["grade"]]
        item["order"] = _order(item)
        del item["_parts"]
    items.sort(key=lambda item: item["order"])
    return items, {k: v for k, v in left_out.items() if v}


def _choices(ws, state, history, items):
    """What you applied to and what you dismissed moves a similar posting one step."""
    applied, dismissed = taste(ws, state, history)
    if not (applied or dismissed):
        return
    for item in items:
        if item["grade"] >= ASIDE:
            continue
        liked, disliked = _similar(item["title"], applied), _similar(item["title"], dismissed)
        if liked and not disliked and item["grade"] > BEST:
            item["grade"] -= 1
            item["reasons_plain"]["for"].append(f'similar to a job you applied to: "{liked}"')
        elif disliked and not liked:
            item["grade"] += 1
            item["reasons_plain"]["against"].append(f'similar to a job you dismissed: "{disliked}"')


def _collapse(items, left_out):
    """The same job listed by two sources, or twice by one, is shown once; the others are named on it."""
    items.sort(key=lambda item: (item["grade"], item["id"]))
    first = {}
    for item in list(items):
        key = _same_posting(item)
        if not key[0] or not key[1]:
            continue
        if key in first:
            kept = first[key]
            kept["also_listed"].append({"id": item["id"], "source": item["source"], "url": item["url"]})
            items.remove(item)
            left_out["same job listed again"] = left_out.get("same job listed again", 0) + 1
        else:
            first[key] = item


def _quiet(items):
    """A source whose postings mostly do not fit you does not get the benefit of the doubt: what it gives beyond the
    ones that fit well is set aside (and counted), not shown as if it were a recommendation."""
    by_source = {}
    for item in items:
        by_source.setdefault(item["source"], []).append(item)
    for source, rows in by_source.items():
        good = sum(1 for r in rows if r["grade"] <= WORTH)
        if len(rows) >= QUIET_FROM and good <= QUIET_BELOW * len(rows):
            for r in rows:
                r["noisy"] = True
                if r["grade"] == STRETCH:
                    r["grade"] = ASIDE
                    r["reasons_plain"]["against"].append("this source mostly gives postings that do not fit you")


def _collect(ws, today, lane, items, left_out, assess, profile, state, lanes, status, seen_before, outside, unread=None):
    titles = target_titles(ws)
    lane_kind = discovery.lane_kinds(ws)
    income_words = [w.casefold() for w in discovery.income_titles(ws)]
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
        if result is None:  # not read yet: said so, never shown as fitting and never hidden
            unread.append({"id": vacancy_id, "company": vacancy["company"], "title": vacancy["title"],
                           "location": vacancy.get("location", ""), "url": vacancy.get("url", "")})
            continue
        if result["decision"] == screening.BLOCKED:
            left_out["blocked"] += 1
            continue
        duplicate = duplicates.check(vacancy, seen_before)
        if duplicate["decision"] in duplicates.BLOCKING:
            left_out["applied before"] += 1
            continue
        questions = [text for severity, text in result["reasons"] if severity == "review"]
        employer = duplicates.employer_history(vacancy, seen_before)
        if duplicate["decision"] == duplicates.NEEDS_REVIEW:
            seen = ", ".join(str(e[0]) for e in duplicate["evidence"]) or duplicate.get("note", "")
            questions.append(f"You may have applied to this before ({seen}).")
        remembered = standing_answers(profile)  # a question you answered "yes" once, for every posting that asks it
        questions = [q for q in questions if not ((n := note_concept(q)) and remembered.get(n[0]) == "yes")]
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
        # a job found by an immediate-income lane that is not in the person's occupation is a different kind of
        # recommendation: it is shown on its own track, graded by its own fit (level, distance), never "in your field"
        track = ("income" if lane_kind.get(entry.get("lane")) == "income" and fit["level"] in (relevance.UNRELATED, relevance.UNKNOWN)
                 and (any(w in str(vacancy.get("title") or "").casefold() for w in income_words)
                      or boards.employment_kinds(str(vacancy.get("title") or ""))) else "career")  # the TITLE is the kind of job
        why = []
        if entry.get("found_by"):
            why.append(f"not one of your job titles, taken because {entry['found_by']}")
        if entry.get("lane"):
            why.append(f"lane '{entry['lane']}'")
        if skills:
            why.append("the posting mentions " + ", ".join(skills[:6]))
        if track == "income":
            why.append("immediate-income work, separate from your career roles")
        elif fit["level"] != relevance.UNKNOWN:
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
        kinds = [question_kind(text) for text in questions]
        if track == "income":
            grade, good, weigh = reach({**result, "relevance": {**fit, "level": relevance.ON}}, profile, questions)
            good = [g for g in good if not g.startswith("in your field")]
            good.insert(0, f"immediate-income lane '{entry.get('lane')}', kept apart from your career roles")
        else:
            grade, good, weigh = reach(result, profile, questions)
        if skills:
            good.append("mentions your skills: " + ", ".join(skills[:5]))
        if strength == "strong":
            good.append("a strong application is possible")
        elif strength == "weak":
            weigh.append("a weak application: " + "; ".join((result["competitiveness"].get("gaps") or [""])[:2]).strip("; "))
        if away:
            grade = min(grade + 1, STRETCH) if grade < ASIDE else grade
            weigh.append(f"names {', '.join(away)}, not where you live or may work")
        if employer:  # the employer, not necessarily this vacancy: said plainly and never counted as a question
            when = f", last on {employer['last_on']}" if employer["last_on"] else ""
            weigh.append(f"you applied to this employer {employer['count']} time(s) before{when} "
                         f"({employer['last_status']}); that does not make this vacancy a repeat")
        asks = sum(kind == "answer" for kind in kinds)
        if asks:
            weigh.append(f"asks you {asks} question(s)")
        if verification in (discovery.OPEN_NOW, discovery.OPEN_STALE):
            good.append(f"confirmed open on {entry.get('checked_on')}")
        parts = {"track": track == "income", "unrelated": fit["level"] == relevance.UNRELATED, "named": not fit.get("title_match"),
                 "stage": _stage(vacancy, profile), "away": bool(away), "far": bool(km_away(questions) and km_away(questions) >= BEYOND_COMMUTE_KM and
                                                   str(profile.get("location", {}).get("relocate", "")) == "no"),
                 "close": _closeness(fit, vacancy.get("title"), titles),
                 "asks": asks > 0,
                 "decision": result["decision"] != screening.ELIGIBLE,
                 "review": duplicate["decision"] == duplicates.NEEDS_REVIEW, "priority": -priority(result),
                 "verification": [discovery.OPEN_NOW, discovery.OPEN_STALE, discovery.UNVERIFIED,
                                  discovery.INACCESSIBLE].index(verification),
                 "lane": lanes.get(entry.get("lane"), len(lanes)), "skills": -len(skills), "questions": len(questions),
                 "age": age if age is not None else 10 ** 6}
        wanted = [r for r in result["requirements"] if r.get("answerable") and r["mandatory"]
                  and r["status"] in ("unknown", "transferable")]
        items.append({"id": vacancy_id, "company": vacancy["company"], "title": vacancy["title"],
                      "location": vacancy.get("location", ""), "url": vacancy.get("url", ""),
                      "decision": result["decision"], "verification": verification, "relevance": fit,
                      "employer_history": employer, "track": track,
                      "experience_gap": gap, "why": why, "meets": satisfied(vacancy, profile), "uncertain": questions,
                      "notes": [text for severity, text in result["reasons"] if severity == "note"],
                      "confirm": list(dict.fromkeys(r["quote"] for r in result["requirements"] if r.get("routine")
                                                    and r["mandatory"] and r["status"] == "unknown")),
                      "next": _next_step(ws, vacancy_id, vacancy, result, verification, questions),
                      "grade": grade, "reasons_plain": {"for": good, "against": weigh},
                      "questions_by_kind": {k: [q for q, kind in zip(questions, kinds) if kind == k]
                                            for k in ("answer", "check", "verify")},
                      "open_requirements": [{"type": r["type"], "ask": r.get("ask") or r["quote"], "why": r["why"]}
                                            for r in wanted],
                      "source": entry.get("source", ""), "also_listed": [], "noisy": False, "_parts": parts})


# ------------------------------------------------------------------------------------------- one list of confirmations
# Routine checks that employers write in many ways and that you answer the same way each time. The words are those of
# the checks themselves, in the languages the bundled sources publish in; a sentence that names none is grouped only
# with identical ones.
_CONCEPTS = (
    ("background-check", "Are you willing to have a background or criminal-record check?",
     r"\bdbs\b|disclosure and barring|criminal record|background check|police (?:check|clearance|record)|"
     r"führungszeugnis|belastningsregister|utdrag ur|casier judiciaire|antecedentes penales|good conduct|"
     r"safer recruitment|safeguarding check"),
    ("shifts", "Can you work shifts, evenings, nights or weekends when the job asks?",
     r"\bshift|schicht|night|evening|weekend|wochenend|bereitschaft|on[- ]call|kväll|helg|nattarbete|nocna|zmian"),
    ("term-time", "Are term-time or reduced-weeks hours acceptable?", r"term[- ]?time|weeks (?:per|a|of the) year|school hours"),
    ("travel", "Can you travel for work when the job asks?", r"\btravel|reisebereitschaft|dienstreise|resor\b"),
    ("driving", "Do you hold a driving licence you may use for this?", r"driving licen|driver'?s licen|führerschein|körkort|prawo jazdy|carnet"),
    ("health", "Can you show the health or vaccination proof some employers ask?", r"vaccin|immunis|impf|masern|health check|occupational health"),
)


# Questions the screening asks about one posting in its own words, which come back for every posting of a kind: the
# hours or time zone it names, a posting written in a language that is not on your profile, a remote job that does not
# say where it may be done from. One answer settles them all ("note:..." groups; a "yes" is kept for later postings).
_NOTES = (
    (re.compile(r"^Working hours or time zone are specified"), lambda m: "note:hours",
     lambda m: "Can you work the hours or time zone a posting names (for example an overlap with another continent)?"),
    (re.compile(r"^The posting is written in ([\w-]+), which your profile does not list"),
     lambda m: "note:language:" + m.group(1).casefold(), lambda m: f"Would you apply to postings written in {m.group(1)}?"),
    (re.compile(r"^Remote, but the vacancy does not record from which countries"), lambda m: "note:remote-scope",
     lambda m: "Would you apply to remote jobs that do not say which countries they may be done from?"),
)


def note_concept(text):
    """-> (group id, question) for a screening question that comes back for many postings, else None."""
    for pattern, key, question in _NOTES:
        found = pattern.search(str(text))
        if found:
            return key(found), question(found)
    return None


def standing_answers(profile):
    """-> {group id: answer} of the answers you gave once for every posting that asks the same."""
    return {a.get("sentence"): a.get("answer") for a in (profile or {}).get("confirmed", [])
            if a.get("employer") == STANDING and a.get("type") == "standing"}


def concept_of(text):
    for key, question, pattern in _CONCEPTS:
        if re.search(pattern, str(text), re.I):
            return key, question
    return None


def confirmations(items, profile=None):
    """-> groups of questions that one answer settles for several postings, largest first. A group names the question
    once, how many postings it settles and which; answering "yes" or "no" is stored once (see service.answer_group)."""
    groups = {}

    def group(key, question, kind):
        return groups.setdefault(key, {"id": key, "question": question, "kind": kind, "ids": [], "members": [],
                                       "examples": []})

    for item in items:
        if item.get("grade", 0) >= ASIDE:
            continue
        for text in item["questions_by_kind"]["answer"]:
            note = note_concept(text)
            if note:
                entry = group(note[0], note[1], "note")
                entry["ids"].append(item["id"])
                continue
            found = _EMPLOYMENT_TYPE.search(text)
            if found:
                kind = found.group(1).lower()
                entry = group(f"employment:{kind}", f"Would you take {kind} work?", "employment")
                entry["ids"].append(item["id"])
        for need in item["open_requirements"]:
            concept = concept_of(need["ask"])
            if need["type"] == "licence" and not (concept and concept[0] == "driving"):
                # a licence or professional registration decides a whole profession: asked first, even for one posting
                key = "licence:" + " ".join(re.findall(r"\w+", need["ask"].casefold()))[:120]
                entry = group(key, need["ask"][:160], "registration")
            elif concept:
                entry = group(f"concept:{concept[0]}", concept[1], "requirement")
            else:
                key = "sentence:" + " ".join(re.findall(r"\w+", need["ask"].casefold()))[:120]
                entry = group(key, need["ask"][:160], "requirement")
            entry["ids"].append(item["id"])
            entry["members"].append({"id": item["id"], "type": need["type"], "ask": need["ask"]})
            if len(entry["examples"]) < 3 and need["ask"][:140] not in entry["examples"]:
                entry["examples"].append(need["ask"][:140])
    standing = {(a["type"], a["sentence"]): a["answer"] for a in (profile or {}).get("confirmed", [])
                if a.get("employer") == STANDING}
    found = []
    for entry in groups.values():
        entry["ids"] = list(dict.fromkeys(entry["ids"]))
        entry["count"] = len(entry["ids"])
        if entry["kind"] == "note" and entry["count"] < 2:
            continue  # asked by one posting only: it stays with that posting
        if entry["kind"] == "requirement" and entry["id"].startswith("sentence:") and entry["count"] < 2:
            continue  # said once, by one employer: it stays with that posting
        entry["answered"] = standing.get(("standing", entry["id"]), "")
        found.append(entry)
    return sorted(found, key=lambda e: (e["kind"] != "registration", -e["count"], e["id"]))


GROUP_DISMISSAL = "you would not take"  # why a posting was set aside by an answer to a group: not a choice about its title
STANDING = "(all employers)"  # the employer of an answer that holds for every posting that asks the same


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
