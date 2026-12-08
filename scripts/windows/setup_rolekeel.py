"""Install or remove Rolekeel for the current Windows user. Shipped inside the Windows folder build.

Copies the program to %LOCALAPPDATA%\\Programs\\Rolekeel and adds Start menu and desktop shortcuts. Needs no
administrator rights, downloads nothing and changes no settings. Your data (the .rolekeel folder in your user folder)
is never touched, neither on install nor on removal.
"""
import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
MARKER = "rolekeel-install.txt"  # only a folder holding this is ever replaced or removed
START = "from rolekeel import window; raise SystemExit(window.main())"
SHORTCUT = ("$s = (New-Object -ComObject WScript.Shell).CreateShortcut($env:RK_LINK); $s.TargetPath = $env:RK_TARGET; "
            "$s.Arguments = $env:RK_ARGUMENTS; $s.WorkingDirectory = $env:RK_FOLDER; "
            "$s.Description = 'Rolekeel career manager'; $s.Save()")


def default_target():
    return Path(os.environ["LOCALAPPDATA"]) / "Programs" / "Rolekeel"


def shortcut_folders():
    found = [Path(os.environ["APPDATA"]) / "Microsoft" / "Windows" / "Start Menu" / "Programs"]
    desktop = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command",
                              "[Environment]::GetFolderPath('Desktop')"], capture_output=True, text=True).stdout.strip()
    return found + ([Path(desktop)] if desktop else [])


def make_shortcut(folder, target):
    environment = {**os.environ, "RK_LINK": str(folder / "Rolekeel.lnk"),
                   "RK_TARGET": str(target / "runtime" / "pythonw.exe"), "RK_ARGUMENTS": f'-I -c "{START}"',
                   "RK_FOLDER": str(target)}
    subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", SHORTCUT], env=environment, check=True)


def check_replaceable(target):
    if target.exists() and any(target.iterdir()) and not (target / MARKER).is_file():
        raise SystemExit(f"{target} holds something else. Nothing was changed.")


def install(target, folders):
    source = HERE / "runtime"
    if not (source / "pythonw.exe").is_file():
        raise SystemExit("The runtime folder is missing. Extract the whole zip file first.")
    check_replaceable(target)
    if target.exists():
        shutil.rmtree(target)
    target.mkdir(parents=True)
    (target / MARKER).write_text("Rolekeel program files. Your data is not kept here.\n", encoding="utf-8")
    shutil.copytree(source, target / "runtime")
    for name in ("setup_rolekeel.py", "Uninstall Rolekeel.cmd", "READ ME FIRST.txt"):
        shutil.copy(HERE / name, target / name)
    for folder in folders:
        make_shortcut(folder, target)
    print(f"Installed to {target}.\nStart it from the Start menu or the desktop shortcut named Rolekeel.")


def uninstall(target, folders):
    if not (target / MARKER).is_file():
        raise SystemExit(f"No Rolekeel installation at {target}. Nothing was changed.")
    # a daily task would otherwise keep pointing at a program that is gone
    subprocess.run([str(target / "runtime" / "python.exe"), "-I", "-m", "rolekeel", "schedule", "remove"],
                   capture_output=True)
    for folder in folders:
        (folder / "Rolekeel.lnk").unlink(missing_ok=True)
    # this program runs from inside the folder, so Windows removes it a moment after we exit
    # one command line, not a list: cmd does not understand the quoting Python would add inside an argument
    subprocess.Popen('cmd /d /c ping -n 3 127.0.0.1 >nul & rmdir /s /q "%RK_REMOVE%"',
                     env={**os.environ, "RK_REMOVE": str(target)}, cwd=str(target.parent),
                     creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    print("Rolekeel was removed. Your data was kept.")


def main():
    parser = argparse.ArgumentParser(description="Install or remove Rolekeel for this user.")
    parser.add_argument("action", choices=("install", "uninstall"))
    parser.add_argument("--target", type=Path, help="another folder to install to")
    parser.add_argument("--shortcuts", type=Path, help="put shortcuts here instead of Start menu and desktop")
    args = parser.parse_args()
    target = (args.target or default_target()).resolve()
    folders = [args.shortcuts.resolve()] if args.shortcuts else shortcut_folders()
    (install if args.action == "install" else uninstall)(target, folders)


if __name__ == "__main__":
    sys.exit(main())
