"""Bring in applications you made before using Rolekeel, from CSV or JSON.

An imported record is marked `origin: imported` and carries only what your file says. It is not an approval and not a
new submission. A missing date stays missing; nothing is filled in.
"""
import csv
import hashlib
import io
import re
import shutil
from datetime import date, datetime
from pathlib import Path

from . import duplicates, places, sandbox, storage, tracker
from .schema import WorkspaceError, is_country_code

REQUIRED = ("company", "title", "status")
OPTIONAL = ("applied_on", "status_on", "furthest_stage", "url", "requisition_id", "location", "country", "source",
            "category", "cv_variant", "note")
COLUMNS = REQUIRED + OPTIONAL
STAGES = ("applied", "assessment", "interview", "offer")
# headings other spreadsheets use, compared without case, spaces, "_" and "-"
_HEADINGS = {name.replace("_", ""): name for name in COLUMNS}
_HEADINGS.update({
    "companyname": "company", "employer": "company", "organisation": "company", "organization": "company",
    "jobtitle": "title", "position": "title", "role": "title",
    "dateapplied": "applied_on", "applieddate": "applied_on", "applicationdate": "applied_on",
    "appliedat": "applied_on", "statusdate": "status_on",
    "notes": "note", "comment": "note", "comments": "note",
    "link": "url", "joburl": "url", "joblink": "url", "postingurl": "url",
})


def _column(heading):
    return _HEADINGS.get(re.sub(r"[\s_-]+", "", str(heading).casefold()))


def read_rows(path):
    """-> a list of dicts, from .csv (comma or semicolon) or .json (a list of objects)."""
    path = sandbox.check(path, "That file")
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
    """YYYY-MM-DD, D.M.YYYY, or a slash date that can only be read one way (13/09/2026). 03/09/2026 is not guessed."""
    if not value:
        return ""
    year_first = re.fullmatch(r"(\d{4})-(\d{1,2})-(\d{1,2})", value)
    dotted = re.fullmatch(r"(\d{1,2})\.(\d{1,2})\.(\d{4})", value)
    slashed = re.fullmatch(r"(\d{1,2})/(\d{1,2})/(\d{4})", value)
    parts = None
    if year_first:
        parts = [int(x) for x in year_first.groups()]
    elif dotted:
        day_, month, year = map(int, dotted.groups())
        parts = [year, month, day_]
    elif slashed:
        first, second, year = map(int, slashed.groups())
        if first <= 12 and second <= 12 and first != second:
            raise ValueError(f"{name} '{value}' can be read two ways (day first or month first). "
                             "Write it as YYYY-MM-DD")
        parts = [year, second, first] if first > 12 or first == second else [year, first, second]
    try:
        found = date(*parts)
    except (TypeError, ValueError):
        raise ValueError(f"{name} '{value}' is not a date such as 2026-09-03 or 03.09.2026 "
                         "(leave it empty if you do not know it)")
    if found > today:
        raise ValueError(f"{name} {value} is in the future")
    return found.isoformat()


def clean(row, today=None):
    """One validated row, or ValueError saying what is wrong."""
    today = today or date.today()
    unknown = [str(k) for k in row if not _column(k)]
    if unknown:
        raise ValueError(f"unknown column(s) {', '.join(unknown)}; known: {', '.join(COLUMNS)}")
    item = {name: "" for name in COLUMNS}
    given = {}  # column -> the heading it came from
    for key, value in row.items():
        name, text = _column(key), str("" if value is None else value).strip()
        if text and item[name] and text != item[name]:
            raise ValueError(f"the columns '{given[name]}' and '{key}' both give the {name} and differ")
        if text:
            given[name], item[name] = key, text
    assumed = not item["status"] and bool(item["applied_on"]) and not item["status_on"]
    if assumed:  # a day you applied says you applied; the preview says that this was taken
        item["status"] = "applied"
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
    item["assumed"] = assumed
    item["country"] = places.country_code(item["country"])
    if item["country"] and not is_country_code(item["country"]):
        raise ValueError(f"country '{item['country']}' is not a country name or two-letter code")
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


def run(ws, path, dry_run=False, today=None, skip_invalid=False, expected=None, assume_applied=False):
    """-> {"added": [...], "skipped": [(row number, reason)], "errors": [(row number, reason)], "backup": name}.

    All or nothing: if any row is invalid, nothing is written, unless `skip_invalid` says to leave those rows out.
    `expected` is {"added": count, "errors": count} as previewed; when the result would differ, nothing is written.
    A row with a date applied and no status counts as applied ("assumed" lists those rows); it is written only after a
    preview (`expected`) or with `assume_applied`."""
    if skip_invalid and not dry_run and expected is None:
        raise WorkspaceError("Preview first: rows are left out only as the preview showed.")
    today = today or date.today()
    items, errors = [], []
    for number, row in enumerate(read_rows(path), start=1):
        try:
            items.append((number, clean(row, today)))
        except ValueError as error:
            errors.append((number, str(error)))
    result = {"added": [], "skipped": [], "errors": errors, "assumed": [], "backup": ""}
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
                sent = tracker.applied_date(other)
                result["skipped"].append((number, f"already recorded: {other.get('company')}, {other.get('title')}"
                                          + (f" (applied {sent})" if sent else "")))
                continue
            known.append(entry)
            result["added"].append(entry)
            if item["assumed"]:
                result["assumed"].append(number)
        if result["assumed"] and not (dry_run or assume_applied or expected is not None):
            raise WorkspaceError(f"{len(result['assumed'])} row(s) have a date applied and no status. Preview them with "
                                 "--dry-run, then add --assume-applied to record them as applied. Nothing was imported.")
        if expected is not None and not dry_run and (
                expected.get("added") != len(result["added"]) or expected.get("errors") != len(errors)):
            raise WorkspaceError("The result would differ from the preview, so nothing was imported. Preview again.")
        if errors and not skip_invalid or dry_run or not result["added"]:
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
