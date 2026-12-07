"""Pre-submission document checks: contact data, unfinished placeholders and unsupported claims.

Reads text documents (.md, .txt). It does not read PDF or DOCX files; export or keep a text copy to check.
"""
import re

CHECKABLE = (".md", ".txt")
# International format only (+.. or 00..), on one line; a bracket holds at most three digits, so years are not swallowed.
PHONE = re.compile(r"(?<![\d.,])(?:\+|00)\d(?:[ \t/.-]{0,3}(?:\(\d{1,3}\)|\d)){7,}")
IGNORED_FILES = ("desktop.ini", "thumbs.db")  # also hidden files and Word lock files
EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]*\w")
PLACEHOLDER = re.compile(r"\b(TODO|TBD|XXX|lorem ipsum)\b|\[(?:your|insert|company|name|date)[^\]]*\]|\{\{[^}]*\}\}", re.I)


def _digits(phone):
    digits = re.sub(r"\D", "", phone or "")
    return digits[2:] if digits.startswith("00") else digits


def folder_files(ws, vacancy_id):
    folder = ws.documents / ws.check_id(vacancy_id)
    if not folder.is_dir():
        return []
    return sorted(p for p in folder.rglob("*") if p.is_file() and p.name.lower() not in IGNORED_FILES
                  and not p.name.startswith((".", "~$")))


def check(ws, vacancy_id, profile):
    """-> {"problems": [...], "warnings": [...]}. Problems stop approval; warnings are for you to judge."""
    problems, warnings = [], []
    files = folder_files(ws, vacancy_id)
    if not any(p.stat().st_size for p in files):
        problems.append(f"No documents in documents/{vacancy_id}/ (add at least your CV).")
    contact = profile.get("contact", {})
    email, phone = str(contact.get("email", "")).lower(), _digits(contact.get("phone", ""))
    skills = {str(s).lower() for s in profile.get("skills", [])}
    watched = [str(s) for s in profile.get("never_claim", [])]
    for path in files:
        name = ws.relative(path)
        if path.suffix.lower() not in CHECKABLE:
            warnings.append(f"{name}: not a text file, so its content was not checked.")
            continue
        try:
            text = path.read_text(encoding="utf-8-sig")
        except UnicodeDecodeError:
            text = None
        if text is None or "\0" in text:
            problems.append(f"{name}: not saved as UTF-8, so it could not be checked. Save it as UTF-8.")
            continue
        for found in sorted(set(EMAIL.findall(text))):
            if found.lower() != email:
                problems.append(f"{name}: e-mail {found} does not match your profile.")
        for found in sorted({m.strip() for m in PHONE.findall(text)}):
            if _digits(found) != phone:
                problems.append(f"{name}: phone number {found} does not match your profile.")
        for match in PLACEHOLDER.finditer(text):
            problems.append(f"{name}: unfinished placeholder '{match.group(0)}'.")
        for claim in watched:
            if claim.lower() not in skills and re.search(rf"(?<!\w){re.escape(claim)}(?!\w)", text, re.I):
                problems.append(f"{name}: mentions '{claim}', which your profile lists under never_claim.")
    return {"problems": problems, "warnings": warnings}
