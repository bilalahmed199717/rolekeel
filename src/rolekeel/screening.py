"""Deterministic eligibility screening. No language model is involved.

A posting is read once (`rules/document.py`), its requirements are typed (`rules/needs.py`) and each is compared with
your facts (`rules/compare.py`). Three separate answers come out: eligibility (the decision), relevance and
competitiveness. Only the first one blocks or asks.

Every vacancy gets exactly one decision:

  BLOCKED    a stated requirement is demonstrably unmet, or you excluded it
  REVIEW     may be suitable, but a person has to check something
  ELIGIBLE   nothing in the rules stops it; what remains are notes

The same logic serves every market: wording rules are in `rules/`, places and permits in `location.py`, your wishes in
`preferences.py`. Unclear information is never treated as met and never treated as a blocker: it goes to REVIEW.
"""
import copy
import hashlib
import json
import re

from . import cache, competitiveness, location, preferences, relevance, rules
from .rules import compare, sections, stated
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
    for sentence, asked, mandatory in experience_rules.asked(str(vacancy.get("description") or "")):
        if asked is None:
            if not known or have < 3:
                found.append((question, f'Several years of experience are asked: "{sentence[:160]}" {yours}'))
            continue
        text = f'Experience asked: "{sentence[:160]}" {yours}'
        if mandatory is None:  # only wished
            if not known or asked > have:
                found.append(("note", text))
        elif not known:
            found.append((question, text))
        elif asked <= have:
            continue
        elif asked - have <= tolerance:
            found.append(("note", text))
        else:
            gap = max(gap, asked - have)
            found.append(("block" if policy == "strict" and mandatory else question, text))
    if found:
        found = [min(found, key=lambda item: ("block", "review", "note").index(item[0]))]
    return found, gap


def experience(vacancy, profile):
    """The one experience finding shown for a vacancy, or none."""
    return _experience(vacancy, profile)[0]


def _listed(vacancy, profile):
    """-> (findings, requirements) for the lists written into the vacancy file itself."""
    found, needs = [], []
    held = {str(q).casefold() for q in profile.get("qualifications", [])}
    asked = vacancy.get("required_qualifications", [])
    missing = [q for q in asked if q.casefold() not in held]
    if missing:
        found.append(("review", "Required qualifications not in your profile: " + ", ".join(missing)))
    needs += [_item("certification", True, "unknown" if q in missing else "met", q, "listed in the vacancy file")
              for q in asked]

    skills = {str(s).casefold() for s in profile.get("skills", [])}
    required = [str(s) for s in vacancy.get("required_skills", [])]
    missing = [s for s in required if s.casefold() not in skills]
    if missing:
        severity = "review" if len(missing) * 2 > len(required) else "note"
        found.append((severity, "Required skills not in your profile: " + ", ".join(missing)))
    needs += [_item("skill", True, "unknown" if s in missing else "met", s, "listed in the vacancy file")
              for s in required]
    return found, needs


def _item(kind, mandatory, status, quote, why):
    return {"type": kind, "mandatory": mandatory, "status": status, "quote": quote, "why": why}


_QUOTED = re.compile(r'"(.*)"', re.S)
_AUTHORISATION = re.compile(r"authori[sz]|sponsor|visa|permit|citizen|right to work|clearance", re.I)
_RESIDENCE = re.compile(r"\bliv|remote|resid|relocat|hires only|time zone|country", re.I)


def _as_requirements(findings, kind=""):
    """What the language, place and permit rules found, in the same form as the typed requirements."""
    found = []
    for severity, text in findings:
        about = kind or ("authorisation" if _AUTHORISATION.search(text) else
                         "residence" if _RESIDENCE.search(text) else "other")
        quoted = _QUOTED.search(text)
        covered = severity == "note" and re.search(r"is covered by|is in your profile|your profile says", text)
        status = {"block": "unmet", "review": "unknown"}.get(severity, "met" if covered else "unknown")
        found.append(_item(about, severity != "note" or bool(covered), status, quoted.group(1) if quoted else "",
                           text[:quoted.start()].rstrip(": ") if quoted else text))
    return found


def _background(vacancy, profile):
    """-> (findings, requirements, years of experience you are short)."""
    found, gap = _experience(vacancy, profile)
    typed, skills = compare.requirements(vacancy, profile)
    listed, needs = _listed(vacancy, profile)
    return found + listed + compare.findings(typed, profile, skills), typed + needs, gap


_SEEN = {}
_relevance = relevance.relevance
_relevance_version = "fields-1"


def use_relevance(provider, version):
    """Plug in another relevance judge: `provider(vacancy, profile, titles)` returning {"level", "score", "reasons"}.
    `version` is part of the cache key, so stored answers of the previous one are not used."""
    global _relevance, _relevance_version
    _relevance, _relevance_version = provider, str(version)
    _SEEN.clear()


def assess(vacancy, profile, extra=(), titles=(), store=None):
    """The decision for one vacancy; the same input is only read once while the program runs (see `_assess`).

    `store` (see `cache.opened`) additionally keeps answers on disk, for lists. Without it nothing is read from disk,
    which is what an approval review relies on."""
    key = hashlib.sha256(json.dumps([cache.rules_version(), _relevance_version, vacancy, profile, list(extra),
                                     list(titles)], sort_keys=True, default=str).encode()).hexdigest()
    found = _SEEN.get(key)
    if found is None and store is not None:
        stored = store.get(key)
        if stored is not None:
            return stored  # never into the memory of this run: an approval must not see what came from disk
    if found is None:
        if len(_SEEN) >= 4000:
            _SEEN.clear()
        found = _SEEN[key] = _assess(vacancy, profile, extra, titles)
        if store is not None:
            store.replace(key, found)
    elif store is not None:
        store.put(key, found)
    return copy.deepcopy(found)


def _assess(vacancy, profile, extra, titles):
    """-> {"decision", "reasons": [(severity, text)], "relevance", "experience_gap": years, "requirements",
    "competitiveness"}; severity: block | review | note. "relevance" says how close the role is to your field and
    "competitiveness" how strong an application would be; neither has a part in the decision. `titles` are the job
    titles you are looking for.

    `extra` are further findings, for example requirements a model quoted from the posting (notes): whatever they say,
    they can never block."""
    text = f"{vacancy.get('title', '')}. {vacancy.get('description', '')}"
    levels = {language_key(k): str(v).lower() for k, v in profile.get("languages", {}).items()}
    background, needs, gap = _background(vacancy, profile)
    spoken = rules.language_reasons(text, levels) + _listed_languages(vacancy, levels)
    places = location.reasons(vacancy, profile)
    said = stated.reasons(vacancy, profile)
    reasons = (preferences.exclusions(vacancy, profile)
               + spoken
               + background
               + places
               + preferences.wishes(vacancy, profile)
               + preferences.own_rules(vacancy, profile)
               + said
               + [("review" if severity == "block" else severity, text) for severity, text in extra])
    order = {"block": 0, "review": 1, "note": 2}
    reasons.sort(key=lambda r: order[r[0]])
    severities = {severity for severity, _ in reasons}
    decision = BLOCKED if "block" in severities else REVIEW if "review" in severities else ELIGIBLE
    requirements = (_as_requirements(spoken, "language") + needs
                    + _as_requirements([r for r in places + said if r[0] != "note"]))
    return {"decision": decision, "reasons": reasons, "relevance": _relevance(vacancy, profile, titles),
            "experience_gap": gap, "requirements": requirements,
            "competitiveness": competitiveness.judge(vacancy, profile, requirements, gap)}
