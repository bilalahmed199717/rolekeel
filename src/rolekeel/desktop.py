"""The Windows desktop app: Rolekeel in its own window (Microsoft Edge WebView2 through pywebview).

The window shows the same local page as every other start, with the same per-start secret and the same checks. The page
gets no way to call Python: no js_api is given to pywebview. Folder and file dialogs are opened by the server itself.
Without pywebview or the WebView2 runtime the browser window of window.py is used instead.

Rolekeel.exe with arguments runs a command and shows nothing (the daily task, the installer).
"""
import hashlib
import io
import logging
import os
import sys
import threading
import traceback
from datetime import datetime
from pathlib import Path

from . import lifecycle, sandbox
from .schema import WorkspaceError

APP_ID = "Rolekeel.Desktop"
TITLE = "Rolekeel"
_WEBVIEW2 = "{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}"


def webview2_version():
    """The installed WebView2 runtime, or ""."""
    if os.name != "nt":
        return ""
    import winreg
    for root, key in ((winreg.HKEY_LOCAL_MACHINE, rf"SOFTWARE\WOW6432Node\Microsoft\EdgeUpdate\Clients\{_WEBVIEW2}"),
                      (winreg.HKEY_LOCAL_MACHINE, rf"SOFTWARE\Microsoft\EdgeUpdate\Clients\{_WEBVIEW2}"),
                      (winreg.HKEY_CURRENT_USER, rf"SOFTWARE\Microsoft\EdgeUpdate\Clients\{_WEBVIEW2}")):
        try:
            with winreg.OpenKey(root, key) as handle:
                value = str(winreg.QueryValueEx(handle, "pv")[0])
        except OSError:
            continue
        if value and value != "0.0.0.0":
            return value
    return ""


def instance_name():
    """One window per user; a separate settings folder (tests, a second profile) counts as a separate app."""
    other = os.environ.get("ROLEKEEL_CONFIG_DIR")
    box = os.environ.get("ROLEKEEL_SANDBOX")
    if box:  # a sandboxed start must not bring your own window to the front instead
        other = f"{other or ''}|{box}"
    return APP_ID + (f".{hashlib.sha256(other.casefold().encode()).hexdigest()[:8]}" if other else "")


def already_running():
    """Claim the single instance. The handle is kept until the process ends."""
    import ctypes
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    already_running.handle = kernel.CreateMutexW(None, False, instance_name())
    return ctypes.get_last_error() == 183  # ERROR_ALREADY_EXISTS


def bring_forward(user, window, thread=lambda: 0):
    """Show a window that is minimised or hidden and put it in front. Windows lets only the program in front take the
    front, so when that is refused the window is attached to the input of the one that has it for a moment; if even that
    fails, its taskbar button flashes, so a second start is never silent. -> True when it is in front."""
    if user.IsIconic(window):
        user.ShowWindow(window, 9)  # SW_RESTORE
    elif not user.IsWindowVisible(window):
        user.ShowWindow(window, 5)  # SW_SHOW
    user.SetForegroundWindow(window)
    if user.GetForegroundWindow() == window:
        return True
    front = user.GetForegroundWindow()
    theirs = user.GetWindowThreadProcessId(front, None) if front else 0
    ours = thread()
    attached = bool(theirs and ours and theirs != ours and user.AttachThreadInput(ours, theirs, True))
    try:
        user.BringWindowToTop(window)
        user.SetForegroundWindow(window)
    finally:
        if attached:
            user.AttachThreadInput(ours, theirs, False)
    if user.GetForegroundWindow() == window:
        return True
    user.FlashWindow(window, True)
    return False


def show_existing():
    """Bring the running window forward -> "" when that worked, else why not (no window, or one that does not answer)."""
    import ctypes
    user = ctypes.windll.user32
    found = user.FindWindowW(None, TITLE)
    if not found:
        return "its window could not be found"
    if user.IsHungAppWindow(found):
        return "its window is not responding"
    bring_forward(user, found, ctypes.windll.kernel32.GetCurrentThreadId)
    return ""  # a window the system would not put in front is restored and flashes in the taskbar


def tell_second_start(why):
    """A second start must never be silent: say that Rolekeel is already running, and keep a note in the log."""
    from . import window as shell
    log(f"second start refused: Rolekeel is already running but {why}")
    shell._tell("Rolekeel is already running, but " + why + ".\n\nIf it stays stuck, end Rolekeel.exe in Task Manager "
                "(Details tab) and start Rolekeel again. Nothing you saved is lost.")


def data_folder_for_web_view():
    """The browser engine's cache and the theme choice; neither the program folder nor the data folder."""
    from . import settings
    if _separate():
        return settings.folder() / "webview"
    return Path(os.environ.get("LOCALAPPDATA") or Path.home()) / "Rolekeel" / "webview"


def _separate():
    """Is this start kept apart from your normal one?"""
    return bool(os.environ.get("ROLEKEEL_CONFIG_DIR") or "ROLEKEEL_SANDBOX" in os.environ)


def log_file():
    folder = data_folder_for_web_view().parent
    return folder / "logs" / "rolekeel.log" if _separate() else folder / "rolekeel.log"


def log(text):
    """Errors of a program without a console. Kept on this computer, never inside the data folder; it may name files."""
    try:
        path = log_file()
        path.parent.mkdir(parents=True, exist_ok=True)
        if path.is_file() and path.stat().st_size > 1_000_000:
            path.replace(path.with_suffix(".old.log"))
        with open(path, "a", encoding="utf-8") as handle:
            handle.write(f"{datetime.now():%Y-%m-%d %H:%M:%S} {text}\n")
    except (OSError, WorkspaceError):  # a refused folder: no log, and the real message still reaches you
        pass


def run_command(argv):
    """A command without a console: its messages go to standard output when there is one, else nowhere."""
    from . import cli
    for name in ("stdout", "stderr"):
        if getattr(sys, name) is None:
            setattr(sys, name, io.StringIO())
    return cli.main(argv)


def unusable_data_folder():
    """The folder Rolekeel would use, when it must not be used or created without asking; else None."""
    from . import datafolder, settings
    from .workspace import default_path
    path = default_path()
    try:
        if datafolder.is_workspace(path):
            return None
    except OSError:  # the folder refuses to be looked into
        return path
    chosen = settings.load().get("workspace") or os.environ.get("ROLEKEEL_HOME")
    try:
        occupied = path.exists() and (not path.is_dir() or any(path.iterdir()))
    except OSError:
        return path
    return path if chosen or occupied else None  # a chosen folder that is gone must not become an empty one


def _choose_folder(title):
    """Windows' folder dialog, usable before any window exists -> the path, or ""."""
    if lifecycle.blocked("a folder dialog"):
        return ""
    import ctypes
    from ctypes import wintypes

    class BrowseInfo(ctypes.Structure):
        _fields_ = [("owner", wintypes.HWND), ("root", ctypes.c_void_p), ("name", wintypes.LPWSTR),
                    ("title", wintypes.LPCWSTR), ("flags", wintypes.UINT), ("callback", ctypes.c_void_p),
                    ("param", wintypes.LPARAM), ("image", ctypes.c_int)]

    shell, ole = ctypes.windll.shell32, ctypes.windll.ole32
    shell.SHBrowseForFolderW.restype = ctypes.c_void_p
    shell.SHGetPathFromIDListW.argtypes = [ctypes.c_void_p, wintypes.LPWSTR]
    ole.CoTaskMemFree.argtypes = [ctypes.c_void_p]
    ole.OleInitialize(None)
    name = ctypes.create_unicode_buffer(260)
    info = BrowseInfo(None, None, ctypes.cast(name, wintypes.LPWSTR), title, 0x1 | 0x40, None, 0, 0)
    found = shell.SHBrowseForFolderW(ctypes.byref(info))
    if not found:
        return ""
    path = ctypes.create_unicode_buffer(32768)
    ok = shell.SHGetPathFromIDListW(found, path)
    ole.CoTaskMemFree(found)
    return path.value if ok else ""


def _ask_recovery(path):
    """-> a folder the person chose, or "" to close without changing anything."""
    if lifecycle.blocked("the data-folder question"):
        return ""
    import ctypes
    from . import storage
    ok_cancel, warning, foreground = 0x1, 0x30, 0x10000
    refused = storage.folder_problem(path) if Path(path).exists() else ""
    if refused:  # the folder is there, but the system will not let Rolekeel use it
        text = (f"{refused}\n\nNothing has been changed. Press OK to choose another data folder (a new, empty one "
                "starts afresh), or Cancel to close.")
    else:
        text = (f"Rolekeel cannot use your data folder:\n{path}\n\nIt may have been moved, or its drive is not "
                "connected. Nothing has been changed.\n\nPress OK to choose the folder that holds your data (or a "
                "new, empty folder to start afresh). Press Cancel to close.")
    if ctypes.windll.user32.MessageBoxW(None, text[:1000], TITLE, ok_cancel | warning | foreground) != 1:
        return ""
    return _choose_folder("Choose your Rolekeel data folder, or a new empty folder")


def _ask_upgrade(text):
    """OK to go on, Cancel to close without changing anything."""
    if lifecycle.blocked("the upgrade question (answered Cancel)"):
        return False
    import ctypes
    ok_cancel, information, foreground = 0x1, 0x40, 0x10000
    return ctypes.windll.user32.MessageBoxW(None, text[:1200], TITLE, ok_cancel | information | foreground) == 1


def _take_over(ask, tell):
    """Data written by an earlier version (the 0.1 script package): say so, make the checked copy, stamp the folder.
    -> False when Rolekeel must close (the person said Cancel, or no safe copy could be made). Nothing is written to
    that folder before the copy has been checked."""
    from . import upgrade
    from .schema import WorkspaceError
    from .workspace import default_path
    path = default_path()
    try:
        if sandbox.active() and not sandbox._within(sandbox.final(path), sandbox.root()):
            return True  # test mode never looks at older data outside its sandbox
        if upgrade.state(path) != "old":
            return True
        plan = upgrade.preview(path)
        place = upgrade.backup_places(path)[0]
        if not ask(f"Rolekeel found your data from an earlier version in\n{path}\n({plan['files']} files).\n\n"
                   f"Before it is used, Rolekeel saves a checked copy of all of it in\n{place}\nand then adds a "
                   "version mark to the folder. Nothing is moved, rewritten or deleted.\n\nPress OK to continue, or "
                   "Cancel to close Rolekeel without changing anything."):
            return False
        upgrade.take_over(path)
    except upgrade.UpgradeBlocked as error:
        log(f"upgrade blocked: {error}")
        tell(f"{error}\n\nRolekeel did not open your data and changed nothing.")
        return False
    except (WorkspaceError, OSError):
        return True  # a folder that cannot be read is dealt with below, with the usual message; a damaged workspace.json
        # is copied first when the workspace is opened
    return True


def _open_workspace(ask=_ask_recovery, tell=None, ask_upgrade=_ask_upgrade):
    """-> the workspace to show, or None when the person chose to close."""
    from . import datafolder, settings, storage
    from . import window as shell
    from .schema import WorkspaceError
    from .workspace import Workspace, default_path
    if not _take_over(ask_upgrade, tell or shell._tell):
        return None
    bad = unusable_data_folder()
    if bad is None:
        if datafolder.is_workspace(default_path()):
            storage.clean_stale_temporary(default_path())  # leftovers of an interrupted write
            return Workspace.open()
        return Workspace.create()
    while True:
        chosen = ask(bad)
        if not chosen:
            return None
        try:
            ws = datafolder.start_at(chosen)
        except (WorkspaceError, OSError) as error:
            (tell or shell._tell)(storage.describe(chosen, error))
            continue
        if os.environ.get("ROLEKEEL_HOME"):
            os.environ["ROLEKEEL_HOME"] = str(ws.root)  # for this run; the variable itself is the person's to change
        settings.save(workspace=ws.root)
        return ws


LONGEST_PATH = 259  # Windows limits a whole path to 260 characters including the ending, unless long paths are on
TOO_LONG = ("That folder path is too long for Windows (over 260 characters). Choose a folder closer to the top of a "
            "drive, or give the folders shorter names.")


class _DialogErrors(logging.Handler):
    """pywebview hides a failure of a dialog (it logs it and returns nothing); this notices it."""

    def __init__(self):
        super().__init__(logging.ERROR)
        self.failed = False

    def emit(self, record):
        self.failed = True


def _answer(ask):
    """Run a dialog -> its path, or "" when it was cancelled. A dialog that failed (typically a path that is too long for
    Windows) is reported, never taken for a cancel."""
    watcher, logger = _DialogErrors(), logging.getLogger("pywebview")
    logger.addHandler(watcher)
    try:
        chosen = ask()
    finally:
        logger.removeHandler(watcher)
    path = chosen if isinstance(chosen, str) or not chosen else chosen[0]
    if path and len(str(path)) > LONGEST_PATH:
        raise WorkspaceError(TOO_LONG)
    if not path and watcher.failed:
        raise WorkspaceError(TOO_LONG)
    return path or ""


def _picker(webview, window):
    def pick(kind, name):
        if lifecycle.blocked("a file or folder dialog"):
            return ""  # as if cancelled
        if kind == "folder":
            return _answer(lambda: window.create_file_dialog(webview.FileDialog.FOLDER))
        if kind == "backup":
            return _answer(lambda: window.create_file_dialog(webview.FileDialog.OPEN,
                                                             file_types=("Rolekeel backup (*.zip)",)))
        return _answer(lambda: window.create_file_dialog(webview.FileDialog.SAVE, save_filename=name))
    return pick


WAIT_FOR_WRITE = 5.0  # seconds a write may take to finish when the window is closed


def close(app, wait=WAIT_FOR_WRITE):
    """Stop the server. A change that is being written is allowed to finish, but not for ever: a folder that stopped
    accepting writes must not keep Rolekeel.exe (and its one-instance claim) alive after the window is gone."""
    got = app.writing.acquire(timeout=wait)
    try:
        if not got:
            log(f"close: a write did not finish within {wait:g} s; closing anyway")
        app.shutdown()
    finally:
        if got:
            app.writing.release()
    from . import server
    server.release(app)  # the search, the background reading and the socket (closes it)


WEBVIEW2_PAGE = "https://developer.microsoft.com/microsoft-edge/webview2/"


def view_notice(why):
    return (f"Rolekeel opened in your browser because the Microsoft Edge WebView2 Runtime {why}. Your data was not "
            f"touched. For Rolekeel's own window, install the \"WebView2 Runtime\" from Microsoft ({WEBVIEW2_PAGE}) "
            "and start Rolekeel again; Rolekeel installs nothing by itself. Until then, choosing folders and saving "
            "copies of documents is not available here. Backups and restoring still work from a command line: "
            "rolekeel-cli data --restore <backup.zip> --to <new folder>.")


class ViewFailed(Exception):
    """The window's browser engine could not be started."""


class TooLittleMemory(ViewFailed):
    """The window's engine (the .NET runtime and WebView2) needs several hundred MB and ends the whole program without any
    message when it runs out; with less than lifecycle.WINDOW_MIN_MB free it is not started."""


def memory_view_notice(room):
    return (f"Rolekeel opened in your browser because this computer has only about {room} MB of free memory, too little "
            "for Rolekeel's own window. Your data was not touched. Close other programs and start Rolekeel again for "
            "its own window; choosing folders and saving copies of documents is not available here until then.")


def _simulated_failure():
    """Testers can make the engine fail, to see what the person would see (sandbox only)."""
    from . import sandbox
    return sandbox.active() and os.environ.get("ROLEKEEL_SIMULATE_WEBVIEW2") == "broken"


def show_in_browser(ws, report=None, watch=False):
    """The same pages, served the same way, shown by the default browser. Runs until the window has not called for a
    while."""
    from . import server
    from . import window as shell
    app = server.create(ws, report=report or log)
    if watch:
        lifecycle.watched_start(app, app.shutdown)
    app.warmer.start()
    shell.open_window(server.address(app))  # in test mode this only writes a line to the log
    server.stop_when_unused(app)
    try:
        app.serve_forever()
    finally:
        server.release(app)


def show(webview, ws, watch=False):
    """Run the server and the window until the window is closed. `watch`: a test-mode start also ends when the process
    that started it is gone or when nothing has called for a long time (lifecycle.py)."""
    from . import server
    from . import window as shell

    app = server.create(ws, report=log)
    app.warmer.start()
    view = webview.create_window(TITLE, server.address(app), width=1240, height=860, min_size=(420, 560),
                                 text_select=True, zoomable=True)

    asked_in_page = threading.Event()

    def closing():
        if not asked_in_page.is_set() and app.job.snapshot()["running"] and shell.confirm is not None:
            return shell.confirm("A job search is still running. Close Rolekeel and stop it?")
        return True

    def quit_from_page():
        asked_in_page.set()  # destroy() raises `closing` too, and the page has already asked
        view.destroy()

    view.events.closing += closing
    app.pick, app.close_window = _picker(webview, view), quit_from_page
    if watch:
        def end_window():
            asked_in_page.set()  # nobody is there to answer a question
            view.destroy()
        lifecycle.watched_start(app, end_window)
    thread = threading.Thread(target=app.serve_forever, daemon=True)
    thread.start()
    try:
        try:
            if _simulated_failure():
                raise RuntimeError("simulated: the WebView2 loader failed")
            webview.start(gui="edgechromium", private_mode=False, storage_path=str(data_folder_for_web_view()))
        except Exception as error:  # the runtime is registered but cannot be started (damaged, blocked, out of memory)
            raise ViewFailed(str(error)) from error
    finally:
        close(app)


def _marker():
    return log_file().parent / "window-start.txt"


def _mark_window_start():
    """The window's engine can end the program with no message (out of memory in the .NET runtime). A note written
    before it starts and removed when the window closes shows the next start that the last one did not finish."""
    from . import upgrade
    try:
        path = _marker()
        if path.exists():
            text = ("The last start of Rolekeel's window ended unexpectedly, most likely because the computer ran short "
                    "of memory. Your data was not changed. If it repeats, close other programs before starting.")
            log("previous window start did not finish")
            if text not in upgrade.NOTICES:
                upgrade.NOTICES.append(text)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(f"{datetime.now():%Y-%m-%d %H:%M:%S} window starting\n", encoding="utf-8")
    except (OSError, WorkspaceError):
        pass


def _clear_window_start():
    try:
        _marker().unlink(missing_ok=True)
    except (OSError, WorkspaceError):
        pass


def default_path_for_message():
    from .workspace import default_path
    return default_path()


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if argv:
        return run_command(argv)
    from . import window as shell
    try:
        return _start(shell)
    except MemoryError:
        log("start failed: not enough memory\n" + traceback.format_exc())
        shell._tell(f"Rolekeel could not start.\n\n{lifecycle.NOT_ENOUGH_MEMORY}\n\nDetails: {log_file()}")
        return 1


def _start(shell):
    try:
        sandbox.verify_locations()  # test mode fails closed, before anything is read or shown
    except WorkspaceError as error:
        log(f"start refused: {error}")
        print(f"Rolekeel did not start: {error}", file=sys.stderr)
        return 3
    lifecycle.check_memory(log)  # short of memory: a notice in the window and a reduced mode, before any heavy work
    if os.name == "nt":
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(APP_ID)  # the taskbar shows Rolekeel
    try:
        import webview
    except ImportError:
        webview = None
    if webview is None or not webview2_version() or os.environ.get("ROLEKEEL_BROWSER_WINDOW"):
        from . import upgrade
        upgrade.NOTICES.append(view_notice("was not found"))
        return shell.main()  # the variable lets the browser start be tried where WebView2 is installed
    if already_running():
        why = show_existing()
        if why:
            tell_second_start(why)
        return 0
    try:
        ws = _open_workspace()
        if ws is not None:
            try:
                room = lifecycle.room_mb()
                if room is not None and room < lifecycle.WINDOW_MIN_MB:
                    raise TooLittleMemory(f"only about {room} MB free")
                _mark_window_start()
                show(webview, ws, watch=True)
                _clear_window_start()
            except ViewFailed as failure:  # keep going in the browser: the person's work is not blocked by it
                from . import upgrade
                log(f"the window could not be started: {failure}")
                _clear_window_start()
                upgrade.NOTICES.append(memory_view_notice(room) if isinstance(failure, TooLittleMemory)
                                       else view_notice("could not be started"))
                show_in_browser(ws, watch=True)
    except Exception as error:  # no console: the person has to see why nothing opened
        log("start failed\n" + traceback.format_exc())
        try:
            details = f"\n\nDetails: {log_file()}"
        except WorkspaceError:
            details = ""
        from . import storage
        try:
            where = default_path_for_message()
        except Exception:
            where = ""
        said = (lifecycle.NOT_ENOUGH_MEMORY if lifecycle.is_memory_error(error) else
                storage.describe(where, error) if where and storage.is_folder_error(error) else str(error))
        shell._tell(f"Rolekeel could not start.\n\n{said}{details}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
