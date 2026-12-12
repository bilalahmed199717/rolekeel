"""Job titles, German and English: when a posting's title names a wanted one, what is close to it, and what else to try.

A wanted title matches when all of its words are in the posting's title, in any order, with other words between them.
A word also stands for its translation and verb form ("developer", "Entwicklung"), and the common German compounds are
read in parts ("Lagermitarbeiter" is in "Mitarbeiter im Lager"). Neighbouring titles are different jobs: they are
suggested and marked as close, never matched.
"""
import re
from functools import lru_cache

from . import occupations

_GENDER = re.compile(r"\(\s*(?:[mwfdx]\s*[/|,*]\s*){1,3}[mwfdx]\s*\)|\(all genders\)|"
                     r"(?<=\w)(?:\s?[:*_]|/-?)(?:in(?:nen)?|r)\b|(?<=\w)\(in\)", re.I)
# one spelling for what is written several ways
_SPELLINGS = tuple((re.compile(rf"(?<!\w)(?:{pattern})(?!\w)"), word) for pattern, word in (
    ("working students?|werkstudent(?:in|innen|en)?|studentische (?:hilfskraft|aushilfe|mitarbeiter)", "werkstudent"),
    ("(?:pflicht|vor)?praktik(?:um|ant|antin|a)|(?:mandatory |voluntary )?intern(?:ship)?s?", "intern"),
    ("business intelligence", "bi"), ("public relations", "pr"), ("human resources", "hr"),
    ("full stack", "fullstack"), ("front end", "frontend"), ("back end", "backend")))
# a word and what it may be written as in a title
_SAME = tuple(frozenset(group.split()) for group in (
    "developer development entwickler entwicklung", "engineer engineering ingenieur", "manager management",
    "consultant consulting berater beratung", "analyst analytics analytiker", "specialist spezialist referent",
    "technician techniker", "administrator administration", "warehouse lager", "customer kunden", "data daten",
    "maintenance instandhaltung wartung", "assembly montage monteur", "worker operative mitarbeiter helfer",
    "accounting buchhaltung", "accountant buchhalter", "sales vertrieb", "logistics logistik",
    "production produktion", "quality qualität qualitäts", "purchasing einkauf"))
# German compounds: a title word may end in one of the first and begin with one of the second
_HEADS = ("mechaniker mechatroniker elektroniker techniker entwickler entwicklung berater beratung buchhalter "
          "buchhaltung ingenieur monteur fahrer helfer mitarbeiter manager management analyst planer controller "
          "pfleger spezialist referent administrator").split()
_PREFIXES = ("lager kunden vertrieb marketing content instandhaltung wartung software daten produktion montage "
             "logistik einkauf qualitäts").split()
_FILL = frozenset("and und or oder of for the der die das im in für als mit".split())
_SENIOR = frozenset("senior sr lead head principal staff director leiter leitung teamleiter".split())
_GENERIC = frozenset("manager management mitarbeiter worker specialist spezialist assistant engineer engineering "
                     "developer development analyst consultant technician intern werkstudent junior senior trainee "
                     "lead head team associate officer executive".split())


@lru_cache(maxsize=8192)
def _plain(text):
    words = " ".join(re.findall(r"[\w+#]+", _GENDER.sub(" ", text).casefold().replace("_", " ")))
    for pattern, word in _SPELLINGS:
        words = pattern.sub(word, words)
    return words


def plain(text):
    """Without gender markers, lower case, hyphens and punctuation read as spaces, one spelling per wording."""
    return _plain(str(text))


@lru_cache(maxsize=4096)
def _parts(word):
    """A German compound made of a known first part and a known last part, in its two parts."""
    for prefix in _PREFIXES:
        rest = word[len(prefix):]
        if word.startswith(prefix) and (rest in _HEADS or rest == "service"):
            return (prefix, rest)
    return (word,)


@lru_cache(maxsize=4096)
def _forms(word):
    return frozenset({word}).union(*(group for group in _SAME if word in group))


def _holds(wanted, words):
    for form in _forms(wanted):
        for word in words:
            if word == form or (form in _HEADS and word.endswith(form)) or (
                    form in _PREFIXES and word.startswith(form) and word[len(form):].endswith(tuple(_HEADS))):
                return True
    return False


def words_match(phrase, title):
    """Are all words of `phrase` in `title`? "Junior" is not asked for unless the title is a senior one."""
    words = plain(title).split()
    wanted = [part for word in plain(phrase).split() if word not in _FILL for part in _parts(word)]
    if not _SENIOR & set(words):
        wanted = [w for w in wanted if w != "junior"] or wanted
    return bool(wanted) and all(_holds(w, words) for w in wanted)


# ------------------------------------------------------------------------------- short and compound words
_FUZZY_MIN = 8        # a shorter word is never compared by its letters ("intern" and "interne" are different words)
_FUZZY_DICE = 0.6     # share of letter triples two words must have in common
_FUZZY_PREFIX = 5     # ... and they begin alike this far, or one holds the other whole


@lru_cache(maxsize=8192)
def _triples(word):
    return frozenset(word[i:i + 3] for i in range(len(word) - 2))


@lru_cache(maxsize=16384)
def _alike(wanted, word):
    """Do two words of at least eight letters name the same thing in a language that builds words by compounding?
    "lagerarbetare" and "lagermedarbetare"; "truckförare" inside "motviktstruckförare"."""
    if wanted == word:
        return True
    if len(wanted) < _FUZZY_MIN or len(word) < _FUZZY_MIN:
        return False
    if wanted in word or word in wanted:
        return True
    if wanted[:_FUZZY_PREFIX] != word[:_FUZZY_PREFIX]:
        return False
    a, b = _triples(wanted), _triples(word)
    return 2 * len(a & b) / (len(a) + len(b)) >= _FUZZY_DICE


def fuzzy_match(phrase, title):
    """Does a title that Rolekeel has no field words for name the wanted title by its letters? Every word of the wanted
    title must be in the posting's title, as it is or as a compound or a near spelling of it. A title Rolekeel can
    read is never judged this way: a shared English word says nothing."""
    if occupations.core_families(title):  # English or German field words: judged by what they say
        return False
    words = plain(title).split()
    wanted = [w for w in plain(phrase).split() if w not in _FILL]
    if not wanted or not words or not any(len(w) >= _FUZZY_MIN for w in wanted):
        return False
    return all(any(_alike(w, x) for x in words) if len(w) >= _FUZZY_MIN else w in words for w in wanted)


# ------------------------------------------------------------------------------------------------------- neighbours
# Titles people search together. Different jobs, so only suggested, never matched.
_FAMILIES = tuple(tuple(line.split("|")) for line in (
    "Social Media Manager|Social Media|Content Creator|Content Manager|Content Strategist|Online Marketing Manager|Community Manager",
    "Marketing Manager|Online Marketing Manager|SEO Specialist|Performance Marketing Manager|Brand Manager|Product Marketing Manager",
    "PR Manager|Communications Manager|Referent Unternehmenskommunikation|Brand Manager|Content Manager",
    "Data Analyst|BI Developer|Business Analyst|Reporting Analyst|Analytics Engineer|Analytics Specialist|Controller",
    "Data Scientist|Data Analyst|Machine Learning Engineer|Data Engineer",
    "Data Engineer|Analytics Engineer|BI Developer|Database Developer",
    "Business Analyst|IT Consultant|Requirements Engineer|Process Analyst|Product Owner",
    "IT Consultant|IT-Berater|Business Analyst|ERP Consultant|SAP Consultant",
    "Controller|Financial Analyst|Accountant",
    "Customer Success Manager|Customer Success|Account Manager|Customer Success Specialist|Onboarding Manager|Customer Support",
    "Customer Support|Customer Service|Technical Support Engineer|Customer Support Engineer|Service Desk",
    "Operations Manager|Operations Analyst|Operations Specialist|Operations Associate|Process Manager",
    "Software Developer|Full Stack Developer|Backend Developer|Frontend Developer|Web Developer|Application Developer",
    "Frontend Developer|Web Developer|Full Stack Developer|UI Developer",
    "IT Administrator|IT Support|System Administrator|IT Systemelektroniker|DevOps Engineer",
    "QA Engineer|Test Engineer|Software Tester",
    "Industriemechaniker|Mechatroniker|Instandhaltung|Servicetechniker|Maschinenschlosser|Assembly Technician|Monteur",
    "Mechatroniker|Elektroniker|Servicetechniker|Instandhalter|Electrical Technician",
    "Elektriker|Elektroniker|Elektrotechniker|Servicetechniker",
    "Lagermitarbeiter|Lagerist|Fachkraft für Lagerlogistik|Staplerfahrer|Kommissionierer|Logistics Specialist",
    "Quality Inspector|Qualitätsprüfer|Quality Assurance|Quality Technician",
    "HR Manager|HR Assistant|Recruiter|Talent Acquisition|People Operations|HR Generalist|Personalreferent|"
    "Personalsachbearbeiter|HR Business Partner",
    "Sales Manager|Account Executive|Sales Development Representative|Vertriebsmitarbeiter|Account Manager",
    "Project Manager|Project Coordinator|PMO|Product Owner|Program Manager",
    "Office Assistant|Administrative Assistant|Sachbearbeiter|Team Assistant",
    "Accountant|Finanzbuchhalter|Accounts Payable|Payroll|Accounts Receivable|Bookkeeper|Lohnbuchhalter|"
    "Steuerfachangestellte|Accounts Assistant",
    "Designer|Product Designer|UX Designer|Graphic Designer|Mediengestalter",
    "Nurse|Pflegefachkraft|Pflegehelfer|Care Assistant|Healthcare Assistant|Altenpfleger|Pflegefachassistenz",
    "Maschinenbediener|Machine Operator|Maschineneinsteller|Anlagenf\u00fchrer|Produktionsmitarbeiter|CNC Operator|"
    "Zerspanungsmechaniker",
    "Plumber|Anlagenmechaniker SHK|Heating Engineer|HVAC Technician|K\u00e4ltetechniker",
    "Welder|Schwei\u00dfer|Metallbauer|Schlosser",
    "Carpenter|Joiner|Tischler|Zimmerer",
    "Kfz Mechatroniker|Vehicle Technician|Automotive Technician|Car Mechanic"))
# a skill, field of study or kind of experience in the profile -> the family it points to (by its first title)
_FROM_PROFILE = tuple((re.compile(rf"(?<!\w)(?:{pattern})(?!\w)"), title) for pattern, title in (
    ("social media|content|canva|copywriting", "Social Media Manager"), ("marketing", "Marketing Manager"),
    ("(?<!stakeholder )communications?(?! skills)|journalism|pr", "PR Manager"), ("sql|power bi|tableau|data analysis|statistics", "Data Analyst"),
    ("business informatics|requirements analysis|business analysis|wirtschaftsinformatik", "Business Analyst"),
    ("customer success", "Customer Success Manager"), ("customer support|customer service|zendesk", "Customer Support"),
    ("operations|process improvement", "Operations Manager"),
    ("java|python|javascript|typescript|c\\+\\+|c#|git|software development|computer science|informatik",
     "Software Developer"),
    ("linux|networks?|system administration", "IT Administrator"),
    ("industrial mechanics?|industrial mechanic|industriemechaniker|industrial maintenance", "Industriemechaniker"),
    ("mechatronics?|electronics|electrical", "Mechatroniker"),
    ("warehouse|warehouse logistics|forklift|logistics", "Lagermitarbeiter"),
    ("quality assurance|quality control|quality inspection", "Quality Inspector"), ("recruiting|recruitment|hr", "HR Manager"),
    ("sales", "Sales Manager"), ("project management", "Project Manager"), ("accounting|bookkeeping", "Accountant"),
    ("figma|graphic design|ux", "Designer"), ("nursing|patient care|elderly care|pflege", "Nurse"),
    ("payroll|datev|tax|lohnbuchhaltung", "Accountant"), ("cnc|machine operation|machining|machine repair", "Maschinenbediener"),
    ("plumbing|heating|hvac|shk", "Plumber"), ("welding(?! basics)|metalwork", "Welder"), ("carpentry|joinery", "Carpenter"),
    ("automotive|vehicle repair|kfz", "Kfz Mechatroniker")))
# a field a student or intern searches under, by the first title it points to
_FIELD = {"Social Media Manager": "Social Media", "Marketing Manager": "Marketing", "Data Analyst": "Data",
          "Software Developer": "Software", "IT Administrator": "IT", "Business Analyst": "Business",
          "HR Manager": "HR", "Accountant": "Accounting", "Designer": "Design", "Sales Manager": "Sales",
          "Customer Support": "Customer Support", "Lagermitarbeiter": "Logistik"}
_STUDENT = (("working-student", "Werkstudent {}", "you look for working student jobs"),
            ("internship", "{} Intern", "you look for internships"))


@lru_cache(maxsize=512)
def neighbours(title):
    """-> the other titles of every family that holds a title naming `title`."""
    own = plain(title)
    found = []
    for family in _FAMILIES:
        if any(plain(t) == own or words_match(t, title) for t in family):
            found += [t for t in family if plain(t) != own]
    return tuple(dict.fromkeys(found))


def close(title, wanted):
    """Is a title that did not match near what is wanted? A shared field word, or a neighbouring title."""
    words = plain(title).split()
    for phrase in wanted:
        field = [p for w in plain(phrase).split() if w not in _FILL for p in _parts(w) if p not in _GENERIC]
        if any(_holds(w, words) for w in field) or any(words_match(n, title) for n in neighbours(phrase)):
            return True
    return False


def suggest(profile, titles=(), limit=12):
    """Further titles to search for, from the titles already chosen and from the profile. Nothing is added by itself.

    -> [{"title", "because"}], where "because" is "close to <title>" or "your profile names <word>"."""
    background = profile.get("background") if isinstance(profile.get("background"), dict) else {}
    experience = background.get("experience") if isinstance(background.get("experience"), dict) else {}
    named = [str(x) for x in (*profile.get("skills", []), *background.get("study_fields", []),
                              *(k for k, years in experience.items() if years))]
    chosen = [t for t in titles if str(t).strip()]
    ranked = [[{"title": n, "because": f"close to {title}"} for n in neighbours(title)] for title in chosen]
    fields = []
    for word in named:
        for pattern, first in _FROM_PROFILE:
            if pattern.search(word.casefold()):
                family = (first, *neighbours(first))
                ranked.append([{"title": t, "because": f"your profile names {word}"} for t in family])
                fields.append(_FIELD.get(first, ""))
    # "Praktikum Marketing" names no job title, so an intern or working student also searches by the field
    wished = profile.get("employment_types", [])
    students = [{"title": form.format(field), "because": why} for field in dict.fromkeys(filter(None, fields))
                for kind, form, why in _STUDENT if kind in wished]
    if students:
        ranked.insert(0, students[:1])
        ranked += [[item] for item in students[1:4]]
    found, seen = [], [plain(t) for t in chosen]
    # one from each reason in turn, so that one broad skill does not fill the list
    for rank in range(max(map(len, ranked), default=0)):
        for items in ranked:
            if rank < len(items) and len(found) < limit:
                text = items[rank]["title"]
                if plain(text) not in seen and not any(words_match(t, text) for t in chosen):
                    seen.append(plain(text))
                    found.append(items[rank])
    return found
