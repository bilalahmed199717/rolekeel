"""Build the Windows desktop app and, when Inno Setup is installed, its installer.

    python -m pip install pywebview pyinstaller pillow pypdf phonenumbers   (build tools, in a virtual environment)
    python scripts/build_desktop.py [--iscc <path of ISCC.exe>] [--output dist] [--no-installer]

Output: <output>/desktop/Rolekeel/ (Rolekeel.exe for the window, rolekeel-cli.exe for a console) and
<output>/Rolekeel-Setup-<version>.exe. Nothing is code signed, so Windows warns before first use.
"""
import argparse
import hashlib
import os
import shutil
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "src"))
from rolekeel import __version__  # noqa: E402

VERSION_INFO = """VSVersionInfo(
  ffi=FixedFileInfo(filevers={numbers}, prodvers={numbers}),
  kids=[StringFileInfo([StringTable('040904B0', [
    StringStruct('CompanyName', 'Bilal Ahmed Khanzada'), StringStruct('FileDescription', 'Rolekeel'),
    StringStruct('FileVersion', '{version}'), StringStruct('ProductName', 'Rolekeel'),
    StringStruct('OriginalFilename', '{name}'), StringStruct('ProductVersion', '{version}'),
    StringStruct('LegalCopyright', 'Copyright (c) 2026 Bilal Ahmed Khanzada. See the licences folder.')])]),
    VarFileInfo([VarStruct('Translation', [1033, 1200])])])
"""
SPEC = """# written by scripts/build_desktop.py
import sys
sys.path.insert(0, r'{src}')  # so that the helpers below find the package
from PyInstaller.utils.hooks import collect_data_files, collect_submodules
common = dict(pathex=[r'{src}'], datas=collect_data_files('rolekeel'),
              hiddenimports=collect_submodules('rolekeel') + ['pypdf', 'phonenumbers'],
              excludes=['tkinter', 'PIL', 'setuptools', 'pip'])
window = Analysis([r'{start}'], **common)
console = Analysis([r'{console}'], **common)
# Windows 10 and later bring the Universal C Runtime. Without this, PyInstaller copies it from whatever program happens
# to be first on the build machine's PATH (a Java kit, for one).
for analysis in (window, console):
    analysis.binaries = [b for b in analysis.binaries
                         if not (b[0].lower().startswith('api-ms-win-') or b[0].lower() == 'ucrtbase.dll')]
window_exe = EXE(PYZ(window.pure), window.scripts, [], exclude_binaries=True, name='Rolekeel', console=False,
                 icon=r'{icon}', version=r'{window_info}', upx=False)
console_exe = EXE(PYZ(console.pure), console.scripts, [], exclude_binaries=True, name='rolekeel-cli', console=True,
                  icon=r'{icon}', version=r'{console_info}', upx=False)
COLLECT(window_exe, window.binaries, window.datas, console_exe, console.binaries, console.datas,
        name='Rolekeel', upx=False)
"""


def make_icon(target):
    """The square mark of assets/, drawn large and scaled down so that its edges stay smooth."""
    from PIL import Image, ImageDraw
    sys.path.insert(0, str(REPO / "scripts"))
    from make_assets import mark
    image = Image.new("RGBA", (1024, 1024), (0, 0, 0, 0))
    mark(ImageDraw.Draw(image), 0, 0, 1023)
    image.resize((256, 256), Image.LANCZOS).save(target, sizes=[(s, s) for s in (16, 20, 24, 32, 40, 48, 64, 128, 256)])


def find_iscc():
    for base in (os.environ.get("LOCALAPPDATA", "") + r"\Programs", os.environ.get("PROGRAMFILES(X86)", ""),
                 os.environ.get("PROGRAMFILES", "")):
        for version in ("Inno Setup 7", "Inno Setup 6"):
            candidate = Path(base) / version / "ISCC.exe"
            if candidate.is_file():
                return candidate
    return None


def licences(folder):
    """The licence of Rolekeel, of Python and of every bundled library travels with the program."""
    from importlib.metadata import distribution
    folder.mkdir(parents=True, exist_ok=True)
    legal = REPO / "src" / "rolekeel" / "legal"
    # the installer's licence page: the DRAFT additional terms followed by the unchanged PolyForm text
    (folder / "Rolekeel.txt").write_text(
        (legal / "LICENCE-DRAFT.txt").read_text(encoding="utf-8").rstrip() + "\n\n" + "=" * 78 + "\n\n"
        + (legal / "POLYFORM-NONCOMMERCIAL-1.0.0.txt").read_text(encoding="utf-8"), encoding="utf-8", newline="\n")
    shutil.copy(legal / "MIT-earlier-versions.txt", folder / "Rolekeel-earlier-versions-MIT.txt")
    shutil.copy(Path(sys.base_prefix) / "LICENSE.txt", folder / "Python.txt")
    for name in ("pywebview", "pythonnet", "clr-loader", "bottle", "proxy-tools", "typing-extensions", "cffi",
                 "pycparser", "pypdf", "phonenumbers", "pyinstaller"):
        found = distribution(name)
        texts = [f for f in found.files or () if f.name.upper().startswith(("LICENSE", "COPYING", "NOTICE"))]
        body = "\n\n".join(found.locate_file(f).read_text(encoding="utf-8", errors="replace") for f in texts)
        if not body.strip() and name != "proxy-tools":  # proxy-tools states MIT in its metadata and ships no text
            raise SystemExit(f"No licence text found for {name}; do not distribute without it.")
        meta = found.metadata
        head = (f"{name} {found.version}\nLicence: {meta.get('License-Expression') or meta.get('License') or 'see below'}"
                f"\n{meta.get('Home-page') or ''}\n\n")
        (folder / f"{name}.txt").write_text(head + body, encoding="utf-8")
    for text in sorted((REPO / "scripts" / "windows" / "licences").glob("*.txt")):  # parts that come with no package
        shutil.copy(text, folder / text.name)


def notices(folder):
    """All third-party licence texts of `folder` (filled by `licences`) as one document."""
    parts = ["THIRD-PARTY NOTICES\n\nThe Windows desktop package of Rolekeel contains the components below. Each keeps "
             "its own licence;\nthe Rolekeel licence does not limit them. Made by scripts/build_desktop.py."]
    for path in sorted(folder.glob("*.txt"), key=lambda p: p.name.lower()):
        if not path.name.startswith("Rolekeel"):
            text = path.read_text(encoding="utf-8", errors="replace").replace("\f", "").strip()
            parts.append(f"{'=' * 78}\n{path.stem}\n{'=' * 78}\n\n{text}")
    return "\n\n".join(parts) + "\n"


def source_stamp():
    """One value for everything that is built into the programs; both read it as the version of the rules."""
    sha = hashlib.sha256(__version__.encode())
    source = REPO / "src" / "rolekeel"
    for path in sorted(source.rglob("*")):
        if path.is_file() and "__pycache__" not in path.parts:
            sha.update(path.relative_to(source).as_posix().encode() + b"\0" + path.read_bytes())
    return sha.hexdigest()


def build(output=REPO / "dist"):
    output = Path(output).resolve()
    work = output / "desktop-work"
    app = output / "desktop" / "Rolekeel"
    for folder in (work, app):  # only ever these two folders, which this script makes
        if folder.exists():
            shutil.rmtree(folder)
    work.mkdir(parents=True)
    icon = work / "rolekeel.ico"
    make_icon(icon)
    numbers = tuple(int(p) for p in __version__.split(".dev")[0].split(".")[:3]) + (0,)
    infos = {}
    for name in ("Rolekeel.exe", "rolekeel-cli.exe"):
        infos[name] = work / f"{name}.version"
        infos[name].write_text(VERSION_INFO.format(numbers=numbers, version=__version__, name=name), encoding="utf-8")
    start = work / "start_window.py"
    start.write_text("from rolekeel.desktop import main\nraise SystemExit(main())\n", encoding="utf-8")
    console = work / "start_console.py"
    console.write_text("from rolekeel.cli import main\nraise SystemExit(main())\n", encoding="utf-8")
    spec = work / "rolekeel.spec"
    spec.write_text(SPEC.format(src=REPO / "src", start=start, console=console, icon=icon,
                                window_info=infos["Rolekeel.exe"], console_info=infos["rolekeel-cli.exe"]),
                    encoding="utf-8")
    subprocess.run([sys.executable, "-m", "PyInstaller", "--noconfirm", "--log-level", "WARN",
                    "--distpath", str(output / "desktop"), "--workpath", str(work / "pyinstaller"), str(spec)], check=True)
    shutil.copy(icon, app / "rolekeel.ico")
    (app / "build.stamp").write_text(source_stamp(), encoding="utf-8")
    licences(app / "licences")
    text = notices(app / "licences")
    (app / "THIRD_PARTY_NOTICES.txt").write_text(text, encoding="utf-8")
    (app / "_internal" / "rolekeel" / "legal" / "THIRD_PARTY_NOTICES.txt").write_text(text, encoding="utf-8")  # About
    return app


def installer(app, output, iscc):
    subprocess.run([str(iscc), "/Qp", f"/DAppVersion={__version__}", f"/DSource={app}", f"/DOutput={output}",
                    str(REPO / "scripts" / "windows" / "rolekeel.iss")], check=True)
    return output / f"Rolekeel-Setup-{__version__}.exe"


def main():
    parser = argparse.ArgumentParser(description="Build the Windows desktop app and installer.")
    parser.add_argument("--output", type=Path, default=REPO / "dist")
    parser.add_argument("--iscc", type=Path)
    parser.add_argument("--no-installer", action="store_true")
    args = parser.parse_args()
    output = args.output.resolve()
    app = build(output)
    size = sum(p.stat().st_size for p in app.rglob("*") if p.is_file()) // 1_000_000
    print(f"{app} ({size} MB)")
    if args.no_installer:
        return 0
    iscc = args.iscc or find_iscc()
    if not iscc:
        print("Inno Setup was not found, so no installer was made.")
        return 1
    setup = installer(app, output, iscc)
    print(f"{setup} ({setup.stat().st_size // 1_000_000} MB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
