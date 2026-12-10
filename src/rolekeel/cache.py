"""Assessments kept on disk, so a long list is not read again after a restart.

One file, `cache/assessments.json` in the workspace. It is only a shortcut for the lists: an approval review never reads
it, it is no part of what an approval covers, and deleting it loses nothing. The key of an entry holds everything the
answer depends on (vacancy, profile, extra findings, titles, the rules themselves and the relevance provider); no rule
uses today's date. Anything unreadable or unexpected is simply read again.
"""
import contextlib
import functools
import hashlib
import json
import os
import sys
from pathlib import Path

from . import __version__, storage

FOLDER, NAME = "cache", "assessments.json"
FORMAT = 1
_KEEP = 5000  # beyond this only the entries used this time are written back


@functools.lru_cache(maxsize=1)
def rules_version():
    """Changes whenever a rule, a word list or the program changes."""
    sha = hashlib.sha256(f"{FORMAT}\0{__version__}".encode())
    package = Path(__file__).parent
    names = [*sorted((package / "rules").glob("*.py")), *(package / n for n in (
        "screening.py", "competitiveness.py", "relevance.py", "occupations.py", "location.py", "preferences.py", "places.py", "schema.py",
        "demo_data/skills.txt", "demo_data/places.txt"))]
    for path in names:
        try:
            sha.update(path.read_bytes())
        except OSError:
            pass
    if getattr(sys, "frozen", False):  # a built program has no sources to read: the program file stands for them
        with contextlib.suppress(OSError):
            found = os.stat(sys.executable)
            sha.update(f"{found.st_size}\0{found.st_mtime_ns}".encode())
    return sha.hexdigest()


def _usable(entry):
    """-> the entry as `screening.assess` returns it, or None when it is not what this program writes."""
    try:
        reasons = [(severity, text) for severity, text in entry["reasons"]]
        if (entry["decision"] not in ("BLOCKED", "REVIEW", "ELIGIBLE")
                or any(s not in ("block", "review", "note") or not isinstance(t, str) for s, t in reasons)
                or not isinstance(entry["relevance"]["level"], str) or not isinstance(entry["relevance"]["score"], int)
                or not isinstance(entry["relevance"]["reasons"], list)
                or not isinstance(entry["experience_gap"], (int, float))
                or not all(isinstance(r, dict) and {"type", "mandatory", "status", "quote", "why"} <= set(r)
                           for r in entry["requirements"])
                or not {"level", "strengths", "gaps", "unknown"} <= set(entry["competitiveness"])):
            return None
        return {**entry, "reasons": reasons}
    except (KeyError, TypeError, ValueError):
        return None


class Store:
    def __init__(self, path):
        self.path = Path(path)
        self._entries, self._used, self._dirty = None, set(), False

    def _load(self):
        if self._entries is None:
            try:
                data = json.loads(self.path.read_text(encoding="utf-8"))
                self._entries = data["entries"] if data["format"] == FORMAT and isinstance(data["entries"], dict) else {}
            except (OSError, ValueError, KeyError, TypeError, RecursionError):
                self._entries = {}
        return self._entries

    def get(self, key):
        found = _usable(self._load().get(key))
        if found is not None:
            self._used.add(key)
        return found

    def put(self, key, result):
        self._used.add(key)
        if key not in self._load():
            self._entries[key] = result
            self._dirty = True

    def replace(self, key, result):
        self._load()[key] = result
        self._used.add(key)
        self._dirty = True

    def save(self):
        if not self._dirty:
            return
        entries = self._entries
        if len(entries) > _KEEP:
            entries = {k: v for k, v in entries.items() if k in self._used}
        with contextlib.suppress(OSError, TypeError, ValueError):  # a list must never fail because of its shortcut
            storage.write_text(self.path, json.dumps({"format": FORMAT, "entries": entries}, ensure_ascii=False,
                                                     separators=(",", ":")))
        self._dirty = False


@contextlib.contextmanager
def opened(ws):
    """The stored assessments of a workspace, written back when the block ends."""
    store = Store(ws.root / FOLDER / NAME)
    try:
        yield store
    finally:
        store.save()
