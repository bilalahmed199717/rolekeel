"""Is a vacancy close to what you do? Separate from eligibility, and never a reason to block or to ask.

The occupation families of a posting come from its title (from its text only when the title names none); yours come
from your qualifications, studies, experience, skills and the titles you are looking for (`occupations`). The level
orders the shortlist: "on", "adjacent" (a neighbouring family, or one you have under a year in), "unrelated", or
"unknown" when either side says too little. A word that is not listed makes the answer "unknown", not "unrelated".
How senior the title is, is a separate answer ("seniority", "seniority_gap") and does not change the level.
"""
import re

from . import occupations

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
SENIOR = re.compile(r"\b(?:senior|sr\.?|staff|lead|principal|head of|director|manager(?:in)? of)\b|"
                    r"(?<!beg)(?<!halb)leiter(?:in)?\b|\bleitung\b|teamlead", re.I)
_JUNIOR = re.compile(r"junior|trainee|werkstudent|working student|praktik|\bintern(?:ship)?\b|assist|studentische|"
                     r"ausbildung|apprentice|graduate|entry[- ]level", re.I)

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


def relevance(vacancy, profile, titles=()):
    """-> {"level": on|adjacent|unrelated|unknown, "score": 0-100, "reasons": [short strings],
    "seniority": entry|mid|senior|executive, "seniority_gap": years}."""
    title = str(vacancy.get("title") or "")
    text = f"{title}\n{vacancy.get('description') or ''}"
    mine, some = profile_families(profile, titles)
    mentioned = [s.strip() for s in profile.get("skills", []) if len(s.strip()) > 1 and _mentions(s.strip(), text)]
    specific = [s for s in mentioned if s.casefold() not in _GENERIC_SKILLS]
    wanted = _target(titles, title)

    theirs, source = occupations.families(title), "title"
    role = _ROLE_WORD.search(title)
    if not theirs:
        # a title without a field word: the text decides, and only when a field comes up in several ways (two are
        # enough for a title that only names a kind of role)
        counts = {name: len({m.group(0).casefold() for m in pattern.finditer(text)})
                  for name, pattern in occupations.FAMILIES.items()}
        best = max(counts.values(), default=0)
        needed = 2 if role else 3
        theirs, source = {name for name, n in counts.items() if n == best and n >= needed}, "posting"

    reasons = []
    if wanted:
        level = ON
        reasons.append(f"title you are looking for: {wanted}")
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
    if mentioned:
        reasons.append("mentions " + ", ".join(mentioned[:5]))

    score = {ON: 70, ADJACENT: 50, UNKNOWN: 40, UNRELATED: 10}[level] + min(len(specific), 5) * 5 + (5 if wanted else 0)
    gap = occupations.seniority_gap(title, profile.get("years_experience"))
    rank = occupations.seniority(title)
    if gap:
        reasons.append(f"{rank} title")
    return {"level": level, "score": max(0, min(100, score)), "reasons": reasons, "seniority": rank,
            "seniority_gap": gap}
