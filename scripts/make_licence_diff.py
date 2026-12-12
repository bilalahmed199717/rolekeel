"""Make docs/legal/diff-from-polyform.txt: the line diff between the unmodified standard text and the licence text.

The standard text (docs/legal/reference/) is kept byte for byte as published. The Rolekeel licence text marks each
changed, deleted or added passage inline ([CHANGED Mn], [ADDED Mn], [DELETED Mn: reason]) and lists them in a table.
This script does not trust those marks: it compares the text itself, and reports

  - every line of the licence body that has no mark and is not word for word in the standard text (an unmarked change),
  - marks that the table does not list, and table rows that no mark uses.

The output is deterministic (no dates, LF line ends). `--check` compares it with the committed file and exits 1 on a
difference or on an unmarked change; run it after every edit of the licence text. The tests do the same.

    python -I scripts/make_licence_diff.py            write the file
    python -I scripts/make_licence_diff.py --check    verify the committed file
"""
import difflib
import hashlib
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
REFERENCE = REPO / "docs" / "legal" / "reference" / "POLYFORM-NONCOMMERCIAL-1.0.0.md"
LICENCE = REPO / "src" / "rolekeel" / "legal" / "COMMUNITY-LICENCE-0.3-DRAFT.txt"
OUT = REPO / "docs" / "legal" / "diff-from-polyform.txt"
BEGIN, END = "=== LICENCE TEXT BEGINS ===", "=== LICENCE TEXT ENDS ==="
MARK = re.compile(r"\[(CHANGED|ADDED|DELETED) (M\d+)(?::[^\]]*)?\]")
ROW = re.compile(r"^\s{2}(M\d+)\s+(CHANGED|ADDED|DELETED)\s+(.*?)\s{2,}(.*)$")


def lines(path):
    return path.read_bytes().decode("utf-8").replace("\r\n", "\n").split("\n")


def digest(path):
    return hashlib.sha256("\n".join(lines(path)).encode("utf-8")).hexdigest()


def parts():
    """(table rows {id: (kind, where, why)}, body lines, drafting lines)."""
    text = lines(LICENCE)
    top, body = text.index(BEGIN), text.index(END)
    rows = {}
    for line in text[:top]:
        found = ROW.match(line)
        if found:
            rows[found.group(1)] = (found.group(2), found.group(3), found.group(4))
    return rows, text[top + 1:body]


def problems():
    rows, body = parts()
    base = set(lines(REFERENCE))
    found = []
    used = {}
    for number, line in enumerate(body, 1):
        marks = MARK.findall(line)
        for kind, ident in marks:
            used.setdefault(ident, set()).add(kind)
        if not marks and line.strip() and line not in base:
            found.append(f"licence body line {number} differs from the standard text and has no mark: {line[:70]}")
    for ident, kinds in used.items():
        if ident not in rows:
            found.append(f"{ident} is marked in the text but not in the table")
        elif {rows[ident][0]} != kinds:
            found.append(f"{ident}: the table says {rows[ident][0]}, the text says {'/'.join(sorted(kinds))}")
    for ident in rows:
        if ident not in used:
            found.append(f"{ident} is in the table but no mark in the text uses it")
    return found


def build():
    rows, body = parts()
    reference = lines(REFERENCE)
    kinds = {}
    for kind, _, _ in rows.values():
        kinds[kind] = kinds.get(kind, 0) + 1
    out = [
        "Line diff: the unmodified standard text -> the Rolekeel Community Licence 0.3-draft (licence text only)",
        "DRAFT, NOT LEGALLY REVIEWED, NOT IN FORCE. Made by scripts/make_licence_diff.py; do not edit by hand.",
        "",
        "from: docs/legal/reference/POLYFORM-NONCOMMERCIAL-1.0.0.md (unmodified, as published, version 1.0.0)",
        f"      sha256 {digest(REFERENCE)}",
        "to:   the part of src/rolekeel/legal/COMMUNITY-LICENCE-0.3-DRAFT.txt between its two LICENCE TEXT marker lines",
        f"      sha256 of that part {hashlib.sha256(chr(10).join(body).encode('utf-8')).hexdigest()}",
        "",
        f"Modifications listed in the table of the licence file: {len(rows)} "
        + "(" + ", ".join(f"{n} {k}" for k, n in sorted(kinds.items())) + ")",
        f"Unmarked differences: {len(problems())} (must be 0)",
        "",
        "Each paragraph is one line, so a changed paragraph shows as one removed and one added line. Lines with a plus sign",
        "and a mark [CHANGED Mn], [ADDED Mn] or [DELETED Mn: ...] are the modifications; all other lines are identical.",
        "",
    ]
    out.extend(difflib.unified_diff(reference, body, "standard-text", "rolekeel-licence-text", n=1, lineterm=""))
    return "\n".join(out) + "\n"


def main(argv):
    found = problems()
    for line in found:
        print("PROBLEM:", line)
    text = build()
    if "--check" in argv:
        current = OUT.read_bytes().decode("utf-8").replace("\r\n", "\n") if OUT.exists() else ""
        if current != text:
            print(f"{OUT.relative_to(REPO)} is out of date: run python -I scripts/make_licence_diff.py")
            return 1
        return 1 if found else 0
    OUT.write_text(text, encoding="utf-8", newline="\n")
    print(f"Wrote {OUT.relative_to(REPO)}")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
