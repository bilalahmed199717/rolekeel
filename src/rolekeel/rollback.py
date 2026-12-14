"""Going back to the previous version of Rolekeel, program and data, without losing or overwriting anything.

What the installer keeps: when it replaces an older program (the 0.1 script package or an older installed app) it first
saves ONE checked copy of the replaced program files, a .zip with the SHA-256 of every file, in
%LOCALAPPDATA%\\Rolekeel\\previous-program (outside your data folder and outside your documents). The next upgrade
replaces it; removing Rolekeel removes it unless you keep it. What Rolekeel saved of your data before the upgrade is
the checked copy made by upgrade.py.

`check` only reads and answers yes or no. `apply` (typed confirmation) then
  1. saves a fresh checked copy of the CURRENT data (so nothing made since the upgrade is lost),
  2. unpacks the data as it was before the upgrade into a NEW folder next to the current one (never into it),
  3. unpacks the previous program into a NEW folder next to the installation,
  4. writes a plain text file: what was done and how to undo it.
Nothing is overwritten or deleted, the current data and the current program stay as they are, and every step that makes
a folder makes it under a temporary name and renames it last, so a run that is killed leaves nothing half-made in place.
"""
import hashlib
import json
import os
import shutil
import subprocess
import zipfile
from datetime import datetime
from pathlib import Path

from . import cache, datafolder, sandbox, settings, upgrade
from .schema import WorkspaceError

PROGRAM_ZIP = "previous-program.zip"
PROGRAM_MANIFEST = "previous-program.json"
CONFIRM = "ROLL BACK"
README = "WHAT I DID AND HOW TO UNDO IT.txt"
LAUNCHER = "Start Rolekeel previous version.cmd"
SCRIPT_START = "from rolekeel import window; raise SystemExit(window.main())"  # how the 0.1 package started its window


class Refused(WorkspaceError):
    """Going back was not done; nothing was changed."""


def _hash(path):
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def _size(number):
    return f"{max(1, round(number / 1e3))} KB" if number < 1e6 else f"{number / 1e6:.1f} MB"


# ---------------------------------------------------------------------------------------------------- the program copy
def program_copy_folder():
    """Where the installer keeps the copy of the replaced program (the installer script uses the same rule)."""
    if os.environ.get("ROLEKEEL_CONFIG_DIR") or sandbox.active() or os.name != "nt" or not os.environ.get("LOCALAPPDATA"):
        base = settings.folder()
    else:
        base = Path(os.environ["LOCALAPPDATA"]) / "Rolekeel"
    return sandbox.check(base / "previous-program", "The folder for the previous program")


def program_copy():
    """The kept copy of the previous program, read back and compared with its list of hashes (reads only).
    -> {"present", "valid", "problem", "version", "kind", "files", "bytes", "made_at", "installed_in"}."""
    folder = program_copy_folder()
    found = {"present": False, "valid": False, "problem": "", "version": "", "kind": "", "files": 0, "bytes": 0,
             "made_at": "", "installed_in": ""}
    archive_path, manifest_path = folder / PROGRAM_ZIP, folder / PROGRAM_MANIFEST
    if not archive_path.is_file() and not manifest_path.is_file():
        found["problem"] = ("No copy of the previous program is kept. The installer keeps one when it replaces an older "
                            "version; this installation did not replace one.")
        return found
    found["present"] = True
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        files = manifest["files"]
        if not isinstance(files, dict) or not files:
            raise ValueError("no files listed")
        found.update(version=str(manifest.get("version", "")), kind=str(manifest.get("kind", "")), files=len(files),
                     bytes=int(manifest.get("zip_bytes", 0)), made_at=str(manifest.get("made_at", "")),
                     installed_in=str(manifest.get("installed_in", "")))
        if not archive_path.is_file():
            raise ValueError("the .zip file is missing")
        if _hash(archive_path) != manifest.get("zip_sha256"):
            raise ValueError("the .zip file is not the one that was saved (its checksum differs)")
        with zipfile.ZipFile(archive_path) as archive:
            if archive.testzip() is not None:
                raise ValueError("the .zip file is damaged")
            inside = {e.filename: e for e in archive.infolist() if not e.is_dir()}
            if set(inside) != set(files):
                raise ValueError("the .zip file holds a different set of files than its list")
            for name, wanted in files.items():
                digest = hashlib.sha256()
                with archive.open(inside[name]) as handle:
                    for block in iter(lambda: handle.read(1 << 20), b""):
                        digest.update(block)
                if digest.hexdigest() != wanted:
                    raise ValueError(f"{name} in the .zip file is damaged")
    except (OSError, ValueError, KeyError, TypeError, zipfile.BadZipFile) as error:
        found["problem"] = f"The kept copy of the previous program is damaged or incomplete ({error}). Nothing was changed."
        return found
    found["valid"] = True
    return found


def _tree(root):
    """{relative path: sha256} and the set of folders of whatever is in `root`, nothing left out."""
    files, folders = {}, set()
    for here, names, found in os.walk(root):
        for name in names:
            folders.add((Path(here) / name).relative_to(root).as_posix())
        for name in found:
            path = Path(here) / name
            files[path.relative_to(root).as_posix()] = _hash(path)
    return files, folders


def _unique(folder):
    """`folder`, or `folder (2)` ... : a name nobody uses yet."""
    path, number = Path(folder), 1
    while path.exists():
        number += 1
        path = Path(f"{folder} ({number})")
    return path


def unpack_program(install_dir, now=None):
    """The kept program into a NEW folder next to the installation -> its path. Made under a temporary name, every file
    compared with its hash, renamed last."""
    install_dir = Path(install_dir)
    copy = program_copy()
    if not copy["valid"]:
        raise Refused(copy["problem"])
    manifest = json.loads((program_copy_folder() / PROGRAM_MANIFEST).read_text(encoding="utf-8"))
    final = _unique(install_dir.parent / f"{install_dir.name} previous version")
    partial = _unique(final.parent / (final.name + ".partial"))
    sandbox.check(final, "The folder for the previous version")
    try:
        partial.mkdir(parents=True)
        with zipfile.ZipFile(program_copy_folder() / PROGRAM_ZIP) as archive:
            for entry in archive.infolist():
                parts = entry.filename.replace("\\", "/").split("/")
                if entry.filename.startswith(("/", "\\")) or ".." in parts or ":" in entry.filename:
                    raise Refused("The kept program holds an unsafe file name and was not unpacked.")
                out = partial / entry.filename
                if entry.is_dir():
                    out.mkdir(parents=True, exist_ok=True)
                    continue
                out.parent.mkdir(parents=True, exist_ok=True)
                with archive.open(entry) as source, open(out, "xb") as sink:
                    shutil.copyfileobj(source, sink)
        files, folders = _tree(partial)
        if files != manifest["files"]:
            raise Refused("The unpacked program does not match its list of checksums. Nothing was kept.")
        upgrade._checkpoint("rollback-program-unpacked")
        os.rename(partial, final)
    except (OSError, zipfile.BadZipFile) as error:
        shutil.rmtree(partial, ignore_errors=True)  # only the temporary folder this call made
        raise Refused(f"The previous program could not be unpacked: {error}")
    except Refused:
        shutil.rmtree(partial, ignore_errors=True)
        raise
    return final


# ---------------------------------------------------------------------------------------------------- the data copy
def last_upgrade(root):
    """The upgrade that took over this data folder -> its log entry, or None."""
    mine = [r for r in upgrade.history() if isinstance(r, dict) and r.get("state") == "done" and r.get("backup")
            and os.path.normcase(str(r.get("root"))) == os.path.normcase(str(root))]
    return mine[-1] if mine else None


def data_copy(root):
    """The checked copy of the data from before the upgrade (reads and hashes it again now)
    -> {"needed", "present", "valid", "problem", "path", "files", "folders", "hashes", "bytes", "made_at"}."""
    found = {"needed": False, "present": False, "valid": False, "problem": "", "path": "", "files": 0, "bytes": 0,
             "hashes": {}, "folders": [], "made_at": ""}
    entry = last_upgrade(root)
    if entry is None:
        found["problem"] = "Your data was not changed by an upgrade, so there is nothing of it to put back."
        return found
    found["needed"] = True
    path = Path(entry["backup"])
    found["path"] = str(path)
    if not path.is_file():
        found["problem"] = f"The safety copy that was saved before the upgrade is not there any more: {path}"
        return found
    found["present"] = True
    try:
        with zipfile.ZipFile(path) as archive:
            if archive.testzip() is not None:
                raise ValueError("the .zip file is damaged")
            listed = json.loads(archive.read(upgrade.MANIFEST).decode("utf-8")).get("sha256")
            if not isinstance(listed, dict) or "workspace.json" not in listed:
                raise ValueError("it lists no files")
            inside = {e.filename: e for e in archive.infolist()}
            if {n for n in inside if not n.endswith("/") and n != upgrade.MANIFEST} != set(listed):
                raise ValueError("it holds a different set of files than its list")
            for name, wanted in listed.items():
                digest = hashlib.sha256()
                with archive.open(inside[name]) as handle:
                    for block in iter(lambda: handle.read(1 << 20), b""):
                        digest.update(block)
                if digest.hexdigest() != wanted:
                    raise ValueError(f"{name} in it is damaged")
            found["folders"] = sorted(n[:-1] for n in inside if n.endswith("/"))
        found.update(hashes=listed, files=len(listed), bytes=path.stat().st_size, made_at=str(entry.get("id", ""))[:8])
    except (OSError, ValueError, KeyError, zipfile.BadZipFile) as error:
        found["present"], found["problem"] = True, f"The safety copy from before the upgrade is damaged ({error}). Nothing was changed."
        return found
    found["valid"] = True
    return found


def _records(text):
    """A tracker.json as {key: record}; None when it is not a list of records."""
    try:
        data = json.loads(text)
    except ValueError:
        return None
    if not isinstance(data, list):
        return None
    return {str(r.get("id", f"#{i}")) if isinstance(r, dict) else f"#{i}": r for i, r in enumerate(data)}


def _lines(text):
    return [l for l in text.splitlines() if l.strip()]


def changes_since(root, copy):
    """What was made or changed in the current data after the safety copy -> {"total", "lines": [plain words]}.
    Reads only."""
    before = copy["hashes"]
    now, _, _ = upgrade.snapshot(root)
    skip = lambda n: n == "workspace.json" or n.startswith(cache.FOLDER + "/")
    new = sorted(n for n in now if n not in before and not skip(n))
    changed = sorted(n for n in now if n in before and now[n] != before[n] and not skip(n))
    gone = sorted(n for n in before if n not in now and not skip(n))
    lines, counted = [], 0

    def area(names, folder):
        return [n for n in names if n.startswith(folder + "/")]

    for folder, word in (("vacancies", "vacancy"), ("documents", "document"), ("assessments", "assessment"),
                         ("prompts", "prompt")):
        added, edited, removed = area(new, folder), area(changed, folder), area(gone, folder)
        for number, what in ((len(added), "added"), (len(edited), "changed"), (len(removed), "removed")):
            if number:
                lines.append(f"{number} {word}{'s' if number != 1 else ''} {what}")
                counted += number
    rest = [n for n in (*new, *changed, *gone) if "/" not in n]
    archive = zipfile.ZipFile(copy["path"])
    try:
        if "tracker.json" in rest:
            old = _records(archive.read("tracker.json").decode("utf-8-sig")) if "tracker.json" in before else {}
            current = _records((Path(root) / "tracker.json").read_text(encoding="utf-8-sig")) if (Path(root) / "tracker.json").is_file() else {}
            if old is None or current is None:
                lines.append("the application tracker changed")
                counted += 1
            else:
                added = [k for k in current if k not in old]
                edited = [k for k in current if k in old and current[k] != old[k]]
                for number, what in ((len(added), "added"), (len(edited), "changed")):
                    if number:
                        lines.append(f"{number} application record{'s' if number != 1 else ''} {what}")
                        counted += number
            rest.remove("tracker.json")
        if "approvals.jsonl" in rest:
            old = _lines(archive.read("approvals.jsonl").decode("utf-8-sig")) if "approvals.jsonl" in before else []
            current = _lines((Path(root) / "approvals.jsonl").read_text(encoding="utf-8-sig")) if (Path(root) / "approvals.jsonl").is_file() else []
            extra = [l for l in current if l not in old]
            if extra:
                lines.append(f"{len(extra)} approval or sending record{'s' if len(extra) != 1 else ''} added")
                counted += len(extra)
            if [l for l in old if l not in current]:
                lines.append("approval records from before the upgrade differ")
                counted += 1
            rest.remove("approvals.jsonl")
    finally:
        archive.close()
    for name in rest:
        lines.append(f"{name} {'is new' if name in new else 'was removed' if name in gone else 'changed'}")
        counted += 1
    return {"total": counted, "lines": lines}


# ---------------------------------------------------------------------------------------------------- check
def installed_in():
    """The folder this program is installed in; None when Rolekeel does not run from an installation."""
    import sys
    return Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else None


def check(root, install_dir=None):
    """Read-only: can Rolekeel go back? -> {"ok", "answer", "reasons", "lines", ...}. Changes nothing, creates nothing."""
    root = Path(root)
    install_dir = Path(install_dir) if install_dir else installed_in()
    reasons, lines = [], []
    data = data_copy(root)
    program = program_copy()
    lost = None
    if data["needed"]:
        if data["valid"]:
            lines.append(f"Your data from before the upgrade: saved and checked ({data['files']} files, {_size(data['bytes'])}) in {data['path']}")
            try:
                lost = changes_since(root, data)
            except (OSError, upgrade.UpgradeBlocked, zipfile.BadZipFile, KeyError, ValueError) as error:
                reasons.append(f"Rolekeel could not read your current data to compare it ({error}).")
        else:
            reasons.append(data["problem"])
    else:
        lines.append(data["problem"])
    if program["valid"]:
        lines.append(f"The previous program: saved and checked ({program['files']} files, {_size(program['bytes'])}, "
                     f"{program['kind'] or 'program'} {program['version']})".replace("  ", " ").replace(" )", ")"))
    else:
        reasons.append(program["problem"])
    if install_dir is None:
        reasons.append("Rolekeel is not running from an installation, so there is no place next to it for the previous version.")
    elif not install_dir.parent.is_dir():
        reasons.append(f"The folder {install_dir.parent} is not there.")
    if lost is not None:
        if lost["total"]:
            lines.append("What you would not have in the previous version, because you made it after the upgrade ("
                         f"{lost['total']} change{'s' if lost['total'] != 1 else ''}): " + "; ".join(lost["lines"])
                         + ". All of it stays in your current data and in a fresh safety copy that is made first; nothing is deleted.")
        else:
            lines.append("You have made no changes since the upgrade, so nothing would be missing in the previous version.")
    ok = not reasons
    return {"ok": ok, "answer": "YES, you can go back." if ok else "NO, you cannot go back.", "reasons": reasons,
            "lines": lines, "lost": lost, "data": {k: v for k, v in data.items() if k != "hashes"},
            "program": program, "install_dir": str(install_dir or "")}


def report(result):
    """The check as lines of plain text."""
    out = [result["answer"], *[f"- {line}" for line in result["lines"]]]
    out += [f"- Why not: {reason}" for reason in result["reasons"]]
    if result["ok"]:
        out.append("Going back keeps this version installed and working, changes nothing in your current data, and makes "
                   "a new folder for the previous program and a new folder with your data for it.")
    return out


# ---------------------------------------------------------------------------------------------------- apply
def _launcher(folder, data_folder):
    """A small .cmd that starts the previous program on the restored data (it would otherwise read the current folder)."""
    if (folder / "Rolekeel.exe").is_file():
        command = 'start "" "%~dp0Rolekeel.exe"'
    elif (folder / "runtime" / "pythonw.exe").is_file():
        command = f'start "" "%~dp0runtime\\pythonw.exe" -I -c "{SCRIPT_START}"'
    else:
        return None
    path = folder / LAUNCHER
    # UTF-8 with the code page switched to match, so that a folder name with accents or other scripts survives
    path.write_text("@echo off\nchcp 65001 >nul\nrem Starts the previous Rolekeel version on the restored copy of your data.\n"
                    f'set "ROLEKEEL_HOME={data_folder}"\ncd /d "%~dp0"\n{command}\n', encoding="utf-8")
    return path


def _start_menu_folder():
    if sandbox.active():
        return sandbox.root() / "Start Menu" / "Programs"
    return Path(os.environ["APPDATA"]) / "Microsoft" / "Windows" / "Start Menu" / "Programs"


def _shortcut(launcher, name):
    """The Start menu entry, made only on request -> its path."""
    folder = sandbox.check(_start_menu_folder(), "The Start menu folder")
    folder.mkdir(parents=True, exist_ok=True)
    link = _unique(folder / f"{name}.lnk")
    script = ("$s = (New-Object -ComObject WScript.Shell).CreateShortcut($env:RK_LINK); $s.TargetPath = $env:RK_TARGET; "
              "$s.WorkingDirectory = $env:RK_FOLDER; $s.Description = 'Rolekeel, previous version'; $s.Save()")
    run = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", script], capture_output=True, text=True,
                         env={**os.environ, "RK_LINK": str(link), "RK_TARGET": str(launcher), "RK_FOLDER": str(launcher.parent)})
    if run.returncode != 0 or not link.is_file():
        raise Refused("The Start menu entry could not be made. The previous version itself was unpacked and works.")
    return link


def _explain(done):
    shortcut = (f"- A Start menu entry named {done['shortcut'].stem} (delete it like any shortcut).\n" if done.get("shortcut")
                else "- No Start menu entry was made (you did not ask for one).\n")
    return (
        "WHAT ROLEKEEL DID WHEN YOU WENT BACK, AND HOW TO UNDO IT\n"
        f"Made on {done['at']}.\n\n"
        "What I did\n"
        f"- Saved a fresh, checked copy of your CURRENT data: {done['safety']}\n"
        f"  (everything you have now is in it and in your current data folder).\n"
        + (f"- Unpacked your data as it was BEFORE the upgrade into a NEW folder: {done['data']}\n" if done["as_before"]
           else f"- No upgrade had changed your data, so I put a copy of it as it is now into a NEW folder: {done['data']}\n") +
        f"  (every file compared with its checksum; the folder was not opened or changed).\n"
        f"- Unpacked the previous program into a NEW folder: {done['program']}\n"
        f"  Start it with: {done['launcher'] or '(its own start file)'}\n"
        "  The start file tells the previous version to use the restored data folder, not your current one.\n"
        + shortcut +
        "\nWhat I did NOT do\n"
        f"- The current Rolekeel ({done['install']}) is still installed and works as before.\n"
        f"- Your current data folder ({done['current']}) was not opened for writing, changed or moved. Nothing was deleted.\n\n"
        "Use the previous version\n"
        "- Close Rolekeel first (the two versions cannot run together), then start the previous version with the start file above.\n"
        + ("- Records you made after the upgrade are not in the restored folder; they are in your current folder.\n\n"
           if done["as_before"] else
           "- What you record in the previous version stays in the new folder; your current folder does not get it.\n\n") +
        "How to undo this\n"
        "- Nothing has to be undone for the current version; it was never changed.\n"
        f"- To remove what I made, delete these two folders yourself, when you no longer need them: {done['program']} and {done['data']}.\n"
        "  Check first that the restored folder holds nothing you want to keep. Your safety copies stay where they are.\n"
        "- To go forward again with the restored data: start the current Rolekeel, open Your data and choose that folder\n"
        f"  (or run: rolekeel-cli data --use \"{done['data']}\")"
        + ("; Rolekeel then asks before it saves a checked copy and upgrades it.\n" if done["as_before"] else ".\n") +
        "- To use your current data again, just start the current Rolekeel as usual.\n")


def apply(root, install_dir=None, confirm="", shortcut=False, now=None):
    """Go back (see the module text). `confirm` is the typed text ROLL BACK, or what the window's confirm box stands for.
    -> {"data", "program", "safety", "readme", "launcher", "shortcut"}."""
    root = Path(root)
    install_dir = Path(install_dir) if install_dir else installed_in()
    if str(confirm).strip() != CONFIRM:
        raise Refused(f"Not confirmed. Type {CONFIRM} to go back; nothing was changed.")
    result = check(root, install_dir)
    if not result["ok"]:
        raise Refused("Going back is not possible, and nothing was changed: " + " ".join(result["reasons"]))
    data = data_copy(root)
    stamp = (now or datetime.now()).strftime("%Y-%m-%d-%H%M%S")
    run_id = (now or datetime.now()).strftime("%Y%m%dT%H%M%S%f")
    entry = {"id": run_id, "root": str(root), "kind": "rollback", "state": "started"}
    upgrade._note(entry)
    made = []
    try:
        files, folders, size = upgrade.snapshot(root)  # fails, and changes nothing, when a file cannot be read
        safety = upgrade.make_copy(root, files, folders, size, label="before-rollback")
        upgrade._note({**entry, "state": "safety-copy", "safety_backup": str(safety)})
        upgrade._checkpoint("rollback-after-backup")
        if not data["needed"]:  # no upgrade changed the data: the previous program gets a copy of it as it is now
            data = {"path": safety, "hashes": files, "folders": folders}
        as_before = data["path"] != safety
        kind = "before-upgrade" if as_before else "for-previous-version"
        target = _unique(root.parent / f"{root.name}-{kind}-{stamp}")
        partial = _unique(root.parent / (target.name + ".partial"))
        datafolder.unpack(data["path"], partial)
        made.append(partial)
        again, again_folders = upgrade.snapshot(partial)[:2]
        if again != data["hashes"] or set(again_folders) != set(data["folders"]):
            raise Refused("The restored data does not match the safety copy, so it was not kept.")
        upgrade._checkpoint("rollback-after-data")
        os.rename(partial, target)
        made = [target]
        program = unpack_program(install_dir, now)
        launcher = _launcher(program, target)
        done = {"at": (now or datetime.now()).strftime("%Y-%m-%d %H:%M"), "safety": str(safety), "data": str(target),
                "program": str(program), "launcher": str(launcher or ""), "install": str(install_dir), "current": str(root),
                "as_before": as_before}
        if shortcut:
            if launcher is None:
                raise Refused("The previous program has no known way to start, so no Start menu entry was made.")
            done["shortcut"] = _shortcut(launcher, f"{install_dir.name} previous version")
        text = _explain(done)
        readme = program / README
        readme.write_text(text, encoding="utf-8-sig")
        try:
            (safety.parent / f"rolekeel-what-I-did-{stamp}.txt").write_text(text, encoding="utf-8-sig")
        except OSError:
            pass  # the copy beside the safety backup is a convenience
    except Refused:
        _cleanup(made)
        upgrade._note({**entry, "state": "refused"})
        raise
    except (OSError, upgrade.UpgradeBlocked, WorkspaceError) as error:
        _cleanup(made)
        upgrade._note({**entry, "state": "failed", "reason": str(error)})
        if isinstance(error, WorkspaceError):
            raise
        raise Refused(f"Going back failed, and your current data and program are as they were: {error}")
    upgrade._note({**entry, "state": "done-rollback", "safety_backup": str(safety), "data": str(target), "program": str(program)})
    return {"data": str(target), "program": str(program), "safety": str(safety), "readme": str(readme),
            "launcher": str(launcher or ""), "shortcut": str(done.get("shortcut", ""))}


def _cleanup(made):
    """Take away only the temporary folder this run made (a finished folder is kept: it is verified and harmless)."""
    for folder in made:
        if folder.name.endswith(".partial") or ".partial" in folder.name:
            shutil.rmtree(folder, ignore_errors=True)
