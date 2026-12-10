"""Running your sources, remembering what was seen, and checking whether a vacancy is still open.

Four verification states, and they are never mixed up:

  open          the employer's source listed it when last read (or you saw it)
  closed        the source was read successfully and no longer lists it (or you saw that it is gone)
  inaccessible  the source could not be read, which says nothing about the vacancy
  unverified    nothing has checked it

State is kept in discovery.json beside your vacancies; vacancy files themselves are not rewritten.
"""
import hashlib
import json
import re
import tomllib
from datetime import date, timedelta

from . import area, boards, duplicates, places, storage
from .schema import WorkspaceError

OPEN, CLOSED, INACCESSIBLE, UNVERIFIED = "open", "closed", "inaccessible", "unverified"
OPEN_NOW, OPEN_STALE = "verified open", "open when last checked"
STALE_AFTER_DAYS = 3
SHRUNK_DAYS = 3
NEW_DAYS, RECENT_DAYS, OLD_AFTER_DAYS = 3, 14, 30
WINDOWS = ("arbeitnow", "jobicy", "himalayas", "rss")  # only the newest entries are listed
LANE_KEYS = ("name", "titles", "exclude_titles")
SOURCE_KEYS = ("kind", "board", "match", "limit", "lane", "company", "anywhere")


# ------------------------------------------------------------------------------------------------------- configuration
def configuration(ws):
    """-> (sources, lanes) from sources.toml."""
    path = ws.root / "sources.toml"
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8-sig"))
    except FileNotFoundError:
        raise WorkspaceError("No sources.toml in your workspace. See docs/CONFIGURATION.md, or run: "
                             "rolekeel fetch <kind> <board>")
    except (tomllib.TOMLDecodeError, UnicodeDecodeError) as error:
        raise WorkspaceError(f"sources.toml is not valid TOML: {error}")
    sources, lanes = data.get("source", []), data.get("lane", [])
    if set(data) - {"source", "lane"} or not (isinstance(sources, list) and sources and isinstance(lanes, list)):
        raise WorkspaceError("sources.toml holds [[source]] sections and optional [[lane]] sections.")
    if not all(isinstance(item, dict) for item in [*sources, *lanes]):
        raise WorkspaceError("sources.toml holds [[source]] sections and optional [[lane]] sections.")
    names = []
    for lane in lanes:
        extra = set(lane) - set(LANE_KEYS)
        titles, excluded = lane.get("titles", []), lane.get("exclude_titles", [])
        if extra or not str(lane.get("name") or "").strip() or not all(
                isinstance(v, list) and all(isinstance(x, str) for x in v) for v in (titles, excluded)):
            raise WorkspaceError("Each [[lane]] needs a name, and may list titles and exclude_titles.")
        names.append(lane["name"])
    if len(names) != len(set(names)):
        raise WorkspaceError("Two lanes in sources.toml have the same name.")
    for source in sources:
        extra = set(source) - set(SOURCE_KEYS)
        if extra or source.get("kind") not in boards.KINDS or not source.get("board"):
            raise WorkspaceError("Each [[source]] needs kind (" + ", ".join(sorted(boards.KINDS)) + ") and board; "
                                 "match, limit, lane and company are optional.")
        limit = source.get("limit", 1)
        if not all(isinstance(source.get(k, ""), str) for k in ("board", "match", "lane", "company")) or not (
                isinstance(limit, int) and not isinstance(limit, bool) and limit > 0):
            raise WorkspaceError("In a [[source]], board, match, lane and company are text and limit is a number above 0.")
        if not isinstance(source.get("anywhere", False), bool):
            raise WorkspaceError("In a [[source]], anywhere is true or false.")
        if source.get("lane") and source["lane"] not in names:
            raise WorkspaceError(f"A source names the lane '{source['lane']}', which no [[lane]] defines.")
    return sources, lanes


def lane_order(ws):
    """Lane name -> priority (0 first), in the order the file lists them."""
    try:
        return {lane["name"]: i for i, lane in enumerate(configuration(ws)[1])}
    except WorkspaceError:
        return {}


def _names(phrase, title):
    return re.search(rf"(?<!\w){re.escape(phrase.strip())}s?(?!\w)", title, re.I)


def lane_of(title, source, lanes):
    """-> the lane name, "" when no lanes are defined, None when the title belongs to no lane."""
    if not lanes:
        return ""
    for lane in lanes:
        if source.get("lane") and lane["name"] != source["lane"]:
            continue
        if any(x.strip() and _names(x, title) for x in lane.get("exclude_titles", [])):
            continue
        if not lane.get("titles") or any(x.strip() and _names(x, title) for x in lane["titles"]):
            return lane["name"]
    return None


# --------------------------------------------------------------------------------------------------------------- state
def load(ws):
    path = ws.root / "discovery.json"
    if not path.exists():
        return {"schema": 1, "vacancies": {}, "sources": {}}
    data = storage.read_json(path)
    if not (isinstance(data, dict) and isinstance(data.get("vacancies"), dict) and isinstance(data.get("sources"), dict)):
        raise WorkspaceError("discovery.json is damaged. Move it away; it will be rebuilt by the next fetch.")
    return data


def _store(ws, state):
    storage.write_json(ws.root / "discovery.json", state)


def source_key(source):
    return f"{source['kind']}:{source['board']}"


def _signature(source, lanes):
    return hashlib.sha256(json.dumps([source, lanes], sort_keys=True).encode()).hexdigest()[:12]


def resting_until(health, signature):
    """The day an unproductive or failing source is tried again, or "" when it is due now.

    Changing the source or your lanes is new evidence and ends the rest."""
    if not health or health.get("signature") != signature or not health.get("last_run"):
        return ""
    empty, failed = health.get("empty_runs", 0), health.get("failures", 0)
    days = 7 if failed >= 4 or empty >= 6 else 1 if failed >= 2 else 3 if empty >= 3 else 0
    return (date.fromisoformat(health["last_run"]) + timedelta(days=days)).isoformat() if days else ""


def verification(entry, today):
    status = entry.get("status", UNVERIFIED)
    if status != OPEN:
        return status
    checked = entry.get("checked_on")
    return OPEN_NOW if checked and (today - date.fromisoformat(checked)).days < STALE_AFTER_DAYS else OPEN_STALE


def _mark(entry, status, today, how):
    entry["status"], entry["status_detail"] = status, how
    if status in (OPEN, CLOSED):
        entry["checked_on"] = today.isoformat()
    entry["attempted_on"] = today.isoformat()


def _day(value):
    try:
        return date.fromisoformat(value or "")
    except (TypeError, ValueError):
        return None


def freshness(entry, today=None):
    """How old a vacancy is and whether its listing is still there. `entry` is one of load(ws)["vacancies"], or {}.

    -> {"published", "first_seen", "last_seen" (each YYYY-MM-DD or ""), "age_days" (int or None), "age_from"
    ("published", "first_seen" or ""), "label" ("new", "recent", "ageing", "old", "unknown", "gone", "closed"),
    "gone_since" (YYYY-MM-DD or ""), "note"}"""
    today = today or date.today()
    kind = str(entry.get("source") or "").partition(":")[0]
    since = "published" if _day(entry.get("published")) else "first_seen" if _day(entry.get("first_seen")) else ""
    age = max(0, (today - _day(entry[since])).days) if since else None
    gone, note = entry.get("gone_since", ""), ""
    if entry.get("status") == CLOSED:
        label, note = "closed", entry.get("status_detail", "")
    elif gone:
        label = "gone"
        note = ("no longer in the newest listing, which does not prove it is closed" if kind in WINDOWS
                else "no longer listed by the source")
    elif age is None:
        label = "unknown"
    else:
        label = ("new" if age <= NEW_DAYS else "recent" if age <= RECENT_DAYS else
                 "ageing" if age <= OLD_AFTER_DAYS else "old")
    return {"published": entry.get("published") or "", "first_seen": entry.get("first_seen") or "",
            "last_seen": entry.get("last_seen") or "", "age_days": age, "age_from": since, "label": label,
            "gone_since": gone, "note": note}


def source_health(ws, today=None):
    """Every configured source and how its last reading went. A mistake in sources.toml is returned, not raised.

    -> {"sources": [{"source", "kind", "board", "company", "lane", "credit" ({"name", "url"} or None), "status"
    ("never run", "resting", "failing", "empty", "ok"), "last_run", "last_success", "found", "matching", "new",
    "elsewhere", "out_of_area", "error", "failures" (days in a row), "empty_runs", "resting_until", "shrunk"}],
    "problem": text}"""
    today = today or date.today()
    try:
        sources, lanes = configuration(ws)
    except WorkspaceError as error:
        return {"sources": [], "problem": str(error) if (ws.root / "sources.toml").is_file() else ""}
    state, rows = load(ws), []
    for source in sources:
        key = source_key(source)
        health = state["sources"].get(key, {})
        until = resting_until(health, _signature(source, lanes))
        until = until if until > today.isoformat() else ""
        if not health.get("last_run"):
            status = "never run"
        elif until:
            status = "resting"
        elif health.get("last_error"):
            status = "failing"
        elif health.get("listed") == 0 or health.get("matching") == 0:
            status = "empty"
        else:
            status = "ok"
        name, url = boards.CREDIT.get(source["kind"], ("", ""))
        rows.append({"source": key, "kind": source["kind"], "board": source["board"],
                     "company": source.get("company", ""), "lane": source.get("lane", ""),
                     "credit": {"name": name, "url": url} if name else None, "status": status,
                     "last_run": health.get("last_run", ""), "last_success": health.get("last_success", ""),
                     "found": health.get("listed", 0), "matching": health.get("matching", 0),
                     "new": health.get("added", 0), "elsewhere": health.get("elsewhere", 0),
                     "out_of_area": health.get("out_of_area", 0), "error": health.get("last_error", ""),
                     "failures": health.get("failures", 0), "empty_runs": health.get("empty_runs", 0),
                     "resting_until": until, "shrunk": bool(health.get("shrunk"))})
    return {"sources": rows, "problem": ""}


# ------------------------------------------------------------------------------------------------------------- running
def _stored(ws):
    found = {}
    for vacancy_id in ws.vacancy_ids():
        try:
            found[vacancy_id] = ws.vacancy(vacancy_id)
        except (WorkspaceError, ValueError):
            continue
    return found


def _wanted_countries(ws):
    try:
        return places.searched(ws.profile())
    except (WorkspaceError, OSError):
        return set()


def run_source(ws, source, lanes, state, stored, today, limit=None, match=None, fetch=boards.fetch):
    """Read one source, import what is new, and update what is known. -> summary dict (never raises for the network)."""
    key, signature = source_key(source), _signature(source, lanes)
    countries = set() if source.get("anywhere") else _wanted_countries(ws)
    near = {} if source.get("anywhere") else area.load(ws)
    health = state["sources"].setdefault(key, {})
    if health.get("signature") != signature:
        health.update({"signature": signature, "empty_runs": 0, "failures": 0})
    summary = {"source": key, "error": "", "listed": 0, "matching": 0, "added": [], "duplicate": 0, "waiting": 0,
               "closed": 0, "elsewhere": 0, "out_of_area": 0, "expired": 0, "skipped": []}
    repeated_today = health.get("last_run") == today.isoformat()
    health["last_run"] = today.isoformat()
    verifiable, complete = source["kind"] in boards.LIVE, source["kind"] in boards.COMPLETE
    mine = {i: e for i, e in state["vacancies"].items() if e.get("source") == key}
    try:
        jobs = fetch(source["kind"], source["board"], company=source.get("company", ""))
    except WorkspaceError as error:
        summary["error"] = health["last_error"] = str(error)
        if not repeated_today:
            health["failures"] = health.get("failures", 0) + 1
        health["added"] = 0
        for entry in mine.values():
            if entry.get("status") != CLOSED:
                _mark(entry, INACCESSIBLE, today, str(error))
        return summary

    # a board that suddenly lists less than half of before is more likely broken than emptied
    listed = boards.listed_ids(jobs)
    count = max(len(listed), len(jobs))
    shrunk = health.get("listed", 0) >= 10 and count < health["listed"] / 2
    if shrunk and not repeated_today:
        health["shrunk_days"] = health.get("shrunk_days", 0) + 1
    if shrunk and health.get("shrunk_days", 0) >= SHRUNK_DAYS:
        shrunk = False  # it has stayed this small on several days: that is the board now
    summary["shrunk"] = shrunk
    health.update({"failures": 0, "last_error": "", "last_success": today.isoformat(), "shrunk": shrunk})
    if not shrunk:  # the earlier size stays the yardstick while the drop is in doubt
        health.update({"listed": count, "shrunk_days": 0})
    summary["listed"] = len(jobs)
    from . import employers  # it uses this module

    if source["kind"] in employers.AGGREGATORS and jobs and not shrunk:
        state.setdefault("employers", {})[key] = {
            "seen_on": today.isoformat(), "employers": employers.tally(ws, jobs, source, lanes, countries)}

    expiry = {str(j.get("requisition_id")): j.get("expires") for j in jobs}
    for vacancy_id, entry in mine.items():
        if not verifiable:
            continue
        if entry.get("requisition_id") and jobs and not shrunk:
            if entry["requisition_id"] in listed:
                entry.pop("gone_since", None)
            else:
                entry.setdefault("gone_since", today.isoformat())  # a note only: it never changes the status
        if entry.get("requisition_id") in listed:  # being listed outweighs any expiry date stored earlier
            _mark(entry, OPEN, today, "listed on the employer's board")
            entry["last_seen"] = today.isoformat()
            if expiry.get(entry["requisition_id"]):
                entry["expires"] = expiry[entry["requisition_id"]]
        elif entry.get("expires") and entry["expires"] < today.isoformat():
            summary["closed"] += entry.get("status") != CLOSED
            _mark(entry, CLOSED, today, "the source's expiry date has passed")
        elif complete and jobs and not shrunk and entry.get("requisition_id"):
            if entry.get("status") != CLOSED:
                summary["closed"] += 1
            _mark(entry, CLOSED, today, "no longer listed on the employer's board")
        elif complete and entry.get("status") != CLOSED:
            _mark(entry, UNVERIFIED, today, "the board answered with far fewer openings than before; check the link")
        # a partial listing that no longer shows it says nothing

    wanted = (match or source.get("match") or "").lower()
    fresh, planned = [], {}
    for job in jobs:
        title = str(job.get("title") or "")
        lane = lane_of(title, source, lanes)
        if lane is None or wanted not in title.lower():
            continue
        vacancy_id = boards.slug(job)
        if vacancy_id not in stored:  # each is counted and reported, so a wrong setting is visible
            reason = ("expired" if job.get("expires") and job["expires"] < today.isoformat() else
                      "elsewhere" if places.outside(job, countries) else
                      "out_of_area" if area.outside(job, near) else "")
            if reason:
                summary[reason] += 1
                continue
        summary["matching"] += 1
        number = str(job.get("requisition_id") or "")
        taken = stored.get(vacancy_id, planned.get(vacancy_id))
        if taken is not None and number and str(taken.get("requisition_id") or number) != number:
            vacancy_id = f"{vacancy_id[:55]}-{hashlib.sha256(number.encode()).hexdigest()[:8]}"  # same words, other job
        planned.setdefault(vacancy_id, job)
        if vacancy_id in stored:
            if vacancy_id not in state["vacancies"]:  # imported before state was kept
                state["vacancies"][vacancy_id] = _entry(source, job, lane, today, verifiable)
            continue
        fresh.append((str(job.get("published") or ""), vacancy_id, lane, job))

    fresh.sort(key=lambda f: f[0], reverse=True)  # newest first, so a limit never hides today's openings behind old ones
    quota = limit or source.get("limit") or 10
    for _, vacancy_id, lane, job in fresh:
        record = {k: v for k, v in job.items() if k not in boards.META}
        same = next((other for other, data in stored.items()
                     if duplicates.compare(record, data)[0] == "definitive"), None)
        if same:
            summary["duplicate"] += 1
            continue
        if len(summary["added"]) >= quota:
            summary["waiting"] += 1
            continue
        try:
            ws.add_vacancy(vacancy_id, record)
        except WorkspaceError as error:
            summary["skipped"].append(str(error))
            continue
        stored[vacancy_id] = record
        state["vacancies"][vacancy_id] = _entry(source, job, lane, today, verifiable)
        summary["added"].append(vacancy_id)

    if summary["added"] or summary["waiting"]:
        health["empty_runs"] = 0
    elif not repeated_today:
        health["empty_runs"] = health.get("empty_runs", 0) + 1
    health.update({"added": len(summary["added"]), "matching": summary["matching"], "elsewhere": summary["elsewhere"],
                   "out_of_area": summary["out_of_area"]})
    return summary


def _entry(source, job, lane, today, verifiable):
    return {"source": source_key(source), "lane": lane or "", "requisition_id": str(job.get("requisition_id") or ""),
            "published": job.get("published") or "", "updated": job.get("updated") or "",
            **({"expires": job["expires"]} if job.get("expires") else {}),
            "first_seen": today.isoformat(), "last_seen": today.isoformat(),
            "status": OPEN if verifiable else UNVERIFIED, "checked_on": today.isoformat() if verifiable else "",
            "status_detail": "listed on the employer's board" if verifiable else "from a file; not checked"}


def run(ws, sources, lanes, today=None, everything=False, limit=None, match=None, fetch=boards.fetch,
        progress=lambda done, total, key: None):
    """Run every due source. -> list of summaries; resting sources are reported, not read."""
    today = today or date.today()
    with storage.locked(ws.root / "discovery.json"):
        state, stored, summaries = load(ws), _stored(ws), []
        for number, source in enumerate(sources):
            progress(number, len(sources), source_key(source))
            until = resting_until(state["sources"].get(source_key(source)), _signature(source, lanes))
            if until > today.isoformat() and not everything:
                summaries.append({"source": source_key(source), "resting_until": until})
                continue
            summaries.append(run_source(ws, source, lanes, state, stored, today, limit, match, fetch))
            _store(ws, state)
        _store(ws, state)
    return summaries


# -------------------------------------------------------------------------------------------------------- verification
def verify(ws, vacancy_ids, today=None, check=boards.check_one):
    """Re-check chosen vacancies at their source. -> [(id, status, detail)]."""
    today = today or date.today()
    results = []
    with storage.locked(ws.root / "discovery.json"):
        state = load(ws)
        for vacancy_id in vacancy_ids:
            ws.vacancy(vacancy_id)
            entry = state["vacancies"].setdefault(vacancy_id, {"status": UNVERIFIED})
            kind, _, board = str(entry.get("source") or "").partition(":")
            if kind not in boards.LIVE or not entry.get("requisition_id"):
                results.append((vacancy_id, entry.get("status", UNVERIFIED),
                                "no source can be asked; open the posting yourself and use --seen open|closed"))
                continue
            status, detail = check(kind, board, entry["requisition_id"])
            if status == CLOSED and kind in ("ashby", "personio") and state["sources"].get(entry["source"], {}).get("shrunk"):
                status, detail = UNVERIFIED, "the board lists far fewer openings than before; open the posting"
            if status == OPEN:
                entry.pop("gone_since", None)
            if status != OPEN and entry.get("status") == CLOSED:  # only evidence of being open reopens it
                results.append((vacancy_id, CLOSED, "still recorded as closed; " + detail))
                continue
            _mark(entry, status, today, detail)
            results.append((vacancy_id, status, detail))
        _store(ws, state)
    return results


def record_observation(ws, vacancy_id, seen, today=None):
    """You looked at the posting yourself."""
    today = today or date.today()
    ws.vacancy(vacancy_id)
    with storage.locked(ws.root / "discovery.json"):
        state = load(ws)
        _mark(state["vacancies"].setdefault(vacancy_id, {}), seen, today, "seen by you")
        _store(ws, state)


def restore(ws, vacancy_id):
    """Show a dismissed vacancy again."""
    ws.vacancy(vacancy_id)
    with storage.locked(ws.root / "discovery.json"):
        state = load(ws)
        state["vacancies"].get(vacancy_id, {}).pop("dismissed", None)
        _store(ws, state)


def dismiss(ws, vacancy_id, reason=""):
    """Keep the vacancy, but stop showing it."""
    ws.vacancy(vacancy_id)
    with storage.locked(ws.root / "discovery.json"):
        state = load(ws)
        entry = state["vacancies"].setdefault(vacancy_id, {"status": UNVERIFIED})
        entry["dismissed"] = reason or "dismissed"
        _store(ws, state)
