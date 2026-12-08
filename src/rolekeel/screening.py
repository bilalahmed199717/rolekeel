"""Deterministic eligibility screening. No language model is involved.

Every vacancy gets exactly one decision:

  BLOCKED    a stated requirement is demonstrably unmet, or you excluded it
  REVIEW     may be suitable, but a person has to check something
  ELIGIBLE   nothing in the rules stops it; what remains are notes

The same logic serves every market: wording rules are in `rules/`, places and permits in `location.py`, your wishes in
`preferences.py`. Unclear information is never treated as met and never treated as a blocker: it goes to REVIEW.
"""
import re

from . import location, preferences, rules
from .rules import stated
from .rules.common import PREFERRED, RANK, language_key, sentences
from .rules.english import classify_english  # noqa: F401  (part of the public interface)
from .rules.german import classify_german  # noqa: F401

BLOCKED, REVIEW, ELIGIBLE = "BLOCKED", "REVIEW", "ELIGIBLE"

NUMBER_WORDS = ("two", "three", "four", "five", "six", "seven", "eight", "nine", "ten")
YEARS = re.compile(
    r"(\d{1,2})\s*\+\s*(?:years?|yrs|jahre\w*)\b(?!\s+(?:old|of age))|"
    r"\bminimum\s+(?:of\s+)?(\d{1,2})\s+(?:years?|yrs)\b(?!\s+(?:old|of age))|"
    r"(\d{1,2})\s*\+?\s*(?:-\s*\d{1,2}\s*)?(?:years?|yrs|jahre\w*)\b[^.;]{0,50}(?:experience|erfahrung|required)|"
    r"(?:mindestens|min\.?|at least)\s+(\d{1,2})\s+(?:years?|jahre\w*)\b(?!\s+(?:old|of age))|"
    r"(?:experience|erfahrung)\b[^.;\d]{0,25}(\d{1,2})\s*\+?\s*(?:years?|jahre)|"
    r"(\d{1,2})\s*-\s*\d{1,2}\s*\+?\s*(?:years?|yrs|jahre\w*)\s+(?:in|as|of|als)\b(?!\s+(?:a\s+row|age|business))|"
    r"\bexp(?:erience)?\s*:\s*(\d{1,2})\s*(?:-\s*\d{1,2}\s*)?\+?\s*(?:years?|yrs)\b", re.I)
# "Our firm has 25 years of experience" describes the employer
EMPLOYER_HISTORY = re.compile(r"^(?:we|our|the (?:company|firm|group))\b[^\d]{0,40}\b(?:have|has|bring|brings|with)\b", re.I)
ABOUT_APPLICANT = re.compile(r"\b(?:candidates?|applicants?|someone|you|looking for|seeking|seeks?|require\w*|need\w*|"
                             r"hir(?:e|ing))\b", re.I)


def _years_asked(sentence):
    """The years of experience a sentence asks of the applicant, or None."""
    sentence = re.sub("[–—]", "-", sentence)  # "3–5 years"
    for value, word in enumerate(NUMBER_WORDS, start=2):
        sentence = re.sub(rf"\b{word}\b(?=\s+(?:years?|yrs)\b)", str(value), sentence, flags=re.I)
    match = YEARS.search(sentence)
    if not match or (EMPLOYER_HISTORY.search(sentence) and not ABOUT_APPLICANT.search(sentence)):
        return None
    return int(next(g for g in match.groups() if g))


_QUALIFIER = re.compile(r"[,;(]\s*(?:ideally|preferably|idealerweise|vorzugsweise|bevorzugt)\b.*", re.I)


def _only_wished(sentence):
    """"5 years, ideally in retail" asks for five years; only the field is a wish."""
    before = _QUALIFIER.sub("", sentence)
    return bool(PREFERRED.search(before if _years_asked(before) is not None else sentence))


def _listed_languages(vacancy, levels):
    """Languages written into the vacancy file itself, in any language."""
    found = []
    for name, needed in (vacancy.get("required_languages") or {}).items():
        mine, needed = levels.get(language_key(name), "none"), str(needed).lower()
        if mine == "none":
            severity = "block" if levels else "review"
            found.append((severity, f"{name.title()} {needed.upper()} is required and your profile has none."))
        elif RANK[mine] < RANK[needed]:
            found.append(("review", f"{name.title()} {needed.upper()} is required; your profile says {mine.upper()}."))
    return found


_REQUIREMENTS = re.compile(
    r"^\W*(?:(?:minimum|minimal|basic|required|key)\s+)?(?:requirements?|qualifications)\b|^\W*must[- ]haves?\b|"
    r"^\W*you might be a (?:good|great) fit|^\W*you are\s*:|^\W*(?:deine |ihre )?qualifikation|"
    r"^\W*(?:what you(?:'|’|´)?(?:ll)?\s*(?:bring|need|have)|what we(?:'|’)?(?:re| are)\s+looking for|who you are|about you|"
    r"your (?:profile|skills|experience)|you (?:have|bring|should have)|(?:dein|ihr) profil|das bringst du mit|"
    r"das bringen sie mit|anforderungen|was du mitbringst|wir erwarten)\b", re.I)
_NOT_REQUIREMENTS = re.compile(
    r"^\W*(?:nice[- ]to[- ]haves?|preferred|bonus|good to have|a plus|what we offer|we offer|benefits|perks|why |"
    r"about (?:us|the company|the team)|what you(?:'|’)?ll do|your (?:tasks|responsibilities)|responsibilities|"
    r"(?:deine|ihre) aufgaben|wir bieten|das bieten wir|unser angebot)", re.I)


def requirement_lines(text):
    """The sentences that stand under a "requirements" heading, until another heading takes over."""
    inside, found = False, set()
    for line in str(text or "").split("\n"):
        heading = len(line.strip()) <= 70
        if heading and _NOT_REQUIREMENTS.search(line):
            inside = False
        elif heading and _REQUIREMENTS.search(line):
            inside = True
        elif inside:
            found.update(sentences(line))
    return found


MANDATORY_YEARS = re.compile(r"\b(?:at least|minimum|min\.|must|required|requires?|mindestens)\b", re.I)
SENIOR_TITLE = re.compile(r"\b(?:senior|sr\.?|lead|principal|head of|director)\b", re.I)


def experience(vacancy, profile):
    """Your experience policy ([screening] in profile.toml): how many missing years are only a note, and whether a
    larger, plainly mandatory shortfall blocks. Every shortfall is shown."""
    policy = profile.get("screening", {})
    tolerance = float(policy.get("experience_tolerance_years", 1))
    have = float(profile.get("years_experience", 0))
    found = []
    listed = requirement_lines(vacancy.get("description", ""))
    for sentence in sentences(vacancy.get("description", "")):
        asked = _years_asked(sentence)
        if asked is None or asked <= have:
            continue
        text = f'Experience asked: "{sentence[:160]}" (your profile: {have:g})'
        if _only_wished(sentence) or asked - have <= tolerance:
            found.append(("note", text))
            continue
        blocks = policy.get("experience_shortfall") == "block" and (MANDATORY_YEARS.search(sentence) or sentence in listed)
        found.append(("block" if blocks else "review", text))
    if found:
        return [min(found, key=lambda item: ("block", "review", "note").index(item[0]))]
    if SENIOR_TITLE.search(str(vacancy.get("title") or "")) and have < 3:
        return [("review", f"The title suggests a senior role; your profile has {have:g} year(s).")]
    return []


def _background(vacancy, profile):
    found = experience(vacancy, profile)

    held = {str(q).casefold() for q in profile.get("qualifications", [])}
    missing = [q for q in vacancy.get("required_qualifications", []) if q.casefold() not in held]
    if missing:
        found.append(("review", "Required qualifications not in your profile: " + ", ".join(missing)))

    skills = {str(s).casefold() for s in profile.get("skills", [])}
    required = [str(s) for s in vacancy.get("required_skills", [])]
    missing = [s for s in required if s.casefold() not in skills]
    if missing:
        severity = "review" if len(missing) * 2 > len(required) else "note"
        found.append((severity, "Required skills not in your profile: " + ", ".join(missing)))
    return found


def assess(vacancy, profile, extra=()):
    """-> {"decision": ..., "reasons": [(severity, text)]}; severity: block | review | note.

    `extra` are further findings, for example requirements a model quoted from the posting (notes): whatever they say,
    they can never block."""
    text = f"{vacancy.get('title', '')}. {vacancy.get('description', '')}"
    levels = {language_key(k): str(v).lower() for k, v in profile.get("languages", {}).items()}
    reasons = (preferences.exclusions(vacancy, profile)
               + rules.language_reasons(text, levels)
               + _listed_languages(vacancy, levels)
               + _background(vacancy, profile)
               + location.reasons(vacancy, profile)
               + preferences.wishes(vacancy, profile)
               + preferences.own_rules(vacancy, profile)
               + stated.reasons(vacancy, profile)
               + [("review" if severity == "block" else severity, text) for severity, text in extra])
    order = {"block": 0, "review": 1, "note": 2}
    reasons.sort(key=lambda r: order[r[0]])
    severities = {severity for severity, _ in reasons}
    decision = BLOCKED if "block" in severities else REVIEW if "review" in severities else ELIGIBLE
    return {"decision": decision, "reasons": reasons}
