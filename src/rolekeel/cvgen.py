"""A tailored CV built only from your fact registry: it selects and orders what you have verified or confirmed.

No sentence is written for you. Every line comes from facts.toml (or your contact details), so nothing can be claimed
that you did not record. Tailoring means: skills the posting names come first, and jobs and projects that share words
with the posting come before others. What the posting names and your records do not hold is listed for you, not added.
"""
import io
import re
import zipfile
from xml.sax.saxutils import escape

from . import documents, facts, skills
from .schema import WorkspaceError

SECTIONS = (("summary", "Profile"), ("skill", "Skills"), ("employment", "Experience"), ("project", "Projects"),
            ("education", "Education"), ("qualification", "Certificates"), ("language", "Languages"),
            ("other", "Additional"))


def _words(text):
    return {w for w in re.findall(r"[^\W\d_]{4,}", str(text).casefold())}


def _period(item):
    start, end = str(item.get("start") or ""), str(item.get("end") or "")
    if not start:
        return end
    return f"{start} – {end or 'present'}"


def build(ws, vacancy_id):
    """-> {"contact": [...], "sections": [(title, [entry])], "missing": [...], "left_out": n, "excluded": [...]}"""
    vacancy, profile = ws.vacancy(vacancy_id), ws.profile()
    items = facts.load(ws)
    usable = [f for f in items if f["status"] in facts.CLAIMABLE]
    if not usable:
        raise WorkspaceError("A CV is built from facts.toml, which has no verified or confirmed facts yet. "
                             "See docs/CONFIGURATION.md, or run: rolekeel facts --start")
    posting = f"{vacancy['title']}\n{vacancy['description']}"
    vocabulary = skills.vocabulary(ws, profile)
    asked = set(skills.mentioned(posting, vocabulary))
    wanted = _words(posting)

    def names(item):
        return " ".join([item["name"], *item.get("also", []), *item.get("details", []), item.get("organisation", "")])

    def relevance(item):
        return len(set(skills.mentioned(names(item), vocabulary)) & asked) * 10 + len(_words(names(item)) & wanted)

    sections = []
    for kind, title in SECTIONS:
        mine = [f for f in usable if f["kind"] == kind]
        if kind in ("skill", "project"):
            mine.sort(key=lambda f: -relevance(f))  # stable: your order decides between equals
        elif kind in ("employment", "education"):
            mine.sort(key=lambda f: str(f.get("end") or "9999") + str(f.get("start") or ""), reverse=True)
        if not mine:
            continue
        if kind == "skill":
            sections.append((title, [{"line": ", ".join(f["name"] for f in mine)}]))
            continue
        entries = []
        for item in mine:
            head = ", ".join(x for x in (item["name"], item.get("organisation", "")) if x)
            details = sorted(item.get("details", []), key=lambda d: -len(_words(d) & wanted))
            entry = {"line": head, "period": _period(item)}
            if kind in ("employment", "education", "project"):  # these have a bold heading with lines under it
                entry["details"] = details
            else:
                entry["details_plain"] = details
            entries.append(entry)
        sections.append((title, entries))
    held = skills.held(ws, profile, vocabulary)
    contact = profile.get("contact", {})
    place = ", ".join(x for x in (profile.get("location", {}).get("city", ""),
                                  profile.get("location", {}).get("country", "")) if x)
    return {"vacancy": vacancy, "name": str(profile.get("name") or ""),
            "contact": [x for x in (contact.get("email", ""), contact.get("phone", ""), place) if x],
            "sections": sections, "missing": sorted(asked - held, key=str.casefold),
            "excluded": [f["name"] for f in items if f["status"] not in facts.CLAIMABLE]}


def markdown(draft):
    lines = [f"# {draft['name']}", " | ".join(draft["contact"]), ""]
    for title, entries in draft["sections"]:
        lines += [f"## {title}", ""]
        for entry in entries:
            period = f" ({entry['period']})" if entry.get("period") else ""
            lines.append(f"**{entry['line']}**{period}" if "details" in entry else entry["line"])
            lines += [f"- {d}" for d in entry.get("details", entry.get("details_plain", []))]
            lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def _paragraph(text, size=21, bold=False, after=60, bullet=False, heading=False):
    properties = f'<w:spacing w:after="{after}"/>'
    if bullet:
        properties += '<w:ind w:left="284" w:hanging="142"/>'
        text = "• " + text
    if heading:
        properties += '<w:pBdr><w:bottom w:val="single" w:sz="6" w:space="2" w:color="404040"/></w:pBdr><w:keepNext/>'
    run = ('<w:rFonts w:ascii="Calibri" w:hAnsi="Calibri" w:cs="Calibri"/>' + ("<w:b/>" if bold else "")
           + f'<w:sz w:val="{size}"/>')
    safe = escape(re.sub("[\x00-\x08\x0b\x0c\x0e-\x1f]", "", text))
    return (f"<w:p><w:pPr>{properties}</w:pPr><w:r><w:rPr>{run}</w:rPr>"
            f'<w:t xml:space="preserve">{safe}</w:t></w:r></w:p>')


def docx(draft):
    """-> the bytes of a plain one-column Word document (A4), the layout screening systems read best."""
    body = [_paragraph(draft["name"], size=36, bold=True, after=40), _paragraph(" | ".join(draft["contact"]), after=160)]
    for title, entries in draft["sections"]:
        body.append(_paragraph(title, size=24, bold=True, after=100, heading=True))
        for entry in entries:
            period = f"  ({entry['period']})" if entry.get("period") else ""
            body.append(_paragraph(entry["line"] + period, bold="details" in entry, after=20))
            body += [_paragraph(d, after=20, bullet=True) for d in entry.get("details", entry.get("details_plain", []))]
        body.append(_paragraph("", size=8, after=40))
    namespace = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
    parts = {
        "[Content_Types].xml":
            '<?xml version="1.0" encoding="UTF-8"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            '<Default Extension="xml" ContentType="application/xml"/><Override PartName="/word/document.xml" '
            'ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/></Types>',
        "_rels/.rels":
            '<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" '
            'Target="word/document.xml"/></Relationships>',
        "word/document.xml":
            f'<?xml version="1.0" encoding="UTF-8"?><w:document xmlns:w="{namespace}"><w:body>{"".join(body)}'
            '<w:sectPr><w:pgSz w:w="11906" w:h="16838"/><w:pgMar w:top="1000" w:right="1000" w:bottom="1000" '
            'w:left="1000" w:header="0" w:footer="0" w:gutter="0"/></w:sectPr></w:body></w:document>',
    }
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, text in parts.items():
            archive.writestr(zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0)), text.encode("utf-8"))
    return buffer.getvalue()


def write(ws, vacancy_id, replace=False):
    """Save the draft to documents/<id>/ and check it like any other document. Never overwrites unless asked."""
    draft = build(ws, vacancy_id)
    folder = ws.documents / vacancy_id
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / "cv-draft.docx"
    if target.exists() and not replace:
        raise WorkspaceError(f"{ws.relative(target)} already exists (you may have edited it). Use --replace to overwrite.")
    target.write_bytes(docx(draft))
    return {"file": ws.relative(target), "preview": markdown(draft), "missing": draft["missing"],
            "excluded": draft["excluded"], "check": documents.check(ws, vacancy_id, ws.profile())}
