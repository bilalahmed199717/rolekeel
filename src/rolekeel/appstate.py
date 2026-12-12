"""Choices made in the window that belong to your data: saved searches, whether the daily run may notify you, and
the addresses of postings you have yet to open and paste.

Kept in the data folder (app.json), so that they move and are backed up with everything else."""
from . import storage
from .schema import WorkspaceError

_FIELDS = ("text", "decision", "status", "relevance", "freshness", "arrangement", "sort")
_MOST = 30


def _path(ws):
    return ws.root / "app.json"


def load(ws):
    path = _path(ws)
    if storage.damaged(path):  # show the last good copy; nothing is written until it is recovered
        path = next(iter(storage.copies(path)), path)
    try:
        data = storage.read_json(path) if path.is_file() else {}
    except (OSError, ValueError):
        data = {}  # only convenience choices: a damaged file must not stop the window
    data = data if isinstance(data, dict) else {}
    searches = [s for s in data.get("searches", []) if isinstance(s, dict) and s.get("name")]
    links = [l for l in data.get("links", []) if isinstance(l, dict) and str(l.get("url", "")).startswith(("http://", "https://"))]
    return {"searches": searches, "notify": data.get("notify", True) is not False, "links": links}


def store(ws, data):
    if storage.damaged(_path(ws)):
        raise WorkspaceError("app.json is damaged, so nothing was changed. Open Rolekeel and choose Recover.")
    storage.write_json(_path(ws), data)


def _name(value):
    name = str(value or "").strip()[:60]
    if not name:
        raise WorkspaceError("Give the search a name.")
    return name


def save_search(ws, body):
    name = _name(body.get("name"))
    query = body.get("query")
    if not isinstance(query, dict):
        raise WorkspaceError("Nothing to save.")
    kept = {k: str(query[k])[:200] for k in _FIELDS if query.get(k)}
    data = load(ws)
    others = [s for s in data["searches"] if s["name"].casefold() != name.casefold()]
    if len(others) >= _MOST:
        raise WorkspaceError(f"At most {_MOST} saved searches; remove one first.")
    data["searches"] = sorted(others + [{"name": name, "query": kept}], key=lambda s: s["name"].casefold())
    store(ws, data)
    return {"searches": data["searches"]}


def remove_search(ws, body):
    name = _name(body.get("name"))
    data = load(ws)
    data["searches"] = [s for s in data["searches"] if s["name"].casefold() != name.casefold()]
    store(ws, data)
    return {"searches": data["searches"]}


def set_notify(ws, body):
    data = load(ws)
    data["notify"] = body.get("on") is True
    store(ws, data)
    return {"notify": data["notify"]}
