"""Your fact registry (facts.toml, optional): what you can claim, and what backs it.

  verified    a document in your workspace shows it (the file must exist)
  confirmed   you state it yourself
  inferred    concluded by someone or something, not yet confirmed by you: do not claim it
  unsupported nothing backs it: never claim it

Documents that mention an inferred or unsupported item cannot be approved.
"""
import json
import re
import shutil
import tomllib

from . import storage
from .schema import WorkspaceError

KINDS = ("summary", "education", "employment", "skill", "project", "qualification", "language", "other", "personal")
# "personal": a detail that you choose to put on a CV where it is customary (a date of birth, a nationality, a
# marital status). name is the label ("Date of birth"), details[0] the value. Nothing of the kind is ever added for you.
STATUSES = ("verified", "confirmed", "inferred", "unsupported")
CLAIMABLE = ("verified", "confirmed")
# a second wording in German or English; documents in that language use it
WORDING_LANGUAGES = ("de", "en", "fr", "es", "pt", "it", "nl")
WORDINGS = tuple(f"{key}_{code}" for key in ("name", "organisation") for code in WORDING_LANGUAGES)
LINE_WORDINGS = tuple(f"details_{code}" for code in WORDING_LANGUAGES)
KEYS = ("kind", "name", "status", "evidence", "start", "end", "note", "also", "organisation", "details",
        *WORDINGS, *LINE_WORDINGS)


_DEGREE = re.compile(
    r"\bbachelor|\bmaster(?:'s|’s)?\s+(?:of|in|degree)\b|\bdegree\b|\bdoctorate\b|\bph\.?\s?d\b|\bdiplom(?:a)?\b|"
    r"^(?:[bm]\.\s?(?:sc|a|eng|ed|com|tech)\b\.?|(?:bsc|msc|beng|meng|btech|mtech)\b|mba\b|llb\b|llm\b)|"
    r"\babitur\b|\ba[- ]levels?\b|\b(?:berufs)?ausbildung\b|\bstaatsexamen\b|\bfachhochschulreife\b", re.I)


def is_degree(name):
    """A degree, diploma or school leaving certificate: education, not a certificate."""
    return bool(_DEGREE.search(str(name).strip()))


def load(ws):
    """-> list of facts; [] when there is no facts.toml."""
    def read(path):
        try:
            return _structure(path.read_text(encoding="utf-8-sig"))
        except UnicodeDecodeError as error:
            raise WorkspaceError(f"facts.toml is not readable text: {error}")
    try:
        items = storage.parsed(ws.facts_path, read)  # parsed once until the file changes
    except FileNotFoundError:
        return []
    _evidence(ws, items)  # files may come and go without the list changing
    return items


def parse(ws, text):
    """-> the checked facts in `text`. Reads evidence files in the workspace; writes nothing."""
    items = _structure(text)
    _evidence(ws, items)
    return items


def _structure(text):
    try:
        data = tomllib.loads(text)
    except tomllib.TOMLDecodeError as error:
        raise WorkspaceError(f"facts.toml is not valid TOML: {error}")
    items = data.get("fact", [])
    if set(data) - {"fact"} or not (isinstance(items, list) and all(isinstance(i, dict) for i in items)):
        raise WorkspaceError("facts.toml holds [[fact]] sections.")
    for number, item in enumerate(items, start=1):
        where = f"facts.toml, fact {number}"
        if set(item) - set(KEYS):
            raise WorkspaceError(f"{where}: unknown entry {', '.join(sorted(set(item) - set(KEYS)))}.")
        if not all(isinstance(item.get(k, ""), str) for k in ("kind", "name", "status", "evidence", "organisation", *WORDINGS)):
            raise WorkspaceError(f"{where}: name, kind, status, evidence and organisation are text.")
        if item.get("kind") not in KINDS or item.get("status") not in STATUSES or not str(item.get("name") or "").strip():
            raise WorkspaceError(f"{where}: needs a name, a kind ({', '.join(KINDS)}) and a status "
                                 f"({', '.join(STATUSES)}).")
        for key in ("also", "details", *LINE_WORDINGS):
            if not (isinstance(item.get(key, []), list) and all(isinstance(a, str) for a in item.get(key, []))):
                raise WorkspaceError(f"{where}: '{key}' is a list of texts.")
    return items


def _evidence(ws, items):
    for number, item in enumerate(items, start=1):
        where = f"facts.toml, fact {number}"
        if item["status"] == "verified":
            evidence = (ws.root / str(item.get("evidence") or "")).resolve()
            if not item.get("evidence") or ws.root.resolve() not in evidence.parents or not evidence.is_file():
                raise WorkspaceError(f"{where}: 'verified' needs evidence naming a file inside your workspace. "
                                     "Without one, use 'confirmed'.")
    return items


def level_label(level):
    """"B2", but "native" is a word, not a code."""
    return "native" if str(level).lower() == "native" else str(level).upper()


def starter(ws):
    """A first facts.toml from what your profile already states (so: "confirmed"). Employment, education and projects
    are yours to add. Never overwrites."""
    if ws.facts_path.exists():
        if load(ws):
            raise WorkspaceError("facts.toml already exists; nothing was changed.")
        shutil.copyfile(ws.facts_path, ws.facts_path.with_name(ws.facts_path.name + ".bak"))  # it may hold notes
    profile = ws.profile()
    lines = ["# What you can claim. Add your jobs, studies and projects; each line of 'details' is used as written.",
             "# Status: verified (needs evidence = a file in this folder), confirmed, inferred, unsupported.", ""]
    items = [("skill", s) for s in profile.get("skills", [])]
    items += [("education" if is_degree(q) else "qualification", q) for q in profile.get("qualifications", [])]
    items += [("language", f"{name.title()} ({level_label(level)})") for name, level in profile.get("languages", {}).items()
              if str(level).lower() != "none"]
    for kind, name in items:
        lines += ["[[fact]]", f'kind = "{kind}"', f"name = {json.dumps(str(name), ensure_ascii=False)}",
                  'status = "confirmed"', ""]
    lines += ["# [[fact]]", '# kind = "employment"', '# name = "Job title"', '# organisation = "Employer"',
              '# start = "2024-03"', '# end = "2025-02"', '# status = "confirmed"',
              '# details = ["One thing you did, in your own words."]', ""]
    storage.write_text(ws.facts_path, "\n".join(lines))
    return len(items)


def _names(item):
    return [item["name"], *item.get("also", []), *(item[k] for k in WORDINGS if k.startswith("name_") and item.get(k))]


def not_claimable(ws):
    """[(phrase, why)] for the document check."""
    return [(name, f"facts.toml records as {item['status']}") for item in load(ws)
            if item["status"] not in CLAIMABLE for name in _names(item)]


def relevant(ws, text):
    """Claimable facts that a vacancy's text mentions: the material for tailoring a CV truthfully."""
    return [item for item in load(ws) if item["status"] in CLAIMABLE and any(
        len(n.strip()) > 1 and re.search(rf"(?<![\w+#]){re.escape(n.strip())}(?![\w+#])", text, re.I) for n in _names(item))]
