"""Gate for changes that bring in outside code or binary files.

A pull request fails this check when it
  - changes the dependency lists in pyproject.toml,
  - adds a dependency manifest or lock file for any ecosystem,
  - adds a font, binary, archive, document or installer file, or
  - adds a vendored copy of third-party code (a directory called vendor, third_party, node_modules).
The owner can still merge such a change on purpose after checking its licence (docs/MAINTAINING.md);
the check only makes it a decision rather than an accident. It reads the base commit from BASE_SHA.
"""
import os
import subprocess
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MANIFESTS = {"requirements.txt", "requirements-dev.txt", "Pipfile", "Pipfile.lock", "poetry.lock", "uv.lock",
             "package.json", "package-lock.json", "yarn.lock", "pnpm-lock.yaml", "Cargo.toml", "go.mod",
             "setup.py", "setup.cfg", "environment.yml"}
BLOCKED_SUFFIXES = {".exe", ".dll", ".so", ".dylib", ".pyd", ".msi", ".jar", ".zip", ".7z", ".tar", ".gz", ".whl",
                    ".ttf", ".otf", ".woff", ".woff2", ".eot", ".pdf", ".docx", ".doc", ".xlsx", ".pptx", ".iso"}
BLOCKED_DIRS = {"vendor", "third_party", "node_modules"}


def git(*args):
    result = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
    if result.returncode:
        sys.exit(f"git {' '.join(args)} failed: {result.stderr.strip()}")
    return result.stdout


def dependency_lists(text):
    data = tomllib.loads(text) if text else {}
    project = data.get("project", {})
    return {"dependencies": sorted(project.get("dependencies", [])),
            "optional": {k: sorted(v) for k, v in project.get("optional-dependencies", {}).items()},
            "build": sorted(data.get("build-system", {}).get("requires", []))}


def main():
    base = os.environ.get("BASE_SHA", "")
    if not base:
        sys.exit("BASE_SHA is not set.")
    problems = []
    added = [line.split("\t")[-1] for line in git("diff", "--name-status", "--diff-filter=AR", f"{base}...HEAD").splitlines()
             if "\t" in line]  # for a rename the last field is the new name
    for name in added:
        path = Path(name)
        if path.name in MANIFESTS:
            problems.append(f"{name}: new dependency manifest or lock file")
        if path.suffix.lower() in BLOCKED_SUFFIXES:
            problems.append(f"{name}: binary, font, archive or document file")
        if BLOCKED_DIRS & {part.lower() for part in path.parts}:
            problems.append(f"{name}: vendored third-party code")
    old = git("show", f"{base}:pyproject.toml") if "pyproject.toml" in git("ls-tree", "--name-only", base) else ""
    new = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    if dependency_lists(old) != dependency_lists(new):
        problems.append("pyproject.toml: the dependency lists changed")
    if problems:
        print("This pull request brings in outside code or files that need the owner's decision:")
        for problem in problems:
            print("  -", problem)
        print("Name the project, its licence and why it is needed in the pull request description (CONTRIBUTING.md).")
        return 1
    print("No new dependency, manifest, binary or vendored code.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
