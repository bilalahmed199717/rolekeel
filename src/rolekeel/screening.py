"""Deterministic eligibility screening. No language model is involved.

Every vacancy gets exactly one decision:

  BLOCKED    a stated requirement is demonstrably unmet, or you excluded it
  REVIEW     may be suitable, but a person has to check something
  ELIGIBLE   nothing in the rules stops it; what remains are notes

The same logic serves every market: wording rules are in `rules/`, places and permits in `location.py`, your wishes in
`preferences.py`. Unclear information is never treated as met and never treated as a blocker: it goes to REVIEW.
"""
import copy
import json
import re

from . import location, preferences, rules
from .rules import conditions, sections, stated
from .rules import experience as experience_rules
from .rules.common import PREFERRED, RANK, language_key, sentences
from .rules.english import classify_english  # noqa: F401  (part of the public interface)
from .rules.german import classify_german  # noqa: F401

BLOCKED, REVIEW, ELIGIBLE = "BLOCKED", "REVIEW", "ELIGIBLE"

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


def requirement_lines(text):
    """The sentences that stand under a "requirements" heading, until another heading takes over."""
    return sections.split(text)[0]


SENIOR_TITLE = re.compile(r"\b(?:senior|sr\.?|lead|principal|head of|director)\b", re.I)


def experience(vacancy, profile):
    """Your experience policy ([screening] in profile.toml): how many missing years are only a note, and whether a
    larger, plainly mandatory shortfall blocks. Every shortfall is shown."""
    policy = profile.get("screening", {})
    tolerance = float(policy.get("experience_tolerance_years", 1))
    have = float(profile.get("years_experience", 0))
    found = []
    for sentence, asked, mandatory in experience_rules.asked(vacancy, profile, have):
        if asked is None:
            found.append(("review", f'Several years of experience are asked: "{sentence[:160]}" (your profile: {have:g})'))
            continue
        text = f'Experience asked: "{sentence[:160]}" (your profile: {have:g})'
        if experience_rules.only_wished(sentence):
            if asked > have:
                found.append(("note", text))
        elif asked <= have:
            if asked >= 2 and experience_rules.foreign_field(sentence, profile):
                found.append(("review", f'Experience is asked in a field your profile does not show: "{sentence[:160]}"'))
        elif asked - have <= tolerance:
            found.append(("note", text))
        else:
            blocks = policy.get("experience_shortfall") == "block" and mandatory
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

    text = f"{vacancy.get('title', '')}\n{vacancy.get('description', '')}"
    found += (conditions.licence(text, profile) + conditions.study_field(text, profile)
              + conditions.missing_skills(text, profile))

    skills = {str(s).casefold() for s in profile.get("skills", [])}
    required = [str(s) for s in vacancy.get("required_skills", [])]
    missing = [s for s in required if s.casefold() not in skills]
    if missing:
        severity = "review" if len(missing) * 2 > len(required) else "note"
        found.append((severity, "Required skills not in your profile: " + ", ".join(missing)))
    return found


_SEEN = {}


def assess(vacancy, profile, extra=()):
    """The decision for one vacancy; the same input is only read once while the program runs (see `_assess`)."""
    key = json.dumps([vacancy, profile, list(extra)], sort_keys=True, default=str)
    found = _SEEN.get(key)
    if found is None:
        if len(_SEEN) >= 4000:
            _SEEN.clear()
        found = _SEEN[key] = _assess(vacancy, profile, extra)
    return copy.deepcopy(found)


def _assess(vacancy, profile, extra):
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
