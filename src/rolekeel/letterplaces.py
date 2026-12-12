"""The marked places of the cover letter Rolekeel drafted, filled in inside the window.

A draft letter has a marked place for what only you can say ("[Your own words: why this position ...]"). The approval
check refuses a package while a mark is in it. This lets you write those words in the app instead of in Word: only the
file cover-letter-draft.docx of one vacancy is touched, only the marked paragraph (and the paragraph a saved
suggestion put after it) is replaced, and the words are exactly what you typed. Nothing is written for you; the mark is
removed only by the button that says the words are yours.
"""
import html
import os
import re
import zipfile
from io import BytesIO

from . import documents, letters, storage
from .schema import WorkspaceError

FILE = "cover-letter-draft.docx"
_PART = "word/document.xml"
_PARAGRAPH = re.compile(r"<w:p\b[^>]*>.*?</w:p>", re.S)
_TEXT = re.compile(r"<w:t\b[^>]*>(.*?)</w:t>", re.S)
_PROPERTIES = re.compile(r"<w:pPr>.*?</w:pPr>", re.S)
_SUGGESTED = re.compile(r"Suggested from your saved paragraph")
LONGEST = 3000
SHORTEST = 15


def _read(ws, vacancy_id):
    path = ws.documents / ws.check_id(vacancy_id) / FILE
    if not path.is_file():
        raise WorkspaceError("There is no drafted cover letter for this vacancy.")
    try:
        with zipfile.ZipFile(path) as archive:
            return path, archive.read(_PART).decode("utf-8")
    except (zipfile.BadZipFile, KeyError, OSError, UnicodeDecodeError):
        raise WorkspaceError("The drafted cover letter could not be read here. Open the folder and edit it in Word.")


def _plain(paragraph):
    return html.unescape("".join(_TEXT.findall(paragraph)))


def places(ws, vacancy_id):
    """-> [{"index", "mark", "suggested"}] for every paragraph of the drafted letter that still holds a mark.
    `suggested` is your saved paragraph that was offered after the mark ("" when the place is empty)."""
    _, xml = _read(ws, vacancy_id)
    found = _PARAGRAPH.findall(xml)
    out = []
    for number, paragraph in enumerate(found):
        text = _plain(paragraph)
        mark = letters.MARKER.search(text)
        if not mark:
            continue
        follows = _plain(found[number + 1]).strip() if _SUGGESTED.search(text) and number + 1 < len(found) else ""
        out.append({"index": number, "mark": mark.group(0), "suggested": follows if not letters.MARKER.search(follows) else ""})
    return {"file": FILE, "places": out}


def _paragraphs(template, text):
    """The marked paragraph's own settings (style), with your words in plain runs, one paragraph per blank-line block."""
    settings = _PROPERTIES.search(template)
    settings = settings.group(0) if settings else ""
    blocks = [re.sub(r"\s*\n\s*", " ", b).strip() for b in re.split(r"\n\s*\n", text.strip()) if b.strip()]
    return "".join(f'<w:p>{settings}<w:r><w:t xml:space="preserve">{html.escape(b, quote=False)}</w:t></w:r></w:p>' for b in blocks)


def fill(ws, vacancy_id, index, text):
    """Replace the marked place number `index` by your words -> the places still open. Refused: nothing written, a text
    that is too short, one that holds a mark or another placeholder, a place that is no longer marked."""
    text = str(text or "").strip()
    if len(text) < SHORTEST:
        raise WorkspaceError(f"Write your own words first (at least {SHORTEST} characters). Nothing was changed.")
    if len(text) > LONGEST:
        raise WorkspaceError(f"At most {LONGEST} characters: a letter has to fit on one page. Nothing was changed.")
    if letters.MARKER.search(text) or documents.PLACEHOLDER.search(text):
        raise WorkspaceError("Your text still holds a mark or a placeholder such as [Your own words ...]. Remove it. Nothing was changed.")
    path, xml = _read(ws, vacancy_id)
    found = list(_PARAGRAPH.finditer(xml))
    try:
        index = int(index)
        start = found[index]
    except (TypeError, ValueError, IndexError):
        raise WorkspaceError("That place is not in the letter any more. Read the documents again.")
    if not letters.MARKER.search(_plain(start.group(0))):
        raise WorkspaceError("That place is no longer marked: the letter changed. Read the documents again. Nothing was changed.")
    end = start
    if _SUGGESTED.search(_plain(start.group(0))) and index + 1 < len(found):
        end = found[index + 1]  # the saved paragraph that was offered: the words you edited replace it
    changed = xml[:start.start()] + _paragraphs(start.group(0), text) + xml[end.end():]
    with zipfile.ZipFile(path) as archive:
        entries = [(info, archive.read(info.filename)) for info in archive.infolist()]
    buffer = BytesIO()
    with zipfile.ZipFile(buffer, "w") as out:
        for info, data in entries:
            copy = zipfile.ZipInfo(info.filename, date_time=info.date_time)
            copy.compress_type = zipfile.ZIP_DEFLATED
            out.writestr(copy, changed.encode("utf-8") if info.filename == _PART else data)
    fd, temporary = storage._temp_file(path.parent, path.name + ".")
    try:
        try:
            with os.fdopen(fd, "wb") as handle:
                handle.write(buffer.getvalue())
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(temporary, path)
        except OSError as error:
            raise storage.not_writable(path.parent, error)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)
    return {**places(ws, vacancy_id), "check": documents.check(ws, vacancy_id, ws.profile())}
