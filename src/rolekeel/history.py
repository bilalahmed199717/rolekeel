"""Bring in applications you made before using Rolekeel, from CSV or JSON.

An imported record is marked `origin: imported` and carries only what your file says. It is not an approval and not a
new submission. A missing date stays missing; nothing is filled in.
"""
import csv
import hashlib
import io
import shutil
from datetime import date, datetime
from pathlib import Path

from . import duplicates, storage, tracker
from .schema import WorkspaceError, is_country_code

REQUIRED = ("company", "title", "status")
OPTIONAL = ("applied_on", "status_on", "furthest_stage", "url", "requisition_id", "location", "country", "source",
            "category", "cv_variant", "note")
COLUMNS = REQUIRED + OPTIONAL
STAGES = ("applied", "assessment", "interview", "offer")


def read_rows(path):
    """-> a list of dicts, from .csv (comma or semicolon) or .json (a list of objects)."""
    path = Path(path).expanduser()
    if path.suffix.lower() == ".json":
        data = storage.read_json(path)
        if not (isinstance(data, list) and all(isinstance(row, dict) for row in data)):
            raise WorkspaceError(f"{path.name} must hold a JSON list of applications.")
        return data
    if path.suffix.lower() != ".csv":
        raise WorkspaceError("Give a .csv or .json file.")
    text = storage.read_user_text(path)
    header = text.split("\n", 1)[0]
    delimiter = ";" if header.count(";") > header.count(",") else ","  # spreadsheets in many countries use ";"
    reader = csv.DictReader(io.StringIO(text), delimiter=delimiter)
    rows = []
    for row in reader:
        if None in row:
            raise WorkspaceError(f"{path.name}, line {reader.line_num}: more values than column names.")
        if any((value or "").strip() for value in row.values()):
            rows.append(row)
    return rows


def _date(value, name, today):
    if not value:
        return ""
    try:
        found = datetime.strptime(value, "%Y-%m-%d").date()
    except ValueError:
        raise ValueError(f"{name} '{value}' is not YYYY-MM-DD (leave it empty if you do not know it)")
    if found > today:
        raise ValueError(f"{name} {value} is in the future")
    return value


def clean(row, today=None):
    """One validated row, or ValueError saying what is wrong."""
    today = today or date.today()
    unknown = [str(k) for k in row if str(k).strip().lower() not in COLUMNS]
    if unknown:
        raise ValueError(f"unknown column(s) {', '.join(unknown)}; known: {', '.join(COLUMNS)}")
    item = {name: "" for name in COLUMNS}
    for key, value in row.items():
        item[str(key).strip().lower()] = str("" if value is None else value).strip()
    for name in REQUIRED:
        if not item[name]:
            raise ValueError(f"'{name}' is empty")
    item["status"] = item["status"].lower()
    if item["status"] not in tracker.STATUSES:
        raise ValueError(f"status '{item['status']}' must be one of: {', '.join(tracker.STATUSES)}")
    item["furthest_stage"] = item["furthest_stage"].lower()
    if item["furthest_stage"] and item["furthest_stage"] not in STAGES:
        raise ValueError(f"furthest_stage must be one of: {', '.join(STAGES)}")
    item["applied_on"] = _date(item["applied_on"], "applied_on", today)
    item["status_on"] = _date(item["status_on"], "status_on", today)
    if item["applied_on"] and item["status_on"] and item["status_on"] < item["applied_on"]:
        raise ValueError("status_on is earlier than applied_on")
    if item["status"] == "seen" and (item["applied_on"] or item["furthest_stage"]):
        raise ValueError("status 'seen' means you did not apply, so it has no applied_on or furthest_stage")
    item["country"] = item["country"].upper()
    if item["country"] and not is_country_code(item["country"]):
        raise ValueError(f"country '{item['country']}' is not a two-letter code")
    return item


def record_id(item):
    key = "|".join(item[k].casefold() for k in ("company", "title", "applied_on", "url", "requisition_id", "location", "country"))
    key += "|seen" if item["status"] == "seen" else ""
    return "past-" + hashlib.sha256(key.encode()).hexdigest()[:16]


def record(item, today):
    steps = []
    if item["status"] != "seen":
        steps.append({"date": item["applied_on"], "status": "applied", "note": "imported"})
    if item["status"] != "applied":
        steps.append({"date": item["status_on"], "status": item["status"], "note": "imported"})
    entry = {"id": record_id(item), "origin": "imported", "imported_on": today.isoformat(), "history": steps}
    entry.update({k: item[k] for k in COLUMNS if k != "status_on"})
    return entry


def _already(entry, existing):
    for other in existing:
        if entry["status"] != "seen" and other.get("status") in (None, "", "seen"):
            continue  # having seen a vacancy is not having applied to it
        if other.get("id") == entry["id"]:
            return other
        countries = {str(r.get("country") or "").upper() for r in (entry, other)}
        if "" not in countries and len(countries) == 2:
            continue
        strength, _ = duplicates.compare(entry, other)
        # Two applications to the same employer and title on different days are two applications.
        same_day = entry["applied_on"] and entry["applied_on"] == tracker.applied_date(other)
        if strength and same_day or strength == "definitive" and not entry["applied_on"]:
            return other
    return None


def run(ws, path, dry_run=False, today=None):
    """-> {"added": [...], "skipped": [(row number, reason)], "errors": [(row number, reason)], "backup": name}.

    All or nothing: if any row is invalid, nothing is written."""
    today = today or date.today()
    items, errors = [], []
    for number, row in enumerate(read_rows(path), start=1):
        try:
            items.append((number, clean(row, today)))
        except ValueError as error:
            errors.append((number, str(error)))
    result = {"added": [], "skipped": [], "errors": errors, "backup": ""}
    with storage.locked(ws.tracker_path):
        data = tracker.records(ws)
        if data is None:
            raise WorkspaceError("tracker.json is unreadable; fix or restore it first. Nothing was changed.")
        known = list(data)
        batch = f"{datetime.now():%Y%m%d-%H%M%S-%f}"
        for number, item in items:
            entry = dict(record(item, today), batch=batch)
            other = _already(entry, known)
            if other:
                result["skipped"].append((number, f"already recorded as {other.get('id')}"))
                continue
            known.append(entry)
            result["added"].append(entry)
        if errors or dry_run or not result["added"]:
            return result
        result["backup"] = _back_up(ws, "before-import")
        storage.write_json(ws.tracker_path, known)
    return result


def _back_up(ws, label):
    backup = ws.tracker_path.with_name(f"tracker.{label}-{datetime.now():%Y%m%d-%H%M%S-%f}.json")
    shutil.copyfile(ws.tracker_path, backup)
    return backup.name


def _untouched(entry):
    return not entry.get("corrections") and all(step.get("note") == "imported" for step in entry.get("history", []))


def undo(ws):
    """Take back the latest import. Records you changed afterwards stay, and so does everything else.

    -> (removed, kept because changed, backup name)."""
    with storage.locked(ws.tracker_path):
        data = tracker.records(ws)
        if data is None:
            raise WorkspaceError("tracker.json is unreadable; restore a backup by hand. Nothing was changed.")
        batches = [str(r["batch"]) for r in data if r.get("origin") == "imported" and r.get("batch")]
        if not batches:
            raise WorkspaceError("There is no import to take back.")
        latest = max(batches)
        mine = [r for r in data if r.get("batch") == latest]
        gone = [r for r in mine if _untouched(r)]
        for entry in mine:
            if entry not in gone:
                entry.pop("batch")  # it is your own record now
        backup = _back_up(ws, "before-undo")
        storage.write_json(ws.tracker_path, [r for r in data if r not in gone])
    return len(gone), len(mine) - len(gone), backup
