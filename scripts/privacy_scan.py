"""Fail if a distributable file looks like it holds a secret, a real contact detail or a machine path.

Scans what git would publish (staged and tracked files), or every file when this is not a git checkout.
It looks for shapes, so it holds no private values itself. It is a safety net, not a proof.
"""
import re
import subprocess
import sys
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SAFE_DOMAINS = ("example.com", "example.org", "example.test", "elsewhere.example")
RULES = {
    "e-mail address": re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}"),
    "Google OAuth client id": re.compile(r"\d{6,}-[a-z0-9]{20,}\.apps\.googleusercontent\.com"),
    "token or key": re.compile(r"ya29\.[\w-]{20,}|\b1//[\w-]{30,}|\bsk-[A-Za-z0-9_-]{20,}|\bAIza[\w-]{30,}|"
                               r"\bgh[pousr]_[A-Za-z0-9]{30,}|\bAKIA[0-9A-Z]{16}\b|-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    "long document id": re.compile(r"\b1[A-Za-z0-9_-]{43}\b"),
    "machine path": re.compile(r"\b[A-Z]:\\(?:Users|Claude)\\|/Users/[a-z]|/home/(?!runner\b)[a-z]|DESKTOP-[A-Z0-9]{5,}"),
    "phone number": re.compile(r"(?<![\w.])\+\d{1,3}[ -]?\d{2,5}[ -]?\d{5,}(?!\d)"),
    "internal record id": re.compile(r"\b[JH]\d{2,3}\b"),
}
# Third-party licence authors' addresses, printed in upstream licence notices that must be reproduced verbatim.
# Exact (file path, address) pairs only, each checked against the upstream notice on 2026-12-11:
# zlib https://zlib.net/zlib_license.html; pypdf https://github.com/py-pdf/pypdf/blob/main/LICENSE;
# bzip2 https://github.com/libarchive/bzip2/blob/master/COPYING (mirror of the upstream licence text).
# Never add a whole file or directory here; an unlisted address in the same file is still reported.
_NOTICES = "src/rolekeel/legal/THIRD_PARTY_NOTICES.txt"
ALLOWED_EMAILS = frozenset(
    {(f, a) for f in ("scripts/windows/licences/zlib.txt", _NOTICES)
     for a in ("jloup@gzip.org", "madler@alumni.caltech.edu")}
    | {(_NOTICES, a) for a in ("kulkarni.ashish@gmail.com", "switham_github@mac-guyver.com", "jseward@acm.org")})
ALLOWED_PHONES = {"+4930000000", "+491701234567"}  # documented fictional numbers
FORBIDDEN_NAMES = re.compile(r"(^|/)(approvals\.jsonl|.*token.*\.json|.*credentials.*\.json|\.env)$|\.(pdf|docx|eml|pem|key)$")


def candidates():
    result = subprocess.run(["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"], cwd=ROOT,
                            capture_output=True)
    if result.returncode == 0 and result.stdout:
        return [ROOT / name for name in result.stdout.decode("utf-8").split("\0") if name]
    skip = {".git", "__pycache__", ".venv", "build", "dist"}
    return [p for p in ROOT.rglob("*") if p.is_file() and not skip & set(p.relative_to(ROOT).parts)]


def png_text(data):
    """Text chunks of a PNG, where tools like to leave user names and paths."""
    found, position = [], 8
    while position + 8 <= len(data):
        length, kind = int.from_bytes(data[position:position + 4], "big"), data[position + 4:position + 8]
        body = data[position + 8:position + 8 + length]
        if kind in (b"tEXt", b"iTXt", b"eXIf"):
            found.append(body.decode("utf-8", "replace"))
        elif kind == b"zTXt":
            found.append(zlib.decompress(body.split(b"\0", 1)[1][1:]).decode("latin-1"))
        position += 12 + length
    return "\n".join(found)


def scan(path):
    name = path.relative_to(ROOT).as_posix()
    problems = [f"{name}: this kind of file must not be published"] if FORBIDDEN_NAMES.search(name) else []
    data = path.read_bytes()
    if path.suffix == ".png":
        text = png_text(data)
        if text:
            problems.append(f"{name}: carries text metadata; save it without metadata")
    elif path.suffix == ".gif":
        text = ""
        if b"\x21\xfe" in data[:2048]:
            problems.append(f"{name}: carries a comment block")
    else:
        try:
            text = data.decode("utf-8")
        except UnicodeDecodeError:
            return problems + [f"{name}: unexpected binary file"]
    for label, rule in RULES.items():
        for match in rule.finditer(text):
            value = match.group(0)
            if label == "e-mail address" and value.lower().rstrip(".").endswith(SAFE_DOMAINS):
                continue
            if label == "e-mail address" and (name, value) in ALLOWED_EMAILS:
                continue
            if label == "phone number" and re.sub(r"[ -]", "", value) in ALLOWED_PHONES:
                continue
            if name == "scripts/privacy_scan.py":
                continue
            problems.append(f"{name}: {label}: {value[:6]}…")
    return problems


def main():
    files = [p for p in candidates() if p.is_file()]
    problems = [line for path in files for line in scan(path)]
    for line in problems:
        print(line)
    print(f"privacy scan: {len(files)} files, {len(problems)} finding(s)")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
