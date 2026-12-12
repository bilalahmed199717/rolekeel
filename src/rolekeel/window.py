"""Show the interface as its own window, without a browser's tabs and address bar, using a browser already installed.

Nothing is downloaded. Where no suitable browser is found, the default browser opens the address in a tab.
"""
import contextlib
import io
import os
import shutil
import subprocess
import sys
import webbrowser
from pathlib import Path

from . import lifecycle, sandbox

_NAMES = ("msedge", "microsoft-edge", "google-chrome", "chrome", "chromium", "chromium-browser", "brave-browser")
_WINDOWS = ("Microsoft/Edge/Application/msedge.exe", "Google/Chrome/Application/chrome.exe")
_MAC = ("/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")


def app_browser():
    """The path of a browser that can open an application window, or None."""
    for variable in ("PROGRAMFILES(X86)", "PROGRAMFILES", "LOCALAPPDATA"):
        for relative in _WINDOWS:
            candidate = Path(os.environ.get(variable) or "/nonexistent") / relative
            if candidate.is_file():
                return str(candidate)
    for candidate in _MAC:
        if Path(candidate).is_file():
            return candidate
    return next((found for found in map(shutil.which, _NAMES) if found), None)


def main():
    """The start without a console (the `rolekeel-app` shortcut): open the window, stop when it is closed."""
    from . import cli

    messages = io.StringIO()
    with contextlib.redirect_stderr(messages):
        code = cli.main(["app", "--quit-when-closed"])
    if code:
        _tell(messages.getvalue().strip() or "Rolekeel could not start.")
    return code


def _tell(text):
    """An error with no console to print to."""
    if lifecycle.blocked("a message box"):
        print(text, file=sys.stderr)
        return
    try:
        import ctypes
        ctypes.windll.user32.MessageBoxW(None, text[:1000], "Rolekeel", 0x10)
    except (AttributeError, OSError):
        print(text, file=sys.stderr)


def _system_confirm(text):
    """A Windows yes/no box, "No" preselected, in front of everything. A web request cannot answer it."""
    if lifecycle.blocked("a confirmation box (answered No)"):
        return False  # test mode: nothing is approved by a box nobody sees
    import ctypes
    yes_no, question, second_default, foreground, topmost = 0x4, 0x20, 0x100, 0x10000, 0x40000
    return ctypes.windll.user32.MessageBoxW(None, text[:1000], "Rolekeel: please confirm",
                                            yes_no | question | second_default | foreground | topmost) == 6


# elsewhere there is no dialog without extra libraries: the typed word in the window is the confirmation
confirm = _system_confirm if os.name == "nt" else None


def open_folder(path):
    sandbox.check(path, "That folder")
    if lifecycle.blocked("the folder window"):
        return
    if os.name == "nt":
        os.startfile(path)  # a folder inside the workspace, never a path taken from a request
        return
    subprocess.Popen(["open" if sys.platform == "darwin" else "xdg-open", str(path)],
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def open_window(url):
    if lifecycle.blocked("a browser window"):
        return
    browser = app_browser()
    if browser:
        try:
            subprocess.Popen([browser, f"--app={url}", "--window-size=1200,820"],
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return
        except OSError:
            pass
    webbrowser.open(url)
