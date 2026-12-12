"""Years of experience a posting asks of the applicant. The field they are asked in is read by `needs`."""
import functools
import re

from . import document
from .common import PREFERRED, wished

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
# "Founded by two PhDs", "Acme is a bootstrapped company with $2M ARR": the employer introducing itself
_SELF_PORTRAIT = re.compile(
    r"\b(?:founded|started|backed)\s+by\b|\bbootstrapped\b|[$€£]\s?\d+(?:\.\d+)?\s?[mbk]\+?\s+(?:arr|in funding)\b|"
    r"\bwe are\b[^.;]{0,60}\b(?:professionals|employees|colleagues|people strong)\b|"
    r"^\W*(?!you\b|du\b|sie\b)[\w&.-]+(?:\s+[\w&.-]+){0,3}\s+(?:is|ist)\s+(?:a|an|the|ein\w*|der|die|das)\s+[^.;:]{0,60}?"
    r"\b(?:company|startup|start-up|firm|agency|platform|provider|manufacturer|unternehmen|agentur|anbieter|hersteller)\b",
    re.I)
# "Apply now as ...": an invitation, which only repeats the title
_INVITATION = re.compile(r"\bbewirb(?:\s+dich)?\b|\bbewerben sie sich\b|\bapply (?:now|today)\b", re.I)


@functools.lru_cache(maxsize=60000)
def not_about_you(sentence):
    """True for a sentence that asks nothing of the applicant: the employer's own story, or an invitation to apply."""
    return bool(_INVITATION.search(sentence)
                or _SELF_PORTRAIT.search(sentence) and not ABOUT_APPLICANT.search(sentence))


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


_DASH = re.compile("[–—]")
_VALUES = {word: value for words in (NUMBER_WORDS, GERMAN_WORDS) for value, word in enumerate(words, start=2)}
_WORDS = re.compile(rf"\b({'|'.join(_VALUES)})\b(?=\s+{_UNIT}\b)", re.I)


def normalise(sentence):
    sentence = _DASH.sub("-", sentence)  # "3–5 years"
    return _WORDS.sub(lambda m: str(_VALUES[m.group(1).lower()]), sentence)


@functools.lru_cache(maxsize=20000)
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
    return wished(before if years_asked(before) is not None else sentence)


@functools.lru_cache(maxsize=4000)
def asked(description):
    """-> ((sentence, years or None, blocks_if_policy_says_so), ...) for every sentence that asks for experience."""
    found = []
    for sentence, section in document.parse(description):
        if section == document.BENEFITS:
            continue
        if not_about_you(sentence):
            continue
        wished_here = section == document.PREFERRED_SECTION
        years = years_asked(sentence)
        if years is None:
            if SEVERAL.search(sentence) and not PREFERRED.search(sentence) and not wished_here \
                    and not (EMPLOYER_HISTORY.search(sentence) and not ABOUT_APPLICANT.search(sentence)):
                found.append((sentence, None, False))
            continue
        optional = wished_here or only_wished(sentence)
        listed = section in (document.REQUIREMENTS, document.CONDITIONS)
        mandatory = None if optional else bool(MANDATORY.search(sentence) or listed)  # None: only wished
        found.append((sentence, years, mandatory))
    return tuple(found)
