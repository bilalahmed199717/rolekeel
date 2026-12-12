"""Find an employer's own public job list by name, when the person asks. Nothing here runs by itself.

For an employer name the person types (or picks from their own history), a few slug variants are tried against the
public list of Greenhouse, Lever (and its EU host), Ashby and Personio, using the readers Rolekeel already has
(boards.fetch, with its robots.txt rule for Personio). Requests are made one after the other, at least PAUSE seconds
apart, at most `budget` in one run, and a provider that answers 429 or 403 is left alone for the rest of the run.
Nothing is added to the sources unless the person says so; no list of boards is shipped and none is suggested.

Not finding a board says nothing about the employer: its list may be under another name or on another system.
"""
import re
import time
import tomllib
import unicodedata
import urllib.parse
from datetime import date
from pathlib import Path

from . import boards, discovery, employers, forms, sandbox, storage
from .duplicates import canonical_company, employer_match
from .schema import WorkspaceError

PROVIDERS = boards.COMPLETE  # greenhouse, lever, lever-eu, ashby, personio
PAUSE = 1.0  # seconds between two requests, of any provider (the readers add their own wait per host)
DEFAULT_BUDGET = 40
MOST_BUDGET = 200
MOST_NAMES = 25
_GENERIC = frozenset(("group", "global", "digital", "german", "germany", "deutsche", "deutschland", "international",
                      "technologies", "technology", "solutions", "systems", "services", "holding", "software",
                      "consulting", "the", "new", "first", "north", "south", "east", "west", "united", "online"))
_LONG_ENOUGH = 4


class _OutOfBudget(Exception):
    pass


class _Refused(Exception):
    def __init__(self, provider, code):
        super().__init__(f"{provider} answered {code}")
        self.provider, self.code = provider, code


# ------------------------------------------------------------------------------------------------------------- names
def _ascii(text):
    text = str(text).lower().translate({228: "ae", 246: "oe", 252: "ue", 223: "ss"})
    text = unicodedata.normalize("NFKD", text)
    return "".join(c for c in text if not unicodedata.category(c).startswith("M"))


def variants(name):
    """An employer name -> at most 3 board names to try: joined, hyphenated, and the first word when it is distinctive.

    Legal forms (GmbH, AG, SE, Ltd, Inc, LLC, B.V., S.A. and so on) and punctuation are dropped, accents are folded;
    nothing shorter than 3 characters is tried."""
    words = [re.sub(r"[^a-z0-9]", "", _ascii(w)) for w in canonical_company(str(name or "")[:200]).split()]
    words = [w for w in words if w]
    if not words:
        return []
    found = ["".join(words)]
    if len(words) > 1:
        found.append("-".join(words))
        if len(words[0]) >= _LONG_ENOUGH and words[0] not in _GENERIC:
            found.append(words[0])
    return [s for s in dict.fromkeys(found) if 3 <= len(s) <= 60][:3]


def names_from(text, most=MOST_NAMES):
    """Lines of text (or a list) -> distinct, trimmed employer names, at most `most`."""
    lines = text if isinstance(text, (list, tuple)) else str(text or "").splitlines()
    found = {}
    for line in lines:
        name = re.sub(r"[\x00-\x1f\x7f]", " ", str(line)).strip()[:100]
        if name:
            found.setdefault(canonical_company(name) or name.lower(), name)
    if len(found) > most:
        raise WorkspaceError(f"Give at most {most} employer names at a time.")
    return list(found.values())


# --------------------------------------------------------------------------------------------------------- the probe
class _Careful:
    """The `get` the readers use: counts, spaces and stops requests. Never parallel."""

    def __init__(self, get, budget, pause, clock, sleep):
        self.get, self.budget, self.pause, self.clock, self.sleep = get, budget, pause, clock, sleep
        self.used, self.last, self.provider = 0, None, ""
        self.refused = {}

    def __call__(self, url, timeout=30):
        if self.provider in self.refused:
            raise _Refused(self.provider, self.refused[self.provider])
        if self.used >= self.budget:
            raise _OutOfBudget()
        if self.last is not None:
            wait = self.pause - (self.clock() - self.last)
            if wait > 0:
                self.sleep(wait)
        self.used += 1
        try:
            return self.get(url, timeout)
        except boards.SourceError as error:
            code = re.search(r"answered (\d{3})", str(error))
            if code and code.group(1) in ("403", "429"):
                self.refused[self.provider] = int(code.group(1))
                raise _Refused(self.provider, int(code.group(1)))
            raise
        finally:
            self.last = self.clock()


def _matching(jobs, lanes):
    """How many of `jobs` belong to one of the person's lanes or titles; None when no titles are known."""
    if not any(lane.get("titles") for lane in lanes):
        return None, [str(j.get("title") or "") for j in jobs]
    hits = [str(j.get("title") or "") for j in jobs if discovery.lane_of(str(j.get("title") or ""), {}, lanes) is not None]
    rest = [str(j.get("title") or "") for j in jobs if str(j.get("title") or "") not in hits]
    return len(hits), hits + rest


def _answer(provider, slug, jobs, lanes):
    count = max(len(jobs), len(boards.listed_ids(jobs)))
    matching, titles = _matching(jobs, lanes)
    company = next((str(j["company"]) for j in jobs if j.get("company")), "")
    sample = [re.sub(r"[\x00-\x1f\x7f]", " ", t).strip()[:120] for t in titles if t.strip()][:3]
    return {"provider": provider, "board": slug, "company": company, "open": count, "matching": matching,
            "titles": sample}


def find(names, get=None, providers=None, budget=None, pause=None, lanes=(), timeout=30, clock=None, sleep=None):
    """Probe the public lists, one request at a time. -> {"employers": [{"name", "slugs", "found": [{provider, board,
    company, open, matching, titles}], "tried": [{provider, board, result, detail}], "unchecked"}], "requests",
    "budget", "pause", "stopped", "refused": {provider: code}}.

    `get(url, timeout)` is the network function (boards.download by default; tests pass their own). `pause` is the
    seconds between requests (PAUSE). `stopped` is "" or why the run ended early ("budget", "refused", "no connection")."""
    providers = [p for p in (providers or PROVIDERS) if p in PROVIDERS]
    budget = DEFAULT_BUDGET if budget is None else budget
    if not isinstance(budget, int) or isinstance(budget, bool) or not 1 <= budget <= MOST_BUDGET:
        raise WorkspaceError(f"The budget is a whole number of requests from 1 to {MOST_BUDGET}.")
    pause = PAUSE if pause is None else pause
    careful = _Careful(get or boards.download, budget, pause, clock or time.monotonic, sleep or time.sleep)
    result = {"employers": [], "requests": 0, "budget": budget, "pause": pause, "stopped": "", "refused": {}}
    broken = 0  # connection failures in a row
    for name in names:
        entry = {"name": name, "slugs": variants(name), "found": [], "tried": [], "unchecked": False}
        result["employers"].append(entry)
        if not entry["slugs"]:
            entry["tried"].append({"provider": "", "board": "", "result": "skipped",
                                   "detail": "no usable board name can be made from this"})
            continue
        if result["stopped"]:
            entry["unchecked"] = True
            continue
        for slug in entry["slugs"]:
            for provider in providers:
                if result["stopped"]:
                    break
                if provider in careful.refused or any(f["provider"] == provider for f in entry["found"]):
                    continue
                careful.provider = provider
                row = {"provider": provider, "board": slug, "result": "", "detail": ""}
                try:
                    jobs = boards.fetch(provider, slug, timeout, get=careful)
                except _OutOfBudget:
                    result["stopped"] = "budget"
                    continue
                except _Refused as error:
                    row.update(result="refused", detail=f"{provider} answered {error.code}: asked no more of it")
                    entry["tried"].append(row)
                    if all(p in careful.refused for p in providers):
                        result["stopped"] = "refused"
                    continue
                except boards.SourceError as error:
                    row.update(_failure(error))
                    broken = broken + 1 if row["result"] == "error" and "internet" in row["detail"] else 0
                    if broken >= 2:
                        result["stopped"] = "no connection"
                else:
                    broken = 0
                    row.update(result="found", detail="")
                    entry["found"].append(_answer(provider, slug, jobs, lanes))
                entry["tried"].append(row)
            if result["stopped"]:
                break
        if result["stopped"] and not entry["found"] and not entry["tried"]:
            entry["unchecked"] = True
    result["requests"], result["refused"] = careful.used, dict(careful.refused)
    return result


def _failure(error):
    text = str(error)
    if error.kind == "gone":
        return {"result": "not-found", "detail": "no list under this name"}
    if "robots.txt" in text:
        return {"result": "not-read", "detail": "the site's robots.txt does not allow automated reading"}
    if "expected data" in text:
        return {"result": "not-read", "detail": "the answer was not a job list"}
    return {"result": "error", "detail": text}


def stopped_text(result):
    """The sentence that says why a run ended early, or ""."""
    why = result.get("stopped")
    if why == "budget":
        return (f"Stopped after {result['requests']} requests, the budget for this run. Employers not reached are "
                "marked; run it again for them, or raise the budget.")
    if why == "refused":
        return "Stopped: every provider asked answered 429 or 403, so nothing more was requested."
    if why == "no connection":
        return "Stopped: no connection to the providers. Check your internet connection and try again."
    return ""


def refused_text(result):
    return [f"{p} answered {code}: Rolekeel asked it nothing more in this run."
            for p, code in sorted(result.get("refused", {}).items())]


def asks_text(budget, pause=PAUSE):
    seconds = "one second" if pause == 1 else f"{pause:g} seconds"
    return f"Rolekeel asks at most {budget} times, {seconds} apart, only when you press the button."


def notice():
    """What the providers' pages say, in the words used when a careers page is added (docs/SOURCES.md, tier C)."""
    return employers.careers_notice("greenhouse")


# ------------------------------------------------------------------------------------------- writing to sources.toml
_KIND_WORDS = {"kind", "ats", "provider", "type", "source", "system"}
_BOARD_WORDS = {"board", "slug", "token", "board_token", "boardtoken", "name", "id", "company", "identifier"}
_NOT_READ = {"workable": "no list is read this way for workable (add it by hand under Sources)",
             "recruitee": "recruitee is not added this way"}


def clean_entry(kind, board):
    """-> (kind, board, "") when it can be a [[source]], else (kind, board, the reason in words)."""
    kind, board = str(kind or "").strip().lower(), str(board or "").strip().strip("\"'")
    if kind not in PROVIDERS:
        if kind in boards.KINDS or kind in boards.RETIRED:
            return kind, board, f"{kind} is not one of the kinds added this way ({', '.join(PROVIDERS)})"
        return kind, board, f"'{kind}' is not a kind Rolekeel reads (allowed: {', '.join(PROVIDERS)})"
    if kind == "personio":
        board = board.lower()
        if not re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,78}[a-z0-9])?", board):
            return kind, board, "a Personio name is letters, digits and hyphens only"
    elif not re.fullmatch(r"[A-Za-z0-9_.-]{1,80}", board) or set(board) <= {"."}:
        return kind, board, "that does not look like a board name"
    return kind, board, ""


def parse_list(text):
    """A plain list -> ([(kind, board)], [(line number, text, reason)]). Tolerant of the usual ways to write one:
    `greenhouse acme`, `greenhouse:acme`, `kind,board` CSV, an address of a careers page, or a simple YAML list with
    `ats:`/`kind:` and `board:`/`slug:`/`token:` keys. Nothing is requested."""
    found, bad = [], []
    items, current = [], {}

    def flush():
        nonlocal current
        if current:
            items.append(current)
        current = {}

    for number, raw in enumerate(str(text or "").splitlines(), 1):
        line = re.sub(r"(?:^|\s)#.*$", "", raw.lstrip("﻿")).strip()
        if not line or line in ("---", "..."):
            if not line:
                flush()
            continue
        dash = line.startswith("-") and not line.startswith("--")
        body = line[1:].strip() if dash else line
        if dash:
            flush()
        pair = re.fullmatch(r"([A-Za-z_]+)\s*:\s*(.*)", body)
        if pair and pair.group(1).lower() in _KIND_WORDS | _BOARD_WORDS and "://" not in body:
            key, value = pair.group(1).lower(), pair.group(2).strip().strip("\"'")
            slot = "kind" if key in _KIND_WORDS else "board"
            if slot in current:
                flush()
            current[slot] = value
            current.setdefault("line", (number, raw.strip()))
            continue
        flush()
        if not body:
            continue
        if "://" in body or re.search(r"\.(?:greenhouse\.io|lever\.co|ashbyhq\.com|personio\.(?:de|com))\b", body):
            try:
                got = forms.detect_source(body.strip("\"', "))
                current = {"kind": got["kind"], "board": got["board"], "line": (number, raw.strip())}
            except (WorkspaceError, ValueError) as error:
                bad.append((number, raw.strip(), str(error)))
            flush()
            continue
        parts = [p.strip().strip("\"'") for p in re.split(r"\s*[,;:\t]\s*|\s+", body, maxsplit=1) if p.strip()]
        if len(parts) == 2 and parts[0].lower() in _KIND_WORDS and parts[1].lower() in _BOARD_WORDS | {"company"}:
            continue  # a CSV header
        if len(parts) != 2:
            bad.append((number, raw.strip(), "expected a kind and a board name, for example: greenhouse acme-corp"))
            continue
        items.append({"kind": parts[0], "board": parts[1], "line": (number, raw.strip())})
    flush()
    for item in items:
        number, original = item["line"]
        if not item.get("kind") or not item.get("board"):
            bad.append((number, original, "needs both a kind and a board name"))
            continue
        kind, board, why = clean_entry(item["kind"], item["board"])
        if why:
            bad.append((number, original, why))
        else:
            found.append((kind, board))
    return found, bad


def _comment(text):
    return re.sub(r"[^\w .,&()'/+-]", " ", str(text), flags=re.UNICODE).strip()[:80]


def block(kind, board, note=""):
    """The exact text that is added for one source."""
    lines = [f"# {_comment(note)}"] if _comment(note) else []
    return "\n".join([*lines, "[[source]]", f'kind = "{kind}"', f'board = "{board}"', ""])


def existing(ws):
    """-> {(kind, board lower)} of the sources already configured (empty when there is no readable file)."""
    path = ws.root / "sources.toml"
    try:
        data = tomllib.loads(storage.read_user_text(path)) if path.is_file() else {}
    except (tomllib.TOMLDecodeError, ValueError, OSError):
        raise WorkspaceError("sources.toml cannot be read as it is, so nothing was added. Correct it under Sources first.")
    return {(str(s.get("kind")), str(s.get("board", "")).lower()) for s in data.get("source", []) if isinstance(s, dict)}


def append_sources(ws, entries):
    """Add [[source]] blocks to sources.toml, keeping what is there. `entries`: [(kind, board)] or [(kind, board, note)].
    -> {"added": [(kind, board)], "skipped": [(kind, board, reason)], "invalid": [(kind, board, reason)], "text"}."""
    path = ws.root / "sources.toml"
    have = existing(ws)
    result = {"added": [], "skipped": [], "invalid": [], "text": ""}
    blocks = []
    for entry in entries:
        kind, board, note = (tuple(entry) + ("",))[:3]
        kind, board, why = clean_entry(kind, board)
        if why:
            result["invalid"].append((kind, board, why))
        elif (kind, board.lower()) in have:
            result["skipped"].append((kind, board, "already one of your sources"))
        else:
            have.add((kind, board.lower()))
            result["added"].append((kind, board))
            blocks.append(block(kind, board, note))
    if not blocks:
        return result
    old = storage.read_user_text(path) if path.is_file() else ""
    gap = "" if not old.strip() else ("\n" if old.endswith("\n") else "\n\n")
    text = old + gap + ("\n" if old.strip() else "") + "\n".join(blocks)
    with sandbox.temporary() as folder:
        storage.write_text(Path(folder) / "sources.toml", text)
        discovery.configuration(type(ws)(folder))  # the same check that reads it
    forms.replace_file(path, text)
    result["text"] = "\n".join(blocks)
    return result


# --------------------------------------------------------------------------------------------- with a workspace open
def _lanes(ws):
    try:
        lanes = discovery.configuration(ws)[1]
    except WorkspaceError:
        return []
    own = discovery.targeting(ws).get("titles", [])
    return [*lanes, *([{"name": "your titles", "titles": own}] if own else [])]


def history_employers(ws):
    """Employer names of the applications already in the tracker, without those that have a source (or that you
    excluded). -> (names, [names left out because they already have a source])."""
    from . import tracker

    try:
        configured = discovery.configuration(ws)[0]
    except WorkspaceError:
        configured = []
    try:
        excluded = ws.profile().get("exclude", {}).get("employers", [])
    except (WorkspaceError, OSError, ValueError, AttributeError):
        excluded = []
    known = [name for s in configured for name in (s.get("company"), s.get("board")) if name]
    names, skipped, seen = [], [], set()
    for record in tracker.records(ws) or []:
        company = str(record.get("company") or "").strip()
        key = canonical_company(company)
        if not key or key in seen:
            continue
        seen.add(key)
        if any(employer_match(k, company) or employer_match(re.sub(r"[-_.]+", " ", k), company) for k in known):
            skipped.append(company)
        elif not any(employer_match(x, company) for x in excluded):
            names.append(company)
    return names, skipped


def run(ws, names, budget=None, get=None, providers=None, pause=None, clock=None, sleep=None):
    """`find`, with the person's lanes and titles, and with what each find would add to sources.toml."""
    names = names_from(names)
    if not names:
        raise WorkspaceError("Give at least one employer name.")
    try:
        have = existing(ws)
    except WorkspaceError:  # a damaged sources.toml is reported when something is to be added
        have = set()
    result = find(names, get=get, providers=providers, budget=budget, pause=pause, lanes=_lanes(ws), clock=clock,
                  sleep=sleep)
    today = date.today().isoformat()
    for entry in result["employers"]:
        for item in entry["found"]:
            item["already"] = (item["provider"], item["board"].lower()) in have
            item["block"] = block(item["provider"], item["board"], f"{entry['name']}, found by name {today}")
    result["notice"] = notice()
    result["asks"] = asks_text(result["budget"], result["pause"])
    result["stopped_text"] = stopped_text(result)
    result["refused_text"] = refused_text(result)
    return result


def addable(result):
    """The finds worth a source: a board that has open jobs and is not one of the sources yet.
    -> [(kind, board, note)] in order, one per board."""
    today = date.today().isoformat()
    found, seen = [], set()
    for entry in result["employers"]:
        for item in entry["found"]:
            key = (item["provider"], item["board"].lower())
            if item["open"] and not item.get("already") and key not in seen:
                seen.add(key)
                found.append((item["provider"], item["board"], f"{entry['name']}, found by name {today}"))
    return found
