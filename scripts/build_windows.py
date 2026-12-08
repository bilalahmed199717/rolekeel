"""Build the self-contained Windows folder and zip: nobody needs to install Python.

    python scripts/build_windows.py --python <folder of a relocatable CPython 3.11+> [--packages <site-packages>]

The runtime is copied from a folder you already have (for example a python-build-standalone build); nothing is
downloaded. --packages adds the optional PDF and phone number libraries from an environment where they are installed.
Output: dist/Rolekeel-windows/ and dist/Rolekeel-windows.zip. Nothing is code signed, so Windows warns before first use.
"""
import argparse
import shutil
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "src"))
from rolekeel import __version__  # noqa: E402

LEAVE_OUT = ("__pycache__", "*.pyc", "*.pdb", "test", "tests", "idlelib", "tkinter", "turtledemo", "ensurepip",
             "lib2to3", "site-packages", "_tkinter.pyd", "tcl86t.dll", "tk86t.dll", "_test*.pyd", "venv")
OPTIONAL = ("pypdf", "phonenumbers")
# one line, read whole before it runs: uninstalling deletes this very file, and leaving the folder lets it be removed
INSTALL = ('@echo off\r\ncd /d "%TEMP%" & "%~dp0runtime\\python.exe" -I "%~dp0setup_rolekeel.py" {action} & '
           'echo. & pause & exit /b\r\n')
READ_ME = """Rolekeel {version} for Windows

INSTALL   Extract the whole zip file, then double-click "Install Rolekeel.cmd".
          No administrator rights and no Python installation are needed.
START     Start menu or desktop shortcut "Rolekeel". It opens in its own window (Microsoft Edge or Chrome).
REMOVE    Double-click "Uninstall Rolekeel.cmd" in the installation folder
          (%LOCALAPPDATA%\\Programs\\Rolekeel). Your data is kept.

This build is not code signed. Windows may show "Windows protected your PC"; only continue if you got the file from a
source you trust. Your data stays on this computer, in the .rolekeel folder inside your user folder.
Licences: LICENSE.txt in this folder and in runtime\\.
"""


def build(python, packages=None, output=REPO / "dist"):
    python, output = Path(python).resolve(), Path(output).resolve()
    if not ((python / "python.exe").is_file() and (python / "pythonw.exe").is_file() and (python / "Lib").is_dir()):
        raise SystemExit(f"{python} is not a Windows Python folder with python.exe, pythonw.exe and Lib.")
    folder = output / "Rolekeel-windows"
    if folder.exists():
        shutil.rmtree(folder)  # only ever this one folder, which this script made
    runtime = folder / "runtime"
    runtime.mkdir(parents=True)
    ignore = shutil.ignore_patterns(*LEAVE_OUT)
    for item in python.iterdir():
        if item.is_file():
            shutil.copy(item, runtime / item.name)
        elif item.name in ("DLLs", "Lib"):
            shutil.copytree(item, runtime / item.name, ignore=ignore)
    site = runtime / "Lib" / "site-packages"
    site.mkdir()
    shutil.copytree(REPO / "src" / "rolekeel", site / "rolekeel",
                    ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    information = site / f"rolekeel-{__version__}.dist-info"  # lets the program know it is installed
    information.mkdir()
    (information / "METADATA").write_text(f"Metadata-Version: 2.1\nName: rolekeel\nVersion: {__version__}\n",
                                          encoding="utf-8")
    included = []
    for name in OPTIONAL if packages else ():
        source = Path(packages) / name
        if source.is_dir():
            shutil.copytree(source, site / name, ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "tests"))
            for details in Path(packages).glob(f"{name}-*.dist-info"):
                shutil.copytree(details, site / details.name)
            included.append(name)
    for action, name in (("install", "Install Rolekeel.cmd"), ("uninstall", "Uninstall Rolekeel.cmd")):
        (folder / name).write_bytes(INSTALL.format(action=action).encode("ascii"))
    shutil.copy(REPO / "scripts" / "windows" / "setup_rolekeel.py", folder)
    shutil.copy(REPO / "LICENSE", folder / "LICENSE.txt")
    (folder / "READ ME FIRST.txt").write_text(READ_ME.format(version=__version__), encoding="utf-8", newline="\r\n")
    archive = shutil.make_archive(str(folder), "zip", output, folder.name)
    return folder, Path(archive), included


def main():
    parser = argparse.ArgumentParser(description="Build the self-contained Windows package.")
    parser.add_argument("--python", required=True, type=Path)
    parser.add_argument("--packages", type=Path)
    parser.add_argument("--output", type=Path, default=REPO / "dist")
    args = parser.parse_args()
    folder, archive, included = build(args.python, args.packages, args.output)
    size = sum(p.stat().st_size for p in folder.rglob("*") if p.is_file()) // 1_000_000
    print(f"{folder} ({size} MB)\n{archive} ({archive.stat().st_size // 1_000_000} MB)\n"
          f"optional libraries included: {', '.join(included) or 'none'}")


if __name__ == "__main__":
    main()
