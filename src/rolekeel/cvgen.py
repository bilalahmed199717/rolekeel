"""A tailored CV and a cover letter skeleton built only from your fact registry.

No claim is written for you. Every line comes from facts.toml (or your contact details), so nothing can be claimed
that you did not record. Tailoring means: sections, skills, projects and lines that match the posting come first, and
jobs and education stay complete and newest first. Without a summary fact, a summary line is put together from your
latest job, your latest education and the skills of yours that the posting names. Headings are German when the posting
is written in German; your own words are never translated. What was chosen and why, and what the posting asks for that
your records do not show, is returned to you and never written into the documents.
"""
import re
from datetime import date

from . import documents, docxwriter, facts, skills
from .schema import WorkspaceError

SECTIONS = (("summary", "Profile"), ("skill", "Skills"), ("employment", "Experience"), ("project", "Projects"),
            ("education", "Education"), ("qualification", "Qualifications"), ("language", "Languages"),
            ("other", "Additional"))
HEADINGS = {"en": dict(SECTIONS),
            "de": {"summary": "Profil", "skill": "Kenntnisse", "employment": "Berufserfahrung", "project": "Projekte",
                   "education": "Ausbildung", "qualification": "Zertifikate und Qualifikationen",
                   "language": "Sprachen", "other": "Weiteres"}}
_PRESENT = {"en": "present", "de": "heute"}
_AT = {"en": " at ", "de": " bei "}
_SKILL_LABEL = {"en": "Skills", "de": "Kenntnisse"}
_PROOFING = {"en": "", "de": "de-DE"}
SUMMARY_SKILLS = 5
_DATED = ("employment", "education", "project")  # a bold heading with lines under it
_EARLY_CAREER = re.compile(r"\b(werkstudent\w*|working student|studentische\w*|intern|internship|praktik\w*|trainee|"
                           r"graduate|thesis|abschlussarbeit)\b", re.I)
_GERMAN = frozenset("""und der das mit für wir du ist bei ein eine einen zu von im den dem auf auch oder deine ihre
    dein sowie werden zur zum nicht sind""".split())
_ENGLISH = frozenset("the and with for you we are is of to our your or will be on".split())
TEMPLATES = tuple(docxwriter.TEMPLATES)  # the first is the default
PAPERS = tuple(docxwriter.PAPERS)
PROJECTS_SHOWN = 4  # more are kept when they are the ones that show a skill the posting names
LETTER_BLANK = "[Your own words: why this position and this employer]"
LETTER_BLANK_DE = "[Your own words (in German): why this position and this employer]"
# plain framing lines only; facts are inserted as you recorded them and never translated
_LETTER = {
    "en": {"subject": "Application: {title}", "hello": "Dear Hiring Team,",
           "apply": "I am applying for the position of {title} at {company}.", "blank": LETTER_BLANK,
           "skills": "Skills of mine that your posting names: ", "background": "From my background:",
           "bye": "Kind regards,"},
    "de": {"subject": "Bewerbung als {title}", "hello": "Sehr geehrte Damen und Herren,",
           "apply": "hiermit bewerbe ich mich als {title} bei {company}.", "blank": LETTER_BLANK_DE,
           "skills": "Von den genannten Kenntnissen bringe ich mit: ", "background": "Aus meinem Werdegang:",
           "bye": "Mit freundlichen Grüßen"},
}
_LETTER_PAPER_COUNTRIES = ("US", "CA", "MX", "PH")
_COMMON = frozenset("""about also been being from have into just more most other over such than that their them then
    there these they this those through under very were what when where which while will with within work working would
    your yours experience team role join looking skills knowledge strong good ability company position
    oder sowie eine einen einer unser unsere deine dein ihre sind werden nicht auch über einem erfahrung
    kenntnisse aufgaben profil bieten arbeiten""".split())
_MONTHS = ("January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
           "November", "December")


def _words(text):
    return {w for w in re.findall(r"[^\W\d_]{4,}", str(text).casefold())} - _COMMON


def _period(item, language="en"):
    start, end = str(item.get("start") or ""), str(item.get("end") or "")
    if not start:
        return end
    return f"{start} – {end or _PRESENT[language]}"


def language_of(text):
    """"de" when a text is written in German, else "en". Counts ordinary words only."""
    words = re.findall(r"[^\W\d_]+", str(text).casefold())
    german = sum(w in _GERMAN for w in words)
    return "de" if german >= 3 and german > sum(w in _ENGLISH for w in words) else "en"


def _newest(items):
    return sorted(items, key=lambda f: str(f.get("end") or "9999") + str(f.get("start") or ""), reverse=True)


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
        strong, self.preferred = skills.asked_in(self.vacancy, self.vocabulary)
        self.asked = strong | self.preferred
        self.language = language_of(self.vacancy["description"])
        self.early = bool(_EARLY_CAREER.search(f"{self.vacancy['title']} {self.vacancy.get('employment_type', '')}"))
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

        def add(name, kind, found, listed, preferred=False):
            status = "in_cv" if found else "profile_only" if listed else "no_evidence"
            worked = any(f["kind"] in ("employment", "project", "education", "qualification") for f in found)
            rows.append({"requirement": name, "kind": kind, "status": status, "facts": [f["name"] for f in found],
                         "preferred": preferred, "where": "work" if worked else "listed" if found else ""})

        held = {str(s).casefold() for s in self.profile.get("skills", [])}
        for skill in sorted(self.asked, key=str.casefold):
            found = [f for f in shown if skill in skills.mentioned(_text_of(f), self.vocabulary)]
            add(skill, "skill", found, any(n.casefold() in held for n in self.vocabulary[skill]),
                skill in self.preferred)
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


def _assembled(posting, language):
    """A summary line put together from recorded facts only, or None when there is no job or education to name."""
    parts = []
    for kind in ("education", "employment") if posting.early else ("employment", "education"):
        mine = _newest([f for f in posting.usable if _kind(f) == kind])
        if not mine:
            continue
        item = mine[0]
        join = _AT[language] if kind == "employment" else ", "
        period = _period(item, language)
        parts.append(item["name"] + (join + item["organisation"] if item.get("organisation") else "")
                     + (f" ({period})" if period else ""))
    if not parts:
        return None
    named = [f for f in posting.usable if f["kind"] == "skill" and posting.hits(_text_of(f))]
    named.sort(key=lambda f: -posting.score(_text_of(f)))
    if named:
        parts.append(f"{_SKILL_LABEL[language]}: " + ", ".join(f["name"] for f in named[:SUMMARY_SKILLS]))
    return " ".join(p.rstrip(".") + "." for p in parts)


def _kind(item):
    """A degree recorded as a qualification belongs under education."""
    return "education" if item["kind"] == "qualification" and facts.is_degree(item["name"]) else item["kind"]


def _order(posting, chosen):
    """-> (section kinds in the order shown, why). Profile and skills lead, languages close."""
    def named(kind):
        return {s for f in chosen.get(kind, []) for s in posting.hits(_text_of(f))}

    middle, why = ["employment", "project", "education", "qualification"], []
    if len(named("project")) > len(named("employment")):
        middle[:2] = ["project", "employment"]
        if chosen.get("project") and chosen.get("employment"):
            why.append("projects come before jobs: they show more of the skills the posting names")
    if posting.early and chosen.get("education"):
        middle.remove("education")
        middle.insert(0, "education")
        why.append("education comes first: the posting is for students or early careers")
    wanted = [q.casefold() for q in posting.vacancy.get("required_qualifications", [])]
    if any(q in _text_of(f).casefold() for q in wanted for f in chosen.get("qualification", [])):
        middle.remove("qualification")
        middle.insert(0, "qualification")
        why.append("qualifications come first: the posting requires one you hold")
    return ["summary", "skill", *middle, "language", "other"], why


def _notes(posting, chosen, rows, assembled, language):
    """What would make the next draft better. About your records only; nothing here goes into the document."""
    out = []
    if language == "de":
        out.append("Headings are in German; your own lines are used as you wrote them, so check their language.")
    if assembled:
        out.append("The summary line was put together from your facts. Record a 'summary' fact to use your own words.")
    if not posting.asked:
        out.append("No skill was recognised in this posting, so the order rests on shared words only.")
    for kind, what in (("employment", "jobs"), ("education", "education"), ("project", "projects")):
        if not chosen.get(kind):
            out.append(f"No {what} recorded in your facts, so the CV has no section for it. "
                       "Add only what you really have.")
    bare = [f["name"] for kind in ("employment", "project") for f in chosen.get(kind, []) if not f.get("details")]
    if bare:
        out.append("No lines under: " + ", ".join(bare) + ". Add what you did there, in your own words.")
    listed = [r["requirement"] for r in rows if r["kind"] == "skill" and r["where"] == "listed"]
    if listed:
        out.append("Only in your skills list, with no job, project or study line showing it: " + ", ".join(listed)
                   + ". If you used it somewhere, add that line there.")
    return out


def _coverage(rows):
    return {"asked": len(rows), **{k: sum(r["status"] == k for r in rows)
                                   for k in ("in_cv", "profile_only", "no_evidence")},
            "shown_in_work": [r["requirement"] for r in rows if r["where"] == "work"],
            "listed_only": [r["requirement"] for r in rows if r["where"] == "listed" and r["kind"] == "skill"]}


def build(ws, vacancy_id, language=None):
    """-> {"vacancy", "name", "contact": [...], "language": "en"|"de", "sections": [(title, [entry])],
    "kinds": [kind of each section], "order_why": [text], "missing": [skill], "excluded": [fact],
    "why": [{"section", "item", "why"}], "left_out": [the same shape],
    "requirements": [{"requirement", "kind", "status", "facts", "preferred", "where": "work"|"listed"|""}],
    "coverage": {"asked", "in_cv", "profile_only", "no_evidence", "shown_in_work", "listed_only"}, "notes": [text]}

    `language` ("en" or "de") sets the headings; by default it follows the posting."""
    posting = _Posting(ws, vacancy_id)
    language = str(language or posting.language).lower()
    if language not in HEADINGS:
        raise WorkspaceError(f"CV headings are available in: {', '.join(HEADINGS)}")
    titles = HEADINGS[language]
    why, left_out, chosen = [], [], {}

    def note(rows, kind, item, reason):
        rows.append({"section": titles[kind], "item": _heading(item), "why": reason})

    for kind, _ in SECTIONS:
        mine = [f for f in posting.usable if _kind(f) == kind]
        if kind in ("employment", "education"):
            mine = _newest(mine)
        elif kind != "language":
            mine.sort(key=lambda f: -posting.score(_text_of(f)))  # stable: your order decides between equals
        if kind == "summary":
            for item in mine[1:]:
                note(left_out, kind, item, "another of your summaries fits this posting at least as well")
            mine = mine[:1]
        elif kind == "project":
            kept = [f for n, f in enumerate(mine) if n < PROJECTS_SHOWN or posting.hits(_text_of(f))]
            for item in mine:
                if item not in kept:
                    note(left_out, kind, item, "matches the posting less than the projects shown")
            mine = kept
        if mine:
            chosen[kind] = mine

    assembled = None if chosen.get("summary") else _assembled(posting, language)
    order, order_why = _order(posting, chosen)
    sections, kinds, shown = [], [], []
    for kind in order:
        mine = chosen.get(kind, [])
        if kind == "summary" and assembled:
            sections.append((titles[kind], [{"line": assembled}]))
            kinds.append(kind)
            why.append({"section": titles[kind], "item": assembled, "why": "put together from your recorded facts"})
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
            note(why, kind, item, reason or "recorded by you; nothing in it matches the posting")
        kinds.append(kind)
        if kind == "skill":
            sections.append((titles[kind], [{"line": ", ".join(f["name"] for f in mine)}]))
            continue
        entries = []
        for item in mine:
            details = sorted(item.get("details", []), key=lambda d: -posting.score(d))
            entry = {"line": _heading(item), "period": _period(item, language)}
            entry["details" if kind in _DATED else "details_plain"] = details
            entries.append(entry)
        sections.append((titles[kind], entries))
    held = skills.held(ws, posting.profile, posting.vocabulary)
    requirements = posting.requirements(shown)
    return {"vacancy": posting.vacancy, "name": str(posting.profile.get("name") or ""), "contact": posting.contact(),
            "language": language, "sections": sections, "kinds": kinds, "order_why": order_why,
            "missing": sorted(posting.asked - held, key=str.casefold),
            "excluded": [f["name"] for f in posting.items if f["status"] not in facts.CLAIMABLE],
            "why": why, "left_out": left_out, "requirements": requirements, "coverage": _coverage(requirements),
            "notes": _notes(posting, chosen, requirements, assembled, language)}


def markdown(draft):
    lines = [f"# {draft['name']}", " | ".join(draft["contact"]), ""]
    for title, entries in draft["sections"]:
        lines += [f"## {title}", ""]
        for entry in entries:
            period = f" ({entry['period']})" if entry.get("period") else ""
            lines.append(f"**{entry['line']}**{period}" if "details" in entry else entry["line"] + period)
            lines += [f"- {d}" for d in entry.get("details", entry.get("details_plain", []))]
            lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def report(draft):
    """The tailoring explanation as lines of text. For you only: it is never saved with your documents."""
    cover = draft["coverage"]
    lines = [f"Coverage: {cover['in_cv']} of {cover['asked']} recognised requirement(s) are in this CV, "
             f"{len(cover['shown_in_work'])} of them in a job, project or study entry.", "Chosen and why:"]
    lines += [f"  {row['section']}: {row['item']} - {row['why']}" for row in draft["why"]]
    lines += [f"  left out of {row['section']}: {row['item']} - {row['why']}" for row in draft["left_out"]]
    lines += [f"  order: {reason}" for reason in draft["order_why"]]
    gaps = [r for r in draft["requirements"] if r["status"] != "in_cv"]
    lines.append("Asked for and not shown in this CV:")
    for row in gaps:
        reason = "listed in your profile, but no fact shows it" if row["status"] == "profile_only" else "no evidence"
        nice = " (nice to have)" if row["preferred"] else ""
        lines.append(f"  {row['requirement']}{nice} - {reason}")
    if not gaps:
        lines.append("  nothing that could be recognised")
    if draft["notes"]:
        lines.append("To improve the next draft:")
        lines += [f"  {text}" for text in draft["notes"]]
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
    return docxwriter.document(blocks, template, paper, title=f"{draft['name']} - CV",
                               language=_PROOFING[draft["language"]])


def letter(ws, vacancy_id, today=None, language=None):
    """-> {"blocks": [...], "used": [{"section", "item", "why"}], "requirements": [...]}

    A skeleton: the facts that match the posting, plain framing lines, and one marked blank for what only you can say.
    The document check stops approval while the blank is there."""
    posting = _Posting(ws, vacancy_id)
    today = today or date.today()
    name, vacancy = str(posting.profile.get("name") or ""), posting.vacancy
    if language not in _LETTER:
        language = language_of(vacancy.get("description", ""))
    words = _LETTER[language]
    written = f"{today.day:02d}.{today.month:02d}.{today.year}" if language == "de" \
        else f"{today.day} {_MONTHS[today.month - 1]} {today.year}"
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
              ("body", written),
              ("body", vacancy["company"]),
              ("subject", words["subject"].format(title=vacancy["title"])),
              ("body", words["hello"]),
              ("body", words["apply"].format(title=vacancy["title"], company=vacancy["company"])),
              ("body", words["blank"])]
    if skill_facts:
        blocks.append(("body", words["skills"]
                       + ", ".join(f["name"] for f in skill_facts) + "."))
    if background:
        blocks.append(("body", words["background"]))
        for item in background:
            use(item, "Background", posting.why(item))
            period = f" ({_period(item)})" if _period(item) else ""
            best = sorted(item.get("details", []), key=lambda d: -posting.score(d))[:1]
            blocks.append(("bullet", _heading(item) + period + "".join(f": {d}" for d in best)))
    blocks += [("body", words["bye"]), ("body", name)]
    return {"blocks": blocks, "used": used, "requirements": posting.requirements(posting.usable),
            "language": language, "blank": words["blank"]}


def _save(ws, vacancy_id, filename, data, replace):
    folder = ws.documents / ws.check_id(vacancy_id)
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / filename
    if target.exists() and not replace:
        raise WorkspaceError(f"{ws.relative(target)} already exists (you may have edited it). Use --replace to overwrite.")
    target.write_bytes(data)
    return ws.relative(target)


def write(ws, vacancy_id, replace=False, template=None, paper=None, language=None):
    """Save the CV draft to documents/<id>/ and check it like any other document. Never overwrites unless asked."""
    draft = build(ws, vacancy_id, language=language)
    template, paper = _choose(template, paper, ws.profile())
    saved = _save(ws, vacancy_id, "cv-draft.docx", docx(draft, template, paper), replace)
    return {"file": saved, "preview": markdown(draft), "template": template, "paper": paper,
            **{k: draft[k] for k in ("language", "order_why", "missing", "excluded", "why", "left_out",
                                     "requirements", "coverage", "notes")},
            "report": report(draft), "check": documents.check(ws, vacancy_id, ws.profile())}


def write_letter(ws, vacancy_id, replace=False, template=None, paper=None, today=None, language=None):
    """Save the cover letter skeleton to documents/<id>/. Never overwrites unless asked."""
    draft = letter(ws, vacancy_id, today=today, language=language)
    template, paper = _choose(template, paper, ws.profile())
    blocks = draft["blocks"]
    data = docxwriter.document(blocks, template, paper, title=f"{blocks[0][1]} - Cover letter")
    saved = _save(ws, vacancy_id, "cover-letter-draft.docx", data, replace)
    return {"file": saved, "preview": "\n\n".join(("- " if b[0] == "bullet" else "") + b[1] for b in blocks) + "\n",
            "template": template, "paper": paper, "used": draft["used"], "requirements": draft["requirements"],
            "language": draft["language"], "to_complete": [draft["blank"]],
            "check": documents.check(ws, vacancy_id, ws.profile())}
