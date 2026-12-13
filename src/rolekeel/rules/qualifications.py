"""Degrees and diplomas of any country on one scale.

The common scale is ISCED 2011 (the UNESCO classification the EQF levels line up with for higher education):

    8 doctorate    7 master's or long first degree    6 bachelor's    5 short-cycle tertiary (associate, HND, BTS)
    4 post-secondary or vocational (apprenticeship, MBO 4)    3 upper secondary (school-leaving certificate)

`isced(text)` is the highest level a qualification text names, or None when nothing in it is known. None means
"unknown", never "none": an unfamiliar qualification is a question for the person, not a missing degree.

The table is data. Add a country's names with `register(entries)` (a list of (regular expression, ISCED level)) or put
them in a language pack (`degrees`, see docs/ADDING_A_LANGUAGE.md). The mapping of a national degree to a level is a
rough, common-sense one: where a system is ambiguous the entry takes the level most employers mean by the name.
"""
import functools
import re

DOCTORATE, MASTER, BACHELOR, VOCATIONAL, SCHOOL = 8, 7, 6, 5, 3
NAMES = {8: "doctorate", 7: "master", 6: "bachelor", 5: "vocational", 4: "vocational", 3: "school"}

# (pattern, ISCED level). Ordered nowhere in particular: the highest level named wins. Words are matched case-blind.
# A dotted abbreviation is written with the dots optional ("b\.?sc").
_BASE = [
    # doctorates and their regional equivalents
    (r"ph\.?\s?d\b|d\.?\s?phil\b|doctorate|doctoral|doctor of\b|\bd\.?\s?sc\b|\bhabilitation\b|\bdr\.?\s?hab\b|"
     r"candidate of sciences|kandidat nauk|doktor nauk|\bdba\b|\bengd\b", 8),
    # master's level, first-cycle long degrees and postgraduate diplomas
    (r"(?<!scrum )(?<!project )\bmaster(?:['’]?s)?\b(?!\s+(?:data|class|chef|plumber|craftsman|scrum|of ceremonies))|\bm\.?\s?sc\b|\bm\.?\s?eng\b|"
     r"\bm\.?\s?tech\b|\bmba\b|\bpgdm\b|\bpgdbm\b|\bmca\b|\bm\.?\s?com\b|\bm\.?\s?phil\b|\bll\.?\s?m\b|\bmpa\b|\bmph\b|\bmfa\b|"
     r"(?-i:\bMEd\b)|\bm(?:\.\s?|\s)ed\b|\bm\.?\s?res\b|\bm\.?a\.?(?=\s+(?:in|of)\b)|\bm\.?\s?s\.?(?=\s+in\b)|\bmbbs\b|\bpost[- ]?graduate\b|"
     r"\bgraduate (?:diploma|certificate)\b|\bstaatsexamen\b|\bmagister\b|\bdiplom(?:-?ingenieur|-?informatiker|-?kauf\w+)?\b"
     r"(?!\s*\(fh\))(?!\s+(?:of|in)\s+(?:higher|engineering technology))|\bdipl\.?-?\s?ing\.?(?!\s*\(fh\))|"
     r"\bintegrated master\b|\bcivilingenj\w+|\bmagisterexamen\b|\bm\.?\s?arch\b", 7),
    (r"\bdiplom\s*\(fh\)|\bfh-diplom|\bdipl\.?-?\s?ing\.?\s*\(fh\)|\bbachelor(?:['’]?s)?\b|\bb\.?\s?sc\b|\bb\.?\s?eng\b|"
     r"\bb\.?\s?e\.?(?=\s+(?:in|\())|\bb\.?\s?tech\b|\bb\.?\s?com\b|\bbba\b|\bbca\b|\bllb\b|\bb\.?\s?ed\b|\bb\.?\s?arch\b|"
     r"\bbaccalaur[ée]at\s+(?:en|[èe]s|universitaire|sp[ée]cialis[ée])\b|\bbaccalaureate degree\b|"
     r"\bb\.?\s?a\.?(?=\s+(?:in|of|\())|\bb\.?\s?s\.?(?=\s+(?:in|of|\())|\bundergraduate\b|\bhonou?rs degree\b", 6),
    (r"\bdegree\b(?=\s+(?:in|of)\b)|\bgraduat(?:e|ion)\b(?!\s+(?:diploma|certificate))", 6, "weak"),
    (r"\bassociate(?:['’]s)? degree\b|\bfoundation degree\b|\bhnd\b|\bhigher national diploma\b|\badvanced diploma\b|"
     r"\bdiploma in engineering\b|\bpolytechnic diploma\b|\bstaatlich geprüfte[rn]? techniker|\btechnikerabschluss|"
     r"\bmeister(?:brief|prüfung)?\b|\bfachwirt\b|\bshort[- ]cycle\b", 5),
    (r"\bhnc\b|\bapprentice(?:ship)?\b|\bausbildung\b|\bberufsausbildung\b|\bberufsabschluss\b|\bvocational (?:diploma|training|qualification)\b|"
     r"\bnvq\b|\bcertificate (?:iv|iii) in\b|\btrade (?:certificate|qualification)\b|\bfachausbildung\b", 4),
    (r"\ba[- ]levels?\b|\babitur\b|\bhigh school (?:diploma|graduate)\b|\bgcses?\b|\bschool[- ]leaving (?:certificate|qualification)|\bsecondary school\b|\bbaccalaur\w+|"
     r"\bhsc\b|\bssc\b|\bintermediate\b(?=\s*(?:\(|certificate|\bf\.?sc\b))|\bf\.?\s?sc\b|\bmatric(?:ulation)?\b|\bged\b", 3),
]
_extra = []  # entries added by language packs and by `register`
# a generic phrase ("degree in", "wykształcenie wyższe") names a level only when no named degree stands beside it, so that
# "master's degree in" is one level and not two. Entries with a third element "weak" are of this kind.


@functools.lru_cache(maxsize=1)
def _compiled():
    return tuple((re.compile(entry[0], re.I | re.U), entry[1]) for entry in [*_BASE, *_extra])





_LEVEL_WORDS = re.compile(
    r"\b(eqf|isced|rqf|fheq|nqf|aqf)\s*(?:level\s*)?([1-9]|10)\b", re.I)
# the framework's number is rewritten to ISCED: the European and British ones agree from level 4 to 8 for degrees
_AQF = {5: 5, 6: 5, 7: 6, 8: 6, 9: 7, 10: 8}
_BAC_PLUS = re.compile(r"\bbac\s*\+\s*(\d)\b", re.I)


def register(entries):
    """Add (regular expression, ISCED level) pairs, e.g. register([(r"\\bgrado\\b", 6)]). Language packs do this."""
    for entry in entries:
        entry = (entry[0], int(entry[1]), *entry[2:])
        if entry not in _extra:
            _extra.append(entry)
    _compiled.cache_clear()
    isced.cache_clear()


def _bac_plus(years):
    # Bac+2 short cycle, +3 and +4 bachelor-level (licence, maitrise), +5 master, +8 doctorate
    return 8 if years >= 8 else 7 if years >= 5 else 6 if years >= 3 else 5 if years == 2 else 3


@functools.lru_cache(maxsize=4000)
def isced(text):
    """The highest ISCED level a qualification text names, or None when it names none that is known."""
    text = str(text or "")
    found = []
    for match in _LEVEL_WORDS.finditer(text):
        framework, number = match.group(1).lower(), int(match.group(2))
        level = _AQF.get(number) if framework == "aqf" else number if 3 <= number <= 8 else None
        if level:
            found.append(level)
    found += [_bac_plus(int(m.group(1))) for m in _BAC_PLUS.finditer(text)]
    found += [level for pattern, level in _compiled() if pattern.search(text)]
    return max(found) if found else None


def level_name(level):
    """"doctorate", "master", "bachelor", "vocational" or "school" for an ISCED level; None below school."""
    if level is None:
        return None
    return NAMES.get(level) or ("doctorate" if level >= 8 else "school" if level >= 3 else None)


def levels_named(text):
    """Every distinct level class a text names, highest first: "Licence ou Master" -> ["master", "bachelor"]."""
    text = str(text or "")
    strong, weak = set(), set()
    for (pattern, level), entry in zip(_compiled(), [*_BASE, *_extra]):
        if pattern.search(text):
            (weak if len(entry) > 2 else strong).add(level)
    found = strong or weak
    found = found | {_bac_plus(int(m.group(1))) for m in _BAC_PLUS.finditer(text)}
    named = {level_name(level) for level in found if level and level >= 4}
    if not named and 3 in found:  # a school-leaving certificate (baccalauréat, bachillerato, Abitur) asked on its own
        named = {"school"}
    return [name for name in ("doctorate", "master", "bachelor", "vocational", "school") if name in named]


def recognised(texts):
    """-> (highest ISCED level among the qualifications, whether every one of them was recognised)."""
    levels = [isced(text) for text in texts if str(text).strip()]
    known = [level for level in levels if level is not None]
    return (max(known) if known else None), all(level is not None for level in levels)


def first_match(text):
    """The earliest place in the text where a degree of level 4 or more is named (a regular-expression match), or None."""
    text = str(text or "")
    found = [m for pattern, level in _compiled() if level >= 4 for m in [pattern.search(text)] if m]
    found += list(_BAC_PLUS.finditer(text)) and [_BAC_PLUS.search(text)]
    return min(found, key=lambda m: m.start(), default=None)
