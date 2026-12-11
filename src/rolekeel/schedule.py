"""Run `daily` automatically, using the operating system's own scheduler. Nothing is scheduled unless you ask.

On Windows this creates or removes one Task Scheduler entry for your own account (no administrator rights). Elsewhere it
prints the crontab line for you to add. The scheduled run reads your sources and writes a report; it cannot approve,
submit or send anything.
"""
import hashlib
import importlib.metadata
import os
import re
import subprocess
import sys
import tempfile
from datetime import date
from pathlib import Path
from xml.sax.saxutils import escape

from . import sandbox
from .schema import WorkspaceError

_REAL_RUN = subprocess.run


def task_name(ws):
    return f"Rolekeel daily {hashlib.sha256(str(ws.root).casefold().encode()).hexdigest()[:8]}"


def archive():
    """The single-file build this runs from, or None."""
    path = Path(__file__).parents[1]
    return path if path.is_file() else None


def command(ws):
    if getattr(sys, "frozen", False):  # the desktop app: its own program runs the command, without a window
        program = Path(sys.executable).with_name("Rolekeel.exe")
        return [str(program), "--workspace", str(ws.root), "daily", "--save"]
    python = Path(sys.executable)
    quiet = python.with_name("pythonw.exe")  # no console window flashes up on Windows
    program = [str(archive())] if archive() else ["-m", "rolekeel"]
    return [str(quiet if os.name == "nt" and quiet.is_file() else python), *program, "--workspace", str(ws.root),
            "daily", "--save"]


def installed_package():
    if getattr(sys, "frozen", False) or archive():
        return True
    try:
        importlib.metadata.version("rolekeel")
        return True
    except importlib.metadata.PackageNotFoundError:
        return False


def _time(value):
    if not re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", value or ""):
        raise WorkspaceError("Give the time as HH:MM, for example 08:30.")
    return value


# not on the hour: Jobicy asks scheduled readers to avoid minute 00
def describe(ws, at="08:17"):
    _time(at)
    line = subprocess.list2cmdline(command(ws))
    if os.name == "nt":
        return [f"Windows Task Scheduler entry '{task_name(ws)}', every day at {at}, running:", f"  {line}",
                "Add it with: rolekeel schedule install"]
    hour, minute = at.split(":")
    import shlex
    return ["Add this line with `crontab -e`:", f"  {int(minute)} {int(hour)} * * * {shlex.join(command(ws))}"]


def _schtasks(arguments, run):
    if os.name != "nt":
        raise WorkspaceError("Automatic registration is for Windows. Use: rolekeel schedule show")
    # a task outlives the sandbox: Windows would later run it without one
    if sandbox.active() and run is _REAL_RUN and arguments[0] in ("/Create", "/Delete"):
        raise WorkspaceError("The test sandbox is on, so the Windows Task Scheduler is not changed.")
    result = run(["schtasks", *arguments], capture_output=True, text=True, errors="replace")
    if result.returncode:
        raise WorkspaceError(f"Task Scheduler said: {(result.stderr or result.stdout).strip()[:200]}")
    return result.stdout


def task_xml(ws, at="08:17", today=None):
    """The Task Scheduler definition: daily at `at`, for the current user only (no administrator rights, no password
    stored), also on battery, and run as soon as possible when the computer was off or asleep at that time."""
    _time(at)
    program, *rest = command(ws)
    start = f"{(today or date.today()).isoformat()}T{at}:00"
    return (
        '<?xml version="1.0" encoding="UTF-16"?>\n'
        '<Task version="1.2" xmlns="http://schemas.microsoft.com/windows/2004/02/mit/task">\n'
        f"  <RegistrationInfo><Description>{escape(f'Rolekeel daily search for {ws.root}')}</Description>"
        "</RegistrationInfo>\n"
        f"  <Triggers><CalendarTrigger><StartBoundary>{start}</StartBoundary><Enabled>true</Enabled>"
        "<ScheduleByDay><DaysInterval>1</DaysInterval></ScheduleByDay></CalendarTrigger></Triggers>\n"
        '  <Principals><Principal id="Author"><LogonType>InteractiveToken</LogonType>'
        "<RunLevel>LeastPrivilege</RunLevel></Principal></Principals>\n"
        "  <Settings><MultipleInstancesPolicy>IgnoreNew</MultipleInstancesPolicy>"
        "<DisallowStartIfOnBatteries>false</DisallowStartIfOnBatteries>"
        "<StopIfGoingOnBatteries>false</StopIfGoingOnBatteries><StartWhenAvailable>true</StartWhenAvailable>"
        "<AllowStartOnDemand>true</AllowStartOnDemand><Enabled>true</Enabled><Hidden>false</Hidden></Settings>\n"
        f'  <Actions Context="Author"><Exec><Command>{escape(program)}</Command>'
        f"<Arguments>{escape(subprocess.list2cmdline(rest))}</Arguments></Exec></Actions>\n"
        "</Task>\n")


def install(ws, at="08:17", run=subprocess.run):
    if not installed_package():
        raise WorkspaceError("Install Rolekeel first (python -m pip install .), so the scheduled run can find it.")
    definition = task_xml(ws, _time(at))
    if os.name == "nt" and sandbox.active() and run is _REAL_RUN:  # refuse before anything is written
        raise WorkspaceError("The test sandbox is on, so the Windows Task Scheduler is not changed.")
    handle = tempfile.NamedTemporaryFile("w", encoding="utf-16", suffix=".xml", delete=False)
    try:
        with handle:
            handle.write(definition)
        _schtasks(["/Create", "/F", "/TN", task_name(ws), "/XML", handle.name], run)
    finally:
        Path(handle.name).unlink(missing_ok=True)


def installed(ws, run=subprocess.run):
    """Is the task registered? Asks only; changes nothing."""
    if os.name != "nt":
        return False
    try:
        return run(["schtasks", "/Query", "/TN", task_name(ws)], capture_output=True, text=True,
                   errors="replace").returncode == 0
    except OSError:
        return False


def time_of(ws, run=subprocess.run):
    """The time of day the registered task runs at, or "" when there is none."""
    if os.name != "nt":
        return ""
    try:
        result = run(["schtasks", "/Query", "/TN", task_name(ws), "/XML"], capture_output=True, text=True,
                     errors="replace")
    except OSError:
        return ""
    found = re.search(r"<StartBoundary>[^<]*T(\d\d:\d\d)", result.stdout or "") if not result.returncode else None
    return found.group(1) if found else ""


def remove(ws, run=subprocess.run):
    _schtasks(["/Delete", "/F", "/TN", task_name(ws)], run)
