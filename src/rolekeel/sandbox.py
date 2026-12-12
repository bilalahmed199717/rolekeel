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


def _handle_path(path):
    """The operating system's own final path of something that exists: drive substitutions (subst), junctions,
    symbolic links and 8.3 short names are all followed, the case is the one on disk."""
    if os.name != "nt":
        return os.path.realpath(path)
    import ctypes
    from ctypes import wintypes
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.CreateFileW.restype = wintypes.HANDLE
    kernel.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, wintypes.LPVOID, wintypes.DWORD,
                                   wintypes.DWORD, wintypes.HANDLE]
    kernel.GetFinalPathNameByHandleW.argtypes = [wintypes.HANDLE, wintypes.LPWSTR, wintypes.DWORD, wintypes.DWORD]
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    handle = kernel.CreateFileW(str(path), 0, 7, None, 3, 0x02000000, None)  # share all, OPEN_EXISTING, BACKUP_SEMANTICS
    if handle in (None, wintypes.HANDLE(-1).value):
        return os.path.realpath(path)
    try:
        buffer = ctypes.create_unicode_buffer(32768)
        if not kernel.GetFinalPathNameByHandleW(handle, buffer, 32768, 0):
            return os.path.realpath(path)
        found = buffer.value
    finally:
        kernel.CloseHandle(handle)
    if found.startswith("\\\\?\\UNC\\"):
        return "\\\\" + found[8:]
    return found[4:] if found.startswith("\\\\?\\") else found


def final(path):
    """-> `path` as the operating system sees it: absolute, ~ expanded, and for the part that exists its final path.
    What does not exist yet is appended to the final path of its nearest existing folder."""
    path = Path(os.path.abspath(os.path.expanduser(os.fspath(path))))
    tail = []
    while not os.path.lexists(path) and path.parent != path:
        tail.insert(0, path.name)
        path = path.parent
    try:
        base = Path(_handle_path(path))
    except OSError:
        base = Path(os.path.realpath(path))
    return base.joinpath(*tail)


def _within(path, folder):
    path, folder = os.path.normcase(str(path)), os.path.normcase(str(folder))
    return path == folder or path.startswith(folder.rstrip(os.sep) + os.sep)


def _real_folders():
    """Where Rolekeel keeps a person's things when nothing else is said."""
    homes = [Path.home(), *_system_folders("{5E6C858F-0E22-4760-9AFE-EA3317B67173}")]  # the profile, as the system has it
    found = [h / ".rolekeel" for h in homes] + [h / ".config" / "rolekeel" for h in homes]
    found += [Path(os.environ[v]) / "Rolekeel" for v in ("APPDATA", "LOCALAPPDATA") if os.environ.get(v)]
    found += [h / "AppData" / part / "Rolekeel" for h in homes for part in ("Local", "Roaming")]
    for guid in ("{3EB685DB-65F9-4CF6-A03A-E3EF65729F3D}", "{F1B32785-6FBA-4FCF-9D55-7B8E7F157091}"):  # roaming, local
        found += [f / "Rolekeel" for f in _system_folders(guid)]
    return list(dict.fromkeys(final(p.parent) / p.name for p in found))  # the folder itself is never opened


def _real_homes():
    return [Path.home(), *_system_folders("{5E6C858F-0E22-4760-9AFE-EA3317B67173}")]


def _system_folders(guid):
    """A known folder as Windows records it for the signed-in person, whatever USERPROFILE or APPDATA say."""
    if os.name != "nt":
        return []
    try:
        import ctypes
        from ctypes import wintypes
        raw = ctypes.create_string_buffer(16)
        ctypes.windll.ole32.CLSIDFromString(guid, raw)
        out = ctypes.c_wchar_p()
        shell = ctypes.windll.shell32
        shell.SHGetKnownFolderPath.argtypes = [ctypes.c_void_p, wintypes.DWORD, wintypes.HANDLE, ctypes.POINTER(ctypes.c_wchar_p)]
        if shell.SHGetKnownFolderPath(raw, 0, None, ctypes.byref(out)) == 0 and out.value:
            found = Path(out.value)
            ctypes.windll.ole32.CoTaskMemFree(out)
            return [found]
    except (AttributeError, OSError, ValueError):
        pass
    return []


def root():
    """-> the sandbox folder (made if need be), or None when there is none."""
    if not active():
        return None
    given = os.environ[VARIABLE].strip()
    if not given or not Path(given).is_absolute():
        _refuse(f"{VARIABLE} must be the full path of a folder made for testing.")
    path = final(given)
    real = _real_folders()
    if (path.parent == path or any(_within(final(h), path) for h in _real_homes())
            or any(_within(path, p) or _within(p, path) for p in real)):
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
    resolved = final(path)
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


def verify_locations(extra=()):
    """Fail closed before anything is read or shown: in a sandbox, every place Rolekeel would use (data, settings, log, web
    view, backups, the check for older data) has to be inside it, and none may be, hold or lie inside your own Rolekeel
    data or a folder marked private. Raises SandboxError with one line. Without a sandbox, nothing is checked."""
    if not active():
        return
    from . import datafolder, desktop, settings
    from .workspace import default_path
    box, real = root(), _real_folders()
    places = {"data folder": default_path(), "settings folder": settings.folder(),
              "log folder": desktop.log_file().parent, "web view folder": desktop.data_folder_for_web_view(),
              "backup folder": datafolder.default_backup_folder(), **dict(extra)}
    for name, place in places.items():
        found = final(place)
        if not _within(found, box):
            _refuse(f"Test mode: the {name} ({found}) is outside the sandbox, so Rolekeel did not start.")
        if any(_within(found, p) or _within(p, found) for p in real) or _marked(found):
            _refuse(f"Test mode: the {name} ({found}) is, holds or lies inside private data, so Rolekeel did not start.")
