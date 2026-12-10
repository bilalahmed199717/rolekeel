"""The application tracker: one JSON file in your workspace."""
from datetime import date

from . import storage
from .workspace import WorkspaceError

STATUSES = ("seen", "applied", "assessment", "interview", "offer", "rejected", "withdrawn")
EXTRA = ("source", "category", "cv_variant")  # what analytics can group by
PROGRESS = ("assessment", "interview", "offer")
CLOSING = ("rejected", "withdrawn")


def records(ws):
    """The history, or None when it cannot be read (callers must then not treat anything as new)."""
    try:
        data = storage.read_json(ws.tracker_path)
    except (OSError, ValueError):
        return None
    ok = isinstance(data, list) and all(isinstance(r, dict) and isinstance(r.get("history", []), list) for r in data)
    return data if ok else None


def applied_date(record):
    """The day the application was sent, as far as the record knows it, else ""."""
    if record.get("applied_on"):
        return str(record["applied_on"])
    for step in record.get("history", []):
        if isinstance(step, dict) and step.get("status") == "applied" and step.get("date"):
            return str(step["date"])
    return ""


def day(text):
    """A date you typed, as YYYY-MM-DD. It cannot lie in the future."""
    try:
        found = date.fromisoformat(str(text))
    except ValueError:
        raise WorkspaceError(f"'{text}' is not a date written YYYY-MM-DD.")
    if found > date.today():
        raise WorkspaceError(f"{text} is in the future.")
    return found.isoformat()


def _dates(steps, statuses):
    """The days recorded for these statuses; a step without a readable date says nothing about order."""
    found = []
    for step in steps:
        if isinstance(step, dict) and step.get("status") in statuses:
            try:
                found.append(date.fromisoformat(str(step.get("date") or "")).isoformat())
            except ValueError:
                pass
    return found


def _since_reopened(steps):
    for number in range(len(steps) - 1, -1, -1):
        if isinstance(steps[number], dict) and steps[number].get("reopened"):
            return steps[number:]
    return steps


def _check_order(entry, status, on, reopened):
    """Refuse a new step that contradicts what is recorded. Only the new step is judged: what is stored stays."""
    steps = entry.get("history", [])
    sent = applied_date(entry)
    if sent and status not in ("seen", "applied") and on < sent:
        raise WorkspaceError(f"This application is recorded as sent on {sent}; what happened afterwards cannot be "
                             "dated before that. Nothing was changed.")
    if status == "applied":
        outcomes = _dates(steps, PROGRESS + CLOSING)
        if outcomes and on > min(outcomes):
            raise WorkspaceError(f"An outcome is already recorded on {min(outcomes)}, so the application cannot have "
                                 "been sent after that. Give the day you really sent it. Nothing was changed.")
    if reopened:
        return
    closed = _dates(_since_reopened(steps), CLOSING)
    if status in PROGRESS and closed and on > min(closed):
        raise WorkspaceError(f"This application is recorded as rejected or withdrawn on {min(closed)}. If it was "
                             "reopened, or that entry was a mistake, say so when you record this. Nothing was changed.")
    later = _dates(steps, PROGRESS)
    if status in CLOSING and later and on < max(later):
        raise WorkspaceError(f"A later step is recorded on {max(later)}, so it cannot have ended on {on}. "
                             "Nothing was changed.")


def save(ws, vacancy, status, note="", on="", extra=None, reopened=False):
    """Add or update the record for `vacancy` (a vacancy file, or an existing record with an id). `reopened`: you
    state that a recorded rejection or withdrawal no longer holds."""
    if status not in STATUSES:
        raise WorkspaceError(f"Status must be one of: {', '.join(STATUSES)}")
    on = day(on) if on else date.today().isoformat()
    with storage.locked(ws.tracker_path):
        data = records(ws)
        if data is None:
            raise WorkspaceError("tracker.json is unreadable; fix or restore it first. Nothing was changed.")
        entry = next((r for r in data if r.get("id") == vacancy["id"]), None)
        if entry is None:
            entry = {k: vacancy.get(k, "") for k in ("id", "company", "title", "location", "country", "url", "requisition_id")}
            entry["history"] = []
            data.append(entry)
        if status == "seen" and entry.get("status") not in (None, "", "seen"):
            raise WorkspaceError(f"{vacancy['id']} is already '{entry['status']}'; going back to 'seen' would hide that from "
                                 "the duplicate check. Nothing was changed.")
        _check_order(entry, status, on, reopened)
        # filling in an earlier step does not move the application back to it
        current = _dates(entry.get("history", []), (entry.get("status"),))
        # on one day, an interview and the rejection after it may be recorded in either order: the ending stays
        ended = status in PROGRESS and entry.get("status") in CLOSING
        if (reopened or entry.get("status") in (None, "", "seen") or not current or on > max(current)
                or on == max(current) and not ended):
            entry["status"] = status
        for key, value in (extra or {}).items():
            if key in EXTRA and value:
                entry[key] = value
        step = {"date": on, "status": status, "note": note}
        if reopened:
            step["reopened"] = True
        entry.setdefault("history", []).append(step)
        storage.write_json(ws.tracker_path, data)
    return entry


def correct_applied_date(ws, vacancy_id, on):
    """Say when an application was really sent. The earlier value is kept under "corrections"; the history steps and
    the approval ledger stay as they are."""
    on = day(on)
    with storage.locked(ws.tracker_path):
        data = records(ws)
        if data is None:
            raise WorkspaceError("tracker.json is unreadable; fix or restore it first. Nothing was changed.")
        entry = next((r for r in data if r.get("id") == vacancy_id), None)
        if entry is None or entry.get("status") in (None, "", "seen"):
            raise WorkspaceError("No application is recorded for this vacancy, so there is no date to correct.")
        before = applied_date(entry)
        if on == before:
            raise WorkspaceError(f"{on} is already the recorded date.")
        outcomes = _dates(entry.get("history", []), PROGRESS + CLOSING)
        if outcomes and on > min(outcomes):
            raise WorkspaceError(f"An outcome is recorded on {min(outcomes)}; the application cannot have been sent "
                                 "after that. Nothing was changed.")
        entry["applied_on"] = on
        entry.setdefault("corrections", []).append(
            {"date": date.today().isoformat(), "field": "applied_on", "from": before, "to": on})
        storage.write_json(ws.tracker_path, data)
    return entry
