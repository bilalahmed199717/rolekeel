"""Check the licences of the installed dependencies of Rolekeel against a short allowlist.

Run after `pip install ".[pdf,phone]"`. It reads the package metadata of every distribution that pyproject.toml declares
(build requirements are not installed here and are not checked) and of everything they pull in, and fails when a
licence is missing, unknown or not on the allowlist (for example any GPL or LGPL or AGPL). Metadata can be wrong or
incomplete: a pass is not legal clearance, and a failure means "look at it by hand", not "forbidden".
"""
import re
import sys
import tomllib
from importlib import metadata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ALLOWED = ("mit", "bsd", "apache", "isc", "python software foundation", "psf", "unlicense", "cc0", "zlib", "hpnd")
BLOCKED = ("gpl", "agpl", "lgpl", "sspl", "busl", "commons clause", "non-commercial", "noncommercial")
SKIP = {"rolekeel"}


def licence_text(dist):
    meta = dist.metadata
    parts = [meta.get("License-Expression") or "", meta.get("License") or ""]
    parts += [c for c in (meta.get_all("Classifier") or []) if c.startswith("License ::")]
    return " | ".join(p for p in parts if p).strip()


def normalise(name):
    return re.sub(r"[-_.]+", "-", name).lower()


def declared():
    data = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    project = data.get("project", {})
    requirements = list(project.get("dependencies", []))
    for extra in project.get("optional-dependencies", {}).values():
        requirements += extra
    return [normalise(re.split(r"[ <>=!~;\[]", r, maxsplit=1)[0]) for r in requirements]


def closure(names):
    top = set(names)
    seen, todo = set(), list(names)
    while todo:
        name = normalise(todo.pop())
        if name in seen or name in SKIP:
            continue
        seen.add(name)
        try:
            dist = metadata.distribution(name)
        except metadata.PackageNotFoundError:
            seen.discard(name)
            if name in top:
                print(f"  - {name}: declared but not installed (install the extras first)")
                return None
            print(f"  note: {name} is required only under a marker that does not apply here; not checked")
            continue
        for req in dist.requires or []:
            if "extra ==" in req:
                continue
            todo.append(re.split(r"[ <>=!~;\[(]", req, maxsplit=1)[0])
    return sorted(seen)


def main():
    names = declared()
    if not names:
        print("pyproject.toml declares no dependencies.")
        return 0
    found = closure(names)
    if found is None:
        return 1
    problems = []
    for name in found:
        text = licence_text(metadata.distribution(name))
        low = text.lower()
        if not text:
            problems.append(f"{name}: no licence in the package metadata")
        elif any(word in low for word in BLOCKED):
            problems.append(f"{name}: {text}")
        elif not any(word in low for word in ALLOWED):
            problems.append(f"{name}: {text} (not on the allowlist)")
        else:
            print(f"  ok  {name}: {text}")
    if problems:
        print("Licences that need a decision by hand:")
        for problem in problems:
            print("  -", problem)
        return 1
    print(f"{len(found)} dependencies, all on the allowlist.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
