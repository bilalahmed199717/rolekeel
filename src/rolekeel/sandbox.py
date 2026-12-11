"""Fail closed: which folders and files Rolekeel may touch.

With ROLEKEEL_SANDBOX=<folder> (testers, tests, coding agents) every data, settings and file path has to be inside that
folder. A path outside it is refused with an error; nothing is used in its place. What was not named at all (settings
folder, data folder) is looked for inside the sandbox, never in your own user folder.

With or without a sandbox, a path inside a folder that holds a marker file is refused: put an empty file named
.rolekeel-private at the top of a folder Rolekeel must never touch. ROLEKEEL_PRIVATE_MARKERS adds further names of files
or folders that mark one (separated like PATH); it cannot take the built-in name away.
"""
import os
import tempfile
from pathlib import Path

from .schema import WorkspaceError

VARIABLE = "ROLEKEEL_SANDBOX"
MARKERS_VARIABLE = "ROLEKEEL_PRIVATE_MARKERS"
MARKER = ".rolekeel-private"
refused = []  # why paths were refused in this process; the test suite fails a test that did not expect one


class SandboxError(WorkspaceError):
    pass


def _refuse(message):
    refused.append(message)
    raise SandboxError(message)


def active():
    return VARIABLE in os.environ  # set but empty is a mistake, not "no sandbox"


def _within(path, folder):
    path, folder = os.path.normcase(str(path)), os.path.normcase(str(folder))
    return path == folder or path.startswith(folder.rstrip(os.sep) + os.sep)


def _real_folders():
    """Where Rolekeel keeps a person's things when nothing else is said."""
    home = Path.home()
    found = [home / ".rolekeel", home / ".config" / "rolekeel"]
    found += [Path(os.environ[v]) / "Rolekeel" for v in ("APPDATA", "LOCALAPPDATA") if os.environ.get(v)]
    return [p.resolve() for p in found]


def root():
    """-> the sandbox folder (made if need be), or None when there is none."""
    if not active():
        return None
    given = os.environ[VARIABLE].strip()
    if not given or not Path(given).is_absolute():
        _refuse(f"{VARIABLE} must be the full path of a folder made for testing.")
    path = Path(given).resolve()
    if path.parent == path or _within(Path.home().resolve(), path) or any(_within(path, p) for p in _real_folders()):
        _refuse(f"{VARIABLE} must not be a drive, your user folder or a folder that holds your own Rolekeel data.")
    if _marked(path):  # before anything is made there
        _refuse(f"{VARIABLE} is inside a folder marked as private, so Rolekeel will not touch it.")
    path.mkdir(parents=True, exist_ok=True)
    return path


def _marked(path):
    names = [MARKER, *os.environ.get(MARKERS_VARIABLE, "").split(os.pathsep)]
    names = [n.strip() for n in names if n.strip() and not Path(n.strip()).anchor]
    return any((folder / name).exists() for folder in (path, *path.parents) for name in names)


def check(path, what="That path"):
    """-> `path` with ~ and links resolved, or SandboxError when it must not be touched."""
    resolved = Path(path).expanduser().resolve()
    limit = root()
    if limit is not None and not _within(resolved, limit):
        _refuse(f"{what} is outside the test sandbox ({VARIABLE}), so it was refused: {resolved}")
    if _marked(resolved):
        _refuse(f"{what} is inside a folder marked as private, so Rolekeel will not touch it.")
    return resolved


def check_sources(sources):
    """Job sources that are files on this computer, before any of them is read."""
    for source in sources:
        if source.get("kind") == "file":
            check(source.get("board", ""), "That source file")


def temporary():
    """A temporary folder for a copy of someone's content: inside the sandbox when there is one."""
    return tempfile.TemporaryDirectory(prefix="rolekeel-", dir=root())
