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

from . import location, preferences, relevance, rules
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


POLICIES = ("flexible", "balanced", "strict")


def policy_of(profile):
    """[screening] policy; "balanced" unless said. The older experience_shortfall = "block" means "strict"."""
    table = profile.get("screening", {})
    chosen = str(table.get("policy") or "").lower()
    if chosen in POLICIES:
        return chosen
    return "strict" if str(table.get("experience_shortfall", "")).lower() == "block" else "balanced"


def _experience(vacancy, profile):
    """-> (findings, years short beyond your tolerance).

    A confirmed, plainly mandatory, larger gap: flexible notes it, balanced asks you, strict blocks. Where the posting
    is not plain about it, or your profile does not say how many years you have, no policy blocks. `flexible` turns
    every experience question into a note. No other rule depends on the policy."""
    policy = policy_of(profile)
    question = "note" if policy == "flexible" else "review"
    tolerance = float(profile.get("screening", {}).get("experience_tolerance_years", 1))
    known = profile.get("years_experience") is not None
    have = float(profile.get("years_experience") or 0)
    yours = f"(your profile: {have:g})" if known else "(your profile does not say how many years you have)"
    found, gap = [], 0.0
    wished = sections.split(vacancy.get("description", ""))[1]
    for sentence, asked, mandatory in experience_rules.asked(vacancy, profile, have):
        if asked is None:
            found.append((question, f'Several years of experience are asked: "{sentence[:160]}" {yours}'))
            continue
        text = f'Experience asked: "{sentence[:160]}" {yours}'
        if sentence in wished or experience_rules.only_wished(sentence):
            if not known or asked > have:
                found.append(("note", text))
        elif not known:
            found.append((question, text))
        elif asked <= have:
            if asked >= 2 and experience_rules.foreign_field(sentence, profile):
                found.append((question, f'Experience is asked in a field your profile does not show: "{sentence[:160]}"'))
        elif asked - have <= tolerance:
            found.append(("note", text))
        else:
            gap = max(gap, asked - have)
            found.append(("block" if policy == "strict" and mandatory else question, text))
    for sentence in experience_rules.other_field(vacancy, profile):
        found.append((question, f'Experience is asked in a field your profile does not show: "{sentence[:160]}"'))
    if not found and relevance.senior_title(vacancy.get("title")) and known and have < 3:
        found = [(question, f"The title suggests a senior role; your profile has {have:g} year(s).")]
    if found:
        found = [min(found, key=lambda item: ("block", "review", "note").index(item[0]))]
    return found, gap


def experience(vacancy, profile):
    """The one experience finding shown for a vacancy, or none."""
    return _experience(vacancy, profile)[0]


def _background(vacancy, profile):
    """-> (findings about your experience, degree, licence and skills; years of experience you are short)."""
    found, gap = _experience(vacancy, profile)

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
    return found, gap


_SEEN = {}


def assess(vacancy, profile, extra=(), titles=()):
    """The decision for one vacancy; the same input is only read once while the program runs (see `_assess`)."""
    key = json.dumps([vacancy, profile, list(extra), list(titles)], sort_keys=True, default=str)
    found = _SEEN.get(key)
    if found is None:
        if len(_SEEN) >= 4000:
            _SEEN.clear()
        found = _SEEN[key] = _assess(vacancy, profile, extra, titles)
    return copy.deepcopy(found)


def _assess(vacancy, profile, extra, titles):
    """-> {"decision": ..., "reasons": [(severity, text)], "relevance": ..., "experience_gap": years};
    severity: block | review | note. "relevance" says how close the role is to your field (see `relevance`) and has no
    part in the decision. `titles` are the job titles you are looking for.

    `extra` are further findings, for example requirements a model quoted from the posting (notes): whatever they say,
    they can never block."""
    text = f"{vacancy.get('title', '')}. {vacancy.get('description', '')}"
    levels = {language_key(k): str(v).lower() for k, v in profile.get("languages", {}).items()}
    background, gap = _background(vacancy, profile)
    reasons = (preferences.exclusions(vacancy, profile)
               + rules.language_reasons(text, levels)
               + _listed_languages(vacancy, levels)
               + background
               + location.reasons(vacancy, profile)
               + preferences.wishes(vacancy, profile)
               + preferences.own_rules(vacancy, profile)
               + stated.reasons(vacancy, profile)
               + [("review" if severity == "block" else severity, text) for severity, text in extra])
    order = {"block": 0, "review": 1, "note": 2}
    reasons.sort(key=lambda r: order[r[0]])
    severities = {severity for severity, _ in reasons}
    decision = BLOCKED if "block" in severities else REVIEW if "review" in severities else ELIGIBLE
    return {"decision": decision, "reasons": reasons, "relevance": relevance.relevance(vacancy, profile, titles),
            "experience_gap": gap}
