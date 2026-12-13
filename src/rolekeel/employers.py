"""Employers worth a look, taken only from listings your sources already returned. Nothing is requested or crawled.

Job boards and feeds name many employers. For each, the openings that fit your lanes and the skills those name are
counted. A careers page is shown only when an address inside the fetched listing is one Rolekeel can read and names
that employer; no address is ever guessed or tried here. (boardfinder.py tries a few board names only for an employer name the person types, when they press its button.) For boards.UNCLEAR kinds it is a website link to open yourself,
never a source to add.
"""
import re
import unicodedata
import urllib.parse

from . import boards, discovery, places, skills
from .duplicates import canonical_company, employer_match
from .schema import WorkspaceError

AGGREGATORS = ("arbeitnow", "jobicy", "himalayas", "rss", "file", "jobtech", "teaching-vacancies",
               "nhs-jobs", "remotive", "remoteok", "weworkremotely",
               "us-seasonal")  # other kinds are one employer's own page
_ADDRESS = re.compile(r"https://[^\s\"'<>()\[\]]+")
_MOST = 500
_BOARD_WORDS = re.compile(r"^(?:join|careers?|jobs?)(?=.{3})|(?<=.{3})(?:careers?|jobs?)$")


def _plain(text):
    text = str(text).lower().translate({228: "ae", 246: "oe", 252: "ue", 223: "ss"})
    text = unicodedata.normalize("NFKD", text)  # other accents: the plain letter
    return re.sub(r"[^a-z0-9]", "", text)


def _careers(job, company):
    """An employer-board address found in the listing whose board name belongs to this employer, or None."""
    from .forms import detect_source

    name = _plain(canonical_company(company))
    for address in _ADDRESS.findall(f"{job.get('url', '')}\n{job.get('links', '')}\n{job.get('description', '')}"):
        address = address.rstrip(".,;:!?")
        try:
            found = detect_source(address)
        except (WorkspaceError, ValueError):
            continue
        board = found["board"]
        if found["kind"] == "rss":  # only a feed that is one employer's own: Teamtailor, one host per employer
            host = urllib.parse.urlsplit(board).hostname or ""
            if not host.endswith(".teamtailor.com"):
                continue
            board = host.split(".")[0]
        elif found["kind"] in AGGREGATORS:
            continue
        board = _plain(board)
        for word in dict.fromkeys((board, _BOARD_WORDS.sub("", board))):
            if min(len(word), len(name)) >= 3 and (word.startswith(name) or name.startswith(word)):
                return {**found, "address": address}
    return None


def tally(ws, jobs, source, lanes, countries, target=None):
    """What one source's listing says per employer. -> {employer key: record}, kept in discovery.json."""
    try:
        words = skills.vocabulary(ws, ws.profile())
    except (WorkspaceError, ValueError, OSError):
        words = skills.vocabulary()
    found = {}
    for job in jobs:
        company = str(job.get("company") or "").strip()
        key = canonical_company(company)
        if not key:
            continue
        entry = found.get(key)
        if entry is None:
            if len(found) >= _MOST:
                continue
            entry = found[key] = {"company": company, "openings": 0, "matching": 0, "titles": [], "lanes": [],
                                  "skills": [], "careers": None}
        entry["openings"] += 1
        entry["careers"] = entry["careers"] or _careers(job, company)
        title = str(job.get("title") or "")
        lane = discovery.lane_of(title, source, lanes)
        if lane is None or places.outside(job, countries) or discovery.off_target(job, target or {}):
            continue
        entry["matching"] += 1
        if len(entry["titles"]) < 3:
            entry["titles"].append(title[:120])
        if lane and lane not in entry["lanes"]:
            entry["lanes"].append(lane)
        named = skills.mentioned(f"{title}. {job.get('description', '')}", words)
        entry["skills"] = sorted({*entry["skills"], *named}, key=str.casefold)
    return {key: entry for key, entry in found.items() if entry["matching"]}


def suggest(ws, limit=15):
    """Employers seen in job-board listings that fit your lanes, best first.

    -> [{"company", "openings", "matching", "titles", "lanes", "your_skills", "seen_in": [source key], "last_seen",
    "careers": {"kind", "board", "address"} or None, "website": address or ""}]. "careers" is a source that may be
    suggested; "website" is a careers page of a boards.UNCLEAR kind, for the person to open."""
    state = discovery.load(ws)
    try:
        profile = ws.profile()
    except WorkspaceError:
        profile = {}
    try:
        mine = skills.held(ws, profile, skills.vocabulary(ws, profile))
    except (WorkspaceError, ValueError, OSError):
        mine = set()
    try:
        configured = discovery.configuration(ws)[0]
    except WorkspaceError:
        configured = []
    used = {(s["kind"], s["board"].lower()) for s in configured}
    known = [name for s in configured
             for name in (s.get("company"), "" if s["kind"] in AGGREGATORS else s["board"]) if name]
    skip = [*profile.get("exclude", {}).get("employers", []), *known]
    keys = {discovery.source_key(s) for s in configured}
    merged = {}
    for source, record in state.get("employers", {}).items():
        if source not in keys:
            continue  # a source you removed says nothing any more
        for key, entry in record.get("employers", {}).items():
            item = merged.setdefault(key, {"company": entry["company"], "openings": 0, "matching": 0, "titles": [],
                                           "lanes": [], "skills": set(), "seen_in": [], "last_seen": "",
                                           "careers": None})
            # the same openings may be listed by two boards: the larger count, not the sum
            item["openings"] = max(item["openings"], entry["openings"])
            item["matching"] = max(item["matching"], entry["matching"])
            item["titles"] = list(dict.fromkeys(item["titles"] + entry["titles"]))[:3]
            item["lanes"] = list(dict.fromkeys(item["lanes"] + entry["lanes"]))
            item["skills"] |= set(entry["skills"])
            item["seen_in"].append(source)
            item["last_seen"] = max(item["last_seen"], record.get("seen_on", ""))
            item["careers"] = item["careers"] or entry["careers"]
    result = []
    for item in merged.values():
        careers = item["careers"]
        if any(employer_match(name, item["company"]) for name in skip):
            continue
        if careers and (careers["kind"], careers["board"].lower()) in used:
            continue
        unclear = bool(careers) and careers["kind"] in boards.UNCLEAR
        item["careers"] = None if unclear else careers
        item["website"] = careers["address"] if unclear else ""
        item["your_skills"] = sorted(item.pop("skills") & mine, key=str.casefold)
        result.append(item)
    result.sort(key=lambda r: (-len(r["your_skills"]), -r["matching"], not (r["careers"] or r["website"]), r["company"].casefold()))
    return result[:limit]


# ----------------------------------------------------------------------------------------- a careers page of your own
_SUPPORTED_NOTE = {
    "greenhouse": "Greenhouse", "lever": "Lever", "lever-eu": "Lever", "ashby": "Ashby", "personio": "Personio",
    "recruitee": "Recruitee", "workable": "Workable", "rss": "a feed"}
_FEED = re.compile(r"<link\b[^>]*type=[\"']application/(?:rss|atom)\+xml[\"'][^>]*>", re.I)


def careers_notice(kind):
    """What to show when the person adds a careers page of this kind (docs/SOURCES.md, tier C)."""
    if kind in boards.UNCLEAR:
        return ("This provider documents its job list for the employer's own careers page and does not say that other "
                "programs may read it. Rolekeel reads it only because you added it, makes one request per search and "
                "stays away where a robots.txt asks it to. Remove the source if you doubt that the employer is "
                "happy with it.")
    return ""


def detect_in_page(address, get=None):
    """An employer's own careers page (not a known hiring-system address) -> {"kind", "board", "address", "notice"}.

    Reads that one page, only over https and only when its robots.txt allows it, and looks for the address of a
    hiring system it links to or embeds, or an RSS feed it announces. Nothing else is requested."""
    from . import postings
    from .forms import detect_source

    page = postings.fetch_page(address, get)
    base = str(address).strip()
    candidates = [urllib.parse.urljoin(base, h) for h in re.findall(r"""(?:href|src|data-src)\s*=\s*["']([^"']+)""", page, re.I)]
    candidates += [urllib.parse.urljoin(base, m.group(1)) for tag in _FEED.findall(page)
                   for m in [re.search(r"href=[\"']([^\"']+)", tag)] if m]
    for candidate in dict.fromkeys(candidates):
        if not candidate.startswith("https://"):
            continue
        try:
            found = detect_source(candidate)
        except (WorkspaceError, ValueError):
            continue
        if found["kind"] in AGGREGATORS and found["kind"] != "rss":
            continue
        return {**found, "address": candidate, "notice": careers_notice(found["kind"]), "found_in_page": True}
    pages = len(postings.from_jsonld(page))
    raise WorkspaceError("That page does not link to a hiring system Rolekeel can read"
                         + (f" (it does contain {pages} job posting{'s' if pages != 1 else ''}: use Import a posting)"
                            if pages else "")
                         + ". Open the jobs you like and paste them under Vacancies, Add a job, Import a posting.")
