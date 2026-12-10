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
FORMAT = 2
STAMP = "build.stamp"  # written beside the programs by scripts/build_desktop.py
_KEEP = 5000  # beyond this only the entries used this time are written back


@functools.lru_cache(maxsize=1)
def rules_version():
    """Changes whenever a rule, a word list or the program changes."""
    sha = hashlib.sha256(f"{FORMAT}\0{__version__}".encode())
    package = Path(__file__).parent
    names = [*sorted((package / "rules").glob("*.py")), *(package / n for n in (
        "screening.py", "policy.py", "competitiveness.py", "relevance.py", "occupations.py", "boards.py", "location.py", "area.py", "preferences.py", "places.py", "schema.py",
        "demo_data/skills.txt", "demo_data/places.txt"))]
    for path in names:
        try:
            sha.update(path.read_bytes())
        except OSError:
            pass
    if getattr(sys, "frozen", False):
        # A built program has no sources to read. The build stamp stands for them, and every program of one build reads
        # the same one, so the window and the daily run share their answers.
        try:
            sha.update(Path(sys.executable).with_name(STAMP).read_bytes())
        except OSError:  # a build without a stamp: each program keeps to its own answers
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
                or not {"level", "strengths", "gaps", "unknown"} <= set(entry["competitiveness"])
                or not isinstance(entry["waiting_on"], list)):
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
        if not self._dirty or not self.path.parent.parent.is_dir():  # never bring back a workspace that has moved
            return
        mine = self._entries
        with contextlib.suppress(OSError, TypeError, ValueError):  # a list must never fail because of its shortcut
            # The window and a daily run may save at the same time: one at a time, keeping what the other wrote. The
            # file itself is always replaced in one step (storage.write_text), so a reader never sees half of it.
            with storage.locked(self.path, timeout=5):
                self._entries = None
                entries = {**self._load(), **mine}
                if len(entries) > _KEEP:
                    entries = {k: v for k, v in entries.items() if k in self._used}
                storage.write_text(self.path, json.dumps({"format": FORMAT, "entries": entries}, ensure_ascii=False,
                                                         separators=(",", ":")))
        self._entries = mine
        self._dirty = False


@contextlib.contextmanager
def opened(ws):
    """The stored assessments of a workspace, written back when the block ends."""
    store = Store(ws.root / FOLDER / NAME)
    try:
        yield store
    finally:
        store.save()
