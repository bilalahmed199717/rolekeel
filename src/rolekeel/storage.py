"""Safe local storage: an exclusive file lock and atomic writes.

The destination is never opened for writing: data goes to a temporary file in the same folder, is read back, and then
replaces the destination in one step. A crash can never leave a half-written tracker.
"""
import contextlib
import json
import os
import random
import re
import time
import threading
import tomllib
from datetime import date, datetime
from pathlib import Path
from xml.etree import ElementTree
from xml.parsers import expat

from .schema import WorkspaceError


def parse_xml(data):
    """XML from an untrusted source. A document type declaration, in any encoding, is refused: that is where entity
    tricks live. Raises ValueError."""
    def refuse(*_):
        raise ValueError("it declares a document type, which is refused")

    guard = expat.ParserCreate()
    guard.StartDoctypeDeclHandler = refuse
    try:
        guard.Parse(data, True)
        return ElementTree.fromstring(data)
    except (expat.ExpatError, ElementTree.ParseError, LookupError):
        raise ValueError("it is not readable XML")


class NotWritable(WorkspaceError, OSError):
    """The data folder refuses a write. The text says where and why, and what to do. Also an OSError, so callers that
    already treat a failed write as one keep working."""
    folder = reason = ""


def _reason(error):
    return (getattr(error, "reason", None) or getattr(error, "strerror", None) or str(error)
            or type(error).__name__).rstrip(". ")


def folder_message(folder, error):
    """The one message for a data folder that refuses reading or writing: its real path, the reason, what to do."""
    return (f"Rolekeel cannot write to the data folder {folder}: {_reason(error)}. "
            "Choose another folder or fix its permissions.")


def not_writable(folder, error):
    caught = NotWritable(folder_message(folder, error))
    caught.folder, caught.reason = str(folder), _reason(error)
    return caught


# What was last found out about each data folder: "" = usable, else the message. A probe makes one small file and
# removes it again; it runs when a window starts, again at most every PROBE_EVERY seconds, and at every look while the
# folder is known to be refusing. Opening a screen itself writes nothing.
_FOLDER = {}
_PROBED = {}
PROBE_EVERY = 20.0
_MISSING = (FileNotFoundError, NotADirectoryError)


def is_folder_error(error):
    """A refusal of the operating system (not a message that Rolekeel wrote itself, which has no error number)."""
    return isinstance(error, NotWritable) or (isinstance(error, OSError) and error.errno is not None
                                              and not isinstance(error, _MISSING))


def require_readable(root):
    """Raises NotWritable when the data folder cannot be listed: nothing in it can be shown then."""
    try:
        os.listdir(root)
    except _MISSING:
        return
    except OSError as error:
        _FOLDER[str(root)] = folder_message(root, error)
        raise not_writable(root, error)


def folder_problem(root):
    """-> "" when the data folder can be written, else the message for the person."""
    key = str(root)
    if _FOLDER.get(key) == "" and time.monotonic() - _PROBED.get(key, 0) < PROBE_EVERY:
        return ""
    _PROBED[key] = time.monotonic()
    try:
        require_readable(root)
        fd, probe = _temp_file(root, ".rolekeel-write-test.")
        os.close(fd)
        os.unlink(probe)
    except NotWritable as error:
        _FOLDER[key] = str(error)
        return str(error)
    except OSError as error:
        _FOLDER[key] = folder_message(root, error)
        return _FOLDER[key]
    _FOLDER[key] = ""
    return ""


def describe(root, error):
    """The words for any error: a folder that refuses becomes the one clear message (and is remembered as refusing);
    anything else is its own text."""
    if is_folder_error(error):
        _FOLDER[str(root)] = folder_message(root, error)
        return _FOLDER[str(root)]
    return str(error)


# the names of the temporary files this module makes: <file>.<8 random characters>.tmp
_ALPHABET = "abcdefghijklmnopqrstuvwxyz0123456789_"
_OURS = re.compile(r"\.[a-z0-9_]{8}\.tmp$")
TRIES, PAUSE = 5, 0.05  # a folder that refuses is asked a few times, not for ever


def is_temporary(name):
    return bool(_OURS.search(str(name)))


def _temp_file(folder, prefix):
    """-> (open descriptor, path) of a new, empty temporary file in `folder`. Unlike tempfile.mkstemp, which on Windows
    keeps trying up to 10000 names when a folder refuses writing, this gives up after a few tries."""
    flags = os.O_CREAT | os.O_EXCL | os.O_WRONLY | getattr(os, "O_BINARY", 0) | getattr(os, "O_NOINHERIT", 0)
    refused = 0
    while True:
        path = os.path.join(str(folder), prefix + "".join(random.choices(_ALPHABET, k=8)) + ".tmp")
        try:
            return os.open(path, flags, 0o600), path
        except FileExistsError:  # a name that is taken: another one
            refused += 1
            error = "too many temporary files are in the way"
        except OSError as caught:
            refused += 1
            error = caught
        if refused >= TRIES:
            raise not_writable(folder, error)
        time.sleep(PAUSE)


def _os_lock(handle):
    handle.seek(0)
    if os.name == "nt":
        import msvcrt
        msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
    else:
        import fcntl
        fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)


def _os_unlock(handle):
    handle.seek(0)
    if os.name == "nt":
        import msvcrt
        msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
    else:
        import fcntl
        fcntl.flock(handle.fileno(), fcntl.LOCK_UN)


@contextlib.contextmanager
def locked(path, timeout=10.0):
    """Hold an exclusive OS lock for a read-check-write sequence on `path`. The OS frees it if the process dies."""
    lock_path = Path(str(path) + ".lock")
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    try:
        handle = open(lock_path, "a+b")
    except OSError as error:
        raise not_writable(lock_path.parent, error)
    with handle:
        deadline = time.monotonic() + timeout
        while True:
            try:
                _os_lock(handle)
                break
            except OSError:
                if time.monotonic() > deadline:
                    raise PermissionError(f"{Path(path).name} is busy; nothing was changed")
                time.sleep(0.02)
        try:
            yield
        finally:
            _os_unlock(handle)


def write_text(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    _before_write(path)
    _replace(path, text)
    _after_write(path)


def _replace(path, text):
    fd, tmp = _temp_file(path.parent, path.name + ".")
    try:
        try:
            with os.fdopen(fd, "w", encoding="utf-8", newline="") as handle:
                handle.write(text)
                handle.flush()
                os.fsync(handle.fileno())
            with open(tmp, encoding="utf-8", newline="") as handle:
                if handle.read() != text:
                    raise OSError(f"{path.name}: temporary file did not read back identically")
            os.replace(tmp, path)
        except OSError as error:
            raise not_writable(path.parent, error)
    finally:
        with contextlib.suppress(OSError):
            if os.path.exists(tmp):
                os.unlink(tmp)


def write_json(path, data):
    write_text(path, json.dumps(data, indent=2, ensure_ascii=False) + "\n")


_PARSED, _PARSED_LOCK, _PARSED_MOST = {}, threading.Lock(), 64


def stamp_of(path):
    """What identifies the file as it is now (a write always replaces it, so its stamp changes), or None."""
    try:
        found = os.stat(path)
    except OSError:
        return None
    return found.st_mtime_ns, found.st_size


def parsed(path, make, extra=()):
    """`make(path)` parsed once and kept until the file changes (or `extra`, e.g. the stamp of another file it depends
    on); a copy is returned, so that no caller can change what is kept. Errors are never kept."""
    import copy
    key = (str(path), stamp_of(path), tuple(extra))
    if key[1] is None:
        return make(path)
    with _PARSED_LOCK:
        if key in _PARSED:
            return copy.deepcopy(_PARSED[key])
    value = make(path)
    with _PARSED_LOCK:
        for old in [k for k in _PARSED if k[0] == key[0]]:
            del _PARSED[old]
        while len(_PARSED) >= _PARSED_MOST:
            del _PARSED[next(iter(_PARSED))]
        _PARSED[key] = copy.deepcopy(value)
    return value


def read_user_text(path):
    """Text a person wrote or saved. Errors name the file and say what to do."""
    try:
        return Path(path).read_text(encoding="utf-8-sig")
    except UnicodeDecodeError:
        raise ValueError(f"{Path(path).name} is not UTF-8 text. Save it as UTF-8 and try again.")


def read_json(path):
    try:
        return json.loads(read_user_text(path))
    except json.JSONDecodeError as error:
        raise ValueError(f"{Path(path).name} is not valid JSON ({error}). Inside a value, write line breaks as \\n "
                         'and quotes as \\".')


def append_jsonl(path, record):
    """Append one record. Callers hold `locked(path)` when the append depends on what they just read."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    _before_write(path)
    unfinished = path.is_file() and path.read_bytes()[-1:] not in (b"", b"\n")  # never glue two records together
    try:
        with open(path, "a", encoding="utf-8", newline="\n") as handle:
            handle.write(("\n" if unfinished else "") + json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n")
            handle.flush()
            os.fsync(handle.fileno())
    except OSError as error:
        raise not_writable(path.parent, error)
    _after_write(path)


def read_jsonl(path):
    path = Path(path)
    if not path.exists():
        return []
    records = []
    for number, line in enumerate(read_user_text(path).splitlines(), start=1):
        if not line.strip():
            continue
        try:
            records.append(json.loads(line))
            if not isinstance(records[-1], dict):
                raise json.JSONDecodeError("not a record", line, 0)
        except json.JSONDecodeError:
            raise ValueError(f"{path.name} is damaged at line {number}. Nothing was changed. Restore it from a backup.")
    return records


# ------------------------------------------------------------------------------------------ important records
# The records of a data folder that cannot be rebuilt. Each write keeps a copy of what was written
# (last-good/<name>) and, once a day, of what was there before (last-good/<name>.<day>, the newest KEPT).
# A damaged file is moved to damaged/ and never deleted.
COPIES, DAMAGED, KEPT = "last-good", "damaged", 5


def _tracker_shape(text):
    data = json.loads(text)
    return isinstance(data, list) and all(isinstance(r, dict) and isinstance(r.get("history", []), list) for r in data)


def _discovery_shape(text):
    data = json.loads(text)
    return isinstance(data, dict) and all(
        isinstance(data.get(k), dict) and all(isinstance(v, dict) for v in data[k].values())
        for k in ("vacancies", "sources"))


def _ledger_shape(text):
    return all(isinstance(json.loads(line), dict) for line in text.splitlines() if line.strip())


def _toml_shape(text):
    tomllib.loads(text)
    return True


def _object_shape(text, key=None):
    data = json.loads(text)
    return isinstance(data, dict) and (key is None or key in data)


IMPORTANT = {
    "tracker.json": _tracker_shape,
    "approvals.jsonl": _ledger_shape,
    "discovery.json": _discovery_shape,
    "app.json": _object_shape,
    "followups.json": _object_shape,
    "workspace.json": lambda text: _object_shape(text, "schema"),
    "profile.toml": lambda text: bool(text.strip()) and _toml_shape(text),
    "facts.toml": _toml_shape,
    "sources.toml": _toml_shape,
}


def healthy(name, data):
    """Are these bytes a readable record of the kind `name`? Meaning (a wrong setting) is not judged here."""
    try:
        return bool(IMPORTANT[name](data.decode("utf-8-sig")))
    except (ValueError, TypeError, RecursionError):
        return False


def _read(path):
    try:
        return path.read_bytes()
    except OSError:
        return None


def damaged(path):
    """-> "" when the important record at `path` is fine, else what is wrong with it, in words."""
    path = Path(path)
    mirror = _read(path.parent / COPIES / path.name)
    if not path.exists():
        # the history is made with the folder; a ledger that was there before must not just vanish
        lost = path.name == "tracker.json" or path.name == "approvals.jsonl" and mirror
        return "is missing" if lost else ""
    data = _read(path)
    if data is None:
        return "cannot be read"
    if not data and mirror:
        return "is empty (0 bytes)"
    if healthy(path.name, data):
        # the ledger only grows, so one that no longer starts with what was last written has lost entries
        cut = path.name == "approvals.jsonl" and mirror and not data.startswith(mirror.rstrip(b"\n"))
        return "has lost or changed entries" if cut else ""
    return "is damaged" if data else "is empty (0 bytes)"


def copies(path):
    """The readable earlier copies of an important record, the one to put back first."""
    path = Path(path)
    folder = path.parent / COPIES
    found = [folder / path.name, *sorted(folder.glob(path.name + ".2*"), reverse=True),
             path.with_name(path.name + ".bak")]
    if path.name == "tracker.json":  # written before an import or its undo
        found += sorted(path.parent.glob("tracker.before-*.json"), key=lambda p: p.stat().st_mtime, reverse=True)
    return [p for p in found if p.is_file() and (data := _read(p)) and healthy(path.name, data)]


def _aside_name(path):
    folder = path.parent / DAMAGED
    folder.mkdir(exist_ok=True)
    stem = f"{path.name}.{datetime.now():%Y%m%d-%H%M%S}"
    target, number = folder / stem, 1
    while target.exists():
        number += 1
        target = folder / f"{stem}-{number}"
    return target


def set_aside(path):
    """Move a file to damaged/ under a new name -> where it is now."""
    target = _aside_name(Path(path))
    Path(path).rename(target)
    return target


def _protected(path):
    return path.name in IMPORTANT and (path.parent / "workspace.json").is_file()


def _copy_bytes(target, data):
    target.parent.mkdir(exist_ok=True)
    fd, tmp = _temp_file(target.parent, target.name + ".")
    try:
        try:
            with os.fdopen(fd, "wb") as handle:
                handle.write(data)
            os.replace(tmp, target)
        except OSError as error:
            raise not_writable(target.parent, error)
    finally:
        with contextlib.suppress(OSError):
            if os.path.exists(tmp):
                os.unlink(tmp)


def clean_stale_temporary(root, older_than=60):
    """Delete the leftovers of writes that were interrupted: files named like ours (<file>.<8 characters>.tmp) that
    nobody has touched for `older_than` seconds. Never raises -> how many were removed."""
    removed, limit = 0, time.time() - older_than
    try:
        for path in Path(root).rglob("*.tmp"):
            try:
                if is_temporary(path.name) and path.is_file() and not path.is_symlink() and path.stat().st_mtime < limit:
                    path.unlink()
                    removed += 1
            except OSError:
                continue
    except OSError:
        pass
    return removed


def _before_write(path):
    """Keep the day's starting state, and never write over a damaged file without keeping it."""
    data = _read(path) if _protected(path) else None
    if not data:
        return
    with contextlib.suppress(OSError, NotWritable):  # a copy that cannot be made must not stop your change
        if not healthy(path.name, data):
            _copy_bytes(_aside_name(path), data)
            return
        folder = path.parent / COPIES
        today = folder / f"{path.name}.{date.today().isoformat()}"
        if not today.exists():
            _copy_bytes(today, data)
            for old in sorted(folder.glob(path.name + ".2*"), reverse=True)[KEPT:]:
                old.unlink()  # only rolling copies this program made


def _after_write(path):
    data = _read(path) if _protected(path) else None
    if data is not None and (not data or healthy(path.name, data)):
        with contextlib.suppress(OSError, NotWritable):
            _copy_bytes(path.parent / COPIES / path.name, data)
