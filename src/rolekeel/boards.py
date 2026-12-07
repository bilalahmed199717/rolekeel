"""Optional vacancy sources. Read-only, no key, no login.

Greenhouse and Lever publish each company's openings as open JSON; "file" reads a list you already have. To add a
source, write a function that returns vacancy dicts (see docs/CONFIGURATION.md) and register it in KINDS.
Only add sources whose terms allow this use.
"""
import hashlib
import html
import json
import re
import tomllib
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from .schema import WorkspaceError

def plain_text(raw):
    text = html.unescape(str(raw or ""))
    text = re.sub(r"(?i)<\s*(br|/p|/li|/h\d|/div)[^>]*>", "\n", text)
    text = html.unescape(re.sub(r"<[^>]+>", " ", text))
    return re.sub(r"[ \t\xa0]+", " ", re.sub(r"\n\s*\n+", "\n", text)).strip()


_PERIODS = {"per-year-salary": "year", "per-month-salary": "month", "per-hour-wage": "hour"}


def _lever_facts(item):
    """Lever states the workplace type and sometimes a salary range; nothing else is guessed."""
    facts = {}
    place = str(item.get("workplaceType") or "").lower().replace("-", "")
    if place in ("remote", "hybrid", "onsite"):
        facts["arrangement"] = place
    pay = item.get("salaryRange") or {}
    if pay.get("currency") and pay.get("interval") in _PERIODS:
        facts["salary"] = {"min": pay.get("min"), "max": pay.get("max"), "currency": pay["currency"],
                           "period": _PERIODS[pay["interval"]]}
    return facts


def parse(kind, board, payload):
    jobs = []
    for item in (payload.get("jobs", []) if kind == "greenhouse" else payload):
        if kind == "greenhouse":
            job = {"title": item.get("title"), "location": (item.get("location") or {}).get("name", ""),
                   "url": item.get("absolute_url"), "description": plain_text(item.get("content")),
                   "company": item.get("company_name") or board}
            word = re.search(r"\b(remote|hybrid)\b", job["location"], re.I)
            if word:
                job["arrangement"] = word.group(1).lower()
        else:
            lists = "\n".join(f"{x.get('text', '')}\n{plain_text(x.get('content'))}" for x in item.get("lists", []))
            job = {"title": item.get("text"), "location": (item.get("categories") or {}).get("location", ""),
                   "url": item.get("hostedUrl"), "company": board, "country": item.get("country") or "",
                   "description": "\n".join(filter(None, [item.get("descriptionPlain"), lists,
                                                         item.get("additionalPlain")])), **_lever_facts(item)}
        job["requisition_id"] = str(item.get("id", ""))
        if job["title"] and job["description"]:
            jobs.append(job)
    return jobs


def _board(kind, url, board, timeout):
    if not re.fullmatch(r"[A-Za-z0-9_.-]{1,80}", board or ""):
        raise WorkspaceError("That does not look like a board name.")
    try:
        with urllib.request.urlopen(url.format(urllib.parse.quote(board)), timeout=timeout) as response:
            return parse(kind, board, json.loads(response.read().decode("utf-8")))
    except urllib.error.HTTPError as error:
        raise WorkspaceError(f"The job board answered {error.code}.")
    except (urllib.error.URLError, TimeoutError, ValueError) as error:
        raise WorkspaceError(f"Could not read the job board: {getattr(error, 'reason', error)}")


def greenhouse(board, timeout=30):
    return _board("greenhouse", "https://boards-api.greenhouse.io/v1/boards/{}/jobs?content=true", board, timeout)


def lever(board, timeout=30):
    return _board("lever", "https://api.lever.co/v0/postings/{}?mode=json", board, timeout)


def from_file(path, timeout=None):
    """A JSON list of vacancies from anywhere: your own export, a spreadsheet conversion, another tool."""
    try:
        data = json.loads(Path(path).expanduser().read_text(encoding="utf-8-sig"))
    except FileNotFoundError:
        raise WorkspaceError(f"Source file not found: {Path(path).name}")
    except (OSError, ValueError) as error:
        raise WorkspaceError(f"{Path(path).name} is not a readable JSON file: {error}")
    if not (isinstance(data, list) and all(isinstance(item, dict) for item in data)):
        raise WorkspaceError(f"{Path(path).name} must hold a JSON list of vacancies.")
    return [item for item in data if item.get("company") and item.get("title") and item.get("description")]


KINDS = {"greenhouse": greenhouse, "lever": lever, "file": from_file}


def fetch(kind, board, timeout=30):
    if kind not in KINDS:
        raise WorkspaceError(f"Source kind must be one of: {', '.join(sorted(KINDS))}.")
    return KINDS[kind](board, timeout=timeout)


def configured(path):
    """The sources listed in the workspace's sources.toml."""
    try:
        data = tomllib.loads(Path(path).read_text(encoding="utf-8-sig"))
    except FileNotFoundError:
        raise WorkspaceError("No sources.toml in your workspace. See docs/CONFIGURATION.md, or run: "
                             "rolekeel fetch <kind> <board>")
    except (tomllib.TOMLDecodeError, UnicodeDecodeError) as error:
        raise WorkspaceError(f"sources.toml is not valid TOML: {error}")
    sources = data.get("source", [])
    if set(data) - {"source"} or not (isinstance(sources, list) and sources):
        raise WorkspaceError("sources.toml holds one or more [[source]] sections.")
    for source in sources:
        extra = set(source) - {"kind", "board", "match", "limit"}
        if extra or source.get("kind") not in KINDS or not source.get("board"):
            raise WorkspaceError("Each [[source]] needs kind (" + ", ".join(sorted(KINDS)) + ") and board; "
                                 "match and limit are optional.")
    return sources


def slug(job):
    """A vacancy id made of a-z, 0-9 and '-'. Names in other writing systems get a stable short code instead."""
    words = re.findall(r"[a-z0-9]+", f"{job['company']} {job['title']}".lower())
    name = "-".join(words)[:50].strip("-")
    tail = re.sub(r"[^a-z0-9]", "", str(job.get("requisition_id", "")).lower())[-8:]
    if not name or (not tail and not f"{job['company']}{job['title']}".isascii()):
        key = "|".join(str(job.get(k, "")) for k in ("company", "title", "location", "url"))
        name = "-".join(filter(None, [name or "job", hashlib.sha256(key.encode()).hexdigest()[:8]]))
    return name + (f"-{tail}" if tail else "")
