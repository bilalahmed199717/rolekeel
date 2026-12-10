"""A tailored CV and a cover letter skeleton built only from your fact registry.

No claim is written for you. Every line comes from facts.toml (or your contact details), so nothing can be claimed
that you did not record. Tailoring means: skills the posting names come first, and projects and lines that match the
posting come before others. Every job and education entry stays. What was chosen and why, and what the posting asks
for that your records do not show, is returned to you and never written into the documents.
"""
import re
from datetime import date

from . import documents, docxwriter, facts, skills
from .schema import WorkspaceError

SECTIONS = (("summary", "Profile"), ("skill", "Skills"), ("employment", "Experience"), ("project", "Projects"),
            ("education", "Education"), ("qualification", "Qualifications"), ("language", "Languages"),
            ("other", "Additional"))
TEMPLATES = tuple(docxwriter.TEMPLATES)  # the first is the default
PAPERS = tuple(docxwriter.PAPERS)
PROJECTS_SHOWN = 4  # more are kept when they are the ones that show a skill the posting names
LETTER_BLANK = "[Your own words: why this position and this employer]"
_LETTER_PAPER_COUNTRIES = ("US", "CA", "MX", "PH")
_COMMON = frozenset("""about also been being from have into just more most other over such than that their them then
    there these they this those through under very were what when where which while will with within work working would
    your yours experience team role join looking skills knowledge strong good ability company position""".split())
_MONTHS = ("January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
           "November", "December")


def _words(text):
    return {w for w in re.findall(r"[^\W\d_]{4,}", str(text).casefold())} - _COMMON


def _period(item):
    start, end = str(item.get("start") or ""), str(item.get("end") or "")
    if not start:
        return end
    return f"{start} – {end or 'present'}"


def _heading(item):
    return ", ".join(x for x in (item["name"], item.get("organisation", "")) if x)


def _text_of(item):
    return " ".join([item["name"], *item.get("also", []), *item.get("details", []), item.get("organisation", "")])


class _Posting:
    """What one vacancy asks for, compared with your claimable facts."""

    def __init__(self, ws, vacancy_id):
        self.vacancy, self.profile = ws.vacancy(vacancy_id), ws.profile()
        self.items = facts.load(ws)
        self.usable = [f for f in self.items if f["status"] in facts.CLAIMABLE]
        if not self.usable:
            raise WorkspaceError("A CV is built from facts.toml, which has no verified or confirmed facts yet. "
                                 "See docs/CONFIGURATION.md, or run: rolekeel facts --start")
        required = self.vacancy.get("required_skills", [])
        self.vocabulary = skills.add_names(skills.vocabulary(ws, self.profile), required)
        text = "\n".join([self.vacancy["title"], self.vacancy["description"], *(f"{s}." for s in required)])
        self.asked = set(skills.mentioned(text, self.vocabulary))
        self.words = _words(text)

    def hits(self, text):
        """The asked skills a text names."""
        return sorted(set(skills.mentioned(text, self.vocabulary)) & self.asked, key=str.casefold)

    def score(self, text):
        return len(self.hits(text)) * 10 + len(_words(text) & self.words)

    def why(self, item):
        named = self.hits(_text_of(item))
        if named:
            return "shows " + ", ".join(named) + ", which the posting names"
        shared = sorted(_words(_text_of(item)) & self.words)[:4]
        if shared:
            return "shares words with the posting: " + ", ".join(shared)
        return ""

    def requirements(self, shown):
        """-> [{"requirement", "kind", "status", "facts"}] with status "in_cv", "profile_only" or "no_evidence"."""
        rows = []

        def add(name, kind, found, listed):
            status = "in_cv" if found else "profile_only" if listed else "no_evidence"
            rows.append({"requirement": name, "kind": kind, "status": status, "facts": [f["name"] for f in found]})

        held = {str(s).casefold() for s in self.profile.get("skills", [])}
        for skill in sorted(self.asked, key=str.casefold):
            found = [f for f in shown if skill in skills.mentioned(_text_of(f), self.vocabulary)]
            add(skill, "skill", found, any(n.casefold() in held for n in self.vocabulary[skill]))
        listed = {str(q).casefold() for q in self.profile.get("qualifications", [])}
        for wanted in self.vacancy.get("required_qualifications", []):
            found = [f for f in shown if f["kind"] in ("qualification", "education")
                     and wanted.casefold() in _text_of(f).casefold()]
            add(wanted, "qualification", found, wanted.casefold() in listed)
        mine = {str(k).casefold(): str(v) for k, v in self.profile.get("languages", {}).items()}
        for language, level in self.vacancy.get("required_languages", {}).items():
            found = [f for f in shown if f["kind"] == "language"
                     and re.search(rf"(?<!\w){re.escape(language)}(?!\w)", _text_of(f), re.I)]
            add(f"{language.title()} ({level.upper()})", "language", found,
                mine.get(language.casefold(), "none") != "none")
        return rows

    def contact(self):
        contact, home = self.profile.get("contact", {}), self.profile.get("location", {})
        place = ", ".join(x for x in (home.get("city", ""), home.get("country", "")) if x)
        return [x for x in (contact.get("email", ""), contact.get("phone", ""), place) if x]


def build(ws, vacancy_id):
    """-> {"vacancy", "name", "contact": [...], "sections": [(title, [entry])], "missing": [skill], "excluded": [fact],
    "why": [{"section", "item", "why"}], "left_out": [the same shape],
    "requirements": [{"requirement", "kind", "status", "facts"}]}"""
    posting = _Posting(ws, vacancy_id)
    sections, why, left_out, shown = [], [], [], []

    def note(rows, title, item, reason):
        rows.append({"section": title, "item": _heading(item), "why": reason})

    for kind, title in SECTIONS:
        mine = [f for f in posting.usable if f["kind"] == kind]
        if kind in ("skill", "project"):
            mine.sort(key=lambda f: -posting.score(_text_of(f)))  # stable: your order decides between equals
        elif kind in ("employment", "education"):
            mine.sort(key=lambda f: str(f.get("end") or "9999") + str(f.get("start") or ""), reverse=True)
        if kind == "project":
            kept = [f for n, f in enumerate(mine) if n < PROJECTS_SHOWN or posting.hits(_text_of(f))]
            for item in mine:
                if item not in kept:
                    note(left_out, title, item, "matches the posting less than the projects shown")
            mine = kept
        if not mine:
            continue
        shown += mine
        for item in mine:
            reason = posting.why(item)
            if kind == "skill":
                reason = "named in the posting, so listed first" if posting.hits(_text_of(item)) else \
                    "yours; not named in the posting"
            elif kind in ("employment", "education"):
                reason = "all are listed, newest first" + (f"; {reason}" if reason else "")
            note(why, title, item, reason or "recorded by you; nothing in it matches the posting")
        if kind == "skill":
            sections.append((title, [{"line": ", ".join(f["name"] for f in mine)}]))
            continue
        entries = []
        for item in mine:
            details = sorted(item.get("details", []), key=lambda d: -posting.score(d))
            entry = {"line": _heading(item), "period": _period(item)}
            if kind in ("employment", "education", "project"):  # these have a bold heading with lines under it
                entry["details"] = details
            else:
                entry["details_plain"] = details
            entries.append(entry)
        sections.append((title, entries))
    held = skills.held(ws, posting.profile, posting.vocabulary)
    return {"vacancy": posting.vacancy, "name": str(posting.profile.get("name") or ""), "contact": posting.contact(),
            "sections": sections, "missing": sorted(posting.asked - held, key=str.casefold),
            "excluded": [f["name"] for f in posting.items if f["status"] not in facts.CLAIMABLE],
            "why": why, "left_out": left_out, "requirements": posting.requirements(shown)}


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


def report(draft):
    """The tailoring explanation as lines of text. For you only: it is never saved with your documents."""
    lines = ["Chosen and why:"]
    lines += [f"  {row['section']}: {row['item']} - {row['why']}" for row in draft["why"]]
    lines += [f"  left out of {row['section']}: {row['item']} - {row['why']}" for row in draft["left_out"]]
    gaps = [r for r in draft["requirements"] if r["status"] != "in_cv"]
    lines.append("Asked for and not shown in this CV:")
    for row in gaps:
        reason = "listed in your profile, but no fact shows it" if row["status"] == "profile_only" else "no evidence"
        lines.append(f"  {row['requirement']} - {reason}")
    if not gaps:
        lines.append("  nothing that could be recognised")
    return lines


def paper_for(profile):
    """Letter where it is the usual size, otherwise A4."""
    country = str(profile.get("location", {}).get("country", "")).upper()
    return "letter" if country in _LETTER_PAPER_COUNTRIES else "a4"


def _choose(template, paper, profile):
    template, paper = str(template or TEMPLATES[0]).lower(), str(paper or paper_for(profile)).lower()
    if template not in TEMPLATES:
        raise WorkspaceError(f"Template must be one of: {', '.join(TEMPLATES)}")
    if paper not in PAPERS:
        raise WorkspaceError(f"Paper size must be one of: {', '.join(PAPERS)}")
    return template, paper


def docx(draft, template="classic", paper="a4"):
    """-> the bytes of the CV as a one-column Word document."""
    blocks = [("name", draft["name"]), ("contact", " | ".join(draft["contact"]))]
    for title, entries in draft["sections"]:
        blocks.append(("heading", title))
        for entry in entries:
            if "details" in entry:
                blocks.append(("entry", entry["line"], entry.get("period", "")))
            else:
                period = f"  ({entry['period']})" if entry.get("period") else ""
                blocks.append(("text", entry["line"] + period))
            blocks += [("bullet", d) for d in entry.get("details", entry.get("details_plain", []))]
    return docxwriter.document(blocks, template, paper, title=f"{draft['name']} - CV")


def letter(ws, vacancy_id, today=None):
    """-> {"blocks": [...], "used": [{"section", "item", "why"}], "requirements": [...]}

    A skeleton: the facts that match the posting, plain framing lines, and one marked blank for what only you can say.
    The document check stops approval while the blank is there."""
    posting = _Posting(ws, vacancy_id)
    today = today or date.today()
    name, vacancy = str(posting.profile.get("name") or ""), posting.vacancy
    used = []

    def use(item, section, reason):
        used.append({"section": section, "item": _heading(item), "why": reason})

    skill_facts = [f for f in posting.usable if f["kind"] == "skill" and posting.hits(_text_of(f))]
    for item in skill_facts:
        use(item, "Skills", "named in the posting")
    background = [f for f in posting.usable if f["kind"] in ("employment", "project", "education", "qualification")
                  and posting.why(f)]
    background = sorted(background, key=lambda f: -posting.score(_text_of(f)))[:3]
    blocks = [("name", name), ("contact", " | ".join(posting.contact())),
              ("body", f"{today.day} {_MONTHS[today.month - 1]} {today.year}"),
              ("body", vacancy["company"]),
              ("subject", f"Application: {vacancy['title']}"),
              ("body", "Dear Hiring Team,"),
              ("body", f"I am applying for the position of {vacancy['title']} at {vacancy['company']}."),
              ("body", LETTER_BLANK)]
    if skill_facts:
        blocks.append(("body", "Skills of mine that your posting names: "
                       + ", ".join(f["name"] for f in skill_facts) + "."))
    if background:
        blocks.append(("body", "From my background:"))
        for item in background:
            use(item, "Background", posting.why(item))
            period = f" ({_period(item)})" if _period(item) else ""
            best = sorted(item.get("details", []), key=lambda d: -posting.score(d))[:1]
            blocks.append(("bullet", _heading(item) + period + "".join(f": {d}" for d in best)))
    blocks += [("body", "Kind regards,"), ("body", name)]
    return {"blocks": blocks, "used": used, "requirements": posting.requirements(posting.usable)}


def _save(ws, vacancy_id, filename, data, replace):
    folder = ws.documents / ws.check_id(vacancy_id)
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / filename
    if target.exists() and not replace:
        raise WorkspaceError(f"{ws.relative(target)} already exists (you may have edited it). Use --replace to overwrite.")
    target.write_bytes(data)
    return ws.relative(target)


def write(ws, vacancy_id, replace=False, template=None, paper=None):
    """Save the CV draft to documents/<id>/ and check it like any other document. Never overwrites unless asked."""
    draft = build(ws, vacancy_id)
    template, paper = _choose(template, paper, ws.profile())
    saved = _save(ws, vacancy_id, "cv-draft.docx", docx(draft, template, paper), replace)
    return {"file": saved, "preview": markdown(draft), "template": template, "paper": paper,
            **{k: draft[k] for k in ("missing", "excluded", "why", "left_out", "requirements")},
            "report": report(draft), "check": documents.check(ws, vacancy_id, ws.profile())}


def write_letter(ws, vacancy_id, replace=False, template=None, paper=None, today=None):
    """Save the cover letter skeleton to documents/<id>/. Never overwrites unless asked."""
    draft = letter(ws, vacancy_id, today=today)
    template, paper = _choose(template, paper, ws.profile())
    blocks = draft["blocks"]
    data = docxwriter.document(blocks, template, paper, title=f"{blocks[0][1]} - Cover letter")
    saved = _save(ws, vacancy_id, "cover-letter-draft.docx", data, replace)
    return {"file": saved, "preview": "\n\n".join(("- " if b[0] == "bullet" else "") + b[1] for b in blocks) + "\n",
            "template": template, "paper": paper, "used": draft["used"], "requirements": draft["requirements"],
            "to_complete": [LETTER_BLANK], "check": documents.check(ws, vacancy_id, ws.profile())}
