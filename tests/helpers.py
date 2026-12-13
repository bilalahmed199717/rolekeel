"""Shared test setup: import the package from src/ (or the installed one) and build fictional workspaces."""
import contextlib
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

REPO = Path(__file__).resolve().parents[1]
FIXTURES = REPO / "tests" / "fixtures"
if (REPO / "src").is_dir():
    sys.path.insert(0, str(REPO / "src"))

from rolekeel import sandbox  # noqa: E402
from rolekeel.workspace import Workspace, demo_resource  # noqa: E402

# Every test runs in a sandbox: one temporary folder that holds its data, its settings and its temporary files.
# The home folder is deliberately left as it is, so that anything which expands "~" is refused, not redirected.
_ROOT = tempfile.TemporaryDirectory(prefix="rolekeel-tests-", ignore_cleanup_errors=True,
                                    dir=os.path.realpath(tempfile.gettempdir()))  # no links or short names
ROOT = Path(_ROOT.name).resolve()
_REAL = sandbox._real_folders()  # noted before any test changes the environment
os.environ[sandbox.VARIABLE] = str(ROOT)
os.environ["TMP"] = os.environ["TEMP"] = os.environ["TMPDIR"] = tempfile.tempdir = str(ROOT)
os.environ["ROLEKEEL_CONFIG_DIR"] = str(ROOT / "config")
os.environ.pop("ROLEKEEL_HOME", None)

strayed = []  # file operations that left the sandbox
_CHANGES = {"os.mkdir", "os.remove", "os.rename", "os.rmdir", "os.chmod", "os.utime", "os.truncate", "shutil.rmtree"}
_LOOKS = {"os.listdir", "os.scandir"}
_DIR_FD = {"os.remove": 1, "os.rmdir": 1, "os.mkdir": 2, "os.chmod": 2, "os.utime": 3}  # where the folder handle is


def strays(path, writing):
    """Would touching `path` leave the sandbox? Your own Rolekeel folders may not even be read."""
    path = os.path.abspath(os.fsdecode(path))
    if sandbox._within(path, ROOT):
        return False
    if any(sandbox._within(path, real) for real in _REAL):
        return True
    harmless = "__pycache__" in path or path.endswith(".pyc") or os.path.basename(path).lower() in ("nul", "null")
    return writing and not harmless


def _folder_of(handle):
    """The path of an open folder -> str, or None where it cannot be told (then the operation is refused)."""
    try:
        if sys.platform == "darwin":
            import fcntl
            return os.fsdecode(fcntl.fcntl(handle, fcntl.F_GETPATH, bytes(1024)).split(b"\0", 1)[0])
        return os.readlink(f"/proc/self/fd/{handle}")
    except (OSError, ValueError, AttributeError):
        return None


def _watch(event, args):
    if event == "open":
        path, mode, flags = args
        writing = any(c in mode for c in "wax+") if isinstance(mode, str) else bool(flags & (os.O_WRONLY | os.O_RDWR))
    elif event in _CHANGES or event in _LOOKS:
        path, writing = args[0], event in _CHANGES
        at = _DIR_FD.get(event)
        if at is not None and len(args) > at and isinstance(args[at], int) and args[at] >= 0:
            # A name inside an open folder (how shutil.rmtree works on Linux and macOS): judge the full path.
            folder = _folder_of(args[at])
            if folder is None:
                strayed.append(f"{event}: a folder handle that cannot be resolved")
                raise PermissionError(f"a test tried to leave its sandbox ({event})")
            path = os.path.join(folder, os.fsdecode(path))
    else:
        return
    if isinstance(path, (str, bytes, os.PathLike)) and strays(path, writing):
        strayed.append(f"{event}: {os.fsdecode(path)}")
        raise PermissionError(f"a test tried to leave its sandbox ({event})")


sys.addaudithook(_watch)


def _nothing_left_the_sandbox(case):
    found = sandbox.refused + strayed
    sandbox.refused.clear()
    strayed.clear()
    if found:
        case.fail("resolved outside the test sandbox: " + "; ".join(found))


# every test of every module, whatever it is built on: checked last, after its own clean-ups
_set_up = unittest.TestCase._callSetUp


def _guarded_set_up(case):
    sandbox.refused.clear()
    strayed.clear()
    case.addCleanup(_nothing_left_the_sandbox, case)
    _set_up(case)


unittest.TestCase._callSetUp = _guarded_set_up


@contextlib.contextmanager
def without_sandbox():
    """For a test of a rule that has to hold for people, who have no sandbox. The watch on file operations stays."""
    with mock.patch.dict(os.environ):
        del os.environ[sandbox.VARIABLE]
        yield


class WorkspaceCase(unittest.TestCase):
    """A fresh fictional workspace per test; nothing outside a temporary folder is touched."""

    DEMO = True
    CHOSEN = "data-analyst-lumen"

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.tmp = Path(folder.name)
        self.ws = Workspace.create(self.tmp / "ws", demo=self.DEMO)
        if not self.DEMO:  # a real user replaces the fictional person before anything can be approved
            text = demo_resource("profile.toml").read_text(encoding="utf-8").replace("Mira Solberg", "Jonas Testfall")
            self.ws.profile_path.write_text(text, encoding="utf-8")


# ---------------------------------------------------------------------------------------------------------------------
# Whatever a test starts (a server, a thread, a program) is stopped by the test itself, with addCleanup. The last module
# of the suite (test_zz_nothing_left.py) fails when something of the run is still there.
import subprocess  # noqa: E402
import threading  # noqa: E402

STARTED_THREADS = []


def start_server(case, ws, **options):
    """A server for `case`, serving in its own thread, stopped and closed when the test ends -> the server."""
    from rolekeel import server
    options.setdefault("port", 0)
    options.setdefault("report", lambda text: None)
    app = server.create(ws, **options)
    thread = threading.Thread(target=app.serve_forever, kwargs={"poll_interval": 0.02}, name="test-server", daemon=True)
    thread.start()
    STARTED_THREADS.append(thread)

    def stop():
        app.shutdown()
        thread.join(5)
        server.release(app)

    case.addCleanup(stop)
    return app


def start_thread(case, target, *args, stop=None, **kwargs):
    """A background thread for `case`; `stop()` (if given) is called and the thread is joined when the test ends."""
    thread = threading.Thread(target=target, args=args, kwargs=kwargs, daemon=True)
    thread.start()
    STARTED_THREADS.append(thread)

    def finish():
        if stop is not None:
            stop()
        thread.join(5)

    case.addCleanup(finish)
    return thread


def spawn(case, command, **options):
    """A program started by `case`: killed, waited for and its pipes closed when the test ends -> the Popen."""
    options.setdefault("stdin", subprocess.PIPE)
    process = subprocess.Popen(command, **options)

    def finish():
        if process.poll() is None:
            process.kill()
        process.wait(10)
        for pipe in (process.stdin, process.stdout, process.stderr):
            if pipe:
                pipe.close()

    case.addCleanup(finish)
    return process
