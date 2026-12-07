"""Your fact registry (facts.toml, optional): what you can claim, and what backs it.

  verified    a document in your workspace shows it (the file must exist)
  confirmed   you state it yourself
  inferred    concluded by someone or something, not yet confirmed by you: do not claim it
  unsupported nothing backs it: never claim it

Documents that mention an inferred or unsupported item cannot be approved.
"""
import re
import tomllib

from .schema import WorkspaceError

KINDS = ("education", "employment", "skill", "project", "qualification", "language", "other")
STATUSES = ("verified", "confirmed", "inferred", "unsupported")
CLAIMABLE = ("verified", "confirmed")
KEYS = ("kind", "name", "status", "evidence", "start", "end", "note", "also")


def load(ws):
    """-> list of facts; [] when there is no facts.toml."""
    try:
        data = tomllib.loads(ws.facts_path.read_text(encoding="utf-8-sig"))
    except FileNotFoundError:
        return []
    except (tomllib.TOMLDecodeError, UnicodeDecodeError) as error:
        raise WorkspaceError(f"facts.toml is not valid TOML: {error}")
    items = data.get("fact", [])
    if set(data) - {"fact"} or not (isinstance(items, list) and all(isinstance(i, dict) for i in items)):
        raise WorkspaceError("facts.toml holds [[fact]] sections.")
    for number, item in enumerate(items, start=1):
        where = f"facts.toml, fact {number}"
        if set(item) - set(KEYS):
            raise WorkspaceError(f"{where}: unknown entry {', '.join(sorted(set(item) - set(KEYS)))}.")
        if not all(isinstance(item.get(k, ""), str) for k in ("kind", "name", "status", "evidence")):
            raise WorkspaceError(f"{where}: name, kind, status and evidence are text.")
        if item.get("kind") not in KINDS or item.get("status") not in STATUSES or not str(item.get("name") or "").strip():
            raise WorkspaceError(f"{where}: needs a name, a kind ({', '.join(KINDS)}) and a status "
                                 f"({', '.join(STATUSES)}).")
        if not (isinstance(item.get("also", []), list) and all(isinstance(a, str) for a in item.get("also", []))):
            raise WorkspaceError(f"{where}: 'also' is a list of other names for the same thing.")
        if item["status"] == "verified":
            evidence = (ws.root / str(item.get("evidence") or "")).resolve()
            if not item.get("evidence") or ws.root.resolve() not in evidence.parents or not evidence.is_file():
                raise WorkspaceError(f"{where}: 'verified' needs evidence naming a file inside your workspace. "
                                     "Without one, use 'confirmed'.")
    return items


def _names(item):
    return [item["name"], *item.get("also", [])]


def not_claimable(ws):
    """[(phrase, why)] for the document check."""
    return [(name, f"facts.toml records as {item['status']}") for item in load(ws)
            if item["status"] not in CLAIMABLE for name in _names(item)]


def relevant(ws, text):
    """Claimable facts that a vacancy's text mentions: the material for tailoring a CV truthfully."""
    return [item for item in load(ws) if item["status"] in CLAIMABLE and any(
        len(n.strip()) > 1 and re.search(rf"(?<![\w+#]){re.escape(n.strip())}(?![\w+#])", text, re.I) for n in _names(item))]
