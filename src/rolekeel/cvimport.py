"""Read a CV you already have (Word, PDF or text; English or German) and propose facts for you to confirm one by one.

Nothing is stored by reading it. A proposal is built only from words of the file, shows the lines it came from, and
becomes a fact only when you confirm that one (see add). What cannot be placed is listed, never guessed. Contact
details are skipped: your profile already holds the ones documents are checked against.
"""
import binascii
import base64
import pathlib
import re
import zipfile

from . import documents, facts, forms, sandbox, storage, wording
from .schema import WorkspaceError

TYPES = (".docx", ".pdf", ".txt", ".md")
_LARGEST = 8_000_000
_W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
_HEADINGS = {
    "summary": "summary|profile|professional summary|professional profile|about me|objective|profil|kurzprofil|über mich",
    "employment": "experience|work experience|professional experience|employment|employment history|work history|"
                  "career|berufserfahrung|praxiserfahrung|berufliche erfahrung|beruflicher werdegang|berufspraxis|"
                  "berufliche stationen|praktische erfahrung",
    "education": "education|education and training|academic background|ausbildung|studium|bildungsweg|bildung|"
                 "schulbildung|akademischer werdegang|ausbildung und studium",
    "project": "projects|selected projects|personal projects|projekte|projekterfahrung",
    "qualification": "certifications|certificates|certificates and licences|licences|licenses|qualifications|courses|"
                     "training|zertifikate|weiterbildung|weiterbildungen|fortbildungen|qualifikationen|"
                     "zertifikate und qualifikationen|zusatzqualifikationen|führerschein",
    "skill": "skills|technical skills|key skills|core competencies|competencies|it skills|kenntnisse|fähigkeiten|"
             "kompetenzen|it-kenntnisse|edv-kenntnisse|fachkenntnisse|besondere kenntnisse",
    "language": "languages|language skills|sprachen|sprachkenntnisse|fremdsprachen",
    "skip": "hobbies|interests|hobbys|interessen|references|referenzen|personal details|personal information|contact|"
            "persönliche daten|zur person|kontakt|ehrenamt|volunteering",
}
_SECTION = {name: kind for kind, names in _HEADINGS.items() for name in names.split("|")}
_MONTH = (r"(?:jan|feb|mar|mär|apr|may|mai|jun|jul|aug|sep|oct|okt|nov|dec|dez)[a-zä]*\.?")
_WHEN = rf"(?:(?:\d{{1,2}}\.)?(?:0?[1-9]|1[0-2])\s?[./]\s?(?:19|20)\d\d|{_MONTH}\s(?:19|20)\d\d|(?:19|20)\d\d(?:-(?:0[1-9]|1[0-2]))?)"
_OPEN = r"(?:present|today|current|now|ongoing|heute|laufend|jetzt|dato)"
_RANGE = re.compile(rf"(?<![\w.])(?:(?P<since>since|seit|ab)\s+(?P<one>{_WHEN})|(?P<start>{_WHEN})\s*"
                    rf"(?:-|–|—|\bbis\b|\bto\b|\buntil\b)\s*(?P<end>{_WHEN}|{_OPEN}))(?![\w])", re.I)
_SINGLE = re.compile(rf"(?<![\w.]){_WHEN}(?![\w.])", re.I)
_MONTHS = {"jan": 1, "feb": 2, "mar": 3, "mär": 3, "apr": 4, "may": 5, "mai": 5, "jun": 6, "jul": 7, "aug": 8,
           "sep": 9, "oct": 10, "okt": 10, "nov": 11, "dec": 12, "dez": 12}
_BULLET = re.compile(r"^\s*(?:[•·▪●◦‣*➢►✓-]|–(?=\s))\s*")
_ORGANISATION = re.compile(r"\b(gmbh|ag|kg|se|mbh|inc|ltd|llc|plc|corp|company|university|universität|hochschule|college|"
                           r"school|\w*schule|klinik\w*|\w*klinikum|hospital|institute?|institut|lehrstuhl|chair|"
                           r"\w*residenz|e\.\s?v\.|stadtwerke|stadtverwaltung|council|gymnasium|\w*krankenhaus|\w*büro|amt)\b|"
                           # words that name a firm only at the end: "Acme Software", not "Software Engineer"
                           r"\b(software|solutions|group|consulting|labs|technologies|analytics|bank|partners|logistik|"
                           r"polytechnic|holdings)(?:\s*\([^)]*\))?$", re.I)
_LEGAL = re.compile(r"\b(gmbh|ag|kg|se|mbh|inc|ltd|llc|plc|corp|e\.\s?v\.)(?!\w)", re.I)
# how a job title ends, in English and (also inside a compound) German
_ROLE = re.compile(r"(teacher|pharmacist|officer|secretary|manager|developer|engineer|analyst|assistant|nurse|specialist|"
                   r"coordinator|consultant|director|lead|head of [\w ]+|clerk|intern|technician|designer|accountant|"
                   r"administrator|planner|scientist|supervisor|planer(?:in)?|leiter(?:in)?|leitung|kauffrau|kaufmann|"
                   r"fachkraft|fachfrau|fachmann|mitarbeiter(?:in)?|berater(?:in)?|entwickler(?:in)?|lehrer(?:in)?|"
                   r"assistent(?:in)?|werkstudent(?:in)?|hilfskraft|koordinator(?:in)?|ingenieur(?:in)?)"
                   r"(?:\s*\([^)]*\))?$", re.I)
_SENTENCE = re.compile(r"^\S+(?:\s+\S+){5,}[.!]$")
_CONTACT = re.compile(r"@|\+\d|\b(?:phone|telefon|mobile?|e-?mail|address|adresse|linkedin|github|geburt\w*|born|"
                      r"date of birth|nationality|staatsangehörigkeit|familienstand)\b|https?://|www\.", re.I)


def _docx_lines(path):
    """Paragraphs in reading order; the cells of a table row that starts with a date are put on its line."""
    documents._docx(path)  # the same refusals as the document check: damaged, oversized, empty
    with zipfile.ZipFile(path) as archive:
        body = storage.parse_xml(archive.read("word/document.xml")).find(f"{_W}body")

    def paragraph(node):
        text = "".join((n.text or "") if n.tag == f"{_W}t" else "\t" if n.tag == f"{_W}tab" else
                       "\n" if n.tag == f"{_W}br" else "" for n in node.iter())
        listed = node.find(f"{_W}pPr/{_W}numPr") is not None or any(
            "List" in str(s.get(f"{_W}val")) for s in node.findall(f"{_W}pPr/{_W}pStyle"))
        return [(line, listed) for line in text.split("\n")]

    def walk(node):
        for child in node:
            if child.tag == f"{_W}p":
                yield from paragraph(child)
            elif child.tag == f"{_W}tbl":
                for row in child.findall(f"{_W}tr"):
                    cells = [list(walk(cell)) for cell in row.findall(f"{_W}tc")]
                    if len(cells) == 2 and cells[1] and _RANGE.search(" ".join(t for t, _ in cells[0])):
                        date = " ".join(t.strip() for t, _ in cells[0] if t.strip())
                        yield (f"{cells[1][0][0]}\t{date}", False)
                        yield from cells[1][1:]
                    elif len(cells) == 2 and all(len(c) == 1 and not c[0][1] for c in cells) and len(cells[0][0][0]) < 30 \
                            and not _heading(cells[0][0][0]) and cells[0][0][0].strip() and cells[1][0][0].strip():
                        yield (f"{cells[0][0][0].strip(' :')}: {cells[1][0][0].strip()}", False)  # label and value
                    else:
                        for cell in cells:
                            yield from cell
            else:
                yield from walk(child)

    return list(walk(body))


def lines_of(path):
    """-> [(line, marked as a list item)]; raises WorkspaceError when the file cannot be read."""
    try:
        if path.suffix.lower() == ".docx":
            found = _docx_lines(path)
        else:
            found = [(line, False) for line in documents.read(path)[0].splitlines()]
    except (documents.Unreadable, documents.NotChecked) as error:
        raise WorkspaceError(f"That CV {error}.")
    out = []
    for text, listed in found:
        text = re.sub(r"^\s*#+\s*|\*\*", "", text).replace("\xa0", " ")
        mark = _BULLET.match(text)
        if mark:
            text, listed = text[mark.end():], True
        if text.strip():
            out.append((text.strip(), listed))
    return out


def _month(value):
    """"03/2021", "March 2021", "2021" -> "2021-03", "2021"."""
    year = re.search(r"(?:19|20)\d\d", value).group()
    word = re.match(r"[a-zä]{3}", value.strip(), re.I)
    if word:
        number = _MONTHS.get(word.group().lower())
    else:
        found = re.search(r"(?:^|\.)\s?(0?[1-9]|1[0-2])\s?[./]\s?(?=(?:19|20))|(?<=\d{4}-)(\d\d)", value.strip())
        number = int(found.group(1) or found.group(2)) if found else None
    return f"{year}-{number:02d}" if number else year


def _dates(text):
    """-> (start, end, the text without them), or None when the line holds no period."""
    found = _RANGE.search(text)
    if found:
        start = _month(found["one"] or found["start"])
        end = "" if found["since"] or re.fullmatch(_OPEN, found["end"], re.I) else _month(found["end"])
    else:
        return None
    rest = (text[:found.start()] + " " + text[found.end():])
    return start, end, re.sub(r"\(\s*\)", "", rest).strip(" \t|,;:–—-")


def _heading(text):
    return _SECTION.get(re.sub(r"\s+", " ", text.casefold()).strip(" :\t").replace("&", "and").replace(" und ", " und "))


def _parts(header):
    """-> the pieces of the lines above a job or a degree, in order."""
    out = []
    for line in header:
        out += [p.strip(" ,;") for p in re.split(r"\t| {2,}| \| | – | — | - |, | @ | at (?=[A-ZÄÖÜ])| bei (?=[A-ZÄÖÜ])", line)
                if p.strip(" ,;")]
    return out


def _proposal(kind, name, source, organisation="", start="", end="", details=(), doubts=()):
    fact = {"kind": kind, "name": name.strip()[:200], "status": "confirmed"}
    for key, value in (("organisation", organisation.strip()[:200]), ("start", start), ("end", end),
                       ("details", list(details))):
        if value:
            fact[key] = value
    return {"fact": fact, "source": list(source), "doubts": list(doubts)}


def _entry(kind, entry):
    parts, doubts = _parts(entry["header"]), []
    if not parts:
        return None
    # a legal form settles it; otherwise a job title is never read as the employer, whatever words it holds
    roles = [p for p in parts if kind == "employment" and _ROLE.search(p) and not _LEGAL.search(p)]
    firm = [p for p in parts if p not in roles and _ORGANISATION.search(p)]
    name = next(iter(roles), next((p for p in parts if p not in firm), parts[0]))
    if kind == "education":  # "Ausbildung zur ... " and "B.Sc. ..." are the name even next to a school
        name = next((p for p in parts if facts.is_degree(p)), name)
    others = [p for p in parts if p != name]
    organisation = next((p for p in others if p in firm), others[0] if others else "")
    if organisation and (organisation not in firm or kind == "employment" and name not in roles):
        doubts.append("check which part is the job title and which the employer or school")
    if len(others) > 1:
        doubts.append("not used: " + ", ".join(p for p in others if p != organisation))
    if kind != "project" and not entry["start"]:
        doubts.append("no dates found")
    return _proposal(kind, name, entry["source"], organisation, entry["start"], entry["end"], entry["details"], doubts)


def _dated(kind, lines):
    """Jobs, studies and projects: header lines, a period somewhere among them, then what was done."""
    entries, current = [], None

    def new():
        entries.append({"header": [], "details": [], "source": [], "start": "", "end": "", "dated": False})
        return entries[-1]

    for position, (text, listed) in enumerate(lines):
        period = _dates(text)
        if period is None and not listed and kind != "employment":
            single = re.search(rf"[\t(,|]\s*({_WHEN})\)?\s*$", text, re.I)
            if single:
                period = ("", _month(single.group(1)), text[:single.start()].strip(" ,|"))
        if listed or (period is None and _SENTENCE.match(text) and current and current["header"]):
            current = current or new()
            current["details"].append(text)
        elif period:
            start, end, rest = period
            if current is None or current["dated"] or current["details"]:
                current = new()
            current.update(start=start, end=end, dated=True)
            if rest:
                current["header"].append(rest)
        else:
            following = lines[position + 1:position + 3]
            starts_next = any(_dates(t) and not b for t, b in following)
            if current is None or current["details"] and (starts_next or kind != "employment" or len(text) < 60):
                # after a list, a short line starts the next entry; a wrapped long one continues the list
                if current and current["details"] and text[:1].islower():
                    current["details"][-1] += " " + text
                    current["source"].append(text)
                    continue
                current = new()
            elif current["details"]:
                current["details"][-1] += " " + text
                current["source"].append(text)
                continue
            elif len(current["header"]) >= 2 and current["dated"]:
                current["details"].append(text)
                current["source"].append(text)
                continue
            current["header"].append(text)
        current["source"].append(text)
    found, left = [], []
    for entry in entries:
        proposal = _entry(kind, entry)
        if proposal:
            found.append(proposal)
        else:
            left += entry["source"]
    return found, left


def _split(text):
    """"Python, SQL (joins, views), Excel" as three; a "Tools:" label in front of a group is dropped."""
    parts = [re.sub(r"^[^:()]{2,30}:\s+", "", p.strip()).strip(" .")
             for p in re.split(r"[,;•·|](?![^()]*\))|\t", text)]
    return [p for p in parts if p]


def propose(lines):
    """-> {"proposals": [{"fact", "source": [lines], "doubts": [text]}], "unplaced": [lines], "language": "en"|"de"}"""
    sections, kind, unplaced = [], None, []
    for text, listed in lines:
        found = None if listed else _heading(text)
        inline = re.match(r"([^:]{3,40}):\s+(.+)$", text)
        if not found and inline and _heading(inline.group(1)) in ("skill", "language"):
            sections.append((_heading(inline.group(1)), [(inline.group(2), False)]))
            continue
        if found:
            kind = found
            sections.append((kind, []))
        elif kind:
            sections[-1][1].append((text, listed))
        elif not _CONTACT.search(text):
            unplaced.append(text)
    proposals = []
    for kind, mine in sections:
        if kind == "skip":
            unplaced += [t for t, _ in mine if not _CONTACT.search(t)]
        elif not mine:
            continue
        elif kind in ("employment", "education", "project"):
            found, left = _dated(kind, mine)
            proposals += found
            unplaced += left
        elif kind == "summary":
            text = " ".join(t for t, _ in mine)
            proposals.append(_proposal("summary", text[:600], [t for t, _ in mine]))
        elif kind == "qualification":
            for text, _ in mine:
                period = _dates(text)
                single = None if period else re.search(rf"[\t(,|–-]?\s*({_WHEN})\)?\s*$", text, re.I)
                name, start, end = text, "", ""
                if period:
                    start, end, name = period
                elif single:
                    name, end = text[:single.start()].strip(" ,|(–-"), _month(single.group(1))
                if name:
                    proposals.append(_proposal("qualification", name, [text], start=start, end=end))
                else:
                    unplaced.append(text)
        else:
            for text, _ in mine:
                if kind == "language":  # "German: native", "Englisch - C1": one language to a proposal
                    items = [_language(p) for p in _split_languages(text)]
                else:
                    items = _split(text)
                for item in items:
                    if len(item) > 60:
                        unplaced.append(item)
                    elif item:
                        proposals.append(_proposal(kind, item, [text]))
    seen, unique = set(), []
    for proposal in proposals:
        key = _key(proposal["fact"])
        if key not in seen:
            seen.add(key)
            unique.append(proposal)
    body = " . ".join(t for t, _ in lines)
    return {"proposals": unique, "unplaced": list(dict.fromkeys(unplaced)), "language": wording.guess(body) or "en"}


def _language(text):
    """"Englisch - gut (B1)" as "Englisch (gut, B1)": your level stays in your words."""
    found = re.match(r"([^:(–-]+?)\s*(?::|\s[–-]\s)\s*(.+)$", text)
    if not found:
        return text
    level = re.sub(r"\s*\(([^()]*)\)", r", \1", found.group(2)).strip(" ,")
    return f"{found.group(1)} ({level})"


def _split_languages(text):
    return [p.strip(" .") for p in re.split(r"[,;•·|](?![^()]*\))|\t(?=[A-ZÄÖÜ])", text) if p.strip(" .")]


def _key(fact):
    return tuple(str(fact.get(k, "")).casefold() for k in ("kind", "name", "organisation", "start"))


def from_file(ws, name, data):
    """-> propose() of one CV, plus "known" on each proposal that facts.toml already holds. Writes nothing."""
    suffix = pathlib.PurePath(str(name or "")).suffix.lower()
    if suffix not in TYPES:
        raise WorkspaceError("A CV can be read from a Word (.docx), PDF, text or Markdown file.")
    if not data or len(data) > _LARGEST:
        raise WorkspaceError("The file is empty or larger than 8 MB.")
    with sandbox.temporary() as folder:  # a copy that is gone again afterwards
        path = pathlib.Path(folder) / ("cv" + suffix)
        path.write_bytes(data)
        result = propose(lines_of(path))
    held = {_key(f) for f in facts.load(ws)}
    for proposal in result["proposals"]:
        proposal["known"] = _key(proposal["fact"]) in held
    return result


def from_upload(ws, name, content_base64):
    try:
        data = base64.b64decode(str(content_base64 or ""), validate=True)
    except (binascii.Error, ValueError):
        raise WorkspaceError("The file did not arrive correctly; try again.")
    return from_file(ws, name, data)


def add(ws, fact):
    """Add the one fact you confirmed. It is appended to facts.toml (your comments stay; a .bak is kept)."""
    if not isinstance(fact, dict):
        raise WorkspaceError("Confirm one fact at a time.")
    item = forms._clean(fact, texts=("kind", "name", "organisation", "start", "end", *facts.WORDINGS),
                        lists=("details", "also", *facts.LINE_WORDINGS))
    item["status"] = "confirmed"  # never "verified": a CV is your statement, not evidence
    if _key(item) in {_key(f) for f in facts.load(ws)}:
        raise WorkspaceError("Your facts already hold this entry.")
    text = ws.facts_path.read_text(encoding="utf-8-sig") if ws.facts_path.is_file() else ""
    text = (text.rstrip("\n") + "\n\n" if text.strip() else "") + forms.table_list("fact", [item])
    facts.parse(ws, text)
    forms.replace_file(ws.facts_path, text)
    return {"added": item}
