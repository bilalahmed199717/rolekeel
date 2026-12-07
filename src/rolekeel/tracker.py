"""The application tracker: one JSON file in your workspace."""
from datetime import date

from . import storage
from .workspace import WorkspaceError

STATUSES = ("seen", "applied", "assessment", "interview", "offer", "rejected", "withdrawn")


def records(ws):
    """The history, or None when it cannot be read (callers must then not treat anything as new)."""
    try:
        data = storage.read_json(ws.tracker_path)
    except (OSError, ValueError):
        return None
    return data if isinstance(data, list) and all(isinstance(r, dict) for r in data) else None


def save(ws, vacancy, status, note=""):
    if status not in STATUSES:
        raise WorkspaceError(f"Status must be one of: {', '.join(STATUSES)}")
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
        entry["status"] = status
        entry.setdefault("history", []).append({"date": date.today().isoformat(), "status": status, "note": note})
        storage.write_json(ws.tracker_path, data)
    return entry
