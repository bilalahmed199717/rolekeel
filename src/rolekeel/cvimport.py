"""Read a CV you already have (Word, PDF or text; English or German) and propose facts for you to confirm one by one.

Nothing is stored by reading it. A proposal is built only from words of the file, shows the lines it came from, and
becomes a fact only when you confirm that one (see add). What cannot be placed is listed, never guessed. Contact
details are skipped: your profile already holds the ones documents are checked against.
"""
import binascii
import base64
import json
import pathlib
import re
import zipfile
from importlib import resources

from . import documents, facts, forms, sandbox, storage, wording
from .schema import WorkspaceError

TYPES = (".docx", ".pdf", ".txt", ".md")
_LARGEST = 8_000_000
_W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


def _load_headings():
    """-> ({heading: kind}, {kind: [words that end a heading of that kind]}) from data/cv_headings.json."""
    data = json.loads(resources.files("rolekeel").joinpath("data", "cv_headings.json").read_text(encoding="utf-8"))
    known = {}
    for kind, names in data["sections"].items():
        for name in names:
            known.setdefault(name.casefold(), kind)
    return known, {kind: frozenset(words) for kind, words in data["keywords"].items()}


_SECTION, _KEYWORDS = _load_headings()
_KEYWORD_ORDER = ("licence", "qualification", "employment", "skill", "project", "education", "summary")
_AND = frozenset(("and", "und", "et", "y", "e", "en", "&", "e"))
_DATED_KINDS = ("employment", "education", "project")
_MONTH = (r"(?:jan|ene|gen|feb|fév|fev|mar|mär|mrt|apr|avr|abr|may|mai|mei|mag|jun|jui|giu|jul|lug|aug|aoû|ago|sep|"
          r"set|oct|okt|out|ott|nov|dec|déc|dez|dic)[a-zäéûô]*\.?")
_WHEN = rf"(?:(?:\d{{1,2}}\.)?(?:0?[1-9]|1[0-2])\s?[./]\s?(?:19|20)\d\d|{_MONTH}\s(?:de\s|del\s)?(?:19|20)\d\d|(?:19|20)\d\d(?:-(?:0[1-9]|1[0-2]))?)"
_OPEN = (r"(?:present|today|current|now|ongoing|heute|laufend|jetzt|dato|à ce jour|actuellement|aujourd'hui|en cours|"
         r"actualidad|actualmente|la fecha|hasta hoy|presente|atualidade|atualmente|atual|até hoje|oggi|ad oggi|attuale|"
         r"in corso|heden|nu|huidig|momenteel|lopend)")
_RANGE = re.compile(rf"(?<![\w.])(?:(?P<since>since|seit|ab|depuis|desde|dès|dal|da|sinds|vanaf)\s+(?P<one>{_WHEN})|(?P<start>{_WHEN})\s*"
                    rf"(?:-|–|—|\bbis\b|\bto\b|\buntil\b|\bà\b|\bau\b|\bhasta\b|\batté\b|\baté\b|\btot\b|\bt/m\b|\ba\b|\bal\b|\bfino al\b)\s*(?P<end>{_WHEN}|{_OPEN}))(?![\w])", re.I)
_SINGLE = re.compile(rf"(?<![\w.]){_WHEN}(?![\w.])", re.I)
_MONTHS = {"jan": 1, "ene": 1, "gen": 1, "feb": 2, "fév": 2, "fev": 2, "mar": 3, "mär": 3, "mrt": 3, "apr": 4, "avr": 4,
           "abr": 4, "may": 5, "mai": 5, "mei": 5, "mag": 5, "jun": 6, "giu": 6, "jul": 7, "lug": 7, "aug": 8, "aoû": 8,
           "ago": 8, "sep": 9, "set": 9, "oct": 10, "okt": 10, "out": 10, "ott": 10, "nov": 11, "dec": 12, "déc": 12,
           "dez": 12, "dic": 12}
_MONTHS4 = {"juin": 6, "juil": 7, "juli": 7}
_BULLET = re.compile(r"^\s*(?:[•·▪●◦‣*➢►✓-]|–(?=\s))\s*")
_ORGANISATION = re.compile(r"\b(gmbh|ag|kg|se|mbh|inc|ltd|llc|plc|corp|company|university|universität|hochschule|college|"
                           r"school|\w*schule|klinik\w*|\w*klinikum|hospital|institute?|institut|lehrstuhl|chair|"
                           r"\w*residenz|e\.\s?v\.|stadtwerke|stadtverwaltung|council|gymnasium|\w*krankenhaus|\w*büro|amt|sarl|sas|université|école|lycée|hôpital|clinique|mairie|"
                           r"association|cabinet|société|universidad|colegio|instituto|clínica|ayuntamiento|fundación|empresa|"
                           r"ministerio|lda|universidade|escola|câmara|fundação|università|scuola|liceo|istituto|ospedale|"
                           r"comune|fondazione|azienda|universiteit|hogeschool|ziekenhuis|gemeente|stichting|bedrijf|"
                           r"s\.?r\.?l\.?|s\.?p\.?a\.?|b\.?v\.?|n\.?v\.?|s\.?l\.?)\b|"
                           # words that name a firm only at the end: "Acme Software", not "Software Engineer"
                           r"\b(software|solutions|group|consulting|labs|technologies|analytics|bank|partners|logistik|"
                           r"polytechnic|holdings)(?:\s*\([^)]*\))?$", re.I)
_LEGAL = re.compile(r"\b(gmbh|ag|kg|se|mbh|inc|ltd|llc|plc|corp|e\.\s?v\.)(?!\w)", re.I)
# how a job title ends, in English and (also inside a compound) German
_ROLE = re.compile(r"(teacher|pharmacist|officer|secretary|manager|developer|engineer|analyst|assistant|nurse|specialist|"
                   r"coordinator|consultant|director|lead|head of [\w ]+|clerk|intern|technician|designer|accountant|"
                   r"administrator|planner|scientist|supervisor|planer(?:in)?|leiter(?:in)?|leitung|kauffrau|kaufmann|"
                   r"fachkraft|fachfrau|fachmann|mitarbeiter(?:in)?|berater(?:in)?|entwickler(?:in)?|lehrer(?:in)?|"
                   r"assistent(?:in)?|werkstudent(?:in)?|hilfskraft|koordinator(?:in)?|ingenieur(?:in)?|"
                   # French, Spanish, Portuguese, Italian, Dutch
                   r"responsable|charg[ée]e? de [\w ]+|ing[ée]nieure?|assistante?|conseill(?:er|ère)|infirmi(?:er|ère)|"
                   r"enseignante?|technicien(?:ne)?|gestionnaire|directeur|directrice|chef de [\w ]+|analyste|"
                   r"d[ée]veloppeu(?:r|se)|comptable|stagiaire|coordinat(?:eur|rice)|ingeniero|ingeniera|asistente|"
                   r"enfermero|enfermera|profesora?|t[ée]cnic[oa]|gerente|directora?|analista|desarrolladora?|contable|"
                   r"becari[oa]|coordinadora?|jefe de [\w ]+|administrativ[oa]|auxiliar|consultora?|m[ée]dic[oa]|"
                   r"respons[áa]vel|engenheir[oa]|enfermeir[oa]|diretora?|desenvolvedora?|contabilista|"
                   r"estagi[áa]ri[oa]|coordenadora?|chefe de [\w ]+|ingegnere|infermier[ea]|insegnante|"
                   r"direttore|sviluppator(?:e|trice)|stagista|coordinator(?:e|trice)|impiegat[oa]|consulente|medico|"
                   r"medewerker|ontwikkelaar|verpleegkundige|docent|leraar|technicus|analist|boekhouder|"
                   r"stagiair|co[öo]rdinator|adviseur|consultant|hoofd [\w ]+)"
                   r"(?:\s*\([^)]*\))?$", re.I)
_SENTENCE = re.compile(r"^\S+(?:\s+\S+){5,}[.!]$")
_CONTACT = re.compile(r"@|\+\d|\b(?:phone|telefon|mobile?|e-?mail|address|adresse|linkedin|github|geburt\w*|born|"
                      r"date of birth|nationality|staatsangehörigkeit|familienstand|date de naissance|né le|née le|nationalité|"
                      r"situation familiale|fecha de nacimiento|nacionalidad|estado civil|dni|nie|cédula|curp|rut|"
                      r"data de nascimento|nacionalidade|naturalidade|nif|cpf|data di nascita|nato il|nata il|"
                      r"nazionalità|stato civile|codice fiscale|geboortedatum|geboren|nationaliteit|burgerlijke staat)\b"
                      r"|https?://|www\.", re.I)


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
    word = re.match(r"[a-zäéûô]{3}", value.strip(), re.I)
    if word:
        four = re.match(r"[a-zéû]{4}", value.strip(), re.I)
        number = _MONTHS4.get(four.group().lower()) if four else None
        number = number or _MONTHS.get(word.group().lower())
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


def _plain_heading(text):
    """A heading without numbering, decoration, a closing colon or letter case."""
    text = str(text).replace("\u2019", "'").replace("&", " and ")
    text = re.sub(r"^\s*(?:\d{1,2}|[ivx]{1,4})[.)]\s+", "", text.strip(), flags=re.I)
    text = text.strip(" \t:-\u2013\u2014_=*\u2022\u00b7#|/")
    return re.sub(r"\s+", " ", text.casefold())


def _heading(text):
    """The kind of section a heading opens ("employment", "licence", ...), or None. A heading is known by its whole text;
    a short line that ends in a word such as experience, licences or certificates is taken for one of that kind."""
    plain = _plain_heading(text)
    if not plain or len(plain) > 60:
        return None
    if plain in _SECTION:
        return _SECTION[plain]
    words = plain.split()
    if len(words) > 5 or re.search(r"[\d@,;.|]|https?:", plain):
        return None
    lead = words[:-2] if len(words) > 2 and words[-2] in _AND else []
    for kind in _KEYWORD_ORDER:
        names = _KEYWORDS.get(kind, ())
        if words[-1] in names or (lead and words[-3] in names) or (len(words) > 2 and words[1] in _AND and words[0] in names):
            return kind
    return None


def _unknown_heading(text):
    """A line in capitals that is no known heading: the start of a section Rolekeel does not read."""
    plain = str(text).strip(" :")
    return (8 <= len(plain) <= 40 and plain.isupper() and len(plain.split()) <= 5 and not re.search(r"[\d@,;.]", plain))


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


_SUMMARY_LONG = 300  # characters: a summary is a few lines; more usually has jobs or studies in it


def _header_start(mine, first):
    """Where the entry whose first dated line is `first` begins: up to three short lines above it belong to it."""
    start = first
    while start > 0 and first - start < 3:
        text, listed = mine[start - 1]
        if listed or len(text) > 70 or text.endswith((".", "!", "?")) or _SENTENCE.match(text):
            break
        start -= 1
    return start


def _summary(mine):
    """-> (the lines that are a summary, the lines after them that hold dated entries, which are not)."""
    first = next((n for n, (text, listed) in enumerate(mine)
                  if not listed and _dates(text) and not _SENTENCE.match(text)), None)
    if first is None:
        return mine, []
    start = _header_start(mine, first)
    return mine[:start], mine[start:]


def _checked(proposals, warnings, where):
    """A summary that is long or holds dates or an employer says that a heading above it was not recognised."""
    for proposal in proposals:
        if proposal["fact"]["kind"] != "summary":
            continue
        text = " ".join(proposal["source"])
        reasons = []
        if len(text) > _SUMMARY_LONG:
            reasons.append(f"it is {len(text)} characters long (a summary is normally a few lines)")
        if _RANGE.search(text) or len(re.findall(r"(?<!\d)(?:19|20)\d\d(?!\d)", text)) >= 2:
            reasons.append("it contains dates")
        if _ORGANISATION.search(text) and re.search(r"[A-ZÄÖÜ][\w.&-]+ (?:GmbH|AG|Ltd|Inc|LLC|S\.?L\.?|Lda|B\.V\.)", text):
            reasons.append("it names an employer")
        if reasons:
            note = ("check this summary: " + "; ".join(reasons) + ". A heading above jobs or studies may not have been "
                    "recognised. Split it: keep only the lines that describe you, and add the jobs under Experience")
            proposal["doubts"].append(note)
            warnings.append(f"The summary needs a look: {'; '.join(reasons)}.")


def _qualified(text):
    """One line of a certificate, licence or registration section -> [(name, start, end)]."""
    period = _dates(text)
    if period:
        start, end, name = period
        return [(name, start, end)] if name else []
    single = re.search(rf"[\t(,|\u2013-]?\s*({_WHEN})\)?\s*$", text, re.I)
    if single:
        return [(text[:single.start()].strip(" ,|(\u2013-"), "", _month(single.group(1)))]
    parts = [p.strip(" .") for p in re.split(r"[,;\u2022\u00b7|](?![^()]*\))", text) if p.strip(" .")]
    if len(parts) >= 3 and all(len(p) <= 28 and len(p.split()) <= 3 for p in parts):  # "BLS, ACLS, PALS"
        return [(p, "", "") for p in parts]
    return [(text, "", "")]


def propose(lines):
    """-> {"proposals": [{"fact", "source": [lines], "doubts": [text]}], "unplaced": [lines], "language": "en"|"de"|...,
    "warnings": [text]}"""
    sections, kind, unplaced, warnings = [], None, [], []
    for text, listed in lines:
        found = None if listed else _heading(text)
        inline = re.match(r"([^:]{3,40}):\s+(.+)$", text)
        if not found and not listed and inline and _heading(inline.group(1)) in ("skill", "language", "qualification", "licence"):
            kind_here = _heading(inline.group(1))
            pieces = _split(inline.group(2)) if kind_here in ("qualification", "licence") else [inline.group(2)]
            sections.append((kind_here, [(piece, False) for piece in pieces]))
            continue
        if found:
            kind = found
            sections.append((kind, []))
        elif kind and kind not in _DATED_KINDS and kind != "summary" and not listed and _unknown_heading(text):
            kind = "skip"  # a section in capitals that is not known: it is listed, not mixed into the one above
            sections.append((kind, []))
            warnings.append(f"The heading \"{text.strip(' :')}\" is not one Rolekeel knows; what is under it is listed "
                            "under \"Not used from the file\".")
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
            head, rest = _summary(mine)
            if head:
                text = " ".join(t for t, _ in head)
                proposals.append(_proposal("summary", text[:600], [t for t, _ in head],
                                           doubts=["shortened to 600 characters"] if len(text) > 600 else ()))
            if rest:  # jobs or studies under a summary: a heading above them was not recognised
                found, left = _dated("employment", rest)
                for proposal in found:
                    proposal["doubts"].append("found under the summary: check whether this is a job, a study or something else")
                proposals += found
                unplaced += left
                warnings.append(f"{len(found)} dated entr{'y' if len(found) == 1 else 'ies'} stood under the summary, so a "
                                "heading above them was probably not recognised. They are proposed as experience: check each one.")
        elif kind in ("qualification", "licence"):  # certificates, licences and registrations are qualification facts
            for text, _ in mine:
                made = [(n, a, b) for n, a, b in _qualified(text) if n]
                if not made:
                    unplaced.append(text)
                for name, start, end in made:
                    proposals.append(_proposal("qualification", name, [text], start=start, end=end))
        else:
            for text, _ in mine:
                if kind == "language":  # "German: native", "Englisch - C1": one language to a proposal
                    items = [(_language(p), p) for p in _split_languages(text)]
                else:
                    items = [(p, p) for p in _split(text)]
                for item, piece in items:  # the source is the piece itself, not the whole line repeated for each
                    if len(item) > 60:
                        unplaced.append(item)
                    elif item:
                        proposals.append(_proposal(kind, item, [piece]))
    seen, unique = set(), []
    for proposal in proposals:
        key = _key(proposal["fact"])
        if key not in seen:
            seen.add(key)
            unique.append(proposal)
    _checked(unique, warnings, "")
    body = " . ".join(t for t, _ in lines)
    return {"proposals": unique, "unplaced": list(dict.fromkeys(unplaced)), "language": wording.guess(body) or "en",
            "warnings": list(dict.fromkeys(warnings))}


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
