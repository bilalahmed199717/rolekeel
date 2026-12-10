"""Years of experience a posting asks of the applicant, and in what field."""
import re

from .. import relevance
from . import sections
from .common import PREFERRED, sentences

NUMBER_WORDS = ("two", "three", "four", "five", "six", "seven", "eight", "nine", "ten")
GERMAN_WORDS = ("zwei", "drei", "vier", "fünf", "sechs", "sieben", "acht", "neun", "zehn")
_UNIT = r"(?:years?|yrs|jahr\w*)"
YEARS = re.compile(
    r"(\d{1,2})\s*\+\s*(?:years?|yrs|jahre\w*)\b(?!\s+(?:old|of age))|"
    r"\b(?:minimum|min\.?)\s+(?:of\s+)?(\d{1,2})\s*\+?\s+(?:years?|yrs)\b(?!\s+(?:old|of age))|"
    r"(\d{1,2})\s*\+?\s*(?:-\s*\d{1,2}\s*)?(?:years?|yrs|jahre\w*)\b[^.;]{0,50}(?:experience|erfahrung|required)|"
    r"(?:mindestens|mind\.|min\.?|at least)\s+(\d{1,2})\s+(?:years?|jahre\w*)\b(?!\s+(?:old|of age))|"
    r"(?:experience|erfahrung)\b[^.;\d]{0,25}(\d{1,2})\s*\+?\s*(?:years?|jahre)|"
    r"(\d{1,2})\s*-\s*\d{1,2}\s*\+?\s*(?:years?|yrs|jahre\w*)\s+(?:in|as|of|als)\b(?!\s+(?:a\s+row|age|business))|"
    r"\bexp(?:erience)?\s*:\s*(\d{1,2})\s*(?:-\s*\d{1,2}\s*)?\+?\s*(?:years?|yrs)\b", re.I)
# "Our firm has 25 years of experience" describes the employer
EMPLOYER_HISTORY = re.compile(
    r"^\W*(?:we|our|the (?:company|firm|group)|wir|unser\w*|seit)\b[^\d]{0,200}?\b(?:have|has|bring|brings|with|"
    r"haben|bringen|verbinden|blicken|seit|über|mehr als)\b", re.I)
# "on average 11 years per consultant": the staff, not the applicant
_STAFF_AVERAGE = re.compile(r"\b(?:durchschnittlich|im schnitt|on average)\b|\bpro (?:consultant|berater|mitarbeiter)", re.I)
# "licence held for at least 4 years" counts years of driving
_LICENCE_AGE = re.compile(r"führerschein|fahrerlaubnis|driving licen[cs]e|driver'?s licen[cs]e", re.I)
ABOUT_APPLICANT = re.compile(r"\b(?:candidates?|applicants?|someone|you|looking for|seeking|seeks?|require\w*|need\w*|"
                             r"hir(?:e|ing)|du|dich|dein\w*|bewerber\w*)\b", re.I)
_QUALIFIER = re.compile(r"[,;(]\s*(?:ideally|preferably|idealerweise|vorzugsweise|bevorzugt)\b.*", re.I)
MANDATORY = re.compile(r"\b(?:at least|minimum|min\b|must|required|requires?|mindestens|mind\.|you have|you bring|du hast|"
                       r"du bringst|du verfügst|sie haben|sie bringen|sie verfügen|bringen sie)|\d\s*\+\s*(?:years?|yrs|jahre)|\bexp(?:erience)?\s*:", re.I)
# no number, but clearly more than a start
SEVERAL = re.compile(r"\b(?:several|multiple|many)\s+years\b|\bmehrjährig\w*|\blangjährig\w*|\bextensive\s+"
                     r"(?:\w+\s+){0,2}experience\b|\bfundierte\s+berufserfahrung", re.I)


def normalise(sentence):
    sentence = re.sub("[–—]", "-", sentence)  # "3–5 years"
    for words in (NUMBER_WORDS, GERMAN_WORDS):
        for value, word in enumerate(words, start=2):
            sentence = re.sub(rf"\b{word}\b(?=\s+{_UNIT}\b)", str(value), sentence, flags=re.I)
    return sentence


def years_asked(sentence):
    """The years of experience a sentence asks of the applicant, or None."""
    sentence = normalise(sentence)
    match = YEARS.search(sentence)
    if not match or (EMPLOYER_HISTORY.search(sentence) and not ABOUT_APPLICANT.search(sentence)):
        return None
    if _STAFF_AVERAGE.search(sentence) or _LICENCE_AGE.search(sentence) and not re.search(r"experience|erfahrung", sentence, re.I):
        return None
    years = int(next(g for g in match.groups() if g))
    return years if years <= 20 else None  # "over 45 years of experience" is a company, not an applicant


def only_wished(sentence):
    """"5 years, ideally in retail" asks for five years; only the field is a wish."""
    before = _QUALIFIER.sub("", sentence)
    return bool(PREFERRED.search(before if years_asked(before) is not None else sentence))


# the field named after the number: "3 years of experience in payroll", "2+ years as a Data Engineer"
_FIELD = re.compile(r"(?:years?['’]?|yrs|jahre[n]?)\s+(?:of\s+)?(?P<before>(?:[\w+#]+[- ]){0,4}?(?=experience|erfahrung))?"
                    r"(?:(?:experience|erfahrung)\s*)?"
                    r"(?:(?:in|as|with|of|als|im bereich|in der|in a|in an|as a|as an)\s+)?(?P<after>[^.;:()]{0,80})", re.I)
_GENERIC = frozenset("""a an the in of as with and or to for on at is are be you your our experience experienced erfahrung
professional relevant related similar field fields role roles position environment working work hands hands-on proven
commercial practical industry industrial full time preferably required minimum plus least more than years year strong
solid prior previous first area areas bereich berufserfahrung praktische einschlägige vergleichbaren vergleichbarer
position expected desired needed der die das und oder in im bei mit von einer einem eines ein eine you'll have""".split())
_PROGRAMMING = {"python", "java", "javascript", "typescript", "c++", "c#", "go", "rust", "php"}


def _stems(text):
    return {w[:6] for w in re.findall(r"[a-zäöüß+#]{2,}", str(text).lower()) if w not in _GENERIC}


def foreign_field(sentence, profile):
    """True when the years are asked in a named field that nothing in your profile resembles."""
    match = _FIELD.search(normalise(sentence))
    if not match:
        return False
    field = _stems(f"{match.group('before') or ''} {match.group('after')}")
    if not field:
        return False
    listed = " ".join(map(str, [*profile.get("skills", []), *profile.get("qualifications", [])])).lower()
    known = _stems(listed)
    if _PROGRAMMING & {str(s).lower() for s in profile.get("skills", [])}:
        known |= _stems("software development developer programming engineering coding computer backend frontend")
    # "writing" is covered by a listed "copywriting"
    return not field & known and not any(len(word) >= 6 and word in listed for word in field)


# "experience in plant engineering", with no number
_IN_FIELD = re.compile(r"(?:erfahrung(?:en)?|experience)\s+(?:(?:im bereich|im|in der|in einem|in einer|in a|in an|in the|"
                       r"in|als|as a|as an)\s+)(?P<field>[^.;:()]{3,90})", re.I)
_FIRST_STEPS = re.compile(r"\b(?:first|initial|some|any|basic|erste\w*|grundlegende|idealerweise|gern\w*)\b", re.I)


def other_field(vacancy, profile):
    """Requirement sentences that ask for experience in a field far from yours, without saying how many years."""
    mine = relevance.own_fields(profile)
    if not mine:
        return []
    mine = mine | relevance.related(mine)
    listed, wished = sections.split(vacancy.get("description", ""))
    held = [str(s).strip().lower() for s in profile.get("skills", []) if len(str(s).strip()) > 2]
    found = []
    for sentence in sentences(vacancy.get("description", "")):
        if (sentence not in listed or sentence in wished or years_asked(sentence) is not None
                or PREFERRED.search(sentence) or _FIRST_STEPS.search(sentence)):
            continue
        match = _IN_FIELD.search(sentence)
        if not match or any(s in match.group("field").lower() for s in held):
            continue
        theirs = relevance.fields_of(match.group("field"))
        if theirs and not theirs & mine:
            found.append(sentence)
    return found


def asked(vacancy, profile, have):
    """-> [(sentence, years or None, blocks_if_policy_says_so)] for every sentence that asks for experience."""
    text = vacancy.get("description", "")
    listed, wished = sections.split(text)
    found = []
    for sentence in sentences(text):
        years = years_asked(sentence)
        if years is None:
            if SEVERAL.search(sentence) and not PREFERRED.search(sentence) and sentence not in wished \
                    and not (EMPLOYER_HISTORY.search(sentence) and not ABOUT_APPLICANT.search(sentence)):
                found.append((sentence, None, False))
            continue
        optional = sentence in wished or only_wished(sentence)
        mandatory = not optional and bool(MANDATORY.search(sentence) or sentence in listed)
        found.append((sentence, years, mandatory))
    return found
