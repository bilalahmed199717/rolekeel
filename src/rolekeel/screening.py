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
import threading

from . import boards, cache, competitiveness, location, preferences, relevance, rules
from .rules import compare, geography, sections, stated
from .rules.compare import POLICIES, policy_of  # noqa: F401  (part of the public interface)
from .rules import experience as experience_rules
from .rules.common import PREFERRED, RANK, language_key, level_name, sentences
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
            found.append(("block", f"{name.title()} {needed.upper()} is required; your profile says {level_name(mine)}."))
    return found


def requirement_lines(text):
    """The sentences that stand under a "requirements" heading, until another heading takes over."""
    return sections.split(text)[0]


def _experience(typed, profile):
    """-> (findings, years short beyond your tolerance): the one line about years of experience, worst first."""
    policy = policy_of(profile)
    years = profile.get("years_experience")
    yours = f"(your profile: {float(years):g})" if years is not None else \
        "(your profile does not say how many years you have)"
    found, gap = [], 0.0
    for item in typed:
        if item["type"] != "experience_years":
            continue
        asked, quote = item["years"], item["quote"][:160]
        level = compare.severity(item, policy)
        stated = yours
        if years is not None and "years altogether, but" in item["why"]:
            stated = f"(your profile: {float(years):g} years altogether, not how many of them are in this)"
        text = (f'Several years of experience are asked: "{quote}" {stated}' if asked is None
                else f'Experience asked: "{quote}" {stated}')
        # a shortfall within your tolerance, and a wished-for number you do not reach, are worth a word
        if level is None and asked is not None and (asked > float(years) if years is not None
                                                    else not item["mandatory"]):
            level = "note"
        if level:
            found.append((level, text))
        if item["mandatory"] and item["status"] == compare.UNMET and asked is not None and years is not None:
            gap = max(gap, asked - float(years))
    if found:
        found = [min(found, key=lambda entry: ("block", "review", "note").index(entry[0]))]
    return found, gap


def experience(vacancy, profile):
    """The one experience finding shown for a vacancy, or none."""
    return _experience(compare.requirements(vacancy, profile), profile)[0]


def _listed(vacancy, profile, read=()):
    """-> (findings, requirements) for the lists written into the vacancy file itself. A listed qualification that a
    line of the posting (`read`) already asks for is that requirement, not a second one.

    A listed skill you lack is "unmet" when your lists are complete, and otherwise "unknown"."""
    found = []
    background = profile.get("background", {})
    held = {str(q).casefold() for q in profile.get("qualifications", [])}
    for q in vacancy.get("required_qualifications", []):
        if q.casefold() in held:
            found.append(_item("certification", True, "met", q, "your qualifications show it"))
        elif not any(r["type"] == "certification" and r["mandatory"] and not re.search(r"\bor\b|\boder\b", r["quote"])
                     and f" {compare.sentence_key(q)} " in f" {compare.sentence_key(r.get('ask') or r['quote'])} "
                     for r in read):
            found.append({**_item("certification", True, "unknown", q,
                                  f"a required qualification is not in your profile: {q}"), "fact": "qualifications"})

    skills = {str(s).casefold() for s in profile.get("skills", [])}
    skills |= {str(k).casefold() for k, v in background.get("experience", {}).items() if v}
    required = [str(s) for s in vacancy.get("required_skills", [])]
    for name in required:
        if name.casefold() in skills:
            found.append(_item("skill", True, "met", name, "listed in your profile"))
        elif background.get("experience_complete"):
            found.append(_item("skill", True, "unmet", name, f"required skill not in your profile: {name}"))
        else:
            found.append({**_item("skill", True, "unknown", name, f"required skill not in your profile: {name}"),
                          "fact": "background.experience"})
    policy = policy_of(profile)
    reasons = []
    for kind, label in (("certification", ""), ("skill", "Required skills")):
        open_items = [r for r in found if r["type"] == kind and r["status"] != "met"]
        levels = [compare.severity(r, policy) for r in open_items]
        if kind == "certification":  # each its own open point, with its own answer
            reasons += [(level, f"Required qualifications not in your profile: {r['quote']}")
                        for level, r in zip(levels, open_items)]
        elif open_items:
            level = min(levels, key=("block", "review", "note").index)
            reasons.append((level, f"{label} not in your profile: " + ", ".join(r["quote"] for r in open_items)))
    return reasons, found


def _item(kind, mandatory, status, quote, why):
    return {"type": kind, "mandatory": mandatory, "status": status, "quote": quote, "why": why}


_QUOTED = re.compile(r'"(.*)"', re.S)
_AUTHORISATION = re.compile(r"authori[sz]|sponsor|visa|permit|citizen|right to work|clearance", re.I)
_RESIDENCE = re.compile(r"\bliv|remote|resid|relocat|hires only|time zone|country|on site", re.I)


def _missing_fact(kind, text, profile):
    """The profile.toml key whose absence leaves this open, or ""."""
    if kind == "language":
        return "" if profile.get("languages") else "languages"
    if "[location] country" in text:
        return "location.country"
    if "test result" in text:
        return "test_scores"
    if kind == "authorisation" and not (profile.get("work_authorisation") or profile.get("needs_sponsorship")):
        return "work_authorisation"
    return ""


def _as_requirements(findings, profile, kind=""):
    """What the language, place and permit rules found, in the same form as the typed requirements."""
    found = []
    for severity, text in findings:
        about = kind or ("authorisation" if _AUTHORISATION.search(text) else
                         "residence" if _RESIDENCE.search(text) else "other")
        quoted = _QUOTED.search(text)
        covered = severity == "note" and re.search(r"is covered by|is in your profile|your profile says", text)
        status = {"block": "unmet", "review": "unknown"}.get(severity, "met" if covered else "unknown")
        item = _item(about, severity != "note" or bool(covered), status, quoted.group(1) if quoted else "",
                     text[:quoted.start()].rstrip(": ") if quoted else text)
        fact = _missing_fact(about, text, profile) if status == "unknown" and item["mandatory"] else ""
        if "your answer that you hold it" in text:  # your yes to a test result: shown, so that it can be taken back
            item["answered"] = "yes"
        elif "you answered that you hold no such result" in text:
            item["answered"] = "no"
        if fact:
            item["fact"] = fact
            if fact == "test_scores" and item["quote"]:  # "do you hold this result?" has a plain answer
                item.update(answerable=True, answers=["yes", "no"])
        found.append(item)
    return found


def _background(vacancy, profile):
    """-> (findings, requirements, years of experience you are short)."""
    typed = compare.requirements(vacancy, profile)
    listed, asked = _listed(vacancy, profile, typed)
    experienced, gap = _experience(typed, profile)
    return experienced + listed + compare.findings(typed, profile), typed + asked, gap


_UNPAID = re.compile(r"\bvolunteer\b|\behrenamt\w*", re.I)
_COMMISSION = re.compile(r"\bcommission[- ]only\b|\b(?:purely|100%) commission[- ]based\b|\bauf (?:reiner )?provisionsbasis\b", re.I)


_LEADING = re.compile(r"\bteam[- ]?lead(?:er)?\b|\bteamleit\w*|\babteilungsleit\w*|\bhead of\b", re.I)
_LEADS = re.compile(r"leadership|people management|management of people|leading (?:people|teams?)|führung", re.I)


def _role(vacancy, profile):
    """A title that leads people, when your profile states that you have never done so: asked."""
    experience = profile.get("background", {}).get("experience", {})
    said = [years for name, years in experience.items() if _LEADS.search(str(name))]
    if said and not any(said) and _LEADING.search(str(vacancy.get("title") or "")):
        return [("review", "The title is a role that leads people; your profile states no experience of that.")]
    return []


def _incomplete(vacancy):
    """A source that publishes only the start of an advert: what it requires is not known yet."""
    if boards.SUMMARY_ONLY in str(vacancy.get("description") or ""):
        return [("review", "Only the start of the advert is here; read the posting for its requirements.")]
    return []


def _pay(vacancy, profile):
    """A job without a wage is a different thing from the one searched for: asked, never excluded."""
    title = str(vacancy.get("title") or "")
    listed = [str(t).lower() for t in profile.get("employment_types", [])]
    found = []
    if listed and "volunteer" not in listed and _UNPAID.search(title):
        found.append(("review", "This is a volunteer position, which you did not list."))
    if _COMMISSION.search(f"{title}. {vacancy.get('description', '')}"):
        found.append(("review", "The pay is commission only."))
    return found


# What screening, relevance and competitiveness read of a profile. Nothing else reaches them or the cache key, so saving
# your name or your contact details does not make every stored posting be read again. A test checks the list.
PROFILE_READ = ("authorisation_conditions", "authorisation_hours", "background", "citizenships", "confirmed", "contract_types",
                "employment_types", "exclude", "languages", "location", "needs_sponsorship", "qualifications", "regions",
                "rules", "salary", "screening", "search", "shown_facts", "skills", "test_scores", "work_authorisation",
                "years_experience")
_SEEN = {}  # answers by their key, and under "read:" the reading they were composed from
# one posting is read at a time: a list asked for while the background reader works waits for its answer, not repeats it
_READING = threading.RLock()
_relevance = relevance.relevance
_relevance_version = "fields-1"


def use_relevance(provider, version):
    """Plug in another relevance judge: `provider(vacancy, profile, titles)` returning {"level", "score", "reasons"}.
    `version` is part of the cache key, so stored answers of the previous one are not used."""
    global _relevance, _relevance_version
    _relevance, _relevance_version = provider, str(version)
    _SEEN.clear()


def _keys(vacancy, profile, extra, titles):
    """-> (profile as it is read, the text the reading of this posting is keyed by, the key of the whole answer)."""
    if _relevance is relevance.relevance:  # a plugged-in judge may read anything, so it gets the whole profile
        profile = {name: profile[name] for name in PROFILE_READ if name in profile}
    reading = json.dumps([cache.rules_version(), _relevance_version, vacancy, profile, list(extra)], sort_keys=True,
                         default=str)
    key = hashlib.sha256(f"{reading}{json.dumps(list(titles), default=str)}".encode()).hexdigest()
    return profile, reading, key


class Prepared:
    """What the key of an answer holds besides the posting (profile, titles, rules), worked out once for many postings:
    `key(vacancy)` is the key `assess` uses (a test checks that they agree)."""

    def __init__(self, profile, titles=(), extra=()):
        if _relevance is relevance.relevance:
            profile = {name: profile[name] for name in PROFILE_READ if name in profile}
        dump = lambda value: json.dumps(value, sort_keys=True, default=str)
        self.head = f"[{dump(cache.rules_version())}, {dump(_relevance_version)}, "
        self.tail = f", {dump(profile)}, {dump(list(extra))}]"
        self.titles = json.dumps(list(titles), default=str)

    def key(self, vacancy):
        reading = f"{self.head}{json.dumps(vacancy, sort_keys=True, default=str)}{self.tail}"
        return hashlib.sha256(f"{reading}{self.titles}".encode()).hexdigest()


def peek(vacancy, profile, extra=(), titles=(), store=None, prepared=None):
    """The answer `assess` would give, when it is known already (read in this run, or stored on disk): else None. Nothing
    is read here, so a list can show what is known and say what is not. `prepared`: see `Prepared`."""
    key = prepared.key(vacancy) if prepared is not None else _keys(vacancy, profile, extra, titles)[2]
    found = _SEEN.get(key)
    if found is None and store is not None:
        return store.get(key)
    return None if found is None else copy.deepcopy(found)


def assess(vacancy, profile, extra=(), titles=(), store=None):
    """The decision for one vacancy; the same input is only read once while the program runs (see `_assess`).

    `store` (see `cache.opened`) additionally keeps answers on disk, for lists. Without it nothing is read from disk,
    which is what an approval review relies on."""
    profile, reading, key = _keys(vacancy, profile, extra, titles)
    found = _SEEN.get(key)
    if found is None and store is not None:
        stored = store.get(key)
        if stored is not None:
            return stored  # never into the memory of this run: an approval must not see what came from disk
    fresh = False
    if found is None:
        with _READING:
            found = _SEEN.get(key)
            if found is None:
                # the lists name your job titles, a review does not; only relevance reads them, so the posting itself
                # is not read again for that
                kept = _remember("read:" + hashlib.sha256(reading.encode()).hexdigest(),
                                 lambda: _assess(vacancy, profile, extra))
                found, fresh = _remember(key, lambda: {
                    **kept, "relevance": _relevance(vacancy, profile, titles)}), True
    if store is not None:
        (store.replace if fresh else store.put)(key, found)
    return copy.deepcopy(found)


# one large reading stays: the oldest answers are let go one at a time, never all at once in the middle of a list
_MOST_SEEN = 24000


def _remember(key, make):
    found = _SEEN.get(key)
    if found is None:
        while len(_SEEN) >= _MOST_SEEN:
            del _SEEN[next(iter(_SEEN))]
        found = _SEEN[key] = make()
    return found


def _assess(vacancy, profile, extra):
    """-> {"decision", "reasons": [(severity, text)], "relevance", "experience_gap": years, "requirements",
    "competitiveness", "waiting_on": [profile.toml keys you have not given that would settle an open requirement]};
    severity: block | review | note. "relevance" says how close the role is to your field and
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
    where, whereabouts = geography.findings(vacancy, profile)
    reasons = (preferences.exclusions(vacancy, profile)
               + spoken
               + background
               + places
               + preferences.wishes(vacancy, profile)
               + _pay(vacancy, profile)
               + _incomplete(vacancy)
               + _role(vacancy, profile)
               + preferences.own_rules(vacancy, profile)
               + said
               + where
               + [("review" if severity == "block" else severity, text) for severity, text in extra])
    # a "yes" settles that line only: what the rules did not read is still unchecked, so it never makes a job ELIGIBLE
    if any(r.get("answered") == "yes" and r["mandatory"] and not r.get("routine") for r in needs) and not any(s in ("block", "review") for s, _ in reasons):
        reasons.append(("review", "You answered the open points that were read. Check the posting for anything else "
                                  "it asks before you apply."))
    order = {"block": 0, "review": 1, "note": 2}
    reasons.sort(key=lambda r: order[r[0]])
    severities = {severity for severity, _ in reasons}
    decision = BLOCKED if "block" in severities else REVIEW if "review" in severities else ELIGIBLE
    requirements = compare.tidy(_as_requirements(spoken, profile, "language") + needs
                                + _as_requirements([r for r in places + said if r[0] != "note" or "your answer that you hold it" in r[1]], profile) + whereabouts)
    waiting = sorted({r["fact"] for r in requirements if r.get("fact") and r["mandatory"] and r["status"] == "unknown"})
    return {"waiting_on": waiting, "decision": decision, "reasons": reasons,
            "experience_gap": gap, "requirements": requirements,
            "competitiveness": competitiveness.judge(vacancy, profile, requirements, gap)}
