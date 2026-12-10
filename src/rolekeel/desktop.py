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
from pathlib import Path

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
    if os.environ.get("ROLEKEEL_CONFIG_DIR"):
        return settings.folder() / "webview"
    return Path(os.environ.get("LOCALAPPDATA") or Path.home()) / "Rolekeel" / "webview"


def run_command(argv):
    """A command without a console: its messages go to standard output when there is one, else nowhere."""
    from . import cli
    for name in ("stdout", "stderr"):
        if getattr(sys, name) is None:
            setattr(sys, name, io.StringIO())
    return cli.main(argv)


def _open_workspace():
    from .workspace import Workspace, WorkspaceError, default_path
    try:
        return Workspace.open()
    except WorkspaceError:
        if default_path().joinpath("workspace.json").exists():
            raise
        return Workspace.create()  # first start: the window then guides the setup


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

    app = server.create(ws, report=lambda text: None)
    view = webview.create_window(TITLE, server.address(app), width=1240, height=860, min_size=(420, 560),
                                 text_select=True, zoomable=True)

    def closing():
        if app.job.snapshot()["running"] and shell.confirm is not None:
            return shell.confirm("A job search is still running. Close Rolekeel and stop it?")
        return True

    view.events.closing += closing
    app.pick, app.close_window = _picker(webview, view), view.destroy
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
    if webview is None or not webview2_version():
        return shell.main()
    if already_running():
        show_existing()
        return 0
    try:
        show(webview, _open_workspace())
    except Exception as error:  # no console: the person has to see why nothing opened
        shell._tell(f"Rolekeel could not start.\n\n{error}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
