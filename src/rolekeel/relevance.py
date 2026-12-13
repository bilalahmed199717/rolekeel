"""Is a vacancy close to what you do? Separate from eligibility, and never a reason to block or to ask.

The occupation families of a posting come from its title (from its text only when the title names none); yours come
from your qualifications, studies, experience, skills and the titles you are looking for (`occupations`). The level
orders the shortlist: "on", "adjacent" (a neighbouring family, or one you have under a year in), "unrelated", or
"unknown" when either side says too little. A word that is not listed makes the answer "unknown", not "unrelated".
How senior the title is, is a separate answer ("seniority", "seniority_gap") and does not change the level.
"""
import functools
import re

from . import boards, occupations
from . import titles as title_words

ON, ADJACENT, UNRELATED, UNKNOWN = "on", "adjacent", "unrelated", "unknown"

# words for a kind of role that exists in every field: they name no field themselves
_ROLE_WORD = re.compile(r"project manage|projektmanage|projektleit|product (?:owner|manage)|produktmanage|"
                        r"\bconsult(?:ant|ing)\b|berater|\bmanager(?:in)?\b|koordinator|coordinator", re.I)
# mentioned in nearly every posting: no sign of the field
_GENERIC_SKILLS = frozenset(("excel", "ms excel", "microsoft excel", "ms office", "microsoft office", "word",
                             "powerpoint", "outlook", "windows", "microsoft 365", "office 365", "teamwork",
                             "communication", "english", "german"))
# tools used in many occupations: they say nothing about yours
_TOOLS = _GENERIC_SKILLS | frozenset(("sap", "crm", "salesforce", "google analytics", "jira", "confluence", "canva",
                                      "linkedin", "scrum", "documentation", "training"))
SHARE_POINTS = 60       # times the share of the posting's field words that are of your fields
OTHER_KIND_POINTS = 30  # a student job or internship you did not ask for, or the reverse


ENTRY_POINTS = 12   # a posting worded for people starting out, for someone who is starting out


def fit_points(fit):
    """One number for how close an answer of `relevance` is to you. It orders; it never excludes."""
    return (fit["score"] + SHARE_POINTS * fit.get("share", 0) - OTHER_KIND_POINTS * bool(fit.get("other_kind"))
            + ENTRY_POINTS * (fit.get("entry") == occupations.ENTRY and bool(fit.get("early"))))


SENIOR = re.compile(r"\b(?:senior|sr\.?|staff|lead|principal|head of|director|manager(?:in)? of)\b|"
                    r"(?<!beg)(?<!halb)leiter(?:in)?\b|\bleitung\b|teamlead", re.I)
_JUNIOR = re.compile(r"junior|trainee|werkstudent|working student|praktik|\bintern(?:ship)?\b|assist|studentische|"
                     r"ausbildung|apprentice|graduate|entry[- ]level", re.I)

# What kind of place in the work a title names. Only words that name a place in the work, never a field, so that the
# same rule serves a teacher, a nurse and a developer. A title that matches none of them is a practitioner's.
SUPPORT, PRACTITIONER, TRAINEE, LEAD = "support", "practitioner", "trainee", "lead"
_SUPPORT_ROLE = re.compile(r"\bassistant\b|\baide\b|\bhelper\b|\bauxiliary\b|\battendant\b|\bclerk\b|\bsupervisor\b|"
                           r"\bsupport worker\b|\bpractitioner\b|hilfskraft|helfer|assistenz|assistent\w*|biträde|"
                           r"medhjälpare|\boperative\b", re.I)
_TRAINEE_ROLE = re.compile(r"\bintern(?:ship)?\b|\btrainee\b|\bapprentice(?:ship)?\b|\blearner\b|praktik|werkstudent|"
                           r"working student|ausbildung|\bazubi\b|graduate (?:scheme|programme|program)|studentmedarbetare|"
                           r"studentjobb|\bjunior\b|entry[- ]level|lärling|\bamanuens|"
                           r"\blehrling|auszubildende|traineeship|work placement|placement year|sandwich year|\bco-?op\b|learnership|"
                           r"\bpracticante|\bpasante|pasantía|aprendiz|alternance|\buczeń|\bpraktikant", re.I)
_LEAD_ROLE = re.compile(r"\bhead of\b|\bheadteacher\b|\bdirector\b|\bdeputy head\b|\bassistant head\b|\bvp\b|\bchief\b|"
                        r"\bsuperintendent\b|\bprincipal\b|\blead\b|\bmanager(?:in)? of\b|leiter(?:in)?\b|\bleitung\b|"
                        r"\bsenior manager\b|\bteam lead|\bansvarig\b", re.I)


def role_of(title):
    """-> support | practitioner | trainee | lead, from the words of a title that name a place in the work."""
    title = occupations.clean_title(title)
    if _TRAINEE_ROLE.search(title) and not _LEAD_ROLE.search(title):
        return TRAINEE
    if _LEAD_ROLE.search(title) and not re.search(r"\bassistant (?:to|director)\b", title, re.I):
        return LEAD
    if _SUPPORT_ROLE.search(title):
        return SUPPORT
    return PRACTITIONER


def wanted_role(titles):
    """The place in the work your own titles name: the one they all agree on, else "" (nothing is then compared)."""
    found = {role_of(t) for t in titles if str(t).strip()}
    return found.pop() if len(found) == 1 else ""


def _stem(word):
    return re.sub(r"[^\w]", "", word.casefold())


_LONG_WORD = 8      # a word this long carries one meaning in any language that builds words by compounding
_SHARED_STEM = 7    # letters that two such words must begin with in common


def shares_stem(titles, title):
    """-> the title you look for whose long word starts like a different long word of this title ("redovisningsekonom"
    and "redovisningskonsult"), or None. Only for a title in a language Rolekeel has no field words for: for one it can
    read, a shared English word ("engineer") says nothing."""
    if occupations.core_families(title):
        return None  # a title Rolekeel can read is judged by what it says, never by letters it shares
    for target in titles:
        if title_words.fuzzy_match(target, title):  # compound or near spelling of the whole wanted title
            return target
    have = [_stem(w) for w in _words(title) if len(w) >= _LONG_WORD]
    for target in titles:
        for mine in (_stem(w) for w in _words(target) if len(w) >= _LONG_WORD):
            if any(mine != theirs and mine[:_SHARED_STEM] == theirs[:_SHARED_STEM] and mine[:_SHARED_STEM].isalpha()
                   for theirs in have):
                return target
    return None


def profile_families(profile, titles=()):
    """-> (your families, families you only have a little experience in)."""
    background = profile.get("background") or {}
    phrases = [*profile.get("qualifications", []), *background.get("study_fields", []), *titles,
               *profile.get("authorisation_conditions", {}).values(),
               *[s for s in profile.get("skills", []) if str(s).strip().casefold() not in _TOOLS
                 and str(s).strip().casefold() not in ("stakeholder communication", "written communication")]]
    some = []
    for area, years in (background.get("experience") or {}).items():
        if str(area).strip().casefold() not in _TOOLS and isinstance(years, (int, float)) and years > 0:
            (phrases if years >= 1 else some).append(area)
    mine = set().union(*map(occupations.families, phrases))
    return mine, set().union(*map(occupations.families, some)) - mine


# ------------------------------------------------------------------------------------------------ people starting out
EARLY_YEARS = 2  # under this many years of experience (or a current student) is "starting out"

# wording that asks for a beginner, in the languages Rolekeel has wording packs for; read at the top of the posting
_ENTRY_TEXT = re.compile(
    r"entry[- ]level|\bgraduates?\b|new grads?|recent graduates?|early[- ]career|campus (?:hire|recruit)|"
    r"no (?:prior |previous )?(?:work )?experience (?:is )?(?:required|needed|necessary)|without (?:prior )?experience|"
    r"berufseinsteiger|berufsanfänger|absolvent|ohne berufserfahrung|keine (?:berufs)?erfahrung (?:erforderlich|nötig|notwendig)|"
    r"nyexaminerad|ingen erfarenhet|utan erfarenhet|nybörjare|första jobb|kick-?starta din karriär|"
    r"débutants? accepté|jeunes? diplômé|sans expérience|première expérience|"
    r"sin experiencia|recién (?:graduad|titulad|egresad)|primer empleo|principiantes?|"
    r"sem experiência|recém-formad|primeiro emprego|"
    r"senza esperienza|neolaureat|neodiplomat|prima esperienza|"
    r"geen ervaring|afgestudeerden?|\bstarters?\b|"
    r"bez doświadczenia|absolwent|młodszy|school leavers?|no (?:previous )?(?:experience|qualifications) (?:needed|required|necessary)|"
    r"nie wymagamy doświadczenia|brak wymaganego doświadczenia", re.I)
_ENTRY_HEAD = 1500


def early_career(profile):
    """True for someone with under two years of experience, or a current student with none recorded."""
    years = profile.get("years_experience")
    if isinstance(years, (int, float)) and not isinstance(years, bool):
        return float(years) < EARLY_YEARS
    return str((profile.get("background") or {}).get("student") or "").casefold() == "yes"


def entry_signal(title, description=""):
    """-> "entry" (the title or the top of the posting asks for a beginner), "senior" (the title is senior) or ""."""
    rank = occupations.seniority(title)
    if rank in (occupations.SENIOR, occupations.EXECUTIVE):
        return "senior"
    if rank == occupations.ENTRY or _ENTRY_TEXT.search(f"{title}\n{str(description or '')[:_ENTRY_HEAD]}"):
        return occupations.ENTRY
    return ""


_KIND_WORDS = re.compile(r"student[ -]?job|extra ?job|side ?job|summer job|casual|temp(?:orary)? (?:job|work)", re.I)


def kind_of_job(titles, vacancy):
    """-> the title you look for when it names a kind of job (a student job, a side job, part-time work ...) rather
    than an occupation and this posting is that kind of job by its employment type or the top of its text, else ''.
    A posting that states full-time work is not a part-time job whatever else it says."""
    title, kind = str(vacancy.get("title") or ""), str(vacancy.get("employment_type") or "")
    stated = boards.employment_kinds(title) | boards.employment_kinds(kind)
    head = stated | boards.employment_kinds(str(vacancy.get("description") or "")[:700])
    if "full-time" in stated:
        return ""
    for target in titles:
        wanted = boards.employment_kinds(target) | ({"part-time"} if _KIND_WORDS.search(target) else set())
        if _KIND_WORDS.search(target) and "student" in target.casefold():
            wanted |= {"working-student"}
        if wanted and (wanted & head or ("working-student" in head and "part-time" in wanted)):
            return target
    return ""


def senior_title(title):
    title = str(title or "")
    return bool(SENIOR.search(title)) and not _JUNIOR.search(title)


def _mentions(skill, text):
    return re.search(rf"(?<![\w+#]){re.escape(skill)}(?![\w+#])", text, re.I)


def _words(title):
    return set(re.findall(r"[^\W\d_]{2,}", occupations.clean_title(title).casefold()))


def _target(titles, title):
    """-> the title you are looking for that this title contains, as a phrase or with all its words."""
    have = _words(title)
    return next((t for t in titles if t.strip() and (_mentions(t.strip(), title) or
                                                     _words(t) and _words(t) <= have)), None)


_TEACHES = re.compile(r"\b(?:trainer(?:in)?|dozent(?:in)?|instructor|lecturer|tutor|coach|formateur|formatrice)\b", re.I)
def teaches_only(title, titles):
    """A trainer or lecturer post for someone who looks for no teaching work."""
    return bool(_TEACHES.search(str(title))) and bool(titles) and not any(_TEACHES.search(t) for t in titles)


_PLACED = frozenset(("working-student", "internship"))


_SHARE_OF = 6000  # characters of a posting read for the share: what the job is stands at the top


@functools.lru_cache(maxsize=2048)  # one search asks about the same posting several times
def _field_words(text):
    """-> {family: (how often its words occur, how many different ones)}."""
    # No family pattern can match across a line break, and the only anchor ("^chef") holds at the start of the text alone,
    # so each line is read once and remembered: postings of one company share their boilerplate lines.
    found = {name: [] for name in occupations.FAMILIES}
    for number, line in enumerate(text.split("\n")):
        if line.strip():
            for name, words in _line_words(line if number == 0 else "\n" + line):
                found[name].extend(words)
    return {name: (len(words), len(set(words))) for name, words in found.items()}


@functools.lru_cache(maxsize=30000)  # a line after the first carries its line break, which keeps "^" from matching in it
def _line_words(line):
    hits = []
    for name, pattern in occupations.FAMILIES.items():
        words = tuple(m.group(0).casefold() for m in pattern.finditer(line))
        if words:
            hits.append((name, words))
    return tuple(hits)


def field_share(text, mine):
    """Of the field words the posting uses, the share that belongs to your fields (0 when there are none either way)."""
    hits = _field_words(text[:_SHARE_OF])
    total = sum(count for count, _ in hits.values())
    return round(sum(hits[name][0] for name in mine) / total, 3) if total else 0.0


def kind_mismatch(vacancy, profile):
    """-> why the posting looks like another kind of job than your profile asks for, or "": a student job or internship
    you did not ask for, or no student job, internship or part-time named while you ask only for those."""
    wished = {str(x).casefold() for x in profile.get("employment_types", [])}
    if not wished:
        return ""
    kinds = (boards.employment_kinds(vacancy.get("title")) or boards.employment_kinds(vacancy.get("employment_type")))
    if kinds & _PLACED and not kinds & wished:
        return "a student job or internship, which your profile does not ask for"
    if wished & _PLACED and "full-time" not in wished and not kinds & (_PLACED | {"part-time"}):
        return "it names no student job, internship or part-time, which your profile asks for"
    stated = kinds & {"full-time", "part-time"}
    if stated and not stated & wished and not (kinds & {"temporary"} and "temporary" in wished):
        return f"{' / '.join(sorted(stated))} work; your profile lists {', '.join(sorted(wished))}"
    return ""


TRAINEE_FROM_YEARS = 3  # from this many years a trainee or entry-level title is a step down


def role_gap(title, profile, titles=()):
    """-> why the title names another place in the work than yours, or "". Never a reason to block or to ask."""
    theirs, wished = role_of(title), wanted_role(titles)
    years = profile.get("years_experience")
    if wished == PRACTITIONER and theirs == SUPPORT:
        return "a support role; the titles you look for are not"
    if wished == SUPPORT and theirs == PRACTITIONER:
        return "a role of the qualified practitioner; the titles you look for are support roles"
    if theirs == TRAINEE and wished != TRAINEE and years is not None and float(years) >= TRAINEE_FROM_YEARS:
        return f"a trainee or entry-level role; you have {float(years):g} years"
    return ""


# Not a particular job: an invitation to send an application, or a list to be kept on.
_OPEN_APPLICATION = re.compile(r"\b(?:unsolicited|speculative|spontaneous|open|general)\s+(?:job\s+)?applications?\b|"
                               r"initiativbewerbung|candidature\s+spontan|spontaan\s+solliciteren|open\s+sollicitatie|"
                               r"candidatura\s+(?:espont|spontan)|autocandidatura|spontanans\u00f6kan|\btalent\s+(?:pool|community)\b|"
                               r"\bexpression\s+of\s+interest\b", re.I)


def relevance(vacancy, profile, titles=()):
    """-> {"level": on|adjacent|unrelated|unknown, "score": 0-100, "reasons": [short strings],
    "seniority": entry|mid|senior|executive, "seniority_gap": years, "fields": [the posting's families], "share": 0-1,
    "other_kind": text or "", "role": support|practitioner|trainee|lead, "role_gap": text or ""}.

    "share" and "other_kind" only order the shortlist (shortlist.priority); they do not change the level."""
    title = str(vacancy.get("title") or "")
    text = f"{title}\n{vacancy.get('description') or ''}"
    mine, some = profile_families(profile, titles)
    mentioned = [s.strip() for s in profile.get("skills", []) if len(s.strip()) > 1 and _mentions(s.strip(), text)]
    specific = [s for s in mentioned if s.casefold() not in _GENERIC_SKILLS]
    wanted = _target(titles, title)
    if wanted and teaches_only(title, titles):
        wanted = None  # "Trainer for data analyst courses" teaches the job you look for; it is not that job
    stemmed = None if wanted else shares_stem(titles, title)

    theirs, source = occupations.families(title), "title"
    role = _ROLE_WORD.search(title)
    if not theirs:
        # a title without a field word: the text decides, and only when a field comes up in several ways (two are
        # enough for a title that only names a kind of role)
        counts = {name: different for name, (_, different) in _field_words(text).items()}
        best = max(counts.values(), default=0)
        needed = 2 if role else 3
        theirs, source = {name for name, n in counts.items() if n == best and n >= needed}, "posting"

    reasons = []
    if wanted:
        level = ON
        reasons.append(f"title you are looking for: {wanted}")
    elif stemmed:
        level = ON
        reasons.append(f"its title starts like one you look for: {stemmed}")
    elif role and mine and not theirs:
        level = ADJACENT
        reasons.append("a general role title; the posting names no field clearly")
    elif not mine or not theirs:
        level = ON if len(specific) >= 3 else ADJACENT if specific else UNKNOWN
        if level == UNKNOWN:
            reasons.append("your profile names no field" if not mine else "the field of this role is not recognised")
    else:
        shared, near = theirs & mine, theirs & (occupations.neighbours(mine) | some)
        if shared:
            level = ON
            reasons.append(f"{source} is in your field: {', '.join(sorted(shared)[:2])}")
        elif near:
            level = ADJACENT
            reasons.append(f"{source} is next to your field: {', '.join(sorted(near)[:2])}")
        elif len(specific) >= 3:
            level = ADJACENT
            reasons.append(f"other field ({', '.join(sorted(theirs)[:2])}), but it names several of your skills")
        else:
            level = UNRELATED
            reasons.append(f"{source} is in another field: {', '.join(sorted(theirs)[:2])}")
    early, signal = early_career(profile), entry_signal(title, vacancy.get("description"))
    kind_target = "" if wanted else kind_of_job(titles, vacancy)
    entry_degree = False
    if early and signal == occupations.ENTRY and level in (UNRELATED, UNKNOWN) and not wanted and not stemmed:
        starts = occupations.entry_families(mine | some)
        if theirs & starts and mine:
            level, entry_degree = ADJACENT, True
            reasons.insert(0, "an entry-level role that people with your studies are commonly hired into: "
                              + ", ".join(sorted(theirs & starts)[:2]))
    if kind_target:
        if level in (UNRELATED, UNKNOWN):
            level = ADJACENT
        reasons.insert(0, f"it is the kind of job you look for: {kind_target}")
    if early and signal == occupations.ENTRY:
        reasons.append("worded for people starting out; you have under two years of experience")
    other_kind = kind_mismatch(vacancy, profile)
    if mentioned:
        reasons.append("mentions " + ", ".join(mentioned[:5]))

    open_application = bool(_OPEN_APPLICATION.search(title))
    if open_application:
        reasons.insert(0, "an open application, not a particular job")
    score = {ON: 70, ADJACENT: 50, UNKNOWN: 40, UNRELATED: 10}[level] + min(len(specific), 5) * 5 + (5 if wanted else 0)
    gap = occupations.seniority_gap(title, occupations.years_for_seniority(profile))
    rank = occupations.seniority(title)
    if gap:
        reasons.append(f"{rank} title")
    if other_kind:
        reasons.append(other_kind)
    return {"open_application": open_application,  # and whether the field rests on the posting's text alone
            "from_text": source == "posting" and level == ON and not wanted and not stemmed,
            "level": level, "score": max(0, min(100, score)), "reasons": reasons, "seniority": rank,
            "seniority_gap": gap, "fields": sorted(theirs), "share": field_share(text, mine), "other_kind": other_kind,
            "role": role_of(title), "role_gap": role_gap(title, profile, titles), "title_match": bool(wanted or stemmed),
            # what the starting-out reading found; left out when there is none, so that other people's answers are unchanged
            **{k: v for k, v in (("entry", signal), ("early", early), ("entry_degree", entry_degree),
                                 ("kind_target", bool(kind_target))) if v}}
