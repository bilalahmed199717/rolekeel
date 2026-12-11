"""Pre-submission document checks: contact data, unfinished placeholders and unsupported claims.

Reads .md and .txt, .docx (standard library), and .pdf when the optional reader is installed
(`pip install "rolekeel[pdf]"`). A document that cannot be read is never passed silently: it either stops approval
(damaged or password-protected) or has to be acknowledged (no reader, no text, unsupported type).
"""
import contextlib
import io
import logging
import re
import warnings
import zipfile
import zlib

from . import facts, storage, wording
from .schema import WorkspaceError

TEXT_TYPES = (".md", ".txt")
# International format only (+.. or 00..), on one line; a bracket holds at most three digits, so years are not swallowed.
PHONE = re.compile(r"(?<![\d.,])(?:\+|00)\d(?:[ \t/.-]{0,3}(?:\(\d{1,3}\)|\d)){7,}")
# Dates, which the national-number library takes for telephone numbers ("05/2017 – 02/2021"). A month is 1-12 and a
# four-digit year starts with 19 or 20; two-digit years count only inside a range.
_DAY, _MONTH, _YEAR = r"(?:3[01]|[12]\d|0?[1-9])", r"(?:1[0-2]|0?[1-9])", r"(?:19|20)\d\d"
_TO = r"\s*(?:-|–|—|\bbis\b|\bto\b)\s*"
_DATE = re.compile(
    rf"(?<!\d)(?:"
    rf"{_DAY} ?[./-] ?{_MONTH} ?[./-] ?{_YEAR}|{_MONTH}/{_DAY}/{_YEAR}|{_YEAR} ?[./-] ?{_MONTH}(?:[./-]{_DAY})?|"
    rf"{_DAY}\.{_MONTH}\.\d\d(?={_TO}\d)|(?<=- ){_DAY}\.{_MONTH}\.\d\d|(?<=– ){_DAY}\.{_MONTH}\.\d\d|"
    rf"{_DAY}\.{_MONTH}\.?(?={_TO}{_DAY}\.{_MONTH}\.{_YEAR})|"
    rf"{_MONTH}(?={_TO}{_MONTH} ?[./] ?{_YEAR})|"
    rf"(?:0[1-9]|1[0-2])[./]\d\d{_TO}(?:0[1-9]|1[0-2])[./]\d\d|"
    rf"{_MONTH} ?[./-] ?{_YEAR}|{_YEAR}(?:/\d\d)?"
    rf")(?!\d)")
IGNORED_FILES = ("desktop.ini", "thumbs.db")  # also hidden files and Word lock files
# Registration and licence numbers (AHPRA "NMW0001234567", NMC PIN, "Registration no. 0001234567"), which hold runs of 00
# and look like telephone numbers. Either letters stuck to the digits (not after a word for a phone), or digits that follow
# a word such as registration, licence, AHPRA, NMC or PIN.
_REGISTRATION = re.compile(
    r"(?<!\w)(?:(?!(?:TEL|FAX|MOB|MOBILE|PHONE|HANDY|CELL|GSM)\d)[A-Z]{2,6}\d[\d-]*"
    r"|(?i:(?:ahpra|nmc|gmc|pin|npi|hpcsa|sanc|cno|registered|registration|registrierung\w*|registriernummer|reg|licen[cs]e|"
    r"lizenz\w*|approbation\w*)\b[\s.:#]*(?:(?:no|nr|num|number)\b\.?[\s:#]*)?)[A-Z]{0,6}-?\d+(?:[-/]\d+)*(?: \d{2,4}){0,3})")
EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]*\w")
PLACEHOLDER = re.compile(r"\b(TODO|TBD|XXX|lorem ipsum)\b|\[(?:your|insert|company|name|date)[^\]]*\]|\{\{[^}]*\}\}", re.I)
_WORD = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
_LARGEST_PART = 20_000_000  # bytes of XML; a CV is far smaller, an archive bomb is not


class Unreadable(Exception):
    """Damaged or locked: stops approval."""


class NotChecked(Exception):
    """May be fine, but nobody has looked inside: has to be acknowledged."""


def _docx(path):
    try:
        with zipfile.ZipFile(path) as archive:
            parts = [i for i in archive.infolist()
                     if re.fullmatch(r"word/(document|header\d*|footer\d*|footnotes)\.xml", i.filename)]
            if not any(i.filename == "word/document.xml" for i in parts):
                raise Unreadable("is not a Word document")
            if sum(i.file_size for i in parts) > _LARGEST_PART:
                raise Unreadable("is far larger inside than a document should be")
            lines = []
            for part in parts:
                data = archive.read(part)
                for paragraph in storage.parse_xml(data).iter(f"{_WORD}p"):
                    pieces = []
                    for node in paragraph.iter():
                        if node.tag == f"{_WORD}t":
                            pieces.append(node.text or "")
                        elif node.tag in (f"{_WORD}tab", f"{_WORD}br"):
                            pieces.append(" ")
                    lines.append("".join(pieces))
    except (zipfile.BadZipFile, zlib.error, ValueError, EOFError, KeyError, OSError, RuntimeError, NotImplementedError):
        raise Unreadable("could not be opened (damaged, password-protected or not really a .docx)")
    text = "\n".join(lines)
    if not text.strip():
        raise NotChecked("holds no readable text (a picture of a document?)")
    return text


@contextlib.contextmanager
def _quiet_pypdf():
    """pypdf reports damage itself (a log line on standard error, a warning); our own plain message replaces that."""
    logger = logging.getLogger("pypdf")
    before = logger.level, logger.propagate, logger.disabled
    logger.setLevel(logging.CRITICAL + 1)
    logger.propagate = False
    logger.disabled = True
    try:
        with warnings.catch_warnings(), contextlib.redirect_stderr(io.StringIO()):
            warnings.simplefilter("ignore")
            yield
    finally:
        logger.level, logger.propagate, logger.disabled = before


def _pdf(path):
    try:
        import pypdf
    except ImportError:
        raise NotChecked('was not read: PDF checks need the optional reader (pip install "rolekeel[pdf]")')
    try:
        with _quiet_pypdf():
            reader = pypdf.PdfReader(path)
            # many PDFs are encrypted only to restrict editing and open without a password
            if reader.is_encrypted and not reader.decrypt(""):
                raise Unreadable("is password-protected, so an employer's system may not read it either")
            pages = [page.extract_text() or "" for page in reader.pages]
    except Unreadable:
        raise
    except pypdf.errors.DependencyError:
        raise NotChecked("is encrypted in a way that needs one more library to read (pip install cryptography)")
    except Exception:  # a reader of untrusted files fails in many ways; every one of them means "not checked"
        raise Unreadable("could not be read (damaged?)")
    empty = [n for n, text in enumerate(pages, start=1) if len(text.strip()) < 20]
    if not pages or len(empty) == len(pages):
        raise NotChecked("holds no readable text (a scan?)")
    return "\n".join(pages), empty


def read(path):
    """-> (text, [what could not be read]). Raises Unreadable or NotChecked."""
    kind = path.suffix.lower()
    if kind in TEXT_TYPES:
        try:
            text = path.read_text(encoding="utf-8-sig")
        except UnicodeDecodeError:
            text = None
        if text is None or "\0" in text:
            raise Unreadable("is not saved as UTF-8, so it could not be checked. Save it as UTF-8")
        return text, []
    if kind == ".docx":
        return _docx(path), []
    if kind == ".pdf":
        text, empty = _pdf(path)
        return text, [f"page(s) {', '.join(map(str, empty))} hold no readable text"] if empty else []
    raise NotChecked("is a file type that cannot be checked")


def _digits(phone):
    digits = re.sub(r"\D", "", phone or "")
    return digits[2:] if digits.startswith("00") else digits


def _wrong_phones(text, phone, region):
    """Numbers in the text that are not yours. National formats need the optional `phonenumbers` library."""
    # a registration number is not a telephone number; the text keeps its length, so positions stay the same
    text = _REGISTRATION.sub(lambda m: "|" * len(m.group(0)), text)
    found = {m.strip() for m in PHONE.findall(text) if _digits(m) != phone}
    try:
        import phonenumbers
    except ImportError:
        return sorted(found)
    dates = {i for date in _DATE.finditer(text) for i in range(*date.span())}
    # read twice: as written, and with the dates blanked out, so a number that follows a date is not read as one with it
    blanked = "".join("|" if i in dates else c for i, c in enumerate(text))
    for source in (text, blanked):
        for match in phonenumbers.PhoneNumberMatcher(source, region or None):
            # nothing but dates: every digit belongs to one (a number written with + or 00 is never a date)
            if not match.raw_string.lstrip("( ").startswith(("+", "00")) and all(
                    i in dates for i in range(match.start, match.end) if source[i].isdigit()):
                continue
            digits = f"{match.number.country_code}{match.number.national_number}"
            if digits != phone and not any(_digits(match.raw_string) == _digits(other) for other in found):
                found.add(match.raw_string.strip())
    return sorted(found)


def folder_files(ws, vacancy_id):
    folder = ws.documents / ws.check_id(vacancy_id)
    if not folder.is_dir():
        return []
    return sorted(p for p in folder.rglob("*") if p.is_file() and p.name.lower() not in IGNORED_FILES
                  and not p.name.startswith((".", "~$")))


def check(ws, vacancy_id, profile):
    """-> {"problems": [...], "warnings": [...], "unchecked": [...]}. Problems stop approval; unchecked items must be
    acknowledged; warnings are for you to judge."""
    problems, warnings, unchecked = [], [], []
    files = folder_files(ws, vacancy_id)
    if not any(p.stat().st_size for p in files):
        problems.append(f"No documents in documents/{vacancy_id}/ (add at least your CV).")
    contact = profile.get("contact", {})
    email, phone = str(contact.get("email", "")).lower(), _digits(contact.get("phone", ""))
    region = str(profile.get("location", {}).get("country", "")).upper()
    skills = {str(s).lower() for s in profile.get("skills", [])}
    watched = [(str(s), "your profile lists under never_claim") for s in profile.get("never_claim", [])
               if str(s).lower() not in skills]
    try:
        watched += facts.not_claimable(ws)
    except (WorkspaceError, ValueError) as error:  # what you must not claim is unknown, so nothing can be approved
        problems.append(f"The documents could not be checked against your facts: {error}")
    for path in files:
        name = ws.relative(path)
        try:
            text, gaps = read(path)
        except Unreadable as error:
            problems.append(f"{name}: {error}.")
            continue
        except NotChecked as error:
            unchecked.append(f"{name} {error}.")
            continue
        unchecked += [f"{name}: {gap}, so that part was not checked." for gap in gaps]
        for found in sorted(set(EMAIL.findall(text))):
            if found.lower() != email:
                problems.append(f"{name}: e-mail {found} does not match your profile.")
        for found in _wrong_phones(text, phone, region):
            problems.append(f"{name}: phone number {found} does not match your profile.")
        for match in PLACEHOLDER.finditer(text):
            problems.append(f"{name}: unfinished placeholder '{match.group(0)}'.")
        main, strays = wording.mixed_lines(text)
        for code, line in strays[:5]:  # Rolekeel never translates for you: you write the line in the document's language
            problems.append(f"{name}: a {wording.LANGUAGES[code]} line in a {wording.LANGUAGES[main]} document: "
                            f"\"{line[:80]}\". Write it in {wording.LANGUAGES[main]} yourself, or remove it.")
        for claim, why in watched:
            if re.search(rf"(?<!\w){re.escape(claim)}(?!\w)", text, re.I):
                problems.append(f"{name}: mentions '{claim}', which {why}.")
    return {"problems": problems, "warnings": warnings, "unchecked": unchecked}
