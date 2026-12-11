"""The Windows desktop app: Rolekeel in its own window (Microsoft Edge WebView2 through pywebview).

The window shows the same local page as every other start, with the same per-start secret and the same checks. The page
gets no way to call Python: no js_api is given to pywebview. Folder and file dialogs are opened by the server itself.
Without pywebview or the WebView2 runtime the browser window of window.py is used instead.

Rolekeel.exe with arguments runs a command and shows nothing (the daily task, the installer).
"""
import hashlib
import io
import os
import sys
import threading
import traceback
from datetime import datetime
from pathlib import Path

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


def show_existing():
    import ctypes
    user = ctypes.windll.user32
    found = user.FindWindowW(None, TITLE)
    if found:
        if user.IsIconic(found):
            user.ShowWindow(found, 9)  # SW_RESTORE
        user.SetForegroundWindow(found)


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
    if datafolder.is_workspace(path):
        return None
    chosen = settings.load().get("workspace") or os.environ.get("ROLEKEEL_HOME")
    try:
        occupied = path.exists() and (not path.is_dir() or any(path.iterdir()))
    except OSError:
        return path
    return path if chosen or occupied else None  # a chosen folder that is gone must not become an empty one


def _choose_folder(title):
    """Windows' folder dialog, usable before any window exists -> the path, or ""."""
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
    import ctypes
    ok_cancel, warning, foreground = 0x1, 0x30, 0x10000
    text = (f"Rolekeel cannot use your data folder:\n{path}\n\nIt may have been moved, or its drive is not connected. "
            "Nothing has been changed.\n\nPress OK to choose the folder that holds your data (or a new, empty folder "
            "to start afresh). Press Cancel to close.")
    if ctypes.windll.user32.MessageBoxW(None, text[:1000], TITLE, ok_cancel | warning | foreground) != 1:
        return ""
    return _choose_folder("Choose your Rolekeel data folder, or a new empty folder")


def _open_workspace(ask=_ask_recovery, tell=None):
    """-> the workspace to show, or None when the person chose to close."""
    from . import datafolder, settings
    from . import window as shell
    from .schema import WorkspaceError
    from .workspace import Workspace, default_path
    bad = unusable_data_folder()
    if bad is None:
        return Workspace.open() if datafolder.is_workspace(default_path()) else Workspace.create()
    while True:
        chosen = ask(bad)
        if not chosen:
            return None
        try:
            ws = datafolder.start_at(chosen)
        except (WorkspaceError, OSError) as error:
            (tell or shell._tell)(str(error))
            continue
        if os.environ.get("ROLEKEEL_HOME"):
            os.environ["ROLEKEEL_HOME"] = str(ws.root)  # for this run; the variable itself is the person's to change
        settings.save(workspace=ws.root)
        return ws


def _picker(webview, window):
    def pick(kind, name):
        if kind == "folder":
            chosen = window.create_file_dialog(webview.FileDialog.FOLDER)
        elif kind == "backup":
            chosen = window.create_file_dialog(webview.FileDialog.OPEN, file_types=("Rolekeel backup (*.zip)",))
        else:
            chosen = window.create_file_dialog(webview.FileDialog.SAVE, save_filename=name)
        if not chosen:
            return ""
        return chosen if isinstance(chosen, str) else chosen[0]
    return pick


def show(webview, ws):
    """Run the server and the window until the window is closed."""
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
    thread = threading.Thread(target=app.serve_forever, daemon=True)
    thread.start()
    try:
        webview.start(gui="edgechromium", private_mode=False, storage_path=str(data_folder_for_web_view()))
    finally:
        with app.writing:  # a change that is being written is allowed to finish
            app.shutdown()
        app.server_close()


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if argv:
        return run_command(argv)
    from . import window as shell
    if os.name == "nt":
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(APP_ID)  # the taskbar shows Rolekeel
    try:
        import webview
    except ImportError:
        webview = None
    if webview is None or not webview2_version() or os.environ.get("ROLEKEEL_BROWSER_WINDOW"):
        return shell.main()  # the variable lets the browser start be tried where WebView2 is installed
    if already_running():
        show_existing()
        return 0
    try:
        ws = _open_workspace()
        if ws is not None:
            show(webview, ws)
    except Exception as error:  # no console: the person has to see why nothing opened
        log("start failed\n" + traceback.format_exc())
        try:
            details = f"\n\nDetails: {log_file()}"
        except WorkspaceError:
            details = ""
        shell._tell(f"Rolekeel could not start.\n\n{error}{details}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
