"""Which applications are worth another look, from recorded dates and statuses only. Nothing here sends anything.

An application is due when it is waiting (applied, assessment or interview) and the last date you recorded for it is
old enough. Without a date nothing is said to be due. "Do not follow up" is respected from three places: your choice
here (followups.json), a history note, and a posting that asks applicants not to. After two follow-ups there are no
further reminders.
"""
import re
from datetime import date

from . import storage, tracker
from .schema import WorkspaceError

FILE = "followups.json"
MOST = 2
ACTIONS = ("stop", "resume", "done")
_OPEN = ("applied", "assessment", "interview")
_STOP_NOTE = re.compile(r"\b(?:do not|don't|never|stop) follow(?:ing)?[- ]?up|^\s*no follow[- ]?ups?\s*[.!]?\s*$|"
                        r"\bfollow[- ]?up not wanted\b|\bnicht nachfassen\b|\bkein nachfassen\b", re.I)
_SENT_NOTE = re.compile(r"(?<!not )(?<!they )\b(?:followed[- ]up|sent (?:a )?follow[- ]?up|"
                        r"follow[- ]?up (?:e-?mail )?sent|nachgefasst|nachgefragt)\b", re.I)
# "no calls" forbids the telephone only, so it is not read as "do not follow up"
_STOP_POSTING = re.compile(r"\bno follow[- ]?ups?\b|\b(?:do not|don't|please refrain from) follow(?:ing)?[- ]?up\b"
                           r"(?![^.]{0,25}\b(?:phone|call))|\bkeine (?:status|sachstands)[- ]?(?:an|nach)fragen\b|"
                           r"\bvon (?:status|sachstands)[- ]?(?:an|nach)fragen\b[^.]{0,20}\babzusehen\b", re.I)


def _day(value):
    try:
        return date.fromisoformat(str(value or ""))
    except ValueError:
        return None


def _stored(ws):
    path = ws.root / FILE
    if not path.is_file():
        return {}
    try:
        data = storage.read_json(path)
    except (OSError, ValueError):
        data = None
    if not (isinstance(data, dict) and all(isinstance(v, dict) for v in data.values())):
        # unreadable choices must never turn into reminders you had switched off
        raise WorkspaceError(f"{FILE} is unreadable; fix or remove it first.")
    return data


def load(ws, records=()):
    """-> {vacancy id: {"stop", "sent": [dates], "posting"}} for `plan`: your choices, and postings that refuse."""
    found = {key: dict(value) for key, value in _stored(ws).items()}
    for record in records:
        if record.get("status") not in _OPEN:
            continue
        try:
            text = ws.vacancy(record.get("id")).get("description", "")
        except (WorkspaceError, ValueError, TypeError, OSError):
            continue  # an imported application has no vacancy file
        if _STOP_POSTING.search(str(text)):
            found.setdefault(record["id"], {})["posting"] = True
    return found


def mark(ws, ident, action, on=""):
    """Record your choice: "stop" (never remind), "resume", or "done" (you followed up yourself)."""
    if action not in ACTIONS:
        raise WorkspaceError(f"Choose one of: {', '.join(ACTIONS)}")
    records = tracker.records(ws)
    if records is None:
        raise WorkspaceError("tracker.json is unreadable.")
    if not any(r.get("id") == ident and r.get("status") not in (None, "", "seen") for r in records):
        raise WorkspaceError(f"No application is recorded for {ident}.")
    day = _day(on) if on else date.today()
    if day is None or day > date.today():
        raise WorkspaceError(f"'{on}' is not a past date written YYYY-MM-DD.")
    path = ws.root / FILE
    with storage.locked(path):
        data = _stored(ws)
        entry = data.setdefault(ident, {})
        if action == "done":
            entry["sent"] = sorted({*entry.get("sent", []), day.isoformat()})
        else:
            entry["stop"] = action == "stop"
        storage.write_json(path, data)
    return entry


def plan(records, today=None, after=14, choices=None):
    """-> {"due": [{"id", "company", "title", "status", "days", "since", "followed_up"}],
           "held": [{"id", "company", "title", "why"}], "undated": [{"id", "company", "title"}]}"""
    today = today or date.today()
    due, held, undated = [], [], []
    for record in records:
        status = record.get("status")
        if status not in _OPEN:
            continue
        choice = (choices or {}).get(record.get("id"), {})
        steps = [s for s in record.get("history", []) if isinstance(s, dict)]
        who = {key: record.get(key) for key in ("id", "company", "title")}
        noted = {s.get("date") for s in steps if _SENT_NOTE.search(str(s.get("note") or ""))}
        sent = sorted(filter(None, map(_day, noted | set(choice.get("sent", [])))))
        why = ""
        if choice.get("stop"):
            why = "you chose not to follow up"
        elif choice.get("stop") is None and any(_STOP_NOTE.search(str(s.get("note") or "")) for s in steps):
            why = "a note in your history says not to follow up"
        elif choice.get("stop") is None and choice.get("posting"):
            why = "the posting asks applicants not to follow up"
        elif len(sent) >= MOST:
            why = f"you followed up {len(sent)} times already"
        if why:
            held.append({**who, "why": why})
            continue
        if status == "applied":
            dates = [_day(tracker.applied_date(record))]
        else:  # the application date says nothing about an interview
            dates = [_day(s.get("date")) for s in steps if s.get("status") == status]
        dates = list(filter(None, dates + sent))
        if not dates:
            undated.append(who)
            continue
        since = max(dates)
        if (today - since).days >= after:
            due.append({**who, "status": status, "days": (today - since).days, "since": since.isoformat(),
                        "followed_up": len(sent)})
    due.sort(key=lambda p: -p["days"])
    return {"due": due, "held": held, "undated": undated}
