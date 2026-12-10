"""The application tracker: one JSON file in your workspace."""
from datetime import date

from . import storage
from .workspace import WorkspaceError

STATUSES = ("seen", "applied", "assessment", "interview", "offer", "rejected", "withdrawn")
EXTRA = ("source", "category", "cv_variant")  # what analytics can group by


def records(ws):
    """The history, or None when it cannot be read (callers must then not treat anything as new)."""
    try:
        data = storage.read_json(ws.tracker_path)
    except (OSError, ValueError):
        return None
    return data if isinstance(data, list) and all(isinstance(r, dict) for r in data) else None


def applied_date(record):
    """The day the application was sent, as far as the record knows it, else ""."""
    if record.get("applied_on"):
        return str(record["applied_on"])
    for step in record.get("history", []):
        if isinstance(step, dict) and step.get("status") == "applied" and step.get("date"):
            return str(step["date"])
    return ""


def save(ws, vacancy, status, note="", on="", extra=None):
    """Add or update the record for `vacancy` (a vacancy file, or an existing record with an id)."""
    if status not in STATUSES:
        raise WorkspaceError(f"Status must be one of: {', '.join(STATUSES)}")
    if on:
        try:
            if date.fromisoformat(on) > date.today():
                raise WorkspaceError(f"{on} is in the future.")
        except ValueError:
            raise WorkspaceError(f"'{on}' is not a date written YYYY-MM-DD.")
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
        sent = applied_date(entry)
        if on and sent and status not in ("seen", "applied") and on < sent:
            raise WorkspaceError(f"This application is recorded as sent on {sent}; what happened afterwards cannot be "
                                 "dated before that. Nothing was changed.")
        entry["status"] = status
        for key, value in (extra or {}).items():
            if key in EXTRA and value:
                entry[key] = value
        entry.setdefault("history", []).append({"date": on or date.today().isoformat(), "status": status, "note": note})
        storage.write_json(ws.tracker_path, data)
    return entry
