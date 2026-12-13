"""Running your sources, remembering what was seen, and checking whether a vacancy is still open.

Four verification states, and they are never mixed up:

  open          the employer's source listed it when last read (or you saw it)
  closed        the source was read successfully and no longer lists it (or you saw that it is gone)
  inaccessible  the source could not be read, which says nothing about the vacancy
  unverified    nothing has checked it

State is kept in discovery.json beside your vacancies; vacancy files themselves are not rewritten.
"""
import copy
import hashlib
import json
import re
import time
import tomllib
from datetime import date, timedelta
from functools import lru_cache

from . import area, boards, duplicates, fetching, occupations, places, preferences, relevance as fitness, storage, titles
from .rules import geography
from .rules.stated import COUNTRIES
from .schema import WorkspaceError, code, is_country_code

OPEN, CLOSED, INACCESSIBLE, UNVERIFIED = "open", "closed", "inaccessible", "unverified"
OPEN_NOW, OPEN_STALE = "verified open", "open when last checked"
STALE_AFTER_DAYS = 3
SHRUNK_DAYS = 3
KEPT_LEFT_OUT = 100  # postings per source that can still be taken in after a filter left them out
NEW_DAYS, RECENT_DAYS, OLD_AFTER_DAYS = 3, 14, 30
WINDOWS = ("arbeitnow", "jobicy", "himalayas", "rss", "jobtech", "teaching-vacancies", "remotive", "remoteok",
           "nhs-jobs", "weworkremotely", "us-seasonal")  # only the newest entries are listed
LANE_KEYS = ("name", "titles", "exclude_titles", "kind")
LANE_KINDS = ("career", "income")  # "income": immediate-income work, kept apart from the occupation you are building
SOURCE_KEYS = ("kind", "board", "match", "limit", "lane", "company", "anywhere")
TARGET_LISTS = ("titles", "exclude_titles", "countries", "cities", "arrangements", "employment_types")
TARGET_FLAGS = ("only_my_titles",)
TARGET_KEYS = (*TARGET_LISTS, "radius_km", *TARGET_FLAGS)
TARGET_ARRANGEMENTS = ("remote", "hybrid", "onsite")
TARGET_TYPES = ("full-time", "part-time", "internship", "working-student", "temporary")
# What one search may take: new vacancies, pages of one paged list, and minutes. [budget] in sources.toml changes it.
BUDGET = {"jobs": 100, "pages": 20, "minutes": 10}
BUDGET_RANGES = {"jobs": (1, 1000), "pages": (2, 60), "minutes": (1, 60)}
# How sources are read: `workers` readings at once (never two on one host), and `min_hours` before a source whose list
# was read fine is downloaded again (0: always). `min_hours_<kind>` overrides it for one kind of source.
FETCHING = {"workers": 4, "min_hours": 6}
FETCHING_RANGES = {"workers": (1, 8), "min_hours": (0, 168)}
MIN_HOURS_PREFIX = "min_hours_"
WAIT_DAYS = 30  # how long a posting waits for room in a later search before it is let go
KEPT_WAITING = 2000  # per source
# Different names for the same job, German and English. Only true equivalents belong here.
SYNONYMS = tuple(tuple(group.split("|")) for group in (
    "data analyst|datenanalyst", "data scientist|datenwissenschaftler", "data engineer|dateningenieur",
    "software developer|software engineer|softwareentwickler|software entwickler",
    "web developer|webentwickler", "frontend developer|front end developer|frontend engineer|frontend entwickler",
    "backend developer|back end developer|backend engineer|backend entwickler",
    "system administrator|systemadministrator|sysadmin", "it support|helpdesk|help desk|service desk|servicedesk",
    "customer service|customer support|kundenservice|kundenbetreuung|kundendienst|kundensupport",
    "project manager|projektmanager|projektleiter", "product manager|produktmanager",
    "accountant|buchhalter|finanzbuchhalter", "accounting|buchhaltung|finanzbuchhaltung",
    "sales|vertrieb", "human resources|personalwesen", "office assistant|b\u00fcroassistenz|b\u00fcrokraft",
    "nurse|pflegefachkraft|pflegefachfrau|pflegefachmann|krankenpfleger|krankenschwester",
    "healthcare assistant|care assistant|pflegehelfer|pflegehilfskraft", "welder|schwei\u00dfer",
    "payroll accountant|lohnbuchhalter|payroll specialist",
    "teacher|lehrer|lehrkraft", "mechanical engineer|maschinenbauingenieur", "civil engineer|bauingenieur",
    "electrical engineer|elektroingenieur", "electrician|elektriker",
    "warehouse worker|warehouse operative|lagerarbeiter|lagermitarbeiter|lagerhelfer", "driver|fahrer",
    "sales assistant|retail assistant|verk\u00e4ufer", "working student|werkstudent",
    "intern|internship|praktikum|praktikant", "apprentice|apprenticeship|auszubildende|ausbildung"))
_OPTIONAL = re.compile(r"\((?:senior|sr\.?|lead|junior)\)", re.I)
_GENDER = re.compile(r"\(\s*(?:[mwfdx]\s*[/|,*]\s*){1,3}[mwfdx]\s*\)|\(all genders\)|"
                     r"(?<=\w)(?:\s?[:*_]|/-?)in(?:nen)?\b|(?<=\w)\(in\)", re.I)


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
    target = _check_target(data.get("target", {}))
    _check_budget(data.get("budget", {}))
    only_target = bool(target) and not lanes  # a filter saved before the first source, or after the last was removed
    if set(data) - {"source", "lane", "target", "budget"} or not (
            isinstance(sources, list) and (sources or only_target) and isinstance(lanes, list)):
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
        if lane.get("kind", "career") not in LANE_KINDS:
            raise WorkspaceError(f"A [[lane]] kind is one of: {', '.join(LANE_KINDS)}.")
        names.append(lane["name"])
    if len(names) != len(set(names)):
        raise WorkspaceError("Two lanes in sources.toml have the same name.")
    for source in sources:
        extra = set(source) - set(SOURCE_KEYS)
        if extra or source.get("kind") not in (*boards.KINDS, *boards.RETIRED) or not source.get("board"):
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


def _check_target(target):
    """-> the [target] table with its values normalised; a mistake is raised, so no filter is silently off."""
    if not isinstance(target, dict) or set(target) - set(TARGET_KEYS):
        raise WorkspaceError("[target] in sources.toml knows only " + ", ".join(TARGET_KEYS) + ".")
    clean = {}
    for key in TARGET_LISTS:
        value = target.get(key, [])
        if not (isinstance(value, list) and all(isinstance(x, str) for x in value)):
            raise WorkspaceError(f"[target] {key} is a list of texts.")
        value = [x.strip() for x in value if x.strip()]
        if value:
            clean[key] = value
    for key, allowed in (("arrangements", TARGET_ARRANGEMENTS), ("employment_types", TARGET_TYPES)):
        if key in clean:
            clean[key] = [x.lower() for x in clean[key]]
            if set(clean[key]) - set(allowed):
                raise WorkspaceError(f"[target] {key} may hold: {', '.join(allowed)}.")
    if "countries" in clean:
        found = [COUNTRIES.get(x.lower(), code(x)) for x in clean["countries"]]
        if not all(map(is_country_code, found)):
            raise WorkspaceError("[target] countries are two-letter codes or English names, for example DE or Sweden.")
        clean["countries"] = found
    radius = target.get("radius_km")
    if radius is not None:
        if isinstance(radius, bool) or not isinstance(radius, int) or not 1 <= radius <= 2000:
            raise WorkspaceError("[target] radius_km is a whole number from 1 to 2000.")
        clean["radius_km"] = radius
    for key in TARGET_FLAGS:
        if not isinstance(target.get(key, False), bool):
            raise WorkspaceError(f"[target] {key} is true or false.")
        if target.get(key):
            clean[key] = True
    return clean


def budget_keys():
    """Every number [budget] may hold."""
    return (*BUDGET, *FETCHING, *(MIN_HOURS_PREFIX + kind for kind in sorted(boards.KINDS)))


def _range(key):
    return (BUDGET_RANGES.get(key) or FETCHING_RANGES.get(key) or FETCHING_RANGES["min_hours"])


def _check_budget(found):
    if not isinstance(found, dict) or set(found) - set(budget_keys()):
        raise WorkspaceError("[budget] in sources.toml knows only " + ", ".join((*BUDGET, *FETCHING))
                             + ", and min_hours_<kind> (for example min_hours_lever).")
    for key, value in found.items():
        low, high = _range(key)
        if isinstance(value, bool) or not isinstance(value, int) or not low <= value <= high:
            raise WorkspaceError(f"[budget] {key} is a whole number from {low} to {high}.")
    return found


def saved_budget(ws):
    """Only what sources.toml itself says under [budget]."""
    try:
        data = tomllib.loads((ws.root / "sources.toml").read_text(encoding="utf-8-sig"))
        return _check_budget(data.get("budget", {}))
    except (OSError, tomllib.TOMLDecodeError, UnicodeDecodeError, WorkspaceError):
        return {}


def budget(ws):
    return {**BUDGET, **FETCHING, **saved_budget(ws)}


def least_hours(allowed, kind):
    """Hours a source of this kind is left alone after a reading that went well."""
    return allowed.get(MIN_HOURS_PREFIX + kind, allowed.get("min_hours", FETCHING["min_hours"]))


def removed(entry, today=None):
    """Whether a posting must no longer be listed, because its source's terms ask that closed ones are removed."""
    return (str(entry.get("source") or "").partition(":")[0] in boards.REMOVE_EXPIRED
            and (entry.get("status") == CLOSED
                 or bool(entry.get("expires")) and entry["expires"] < (today or date.today()).isoformat()))


def has_sources(ws):
    """Whether there is anything to read. A sources.toml that cannot be understood counts: it is there to be mended."""
    if not (ws.root / "sources.toml").is_file():
        return False
    try:
        return bool(configuration(ws)[0])
    except WorkspaceError:
        return True


def targeting(ws):
    """The [target] table of sources.toml, or {} when there is none (or the file cannot be read)."""
    try:
        data = tomllib.loads((ws.root / "sources.toml").read_text(encoding="utf-8-sig"))
        return _check_target(data.get("target", {}))
    except (OSError, tomllib.TOMLDecodeError, UnicodeDecodeError, WorkspaceError):
        return {}


def search_titles(ws, sources=(), lanes=()):
    """Every title you search for: [target] and your lanes."""
    return [*targeting(ws).get("titles", []), *(t for lane in lanes for t in lane.get("titles", []))]


def suggest_titles(ws, limit=12):
    """Further titles worth searching for. -> [{"title", "because"}]; see titles.suggest."""
    try:
        lanes = configuration(ws)[1]
    except WorkspaceError:
        lanes = []
    try:
        profile = ws.profile()
    except WorkspaceError:
        profile = {}
    return titles.suggest(profile, search_titles(ws, lanes=lanes), limit)


def off_target(job, target):
    """-> "title", "arrangement" or "employment_type" when the job clearly is not what you target, else "".

    Something the posting does not say never excludes it. Countries and cities are judged separately."""
    title = str(job.get("title") or "")
    if title and (_skipped(title, target) or
                  (target.get("titles") and not any(_wanted(x, title) for x in target["titles"]))):
        return "title"
    return _off_kind(job, target)


def _skipped(title, target):
    """A title you asked to skip. "(Senior) Analyst" is open to others too."""
    return any(_names(x, _OPTIONAL.sub(" ", title)) for x in target.get("exclude_titles", []))


def _off_kind(job, target):
    """The part of `off_target` that has nothing to do with the title."""
    title = str(job.get("title") or "")
    arrangement = str(job.get("arrangement") or "").lower()
    if target.get("arrangements") and arrangement and arrangement not in target["arrangements"]:
        return "arrangement"
    if target.get("employment_types"):
        kinds = boards.employment_kinds(title) or boards.employment_kinds(job.get("employment_type"))
        if "working-student" in kinds:  # student jobs are part-time jobs
            kinds.add("part-time")
        if kinds and not kinds & set(target["employment_types"]):
            return "employment_type"
    return ""


def lane_kinds(ws):
    """Lane name -> "career" (the default) or "income"."""
    try:
        return {lane["name"]: lane.get("kind", "career") for lane in configuration(ws)[1]}
    except WorkspaceError:
        return {}


def income_titles(ws):
    """The titles of every lane marked kind = "income": they name a kind of job, not an occupation."""
    try:
        return [t for lane in configuration(ws)[1] if lane.get("kind") == "income" for t in lane.get("titles", [])]
    except WorkspaceError:
        return []


def lane_order(ws):
    """Lane name -> priority (0 first), in the order the file lists them."""
    try:
        return {lane["name"]: i for i, lane in enumerate(configuration(ws)[1])}
    except WorkspaceError:
        return {}


def _plain_title(text):
    """Without gender markers, and with hyphens read as spaces."""
    return " ".join(_GENDER.sub(" ", str(text)).replace("-", " ").split())


@lru_cache(maxsize=1024)
def _variants(phrase):
    """The phrase, and the same with a job name in it replaced by its synonyms."""
    phrase = _plain_title(phrase).casefold()
    if not phrase:
        return ()  # a gender marker alone names nothing
    found = {phrase}
    for group in SYNONYMS:
        for name in group:
            pattern = rf"(?<!\w){re.escape(name)}(?!\w)"
            if re.search(pattern, phrase):
                found |= {re.sub(pattern, lambda _: other, phrase) for other in group}
    return tuple(sorted(found))


@lru_cache(maxsize=1024)
def _wordings(phrase):
    found = _variants(phrase)
    if not found:
        return re.compile(r"(?!)")
    return re.compile("|".join(rf"(?<!\w){re.escape(x)}(?:s|in|innen)?(?!\w)" for x in found), re.I)


def _names(phrase, title):
    return _wordings(phrase).search(_plain_title(title))


def _wanted(phrase, title):
    """A wanted title matches word by word; an excluded one only as written (see _names), so it excludes no more."""
    return (bool(_names(phrase, title)) or any(titles.words_match(x, title) for x in _variants(phrase))
            or titles.fuzzy_match(phrase, title))


def lane_of(title, source, lanes):
    """-> the lane name, "" when no lanes are defined, None when the title belongs to no lane."""
    if not lanes:
        return ""
    open_to = [lane for lane in lanes if (not source.get("lane") or lane["name"] == source["lane"])
               and not any(x.strip() and _names(x, title) for x in lane.get("exclude_titles", []))]
    # a lane that names the title as written goes before an earlier one that only has its words
    for matches in (_names, _wanted):
        for lane in open_to:
            if not lane.get("titles") or any(x.strip() and matches(x, title) for x in lane["titles"]):
                return lane["name"]
    return None


# ------------------------------------------------------------------------------------------------------- beyond titles
# Job titles name one wording each, and many suitable postings use another. So a title you did not type is still taken
# when it reads as your field and the field of your titles. Titles you skip stay skipped, and why a job was taken is kept and shown.
# `only_my_titles` in [target] turns this off.
def by_field(job, profile, target, source, lanes, judge=fitness.relevance):
    """-> (why a posting that names none of your titles is taken after all, its lane), or ("", None)."""
    title = str(job.get("title") or "")
    open_to = [lane for lane in lanes if not source.get("lane") or lane["name"] == source["lane"]]
    if (target.get("only_my_titles")  # your choice: nothing beyond the titles themselves
            or profile is None or not title or _skipped(title, target) or (lanes and not open_to)
            or any(x.strip() and _names(x, title) for lane in open_to for x in lane.get("exclude_titles", []))
            or any(severity == "block" for severity, _ in preferences.exclusions(job, profile))  # you excluded it
            or occupations.seniority_gap(title, occupations.years_for_seniority(profile))):  # too senior for you: not widened
        return "", None
    # a source bound to a lane is widened from that lane's titles, never from another lane's
    searched = [*target.get("titles", []), *(t for lane in open_to for t in lane.get("titles", []))]
    fit = judge(job, profile, searched)
    near = titles.close(title, searched)
    # the field of the titles you search for, where they name one: a skill alone (Python) does not open its field
    wanted = set().union(*map(occupations.families, searched))
    if fit["level"] == fitness.ON and (near or not wanted or wanted & set(fit["fields"])):
        why = fit["reasons"][0]
    elif fit.get("kind_target") or fit.get("entry_degree"):  # the kind of job you look for, or a way in for your studies
        why = fit["reasons"][0]
    elif near and fit["level"] in (fitness.ON, fitness.ADJACENT):
        why = "its title is close to one you search for"
    else:
        return "", None
    def field_of(lane):
        return set().union(*map(occupations.families, lane.get("titles", [])))

    lane = next((x["name"] for test in (lambda x: titles.close(title, x.get("titles", [])),
                                        lambda x: field_of(x) & set(fit["fields"]))
                 for x in open_to if test(x)), open_to[0]["name"] if open_to else "")
    return why, lane


# --------------------------------------------------------------------------------------------------------- pacing
# While a window is open the search runs beside it. A thread that only computes keeps the interpreter for as long as it
# may, and every file a screen opens then waits for it to let go; so the long loops of a search step aside a moment
# every few milliseconds (a search that nobody watches, such as the daily run, does not).
PACE = {"on": False, "every": 0.025, "pause": 0.0015, "at": 0.0}


def breathe():
    if PACE["on"] and time.perf_counter() - PACE["at"] > PACE["every"]:
        time.sleep(PACE["pause"])
        PACE["at"] = time.perf_counter()


# --------------------------------------------------------------------------------------------------------------- state
def load(ws, strict=False):
    """What is known about the postings. While the file is damaged, readers see the last good copy (or nothing);
    anything that would write passes `strict` and is refused, so a damaged file is never written over."""
    path = ws.root / "discovery.json"
    if storage.damaged(path):
        if strict:
            raise WorkspaceError("discovery.json is damaged, so nothing was changed. Open Rolekeel and choose Recover.")
        found = storage.copies(path)
        return storage.read_json(found[0]) if found else {"schema": 1, "vacancies": {}, "sources": {}}
    if not path.exists():
        return {"schema": 1, "vacancies": {}, "sources": {}}
    return storage.read_json(path)


def _store(ws, state):
    storage.write_json(ws.root / "discovery.json", state)


def source_key(source):
    return f"{source['kind']}:{source['board']}"


def _signature(source, lanes, target=None):
    return hashlib.sha256(json.dumps([source, lanes, *([target] if target else [])],
                                     sort_keys=True).encode()).hexdigest()[:12]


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
    "elsewhere", "out_of_area", "off_target", "left_out", "error", "failures" (days in a row), "empty_runs", "resting_until", "shrunk"}],
    "problem": text}"""
    today = today or date.today()
    try:
        sources, lanes = configuration(ws)
    except WorkspaceError as error:
        return {"sources": [], "problem": str(error) if (ws.root / "sources.toml").is_file() else ""}
    state, rows, target = load(ws), [], targeting(ws)
    for source in sources:
        key = source_key(source)
        health = state["sources"].get(key, {})
        until = resting_until(health, _signature(source, lanes, target))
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
                     "out_of_area": health.get("out_of_area", 0), "off_target": health.get("off_target", 0),
                     "left_out": health.get("left_out", 0),
                     "error": health.get("last_error", ""),
                     "failures": health.get("failures", 0), "empty_runs": health.get("empty_runs", 0),
                     "resting_until": until, "shrunk": bool(health.get("shrunk")), "cut": health.get("cut")})
    return {"sources": rows, "problem": ""}


# ------------------------------------------------------------------------------------------------------------- running
def _stored(ws, found=None):
    """Every readable vacancy by id. `found`, from an earlier call, only has what is new read into it."""
    found = {} if found is None else found
    for vacancy_id in ws.vacancy_ids():
        if vacancy_id in found:
            continue
        try:
            found[vacancy_id] = ws.vacancy(vacancy_id)
        except (WorkspaceError, ValueError):
            continue
    return found


def outside_search(ws):
    """-> says of a stored (vacancy, discovery entry) why a new reading would leave it out for its country, or "". A job
    you took in by hand, or kept from the left-out list, stays."""
    target = targeting(ws)
    sources = {source_key(s): s for s in configuration(ws)[0]}

    def check(vacancy, entry):
        key = str(entry.get("source") or "")
        if not key or entry.get("kept_on"):
            return ""
        return geography.elsewhere(vacancy, _where(ws, sources.get(key, {"kind": key.partition(":")[0]}), target)[0])

    return check


def _wanted_countries(ws):
    try:
        return places.searched(ws.profile())
    except (WorkspaceError, OSError):
        return set()


def _home_countries(ws):
    """Where you live and may work: what to offer sources for when you named no search countries."""
    try:
        profile = ws.profile()
    except (WorkspaceError, OSError):
        return set()
    found = {places.country_code(x) for x in [profile.get("location", {}).get("country"),
                                              *profile.get("work_authorisation", [])] if x}
    return {c for c in found if len(c) == 2}


def _where(ws, source, target):
    """-> (the countries to keep, the preferred places) for one source; nothing for one marked anywhere."""
    if source.get("anywhere"):
        return set(), {}
    countries = set(target.get("countries", [])) or _wanted_countries(ws)
    near = area.load(ws)
    if target.get("cities"):
        near = area.around([*near["places"], *target["cities"]], target.get("radius_km", near["radius_km"]))
    return countries, near


def run_source(ws, source, lanes, state, stored, today, limit=None, match=None, fetch=boards.fetch):
    """Read one source, import what is new, and update what is known. -> summary dict (never raises for the network).

    `run` calls the three steps itself, so that no lock is held while the source is read."""
    answer = _not_now(source, state)
    if answer:
        return answer
    jobs, error = _listing(ws, source, lanes, fetch, state["sources"].get(source_key(source)), budget(ws))
    return _take_in(ws, source, lanes, state, stored, today, jobs, error, limit, match)


# Why a source with a shortest time between readings (boards.LEAST_SECONDS) was not read again
_TOO_SOON = {
    "jobicy": "the source asks to be read at most once an hour",
    "remotive": "the source asks to be read at most every six hours",
    "remoteok": "the source asks to be read at most once an hour",
    "weworkremotely": "it was read less than an hour ago", "us-seasonal": "its file is made once a day",
    "arbeitnow": "Arbeitnow was asked less than 15 minutes ago, and asking for its whole list again that soon risks "
                 "being refused; nothing known about its jobs has changed, and changed settings apply at the next reading",
}


def _not_now(source, state):
    """-> the summary of a source that is not to be requested now, else None and the time of this reading is noted."""
    key = source_key(source)
    if boards.retired(source["kind"]):  # nothing is requested, and nothing known about its jobs changes
        return {"source": key, "error": boards.retired(source["kind"]), "listed": 0, "matching": 0, "added": [],
                "duplicate": 0, "waiting": 0, "closed": 0, "elsewhere": 0, "out_of_area": 0, "expired": 0,
                "skipped": [], "off_target": 0, "off_target_why": {}, "left_out": 0, "left_out_titles": [],
                "by_field": 0, "shrunk": False}
    asked = state["sources"].get(key, {}).get("not_before", 0)
    if time.time() < asked <= time.time() + 86400:
        return {"source": key, "resting_until": time.strftime("%H:%M", time.localtime(asked)),
                "why": "the source asked not to be requested before then"}
    least = boards.LEAST_SECONDS.get(source["kind"], 0)
    if least:  # not even --all reads it sooner
        health = state["sources"].setdefault(key, {})
        again = health.get("read_at", 0) + least
        if time.time() < again <= time.time() + least:
            return {"source": key, "resting_until": time.strftime("%H:%M", time.localtime(again)),
                    "why": _TOO_SOON.get(source["kind"], "the source asks not to be read again so soon")}
        health["read_at"] = time.time()
    return None


def _listing(ws, source, lanes, fetch, health=None, allowed=None, deadline=None):
    """Ask the source. -> (its jobs, None) or (None, why it could not be read). Nothing is written."""
    target = targeting(ws)
    countries = _where(ws, source, target)[0]
    narrow = ({"countries": sorted(countries)}
              if countries and source["kind"] in ("himalayas", *boards.HOME) else {})
    if source["kind"] in boards.MOST_PAGES:
        narrow["pages"] = (allowed or BUDGET)["pages"]
        if deadline:
            narrow["deadline"] = deadline
        # earlier pages were judged by the settings of then: changed settings start from the top
        if health and health.get("resume") and health.get("signature") == _signature(source, lanes, target):
            narrow["resume"] = health["resume"]
    try:
        return fetch(source["kind"], source["board"], company=source.get("company", ""), **narrow), None
    except WorkspaceError as error:
        if health is not None and getattr(error, "kind", "") == "unreachable" and str(error).startswith("Could not read the source"):
            health.pop("read_at", None)  # no answer came at all (offline): trying again is not "too soon"
        return None, error


# ------------------------------------------------------------------------------------------- reading less, and faster
def _read_source(ws, source, lanes, fetch, health, allowed, deadline, signature):
    """_listing, with conditional requests where the last reading allows them. -> (jobs, error, validators sent back).

    A problem with one source is that source's error: it never stops the others."""
    known = _known_validators(source, health, signature)
    with boards.conditional(known) as seen:
        try:
            jobs, error = _listing(ws, source, lanes, fetch, health, allowed, deadline)
        except MemoryError:
            raise
        except Exception as problem:  # a source that sent something unforeseen
            jobs, error = None, boards.SourceError(f"The source could not be read ({type(problem).__name__}).")
        return jobs, error, dict(seen)


def _whole_reading(kind):
    """Whether one request reads the whole list, so that a 304 or a validator says something about all of it."""
    return kind in boards.KINDS and kind not in boards.MOST_PAGES and kind not in ("himalayas", "file")


def _clean_state(health, signature):
    """A source whose last reading went well, with these settings, and left nothing unfinished."""
    return bool(health and health.get("signature") == signature and health.get("fingerprint")
                and not health.get("last_error") and not health.get("failures")
                and not health.get("resume") and not health.get("missed") and not health.get("shrunk"))


def _known_validators(source, health, signature):
    if not _whole_reading(source["kind"]) or not _clean_state(health, signature):
        return {}
    found = health.get("validators")  # a 304 cannot be processed, so only where processing would change nothing
    return found if isinstance(found, dict) and not health.get("empty_runs") else {}


def _fingerprint(jobs):
    """What a list of jobs is, by the numbers it lists: the same text again means the same jobs are listed."""
    names = sorted(boards.listed_ids(jobs) or {boards.slug(job) for job in jobs})
    return hashlib.sha256(("\n".join(names) + f"\n{len(jobs)}").encode()).hexdigest()[:16]


def _complete(jobs):
    return not (getattr(jobs, "cut", None) or getattr(jobs, "resume", None) or getattr(jobs, "sliced", False))


def _recent(health, source, allowed, signature, today, now=None):
    """-> the time a source that was read well lately may be read again, or 0 when it may be read now."""
    hours = least_hours(allowed, source["kind"])
    done, now = health.get("fetched_at", 0), now or time.time()
    if not hours or not _clean_state(health, signature) or not isinstance(done, (int, float)):
        return 0
    if health.get("last_run") != today.isoformat():  # another day: counted as a new day of reading
        return 0
    return done + hours * 3600 if done <= now < done + hours * 3600 else 0


def _clock(moment, now=None):
    now = now or time.time()
    return time.strftime("%H:%M" if moment - now < 86400 - 3600 else "%Y-%m-%d %H:%M", time.localtime(moment))


def _unchanged(source, health, why):
    key = source_key(source)
    return {"source": key, "error": "", "listed": health.get("listed", 0), "matching": health.get("matching", 0),
            "added": [], "duplicate": 0, "waiting": 0, "closed": 0, "elsewhere": 0, "out_of_area": 0, "expired": 0,
            "skipped": [], "off_target": 0, "off_target_why": {}, "left_out": health.get("left_out", 0),
            "left_out_titles": [], "by_field": 0, "stopped": False, "shrunk": False, "unchanged": why}


def _still_listed(state, key, source, today):
    """What was listed at the last reading is still listed: it is confirmed open again today, as a reading would."""
    if source["kind"] not in boards.LIVE:
        return
    for entry in state["vacancies"].values():
        if entry.get("source") == key and entry.get("status") == OPEN and not entry.get("gone_since"):
            _mark(entry, OPEN, today, "listed on the employer's board")
            entry["last_seen"] = today.isoformat()


def _refused_for_the_run(error):
    """Too many requests (429): the host is left alone for the rest of this search."""
    return getattr(error, "kind", "") == "refused" and "429" in str(error)


def _checked(entry):
    """What a check or your own observation sets on an entry."""
    return tuple((entry or {}).get(k) for k in ("status", "status_detail", "checked_on", "attempted_on"))


def _waiting_file(ws):
    return ws.root / "waiting.json"


def _read_waiting(ws):
    try:
        data = storage.read_json(_waiting_file(ws)) if _waiting_file(ws).exists() else {}
    except (WorkspaceError, ValueError, OSError):
        return {}
    return data if isinstance(data, dict) else {}


def waiting_rows(ws, key, today):
    """Postings of one source that matched but found no room in a search's budget: [{"id", "job", "seen_on"}]. Ones
    past their closing date, or waiting longer than WAIT_DAYS, are let go."""
    oldest = (today - timedelta(days=WAIT_DAYS)).isoformat()
    return [r for r in _read_waiting(ws).get(key, [])
            if r["seen_on"] >= oldest and not (r["job"].get("expires") and r["job"]["expires"] < today.isoformat())]


def _save_waiting(ws, key, rows):
    with storage.locked(_waiting_file(ws)):
        data = _read_waiting(ws)
        if not rows and key not in data:
            return
        data[key] = rows[:KEPT_WAITING]
        if not rows:
            del data[key]
        storage.write_json(_waiting_file(ws), data)


def _take_in(ws, source, lanes, state, stored, today, jobs, error, limit=None, match=None, meanwhile=(), quota=None,
             drain=False, cancelled=lambda: False):
    """Merge one reading into `state` and import what is new. `meanwhile`: vacancies whose state you (or a check) set
    while the source was being read; that is newer than the reading and stays. `drain`: nothing was read; only the
    postings that were waiting are taken in. `cancelled()`: you stopped the search. Whatever has not been compared yet
    waits, read and kept, for the next search; nothing is downloaded again."""
    target = targeting(ws)
    key, signature = source_key(source), _signature(source, lanes, target)
    countries, near = _where(ws, source, target)
    health = state["sources"].setdefault(key, {})
    if not drain and health.get("signature") != signature:
        health.update({"signature": signature, "empty_runs": 0, "failures": 0})
        health.pop("resume", None)
    queued = waiting_rows(ws, key, today)
    offline = drain or bool(error)  # nothing new was read, so only what was waiting can be taken in
    summary = {"source": key, "error": "", "listed": 0, "matching": 0, "added": [], "duplicate": 0, "waiting": 0,
               "closed": 0, "elsewhere": 0, "out_of_area": 0, "expired": 0, "skipped": [],
               "off_target": 0, "off_target_why": {}, "left_out": 0, "left_out_titles": [], "by_field": 0,
               "stopped": False}
    left, abroad, searched = [], [], search_titles(ws, lanes=lanes)
    repeated_today = health.get("last_run") == today.isoformat()
    if not drain:
        health["last_run"] = today.isoformat()
    verifiable, complete = source["kind"] in boards.LIVE, source["kind"] in boards.COMPLETE
    mine = {i: e for i, e in state["vacancies"].items() if e.get("source") == key and i not in meanwhile}
    if error:
        if source["kind"] == "arbeitnow" and getattr(error, "kind", "") != "refused":
            health.pop("read_at", None)  # nothing was read and nothing refused: you may try again at once
        summary["error"] = health["last_error"] = str(error)
        if not repeated_today:
            health["failures"] = health.get("failures", 0) + 1
        if getattr(error, "wait", 0):
            health["not_before"] = time.time() + min(error.wait, 86400)
        for entry in mine.values():
            if entry.get("status") != CLOSED:
                _mark(entry, INACCESSIBLE, today, str(error))
        jobs, mine = boards.Listing(), {}

    listed = boards.listed_ids(jobs)
    shrunk = False
    summary["shrunk"] = False
    if not offline:
        # a board that suddenly lists less than half of before is more likely broken than emptied
        listed = boards.listed_ids(jobs)
        count = max(len(listed), len(jobs))
        sliced = getattr(jobs, "sliced", False)  # a part of a long list: its size and absences say nothing
        shrunk = not sliced and health.get("listed", 0) >= 10 and count < health["listed"] / 2
        if shrunk and not repeated_today:
            health["shrunk_days"] = health.get("shrunk_days", 0) + 1
        if shrunk and health.get("shrunk_days", 0) >= SHRUNK_DAYS:
            shrunk = False  # it has stayed this small on several days: that is the board now
        summary["shrunk"] = shrunk
        health.update({"failures": 0, "last_error": "", "last_success": today.isoformat(), "shrunk": shrunk})
        if not shrunk:  # the earlier size stays the yardstick while the drop is in doubt
            health.update({"listed": count, "shrunk_days": 0})
        summary["listed"] = len(jobs)
        cut, resume = getattr(jobs, "cut", None), getattr(jobs, "resume", None)
        summary["cut"] = health["cut"] = {**cut, "continues": True} if cut and resume else cut
        health.pop("resume", None)
        health.pop("not_before", None)
        health.pop("missed", None)
        if resume:
            health["resume"] = resume
        from . import employers  # it uses this module

        if source["kind"] in employers.AGGREGATORS and jobs and not shrunk:
            state.setdefault("employers", {})[key] = {
                "seen_on": today.isoformat(), "employers": employers.tally(ws, jobs, source, lanes, countries, target)}

        expiry = {str(j.get("requisition_id")): j.get("expires") for j in jobs}
        for vacancy_id, entry in mine.items():
            if not verifiable:
                continue
            if entry.get("requisition_id") and jobs and not shrunk:
                if entry["requisition_id"] in listed:
                    entry.pop("gone_since", None)
                elif not sliced:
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
    try:
        profile = ws.profile()
    except (WorkspaceError, OSError, ValueError):
        profile = None  # without it only your titles decide
    judged = {}  # one listing is asked about by the widening, the order before the limit and the left-out list

    def judge(job, posting_profile, searched_titles):
        key = (id(job), tuple(searched_titles))
        if key not in judged:
            judged[key] = fitness.relevance(job, posting_profile, searched_titles)
        return judged[key]
    fresh, planned = [], {}
    held = {r["job"].get("requisition_id") or r["id"]: r for r in queued}
    again = [r for number, r in held.items() if str(number) not in listed]  # what was read again is judged as read
    since = {boards.slug(r["job"]): r["seen_on"] for r in queued}
    if complete and jobs and not shrunk:
        again = []  # a whole board that no longer lists them: they are gone
    queue, todo = [], [*jobs, *(r["job"] for r in again)]

    def wait(job, seen_on=None):
        queue.append({"id": boards.slug(job), "job": job, "seen_on": (seen_on or since.get(boards.slug(job)) or today.isoformat())})

    for position, job in enumerate(todo):
        breathe()
        if cancelled():  # the rest of what was read is kept to be compared by the next search
            summary["stopped"] = True
            for later in todo[position:]:
                wait(later)
            summary["waiting"] += len(todo) - position
            break
        title = str(job.get("title") or "")
        lane = lane_of(title, source, lanes)
        vacancy_id = boards.slug(job)
        found_by = ""
        if wanted in title.lower() and (lane is None or off_target(job, target) == "title"):
            found_by, other = by_field(job, profile, target, source, lanes, judge)
            lane = other if found_by and lane is None else lane
        if lane is None or wanted not in title.lower():
            gone = job.get("expires") and job["expires"] < today.isoformat()
            if vacancy_id not in stored and not (gone or geography.elsewhere(job, countries) or area.outside(job, near)):
                left.append(("lane" if lane is None else "match", vacancy_id, "", job))
            continue
        if vacancy_id not in stored:  # each is counted and reported, so a wrong setting is visible
            away = geography.elsewhere(job, countries)
            reason = ("expired" if job.get("expires") and job["expires"] < today.isoformat() else
                      "elsewhere" if away else
                      "out_of_area" if area.outside(job, near) else "")
            if reason:
                summary[reason] += 1
                if reason == "elsewhere":
                    abroad.append({**_left_row(source, vacancy_id, lane, job, today, verifiable), "reason": away})
                continue
            why = _off_kind(job, target) if found_by else off_target(job, target)
            if why:
                summary["off_target"] += 1
                summary["off_target_why"][why] = summary["off_target_why"].get(why, 0) + 1
                left.append((why, vacancy_id, lane, job))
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
        fresh.append((str(job.get("published") or ""), vacancy_id, lane, job, found_by))

    fresh.sort(key=lambda f: f[0], reverse=True)  # newest first, so a limit never hides today's openings behind old ones
    # before the limit: your titles first (newest first), other fields and levels beyond you last; of what is taken
    # beyond your titles, the closest to your field first
    order = []
    for item in fresh:
        breathe()
        if cancelled():
            break
        order.append(_before_limit(item[3], item[4], profile, searched, judge))
    if len(order) < len(fresh):  # stopped while comparing: what is not placed yet waits, whole
        summary["stopped"] = True
        for item in fresh:
            wait(item[3])
        summary["waiting"] += len(fresh)
        fresh = []
    else:
        fresh = [fresh[i] for i in sorted(range(len(fresh)), key=order.__getitem__)]
    if quota is None:
        quota = limit or source.get("limit") or budget(ws)["jobs"]
    known = duplicates.Index(stored.values())
    for _, vacancy_id, lane, job, found_by in fresh:
        record = {k: v for k, v in job.items() if k not in boards.META}
        if known.has(record):
            summary["duplicate"] += 1
            continue
        seen_on = date.fromisoformat(since[boards.slug(job)]) if boards.slug(job) in since else today
        if len(summary["added"]) >= quota or cancelled():
            summary["stopped"] = summary["stopped"] or cancelled()
            summary["waiting"] += 1
            queue.append({"id": vacancy_id, "job": job, "seen_on": seen_on.isoformat()})
            left.append(("limit", vacancy_id, lane, job))  # a partial listing may not show it next time
            continue
        had = set(stored)
        _stored(ws, stored)  # you may have added some since this reading began
        for other in stored.keys() - had:
            known.add(stored[other])
        if vacancy_id in stored or known.has(record):
            summary["duplicate"] += 1
            continue
        try:
            ws.add_vacancy(vacancy_id, record)
        except WorkspaceError as error:
            summary["skipped"].append(str(error))
            continue
        stored[vacancy_id] = record
        known.add(record)
        state["vacancies"][vacancy_id] = _entry(source, job, lane, seen_on, verifiable, found_by)
        summary["added"].append(vacancy_id)
        summary["by_field"] += bool(found_by)

    _save_waiting(ws, key, queue)
    partial = offline or getattr(jobs, "sliced", False) or bool(health.get("resume")) or summary["stopped"]
    if not offline:
        if summary["added"] or summary["waiting"] or health.get("resume"):
            health["empty_runs"] = 0
        elif not repeated_today:
            health["empty_runs"] = health.get("empty_runs", 0) + 1
    if not offline or left or abroad:
        # a reading of part of a list does not replace what was held back from the other parts
        _remember_left_out(ws, key, source, left, searched, today, verifiable, summary, profile, abroad, partial, judge)
        health.update({"left_out": summary["left_out"]})
    health["added"] = len(summary["added"])
    if not offline:
        health.update({"matching": summary["matching"], "elsewhere": summary["elsewhere"],
                       "out_of_area": summary["out_of_area"], "off_target": summary["off_target"]})
    return summary


def _before_limit(job, found_by, profile, searched, judge=fitness.relevance):
    if profile is None:
        return (bool(found_by), False, False, 0)
    fit = judge(job, profile, searched)
    return (bool(found_by), fit["level"] == fitness.UNRELATED,
            bool(occupations.seniority_gap(job.get("title"), occupations.years_for_seniority(profile))),
            -fitness.fit_points(fit) if found_by else 0)


def _entry(source, job, lane, today, verifiable, found_by=""):
    return {**({"found_by": found_by} if found_by else {}), "source": source_key(source), "lane": lane or "", "requisition_id": str(job.get("requisition_id") or ""),
            "published": job.get("published") or "", "updated": job.get("updated") or "",
            **({"expires": job["expires"]} if job.get("expires") else {}),
            "first_seen": today.isoformat(), "last_seen": today.isoformat(),
            "status": OPEN if verifiable else UNVERIFIED, "checked_on": today.isoformat() if verifiable else "",
            "status_detail": "listed on the employer's board" if verifiable else "from a file; not checked"}


# ------------------------------------------------------------------------------------------------------------ left out
def _left_out_file(ws):
    return ws.root / "left_out.json"


def _read_left_out(ws):
    try:
        data = storage.read_json(_left_out_file(ws)) if _left_out_file(ws).exists() else {}
    except (WorkspaceError, ValueError, OSError):
        return {}  # only a convenience copy of the last readings; the next one rebuilds it
    return data if isinstance(data, dict) else {}


def _left_row(source, vacancy_id, lane, job, today, verifiable):
    return {"id": vacancy_id, "title": str(job.get("title") or ""), "company": str(job.get("company") or ""),
            "location": str(job.get("location") or ""), "url": str(job.get("url") or ""),
            "record": {k: v for k, v in job.items() if k not in boards.META},
            "entry": _entry(source, job, lane, today, verifiable)}


def _remember_left_out(ws, key, source, left, searched, today, verifiable, summary, profile=None, abroad=(),
                       partial=False, judge=fitness.relevance):
    """Keep what the filters (or the limit) left out of this reading, so nothing disappears without a word."""
    rows = []
    for why, vacancy_id, lane, job in left:
        breathe()
        title = str(job.get("title") or "")
        near = (why in ("limit", "arrangement", "employment_type") or titles.close(title, searched)
                or bool(searched and profile is not None
                        and judge(job, profile, searched)["level"] == fitness.ON))
        rows.append({**_left_row(source, vacancy_id, lane, job, today, verifiable), "why": why, "close": near})
    with storage.locked(_left_out_file(ws)):
        before = _read_left_out(ws).get(key, {}) if partial else {}
    now, abroad = {r["id"] for r in rows}, list(abroad)
    rows += [r for r in before.get("jobs", []) if r["id"] not in now]
    seen = {r["id"] for r in abroad}
    abroad += [r for r in before.get("elsewhere", []) if r["id"] not in seen]
    rows.sort(key=lambda r: r["record"].get("published") or r["entry"]["published"], reverse=True)
    rows.sort(key=lambda r: not r["close"])  # when there are too many to keep, the closest stay
    summary["left_out"] = len(rows)
    summary["left_out_titles"] = _by_title([{**r, "source": key} for r in rows])[:25]
    with storage.locked(_left_out_file(ws)):
        data = _read_left_out(ws)
        kept = [r for r in rows if not (r["record"].get("url") and source["kind"] in boards.REMOVE_EXPIRED
                                        and r["entry"].get("expires") and r["entry"]["expires"] < today.isoformat())]
        data[key] = {"seen_on": today.isoformat(), "total": len(rows), "jobs": kept[:KEPT_LEFT_OUT],
                     "elsewhere": abroad[:KEPT_LEFT_OUT]}
        storage.write_json(_left_out_file(ws), data)


def _by_title(rows):
    found = {}
    for row in rows:
        item = found.setdefault((titles.plain(row["title"]), row["why"]), {
            "title": row["title"], "why": row["why"], "close": row["close"], "count": 0, "companies": [], "ids": [],
            "sources": []})
        item["count"] += 1
        item["ids"].append(row["id"])
        for field, value in (("companies", row["company"]), ("sources", row["source"])):
            if value and value not in item[field]:
                item[field].append(value)
    return sorted(found.values(), key=lambda i: (not i["close"], -i["count"], i["title"].casefold()))


def left_out(ws):
    """What the last reading of each configured source did not import because of your titles, lanes, targeting or limit.

    -> {"total" (all postings), "kept" (those that can still be taken in), "close" (kept ones near what you search),
    "titles": [{"title", "why" ("title", "lane", "match", "arrangement", "employment_type" or "limit"), "close",
    "count", "companies", "ids", "sources"}], "elsewhere": [{"id", "title", "company", "location", "url", "reason",
    "stored"}]}, close titles first. "elsewhere" lists what is outside the countries you search, with the reason quoted;
    it is not part of the counts. Distance is not listed here."""
    try:
        keys = {source_key(s) for s in configuration(ws)[0]}
    except WorkspaceError:
        keys = set()
    stored, state = set(ws.vacancy_ids()), _read_left_out(ws)
    rows, total = [], 0
    for key, record in state.items():
        if key not in keys:
            continue
        waiting = [{**r, "source": key} for r in record.get("jobs", []) if r["id"] not in stored]
        total += record.get("total", 0) - (len(record.get("jobs", [])) - len(waiting))
        rows += waiting
    return {"total": total, "kept": len(rows), "close": sum(r["close"] for r in rows), "titles": _by_title(rows),
            "elsewhere": _elsewhere(ws, keys, state, stored)}


def _elsewhere(ws, keys, left, stored):
    """What was not imported, and what is stored but no longer shortlisted, because it is in other countries."""
    fields = ("id", "title", "company", "location", "url", "reason")
    found = {r["id"]: {**{f: r.get(f, "") for f in fields}, "stored": False}
             for key, record in left.items() if key in keys
             for r in record.get("elsewhere", []) if r["id"] not in stored}
    try:
        outside = outside_search(ws)
    except (WorkspaceError, ValueError):
        return list(found.values())
    entries = load(ws)["vacancies"]
    for vacancy_id, vacancy in _stored(ws).items():
        reason = outside(vacancy, entries.get(vacancy_id, {}))
        if reason:
            found[vacancy_id] = {**{f: str(vacancy.get(f) or "") for f in fields}, "id": vacancy_id, "reason": reason,
                                 "stored": True}
    return list(found.values())


def keep(ws, ids, today=None):
    """Import left-out vacancies after all. -> {"added": [id], "duplicate": [id], "missing": [id]}; nothing is fetched."""
    today = today or date.today()
    result = {"added": [], "duplicate": [], "missing": []}
    with storage.locked(ws.root / "discovery.json"):
        state, stored = load(ws, strict=True), _stored(ws)
        held = {r["id"]: r for record in _read_left_out(ws).values()
                for r in record.get("jobs", []) + record.get("elsewhere", [])}
        known = duplicates.Index(stored.values())
        for vacancy_id in dict.fromkeys(ids):
            row = held.get(vacancy_id)
            if vacancy_id in stored or (row and known.has(row["record"])):
                result["duplicate"].append(vacancy_id)
            elif row is None:
                result["missing"].append(vacancy_id)
            else:
                ws.add_vacancy(vacancy_id, row["record"])
                stored[vacancy_id] = row["record"]
                known.add(row["record"])
                # the listing it was seen in may be days old by now
                state["vacancies"][vacancy_id] = {**row["entry"], "kept_on": today.isoformat()}
                result["added"].append(vacancy_id)
        _store(ws, state)
    return result


def _merge(current, reading, before, key):
    """Put into `current` what one reading changed (`before` -> `reading`), keeping what you changed in the meantime."""
    for part in ("sources", "employers"):
        if key in reading.get(part, {}):
            current.setdefault(part, {})[key] = reading[part][key]
    for vacancy_id, new in reading["vacancies"].items():
        old, now = before.get(vacancy_id), current["vacancies"].get(vacancy_id)
        if new == old:
            continue
        if now is None:
            current["vacancies"][vacancy_id] = new
        elif old is None:  # you dismissed or recorded it just as it was imported
            current["vacancies"][vacancy_id] = {**new, **now} if now.get("status_detail") else {**now, **new}
        elif _checked(now) == _checked(old):
            for field in {*old, *new}:
                if old.get(field) != new.get(field):
                    if field in new:
                        now[field] = new[field]
                    else:
                        now.pop(field, None)


def run(ws, sources, lanes, today=None, everything=False, limit=None, match=None, fetch=boards.fetch,
        progress=lambda done, total, key: None, cancelled=lambda: False, phase=lambda what, n: None, force=False):
    """Run every due source. -> list of summaries; resting sources are reported, not read.

    One search takes at most the [budget]: new vacancies, pages of each paged list, and minutes. What finds no room
    waits and is taken in by a later search without being downloaded again; `limit` caps the new ones per source.

    Reading a source and judging its postings can take minutes, so neither holds the lock: each reading works on a
    copy of the state, and only what it changed is then written into the state as it is by then.

    Downloads run ahead on up to [budget] workers threads (default 4), on different hosts only; the postings are
    judged and written one source at a time, in the order of `sources`. A source read well less than [budget]
    min_hours ago (default 6) is not downloaded again unless `force`; a list the server calls unchanged (304) or that
    lists the same jobs as at the last reading has nothing to process."""
    from . import sourcehealth

    today = today or date.today()
    path = ws.root / "discovery.json"
    with storage.locked(path):
        state = load(ws, strict=True)
        _store(ws, state)  # a damaged file is refused before anything is asked
    allowed = budget(ws)
    room, deadline = allowed["jobs"], time.monotonic() + allowed["minutes"] * 60
    # those the last search had no time for go first
    sources = sorted(sources, key=lambda s: not state["sources"].get(source_key(s), {}).get("missed"))
    stored, summaries, observed = _stored(ws), [], []
    target = targeting(ws)
    signatures = {source_key(s): _signature(s, lanes, target) for s in sources}
    refused = set()  # hosts that answered 429 in this search

    def share(source, number):
        cap = limit or source.get("limit") or -(-room // (len(sources) - number))
        return max(0, min(cap, room))

    def drain(source, number, answer):
        """Take in what was waiting for a source that is not read now."""
        nonlocal room
        if not waiting_rows(ws, source_key(source), today):
            return answer
        with storage.locked(path, timeout=60):
            current = load(ws, strict=True)
            _stored(ws, stored)
            got = _take_in(ws, source, lanes, current, stored, today, boards.Listing(), None, limit, match,
                           quota=share(source, number), drain=True)
            _store(ws, current)
        room -= len(got["added"])
        return {**answer, "added": got["added"], "waiting": got["waiting"]}

    def due(source):
        """Would this source be downloaded now? The same questions as below, but nothing is written."""
        key, kind = source_key(source), source["kind"]
        health = state["sources"].get(key, {})
        asked = health.get("not_before", 0)
        least = boards.LEAST_SECONDS.get(kind, 0)
        return not (boards.retired(kind) or kind == "file" or not boards.host_of(kind, source["board"])
                    or (resting_until(health, signatures[key]) > today.isoformat() and not everything)
                    or time.time() < asked <= time.time() + 86400
                    or (least and time.time() < health.get("read_at", 0) + least <= time.time() + least)
                    or (not (force or everything) and _recent(health, source, allowed, signatures[key], today)))

    ahead = None

    def reading(source, health):
        def read():
            if cancelled() or time.monotonic() > deadline:
                return None
            got = _read_source(ws, source, lanes, fetch, health, allowed, deadline, signatures[source_key(source)])
            if _refused_for_the_run(got[1]):  # at once: the next source of this host must not be asked
                ahead.stop_host(boards.host_of(source["kind"], source["board"]))
            return got
        return read

    workers = max(1, min(allowed["workers"], FETCHING_RANGES["workers"][1]))
    if workers > 1 and not cancelled():
        tasks = [(source_key(s), boards.host_of(s["kind"], s["board"]),
                  reading(s, dict(state["sources"].get(source_key(s), {})))) for s in sources if due(s)]
        if len(tasks) > 1:
            ahead = fetching.Prefetch(tasks, workers)
            ahead.start()  # only now: the readings use `ahead`
    try:
        for number, source in enumerate(sources):
            if cancelled():  # you stopped the search: what was read stays, the rest waits for the next one
                break
            key = source_key(source)
            host = boards.host_of(source["kind"], source["board"])
            progress(number, len(sources), key)
            later, signature = "", signatures[key]
            with storage.locked(path):
                state = load(ws, strict=True)
                until = resting_until(state["sources"].get(key), signature)
                if until > today.isoformat() and not everything:
                    later = {"source": key, "resting_until": until}
                elif time.monotonic() > deadline and not (ahead and ahead.ready(key)):  # read already: kept
                    state["sources"].setdefault(key, {})["missed"] = True
                    _store(ws, state)
                    later = {"source": key, "resting_until": "the next search", "why": "this search's time was up"}
                elif host and host in refused:
                    later = {"source": key, "resting_until": "the next search",
                             "why": "the site answered 429 (too many requests) earlier in this search, so it is left alone"}
                elif (not (force or everything) and not boards.retired(source["kind"])
                      and _recent(state["sources"].get(key, {}), source, allowed, signature, today)):
                    again = _recent(state["sources"].get(key, {}), source, allowed, signature, today)
                    later = {"source": key, "resting_until": _clock(again),
                             "why": f"read less than {least_hours(allowed, source['kind'])} hours ago and unchanged "
                                    "settings; --force reads it now"}
                else:
                    later = _not_now(source, state)
                if not later:
                    if source["kind"] in boards.LEAST_SECONDS:
                        _store(ws, state)  # so that a second search started now does not read it too
                    asked = {i: _checked(e) for i, e in state["vacancies"].items()}
                    health = dict(state["sources"].get(key, {}))
            if later:
                summaries.append(drain(source, number, later))  # what waited needs no request
                continue
            got = ahead.result(key) if ahead else None
            if got is fetching.STOPPED:
                summaries.append(drain(source, number, {"source": key, "resting_until": "the next search",
                                                        "why": "the site answered 429 (too many requests) earlier in this search, so it is left alone"}))
                continue
            jobs, error, seen = got or _read_source(ws, source, lanes, fetch, health, allowed, deadline, signature)
            if _refused_for_the_run(error) and host:
                refused.add(host)
                if ahead:
                    ahead.stop_host(host)
            why = ""
            if getattr(error, "kind", "") == "unchanged":
                why = "the server says nothing changed since the last reading"
            elif (not error and jobs and _clean_state(health, signature) and _fingerprint(jobs) == health["fingerprint"]
                  and _complete(jobs) and health.get("last_run") == today.isoformat()):  # a new day is counted
                why = "it lists the same jobs as at the last reading"
            if why:
                with storage.locked(path, timeout=60):
                    current = load(ws, strict=True)
                    kept = current["sources"].setdefault(key, {})
                    kept.update({"fetched_at": time.time(), "last_success": today.isoformat()})
                    if seen and _whole_reading(source["kind"]):
                        kept["validators"] = seen
                    _still_listed(current, key, source, today)
                    _store(ws, current)
                summaries.append(drain(source, number, _unchanged(source, health, why)))
                observed.append((source, summaries[-1], None))
                continue
            phase("judging", len(jobs or ()))  # a long list takes a while to sort against your titles and profile
            with storage.locked(path):
                state = load(ws, strict=True)
            before = copy.deepcopy(state["vacancies"])
            meanwhile = {i for i, e in before.items() if _checked(e) != asked.get(i)}
            _stored(ws, stored)
            fingerprint = _fingerprint(jobs) if not error and jobs else ""
            whole = not error and _complete(jobs)
            summaries.append(_take_in(ws, source, lanes, state, stored, today, jobs, error, limit, match, meanwhile,
                                      share(source, number), cancelled=cancelled))
            observed.append((source, summaries[-1], error))
            if not error:
                kept = state["sources"][key]
                kept["fetched_at"] = time.time()
                complete = whole and not summaries[-1].get("stopped")
                for name in ("fingerprint", "validators"):
                    kept.pop(name, None)
                if complete and fingerprint:
                    kept["fingerprint"] = fingerprint
                    if seen and _whole_reading(source["kind"]):
                        kept["validators"] = seen
            room -= len(summaries[-1]["added"])
            jobs = None  # a long reading is let go before the state is merged and written
            with storage.locked(path, timeout=60):  # what was read is not thrown away over a short wait
                current = load(ws, strict=True)
                _merge(current, state, before, key)
                _store(ws, current)
    finally:
        if ahead:
            ahead.close()
        sourcehealth.record(ws, observed, today)  # only a note: it never raises
    _note_search(ws, path, summaries)
    return summaries


def _note_search(ws, path, summaries):
    """Remember in one line what the search read, so that Today can say it after a restart and when nothing was new."""
    read = [s for s in summaries if "resting_until" not in s]
    if not summaries:
        return
    note = {"at": time.strftime("%Y-%m-%d %H:%M"), "sources": len(summaries), "read": sum(s.get("listed", 0) for s in read),
            "new": sum(len(s.get("added", [])) for s in read), "matched": sum(s.get("matching", 0) for s in read),
            "failed": sum(1 for s in read if s.get("error")), "resting": len(summaries) - len(read),
            **({"stopped": True} if any(s.get("stopped") for s in read) else {})}
    try:
        with storage.locked(path, timeout=60):
            current = load(ws, strict=True)
            current["last_search"] = note
            _store(ws, current)
    except (WorkspaceError, OSError):
        pass  # only a note


# -------------------------------------------------------------------------------------------------------- verification
def checkable(entry):
    """Whether verify() can ask a source about this vacancy; one you added by hand has none to ask."""
    return str(entry.get("source") or "").partition(":")[0] in boards.LIVE and bool(entry.get("requisition_id"))


def verify(ws, vacancy_ids, today=None, check=boards.check_one):
    """Re-check chosen vacancies at their source. -> [(id, status, detail)].

    The source is asked without holding the lock; what you record meanwhile stays."""
    today = today or date.today()
    path = ws.root / "discovery.json"
    vacancy_ids, results = list(vacancy_ids), []
    for vacancy_id in vacancy_ids:
        ws.vacancy(vacancy_id)  # an unknown id is refused before anything is asked or written
    for vacancy_id in vacancy_ids:
        with storage.locked(path):
            asked = load(ws, strict=True)["vacancies"].get(vacancy_id, {})
        kind, _, board = str(asked.get("source") or "").partition(":")
        answer = check(kind, board, asked["requisition_id"]) if checkable(asked) else None
        with storage.locked(path):
            state = load(ws, strict=True)
            entry = state["vacancies"].setdefault(vacancy_id, {"status": UNVERIFIED})
            if answer is None:
                results.append((vacancy_id, entry.get("status", UNVERIFIED),
                                "no source can be asked; open the posting yourself and use --seen open|closed"))
            elif asked and _checked(entry) != _checked(asked):
                results.append((vacancy_id, entry.get("status", UNVERIFIED),
                                "it was updated while being checked, and that stays"))
                continue
            else:
                status, detail = answer
                if (status == CLOSED and kind in ("ashby", "personio")
                        and state["sources"].get(entry["source"], {}).get("shrunk")):
                    status, detail = UNVERIFIED, "the board lists far fewer openings than before; open the posting"
                if status == OPEN:
                    entry.pop("gone_since", None)
                if status != OPEN and entry.get("status") == CLOSED:  # only evidence of being open reopens it
                    results.append((vacancy_id, CLOSED, "still recorded as closed; " + detail))
                else:
                    _mark(entry, status, today, detail)
                    results.append((vacancy_id, status, detail))
            _store(ws, state)
    return results


def record_observation(ws, vacancy_id, seen, today=None):
    """You looked at the posting yourself."""
    today = today or date.today()
    ws.vacancy(vacancy_id)
    with storage.locked(ws.root / "discovery.json"):
        state = load(ws, strict=True)
        _mark(state["vacancies"].setdefault(vacancy_id, {}), seen, today, "seen by you")
        _store(ws, state)


def restore(ws, vacancy_id):
    """Show a dismissed vacancy again."""
    ws.vacancy(vacancy_id)
    with storage.locked(ws.root / "discovery.json"):
        state = load(ws, strict=True)
        state["vacancies"].get(vacancy_id, {}).pop("dismissed", None)
        _store(ws, state)


def dismiss(ws, vacancy_id, reason=""):
    """Keep the vacancy, but stop showing it."""
    ws.vacancy(vacancy_id)
    with storage.locked(ws.root / "discovery.json"):
        state = load(ws, strict=True)
        entry = state["vacancies"].setdefault(vacancy_id, {"status": UNVERIFIED})
        entry["dismissed"] = reason or "dismissed"
        _store(ws, state)


# ---------------------------------------------------------------------------------------------------- what else to read
_ON_THE_SPOT = {occupations.HEALTH, occupations.EDUCATION, occupations.MECHANICAL, occupations.ELECTRICAL,
                occupations.BUILDING, occupations.CONSTRUCTION, occupations.DRIVING, occupations.LOGISTICS,
                occupations.HOSPITALITY, occupations.RETAIL, occupations.SECURITY}
# work that is commonly advertised as remote: only a title that reads as one of these is offered a remote board unasked
_REMOTE_WORK = {occupations.SOFTWARE, occupations.DATA, occupations.IT_OPS, occupations.CUSTOMER, occupations.SALES,
                occupations.MARKETING, occupations.DESIGN, occupations.BUSINESS, occupations.OPERATIONS,
                occupations.FINANCE, occupations.HR, occupations.OFFICE, occupations.CULTURE}


_SEASONAL = re.compile(r"landscap|groundskeep|seasonal|attendant|lifeguard|forestry|\blabou?rer|\bresort\b|\bcook\b|"
                       r"\bkitchen|\bserver\b|\bwait(?:er|ress)", re.I)


def seasonal_work(wanted):
    """Is one of these titles the kind of work the US seasonal-jobs feed lists?"""
    return any(occupations.HOSPITALITY in occupations.families(t) or _SEASONAL.search(t) for t in wanted)


def suggest_sources(ws, limit=16, titles_text=""):
    """Public sources you have not added that cover your titles and countries. Nothing is requested or saved.

    `titles_text` are titles being typed and not saved yet. -> [{"kind", "board", "because"}]. Employer careers pages
    come from employers.suggest()."""
    try:
        sources, lanes = configuration(ws)
    except WorkspaceError:
        sources, lanes = [], []
    target = targeting(ws)
    countries = set(target.get("countries", [])) or _wanted_countries(ws) or _home_countries(ws)
    typed = [t.strip() for t in re.split(r"[\n;]+", str(titles_text or "")) if t.strip()]
    wanted = [t for t in dict.fromkeys(typed or search_titles(ws, lanes=lanes)) if t.strip()]
    if not wanted:
        wanted = [s["title"] for s in suggest_titles(ws, 3)]
    families = {title: occupations.families(title) for title in wanted}
    found = []
    if "DE" in countries:
        found.append(("arbeitnow", "germany", "a job board for Germany. Off unless you add it and confirm its terms: "
                                              "link back to Arbeitnow, and commercial use of its API needs its "
                                              "agreement"))
    if "SE" in countries:
        found += [("jobtech", t, f"the Swedish employment service, searched for {t}") for t in wanted[:3]]
    if "GB" in countries:
        if any(occupations.EDUCATION in families[t] for t in wanted):
            found.append(("teaching-vacancies", "england", "school jobs in England"))
    if "US" in countries and seasonal_work(wanted):
        found.append(("us-seasonal", "all", "temporary non-farm jobs in the United States (landscaping, hospitality, "
                                            "recreation), from the Department of Labor's feed"))
    asked = target.get("arrangements")
    if "remote" in (asked or ["remote"]):
        # unasked, remote boards are offered only for work that is commonly done remotely, not for a ward or a workshop
        remote = [t for t in wanted if asked or families[t] & _REMOTE_WORK and not families[t] & _ON_THE_SPOT][:3]
        found += [("himalayas", t, f"remote jobs, searched for {t}") for t in remote]
        found += [("jobicy", t, f"remote jobs, searched for {t}; read at most hourly") for t in remote]
        if remote:  # whole lists, filtered here by your titles
            found += [("weworkremotely", "all", "remote jobs in many professions, read at most hourly; it asks to be "
                                                "named and linked, which Rolekeel does"),
                      ("remotive", "all", "remote jobs, a small list read at most every 6 hours; it asks to be named "
                                          "and linked, which Rolekeel does"),
                      ("remoteok", "all", "remote jobs, read at most hourly; it asks to be named and linked, which "
                                          "Rolekeel does")]
    used = {(s["kind"], s["board"].casefold()) for s in sources}
    # these read one list whatever the board says
    whole = {s["kind"] for s in sources if s["kind"] in ("arbeitnow", "teaching-vacancies", "weworkremotely",
                                                         "remotive", "remoteok", "us-seasonal")}
    return [{"kind": k, "board": b, "because": why} for k, b, why in found
            if (k, b.casefold()) not in used and k not in whole][:limit]


# ----------------------------------------------------------------------------------------------------------- relevance
def source_relevance(ws, relevance=None):
    """How many of the vacancies imported from each source are relevant to you.

    relevance(vacancy) -> "on", "adjacent", "unrelated" or "unknown" (True and False mean "on" and "unrelated").
    Without it, relevance.relevance() with your profile and the titles of your lanes and [target] is used.

    -> [{"source", "imported", "on", "adjacent", "unrelated", "unknown", "share" (on / imported, None when nothing was
    imported)}], configured sources first, in their order. Any other answer counts as "unknown"."""
    try:
        sources, lanes = configuration(ws)
    except WorkspaceError:
        sources, lanes = [], []
    if relevance is None:
        from .relevance import relevance as judge

        profile = ws.profile()
        titles = [*targeting(ws).get("titles", []), *(t for lane in lanes for t in lane.get("titles", []))]

        def relevance(vacancy):
            return judge(vacancy, profile, titles)["level"]

    levels = ("on", "adjacent", "unrelated", "unknown")

    def blank(key):
        return {"source": key, "imported": 0, **dict.fromkeys(levels, 0), "share": None}

    rows = {source_key(s): blank(source_key(s)) for s in sources}
    stored = _stored(ws)
    for vacancy_id, entry in load(ws)["vacancies"].items():
        key = entry.get("source")
        if not key or vacancy_id not in stored:
            continue
        level = relevance(stored[vacancy_id])
        if isinstance(level, bool):
            level = "on" if level else "unrelated"
        row = rows.setdefault(key, blank(key))
        row["imported"] += 1
        row[level if level in levels else "unknown"] += 1
    for row in rows.values():
        if row["imported"]:
            row["share"] = round(row["on"] / row["imported"], 3)
    return list(rows.values())
