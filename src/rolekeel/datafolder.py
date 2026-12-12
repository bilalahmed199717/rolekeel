"""Choose, move, back up, restore and export the folder that holds your data.

Rules: nothing is ever deleted or overwritten. A move copies, checks every file and only then switches; the old folder
stays as it was. A restore always goes into a new folder.
"""
import csv
import hashlib
import io
import json
import os
import shutil
import sys
import zipfile
import zlib
from datetime import datetime
from pathlib import Path

from . import cache, sandbox, settings, storage, tracker, upgrade
from .schema import WorkspaceError
from .workspace import Workspace, source_checkout_above

_TEMPORARY = (".lock",)
_MANIFEST = "rolekeel-backup.json"
_LONGEST_FOLDER = 180  # Windows limits whole paths to 260 characters unless long paths are switched on


def program_folder():
    """Where the program itself is installed; data must not go there, an upgrade or removal would touch it."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent


def _inside(path, other):
    return path == other or other in path.parents


def check_folder(text, current=None):
    """-> the resolved folder, or WorkspaceError saying in plain words why it cannot hold data."""
    raw = str(text or "").strip().strip('"')
    if not raw or not Path(raw).expanduser().is_absolute() or any(c in raw for c in '<>|?*\0'):
        raise WorkspaceError("Choose a full folder path, for example D:\\Rolekeel data.")
    path = Path(raw).expanduser().resolve()
    if path.parent == path:
        raise WorkspaceError("Choose a folder, not a whole drive.")
    if len(str(path)) > _LONGEST_FOLDER:
        raise WorkspaceError("That folder path is too long for Windows. Choose a shorter one.")
    sandbox.check(path, "That folder")  # before anything in or above it is looked at
    if path.exists() and not path.is_dir():
        raise WorkspaceError("That is a file, not a folder.")
    if source_checkout_above(path):
        raise WorkspaceError("That is inside the Rolekeel source code; your data could be published by accident.")
    if _inside(path, program_folder()):
        raise WorkspaceError("That is the program's own folder. An update or removal would touch your data.")
    local = os.environ.get("LOCALAPPDATA")
    if local and _inside(path, (Path(local) / "Rolekeel").resolve()):
        raise WorkspaceError("That is Rolekeel's own cache folder; removing the program deletes it.")
    for system in ("WINDIR", "PROGRAMFILES", "PROGRAMFILES(X86)"):
        if os.environ.get(system) and _inside(path, Path(os.environ[system]).resolve()):
            raise WorkspaceError("That is a Windows system folder.")
    if current is not None:
        current = Path(current).resolve()
        if path == current:
            raise WorkspaceError("Your data is already in that folder.")
        if _inside(path, current) or _inside(current, path):
            raise WorkspaceError("The new folder must not be inside the old one, or contain it.")
    return path


def is_workspace(path):
    """Does the folder hold Rolekeel data? A folder that refuses to be looked into raises OSError, which is not "no"."""
    return (Path(path) / "workspace.json").is_file()


def _check_writable(path):
    existing = next((p for p in (path, *path.parents) if p.exists()), None)
    if existing is None:
        raise WorkspaceError("That drive is not there.")
    probe = existing / f".rolekeel-write-test-{os.getpid()}"
    try:
        probe.write_bytes(b"x")
        probe.unlink()
    except OSError as error:
        raise storage.not_writable(existing, error)
    return existing


def _files(root):
    for path in sorted(Path(root).rglob("*")):
        if path.is_file() and not path.is_symlink() and path.suffix not in _TEMPORARY and not storage.is_temporary(path.name):
            yield path, path.relative_to(root).as_posix()


def _hash(path):
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def _refuse_override():
    """A move or restore saves a setting; ROLEKEEL_HOME would silently take precedence over it at the next start."""
    chosen = os.environ.get("ROLEKEEL_HOME")
    if chosen:
        raise WorkspaceError(f"The environment variable ROLEKEEL_HOME is set to {chosen} and decides the data folder. "
                             "Remove it, start Rolekeel again, and then change the folder.")


class _Hashing:
    """A file being read, whose bytes are also fed to a hash."""

    def __init__(self, handle, digest):
        self.handle, self.digest = handle, digest

    def read(self, size=-1):
        block = self.handle.read(size)
        self.digest.update(block)
        return block


def _undo(files, folders):
    """Take away what a failed move or restore created, and nothing else, so that it can be tried again."""
    for path in reversed(files):
        path.unlink(missing_ok=True)
    for folder in sorted(set(folders), key=lambda p: len(p.parts), reverse=True):
        try:
            folder.rmdir()  # only when empty
        except OSError:
            pass


def _make(folder, made):
    """mkdir -p that remembers which folders it created."""
    missing = [p for p in (folder, *folder.parents) if not p.exists()]
    folder.mkdir(parents=True, exist_ok=True)
    made.extend(missing)


def preview(ws, text):
    """What choosing this folder would do. Changes nothing."""
    _refuse_override()
    target = check_folder(text, ws.root)
    # data of an earlier version is not written to, not even a test file, before the checked copy of it
    existing = _check_writable(target) if not (is_workspace(target) and upgrade.needs_upgrade(target)) else target
    try:
        os.listdir(ws.root)
        files = list(_files(ws.root))
        size = sum(p.stat().st_size for p, _ in files)
    except OSError:  # the old folder refuses to be read: there is nothing to copy from it
        files, size = [], 0
        unreadable = True
    else:
        unreadable = False
    if is_workspace(target):
        action = "use"  # it already holds Rolekeel data: switch to it, copy nothing
    elif target.exists() and any(target.iterdir()):
        raise WorkspaceError("That folder has other files in it. Choose an empty or new folder.")
    elif unreadable:
        action = "new"  # an empty data folder; the old one is not touched
    else:
        action = "move"
        if shutil.disk_usage(existing).free < size * 1.2 + 50_000_000:
            raise WorkspaceError("There is not enough free space on that drive.")
    return {"action": action, "from": str(ws.root), "to": str(target), "files": len(files), "bytes": size}


def switch(ws, text):
    """Move the data (copy, verify, switch) or switch to a folder that already holds Rolekeel data.
    -> the opened workspace. The old folder is left exactly as it was."""
    plan = preview(ws, text)
    target = Path(plan["to"])
    if plan["action"] == "new":
        new = Workspace.create(target)
        settings.save(workspace=new.root)
        return new
    if plan["action"] == "move":
        files, folders = [], []
        try:
            _make(target, folders)
            for source, name in _files(ws.root):
                copy = target / name
                _make(copy.parent, folders)
                if copy.exists():
                    raise WorkspaceError(f"{name} appeared in the new folder while copying; nothing was switched.")
                files.append(copy)
                shutil.copy2(source, copy)
                if _hash(source) != _hash(copy):
                    raise WorkspaceError(f"{name} did not copy correctly; nothing was switched.")
            for source in ws.root.rglob("*"):  # empty folders such as documents/<job> belong to the layout too
                if source.is_dir():
                    _make(target / source.relative_to(ws.root), folders)
        except (OSError, WorkspaceError) as error:
            _undo(files, folders)
            if isinstance(error, WorkspaceError):
                raise
            raise WorkspaceError(f"The data could not be copied, so nothing was switched: {error}")
    new = Workspace.open(target, upgrade_old=True)  # chosen in the window: older data is copied first, then stamped
    settings.save(workspace=new.root)
    return new


def start_at(text):
    """The installer's choice: use the data that is there, or create an empty data folder."""
    path = check_folder(text)
    if not (is_workspace(path) and upgrade.needs_upgrade(path)):
        _check_writable(path)  # data of an earlier version is not written to, not even a test file, before its copy
    # data of an earlier version is only named here; the first start of the program takes it over, after asking
    ws = Workspace.open(path, upgrade_old=False) if is_workspace(path) else Workspace.create(path)
    settings.save(workspace=ws.root)
    return ws


def _stamped(folder, stem, suffix, now=None):
    """A file name that does not exist yet; nothing is overwritten."""
    base = f"{stem}-{(now or datetime.now()):%Y-%m-%d-%H%M%S}"
    path, number = Path(folder) / f"{base}{suffix}", 1
    while path.exists():
        number += 1
        path = Path(folder) / f"{base}-{number}{suffix}"
    return path


def _documents():
    """The person's Documents folder (Windows may have moved it, for example into OneDrive); inside a test sandbox, a folder in it."""
    box = sandbox.root()
    if box is not None:
        return box / "Documents"
    if os.name == "nt":
        try:
            import ctypes
            from ctypes import wintypes
            guid = ctypes.create_string_buffer(16)
            ctypes.windll.ole32.CLSIDFromString("{FDD39AD0-238F-46AF-ADB4-6C85480369C7}", guid)
            out = ctypes.c_wchar_p()
            if ctypes.windll.shell32.SHGetKnownFolderPath(guid, 0, None, ctypes.byref(out)) == 0 and out.value:
                found = Path(out.value)
                ctypes.windll.ole32.CoTaskMemFree(out)
                return found
        except (AttributeError, OSError, ValueError):
            pass
    return Path.home() / "Documents"


def default_backup_folder():
    """Where a first backup goes when nothing else was chosen: Documents\\Rolekeel backups. Only named here; made when a backup is written."""
    return _documents() / "Rolekeel backups"


def default_restore_folder(ws, now=None):
    """A new folder beside the current data folder for a restore when none was chosen; one that does not exist yet."""
    base = f"{ws.root.name}-restored-{(now or datetime.now()):%Y-%m-%d}"
    path, number = ws.root.parent / base, 1
    while path.exists():
        number += 1
        path = ws.root.parent / f"{base}-{number}"
    return path


def check_backup_folder(ws, destination):
    folder = check_folder(destination)
    if _inside(folder, ws.root.resolve()):
        raise WorkspaceError("Keep backups outside the data folder.")
    return folder


def backup(ws, destination):
    """One zip of everything in the data folder -> its path."""
    folder = check_backup_folder(ws, destination)
    _check_writable(folder)
    folder.mkdir(parents=True, exist_ok=True)
    target = _stamped(folder, "rolekeel-backup", ".zip")
    try:
        # strict_timestamps=False: a file dated before 1980 is stored, not refused
        with zipfile.ZipFile(target, "x", zipfile.ZIP_DEFLATED, strict_timestamps=False) as archive:
            names = []
            for path, name in _files(ws.root):
                if name.startswith(cache.FOLDER + "/"):
                    continue  # rebuilt when needed
                archive.write(path, name)
                names.append(name)
            archive.writestr(_MANIFEST, f'{{"schema": 1, "files": {len(names)}}}')
        with zipfile.ZipFile(target) as archive:
            if archive.testzip() is not None:
                raise WorkspaceError("The backup did not verify.")
    except (OSError, ValueError, zipfile.BadZipFile) as error:
        target.unlink(missing_ok=True)  # only the half-written file this call created
        raise WorkspaceError(f"The backup could not be written: {error}")
    return target


DAMAGED_BACKUP = ("This looks like a Rolekeel backup, but the file is damaged: it is incomplete or was changed after it "
                  "was saved (for example a download or copy that stopped early). Copy it again from where you kept it, "
                  "or choose an earlier backup. Nothing was changed.")


def check_backup_file(archive_path):
    """Refuse early a file that is not a zip (a PDF, a picture ...), before anything else is asked of it."""
    sandbox.check(archive_path, "That backup file")
    try:
        with open(archive_path, "rb") as handle:
            signature = handle.read(4)
    except OSError as error:
        raise WorkspaceError(f"That backup file could not be read: {error.strerror or error}")
    if signature not in (b"PK\x03\x04", b"PK\x05\x06"):
        raise WorkspaceError("That is not a Rolekeel backup. Choose the .zip file that Rolekeel saved "
                             "(its name starts with rolekeel-backup).")
    try:
        with zipfile.ZipFile(archive_path) as archive:
            names = set(archive.namelist())
    except OSError as error:
        raise WorkspaceError(f"That backup file could not be read: {error.strerror or error}")
    except (zipfile.BadZipFile, ValueError, EOFError, NotImplementedError, zlib.error):
        raise WorkspaceError(DAMAGED_BACKUP)
    if _MANIFEST not in names or "workspace.json" not in names:
        raise WorkspaceError("That .zip file is not a Rolekeel backup: it is a different kind of archive. Choose the file "
                             "Rolekeel saved (its name starts with rolekeel-backup).")


def unpack(archive_path, destination, current=None):
    """Unpack a backup into a new or empty folder, every file checked against the hash the backup lists for it, and
    nothing else: the folder is not opened, not stamped, no setting is changed -> the folder. A failure removes only
    what this call made."""
    check_backup_file(archive_path)
    target = check_folder(destination, current)
    if target.exists() and any(target.iterdir()):
        raise WorkspaceError("Restore into an empty or new folder, so nothing is overwritten.")
    existing = _check_writable(target)
    files, folders = [], []
    try:
        with zipfile.ZipFile(archive_path) as archive:
            entries = archive.infolist()
            names = [e.filename for e in entries]
            if _MANIFEST not in names or "workspace.json" not in names:
                raise WorkspaceError("That file is not a Rolekeel backup.")
            if sum(e.file_size for e in entries) > shutil.disk_usage(existing).free * 0.9:
                raise WorkspaceError("The backup is too large for that drive.")
            for name in names:
                parts = name.replace("\\", "/").split("/")
                if name.startswith(("/", "\\")) or ".." in parts or ":" in name:
                    raise WorkspaceError("The backup holds an unsafe file name and was not restored.")
            _make(target, folders)
            try:  # a backup that lists a hash for every file is checked against it
                wanted = json.loads(archive.read(_MANIFEST).decode("utf-8")).get("sha256") or {}
            except ValueError:
                wanted = {}
            for entry in entries:
                if entry.filename == _MANIFEST:
                    continue
                if entry.is_dir():
                    _make(target / entry.filename.rstrip("/"), folders)  # an empty folder belongs to the layout
                    continue
                out = target / entry.filename
                _make(out.parent, folders)
                files.append(out)
                digest = hashlib.sha256()
                with archive.open(entry) as source, open(out, "xb") as sink:
                    shutil.copyfileobj(_Hashing(source, digest), sink)
                if entry.filename in wanted and wanted[entry.filename] != digest.hexdigest():
                    raise WorkspaceError(f"{entry.filename} in the backup is damaged. Nothing was restored.")
            if wanted and set(wanted) - set(names):
                raise WorkspaceError("The backup is missing files it lists. Nothing was restored.")
    except (zipfile.BadZipFile, EOFError, zlib.error):
        _undo(files, folders)
        raise WorkspaceError(DAMAGED_BACKUP)
    except (OSError, ValueError, WorkspaceError) as error:
        _undo(files, folders)
        if isinstance(error, WorkspaceError) and not isinstance(error, OSError):
            raise
        raise WorkspaceError(f"The backup could not be restored: {error}")
    return target


def restore(archive_path, destination, current=None):
    """Unpack a backup into a new or empty folder and switch to it -> the opened workspace. Asked for by the person
    (window or `data --restore`), so a backup of older data is taken over as usual: copied first, then stamped."""
    _refuse_override()
    target = unpack(archive_path, destination, current)
    for name in ("vacancies", "documents", "assessments", "prompts"):
        (target / name).mkdir(exist_ok=True)
    ws = Workspace.open(target, upgrade_old=True)
    settings.save(workspace=ws.root)
    return ws


def _cell(value):
    """Keep a spreadsheet from running text that came from a job posting as a formula."""
    text = str(value or "")
    return "'" + text if text[:1] in ("=", "+", "-", "@", "\t", "\r") else text


def export_history(ws, destination):
    """The application records as a spreadsheet file -> its path."""
    folder = check_folder(destination)
    _check_writable(folder)
    folder.mkdir(parents=True, exist_ok=True)
    records = tracker.records(ws)
    if records is None:
        raise WorkspaceError("The tracker file is unreadable.")
    columns = ("company", "title", "status", "applied_on", "location", "url", "source", "cv_variant", "note")
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(columns)
    for record in records:
        row = {**record, "applied_on": tracker.applied_date(record)}
        writer.writerow([_cell(row.get(c)) for c in columns])
    target = _stamped(folder, "rolekeel-applications", ".csv")
    with open(target, "x", encoding="utf-8-sig", newline="") as handle:
        handle.write(out.getvalue())
    return target


def copy_out(ws, vacancy_id, name, destination, replace=False):
    """A copy of one application document under the chosen name -> its path.

    `replace`: the person has just agreed to replace an existing file (the operating system's save dialog asks). A file
    inside the data folder is never replaced."""
    ws.vacancy(vacancy_id)
    source = ws.documents / vacancy_id / Path(str(name)).name
    if not source.is_file():
        raise WorkspaceError("That document is not there.")
    target = sandbox.check(destination, "That file")
    if target.parent.parent != target.parent:  # the top of a drive is a fine place for a file
        check_folder(target.parent)
    if target.exists() and (not replace or _inside(target, ws.root.resolve())):
        raise WorkspaceError(f"{target.name} already exists there. Choose another name.")
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        with open(source, "rb") as handle, open(target, "wb" if replace else "xb") as sink:
            shutil.copyfileobj(handle, sink)
    except OSError as error:
        raise WorkspaceError(f"The copy could not be saved: {error}")
    return target
