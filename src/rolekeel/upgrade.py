"""Taking over a data folder written by an earlier Rolekeel (the 0.1 script package): safety copy first, then one stamp.

Rules, in this order:
1. Nothing is written into the old folder until a copy of all of it has been made and checked file by file.
2. The copy is one ordinary .zip file (SHA-256 of every file listed inside it) outside the data folder.
3. The only change to the old folder is the small file workspace.json, written in one step: it gets the keys
   "format", "upgraded_at" and "upgrade_backup". No record is rewritten, renamed or moved. Everything is read again
   afterwards and compared with what was read before; a difference puts the old workspace.json back.
4. An interrupted run changes nothing that matters: the stamp is the last step and is written in one step.

A short log of what happened lives next to the settings (never inside the data folder).
"""
import hashlib
import json
import os
import shutil
import time
import zipfile
from datetime import datetime, timezone
from pathlib import Path

from . import sandbox, settings, storage
from .schema import WorkspaceError

FORMAT = 2  # 1: 0.1 (workspace.json without "format"); 2: this version
MANIFEST = "rolekeel-backup.json"  # the name datafolder.restore() requires
LOG = "upgrade-log.json"

BACK_TO_OLD = ("If you go back to Rolekeel 0.1.0: it still reads this folder as long as you only looked at things here. "
               "Once you have saved changes with this version (a profile, facts, approvals, vacancies), 0.1.0 may refuse "
               "some files. To go back safely, restore the safety copy into a new folder (Your data, Restore a backup, "
               "or rolekeel data --restore) and use that folder with 0.1.0.")


class UpgradeBlocked(WorkspaceError):
    """The data was not opened, and nothing was changed, because it could not be copied safely first."""


# ---------------------------------------------------------------------------------------------------------- reading
def marker(root):
    """-> the parsed workspace.json, or None when the folder has none. A damaged one is an error, not "no marker"."""
    path = Path(root) / "workspace.json"
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except ValueError:
        raise WorkspaceError("workspace.json is damaged, so the data folder was not changed. Open Rolekeel and choose "
                             "Recover, or restore a backup.")
    if not isinstance(data, dict):
        raise WorkspaceError("workspace.json is damaged, so the data folder was not changed.")
    return data


def format_of(data):
    value = data.get("format")
    return value if isinstance(value, int) and not isinstance(value, bool) and value > 0 else 1


def state(root):
    """"none" (no workspace there) | "old" (written by 0.1) | "current" | "newer" (written by a later Rolekeel)."""
    data = marker(root)
    if data is None:
        return "none"
    found = format_of(data)
    return "current" if found == FORMAT else "old" if found < FORMAT else "newer"


def needs_upgrade(root):
    try:
        return state(root) == "old"
    except (OSError, WorkspaceError):
        return False


def _kept(name):
    """Not Rolekeel's own lock files (tracker.json.lock ...), which hold nothing; a document that happens to end in
    .lock is kept."""
    return not name.endswith((".json.lock", ".jsonl.lock", ".toml.lock")) and not storage.is_temporary(name)


def _hash(path):
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def snapshot(root):
    """-> ({relative path: sha256}, [empty or not, every sub-folder], bytes). Reads only. A file or folder that cannot be
    read raises UpgradeBlocked: a copy that would miss it is no safety copy."""
    root = Path(root)
    files, folders, size, problems = {}, [], 0, []

    def refused(error):
        problems.append(f"{error.filename}: {error.strerror or error}")

    for here, names, found in os.walk(root, onerror=refused):
        names.sort()
        for name in names:
            path = Path(here) / name
            if not path.is_symlink():
                folders.append(path.relative_to(root).as_posix())
        for name in sorted(found):
            path = Path(here) / name
            if path.is_symlink() or not _kept(name):
                continue
            try:
                files[path.relative_to(root).as_posix()] = _hash(path)
                size += path.stat().st_size
            except OSError as error:
                problems.append(f"{path.name}: {error.strerror or error}")
    if problems:
        raise UpgradeBlocked("Rolekeel could not read all of your data folder, so it made no copy and changed nothing: "
                             + "; ".join(problems[:3]) + ("..." if len(problems) > 3 else ""))
    return files, folders, size


# ---------------------------------------------------------------------------------------------------------- the copy
def backup_places(root):
    """Where the safety copy may go, best first: next to the settings, then beside the data folder."""
    root = Path(root).resolve()
    places = [settings.folder() / "backups"]
    if root.parent != root:
        places.append(root.parent / "Rolekeel backups")
    return [p for p in places if not _inside(p.resolve(), root)]


def _inside(path, other):
    return path == other or other in path.parents


def _existing(path):
    return next(p for p in (path, *path.parents) if p.exists())


def _name(now=None):
    return f"rolekeel-backup-before-0.2-{(now or datetime.now()):%Y-%m-%d-%H%M%S}.zip"


def verify(archive_path, files, folders, root):
    """The copy against the data folder as it is now: same names, same bytes (SHA-256), same empty folders, and the
    manifest inside agrees. Raises UpgradeBlocked."""
    try:
        with zipfile.ZipFile(archive_path) as archive:
            if archive.testzip() is not None:
                raise UpgradeBlocked("The safety copy did not verify.")
            inside = {e.filename: e for e in archive.infolist()}
            listed = json.loads(archive.read(MANIFEST).decode("utf-8")).get("sha256", {})
            for name, wanted in files.items():
                digest = hashlib.sha256()
                with archive.open(inside[name]) as handle:
                    for block in iter(lambda: handle.read(1 << 20), b""):
                        digest.update(block)
                if digest.hexdigest() != wanted or listed.get(name) != wanted:
                    raise UpgradeBlocked(f"{name} was not copied correctly.")
            if {n for n in inside if not n.endswith("/") and n != MANIFEST} != set(files):
                raise UpgradeBlocked("The safety copy holds a different set of files.")
            if {n[:-1] for n in inside if n.endswith("/")} != set(folders):
                raise UpgradeBlocked("The safety copy holds a different set of folders.")
    except (OSError, KeyError, ValueError, zipfile.BadZipFile) as error:
        raise UpgradeBlocked(f"The safety copy could not be checked: {error}")
    for name, wanted in files.items():  # and the data did not change while it was being copied
        if _hash(Path(root) / name) != wanted:
            raise UpgradeBlocked(f"{name} changed while it was being copied. Close other programs that use your "
                                 "data and start Rolekeel again.")


def _write_copy(root, files, folders, folder):
    """-> the checked copy's path. The file only gets its real name after it verified; a failure removes only what this
    call made."""
    folder.mkdir(parents=True, exist_ok=True)
    final = folder / _name()
    number = 1
    while final.exists():
        number += 1
        final = folder / _name().replace(".zip", f"-{number}.zip")
    partial = final.with_suffix(".zip.partial")
    try:
        with zipfile.ZipFile(partial, "x", zipfile.ZIP_DEFLATED, strict_timestamps=False) as archive:
            for name in folders:
                archive.writestr(name + "/", b"")
            for name in files:
                archive.write(Path(root) / name, name)
            archive.writestr(MANIFEST, json.dumps({"schema": 1, "files": len(files), "made_by": "rolekeel upgrade",
                                                   "sha256": files}, indent=1))
        verify(partial, files, folders, root)
        os.replace(partial, final)
    except (OSError, UpgradeBlocked) as error:
        partial.unlink(missing_ok=True)
        if isinstance(error, UpgradeBlocked):
            raise
        raise UpgradeBlocked(f"The safety copy could not be written: {error.strerror or error}")
    return final


def earlier_copy(root, files, folders):
    """A copy made by an earlier, unfinished run that still matches the data exactly (checked again now), else None.
    Starting again and again, for example from a folder that refuses the version mark, must not pile up copies."""
    for run_ in reversed(history()):
        path = Path(str(run_.get("backup") or "")) if isinstance(run_, dict) and run_.get("root") == str(root) else None
        if path and path.is_file():
            try:
                verify(path, files, folders, root)
                return path
            except UpgradeBlocked:
                continue
    return None


def make_copy(root, files, folders, size):
    """Try each place in turn. -> the path of the verified copy."""
    last = None
    for place in backup_places(root):
        try:
            sandbox.check(place, "The backup folder")
            where = _existing(place)
            if shutil.disk_usage(where).free < size * 1.1 + 50_000_000:
                last = UpgradeBlocked(f"There is not enough free space on the drive of {place}.")
                continue
            return _write_copy(root, files, folders, place)
        except WorkspaceError as error:  # includes UpgradeBlocked and a place the sandbox refuses
            last = error
        except OSError as error:
            last = UpgradeBlocked(f"{place}: {error.strerror or error}")
    raise UpgradeBlocked(f"{last}\nYour data was not opened and nothing was changed.")


# ---------------------------------------------------------------------------------------------------------- the log
def _log_path():
    return settings.folder() / LOG


def history():
    try:
        data = json.loads(_log_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    return data if isinstance(data, list) else []


def _note(entry):
    """Keep one entry per run; the log is a convenience, so a failure to write it never stops an upgrade."""
    try:
        runs = [r for r in history() if isinstance(r, dict) and r.get("id") != entry["id"]][-19:]
        storage.write_json(_log_path(), [*runs, entry])
    except (OSError, WorkspaceError, ValueError):
        pass


def _checkpoint(name):
    """A pause for the tests (sandbox only), so that a run can be killed at a known step."""
    if sandbox.active() and os.environ.get("ROLEKEEL_UPGRADE_PAUSE") == name:
        time.sleep(float(os.environ.get("ROLEKEEL_UPGRADE_PAUSE_SECONDS", "120")))


# ---------------------------------------------------------------------------------------------------------- the run
def preview(root):
    """What would happen, from reading only -> {"state", "files", "bytes"}."""
    kind = state(root)
    if kind != "old":
        return {"state": kind, "files": 0, "bytes": 0}
    files, _, size = snapshot(root)
    return {"state": kind, "files": len(files), "bytes": size}


def pending_approvals(root):
    """The vacancies approved in the old data whose sending was never recorded. Reads only."""
    approved, sent = [], set()
    try:
        lines = (Path(root) / "approvals.jsonl").read_text(encoding="utf-8-sig").splitlines()
    except (OSError, ValueError):
        return []
    for line in lines:
        try:
            record = json.loads(line)
        except ValueError:
            continue
        if isinstance(record, dict) and isinstance(record.get("vacancy"), str):
            if record.get("kind") == "approval" and record["vacancy"] not in approved:
                approved.append(record["vacancy"])
            elif record.get("kind") == "submitted":
                sent.add(record["vacancy"])
    return [v for v in approved if v not in sent]


def notice(result):
    if result["status"] == "upgraded":
        waiting = result.get("pending") or []
        again = (f" You had approved {len(waiting)} application(s) that were not yet recorded as sent ({', '.join(waiting[:5])}"
                 f"{'...' if len(waiting) > 5 else ''}). The approval is kept in your history, but this version checks the "
                 "package more strictly, so it may need to be approved again: open each one before you send it." if waiting else "")
        return (f"Your data from an earlier version of Rolekeel ({result['files']} files in {result['root']}) was taken "
                f"over. Before anything was changed, Rolekeel saved a checked copy of all of it as {result['backup']}. "
                "Your records were not rewritten, moved or deleted; the folder only got a version mark." + again + " " + BACK_TO_OLD)
    if result["status"] == "damaged" and result.get("backup"):
        return (f"workspace.json in {result['root']} is damaged, so Rolekeel cannot tell which version wrote this data. "
                f"Nothing in the folder was changed; a checked copy of all of it ({result['files']} files) is in "
                f"{result['backup']}. Use Recover on the next screen, or restore that copy.")
    if result["status"] == "unchanged":
        return (f"Your data from an earlier version of Rolekeel is in {result['root']}, and a checked copy of it is in "
                f"{result['backup']}. The version mark could not be written ({result['reason']}), so the folder is "
                "unchanged. What can be read is shown; nothing can be saved until this is solved.")
    return ""


def _copy_only(root):
    """The folder is Rolekeel's but its workspace.json cannot be read. Recovering writes to it, so the checked copy comes
    first; the folder itself is not changed."""
    root = Path(root)
    run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%f")
    entry = {"id": run_id, "root": str(root), "state": "started", "version": _version(), "damaged_mark": True}
    _note(entry)
    try:
        files, folders, size = snapshot(root)
        copy = earlier_copy(root, files, folders) or make_copy(root, files, folders, size)
    except UpgradeBlocked as error:
        _note({**entry, "state": "blocked", "reason": str(error)})
        raise
    _note({**entry, "state": "copied-only", "backup": str(copy), "files": len(files)})
    return {"status": "damaged", "root": str(root), "backup": str(copy), "files": len(files)}


def run(root, now=None):
    """Make the data folder current. -> {"status": "current"|"none"|"damaged"|"upgraded"|"unchanged", ...}.

    Raises UpgradeBlocked when the data could not be copied safely (nothing has been changed then) and WorkspaceError
    for a folder from a later Rolekeel. A damaged workspace.json is left alone ("damaged")."""
    root = Path(root)
    try:
        kind = state(root)
    except WorkspaceError:  # a damaged workspace.json: the format is unknown, so no stamp; a copy is still made first
        return _copy_only(root)
    if kind in ("none", "current"):
        return {"status": kind, "root": str(root)}
    if kind == "newer":
        raise WorkspaceError("This data folder was written by a later version of Rolekeel. Update Rolekeel; nothing "
                             "was changed.")
    run_id = (now or datetime.now(timezone.utc)).strftime("%Y%m%dT%H%M%S%f")
    entry = {"id": run_id, "root": str(root), "state": "started", "version": _version()}
    _note(entry)
    original = (root / "workspace.json").read_bytes()
    pending = pending_approvals(root)
    try:
        files, folders, size = snapshot(root)
        copy = earlier_copy(root, files, folders) or make_copy(root, files, folders, size)
    except UpgradeBlocked as error:
        _note({**entry, "state": "blocked", "reason": str(error)})
        raise
    _note({**entry, "state": "backup-verified", "backup": str(copy), "files": len(files)})
    _checkpoint("after-backup")
    stamped = {**json.loads(original.decode("utf-8-sig")), "format": FORMAT,
               "upgraded_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "upgrade_backup": copy.name}
    try:
        storage._replace(root / "workspace.json", json.dumps(stamped, indent=2, ensure_ascii=False) + "\n")  # the only write
    except OSError as error:
        _note({**entry, "state": "unchanged", "backup": str(copy), "reason": str(error)})
        return {"status": "unchanged", "root": str(root), "backup": str(copy), "files": len(files),
                "reason": getattr(error, "strerror", None) or str(error)}
    _checkpoint("after-marker")
    after, after_folders, _ = snapshot(root)
    changed = [n for n in {*files, *after} if n != "workspace.json" and files.get(n) != after.get(n)]
    if changed or after_folders != folders:
        storage._replace(root / "workspace.json", original.decode("utf-8-sig"))  # put the old one back
        _note({**entry, "state": "reverted", "backup": str(copy)})
        raise UpgradeBlocked("Something changed in your data folder during the upgrade, so the version mark was taken "
                             "back. Your safety copy is kept. Nothing was lost.")
    _note({**entry, "state": "done", "backup": str(copy), "files": len(files)})
    return {"status": "upgraded", "root": str(root), "backup": str(copy), "files": len(files), "pending": pending}


NOTICES = []  # what this run did to old data, for the window's banner and the command line


def take_over(root):
    """For every way of starting that has no question to ask: copy, stamp, remember the notice. -> the result."""
    import sys
    result = run(root)
    text = notice(result)
    if text and text not in NOTICES:
        NOTICES.append(text)
        try:
            print(text, file=sys.stderr)
        except (OSError, ValueError, AttributeError):
            pass
    return result


def _version():
    from . import __version__
    return __version__
