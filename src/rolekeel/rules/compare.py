"""Each requirement against your typed facts -> "met", "unmet", "unknown" or "transferable", with the reason why.

A fact is stated, stated as absent ("no", "none", 0, a complete list without it) or not said. Only the first two can
settle anything: what is not said is "unknown", never "unmet".
"""
import re

from .. import places, relevance
from . import needs
from .stated import COUNTRIES, highest_degree

MET, UNMET, UNKNOWN, TRANSFERABLE = "met", "unmet", "unknown", "transferable"
DEGREE_LEVELS = ("none", "school", "vocational", "bachelor", "master", "doctorate")
_NEAR_FIELDS = (("business", "marketing and communication"), ("business", "social sciences"), ("business", "psychology"),
                ("business", "mathematics and science"), ("computing", "mathematics and science"),
                ("computing", "engineering"), ("engineering", "mathematics and science"),
                ("marketing and communication", "design"), ("marketing and communication", "languages and humanities"),
                ("marketing and communication", "social sciences"), ("psychology", "social sciences"))
_ONGOING = re.compile(r"\bstudent\b|\bongoing\b|\bin progress\b|\benrolled\b|\bexpected\b", re.I)
_CITY = {"münchen": "munich", "köln": "cologne", "nürnberg": "nuremberg", "frankfurt am main": "frankfurt",
         "nyc": "new york", "new york city": "new york", "sf": "san francisco", "san francisco bay area": "san francisco",
         "wien": "vienna", "zürich": "zurich", "hannover": "hanover"}


class Facts:
    def __init__(self, profile):
        background = profile.get("background", {})
        self.profile = profile
        self.qualifications = [str(q) for q in profile.get("qualifications", [])]
        said = background.get("student")
        self.student = {"yes": True, "no": False}.get(str(said or "").lower())
        if self.student is None and (any(_ONGOING.search(q) for q in self.qualifications)
                                     or "working-student" in [str(t).lower() for t in profile.get("employment_types", [])]):
            self.student = True
        self.level_said = "degree_level" in background
        # without a stated level, a degree among your qualifications shows at least that one
        held = ("none", "bachelor", "master", "doctorate")[highest_degree(profile)]
        self.level = DEGREE_LEVELS.index(str(background.get("degree_level", held)).lower())
        stated_fields = [str(f) for f in background.get("study_fields", [])]
        self.fields_said = "study_fields" in background
        own = " . ".join(stated_fields or self.qualifications
                         + [str(t) for t in profile.get("authorisation_conditions", {}).values()])
        self.families = needs.families(own)
        self.branches = {name for name, pattern in needs.BRANCHES.items() if pattern.search(own)}
        self.experience = {str(k).casefold(): float(v) for k, v in background.get("experience", {}).items()}
        self.complete = bool(background.get("experience_complete"))
        self.licences = None if "licences" not in background else [str(x).casefold() for x in background["licences"]]
        self.skills = [str(s) for s in profile.get("skills", [])]
        self.years = profile.get("years_experience")
        self.tolerance = float(profile.get("screening", {}).get("experience_tolerance_years", 1))

        areas = [k for k, v in self.experience.items() if v > 0]
        self.zero = [needs.stems(k) for k, v in self.experience.items() if v == 0]
        self.areas = [needs.stems(k) for k in areas]
        self.shown = [needs.stems(s) for s in self.skills]
        self.held_stems = set().union(*self.areas, *self.shown) if self.areas or self.shown else set()
        self.held_text = " ".join([*areas, *self.skills, *self.qualifications]).casefold()
        self.fields = relevance.own_fields(profile) | relevance.fields_of(" . ".join(areas + stated_fields))
        self.near_fields = relevance.related(self.fields)


def _enrolment(need, facts):
    if facts.student:
        return MET, "you are a student"
    if need.get("or_graduate") and facts.level >= DEGREE_LEVELS.index("bachelor"):
        return MET, "a graduate is accepted too"
    if facts.student is False:
        return UNMET, "applicants must be enrolled students and you are not one"
    return UNKNOWN, "applicants may need to be enrolled students; your profile does not say whether you are one"


def _degree(need, facts):
    wanted = min(need["levels"], key=DEGREE_LEVELS.index)
    if need.get("or_studying") and facts.student:
        return MET, "current studies are accepted"
    if facts.level >= DEGREE_LEVELS.index(wanted):
        return MET, f"your {DEGREE_LEVELS[facts.level]} level covers it"
    label = "vocational training" if wanted == "vocational" else f"{wanted} degree"
    if need.get("similar"):
        return TRANSFERABLE, f"a {label} or something comparable is asked; judge whether your background counts"
    if facts.level_said or (wanted == "doctorate" and need.get("plain") and facts.qualifications):
        return UNMET, f"a completed {label} is asked and your profile shows none"
    return UNKNOWN, f"a {label} is asked; your profile does not show one"


def _study_field(need, facts):
    wanted, mine = set(need["fields"]), facts.families
    asked = ", ".join(need["fields"])
    if not mine:
        return UNKNOWN, f"a study field is asked ({asked}); your profile names none"
    if wanted & mine:
        branches = set(need["branches"])
        if wanted & mine == {"engineering"} and branches and facts.branches and not branches & facts.branches:
            return TRANSFERABLE, "another branch of engineering is asked"
        return MET, "your study field fits"
    if any((a in wanted and b in mine) or (b in wanted and a in mine) for a, b in _NEAR_FIELDS):
        return TRANSFERABLE, f"the study field asked ({asked}) is close to yours"
    if need.get("other_route"):
        return UNKNOWN, f"the study field asked ({asked}) or something equivalent; yours may not count"
    if facts.fields_said:
        return UNMET, f"the study field asked ({asked}) is not one of yours"
    return UNKNOWN, f"the study field asked ({asked}) is not one your qualifications show"


def _one_area(phrase, facts):
    wanted = needs.stems(phrase)
    if any(key and key <= wanted for key in facts.zero):
        return UNMET
    if any(held and (wanted <= held or held <= wanted and wanted <= facts.held_stems) for held in facts.areas + facts.shown):
        return MET
    if any(len(stem) >= 4 and stem in facts.held_stems for stem in wanted) or any(
            len(word) >= 6 and word in facts.held_text for word in wanted):
        return TRANSFERABLE
    theirs = relevance.fields_of(phrase)
    # without a list of your areas, working years in the same field are the best evidence there is
    if theirs & facts.fields and not facts.experience and facts.years:
        return MET
    if theirs & (facts.fields | facts.near_fields):
        return TRANSFERABLE
    return UNMET if theirs and facts.fields and facts.complete else UNKNOWN


def _experience_area(need, facts):
    found = {_one_area(phrase, facts) for phrase in need["areas"]}
    name = " / ".join(need["areas"])[:80]
    if MET in found:
        return MET, f"your experience covers {name}"
    if TRANSFERABLE in found:
        return TRANSFERABLE, f"experience in {name} is asked; yours is related"
    if found == {UNMET}:
        return UNMET, f"experience in {name} is asked and your profile shows none"
    return UNKNOWN, f"experience in {name} is asked; your profile does not say whether you have it"


def _experience_years(need, facts):
    asked, have = need["years"], facts.years
    if have is None:
        return UNKNOWN, "your profile does not say how many years you have"
    have = float(have)
    if asked is None:
        return (MET, f"you have {have:g} years") if have >= 3 else (UNKNOWN, "several years are asked")
    if have >= asked - facts.tolerance:
        return MET, f"{asked} year(s) asked, you have {have:g}"
    return UNMET, f"{asked} years asked, you have {have:g}"


def _is_zero(spellings, facts):
    return any(facts.experience.get(s.casefold()) == 0 for s in spellings)


def _has_skill(spellings, facts):
    mine = " . ".join(facts.skills + [k for k, v in facts.experience.items() if v > 0])
    return not _is_zero(spellings, facts) and any(
        re.search(rf"(?<![\w+#]){re.escape(s)}(?![\w+#])", mine, re.I) for s in spellings)


def _skill(need, facts):
    missing, absent = [], True
    for name, spellings in zip(need["names"], need["spellings"]):
        if not _has_skill(spellings, facts):
            missing.append(name)
            absent = absent and (_is_zero(spellings, facts) or facts.complete)
    if not missing or need.get("choice") and len(missing) < len(need["names"]):
        return MET, "you list " + ", ".join(n for n in need["names"] if n not in missing)
    names = ", ".join(missing[:5])
    if absent:
        return UNMET, f"not in your profile: {names}"
    return UNKNOWN, f"your profile does not list {names}"


def _count_skills(need, facts, held, missing):
    for name, spellings in zip(need["names"], need["spellings"]):
        (held if _has_skill(spellings, facts) else missing).add(name)


def _licence(need, facts):
    kind = need["name"].split()[0]
    if facts.licences is not None:
        if any(kind in held or kind == "driving" and "führerschein" in held for held in facts.licences):
            return MET, f"you hold a {need['name']}"
        return UNMET, f"a {need['name']} is asked and you have none"
    if kind in " ".join(facts.qualifications).casefold():
        return MET, f"you list a {need['name']}"
    return UNKNOWN, f"a {need['name']} is asked and your profile lists none"


def _certification(need, facts):
    held = " . ".join(facts.qualifications).casefold()
    if need["field"]:
        if need["name"] in held:
            return MET, "your qualifications show it"
        if facts.fields_said and need["field"] not in facts.families:
            return UNMET, f"a professional qualification is asked ({need['name']}) in a field you did not study"
        return UNKNOWN, f"a professional qualification is asked ({need['name']}); your qualifications do not show it"
    asked = needs.stems(need["name"])
    if any(needs.stems(q) and needs.stems(q) <= asked for q in facts.qualifications):
        return MET, "your qualifications show it"
    return UNKNOWN, "a certificate is asked that your qualifications do not show"


def _city(text):
    name = re.sub(r"^(?:the\s+)?(?:greater\s+)?", "", str(text or "").casefold()).strip(" .,")
    return _CITY.get(name, name)


def _residence(need, facts):
    home = facts.profile.get("location", {})
    mine, theirs = _city(home.get("city")), _city(need["place"])
    relocate = str(home.get("relocate", "")).lower()
    if not mine:
        return UNKNOWN, f"applicants are expected to live in {need['place']}; your profile names no city"
    if mine in theirs or theirs in mine:
        return MET, "you live there"
    if relocate == "no" and not places.names_region(need["place"]):
        return UNMET, f"applicants must live in or near {need['place']} and you will not move"
    return UNKNOWN, f"applicants are expected to live in or near {need['place']}"


def _hours(need, facts, vacancy):
    limits = [facts.profile.get("search", {}).get("max_hours_per_week"),
              facts.profile.get("authorisation_hours", {}).get(str(vacancy.get("country") or "").upper())]
    limits = [float(x) for x in limits if x]
    if not limits:
        return None
    most = min(limits)
    if need["low"] > most and need.get("internship"):
        return UNKNOWN, f"{need['low']} hours a week; your limit is {most:g}, which may not apply between terms"
    if need["low"] > most:
        return UNMET, f"at least {need['low']} hours a week are asked; your limit is {most:g}"
    if need["high"] > most:
        return UNKNOWN, f"up to {need['high']} hours a week; your limit is {most:g}"
    return MET, f"{need['low']}-{need['high']} hours a week fit your limit"


_COMPARE = {"enrolment": _enrolment, "degree_level": _degree, "study_field": _study_field,
            "experience_area": _experience_area, "experience_years": _experience_years, "skill": _skill,
            "licence": _licence, "certification": _certification, "residence": _residence}


def requirements(vacancy, profile):
    """-> [{"type", "mandatory", "status", "quote", "why"}] in the order read."""
    facts = Facts(profile)
    found, held, missing = [], set(), set()
    for need in needs.read(vacancy):
        if need["type"] == "residence" and _city(need["place"]) in COUNTRIES:
            continue  # a country is judged with the other statements about who may apply
        outcome = _hours(need, facts, vacancy) if need["type"] == "hours" else _COMPARE[need["type"]](need, facts)
        if need["type"] == "skill" and need["mandatory"]:
            _count_skills(need, facts, held, missing)
        if outcome is None:
            continue
        status, why = outcome
        item = {"type": need["type"], "mandatory": need["mandatory"], "status": status, "quote": need["quote"], "why": why}
        if need["type"] == "experience_years":
            item["years"] = need["years"]
        found.append(item)
    return found, (len(held), len(missing - held))


def findings(found, profile, skills):
    """-> [(severity, text)]: one line per type and severity for what is asked and not met.

    The years of experience are judged by the policy and not here. The one other difference between the policies:
    "flexible" asks about missing experience in an area instead of excluding."""
    complete = profile.get("background", {}).get("experience_complete")
    flexible = str(profile.get("screening", {}).get("policy") or "").lower() == "flexible"
    grouped = {}
    held, missing = skills
    for item in found:
        if not item["mandatory"] or item["type"] == "experience_years":
            continue
        if item["status"] == MET:
            continue
        hard = item["status"] == UNMET and item["type"] not in ("skill", "other") \
            and not (flexible and item["type"] == "experience_area")
        grouped.setdefault(("block" if hard else "review", item["type"]), []).append(item)
    out = []
    for (severity, kind), items in grouped.items():
        # without a complete list, one unlisted tool in a keyword list says too little
        if kind == "skill" and not complete and not (missing >= 2 and missing > held):
            continue
        why = items[0]["why"]
        more = f" (and {len(items) - 1} more)" if len(items) > 1 else ""
        out.append((severity, f'{why[0].upper()}{why[1:]}: "{items[0]["quote"][:150]}"{more}'))
    return out
