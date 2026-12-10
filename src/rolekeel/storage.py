"""Safe local storage: an exclusive file lock and atomic writes.

The destination is never opened for writing: data goes to a temporary file in the same folder, is read back, and then
replaces the destination in one step. A crash can never leave a half-written tracker.
"""
import contextlib
import json
import os
import tempfile
import time
from pathlib import Path
from xml.etree import ElementTree
from xml.parsers import expat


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
    with open(lock_path, "a+b") as handle:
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
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), prefix=path.name + ".", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as handle:
            handle.write(text)
            handle.flush()
            os.fsync(handle.fileno())
        with open(tmp, encoding="utf-8", newline="") as handle:
            if handle.read() != text:
                raise OSError(f"{path.name}: temporary file did not read back identically")
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def write_json(path, data):
    write_text(path, json.dumps(data, indent=2, ensure_ascii=False) + "\n")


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
    with open(path, "a", encoding="utf-8", newline="\n") as handle:
        handle.write(json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n")
        handle.flush()
        os.fsync(handle.fileno())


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
        except json.JSONDecodeError:
            raise ValueError(f"{path.name} is damaged at line {number}. Nothing was changed. Restore it from a backup.")
    return records
