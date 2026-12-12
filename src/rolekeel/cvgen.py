"""A tailored CV and a cover letter built only from your fact registry.

No claim is written for you. Every line comes from facts.toml (or your contact details), so nothing can be claimed
that you did not record. Tailoring means: sections, skills, projects and lines that match the posting come first, and
jobs and education stay complete and newest first.
Headings are German when the posting is written in German. Your own words are never translated: record a second wording
(name_de, details_de, ...) for the other language. What was chosen and why, and what the posting asks for that
your records do not show, is returned to you and never written into the documents.

Each requirement screening read in the posting is also set against your facts: which entry and which of your lines
back it, which are only possibly related, and which nothing backs. That is evidence from facts.toml, not the
profile-based verdict of screening, and only a person can say whether related experience counts.
"""
import re
from datetime import date

from . import conventions, discovery, documents, docxwriter, facts, letters, places, screening, skills, wording
from .rules import stated
from .schema import WorkspaceError

SECTIONS = (("personal", "Personal details"), ("summary", "Profile"), ("registration", "Registration and licences"),
            ("skill", "Skills"), ("employment", "Experience"), ("project", "Projects"), ("education", "Education"),
            ("qualification", "Qualifications"), ("language", "Languages"), ("other", "Additional"))
HEADINGS = {
    "en": dict(SECTIONS),
    "de": {"personal": "Persönliche Daten", "summary": "Profil", "registration": "Zulassungen und Lizenzen",
           "skill": "Kenntnisse", "employment": "Berufserfahrung", "project": "Projekte", "education": "Ausbildung",
           "qualification": "Zertifikate und Qualifikationen", "language": "Sprachen", "other": "Weiteres"},
    "fr": {"personal": "Informations personnelles", "summary": "Profil", "registration": "Inscriptions et autorisations d'exercer",
           "skill": "Compétences", "employment": "Expérience professionnelle", "project": "Projets",
           "education": "Formation", "qualification": "Certifications et qualifications", "language": "Langues",
           "other": "Autres informations"},
    "es": {"personal": "Datos personales", "summary": "Perfil", "registration": "Registros y licencias",
           "skill": "Competencias", "employment": "Experiencia profesional", "project": "Proyectos",
           "education": "Formación", "qualification": "Certificaciones y cualificaciones", "language": "Idiomas",
           "other": "Otros datos"},
    "pt": {"personal": "Dados pessoais", "summary": "Perfil", "registration": "Registos e licenças",
           "skill": "Competências", "employment": "Experiência profissional", "project": "Projetos",
           "education": "Formação", "qualification": "Certificações e qualificações", "language": "Idiomas",
           "other": "Outras informações"},
    "it": {"personal": "Dati personali", "summary": "Profilo", "registration": "Iscrizioni e abilitazioni",
           "skill": "Competenze", "employment": "Esperienza professionale", "project": "Progetti",
           "education": "Istruzione e formazione", "qualification": "Certificazioni e qualifiche", "language": "Lingue",
           "other": "Altre informazioni"},
    "nl": {"personal": "Persoonlijke gegevens", "summary": "Profiel", "registration": "Registraties en bevoegdheden",
           "skill": "Vaardigheden", "employment": "Werkervaring", "project": "Projecten", "education": "Opleiding",
           "qualification": "Certificaten en kwalificaties", "language": "Talen", "other": "Overig"}}
_PRESENT = {"en": "present", "de": "heute", "fr": "à ce jour", "es": "actualidad", "pt": "atualidade", "it": "oggi",
            "nl": "heden"}
_SHORT_MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
_ONGOING = ("present", "current", "ongoing", "today", "heute", "laufend", "à ce jour", "actuellement", "aujourd'hui",
           "en cours", "actualidad", "actualmente", "atualidade", "atualmente", "em curso", "oggi", "in corso", "attuale",
           "heden", "nu", "lopend")
# "(m/w/d)" belongs to the advert, not to a letter's subject line
_GENDER = re.compile(r"\s*\((?:(?:[mwfdx]|div)\s*[/|]\s*){1,3}(?:[mwfdx]|div|\*)\)|\s*\((?:all genders|gn)\)", re.I)
_TONGUES = (r"english|englisch|anglais|inglés|inglês|inglese|engels", r"german|deutsch|allemand|alemán|alemão|tedesco|duits",
            r"french|französisch|français|francés|francês|francese|frans", r"spanish|spanisch|espagnol|español|espanhol|spagnolo|spaans",
            r"dutch|niederländisch|néerlandais|neerlandés|neerlandês|olandese|nederlands",
            r"italian|italienisch|italien|italiano|italiaans", r"portuguese|portugiesisch|portugais|portugués|português|portoghese|portugees")
_REQUIREMENT_WORDS = frozenset("""years year experience required requirement requires least minimum must have degree
    related field certification certificate licence license full jahre erfahrung mindestens abgeschlossen
    vergleichbar""".split())
_RANKS = ("a1", "a2", "b1", "b2", "c1", "c2", "native")
# for postings too terse to count words in: "SQL Kenntnisse erforderlich."
_GERMAN_MARKS = re.compile(r"kenntnisse|erforderlich|erfahrung|aufgaben|teilzeit|vollzeit|\bwir\b|[äöüß]", re.I)
_LEVEL = re.compile(r"\b(a1|a2|b1|b2|c1|c2|native|muttersprache|mother tongue)\b", re.I)
_SUPPORT = {"shown": "backed by", "related": "possibly related, you judge", "none": "nothing recorded backs this",
            "short": "recorded, but it does not cover what is asked",
            "outside": "not something a CV entry settles"}
_DATED = ("employment", "education", "project")  # a bold heading with lines under it
_EARLY_CAREER = re.compile(r"\b(werkstudent\w*|working student|studentische\w*|intern|internship|praktik\w*|trainee|"
                           r"graduate|thesis|abschlussarbeit)\b", re.I)
_GERMAN = frozenset("""und der das mit für wir du ist bei ein eine einen zu von im den dem auf auch oder deine ihre
    dein sowie werden zur zum nicht sind""".split())
_ENGLISH = frozenset("the and with for you we are is of to our your or will be on".split())
TEMPLATES = tuple(docxwriter.TEMPLATES)  # the first is the default
PAPERS = tuple(docxwriter.PAPERS)
PROJECTS_SHOWN = 4  # more are kept when they are the ones that show a skill the posting names
LETTER_BLANK, LETTER_BLANK_DE = letters.BLANK, letters.BLANK_DE
_LETTER_PAPER_COUNTRIES = ("US", "CA", "MX", "PH")
_COMMON = frozenset("""about also been being from have into just more most other over such than that their them then
    there these they this those through under very were what when where which while will with within work working would
    your yours experience team role join looking skills knowledge strong good ability company position
    oder sowie eine einen einer unser unsere deine dein ihre sind werden nicht auch über einem erfahrung
    kenntnisse aufgaben profil bieten arbeiten""".split())

def _words(text):
    return {w for w in re.findall(r"[^\W\d_]{4,}", str(text).casefold())} - _COMMON


def _when(value, language):
    """"2021-09" as "Sep 2021" in English and "septembre 2021" or "September 2021" in the document's own language
    (never "09/2021"); anything else as you wrote it."""
    found = re.fullmatch(r"(\d{4})-(0[1-9]|1[0-2])(?:-\d\d)?", value)
    if not found:
        return value
    year, month = found.groups()
    if language == "en":
        return f"{_SHORT_MONTHS[int(month) - 1]} {year}"
    return letters.month_year(value, language, document=True)


def _period(item, language="en"):
    """An entry with a start and no end is still going on: that is what the CV form says an empty "To" means."""
    start, end = str(item.get("start") or "").strip(), str(item.get("end") or "").strip()
    end = _PRESENT[language] if end.casefold() in _ONGOING or start and not end else _when(end, language)
    start = _when(start, language)
    return end if not start or start == end else f"{start} \u2013 {end}"


def language_of(text):
    """The language of a posting among those a document can be written in; "en" when it does not say.
    Counts ordinary words only."""
    found = _german_or_english(text)
    if found == "en":
        other = wording.dominant(text)
        return other if other in HEADINGS else "en"
    return found


def _german_or_english(text):
    words = re.findall(r"[^\W\d_]+", str(text).casefold())
    german = sum(w in _GERMAN for w in words)
    english = sum(w in _ENGLISH for w in words)
    if not english and len(set(m.casefold() for m in _GERMAN_MARKS.findall(str(text)))) >= 2:
        return "de"
    return "de" if german >= 3 and german > english else "en"


_MONTH_NAMES = ("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec")
_GERMAN_MONTHS = {"mär": 3, "mai": 5, "okt": 10, "dez": 12}


def _moment(value):
    """(year, month) of a date as people write it: "2021-09", "09/2021", "1.9.2021", "Sep 2021", "2021"; (0, 0) unread."""
    text = str(value or "").casefold()
    year = re.search(r"(?<!\d)(?:19|20)\d\d(?!\d)", text)
    if not year:
        return 0, 0
    month = re.match(r"\s*[-./]\s*(1[0-2]|0?[1-9])(?!\d)", text[year.end():]) \
        or re.search(r"(?<!\d)(1[0-2]|0?[1-9])\s*[-./]\s*$", text[:year.start()])
    if month:
        return int(year.group()), int(month.group(1))
    for word in re.findall(r"[a-zä]{3,}", text):
        number = _GERMAN_MONTHS.get(word[:3]) or (_MONTH_NAMES.index(word[:3]) + 1 if word[:3] in _MONTH_NAMES else 0)
        if number:
            return int(year.group()), number
    return int(year.group()), 0


# among entries without a date, the higher degree is taken as the later one
_DEGREE_ORDER = (r"ph\.?\s?d|doctor|promotion", r"\bmaster|\bm\.?sc\b|\bmba\b|\bdiplom\b", r"\bbachelor|\bb\.?sc\b|\bb\.a\.",
                 r"ausbildung|apprentice|vocational", r"abitur|a[- ]levels?\b|school|schul")


def _recency(item):
    start, end = str(item.get("start") or "").strip(), str(item.get("end") or "").strip()
    if end.casefold() in _ONGOING or start and not end:
        return (9999, 12), _moment(start), 0
    last = _moment(end) if end else _moment(item.get("name"))
    rank = 0
    if not (start or end) and _kind(item) == "education":
        rank = next((len(_DEGREE_ORDER) - n for n, words in enumerate(_DEGREE_ORDER)
                     if re.search(words, item["name"], re.I)), 0)
    return last, _moment(start), rank


def _newest(items):
    return sorted(items, key=_recency, reverse=True)


def _sentence_end(line):
    """Every line under a heading ends the same way: with a full stop unless it already ends in a mark."""
    line = str(line).strip()
    return line + "." if line and (line[-1].isalnum() or line[-1] in ")\"'") else line


def _heading(item):
    return ", ".join(x for x in (item["name"], item.get("organisation", "")) if x)


def _text_of(item):
    # your wording in either language counts; never the organisation: an employer's name shows no skill
    return " . ".join(skills.statements({**item, "details": [
        d for key in ("details", *facts.LINE_WORDINGS) for d in item.get(key, [])],
        "also": [*item.get("also", []), *(item[k] for k in facts.WORDINGS if k.startswith("name_") and item.get(k))]}))


class _Posting:
    """What one vacancy asks for, compared with your claimable facts."""

    def __init__(self, ws, vacancy_id):
        self.vacancy, self.profile = ws.vacancy(vacancy_id), ws.profile()
        # facts.toml files written earlier say "English (NATIVE)"
        self.items = [{**f, "name": f["name"].replace("(NATIVE)", "(native)")} for f in facts.load(ws)]
        self.usable = [f for f in self.items if f["status"] in facts.CLAIMABLE]
        if not self.usable:
            raise WorkspaceError("A CV is built from facts.toml, which has no verified or confirmed facts yet. "
                                 "See docs/CONFIGURATION.md, or run: rolekeel facts --start")
        required = self.vacancy.get("required_skills", [])
        self.vocabulary = skills.add_names(skills.vocabulary(ws, self.profile), required)
        for fact in (f for f in self.items if f["kind"] == "skill"):  # your other-language name of a skill
            key = next((k for k, names in self.vocabulary.items() if fact["name"] in names), None)
            if key:
                self.vocabulary[key] += [fact[k] for k in facts.WORDINGS if k.startswith("name_")
                                         if fact.get(k) and fact[k] not in self.vocabulary[key]]
        self.base = wording.written_in(self.usable)
        text = "\n".join([self.vacancy["title"], self.vacancy["description"], *(f"{s}." for s in required)])
        self.read = screening.assess(self.vacancy, self.profile)["requirements"]
        strong, self.preferred, self.required = skills.demand(self.vacancy, self.read, self.vocabulary)
        self.asked = strong | self.preferred
        self.language = language_of(self.vacancy["description"])
        self.early = bool(_EARLY_CAREER.search(f"{self.vacancy['title']} {self.vacancy.get('employment_type', '')}"))
        self.words = _words(text)

    def hits(self, text):
        """The asked skills a text names."""
        return sorted(set(skills.mentioned(text, self.vocabulary)) & self.asked, key=str.casefold)

    def score(self, text):
        found = self.hits(text)  # what is required weighs more than what is merely named
        return len(found) * 10 + len(set(found) & self.required) * 10 + len(_words(text) & self.words)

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

        def add(name, kind, found, listed, preferred=False, level="", spellings=()):
            status = "in_cv" if found else "profile_only" if listed else "no_evidence"
            worked = [f for f in found if f["kind"] in ("employment", "project", "education", "qualification")]
            rows.append({"requirement": name, "kind": kind, "status": status, "facts": [f["name"] for f in found],
                         "preferred": preferred, "where": "work" if worked else "listed" if found else "",
                         "level": level or ("nice to have" if preferred else "required"),
                         "evidence": [_line(f, spellings or (name,)) for f in worked]})

        held = {str(s).casefold() for s in self.profile.get("skills", [])}
        for skill in sorted(self.asked, key=str.casefold):
            found = [f for f in shown if skill in skills.mentioned(_text_of(f), self.vocabulary)]
            level = "required" if skill in self.required else "nice to have" if skill in self.preferred else "named"
            add(skill, "skill", found, any(n.casefold() in held for n in self.vocabulary[skill]),
                skill in self.preferred, level, tuple(self.vocabulary[skill]))
        listed = {str(q).casefold() for q in self.profile.get("qualifications", [])}
        for wanted in self.vacancy.get("required_qualifications", []):
            found = [f for f in shown if f["kind"] in ("qualification", "education")
                     and wanted.casefold() in _text_of(f).casefold()]
            add(wanted, "qualification", found, wanted.casefold() in listed)
        mine = {str(k).casefold(): str(v) for k, v in self.profile.get("languages", {}).items()}
        for language, level in self.vacancy.get("required_languages", {}).items():
            found = [f for f in shown if f["kind"] == "language"
                     and re.search(rf"(?<!\w){re.escape(language)}(?!\w)", _text_of(f), re.I)]
            add(f"{language.title()} ({facts.level_label(level)})", "language", found,
                mine.get(language.casefold(), "none") != "none")
        return rows

    def conditions(self, shown, today=None):
        """What else the posting asks (studies, years, licences, ...), each against your facts.

        -> [{"requirement", "kind", "mandatory", "support", "facts", "evidence", "note"}]; "support" is "shown" (an
        entry in the CV states it), "related" (entries that may count; you judge), "none", or "outside" (no CV entry
        can settle it). "note" is screening's reading against your profile, which is a different source."""
        today = (today or date.today()).isoformat()
        proven = self._proven()
        grouped = {}
        years = {str(i.get("quote")) for i in self.read if i.get("type") == "experience_years"}
        for item in self.read:
            kind, quote = str(item.get("type") or ""), str(item.get("quote") or "").strip().lstrip("-•*· ")
            tool_only = kind == "experience_area" and str(item.get("quote")) not in years and not re.search(r"\d", quote)
            if kind == "skill" or (tool_only or kind == "certification") and self.hits(quote):
                continue  # answered skill by skill
            family = {"degree_level": "studies", "study_field": "studies", "enrolment": "studies",
                      "experience_area": "experience", "experience_years": "experience"}.get(kind, kind)
            grouped.setdefault((family, quote or str(item.get("why") or "")), []).append(item)
        # a student job's title says "enrolled" again: one row when a sentence of the posting already asks it
        studies = [key for key in grouped if key[0] == "studies"]
        title = str(self.vacancy.get("title") or "").strip()
        if len(studies) > 1 and ("studies", title) in grouped:
            del grouped[("studies", title)]
        rows = []
        for (family, quote), items in grouped.items():
            if family == "studies" and all(i.get("type") == "enrolment" for i in items):
                family = "enrolment"
            whys = [str(i.get("why") or "") for i in items]
            found, support = self._backing(family, quote, " ".join(whys), shown, today)
            note = "; ".join(dict.fromkeys(w for w in whys if w and w != quote))
            if support == "shown" and family != "enrolment":
                # what the entry itself says decides, not what profile.toml claims
                read = [proven.get((str(i.get("type")), str(i.get("quote")))) for i in items]
                if "unmet" in read:
                    support = "short"
                elif any(status != "met" for status in read):
                    support = "related"
            if family == "language" and found and _below(found, quote):
                support = "short"
            if support != "shown" and found and all(i.get("status") == "met" for i in items):
                note += "; profile.toml says more here than your recorded facts show"
            rows.append({"requirement": quote, "kind": family, "mandatory": any(i.get("mandatory") for i in items),
                         "support": support, "facts": [f["name"] for f in found],
                         "evidence": [_line(f, self.hits(_text_of(f))) for f in found],
                         "note": note})
        rows.sort(key=lambda r: not r["mandatory"])
        return rows

    def _proven(self):
        """-> {(type, quote): status} of the posting read against your recorded studies, certificates and languages
        alone, so that a statement in profile.toml with no fact behind it backs nothing."""
        languages = {}
        for fact in (f for f in self.usable if f["kind"] == "language"):
            text = _text_of(fact)
            level = _LEVEL.search(text)
            for pattern in _TONGUES:
                if level and re.search(pattern, text, re.I):
                    found = level.group(1).lower()
                    languages[pattern.split("|")[0]] = found if len(found) == 2 else "native"
        probe = {key: value for key, value in self.profile.items() if key not in ("background", "authorisation_conditions")}
        probe["languages"] = languages
        probe["qualifications"] = [f["name"] for f in self.usable if f["kind"] in ("education", "qualification")]
        return {(str(r.get("type")), str(r.get("quote") or "")): r.get("status")
                for r in screening.assess(self.vacancy, probe)["requirements"]}

    def _backing(self, family, quote, why, shown, today):
        """-> (entries of the CV that bear on one requirement, the best "support" they can give)."""
        def of(*kinds):
            return [f for f in shown if f["kind"] in kinds]

        asked = _words(quote) - _REQUIREMENT_WORDS
        named = set(self.hits(quote))
        sharing = lambda items: [f for f in items if _words(_text_of(f)) & asked or named & set(self.hits(_text_of(f)))]
        best = "shown"
        if family == "studies":
            found = [f for f in of("education", "qualification") if _kind(f) == "education"]
        elif family == "enrolment":
            found = [f for f in of("education", "qualification") if _kind(f) == "education" and (
                str(f.get("end") or "").casefold() in _ONGOING or f.get("start") and not f.get("end")
                or str(f.get("end") or "")[:7] >= today[:7])]
        elif family == "language":
            tongues = [p for p in _TONGUES if re.search(p, f"{quote} {why}", re.I)]
            found = [f for f in of("language") if any(re.search(p, _text_of(f), re.I) for p in tongues)]
        elif family == "licence":
            found = [f for f in of("qualification", "other")
                     if re.search(r"driv|führerschein|fahrerlaubnis|forklift|stapler", _text_of(f), re.I)]
        elif family == "certification":
            found = sharing(of("qualification", "education", "other"))
        elif family == "experience":
            # years and areas are never "shown": whether a job counts is a judgement
            found = sharing(of("employment", "project")) or [f for f in of("employment") if f.get("start")]
            best = "related"
        else:
            return [], "outside"
        return found, best if found else "none"

    def contact(self, language="en"):
        contact, home = self.profile.get("contact", {}), self.profile.get("location", {})
        place = ", ".join(x for x in (home.get("city", ""), wording.country(home.get("country", ""), language)) if x)
        return [x for x in (contact.get("email", ""), contact.get("phone", ""), place) if x]


def _below(found, quote):
    """True when the posting names a level and every recorded level of that language is lower."""
    wanted = _LEVEL.search(quote)
    mine = [m.group(1) for m in (_LEVEL.search(_text_of(f)) for f in found) if m]
    rank = lambda level: _RANKS.index(level.lower()) if level.lower() in _RANKS else len(_RANKS) - 1
    return bool(wanted and mine) and max(map(rank, mine)) < rank(wanted.group(1))


def _line(fact, names):
    """"Entry (dates): your own line that names it", or the entry alone."""
    patterns = [re.compile(rf"(?<![\w+#]){re.escape(n)}(?![\w+#])", re.I) for n in names]
    found = next((d for d in skills.statements({**fact, "name": "", "also": []})[1:]
                  if any(p.search(d) for p in patterns)), "")
    label = _heading(fact) + (f" ({_period(fact)})" if _period(fact) else "")
    return f'{label}: "{found}"' if found else label


def _kind(item, profession=""):
    """A degree recorded as a qualification belongs under education; a registration or a licence has a section of its
    own whenever you recorded one, with or without a profession."""
    if item["kind"] == "qualification" and facts.is_degree(item["name"]):
        return "education"
    if item["kind"] in ("qualification", "other") and conventions.REGISTRATION.search(item["name"]):
        return "registration"
    return item["kind"]


def _once(items):
    """The same entry recorded twice (an import and a hand-written one, or one registration under two kinds) shows once:
    the one with more lines under it."""
    best = {}
    for item in items:
        key = (re.sub(r"\W+", " ", item["name"].casefold()).strip(), re.sub(r"\W+", " ", str(item.get("organisation", "")).casefold()).strip())
        if key not in best or len(item.get("details", [])) > len(best[key].get("details", [])):
            best[key] = item
    return [item for item in items if best[(re.sub(r"\W+", " ", item["name"].casefold()).strip(),
                                            re.sub(r"\W+", " ", str(item.get("organisation", "")).casefold()).strip())] is item]


def _order(posting, chosen, region="INT", profession=""):
    """-> (section kinds in the order shown, why). The region's (or profession's) order is the base; what the posting
    asks for moves sections on top of it."""
    def named(kind):
        return {s for f in chosen.get(kind, []) for s in posting.hits(_text_of(f))}

    base = list(conventions.PROFESSIONS.get(profession, {}).get("order") or conventions.get(region)["order"])
    for kind in ("registration",):
        if kind not in base:
            base.insert(1, kind)
    base = ["personal", *[k for k in base if k != "personal"]]
    why = []

    def move(kind, to_front_of):
        base.remove(kind)
        base.insert(base.index(to_front_of), kind)

    if len(named("project")) > len(named("employment")) and chosen.get("project") and chosen.get("employment"):
        move("project", "employment")
        why.append("projects come before jobs: they show more of the skills the posting names")
    if posting.early and chosen.get("education"):
        move("education", min((k for k in ("employment", "project") if k in base), key=base.index))
        why.append("education comes first: the posting is for students or early careers")
    wanted = [q.casefold() for q in posting.vacancy.get("required_qualifications", [])]
    if any(q in _text_of(f).casefold() for q in wanted for f in chosen.get("qualification", [])):
        first = min((k for k in ("employment", "project", "education") if k in base), key=base.index)
        move("qualification", first)
        why.append("qualifications come first: the posting requires one you hold")
    if region != "INT" and not profession:
        why.append(f"section order follows the usual one in {conventions.get(region)['label']}")
    return base, why


def _profession(value, items=(), title=""):
    """-> (the profession key, where it came from). Nothing given means "from your facts": the job titles, licences and
    studies you recorded (see conventions.infer_profession); "general" or "" is a choice of no profession sections."""
    if value is None:
        found = conventions.infer_profession(items, title)
        return found, ("inferred from your job titles and licences" if found else "")
    value = str(value).strip().lower()
    if value == "general":
        value = ""
    if value not in conventions.PROFESSIONS:
        raise WorkspaceError(f"Profession must be one of: {', '.join(k for k in conventions.PROFESSIONS if k) or ''}")
    return value, ("you chose it" if value else "")


def _titles(language, region, profession):
    """The section headings: the language's own, then (English only) the region's and the profession's wording."""
    titles = dict(HEADINGS[language])
    if language == "en":
        if region == "GB":
            titles["summary"] = "Personal profile"
        titles.update(conventions.PROFESSIONS.get(profession, {}).get("headings", {}))
    return titles


def _marked(line, language, base):
    said = wording.LANGUAGES.get(wording.guess(line) or base, "another language")
    return (f"[Your own words (in {wording.LANGUAGES[language]}): this line is in {said}; write it yourself: "
            f"{line.replace(']', ')')}]")


def _to_translate(item, line, language, base, key):
    return {"entry": _heading(item), "kind": item["kind"], "line": line, "written_in": wording.guess(line) or base,
            "wanted": language, "field": f"{key}_{language}"}


def _cv_blocks(name, contact, sections):
    blocks = [("name", name), ("contact", " | ".join(contact))]
    for title, entries in sections:
        blocks.append(("heading", title))
        for entry in entries:
            if "details" in entry:  # the role and its dates on one line, the employer or school under it
                blocks.append(("entry", entry["title"], entry.get("period", "")))
                if entry["organisation"]:
                    blocks.append(("org", entry["organisation"]))
            else:
                period = f"  ({entry['period']})" if entry.get("period") else ""
                blocks.append(("text", entry["line"] + period))
            blocks += [("bullet", d) for d in entry.get("details", entry.get("details_plain", []))]
    return blocks


def _convention(region, region_from, profession, language, chosen, sections, posting):
    r = conventions.get(region)
    shown = {key for key, _ in conventions.ITEMS if any(
        re.search(rf"\b{pattern}\b", f["name"], re.I) for f in chosen.get("personal", [])
        for pattern in _PERSONAL[key])}
    pages = conventions.estimate_pages(_cv_blocks("", posting.contact(language), sections))
    notes = conventions.advice(region, region_from, language, shown)
    if pages > r["pages"][1] + 0.35:
        notes.append(f"This CV is about {pages:.1f} pages long; {r['label']} usually expects {r['pages'][1]} at most. "
                     "Word shows the real length: shorten it there or leave lines out of your facts.")
    spelled = conventions.spelling_tag(region, language)
    prof = conventions.PROFESSIONS.get(profession, {})
    if profession and language != "en" and prof.get("headings"):
        notes.append("Profession headings (for example \"Clinical experience\") exist in English only; this document "
                     "keeps the standard headings of its language.")
    if prof.get("hint"):
        notes.append(prof["hint"])
    return {"region": region, "label": r["label"], "chosen_from": region_from, "paper": r["paper"], "spelling": spelled,
            "document": r["document"], "pages": list(r["pages"]), "estimated_pages": round(pages, 1),
            "verified": sorted(r["verified"]), "sources": list(r["sources"]), "notes": notes}


_PERSONAL = {"photo": ("photo",), "dob": ("date of birth", "born", "birth date", "geburtsdatum", "date de naissance",
                                          "fecha de nacimiento", "data de nascimento", "data di nascita", "geboortedatum"),
             "marital": ("marital status", "familienstand", "état civil", "estado civil", "stato civile", "burgerlijke staat"),
             "nationality": ("nationality", "staatsangehörigkeit", "nationalité", "nacionalidad", "nacionalidade",
                             "nazionalità", "nationaliteit")}


def _notes(posting, chosen, rows, foreign, language):
    """What would make the next draft better. About your records only; nothing here goes into the document."""
    out = []
    if foreign:
        other = wording.LANGUAGES[language]
        out.append(f"Not in {other}, and not translated for you: " + "; ".join(foreign)
                   + f". Each is replaced by a marked place, and approval waits until you have written it in {other} "
                   "yourself (or record the wording once under \"Wording in other languages\" of that fact, or choose "
                   "the language you wrote it in).")
    if not chosen.get("summary"):
        out.append("The CV opens without a profile text. Record a 'summary' fact in your own words to add one.")
    open_ended = [f["name"] for kind in ("employment", "project") for f in chosen.get(kind, [])
                  if f.get("start") and not f.get("end")]
    if open_ended:
        out.append(f"No end date is recorded for {', '.join(open_ended)}, so it reads as still going on. Add an end "
                   "date if it ended.")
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


def build(ws, vacancy_id, language=None, region=None, profession=None):
    """-> {"vacancy", "name", "contact": [...], "language": "en"|"de", "sections": [(title, [entry])],
    "kinds": [kind of each section], "order_why": [text], "missing": [skill], "excluded": [fact],
    "why": [{"section", "item", "why"}], "left_out": [the same shape],
    "requirements": [{"requirement", "kind", "status", "facts", "preferred", "where": "work"|"listed"|"",
    "level": "required"|"named"|"nice to have", "evidence": [entry and your line]}], "conditions": see conditions(),
    "coverage": {"asked", "in_cv", "profile_only", "no_evidence", "shown_in_work", "listed_only"}, "notes": [text]}

    `language` (a key of HEADINGS) sets the headings and the dates; by default it follows the posting. `region`
    (a key of conventions.REGIONS or a country) sets the conventions; by default it follows the vacancy's country, then
    your profile. `profession` (a key of conventions.PROFESSIONS) sets the section set."""
    posting = _Posting(ws, vacancy_id)
    language = str(language or posting.language).lower()
    if language not in HEADINGS:
        raise WorkspaceError(f"CV headings are available in: {', '.join(HEADINGS)}")
    region, region_from = conventions.choose(region, posting.vacancy, posting.profile)
    profession, profession_from = _profession(profession, posting.usable, posting.vacancy.get("title", ""))
    titles = _titles(language, region, profession)
    why, left_out, chosen = [], [], {}

    def note(rows, kind, item, reason):
        rows.append({"section": titles[kind], "item": _heading(item), "why": reason})

    for kind, _ in SECTIONS:
        mine = [f for f in posting.usable if _kind(f, profession) == kind]
        mine = _once(mine)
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

    foreign, worded, translate = [], {}, []
    for kind, mine in list(chosen.items()):
        for item in mine:
            worded[id(item)], others = wording.localised(item, language, posting.base)
            if kind == "personal":
                continue  # a label and a value you chose; they are shown as you wrote them
            if kind == "summary" and others:  # a paragraph in the wrong language is left out rather than shown
                note(left_out, kind, item, "it is only recorded in the other language")
                foreign.append("your summary (left out)")
                translate.append(_to_translate(item, item["name"], language, posting.base, "name"))
                del chosen[kind]
            elif others:
                # a line in another language is never left in the document: a marked place takes it, and approval
                # waits until you have written that line yourself
                worded[id(item)]["details"] = [_marked(d, language, posting.base) if d in others else d
                                               for d in worded[id(item)]["details"]]
                translate += [_to_translate(item, line, language, posting.base, "details") for line in others]
                foreign += [f'"{line}"' for line in others]
    order, order_why = _order(posting, chosen, region, profession)
    sections, kinds, shown = [], [], []
    for kind in order:
        mine = chosen.get(kind, [])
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
        said = [worded[id(item)] for item in mine]
        if kind == "personal":
            sections.append((titles[kind], [{"line": f"{f['name']}: {f['details'][0]}" if f.get("details") else f["name"]}
                                            for f in said]))
            continue
        if kind == "skill" or kind == "language" and not any(f.get("details") or _period(f) for f in mine):
            sections.append((titles[kind], [{"line": ", ".join(f["name"] for f in said)}]))
            continue
        entries = []
        for item in said:
            details = [_sentence_end(d) for d in letters.unique(sorted(item.get("details", []), key=lambda d: -posting.score(d)))]
            if kind == "summary":
                entries.append({"line": item["name"], "period": "", "details_plain": details})
                continue
            entry = {"line": _heading(item), "period": _period(item, language)}
            if kind in _DATED:
                entry.update(title=item["name"], organisation=item.get("organisation", ""), details=details)
            else:
                entry["details_plain"] = details
            entries.append(entry)
        sections.append((titles[kind], entries))
    held = skills.held(ws, posting.profile, posting.vocabulary)
    requirements = posting.requirements(shown)
    conditions = posting.conditions(shown)
    notes = _notes(posting, chosen, requirements, foreign, language)
    convention = _convention(region, region_from, profession, language, chosen, sections, posting)
    if profession_from.startswith("inferred"):
        convention["notes"].insert(0, f"Profession: {conventions.PROFESSIONS[profession]['label']}, {profession_from}. "
                                      "Choose another under Profession if that is not right.")
    return {"vacancy": posting.vacancy, "name": str(posting.profile.get("name") or ""), "contact": posting.contact(language),
            "language": language, "region": region, "profession": profession, "profession_from": profession_from,
            "translate": translate,
            "convention": convention, "sections": sections, "kinds": kinds, "order_why": order_why,
            "missing": sorted(posting.asked - held, key=str.casefold),
            "excluded": [f["name"] for f in posting.items if f["status"] not in facts.CLAIMABLE],
            "why": why, "left_out": left_out, "requirements": requirements, "coverage": _coverage(requirements),
            "conditions": conditions,
            "notes": notes}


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
    backed = [r for r in draft["requirements"] if r["status"] == "in_cv"]
    if backed:
        lines.append("Skills the posting names, and what backs them:")
        for row in backed:
            proof = "; ".join(row["evidence"]) or "your skills list only"
            lines.append(f"  {row['requirement']} ({row['level']}): {proof}")
    if draft["conditions"]:
        lines.append("What else it asks, set against your facts:")
        for row in draft["conditions"]:
            nice = "" if row["mandatory"] else " (nice to have)"
            proof = "; ".join(row["evidence"])
            lines.append(f'  "{row["requirement"][:110]}"{nice}')
            lines.append(f"    {_SUPPORT[row['support']]}" + (f": {proof}" if proof else "")
                         + (f"  [screening, from your profile: {row['note']}]" if row["note"] else ""))
    gaps = [r for r in draft["requirements"] if r["status"] != "in_cv"]
    lines.append("Skills asked for and not shown in this CV:")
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


def paper_for(profile, region=""):
    """The usual paper where the job is (see conventions); with no country anywhere, where you live."""
    if region and region != "INT":
        return conventions.get(region)["paper"]
    country = conventions.country_code(profile.get("location", {}).get("country", ""))
    return "letter" if country in _LETTER_PAPER_COUNTRIES else "a4"


def _choose(template, paper, profile, region=""):
    template, paper = str(template or TEMPLATES[0]).lower(), str(paper or paper_for(profile, region)).lower()
    if template not in TEMPLATES:
        raise WorkspaceError(f"Template must be one of: {', '.join(TEMPLATES)}")
    if paper not in PAPERS:
        raise WorkspaceError(f"Paper size must be one of: {', '.join(PAPERS)}")
    return template, paper


def docx(draft, template="classic", paper="a4"):
    """-> the bytes of the CV as a one-column Word document."""
    blocks = _cv_blocks(draft["name"], draft["contact"], draft["sections"])
    return docxwriter.document(blocks, template, paper, title=f"{draft['name']} - CV",
                               language=conventions.spelling_tag(draft.get("region", "INT"), draft["language"]))


def plain_text(blocks):
    """The document as plain text for an application form's text box: no styles, one blank line between parts."""
    out = []
    for block in blocks:
        kind, text = block[0], block[1]
        if kind == "heading":
            out += ["", text.upper()]
        elif kind == "entry":
            span = block[2].replace(" \u2013 ", " - ") if len(block) > 2 else ""  # plain text: a plain hyphen
            out.append(f"{text}" + (f" ({span})" if span else ""))
        elif kind == "bullet":
            out.append(f"- {text}")
        elif kind in ("body", "subject", "closing"):
            out += ["", text]
        else:
            out.append(text)
    return re.sub(r"\n{3,}", "\n\n", "\n".join(out)).strip() + "\n"


def _entry(posting, fact, language, today, most=letters.LINES, seen=None):
    """One job, project or study worded for the letter. `gap`: you recorded lines, but none in this language."""
    worded, foreign = wording.localised(fact, language, posting.base)
    banned = [str(s) for s in posting.profile.get("never_claim", [])]
    claimable = skills.statements({**worded, "name": "", "also": []})  # without lines that deny something
    usable = [d for d in worded["details"] if d not in foreign and d in claimable
              and not any(re.search(rf"(?<!\w){re.escape(b)}(?!\w)", d, re.I) for b in banned)]
    usable = letters.unique(sorted(usable, key=lambda d: -posting.score(d)), seen)[:most]
    start, end = str(fact.get("start") or ""), str(fact.get("end") or "")
    ongoing = end.casefold() in _ONGOING or bool(start) and not end or end[:7] > today.isoformat()[:7]
    return {"name": worded["name"], "organisation": worded["organisation"], "lines": usable,
            "project": fact["kind"] == "project", "ongoing": ongoing, "start": letters.month_year(start, language),
            "from": start, "to": "" if ongoing else end,
            "period": letters.range_text(start, "" if end.casefold() in _ONGOING else end, language),
            "gap": bool(foreign) and not usable}


_BOARD_CUT = 80  # Himalayas cuts a longer title at this length


def _letter_title(vacancy):
    title = vacancy["title"]
    cut = len(title) == _BOARD_CUT and "himalayas.app" in str(vacancy.get("url") or "")
    shorter = re.sub(r"\s+(?:I|\||[-–—])\s+(?:fully\s+)?remote\b.*$", "", title, flags=re.I)
    cut = cut and shorter == title
    title = _GENDER.sub("", shorter).strip() or shorter
    return f"{title} [Your own words: complete the job title, the job board cut it off]" if cut else title


def _letter_place(line):
    """The town for the address block, or "": a list of countries, a region or "Anywhere" is no address."""
    parts = list(dict.fromkeys(p.strip() for p in line.split(",") if p.strip()))
    if (not parts or len(parts) > 3 or len(line) > 80 or re.search(r"remote|anywhere|[;|/]", line, re.I)
            or places.names_region(line) or len(stated.named_countries(line)) > 1
            or parts[0].casefold() in stated.COUNTRIES):
        return ""
    return ", ".join(parts)


def _letter_reference(ws, vacancy_id, vacancy):
    """The employer's reference: one you typed in, or one the posting itself prints. A job board's own number or address
    means nothing to the employer."""
    reference = str(vacancy.get("requisition_id") or "").strip()
    if not reference or "://" in reference:
        return ""
    fetched = discovery.load(ws)["vacancies"].get(vacancy_id, {}).get("source")
    return "" if fetched and reference not in str(vacancy.get("description") or "") else reference


_PLACEMENT = re.compile(r"\b(intern(?:ship)?|praktik\w*|working student|werkstudent\w*|trainee|volunteer\w*|ehrenamt\w*|"
                        r"bénévol\w*|voluntari\w*|stagiaire|stage|estagi\w*|tirocin\w*|stagiair\w*|apprentice\w*|placement|"
                        r"clerkship|pasant\w*|prácticas)\b", re.I)


def _months(fact, today):
    """How many months a job lasted, from its recorded dates (0 when it has no start)."""
    def number(value, default):
        found = re.match(r"(\d{4})(?:-(\d\d))?", str(value or ""))
        return int(found.group(1)) * 12 + int(found.group(2) or default) if found else None
    start = number(fact.get("start"), 1)
    end = str(fact.get("end") or "")
    last = today.year * 12 + today.month if end.casefold() in _ONGOING or not end else number(end, 12)
    return max(0, (last or start) - start) if start else 0


def _short_experience(posting, work, today):
    """Is paid work short or off the posting's subject? Decided from your facts only: no job (an internship, a working
    student's job and volunteering do not count as one), less than a year in all, less than two years and none of it
    on what the posting names, or jobs that are all off the subject while a project or your studies are on it. Such a letter leads with your studies, projects and placements."""
    jobs = [f for f in work if f["kind"] == "employment" and not _PLACEMENT.search(f"{f['name']} {f.get('organisation', '')}")]
    months = sum(_months(f, today) for f in jobs)
    on_subject = any(posting.why(f) for f in jobs)
    if jobs and not on_subject:  # a change of field: your studies or projects speak to the posting, your jobs do not
        changing = [f for f in work if f["kind"] == "project" and posting.why(f)] or \
            [f for f in posting.usable if _kind(f) == "education" and posting.why(f)]
        if changing:
            return True
    return not jobs or months < 12 or (months < 24 and not on_subject)


def _country_names(code, vacancy):
    names = {str(code or "").casefold()}
    for language in letters.TEXT:
        names.add(wording.country(code, language).casefold())
    names.add(str(vacancy.get("location") or "").casefold())
    return {n for n in names if n}


def letter(ws, vacancy_id, today=None, language=None, region=None):
    """-> {"blocks": [...], "used": [{"section", "item", "why"}], "requirements": [...], "notes": [text]}

    See letters.py. The document check stops approval while a marked place is still there."""
    posting = _Posting(ws, vacancy_id)
    today = today or date.today()
    name, vacancy = str(posting.profile.get("name") or ""), posting.vacancy
    if language not in letters.TEXT:
        language = language_of(vacancy.get("description", ""))
    region, region_from = conventions.choose(region, vacancy, posting.profile)
    reg = conventions.get(region)
    used, notes = [], []

    def use(item, section, reason):
        used.append({"section": section, "item": _heading(item), "why": reason})

    def worded(item):
        return wording.localised(item, language, posting.base)[0]["name"]

    title = _letter_title(vacancy)
    work = _newest([f for f in posting.usable if f["kind"] in ("employment", "project")])
    ranked = sorted((f for f in work if posting.why(f)), key=lambda f: -posting.score(_text_of(f)))
    ranked = ranked or [f for f in work if f["kind"] == "employment"][:1] or work[:1]
    chosen = ranked[:letters.ENTRIES]  # the most relevant first
    short = _short_experience(posting, work, today)
    studies = _newest([f for f in posting.usable if _kind(f) == "education"])
    education_first = bool(studies) and (short or posting.early)
    repeated = set()  # a line that says the same as one already quoted is not quoted again
    experience = [_entry(posting, f, language, today, letters.LINES if n else letters.FIRST_LINES, repeated)
                  for n, f in enumerate(chosen)]
    for item in chosen:
        use(item, "Background", posting.why(item) or "your latest job")

    education = _entry(posting, studies[0], language, today, letters.LINES, repeated) if studies else None
    if education:
        use(studies[0], "Education", "your studies come first: little paid work yet" if education_first
            else "your latest education")
    held = _once([f for f in posting.usable if f["kind"] == "qualification" and _kind(f) in ("qualification", "registration")])
    held = sorted(held, key=lambda f: -posting.score(_text_of(f)))[:2]
    for item in held:
        use(item, "Qualifications", posting.why(item) or "recorded by you")
    tongues = [f for f in posting.usable if f["kind"] == "language"]
    if not (vacancy.get("required_languages") or any(i.get("type") == "language" for i in posting.read)
            or re.search("|".join(_TONGUES), vacancy.get("description", ""), re.I)):
        tongues = []

    city = str(posting.profile.get("location", {}).get("city", ""))
    style = reg["letter_date"] if language == "en" else ""
    written = letters.written_date(today, language, style)
    if region == "AT" and language == "de":
        written = written.replace("Januar", "Jänner")
    place = str(vacancy.get("location") or "")
    said = letters.variant_words(conventions.letter_variant(region, language))  # Brazil is not Portugal
    contact = letters.named_contact(vacancy.get("description", ""))
    profession_key, _ = _profession(None, posting.usable, title)
    suggested, suggested_why = letters.suggest(
        letters.motivations(ws), language=language, country_names=_country_names(vacancy.get("country"), vacancy),
        profession_words={profession_key.casefold(), *(w.casefold() for w in re.findall(r"[^\W\d_]{3,}", title))} - {""},
        employer_text=f"{vacancy['company']} {vacancy.get('industry', '')} {vacancy.get('description', '')[:1500]}")
    posting_text = "\n".join([vacancy["title"], vacancy.get("description", ""), *vacancy.get("required_skills", [])])

    def build(jobs, study):
        return letters.compose(
            language, title=title, company=vacancy["company"], place=_letter_place(place),
            reference=_letter_reference(ws, vacancy_id, vacancy),
            date_line=(f"{city}, le {written}" if language == "fr" else f"{city}, {written}") if language != "en" and city
            else written, experience=jobs,
            education=study, extras=[worded(f) for f in held], tongues=[worded(f) for f in tongues],
            vocabulary=posting.vocabulary, asked=posting.asked, contact=contact, motivation=suggested,
            education_first=education_first, required=posting.required, posting_text=posting_text,
            overrides={**said, **{k: reg[k][language] for k in ("hello", "bye") if language in reg[k]}})

    # one page: your own paragraph is not cut, so it is not counted; the facts give way, the least relevant first
    own = len((suggested or {}).get("text", "").split())
    body, shown_skills = build(experience, education)
    trimmed = False
    while letters.word_count(body) - own > letters.WORD_BUDGET:
        if education_first and education and education["lines"]:
            education = {**education, "lines": []}
        elif any(len(e["lines"]) > 1 for e in experience):
            last = max(n for n, e in enumerate(experience) if len(e["lines"]) > 1)
            experience[last] = {**experience[last], "lines": experience[last]["lines"][:1]}
        elif len(experience) > 1:
            experience = experience[:-1]
        else:
            break
        trimmed = True
        body, shown_skills = build(experience, education)
    if region == "CH" and language == "de":  # Swiss German writes "ss", never "ß"
        body = [(kind, text.replace("ß", "ss")) for kind, text in body]
    blocks = [("name", name), ("contact", " | ".join(posting.contact(language))), *body,
              ("signature", name), ("enclosure", said.get("enclosure") or letters.TEXT[language]["enclosure"])]
    for skill in shown_skills:
        used.append({"section": "Skills", "item": skill, "why": "named in the posting and in a line the letter quotes"})

    if trimmed:
        notes.append("The letter was shortened to fit one page: the lines that match the posting least were left out.")
    if suggested:
        notes.append(f'Your saved paragraph "{suggested["name"]}" is offered in the marked place because it {suggested_why}. '
                     "It is your own text, unchanged. Edit it for this employer, then delete the mark: it is not "
                     "approved until you do.")
        if len(suggested["text"].split()) > 120:
            notes.append("That paragraph is long: with it, the letter may run over one page.")
    elif letters.motivations(ws):
        notes.append("None of your saved motivation paragraphs fits this letter's language, country, profession or "
                     "employer, so the marked place is empty.")
    if contact[1]:
        notes.append(f"The salutation names {contact[1]}, the contact the posting names. "
                     + ("The title is the one the posting printed." if contact[0] else
                        "The posting gives no title, so the whole name is used. Check it."))
    said_flat = [*(line for e in experience for line in e["lines"]), *([suggested["text"]] if suggested else [])]
    puffed = letters.inflated(" ".join(said_flat), language)
    if puffed:
        notes.append("Wording to look at again, in your own lines: " + ", ".join(puffed) + ". A plain, factual line "
                     "reads better and cannot be doubted; Rolekeel does not change your words.")
    if any(e["gap"] for e in experience):
        notes.append("Some of your lines are only in the other language, so they are not quoted. Write them in the "
                     "marked places, or add that wording to the fact once (\"Wording in "
                     f"{'German' if language == 'de' else 'English'}\").")
    if not experience:
        notes.append("No job or project is recorded, so the letter says nothing about your experience.")
    unshown = sorted(posting.asked - set(shown_skills), key=str.casefold)
    if unshown:
        notes.append("Asked for and not claimed in the letter, because no quoted line shows it: " + ", ".join(unshown))
    if language != "en":
        notes.append("Check job titles and degree names: they appear as you recorded them.")
    notes += [n for n in conventions.advice(region, region_from, language) if "Letter layout" in n
              and not (contact[1] and "opens with" in n)]
    if reg["notes"] and not (contact[1] and "opens with" in reg["notes"][0]):  # that note is about the generic greeting
        notes.append(reg["notes"][0])
    evidence = [f for f in posting.usable if f["kind"] == "skill" and posting.hits(_text_of(f))] + chosen + held
    return {"blocks": blocks, "used": used, "requirements": posting.requirements(evidence), "notes": notes,
            "language": language, "region": region, "blank": letters.TEXT[language]["blank"],
            "suggested": {"id": suggested["id"], "name": suggested["name"]} if suggested else None}


def _save(ws, vacancy_id, filename, data, replace):
    folder = ws.documents / ws.check_id(vacancy_id)
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / filename
    if target.exists() and not replace:
        raise WorkspaceError(f"{ws.relative(target)} already exists (you may have edited it). Use --replace to overwrite.")
    target.write_bytes(data)
    return ws.relative(target)


def write(ws, vacancy_id, replace=False, template=None, paper=None, language=None, region=None, profession=None):
    """Save the CV draft to documents/<id>/ and check it like any other document. Never overwrites unless asked."""
    draft = build(ws, vacancy_id, language=language, region=region, profession=profession)
    template, paper = _choose(template, paper, ws.profile(), draft["region"])
    saved = _save(ws, vacancy_id, "cv-draft.docx", docx(draft, template, paper), replace)
    return {"file": saved, "preview": markdown(draft), "template": template, "paper": paper,
            "plain": plain_text(_cv_blocks(draft["name"], draft["contact"], draft["sections"])),
            **{k: draft[k] for k in ("language", "region", "profession", "profession_from", "convention", "translate", "order_why", "missing", "excluded", "why", "left_out",
                                     "requirements", "conditions", "coverage", "notes")},
            "report": report(draft), "check": documents.check(ws, vacancy_id, ws.profile())}


def write_letter(ws, vacancy_id, replace=False, template=None, paper=None, today=None, language=None, region=None):
    """Save the cover letter draft to documents/<id>/. Never overwrites unless asked."""
    draft = letter(ws, vacancy_id, today=today, language=language, region=region)
    template, paper = _choose(template, paper, ws.profile(), draft["region"])
    blocks = draft["blocks"]
    data = docxwriter.document(blocks, template, paper, title=f"{blocks[0][1]} - Cover letter",
                               language=conventions.spelling_tag(draft["region"], draft["language"]))
    saved = _save(ws, vacancy_id, "cover-letter-draft.docx", data, replace)
    return {"file": saved, "preview": "\n\n".join(("- " if b[0] == "bullet" else "") + b[1] for b in blocks) + "\n",
            "template": template, "paper": paper, "used": draft["used"], "requirements": draft["requirements"],
            "language": draft["language"], "region": draft["region"], "notes": draft["notes"],
            "suggested": draft["suggested"], "plain": plain_text(blocks),
            "to_complete": [m for b in blocks for m in letters.MARKER.findall(b[1])],
            "check": documents.check(ws, vacancy_id, ws.profile())}
