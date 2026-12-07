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
    r"(?:experience|erfahrung)\b[^.;\d]{0,25}(\d{1,2})\s*\+?\s*(?:years?|jahre)", re.I)
# "Our firm has 25 years of experience" describes the employer
EMPLOYER_HISTORY = re.compile(r"^(?:we|our|the (?:company|firm|group))\b[^\d]{0,40}\b(?:have|has|bring|brings|with)\b", re.I)
ABOUT_APPLICANT = re.compile(r"\b(?:candidates?|applicants?|someone|you|looking for|seeking|seeks?|require\w*|need\w*|"
                             r"hir(?:e|ing))\b", re.I)


def _years_asked(sentence):
    """The years of experience a sentence asks of the applicant, or None."""
    for value, word in enumerate(NUMBER_WORDS, start=2):
        sentence = re.sub(rf"\b{word}\b(?=\s+(?:years?|yrs)\b)", str(value), sentence, flags=re.I)
    match = YEARS.search(sentence)
    if not match or (EMPLOYER_HISTORY.search(sentence) and not ABOUT_APPLICANT.search(sentence)):
        return None
    return int(next(g for g in match.groups() if g))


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


def _background(vacancy, profile):
    found = []
    have = float(profile.get("years_experience", 0))
    for sentence in sentences(vacancy.get("description", "")):
        asked = _years_asked(sentence)
        if asked is not None and asked > have + 1:
            kind = "note" if PREFERRED.search(sentence) else "review"
            found.append((kind, f'Experience asked: "{sentence[:160]}" (your profile: {have:g})'))
            break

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


def assess(vacancy, profile):
    """-> {"decision": ..., "reasons": [(severity, text)]}; severity: block | review | note."""
    text = f"{vacancy.get('title', '')}. {vacancy.get('description', '')}"
    levels = {language_key(k): str(v).lower() for k, v in profile.get("languages", {}).items()}
    reasons = (preferences.exclusions(vacancy, profile)
               + rules.language_reasons(text, levels)
               + _listed_languages(vacancy, levels)
               + _background(vacancy, profile)
               + location.reasons(vacancy, profile)
               + preferences.wishes(vacancy, profile)
               + preferences.own_rules(vacancy, profile))
    order = {"block": 0, "review": 1, "note": 2}
    reasons.sort(key=lambda r: order[r[0]])
    severities = {severity for severity, _ in reasons}
    decision = BLOCKED if "block" in severities else REVIEW if "review" in severities else ELIGIBLE
    return {"decision": decision, "reasons": reasons}
