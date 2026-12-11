"""Look for secrets in the lines a pull request adds. Free, offline, standard library only.

It looks for the shape of common keys and tokens and for private key blocks. It is a net with wide holes, not a
proof: see docs/MAINTAINING.md. A finding names the file and the kind of secret, never the value.
Reads the base commit from BASE_SHA.
"""
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RULES = {
    "private key block": re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    "GitHub token": re.compile(r"\bgh[pousr]_[A-Za-z0-9]{30,}|\bgithub_pat_[A-Za-z0-9_]{40,}"),
    "AWS access key id": re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b"),
    "Google API key": re.compile(r"\bAIza[\w-]{30,}"),
    "Google OAuth token": re.compile(r"\bya29\.[\w-]{20,}|\b1//[\w-]{30,}"),
    "model-provider style key": re.compile(r"\bsk-[A-Za-z0-9_-]{20,}"),
    "Slack token": re.compile(r"\bxox[abprs]-[A-Za-z0-9-]{10,}"),
    "JSON Web Token": re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}"),
    "password or secret assignment": re.compile(
        r"(?i)\b(?:password|passwd|secret|api[_-]?key|access[_-]?token)\b\s*[:=]\s*[\"'][^\"'\s]{12,}[\"']"),
    "URL with credentials": re.compile(r"[a-z][a-z0-9+.-]*://[^/\s:@]+:[^/\s:@]{4,}@[^/\s]+"),
}


def main():
    base = os.environ.get("BASE_SHA", "")
    if not base:
        sys.exit("BASE_SHA is not set.")
    result = subprocess.run(["git", "diff", "--unified=0", "--no-color", f"{base}...HEAD"], cwd=ROOT,
                            capture_output=True, text=True, encoding="utf-8", errors="replace")
    if result.returncode:
        sys.exit("git diff failed: " + result.stderr.strip())
    findings, current = [], ""
    for line in result.stdout.splitlines():
        if line.startswith("+++ "):
            current = line[6:] if line.startswith("+++ b/") else line[4:]
        elif line.startswith("+") and not line.startswith("+++"):
            for kind, pattern in RULES.items():
                if pattern.search(line):
                    findings.append((current, kind))
    if findings:
        print("Possible secrets in added lines (values are not printed):")
        for name, kind in sorted(set(findings)):
            print(f"  - {name}: {kind}")
        print("Remove the value and, if it was real, treat it as leaked and revoke it. See SECURITY.md.")
        return 1
    print("No secret-shaped text in the added lines.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
