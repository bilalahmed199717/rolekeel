"""A Windows notification after the daily search, from the installed app.

Only counts are shown: no vacancy or employer text, so nothing from a web page reaches the notification or the helper
that shows it. Windows' own PowerShell does the showing; the text travels in an environment variable, not in the command."""
import os
import subprocess
from xml.sax.saxutils import escape

APP_ID = "Rolekeel.Desktop"  # the installer registers its name and icon for notifications

_SCRIPT = (
    "$ErrorActionPreference='Stop';"
    "$null=[Windows.UI.Notifications.ToastNotificationManager,Windows.UI.Notifications,ContentType=WindowsRuntime];"
    "$null=[Windows.Data.Xml.Dom.XmlDocument,Windows.Data.Xml.Dom.XmlDocument,ContentType=WindowsRuntime];"
    "$x=New-Object Windows.Data.Xml.Dom.XmlDocument;$x.LoadXml($env:ROLEKEEL_TOAST);"
    "[Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier($env:ROLEKEEL_TOAST_APP)"
    ".Show([Windows.UI.Notifications.ToastNotification]::new($x))"
)


def summary(results):
    """The sentence for one discovery run, or "" when there is nothing worth interrupting you for."""
    found = sum(len(r.get("added") or []) for r in results)
    failed = sum(1 for r in results if r.get("error"))
    parts = []
    if found:
        parts.append(f"{found} new job{'s' if found != 1 else ''} found.")
    if failed:
        parts.append(f"{failed} job source{'s' if failed != 1 else ''} could not be read.")
    return " ".join(parts)


def available():
    return os.name == "nt"


def send(text, title="Rolekeel", app_id=APP_ID, run=subprocess.run):
    """Show one notification -> True when Windows accepted it. Never raises."""
    if not (text and available()):
        return False
    xml = (f'<toast><visual><binding template="ToastGeneric"><text>{escape(title)}</text>'
           f"<text>{escape(text)}</text></binding></visual></toast>")
    program = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "WindowsPowerShell", "v1.0",
                           "powershell.exe")
    try:
        result = run([program, "-NoProfile", "-NonInteractive", "-Command", _SCRIPT], capture_output=True, timeout=30,
                     env={**os.environ, "ROLEKEEL_TOAST": xml, "ROLEKEEL_TOAST_APP": app_id},
                     creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except (OSError, subprocess.SubprocessError):
        return False
    return result.returncode == 0
