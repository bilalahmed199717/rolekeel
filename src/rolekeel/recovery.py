"""Damaged records of the data folder: say what is wrong and what recovering would cost, and recover on request.

Nothing is repaired without being asked. The damaged file is moved to damaged/ and kept; the last good copy takes its
place. The approval ledger is the exception: no approval is ever brought back, only the notes of what was submitted
(which can only make Rolekeel refuse more), so every package has to be approved again.
"""
import json
import tomllib
from datetime import datetime

from . import storage, tracker
from .schema import WorkspaceError

# name -> (what it holds, the content to start from when there is no copy; None: only a copy or your own editing)
RECORDS = {
    "workspace.json": ("the folder's own marker", '{"schema": 1, "demo": false}\n'),
    "tracker.json": ("your application history, which the duplicate check relies on", "[]\n"),
    "approvals.jsonl": ("your approvals and the notes of what you submitted", ""),
    "discovery.json": ("dismissed jobs, open or closed marks, first-seen dates and how each source did",
                       '{"schema": 1, "vacancies": {}, "sources": {}}\n'),
    "app.json": ("saved searches, the notification choice and the addresses waiting to be pasted", "{}\n"),
    "followups.json": ("which applications you chose not to follow up, and when you did", None),
    "profile.toml": ("your profile", None),
    "facts.toml": ("your facts", None),
    "sources.toml": ("your job sources and search filters", None),
}


def _saved_at(path):
    return datetime.fromtimestamp(path.stat().st_mtime).strftime("%Y-%m-%d %H:%M")


def _message(name, wrong, found):
    holds, fresh = RECORDS[name]
    text = f"{name} {wrong}. It holds {holds}. "
    if name == "approvals.jsonl":
        return text + ("Nothing counts as approved until it is recovered. Recovering keeps the readable notes of what "
                       "you submitted and drops every approval: approve again whatever you have not sent yet.")
    if found:
        return text + (f"Recovering puts back the copy saved on {_saved_at(found[0])}; anything changed in the file "
                       "after that is lost.")
    if fresh is None:
        return text + "There is no good copy: correct it in a text editor, or restore a backup."
    if name == "workspace.json":
        return text + "Recovering writes a new marker; the folder is then treated as your own, not as a demo."
    return text + ("There is no good copy: recovering starts empty, so all of that is lost. If you have a backup, "
                   "restore it instead." + (" Earlier applications would no longer be recognised as such."
                                            if name == "tracker.json" else ""))


def _where_it_fails(path):
    """For the files people edit by hand: the line and column the reader stopped at."""
    if path.suffix == ".toml":
        try:
            tomllib.loads(path.read_text(encoding="utf-8-sig"))
        except (OSError, ValueError) as error:
            return f" Not valid TOML: {error}"
    return ""


def problems(ws):
    """-> [{"name", "message", "can_recover"}] for every damaged record."""
    found = []
    for name, (_, fresh) in RECORDS.items():
        path = ws.root / name
        wrong = storage.damaged(path)
        if wrong:
            usable = storage.copies(path)
            found.append({"name": name, "message": _message(name, wrong, usable) + _where_it_fails(path),
                          "can_recover": bool(usable) or fresh is not None})
    return found


def _submissions(paths):
    """Every readable "submitted" note in these ledgers, one per vacancy."""
    found = {}
    for path in paths:
        if not path.is_file():
            continue
        for line in path.read_bytes().decode("utf-8", "replace").splitlines():
            try:
                record = json.loads(line)
            except ValueError:
                continue
            if isinstance(record, dict) and record.get("kind") == "submitted":
                found.setdefault(str(record.get("vacancy")), record)
    return found


def recover(ws, name):
    """-> {"moved_to", "restored_from" (when the copy was saved, or ""), "message"}."""
    if name not in RECORDS:
        raise WorkspaceError("That is not a file Rolekeel can recover.")
    path = ws.root / name
    with storage.locked(path):
        if not storage.damaged(path):
            raise WorkspaceError(f"{name} is not damaged; nothing was changed.")
        found, fresh, since = storage.copies(path), RECORDS[name][1], ""
        if name == "approvals.jsonl":
            kept = _submissions([path, *found])
            text = "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in kept.values())
            note = f"{len(kept)} note(s) of submitted applications were kept. No approval was brought back."
        elif found:
            text, since = found[0].read_bytes().decode("utf-8-sig"), _saved_at(found[0])
            note = f"The copy saved on {since} was put back."
        elif fresh is not None:
            text, note = fresh, "It was started again, empty."
        else:
            raise WorkspaceError(f"There is no good copy of {name}; correct it in a text editor.")
        aside = None
        try:
            if path.exists():
                aside = storage.set_aside(path)
            storage.write_text(path, text)
        except OSError:
            if aside and not path.exists():
                aside.rename(path)
            raise WorkspaceError(f"{name} could not be recovered. Close any program that has it open and try again.")
    if name == "tracker.json":
        recorded = {r.get("id") for r in tracker.records(ws) or []}
        gone = sorted(set(_submissions([ws.approvals_path])) - recorded)
        if gone:
            note += f" Submitted but missing from this history, record them again by hand: {', '.join(gone)}."
    moved = ws.relative(aside) if aside else ""
    return {"moved_to": moved, "restored_from": since,
            "message": f"{name} recovered. {note}" + (f" The damaged file is now {moved}." if moved else "")}
