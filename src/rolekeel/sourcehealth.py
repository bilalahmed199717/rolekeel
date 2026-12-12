"""How each source is doing over time, and whether it is worth keeping: source_health.json in the workspace.

One record per source (kind:board), written at the end of every search from what the search saw: when it last read
fine, when it last failed and why, how many jobs it lists, how many of them match, how many were new, and the date a new
job last appeared. From that comes one plain word per source:

  active        a new job appeared in the last 30 days
  quiet         it reads fine, but nothing new for 30 days or more
  unreachable   3 or more readings in a row failed
  not found     the address does not exist (404)
  unproductive  it reads fine and lists many jobs, but nothing matched in its last 5 readings
  too early     it reads fine and was first read less than 30 days ago, with nothing new yet
  not read yet

The words are advice. A source is never paused, changed or removed by this module: the "suggestion" is only text.
The file is a convenience: if it cannot be read it is started again, with a notice, and nothing else is affected.
"""
from datetime import date, timedelta

from . import storage
from .schema import WorkspaceError

NAME = "source_health.json"
QUIET_DAYS = 30
UNREACHABLE_AFTER = 3
LAST_READINGS = 5
MANY_LISTINGS = 20  # fewer than this is a small board, which may just have nothing for you
NOTICE_DAYS = 7
GOOD_BUCKETS = ("best matches", "worth a look")

ADVICE = {
    "not found": "This address does not exist (404). Check the spelling, or remove the source.",
    "unreachable": "The last {n} readings failed. If it stays like this, consider pausing the source.",
    "unproductive": "It lists many jobs but none matched in its last {n} readings. Consider pausing it, or changing your titles.",
    "quiet": "Nothing new for {days} days. It is fine to keep; pause it if you do not expect new jobs.",
}


def _path(ws):
    return ws.root / NAME


def load(ws):
    """-> (the file's content, a notice or ""). A file that cannot be read is started again."""
    path = _path(ws)
    if not path.exists():
        return {"schema": 1, "sources": {}}, ""
    try:
        data = storage.read_json(path)
        if not isinstance(data, dict) or not isinstance(data.get("sources"), dict):
            raise ValueError("not a record of sources")
        data.setdefault("schema", 1)
        return data, ""
    except (ValueError, OSError, RecursionError):
        return {"schema": 1, "sources": {}}, ("source_health.json could not be read, so it was started again; "
                                              "the history of your sources begins from now.")


def _kind_of(error):
    return getattr(error, "kind", "") or "unreachable"


def record(ws, observed, today=None):
    """Note this search: observed = [(source, summary, error or None)], one per source that was asked or checked.

    Never raises: this is a note about the sources, not part of reading them."""
    if not observed:
        return
    today = (today or date.today()).isoformat()
    try:
        with storage.locked(_path(ws), timeout=30):
            data, notice = load(ws)
            if notice:
                data["restarted_on"] = today
            for source, summary, error in observed:
                key = f"{source['kind']}:{source['board']}"
                row = data["sources"].setdefault(key, {})
                row.update({"kind": source["kind"], "board": source["board"], "last_checked": today})
                if error or summary.get("error"):
                    row["last_error"] = str(error or summary["error"])[:300]
                    row["last_error_kind"] = _kind_of(error)
                    row["consecutive_failures"] = int(row.get("consecutive_failures", 0)) + 1
                    continue
                added = len(summary.get("added", []))
                row.update({"last_ok": today, "last_error": "", "last_error_kind": "", "consecutive_failures": 0,
                            "listings": summary.get("listed", 0), "matching": summary.get("matching", 0),
                            "added": added})
                row.setdefault("first_ok", today)
                if added:
                    row["last_new_on"] = today
                recent = [r for r in row.get("recent", []) if isinstance(r, dict)]
                recent.append({"on": today, "listings": row["listings"], "matching": row["matching"], "added": added})
                row["recent"] = recent[-LAST_READINGS:]
            storage.write_json(_path(ws), data)
    except (WorkspaceError, OSError, ValueError, TypeError, KeyError):
        pass


def productivity(items):
    """{source key: how many of its jobs are in 'best matches' or 'worth a look'}, from shortlist.build's items.

    Each item names its source in `source` and its list in `bucket`. A source with none is not in the answer."""
    found = {}
    for item in items:
        if item.get("bucket") in GOOD_BUCKETS and item.get("source"):
            found[item["source"]] = found.get(item["source"], 0) + 1
    return found


def record_productivity(ws, items, today=None):
    """Remember the counts of `productivity(items)` for every source in the record (0 for those with none)."""
    counts, today = productivity(items), (today or date.today()).isoformat()
    try:
        with storage.locked(_path(ws), timeout=30):
            data, _ = load(ws)
            for key, row in data["sources"].items():
                row["matches"], row["matches_on"] = counts.get(key, 0), today
            storage.write_json(_path(ws), data)
    except (WorkspaceError, OSError, ValueError):
        pass


def _day(value):
    try:
        return date.fromisoformat(value or "")
    except (TypeError, ValueError):
        return None


def status(row, today=None):
    """-> (the word, the advice or "") for one source's record."""
    today = today or date.today()
    if not row or not row.get("last_checked"):
        return "not read yet", ""
    failures = int(row.get("consecutive_failures", 0))
    if failures and row.get("last_error_kind") == "gone":
        return "not found", ADVICE["not found"]
    if failures >= UNREACHABLE_AFTER:
        return "unreachable", ADVICE["unreachable"].format(n=failures)
    if not row.get("last_ok"):
        return "not read yet", ""  # one or two failures and never a good reading: too early to say
    new = _day(row.get("last_new_on"))
    if new and (today - new).days < QUIET_DAYS:
        return "active", ""
    recent = row.get("recent", [])
    if (len(recent) >= LAST_READINGS and all(not r.get("matching") for r in recent)
            and all(r.get("listings", 0) >= MANY_LISTINGS for r in recent)):
        return "unproductive", ADVICE["unproductive"].format(n=len(recent))
    first = _day(row.get("first_ok"))
    if not new and first and (today - first).days < QUIET_DAYS:
        return "too early", ""  # read fine, but not yet for 30 days: nothing to say about it
    since = new or first
    return "quiet", ADVICE["quiet"].format(days=(today - since).days if since else QUIET_DAYS)


def report(ws, today=None):
    """-> {"sources": [one dict per configured source], "notice": text, "problem": text}. Reads, never writes."""
    from . import discovery

    today = today or date.today()
    data, notice = load(ws)
    if not notice and data.get("restarted_on"):
        started = _day(data["restarted_on"])
        if started and today - started < timedelta(days=NOTICE_DAYS):
            notice = "source_health.json could not be read on " + data["restarted_on"] + ", so it was started again."
    try:
        sources, _ = discovery.configuration(ws)
        problem = ""
    except WorkspaceError as error:
        sources, problem = [], str(error) if (ws.root / "sources.toml").is_file() else ""
    rows = []
    for source in sources:
        key = discovery.source_key(source)
        row = data["sources"].get(key, {})
        word, advice = status(row, today)
        rows.append({"source": key, "kind": source["kind"], "board": source["board"], "status": word, "advice": advice,
                     "last_ok": row.get("last_ok", ""), "last_checked": row.get("last_checked", ""),
                     "last_error": row.get("last_error", ""), "last_error_kind": row.get("last_error_kind", ""),
                     "consecutive_failures": row.get("consecutive_failures", 0), "listings": row.get("listings", 0),
                     "matching": row.get("matching", 0), "added": row.get("added", 0),
                     "last_new_on": row.get("last_new_on", ""), "matches": row.get("matches")})
    return {"sources": rows, "notice": notice, "problem": problem}
