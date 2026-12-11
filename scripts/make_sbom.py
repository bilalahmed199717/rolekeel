"""Write the SBOM (CycloneDX JSON and a table) of a built Windows package, from the files themselves.

    <build venv>/Scripts/python -I scripts/make_sbom.py --app <dist>/desktop/Rolekeel --work <dist>/desktop-work

Run it with the environment that built the package: versions come from its package metadata, from the files'
Windows version resources and from the programs' embedded archives. A file or module that no rule below knows
stops the run, so a new dependency cannot slip in unnamed. No absolute path is written.
"""
import argparse
import ast
import collections
import decimal
import hashlib
import json
import pyexpat
import ssl
import sys
import uuid
import winreg
import zlib
from datetime import datetime, timezone
from importlib.metadata import distribution
from pathlib import Path

from PyInstaller.archive.readers import CArchiveReader
from PyInstaller.utils.win32.versioninfo import read_version_info_from_executable

REPO = Path(__file__).resolve().parents[1]
OUT = REPO / "docs" / "legal" / "sbom"
PACKAGES = {"pywebview": "BSD-3-Clause", "pythonnet": "MIT", "clr-loader": "MIT", "bottle": "MIT",
            "proxy-tools": "MIT", "typing-extensions": "PSF-2.0", "cffi": "MIT-0", "pycparser": "BSD-3-Clause",
            "pypdf": "BSD-3-Clause", "phonenumbers": "Apache-2.0",
            "pyinstaller": "GPL-2.0-or-later WITH Bootloader-exception"}
MODULES = {"webview": "pywebview", "pythonnet": "pythonnet", "clr": "pythonnet", "clr_loader": "clr-loader",
           "bottle": "bottle", "proxy_tools": "proxy-tools", "typing_extensions": "typing-extensions", "cffi": "cffi",
           "pycparser": "pycparser", "pypdf": "pypdf", "phonenumbers": "phonenumbers", "rolekeel": "rolekeel"}
LICENCES = {"rolekeel": "LicenseRef-Rolekeel-Draft-PolyForm-NC-Plus AND MIT", "cpython": "PSF-2.0",
            "openssl": "Apache-2.0", "libffi": "MIT", "expat": "MIT", "libmpdec": "BSD-2-Clause",
            "liblzma": "0BSD", "bzip2": "bzip2-1.0.6", "zlib": "Zlib",
            "webview2-sdk": "BSD-3-Clause", "msvc-runtime": "LicenseRef-Microsoft-Distributable-Code",
            "windows-ucrt": "LicenseRef-Microsoft-Distributable-Code", "geonames": "CC-BY-4.0", "unicode-cldr": "Unicode-3.0",
            "inno-setup": "LicenseRef-Inno-Setup", **PACKAGES}
INSIDE = {"_decimal.pyd": "libmpdec", "_lzma.pyd": "liblzma", "_bz2.pyd": "bzip2", "pyexpat.pyd": "expat",
          "_elementtree.pyd": "expat", "python311.dll": "zlib"}  # libraries linked into a Python file


def component_of(name):
    """The component a file of the package belongs to."""
    low, base = name.lower(), name.rsplit("/", 1)[-1].lower()
    if base in ("rolekeel.exe", "rolekeel-cli.exe"):
        return "rolekeel"  # also holds the PyInstaller bootloader
    if base in ("rolekeel.ico", "build.stamp") or low.startswith("_internal/rolekeel/"):
        return ("geonames" if base == "places.txt" else "unicode-cldr" if base == "countries.txt" else "rolekeel")
    if low.startswith("licences/") or base == "third_party_notices.txt":
        return "rolekeel"
    if base == "webview2loader.dll" or base.startswith("microsoft.web.webview2"):
        return "webview2-sdk"
    if low.startswith("_internal/webview/"):
        return "pywebview"
    if low.startswith("_internal/pythonnet/"):
        return "pythonnet"
    if low.startswith("_internal/clr_loader/"):
        return "clr-loader"
    if base.startswith("vcruntime"):
        return "msvc-runtime"
    if base == "ucrtbase.dll" or base.startswith("api-ms-win-"):
        return "windows-ucrt"
    if base.startswith(("libcrypto", "libssl")):
        return "openssl"
    if base.startswith("libffi"):
        return "libffi"
    if base.startswith("_cffi_backend"):
        return "cffi"
    if base.endswith(".pyd") or base in ("python311.dll", "base_library.zip"):
        return "cpython"
    raise SystemExit(f"Unknown file in the package: {name}. Add a rule and its licence before distributing.")


def version_resource(path):
    try:
        info = read_version_info_from_executable(str(path))
    except Exception:  # no version resource in this file
        return ""
    if not info:
        return ""
    for kid in info.kids:
        for table in getattr(kid, "kids", ()):
            for entry in getattr(table, "kids", ()):
                if getattr(entry, "name", "") == "FileVersion":
                    return entry.val.strip("\0 ")
    return ""


def origins(work):
    """Where PyInstaller copied each collected file from, as a description without any path of this machine."""
    table = ast.literal_eval((work / "pyinstaller" / "rolekeel" / "COLLECT-00.toc").read_text(encoding="utf-8"))
    found = {}

    def walk(node):
        if isinstance(node, tuple) and len(node) == 3 and all(isinstance(i, str) for i in node):
            source = node[1].replace("\\", "/").lower()
            if source.startswith(Path(sys.base_prefix).as_posix().lower() + "/"):
                kind = "base Python installation"
            elif "/site-packages/" in source:
                kind = "build environment package"
            elif "/src/rolekeel/" in source:
                kind = "repository source"
            elif "/desktop-work/" in source:
                kind = "made by the build"
            elif "/windows/system32/" in source:
                kind = "Windows system folder"
            else:
                kind = "OTHER PROGRAM ON THE BUILD MACHINE"
                if "/jdk" in source or "/java/" in source:
                    kind += " (a Java development kit)"
            found[node[0].replace("\\", "/").lower()] = kind
        elif isinstance(node, (list, tuple)):
            for item in node:
                walk(item)

    walk(table)
    return found


def embedded_modules(app):
    counts = collections.Counter()
    for name in ("Rolekeel.exe", "rolekeel-cli.exe"):
        archive = CArchiveReader(str(app / name))
        for entry in archive.toc:
            if entry.startswith("PYZ"):
                for module in archive.open_embedded_archive(entry).toc:
                    counts[module.split(".")[0]] += 1
    unknown = sorted(set(counts) - set(MODULES) - set(sys.stdlib_module_names))
    if unknown:
        raise SystemExit(f"Unknown modules inside the programs: {', '.join(unknown)}.")
    return counts


def inno_version():
    for hive in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
        for version in (7, 6):
            try:
                key = rf"Software\Microsoft\Windows\CurrentVersion\Uninstall\Inno Setup {version}_is1"
                with winreg.OpenKey(hive, key) as handle:
                    return winreg.QueryValueEx(handle, "DisplayVersion")[0]
            except OSError:
                continue
    return ""


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--app", type=Path, required=True)
    parser.add_argument("--work", type=Path, required=True)
    args = parser.parse_args()
    where = origins(args.work)
    files = collections.defaultdict(list)
    for path in sorted(p for p in args.app.rglob("*") if p.is_file()):
        name = path.relative_to(args.app).as_posix()
        inside = name.removeprefix("_internal/").lower()
        files[component_of(name)].append({
            "name": name, "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            "version": version_resource(path) if path.suffix.lower() in (".exe", ".dll", ".pyd") else "",
            "origin": where.get(inside, "added after collection")})
    modules = embedded_modules(args.app)
    for module in modules:
        if module in MODULES:
            files[MODULES[module]]  # present inside the programs even without a file of its own
    files["pyinstaller"]  # bootloader and run-time hooks inside the two programs
    for part in set(INSIDE.values()):
        files[part]
    files["inno-setup"]  # the installer made from this folder
    versions = {"cpython": sys.version.split()[0], "openssl": ssl.OPENSSL_VERSION.split()[1],
                "zlib": zlib.ZLIB_RUNTIME_VERSION, "expat": pyexpat.EXPAT_VERSION.removeprefix("expat_"),
                "libmpdec": decimal.__libmpdec_version__, "bzip2": "", "libffi": "", "liblzma": "",
                "geonames": next(line.split()[2] for line in (args.app / "_internal/rolekeel/demo_data/places.txt")
                                 .read_text(encoding="utf-8").splitlines() if line.startswith("# Built")),
                "unicode-cldr": "country names, see scripts/build_countries.py", "inno-setup": inno_version()}
    sys.path.insert(0, str(REPO / "src"))
    from rolekeel import __version__
    versions["rolekeel"] = __version__
    for name in PACKAGES:
        versions[name] = distribution(name).version
    for name in ("webview2-sdk", "msvc-runtime", "windows-ucrt"):
        versions[name] = ", ".join(sorted({f["version"] for f in files.get(name, ()) if f["version"]}))
    components = []
    for name in sorted(files):
        entry = {"type": "data" if name in ("geonames", "unicode-cldr") else "library", "bom-ref": name, "name": name,
                 "version": versions.get(name) or "unknown",
                 "licenses": [{"expression": LICENCES[name]}]}
        if files[name]:
            entry["components"] = [{"type": "file", "name": f["name"],
                                    "hashes": [{"alg": "SHA-256", "content": f["sha256"]}],
                                    "properties": [{"name": "rolekeel:origin", "value": f["origin"]}]}
                                   for f in files[name]]
        components.append(entry)
    stamp = (args.app / "build.stamp").read_text(encoding="utf-8").strip()
    document = {"bomFormat": "CycloneDX", "specVersion": "1.5", "version": 1,
                "serialNumber": f"urn:uuid:{uuid.uuid5(uuid.NAMESPACE_URL, stamp)}",
                "metadata": {"timestamp": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                             "component": {"type": "application", "name": "Rolekeel", "version": __version__},
                             "properties": [{"name": "rolekeel:build.stamp", "value": stamp}]},
                "components": components}
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "rolekeel-desktop.cdx.json").write_text(json.dumps(document, indent=1) + "\n", encoding="utf-8",
                                                  newline="\n")
    rows = ["# SBOM of the Windows desktop package", "",
            f"Made by `scripts/make_sbom.py` from the built files (build stamp `{stamp[:16]}`). Licence identifiers",
            "are our reading of the shipped texts, not legal advice. `unknown`: the file states no version.", "",
            "| Component | Version | Licence | Files | Copied from |", "|---|---|---|---|---|"]
    for name in sorted(files):
        origin = ", ".join(sorted({f["origin"] for f in files[name]})) or "inside another file"
        if name == "inno-setup":
            origin = "the installer compiler; not in this folder"
        rows.append(f"| {name} | {versions.get(name) or 'unknown'} | {LICENCES[name]} | {len(files[name])} | {origin} |")
    rows += ["", "Modules inside the two programs (count over both): " +
             ", ".join(f"{m} {n}" for m, n in sorted(modules.items()) if m not in sys.stdlib_module_names) +
             f"; Python standard library {sum(n for m, n in modules.items() if m in sys.stdlib_module_names)}.",
             "", "Not in the package: the Microsoft Edge WebView2 Runtime (the user's Windows provides it), "
             "any font file and any icon other than `rolekeel.ico`, which `scripts/make_assets.py` draws.", ""]
    (OUT / "SBOM.md").write_text("\n".join(rows), encoding="utf-8", newline="\n")
    print(f"{len(components)} components, {sum(map(len, files.values()))} files")


if __name__ == "__main__":
    main()
