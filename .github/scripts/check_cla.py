"""Check that a pull request carries the contributor statement for the current CLA version.

This checks that the statement is present. It does not prove who wrote it: see docs/MAINTAINING.md.
Inputs come from environment variables, never from the shell command line.
  PR_BODY, PR_AUTHOR, REPO_OWNER
"""
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def cla_version():
    match = re.search(r"^CLA-Version:\s*(\S+)\s*$", (ROOT / "CLA.md").read_text(encoding="utf-8"), re.M)
    if not match:
        sys.exit("CLA.md has no 'CLA-Version:' line.")
    return match.group(1)


def main():
    author = os.environ.get("PR_AUTHOR", "")
    owner = os.environ.get("REPO_OWNER", "")
    if author and owner and author.lower() == owner.lower():
        print("Pull request by the repository owner: no contributor statement needed.")
        return 0
    body = os.environ.get("PR_BODY", "")
    version = cla_version()
    problems = []
    if not re.search(r"^\s*-\s*\[[xX]\]\s*I have read CLA\.md and agree to it for this contribution\.", body, re.M):
        problems.append("the box 'I have read CLA.md and agree to it for this contribution.' is not ticked")
    if not re.search(r"^\s*CLA-Version:\s*" + re.escape(version) + r"\s*$", body, re.M):
        problems.append(f"the line 'CLA-Version: {version}' is missing (CLA.md is at version {version})")
    if not re.search(r"^\s*Name:[ \t]*(?!<!--)\S+", body, re.M):
        problems.append("the line 'Name:' is empty (the name you want in the contributor record)")
    if problems:
        print("The contributor statement is incomplete: " + "; ".join(problems) + ".")
        print("Edit the pull request description; see .github/PULL_REQUEST_TEMPLATE.md.")
        return 1
    print(f"Contributor statement for CLA version {version} is present.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
