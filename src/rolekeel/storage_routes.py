"""The window's storage settings: where the data is, moving it, backups, exports and saving copies.

A folder or file is only ever chosen in a dialog of the operating system, opened here and held here: no path is taken
from a request. Changes are confirmed on screen.
"""
import shutil
from pathlib import Path

from . import datafolder, recovery, rollback, sandbox, schedule, settings
from .schema import WorkspaceError

PURPOSES = {"data": "folder", "backup": "folder", "export": "folder", "restore-folder": "folder",
            "restore-file": "backup"}
NO_PICKER = ("Choosing folders needs the Microsoft WebView2 runtime, which was not found. Install it from Microsoft "
             "(https://developer.microsoft.com/microsoft-edge/webview2/), then start Rolekeel again. "
             "Rolekeel installs nothing by itself.")


def state(server):
    ws = server.workspace
    saved = settings.load()
    files = list(datafolder._files(ws.root))
    return {"data": str(ws.root), "export_folder": saved.get("export_folder", ""), "files": len(files),
            "bytes": sum(p.stat().st_size for p, _ in files), "can_choose": server.pick is not None,
            "picked": {k: str(v) for k, v in server.picked.items()},
            "backup_default": str(datafolder.default_backup_folder()),
            "backup_default_exists": datafolder.default_backup_folder().is_dir(),
            "restore_default": str(datafolder.default_restore_folder(ws))}


def _picked(server, purpose):
    if purpose not in server.picked:
        raise WorkspaceError("Choose a folder or file first.")
    return server.picked[purpose]


def choose(server, body):
    purpose = body.get("purpose")
    if not isinstance(purpose, str) or purpose not in PURPOSES:
        raise WorkspaceError("Unknown choice.")
    if server.pick is None:
        raise WorkspaceError(NO_PICKER)
    server.picked.pop(purpose, None)
    path = server.pick(PURPOSES[purpose], "")
    if not path:
        return {"chosen": "", "preview": None}
    sandbox.check(path, "What you chose")
    preview = datafolder.preview(server.workspace, path) if purpose == "data" else None
    if purpose == "backup":
        datafolder.check_backup_folder(server.workspace, path)  # refused now, not shown as chosen
    if purpose == "restore-file":
        datafolder.check_backup_file(path)  # a PDF is refused now, not after a folder was chosen too
    server.picked[purpose] = path
    return {"chosen": str(path), "preview": preview}


def _confirm(server, question):
    if not server.asking.acquire(blocking=False):
        raise PermissionError("A confirmation is already waiting on your screen.")
    try:
        if server.confirm is not None and not server.confirm(question):
            raise WorkspaceError("You did not confirm. Nothing was changed.")
    finally:
        server.asking.release()


def _idle(server):
    if server.job.snapshot()["running"]:
        raise PermissionError("Wait until the job search has finished.")


def _follow_schedule(server, old, new):
    """A daily task names its data folder, so it has to move with the data."""
    at = schedule.time_of(old, run=server.run_command)
    if not at:
        return ""
    try:
        schedule.install(new, at, run=server.run_command)
        schedule.remove(old, run=server.run_command)
    except WorkspaceError as error:
        return f"The daily run still reads the old folder. Set it again under Sources. ({error})"
    return f"The daily run at {at} now uses the new folder."


def move(server, body):
    _idle(server)
    target = _picked(server, "data")
    plan = datafolder.preview(server.workspace, target)
    what = {"move": f"Copy {plan['files']} files to\n{plan['to']}\nand use that folder from now on?\n\n"
                    "The old folder is kept unchanged.",
            "new": f"The current data folder cannot be read, so nothing can be copied from it. Start a new, empty data "
                   f"folder in\n{plan['to']}\nand use it from now on?\n\nThe old folder is not touched.",
            }.get(plan["action"], f"Use the Rolekeel data already in\n{plan['to']}?\n\nNothing is copied or deleted.")
    _confirm(server, what)
    with server.writing:
        _idle(server)
        old = server.workspace
        server.workspace = datafolder.switch(old, target)
    server.picked.pop("data", None)
    note = _follow_schedule(server, old, server.workspace)
    return {"data": str(server.workspace.root), "previous": str(old.root), "action": plan["action"], "schedule": note}


def backup(server, body):
    """A backup into the chosen folder, or into the default one (Documents\\Rolekeel backups), which is only made now. The
    default is never taken from the request; the first time it is made, a system box asks first."""
    chosen = server.picked.get("backup")
    if chosen is None:
        chosen = sandbox.check(datafolder.default_backup_folder(), "The backup folder")
        datafolder.check_backup_folder(server.workspace, chosen)
        if not Path(chosen).is_dir():
            synced = "\n\nThis folder is inside OneDrive, which copies it to the internet." if "onedrive" in str(chosen).casefold() else ""
            _confirm(server, f"Create the folder\n{chosen}\nand save a backup of your data there?\n\nThe backup is one .zip file "
                             f"with your personal data. It is not encrypted.{synced}")
    folder = Path(chosen)
    before = set(folder.glob("rolekeel-backup-*.zip")) if folder.is_dir() else set()
    with server.writing:
        try:
            target = datafolder.backup(server.workspace, chosen)
        except MemoryError:  # never leave half a backup that looks like a whole one
            for leftover in set(folder.glob("rolekeel-backup-*.zip")) - before:
                leftover.unlink(missing_ok=True)
            raise
    return {"saved": str(target)}


def restore(server, body):
    _idle(server)
    source = _picked(server, "restore-file")
    target = server.picked.get("restore-folder") or datafolder.default_restore_folder(server.workspace)
    sandbox.check(target, "The restore folder")
    _confirm(server, f"Restore the backup into\n{target}\nand use that folder from now on?\n\n"
                     "Your current folder is kept unchanged.")
    with server.writing:
        _idle(server)
        old = server.workspace
        existed = Path(target).is_dir()
        fresh = not existed or not any(Path(target).iterdir())  # restore only goes into a new or empty folder
        try:
            server.workspace = datafolder.restore(source, target, old.root)
        except MemoryError:  # take back what the half-done restore made there, and nothing else
            if fresh:
                shutil.rmtree(target, ignore_errors=True)
                if existed:
                    Path(target).mkdir(exist_ok=True)
            raise
    server.picked.clear()
    note = _follow_schedule(server, old, server.workspace)
    return {"data": str(server.workspace.root), "previous": str(old.root), "schedule": note}


def set_export_folder(server, body):
    path = datafolder.check_folder(_picked(server, "export"))
    settings.save(export_folder=path)
    return {"export_folder": str(path)}


def export_history(server, body):
    folder = settings.load().get("export_folder")
    if not folder:
        raise WorkspaceError("Choose an export folder first.")
    with server.writing:
        return {"saved": str(datafolder.export_history(server.workspace, folder))}


def open_folder(server, body):
    what = str(body.get("what"))
    folder = {"data": server.workspace.root, "export": settings.load().get("export_folder")}.get(what)
    if not folder or not Path(folder).is_dir():
        raise WorkspaceError("That folder is not there yet.")
    server.opener(folder)
    return {}


def save_as(server, body):
    if server.pick is None:
        raise WorkspaceError(NO_PICKER)
    vacancy_id, name = str(body.get("id", "")), Path(str(body.get("name", ""))).name
    server.workspace.vacancy(vacancy_id)
    if not (server.workspace.documents / vacancy_id / name).is_file():
        raise WorkspaceError("That document is not there.")
    target = server.pick("save", name)
    if not target:
        return {"saved": ""}
    return {"saved": str(datafolder.copy_out(server.workspace, vacancy_id, name, target, replace=True))}


def recover(server, body):
    _idle(server)
    name = str(body.get("name", ""))
    item = next((p for p in recovery.problems(server.workspace) if p["name"] == name), None)
    if item is None or not item["can_recover"]:
        raise WorkspaceError("There is nothing to recover for that file.")
    _confirm(server, f"{item['message']}\n\nThe damaged file is kept in the damaged folder. Recover now?")
    with server.writing:
        _idle(server)
        return recovery.recover(server.workspace, name)


def rollback_check(server, body):
    """Reads only: can Rolekeel go back to the previous version, and what would be missing there."""
    result = rollback.check(server.workspace.root)
    return {**result, "text": rollback.report(result)}


def rollback_apply(server, body):
    """One confirmation in the system box; its yes stands for the typed words ROLL BACK of the command line."""
    _idle(server)
    result = rollback.check(server.workspace.root)
    if not result["ok"]:
        raise WorkspaceError("Going back is not possible, and nothing was changed: " + " ".join(result["reasons"]))
    _confirm(server, "Go back to the previous version of Rolekeel?\n\n" + "\n".join(result["lines"])
             + "\n\nRolekeel first saves a fresh checked copy of your current data, then makes two NEW folders: your data as it "
               "was before the upgrade (or as it is now, if no upgrade changed it), and the previous program. This version stays installed and nothing is changed or deleted.")
    with server.writing:
        _idle(server)
        done = rollback.apply(server.workspace.root, None, rollback.CONFIRM)
    return done


ROUTES = {"/api/rollback/check": rollback_check, "/api/rollback/go-back": rollback_apply, "/api/storage/recover": recover, "/api/storage/choose": choose, "/api/storage/move": move, "/api/storage/backup": backup,
          "/api/storage/restore": restore, "/api/storage/export-folder": set_export_folder,
          "/api/storage/export": export_history, "/api/storage/open": open_folder, "/api/vacancy/save-as": save_as}
