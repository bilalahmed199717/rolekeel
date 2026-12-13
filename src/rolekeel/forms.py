"""What the window's forms read and save, so that no file has to be edited by hand.

Each save builds the file's text, checks it with the same code that reads it, keeps the previous version beside it as
.bak and only then writes.
"""
import base64
import binascii
import pathlib
import re
import shutil
import tomllib
import urllib.parse

from . import access, boards, discovery, facts, places, sandbox, storage
from .schema import WorkspaceError, check_vacancy


def toml_value(value):
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (int, float)):
        return repr(value)
    if isinstance(value, list):
        return "[" + ", ".join(toml_value(v) for v in value) + "]"
    if isinstance(value, dict):  # a table inside a table, such as [background] experience
        return "{" + ", ".join(f"{toml_key(k)} = {toml_value(v)}" for k, v in value.items()) + "}"
    text = str(value).replace("\\", "\\\\").replace('"', '\\"')
    text = re.sub("[\x00-\x1f\x7f]", lambda m: f"\\u{ord(m.group(0)):04x}", text)
    return f'"{text}"'


def toml_key(name):
    return name if re.fullmatch(r"[A-Za-z0-9_-]+", name) else toml_value(name)


def table_list(name, items):
    lines = []
    for item in items:
        lines += [f"[[{name}]]", *(f"{toml_key(k)} = {toml_value(v)}" for k, v in item.items()), ""]
    return "\n".join(lines)


def replace_file(path, text):
    """Write, keeping the previous version as .bak."""
    if path.is_file():
        shutil.copyfile(path, path.with_name(path.name + ".bak"))
    storage.write_text(path, text)


def _clean(item, texts=(), lists=(), numbers=(), flags=()):
    """Only known fields, trimmed, empty ones left out."""
    if not isinstance(item, dict):
        raise WorkspaceError("Expected a list of entries.")
    result = {}
    for key in texts:
        value = item.get(key)
        if value is not None and not isinstance(value, (str, int)):
            raise WorkspaceError(f"'{key}' must be text.")
        if str(value or "").strip():
            result[key] = str(value).strip()[:2000]
    for key in lists:
        value = item.get(key) or []
        if not (isinstance(value, list) and all(isinstance(v, str) for v in value)):
            raise WorkspaceError(f"'{key}' must be a list of texts.")
        value = [v.strip()[:500] for v in value if v.strip()]
        if value:
            result[key] = value
    for key in numbers:
        if str(item.get(key) or "").strip():
            try:
                result[key] = int(str(item[key]).strip())
            except ValueError:
                raise WorkspaceError(f"'{key}' must be a whole number.")
    for key in flags:
        if item.get(key):
            result[key] = True
    return result


def _entries(values):
    if not isinstance(values, list) or len(values) > 500:
        raise WorkspaceError("Expected a list of entries.")
    return values


# ------------------------------------------------------------------------------------------------------------- sources
SOURCE_KINDS = (
    ("greenhouse", "Greenhouse careers page"), ("lever", "Lever careers page"), ("lever-eu", "Lever careers page (EU)"),
    ("ashby", "Ashby careers page"), ("personio", "Personio careers page"), ("recruitee", "Recruitee careers page (until February 2027)"),
    ("workable", "Workable careers page"), ("arbeitnow", "Arbeitnow job board (Germany)"),
    ("remotive", "Remotive remote jobs"), ("remoteok", "Remote OK remote jobs"), ("weworkremotely", "We Work Remotely remote jobs"), ("us-seasonal", "US seasonal jobs (Department of Labor)"), ("jobicy", "Jobicy remote jobs"), ("himalayas", "Himalayas remote jobs"),
    ("jobtech", "Platsbanken (Swedish Public Employment Service)"),
    ("teaching-vacancies", "Teaching Vacancies (school jobs in England)"),
    ("rss", "RSS or Atom feed"), ("file", "A file on this computer"),
)
_HOSTS = (
    (r"(?:boards|job-boards)(?:\.eu)?\.greenhouse\.io", "greenhouse"), (r"jobs\.lever\.co", "lever"),
    (r"jobs\.eu\.lever\.co", "lever-eu"), (r"jobs\.ashbyhq\.com", "ashby"), (r"apply\.workable\.com", "workable"),
)


def detect_source(address):
    """A careers page address you pasted -> {"kind", "board"}. Nothing is requested from the network."""
    text = str(address or "").strip()
    if "://" not in text:
        text = "https://" + text
    parts = urllib.parse.urlsplit(text)
    host = (parts.hostname or "").lower()
    first = next((p for p in parts.path.split("/") if p), "")
    query = urllib.parse.parse_qs(parts.query)
    # the same boards as written in an embedded widget or an API address
    segments = [p for p in parts.path.split("/") if p]
    named, kind = "", ""
    if host == "apply.workable.com" and first in ("j", "api"):
        raise WorkspaceError("This link to a single posting does not name the employer. Open the employer's list of "
                             "jobs (apply.workable.com/their-name) and paste that address.")
    own = re.fullmatch(r"([a-z0-9-]+)\.workable\.com", host)
    if own and own.group(1) not in ("www", "apply", "jobs", "help", "resources"):
        return {"kind": "workable", "board": own.group(1)}
    if re.fullmatch(r"(?:boards|job-boards)(?:\.eu)?\.greenhouse\.io", host) and first == "embed":
        named, kind = " ".join(query.get("for", [])), "greenhouse"
    elif host == "boards-api.greenhouse.io" and segments[:2] == ["v1", "boards"]:
        named, kind = "".join(segments[2:3]), "greenhouse"
    elif host in ("api.lever.co", "api.eu.lever.co") and segments[:2] == ["v0", "postings"]:
        named, kind = "".join(segments[2:3]), "lever-eu" if ".eu." in host else "lever"
    elif host == "api.ashbyhq.com" and segments[:2] == ["posting-api", "job-board"]:
        named, kind = "".join(segments[2:3]), "ashby"
    if re.fullmatch(r"[A-Za-z0-9_.-]{1,80}", named):
        return {"kind": kind, "board": named}
    for pattern, kind in _HOSTS:
        if re.fullmatch(pattern, host) and first and first != "embed":
            return {"kind": kind, "board": first}
    match = re.fullmatch(r"([a-z0-9-]+)\.jobs\.personio\.(?:de|com)", host)
    if match:
        return {"kind": "personio", "board": match.group(1)}
    match = re.fullmatch(r"([a-z0-9-]+)\.recruitee\.com", host)
    if match and match.group(1) != "www":
        if boards.retired("recruitee"):
            raise WorkspaceError(boards.retired("recruitee").replace(", then remove this source", ""))
        return {"kind": "recruitee", "board": match.group(1)}
    if re.fullmatch(r"[a-z0-9-]+\.teamtailor\.com", host):
        return {"kind": "rss", "board": f"https://{host}/jobs.rss"}
    if re.search(r"(\.rss|\.xml|\.atom|/feed|/rss)/?$", parts.path, re.I) and parts.scheme == "https":
        if access.source_of(text)["restricted"]:  # a feed address of a site that forbids automated reading
            raise WorkspaceError(access.refusal(text))
        return {"kind": "rss", "board": text}
    if host in ("remotive.com", "www.remotive.com"):
        return {"kind": "remotive", "board": "all"}
    if host in ("remoteok.com", "www.remoteok.com", "remoteok.io"):
        return {"kind": "remoteok", "board": "all"}
    if host.endswith("arbeitnow.com"):
        return {"kind": "arbeitnow", "board": "germany"}
    words = " ".join(query.get("q", [])).strip()
    if host in ("himalayas.app", "www.himalayas.app") and 0 < len(words) <= 80:
        return {"kind": "himalayas", "board": words}
    if host in ("arbetsformedlingen.se", "www.arbetsformedlingen.se") and "platsbanken" in parts.path and (
            0 < len(words) <= 80):
        return {"kind": "jobtech", "board": words}
    if host == "teaching-vacancies.service.gov.uk":
        return {"kind": "teaching-vacancies", "board": "england"}
    keyword = " ".join(query.get("keyword", [])).strip()
    if host in ("jobs.nhs.uk", "www.jobs.nhs.uk", "beta.jobs.nhs.uk") and 0 < len(keyword) <= 80:
        raise WorkspaceError(boards.RETIRED["nhs-jobs"].replace(", then remove this source", ""))
    if host == "seasonaljobs.dol.gov":
        return {"kind": "us-seasonal", "board": "all"}
    if host in ("weworkremotely.com", "www.weworkremotely.com"):
        return {"kind": "weworkremotely", "board": "all"}
    if re.fullmatch(r"(?:[a-z0-9-]+\.)?smartrecruiters\.com", host):
        raise WorkspaceError("SmartRecruiters pages cannot be read automatically: its documentation does not say that "
                             "outside programs may read a company's postings. Open the postings you like and use "
                             "Import a posting.")
    if re.search(r"myworkdayjobs|icims|taleo|bamboohr|jazz\.co|breezy\.hr|join\.com|rippling|successfactors|pinpointhq|"
                 r"jobvite|dayforce", host):
        raise WorkspaceError("Rolekeel cannot read this hiring system automatically. Open the postings you like and "
                             "use Import a posting.")
    raise WorkspaceError("This address is not a careers page Rolekeel can read. Supported: Greenhouse, Lever, Ashby, "
                         "Personio, Recruitee, Workable, Teamtailor, Remotive, Remote OK, a Himalayas or Platsbanken "
                         "search, Teaching Vacancies, or an RSS feed. For an employer's own website Rolekeel can look "
                         "once at that page for the system behind it. Single postings can be imported.")


def _uk_user(ws, configured):
    """The UK health service note is for someone who searches in the UK, lives there or still has the retired source."""
    if any(isinstance(s, dict) and s.get("kind") == "nhs-jobs" for s in configured):
        return True
    try:
        profile = ws.profile()
        return "GB" in places.searched(profile) or places.code(profile.get("location", {}).get("country")) == "GB"
    except (WorkspaceError, OSError, ValueError, AttributeError, TypeError):
        return False


def sources(ws):
    from . import boardfinder  # imports this module

    path = ws.root / "sources.toml"
    data, problem = {}, ""
    if path.is_file():
        try:
            data = tomllib.loads(storage.read_user_text(path))
        except tomllib.TOMLDecodeError as error:
            problem = f"sources.toml is not valid: {error}"
    health = {key: {k: v for k, v in value.items() if k != "signature"}
              for key, value in discovery.load(ws)["sources"].items()}
    return {"sources": data.get("source", []), "lanes": data.get("lane", []), "target": data.get("target", {}),
            "health": health, "problem": problem, "uk": _uk_user(ws, data.get("source", [])),
            "budget": data.get("budget", {}), "budget_defaults": discovery.BUDGET,
            "finder": {"asks": boardfinder.asks_text(boardfinder.DEFAULT_BUDGET), "notice": boardfinder.notice()},
            "terms": boards.TERMS, "notices": {k: boards.notice(k) for k in boards.KINDS if boards.notice(k)},
            "kinds": [{"kind": k, "label": label} for k, label in SOURCE_KINDS
                      if k in boards.KINDS and not boards.retired(k)]
            + [{"kind": k, "label": "No longer read: " + k} for k in
               dict.fromkeys(str(s.get("kind")) for s in data.get("source", []) if isinstance(s, dict)) if boards.retired(k)]}


def newly_enabled(ws, sources):
    """Kinds with terms to accept (boards.TERMS) that `sources` would switch on: not in sources.toml yet."""
    try:
        data = tomllib.loads(storage.read_user_text(ws.root / "sources.toml"))
        saved = {str(s.get("kind")) for s in data.get("source", []) if isinstance(s, dict)}
    except (OSError, ValueError, WorkspaceError, AttributeError, TypeError):
        saved = set()
    return sorted({str(s.get("kind")) for s in sources if isinstance(s, dict)} & set(boards.TERMS) - saved)


def require_terms(ws, sources, accepted):
    """Refuse to switch on a source whose terms you have not confirmed. Saved sources are never asked again."""
    accepted = accepted if isinstance(accepted, list) else []
    for kind in newly_enabled(ws, sources):
        if kind not in accepted:
            raise WorkspaceError(f"{boards.TERMS[kind]['name']} is off until you confirm its terms. "
                                 + boards.terms_text(kind))


def save_sources(ws, values):
    found = [_clean(s, texts=("kind", "board", "match", "lane", "company"), numbers=("limit",), flags=("anywhere",))
             for s in _entries(values.get("sources", []))]
    lanes = [_clean(lane, texts=("name",), lists=("titles", "exclude_titles"))
             for lane in _entries(values.get("lanes", []))]
    path = ws.root / "sources.toml"
    require_terms(ws, found, values.get("accept_terms"))
    if "budget" in values:
        budget = discovery._check_budget(_clean(values["budget"] or {}, numbers=discovery.budget_keys()))
        # reading speed settings are written in the file, not in this form: saving the form keeps them
        budget = {**{k: v for k, v in discovery.saved_budget(ws).items() if k not in discovery.BUDGET and k not in budget},
                  **budget}
    else:
        budget = discovery.saved_budget(ws)
    if "target" in values:
        target = _clean(values["target"] or {}, lists=discovery.TARGET_LISTS, numbers=("radius_km",),
                        flags=discovery.TARGET_FLAGS)
    else:  # a form that does not show targeting must not delete it
        target = discovery.targeting(ws)
    if not found:
        if lanes:
            raise WorkspaceError("Add at least one job source, or remove the search directions too.")
        if not target:
            if path.is_file():
                path.replace(path.with_name(path.name + ".bak"))
            return {}
    text = table_list("lane", lanes) + ("\n" if lanes else "") + table_list("source", found)
    if target:
        text = "\n".join(["[target]", *(f"{k} = {toml_value(v)}" for k, v in target.items()), "", text])
    if budget:
        text = "\n".join(["[budget]", *(f"{k} = {toml_value(v)}" for k, v in budget.items()), "", text])
    with sandbox.temporary() as folder:
        storage.write_text(pathlib.Path(folder) / "sources.toml", text)
        discovery.configuration(type(ws)(folder))
    replace_file(path, text)
    return {}


# --------------------------------------------------------------------------------------------------------------- facts
def fact_list(ws):
    problem, items = "", []
    try:
        items = facts.load(ws)
    except WorkspaceError as error:
        problem = str(error)
    evidence = ws.root / "evidence"
    files = sorted(f"evidence/{p.name}" for p in evidence.iterdir() if p.is_file()) if evidence.is_dir() else []
    return {"facts": items, "problem": problem, "exists": ws.facts_path.is_file(), "kinds": list(facts.KINDS),
            "statuses": list(facts.STATUSES), "evidence_files": files}


def add_evidence(ws, name, content_base64):
    """Keep a certificate or reference beside your facts, so a fact can be marked verified."""
    name = pathlib.PurePath(str(name or "").replace("\\", "/")).name
    if not re.fullmatch(r"[\w][\w .()&+,-]{0,150}\.(?:pdf|docx|txt|md|png|jpe?g)", name, re.I):
        raise WorkspaceError("Add a PDF, Word, text or picture file with an ordinary name.")
    try:
        data = base64.b64decode(str(content_base64 or ""), validate=True)
    except (binascii.Error, ValueError):
        raise WorkspaceError("The file did not arrive correctly; try again.")
    if not data or len(data) > 8_000_000:
        raise WorkspaceError("The file is empty or larger than 8 MB.")
    target = ws.root / "evidence" / name
    if target.exists():
        raise WorkspaceError(f"{name} is already there; rename the new file.")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(data)
    return {"evidence": f"evidence/{name}"}


def save_facts(ws, values):
    if fact_list(ws)["problem"]:
        raise WorkspaceError("The facts file has an error and would be overwritten. Fix or remove it first.")
    items = [_clean(f, texts=("kind", "name", "status", "organisation", "start", "end", "evidence", "note", *facts.WORDINGS),
                    lists=("details", "also", *facts.LINE_WORDINGS)) for f in _entries(values.get("facts", []))]
    text = table_list("fact", items)
    facts.parse(ws, text)
    replace_file(ws.facts_path, text)
    return {}


# ------------------------------------------------------------------------------------------------------------- vacancy
_VACANCY_TEXT = ("company", "title", "description", "country", "location", "url", "arrangement", "sponsorship")


def edit_vacancy(ws, vacancy_id, values):
    """Correct what a posting says: only the fields given change. An approval of the old text no longer counts."""
    current = {k: v for k, v in ws.vacancy(vacancy_id).items() if k != "id"}
    for key in (*_VACANCY_TEXT, "remote_countries"):
        if key not in values:
            continue
        value = values[key]
        if key == "remote_countries":
            value = _clean({key: value}, lists=(key,)).get(key, [])
        elif not isinstance(value, str):
            raise WorkspaceError(f"'{key}' must be text.")
        else:
            value = value.strip()[:100_000]
            if key == "country" and value:
                value = places.country_code(value)
        if value:
            current[key] = value
        elif key in ("company", "title", "description"):
            raise WorkspaceError(f"A vacancy needs a {key}.")
        else:
            current.pop(key, None)
    check_vacancy(current, f"vacancy {vacancy_id}")
    storage.write_json(ws.vacancies / f"{ws.check_id(vacancy_id)}.json", current)
    return {}
