"""Each requirement against your typed facts -> "met", "unmet", "unknown" or "transferable", with the reason why.

A fact is stated, stated as absent ("no", "none", 0, a complete list without it) or not said. Only the first two can
settle anything: what is not said is "unknown", never "unmet". Where a fact you have not given would settle a
requirement, the item names it in "fact" (a profile.toml key).

What a screening policy then does with a requirement is one table, `policy.TABLE` (docs/CONFIGURATION.md).
"""
import functools
import os
import re

from .. import occupations, places, relevance
from ..policy import POLICIES, severity
from . import duties, guard, needs, qualifications, regulators
from .common import NEGATED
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
        # the highest finished qualification on the ISCED scale, and whether every one of them was recognised: a
        # qualification of a system this program does not know is a question, never proof that a degree is missing
        finished = [q for q in self.qualifications if not _ONGOING.search(q)]
        self.isced, self.all_recognised = qualifications.recognised(finished)
        # without a stated level, a degree among your qualifications shows at least that one
        held = ("none", "bachelor", "master", "doctorate")[highest_degree(profile)]
        if held == "none" and (self.isced or 0) >= 4:
            held = "vocational"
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
        # with no overall number, your longest area shows at least that much; areas overlap, so they are never added up
        self.floor = max(self.experience.values(), default=0.0)

        areas = [k for k, v in self.experience.items() if v > 0]
        self.zero = [needs.stems(k) for k, v in self.experience.items() if v == 0]
        self.areas = [needs.stems(k) for k in areas]
        self.shown = [needs.stems(s) for s in self.skills]
        self.named = [(k, needs.stems(k)) for k, v in self.experience.items() if v > 0] \
            + [(s, needs.stems(s)) for s in self.skills]
        self.held_stems = set().union(*self.areas, *self.shown) if self.areas or self.shown else set()
        self.held_text = " ".join([*areas, *self.skills, *self.qualifications]).casefold()
        # the occupation families of your qualifications, studies, skills and areas, the same the shortlist reads
        self.work = set().union(*relevance.profile_families(profile))
        self.near_work = occupations.neighbours(self.work)


def _enrolment(need, facts):
    if facts.student:
        return MET, "you are a student"
    if need.get("or_graduate") and facts.level >= DEGREE_LEVELS.index("bachelor"):
        return MET, "a graduate is accepted too"
    if facts.student is False:
        return UNMET, "applicants must be enrolled students and you are not one"
    return UNKNOWN, "applicants may need to be enrolled students; your profile does not say whether you are one", \
        "background.student"


def _degree(need, facts):
    wanted = min(need["levels"], key=DEGREE_LEVELS.index)
    if need.get("or_studying") and facts.student:
        return MET, "current studies are accepted"
    if facts.level >= DEGREE_LEVELS.index(wanted):
        return MET, f"your {DEGREE_LEVELS[facts.level]} level covers it"
    if wanted == "school":  # a school-leaving certificate: asked, but a missing one is never a bar
        return UNKNOWN, "a school-leaving certificate is asked; your profile does not show one", "background.degree_level"
    label = "vocational training" if wanted == "vocational" else f"{wanted} degree"
    if need.get("similar"):
        return TRANSFERABLE, f"a {label} or something comparable is asked; judge whether your background counts"
    if facts.level_said or (wanted == "doctorate" and need.get("plain") and facts.qualifications and facts.all_recognised):
        return UNMET, f"a completed {label} is asked and your profile shows none"
    return UNKNOWN, f"a {label} is asked; your profile does not show one", "background.degree_level"


def _study_field(need, facts):
    wanted, mine = set(need["fields"]), facts.families
    asked = ", ".join(need["fields"])
    if not mine:
        return UNKNOWN, f"a study field is asked ({asked}); your profile names none", "background.study_fields"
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
    return UNKNOWN, f"the study field asked ({asked}) is not one your qualifications show", "background.study_fields"


_SUBJECTS = re.compile(r"\bmath|\benglish\b|\bscience|\bgrade\b|\ba[*]?\s*-\s*c\b|\b9\s*-\s*4\b", re.I)
_PAPERS = re.compile(r"certificat|diploma|licen[cs]|registration", re.I)
_LEADING = re.compile(r"leitung|leiter|führung|\blead|\bhead\b|director|supervis|manag(?:ing|er)\b|\bchef", re.I)


@functools.lru_cache(maxsize=20000)
def _full_words(text):
    return tuple(re.findall(r"[a-zäöüß0-9+#&]{2,}", occupations.same_words(str(text).lower())))


def _same_words(phrase, held):
    """Stems cut words short, so "Pflegedienstleitung" and "Pflege" share one. Where a phrase asks for leading something,
    words that share a stem count as the same only when they differ by an ending. Elsewhere a longer compound is the same
    area ("Patientenbetreuung" and "patient care")."""
    if not _LEADING.search(phrase):
        return True
    for word in _full_words(phrase):
        others = [o for o in _full_words(held) if o[:6] == word[:6] and needs.stems(o)]
        if others and needs.stems(word) and not any(
                len(common) >= min(len(word), len(o)) - 3 and max(len(word), len(o)) - len(common) <= 5
                for o in others for common in [os.path.commonprefix([word, o])]):
            return False
    return True


def _one_area(phrase, facts):
    wanted = needs.stems(phrase)
    if any(key and key <= wanted for key in facts.zero):
        return UNMET
    if any(held and (wanted <= held or held <= wanted and wanted <= facts.held_stems) and _same_words(phrase, name)
           for name, held in facts.named):
        return MET
    if any(len(stem) >= 4 and stem in facts.held_stems for stem in wanted) or any(
            len(word) >= 6 and word in facts.held_text for word in wanted):
        return TRANSFERABLE
    # experience with a named tool: a complete list without it shows that you have none
    if needs.is_tool(phrase) and _has_skill(needs.is_tool(phrase), facts):
        return MET
    theirs = occupations.families(phrase)
    # without a list of your areas, working years in the same field are the best evidence there is
    # ... but years in a field are not years of leading it
    if theirs & facts.work and not facts.experience and facts.years:
        return TRANSFERABLE if _LEADING.search(phrase) else MET
    if theirs & (facts.work | facts.near_work):
        return TRANSFERABLE
    # a word no family knows stays unknown, never unmet
    return UNMET if theirs and facts.work and facts.complete and occupations.wholly(phrase, needs.stems) else UNKNOWN


def _area_status(need, facts):
    """One answer for a list: "A or B" needs one of them, "A, B and C" needs them all."""
    found = [_one_area(phrase, facts) for phrase in need["areas"]]
    if need.get("any_of", True):
        for status in (MET, TRANSFERABLE, UNKNOWN):
            if status in found:
                return status
        return UNMET
    if set(found) in ({MET}, {UNMET}):
        return found[0]
    return TRANSFERABLE if {MET, TRANSFERABLE} & set(found) else UNKNOWN


def _name(phrases, size=80):
    """The areas of a finding as one phrase, shortened at a word and never in the middle of one."""
    name = " / ".join(phrases)
    if len(name) <= size:
        return name
    return name[:size].rsplit(" ", 1)[0].rstrip(" ,/-") + "..."


def _experience_area(need, facts):
    if not any(guard.plain(phrase) for phrase in need["areas"]):
        return None  # nothing here reads as a field of work: no finding is better than a broken one
    tools = [needs.is_tool(phrase) for phrase in need["areas"]]
    # "experience with Git": a named tool is a skill, unless your profile states 0 years of it
    if all(tools) and not any(_is_zero(spellings, facts) for spellings in tools):
        name = _name(need["areas"])
        held = [_has_skill(spellings, facts) for spellings in tools]
        if any(held) if need.get("any_of", True) else all(held):
            return MET, f"you list {name}"
        if facts.complete:
            return {"type": "skill", "status": UNMET, "why": f"not in your profile: {name}"}
        return {"type": "skill", "status": UNKNOWN, "why": f"your profile does not list {name}",
                "fact": "background.experience"}
    status = _area_status(need, facts)
    name = _name(need["areas"])
    if status == MET:
        return MET, f"your experience covers {name}"
    if status == TRANSFERABLE:
        return TRANSFERABLE, f"experience in {name} is asked; yours is related"
    if status == UNMET:
        return UNMET, f"experience in {name} is asked and your profile shows none"
    return UNKNOWN, f"experience in {name} is asked; your profile does not say whether you have it", \
        "background.experience"


def _area_years(phrase, facts):
    """The years your profile states for this area (0 = none), or None when it states none for it.

    "Python and Django" is two parts: the years stated for one count for the whole only when every other part is also in
    a line of yours (a skill you list, or an area you name). A part that is simply absent leaves the answer open."""
    own = _stated_years(phrase, facts)
    if own is not None:
        return own
    parts = [p.strip() for p in re.split(r"\s*(?:,|&|/|\band\b|\bund\b)\s*", phrase) if p.strip()]
    if len(parts) > 1:
        years = [_stated_years(p, facts) for p in parts]
        known = [y for y in years if y]
        if known and all(y or (y is None and _part_held(p, facts)) for p, y in zip(parts, years)):
            return min(known)
    return None


def _part_held(phrase, facts):
    """One part of "A and B" is in a line of your profile: a listed skill, or experience you name."""
    tool = needs.is_tool(phrase)
    return bool(tool and _has_skill(tool, facts)) or _one_area(phrase, facts) == MET


def _stated_years(phrase, facts):
    """The years your profile states for this one area (0 = none), or None when it states none for it."""
    wanted = needs.stems(phrase)
    if any(key and key <= wanted for key in facts.zero):
        return 0.0
    found = []
    for name, years in facts.experience.items():
        held = needs.stems(name)
        if years > 0 and held and (wanted <= held or held <= wanted and wanted <= facts.held_stems) \
                and _same_words(phrase, name):
            found.append(years)
    return max(found, default=None)


def _experience_years(need, facts):
    asked, have = need["years"], None if facts.years is None else float(facts.years)
    if asked is None:
        have = have if have is not None else facts.floor
        if have >= 3:
            return MET, f"you have {have:g} years"
        return (UNKNOWN, "several years are asked") + (("years_experience",) if facts.years is None else ())
    enough = asked - facts.tolerance
    areas = need.get("areas")
    if areas:
        name = _name(areas)
        none = {"type": "experience_area", "status": UNMET,
                "why": f"experience in {name} is asked and your profile shows none"}
        any_of = need.get("any_of", True)
        stated = [_area_years(phrase, facts) for phrase in areas]
        known = [y for y in stated if y is not None]
        if known:
            mine = max(known) if any_of else min(known)
            complete = len(known) == len(stated)
            if mine >= enough and (complete or any_of):
                return MET, f"{asked} year(s) in {name} asked, you have {mine:g}"
            if complete or not any_of and mine < enough:
                return none if mine == 0 else (UNMET, f"{asked} years in {name} asked, you have {mine:g}")
        status = _area_status(need, facts)
        if status == UNMET:
            return none
        # years in one area can never exceed your years altogether
        if have is not None and have < enough:
            return UNMET, f"{asked} years in {name} asked, you have {have:g} altogether"
        if status == TRANSFERABLE:
            return {"type": "experience_area", "status": TRANSFERABLE,
                    "why": f"{asked} year(s) in {name} asked; yours is related"}
        # you give years per area, but none for this one: your years altogether say nothing about it. (Without that
        # table, years in your own field are the best evidence there is.)
        if status == UNKNOWN or have is None or facts.experience and enough > 0:
            told = "your profile does not say how many you have" if have is None else \
                f"you have {have:g} years altogether, but your profile does not say how many of them are in this"
            return UNKNOWN, f"{asked} year(s) in {name} asked; {told}", "background.experience"
    if have is None:
        if facts.floor and facts.floor >= enough:
            return MET, f"{asked} year(s) asked, you have at least {facts.floor:g}"
        return UNKNOWN, "your profile does not say how many years you have", "years_experience"
    if have >= enough:
        return MET, f"{asked} year(s) asked, you have {have:g}"
    return UNMET, f"{asked} years asked, you have {have:g}"


def _is_zero(spellings, facts):
    return any(facts.experience.get(s.casefold()) == 0 for s in spellings)


def _has_skill(spellings, facts):
    mine = " . ".join(facts.skills + [k for k, v in facts.experience.items() if v > 0])
    return not _is_zero(spellings, facts) and any(
        re.search(rf"(?<![\w+#]){re.escape(s)}(?![\w+#])", mine, re.I) for s in spellings)


def _skill(need, facts):
    if need.get("free"):  # a name from the posting's own words: matched by its words, never taken as proof of absence
        name = need["names"][0]
        if _one_area(name, facts) == MET:
            return MET, f"your profile covers {name[:80]}"
        return UNKNOWN, f"{name[:80]} is asked; your profile does not list it"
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
    return UNKNOWN, f"your profile does not list {names}", "background.experience"


_BODY = re.compile(r"\b(?:nmc|gmc|hcpc|gphc|gdc|rcvs|qts|social work england|qualified teacher status)\b", re.I)
# the occupations whose title in your qualifications stands for the recognition that goes with them
_RECOGNISED = ("erzieher", "heilerziehung", "ergotherap", "physiotherap", "logopäd", "notfallsanitäter", "hebamme",
               "kindheitspädagog", "sozialarbeit", "sozialpädagog", "medizinische technolog", "radiolog")
# a higher licence class includes the lower one
_COVERS = {"C1": "c1|c1e|c|ce", "C": "c|ce", "C1E": "c1e|ce", "D1": "d1|d"}
_PART = re.compile(r"mental health|learning disabilit|children'?s|paediatric|midwi", re.I)


def _recorded(facts):
    return [str(x) for x in facts.profile.get("shown_facts", []) if not NEGATED.search(str(x))]


def _registration(need, facts, quote):
    """A registration or licence. Never "unmet": what your profile does not list is a question for you, because a
    registration with one regulator is neither shown nor refuted by a registration with another."""
    held = " . ".join(_finished(facts) + (facts.licences or []) + _recorded(facts)).casefold()
    asked = regulators.without_names(quote).casefold()
    bodies = need.get("regulators") or ([need["body"]] if need.get("body") else [])
    if bodies:
        if any(regulators.held(body, held) for body in bodies):
            if _PART.search(asked) and not (_PART.search(asked).group().lower() in held):
                return UNKNOWN, "a registration for a part of the register is asked; your profile does not show that part", \
                    "qualifications"
            return MET, "your profile lists a registration with the same regulator"
        names = ", ".join(bodies[:3])
        return (UNKNOWN, f"a registration or licence with {names} is asked; your profile does not list one with it. "
                         "A registration with another regulator does not count here, so please answer", "qualifications")
    body = _BODY.search(asked)
    named = [w for w in _RECOGNISED if w in asked]
    if "pädagogisch" in asked:  # "a recognised training in education": any of its occupations
        named += ["erzieher", "heilerziehung", "kindheitspädagog", "sozialpädagog"]
    nurse = re.search(r"pflege(?:fach|kraft|beruf)|in der pflege|(?:kranken|alten)(?:pfleg|-)", asked)
    part = _PART.search(asked)
    # "recognition as a nurse" (Anerkennung) is granted by the country's authority: a nurse's title from elsewhere is not it
    recognition = re.search(r"anerkennung|anerkannt|reconocimiento|reconnaissance|riconoscimento|erkenning|uznanie", asked)
    if recognition and nurse and not re.search(r"anerkannt|anerkennung|staatlich|examin|pflegefach|gleichwertig|berufsurkunde|"
                                              r"approbation", held):
        nurse = None
    shown_body = bool(body and re.search(rf"(?<![\w-]){re.escape(body.group())}(?![\w])", held))
    if not (part and part.group().lower() not in held) and (
            shown_body or any(w in held for w in named) or nurse and _profession("pflege", facts)):
        return MET, "your qualifications show it"
    # never unmet: a field of study does not show which registrations a person holds
    return (UNKNOWN, "a professional registration or recognition is asked; your qualifications do not show it",
            "qualifications")


def _driving(need, facts):
    wanted = need.get("class")
    entries = list(facts.licences or []) + [q.casefold() for q in facts.qualifications]
    listed = list(facts.licences or [])
    if wanted:
        held = [re.sub(r"(?<=\w)\+(?=\w)", "", x) for x in entries]
        covers = _COVERS.get(wanted, wanted.casefold())
        if any(re.search(rf"\b(?:{covers})\b", x) for x in held):
            return MET, f"you hold class {wanted}"
        if facts.licences is not None and _recognised_list(listed):
            return UNMET, f"a driving licence of class {wanted} is asked and your licences do not include it"
        return UNKNOWN, f"a driving licence of class {wanted} is asked; I could not match your licences to it", "background.licences"
    if any(regulators.is_driving(x) for x in entries):
        return MET, "you hold a driving licence"
    if facts.licences is not None:
        if _recognised_list(listed):
            return UNMET, "a driving licence is asked and you have none"
        return UNKNOWN, "a driving licence is asked; I could not tell whether one of your listed licences is one", \
            "background.licences"
    return UNKNOWN, "a driving licence is asked and your profile lists none", "background.licences"


def _recognised_list(listed):
    """A stated list of licences settles "none" only when it is empty or every entry is plainly something else."""
    return all(regulators.holds_other_kind(x) or regulators.is_driving(x) for x in listed)


def _licence(need, facts, quote=""):
    if need["name"] == "professional registration":
        return _registration(need, facts, quote)
    if need["name"] == "licence":  # a licence the posting names in words I do not know: you answer
        return UNKNOWN, "a licence is asked that I could not identify; tell me whether you hold it", "background.licences"
    if need["name"] == "driving licence":
        return _driving(need, facts)
    kind = need["name"].split()[0]
    # the same licence under its German names
    words = ("forklift", "stapler", "flurförder", "truckkort", "truckförar", "truckbevis") if kind == "forklift" else (kind,)
    if facts.licences is not None:
        if any(any(w in held for w in words) for held in facts.licences):
            return MET, f"you hold a {need['name']}"
        return UNMET, f"a {need['name']} is asked and you have none"
    if any(w in " ".join(facts.qualifications).casefold() for w in words):
        return MET, f"you list a {need['name']}"
    return UNKNOWN, f"a {need['name']} is asked and your profile lists none", "background.licences"


# an examined nurse; an assistant or a trainee is not one
_NURSE = re.compile(r"pflegefach(?:frau|mann|kraft|person)|krankenschwester|(?:kranken|alten|kinder)(?:[\w-]*)pfleger(?:in)?\b|"
                    r"\bpfleger(?:in)?\b|(?:examen|ausbildung|examiniert\w*)\b[^,;]{0,40}pflege\b|"
                    r"(?:examen|ausbildung|examiniert\w*)\b[^,;]{0,40}(?:kranken|alten)pflege|\bnurse\b|"
                    r"\bregistered nursing\b", re.I)
_NOT_QUALIFIED = re.compile(r"helfer|assisten|\bassistant\b|\btrainee\b|\bapprentice", re.I)
_QUALIFICATION_FILLER = frozenset("""in of the and a an or for zur zum als der die das und für weiterbildung fortbildung
    qualification qualified certificate certification certified diploma zertifikat zertifizierung zertifiziert""".split())


def _words(text):
    """Whole words of a qualification, a woman's job title counted as the title."""
    return {re.sub(r"(?<=\w{5}(?:er|or))(?:[:*_/-]?in)$", "", w)
            for w in re.findall(r"[^\W\d_]{2,}", str(text).casefold())} - _QUALIFICATION_FILLER


def _levels(text):
    return [int(n) for n in re.findall(r"\blevel\s*(\d)", str(text), re.I)]


def _finished(facts):
    return [q for q in facts.qualifications if not _ONGOING.search(q) and not re.search(r"\blaufend|in ausbildung", q, re.I)]


def _holds(training, facts):
    """One qualification of yours has every word of the name and, where a level is asked, that level or a higher one."""
    # "ACCA or CIMA qualified": either; a level with no name ("Level 3 qualification") says too little to be shown
    names = re.split(r"[/,]|\s(?:or|oder)\s", training["words"])
    return any(wanted and wanted <= _words(q)
               and (training["level"] is None or max(_levels(q), default=0) >= training["level"])
               for q in _finished(facts) for wanted in map(_words, names))


# what facts state as a teaching qualification: a teaching degree or a teaching licence (BSEd, B.Ed, Lehramt, PGCE, the
# Philippine LET, a "licensed teacher"); a study field alone is not one
_TEACHING = re.compile(r"\bteacher\b|\bteaching (?:licen[cs]e|certificate|credential|degree|qualification)|\bb\.?s?ed\b|"
                       r"\b(?:bachelor|master)s? (?:of|in) (?:\w+ )?(?:education|teaching)\b|\blehramt|\blehrer|\bpgce\b|\bpgde\b|"
                       r"\bqts\b|\blicensure examination for teachers\b|\bLET\b(?=\s*[-(,)]|\s*$)", re.I)


def _profession(name, facts):
    if name == "teacher":
        return any(_TEACHING.search(q) and not _NOT_QUALIFIED.search(q) for q in _finished(facts) + list(facts.licences or []))
    if name == "pflege":
        return any(_NURSE.search(q) and not _NOT_QUALIFIED.search(q) for q in _finished(facts))
    return any(re.search(rf"\b{re.escape(name)}\b", q, re.I) and not _NOT_QUALIFIED.search(q) for q in _finished(facts))


def _certification(need, facts):
    if need.get("check"):  # not having listed a check says nothing about whether you can show it
        recorded = _recorded(facts)
        shown = " . ".join(facts.qualifications + (facts.licences or []) + recorded)
        own = need.get("shown_by")  # an exam or credential is shown by its own name, not by a look-alike
        if (re.search(own, shown, re.I) if own else duties.shows(need["check"], shown)):
            return MET, "your qualifications show it"
        return UNKNOWN, f"{need['check']}: have it, or be ready to get it"
    missing = [t["label"] for t in need.get("training", []) if not _holds(t, facts)]
    named = ", ".join(missing)[:120]
    if need["field"]:
        if _profession(need["name"], facts):
            if missing:
                return UNKNOWN, f"{named} is also asked; your qualifications do not show it", "qualifications"
            return MET, "your qualifications show it"
        if facts.fields_said and need["field"] not in facts.families:
            return UNMET, f"a professional qualification is asked ({need['name']}) in a field you did not study"
        return UNKNOWN, f"a professional qualification is asked ({need['name']}); your qualifications do not show it", \
            "qualifications"
    if need.get("training"):
        if not missing:
            return MET, "your qualifications show it"
        return UNKNOWN, f"{named} is asked; your qualifications do not show it", "qualifications"
    # whole words only: "Pflegefachfrau" is not shown by sharing a beginning with "Pflegedienstleitung"
    asked = _words(need["name"])
    if any(_words(q) and _words(q) <= asked and max(_levels(q), default=0) >= max(_levels(need["name"]), default=0)
           for q in _finished(facts)):
        return MET, "your qualifications show it"
    # a completed degree is above any school-leaving certificate; grades in named subjects are another matter
    if (qualifications.isced(need["name"]) == 3 and facts.level >= DEGREE_LEVELS.index("bachelor")
            and not _SUBJECTS.search(need["name"]) and len(_PAPERS.findall(need["name"])) <= 1):  # nothing else asked
        return MET, f"your {DEGREE_LEVELS[facts.level]} level covers it"
    return UNKNOWN, "a certificate is asked that your qualifications do not show", "qualifications"


def _city(text):
    name = re.sub(r"^(?:the\s+)?(?:greater\s+)?", "", str(text or "").casefold()).strip(" .,")
    return _CITY.get(name, name)


def _residence(need, facts):
    home = facts.profile.get("location", {})
    mine, theirs = _city(home.get("city")), _city(need["place"])
    relocate = str(home.get("relocate", "")).lower()
    if not mine:
        return UNKNOWN, f"applicants are expected to live in {need['place']}; your profile names no city", "location.city"
    if f"{theirs} ".startswith(f"{mine} ") or f"{mine} ".startswith(f"{theirs} "):
        return MET, "you live there"
    if relocate == "no" and not places.names_region(need["place"]):
        return UNMET, f"applicants must live in or near {need['place']} and you will not move"
    return UNKNOWN, f"applicants are expected to live in or near {need['place']}"


_NIGHTS_ONLY = re.compile(r"dauernacht|\bpermanent night|\bnights? only\b|ausschließlich[^.;]{0,20}nacht", re.I)


def _hours(need, facts, vacancy):
    if need.get("duty"):
        if _NIGHTS_ONLY.search(need["quote"]):
            return UNKNOWN, "permanent night work is asked; confirm that you can"
        return UNKNOWN, "shifts, weekends or fixed times are asked; confirm that you can"
    limits = [facts.profile.get("search", {}).get("max_hours_per_week"),
              facts.profile.get("authorisation_hours", {}).get(str(vacancy.get("country") or "").upper())]
    limits = [float(x) for x in limits if x]
    if not limits:
        wished = [str(t).lower() for t in facts.profile.get("employment_types", [])]
        if "full-time" in wished and 35 <= need["low"] <= 41 or not wished:
            return None
        return {"status": UNKNOWN, "routine": True,
                "why": f"{need['high']} hours a week are stated; confirm that this suits you"}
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


# what you answered to "do you meet this?" about one sentence -> the status it gives that requirement
ANSWERS = {"yes": (MET, "you answered that you meet this"),
           "partly": (TRANSFERABLE, "you answered that yours is only related"),
           "no": (UNMET, "you answered that you have nothing like this")}
# hours, shifts and routine checks are things you can do or not, not things you have something similar to
CAN_ANSWERS = {"yes": "you answered that you can", "no": "you answered that you cannot"}


def sentence_key(text):
    """A sentence or a name as it is compared with the ones you answered: its words, whatever the punctuation."""
    return " ".join(re.findall(r"\w+", str(text).casefold()))


def answer_key(kind, sentence, company):
    """One [[confirmed]] entry belongs to one sentence of one employer: "comparable experience" means something else
    in another employer's advert."""
    return str(kind), sentence_key(sentence), sentence_key(company)


def requirements(vacancy, profile):
    """-> [{"type", "mandatory", "status", "quote", "why"}], in the order read. Experience years also carry "years",
    and an item waiting on a fact of yours carries "fact"."""
    facts = Facts(profile)
    found = []
    answered = {answer_key(a.get("type"), a.get("sentence"), a.get("employer")): str(a.get("answer"))
                for a in profile.get("confirmed", [])}
    read = needs.read(vacancy)
    # "3 years in X" is one demand: judged with the years, not a second time as "experience in X"
    counted = {n["quote"] for n in read if n["type"] == "experience_years" and n.get("areas") and n["mandatory"]}
    for need in read:
        if need["type"] == "residence" and _city(need["place"]) in COUNTRIES:
            continue  # a country is judged with the other statements about who may apply
        if need["type"] == "experience_area" and need["quote"] in counted:
            continue
        outcome = (_hours(need, facts, vacancy) if need["type"] == "hours" else
                   _licence(need, facts, need["quote"]) if need["type"] == "licence" else
                   _COMPARE[need["type"]](need, facts))
        if outcome is None:
            continue
        item = {"type": need["type"], "mandatory": need["mandatory"], "status": "", "quote": need["quote"], "why": ""}
        # what an answer is about: the line, and which of its requirements where it holds several
        about = f"{need['quote']} [{need['part']}]" if need.get("part") else need["quote"]
        if need.get("part"):
            item["ask"] = about
        if need["type"] == "experience_years":
            item["years"] = need["years"]
        if isinstance(outcome, dict):  # the number turned out to be a question of the area itself
            item.update(outcome)
            item.pop("years", None)
        else:
            item["status"], item["why"] = outcome[:2]
            if len(outcome) > 2:
                item["fact"] = outcome[2]
        if need.get("routine"):
            item["routine"] = True
        # your own answer settles what the facts left open; it never overrides what they already show
        if item["status"] in (UNKNOWN, TRANSFERABLE):
            item["answerable"] = True
            item["answers"] = list(ANSWERS)  # "partly" is shown to you as "related"
            given = answered.get(answer_key(item["type"], about, vacancy.get("company")))
            if not given and need["type"] == "hours" and not need.get("duty"):
                # the same hours said in another sentence of the posting: one answer settles both
                for other in read:
                    if (other is not need and other["type"] == "hours" and not other.get("duty")
                            and (other["low"], other["high"]) == (need["low"], need["high"])):
                        given = answered.get(answer_key("hours", f"{other['quote']} [{other['part']}]" if other.get("part")
                                                        else other["quote"], vacancy.get("company")))
                        if given:
                            break
            if given in ANSWERS:
                item["status"], item["why"] = ANSWERS[given]
                if need["type"] == "hours" or need.get("routine"):
                    item["why"] = CAN_ANSWERS.get(given, item["why"])
                item["answered"] = given
                item.pop("fact", None)
        found.append(item)
    return found


def tidy(rows):
    """The rows as they are shown: one for each statement, and none that only says a check could not be made.

    Two rows with the same type, status and meaning whose quotes are the same sentence (one inside the other, as when a
    title line and a "Location:" line say it) are one row. An open authorisation row with no answer controls and no
    fact to add ("No country given, so work authorisation cannot be checked") is dropped: the note stays
    among the reasons, and the question itself is the row of the sentence that asks for the right to work."""
    kept = []
    for row in rows:
        twin = next((o for o in kept if row.get("type") == "hours" == o.get("type") and not row.get("duty")
                     and row.get("status") == o.get("status") and row.get("why") == o.get("why")
                     and row.get("answered") == o.get("answered") and bool(row.get("routine")) == bool(o.get("routine"))), None)
        if twin is not None:  # the same hours named in two sentences are one question; what is asked stays asked
            twin["mandatory"] = bool(twin["mandatory"] or row["mandatory"])
            continue
        if (row.get("type") == "authorisation" and row.get("status") == "unknown" and not row.get("answerable")
                and not row.get("fact")):
            continue
        key = sentence_key(row.get("quote"))
        if key and any(o.get("type") == row.get("type") and o.get("status") == row.get("status")
                       and sentence_key(o.get("why")) == sentence_key(row.get("why"))
                       and (sentence_key(o.get("quote")) in key or key in sentence_key(o.get("quote")))
                       and sentence_key(o.get("quote")) for o in kept):
            continue
        kept.append(row)
    return kept


def policy_of(profile):
    """[screening] policy; "balanced" unless said. The older experience_shortfall = "block" means "strict"."""
    table = profile.get("screening", {})
    chosen = str(table.get("policy") or "").lower()
    if chosen in POLICIES:
        return chosen
    return "strict" if str(table.get("experience_shortfall", "")).lower() == "block" else "balanced"


def findings(found, profile):
    """-> [(severity, text)]: one line, and so one open point, per requirement asked and not met.

    Years of experience are worded by `screening`; every severity comes from `severity`."""
    policy = policy_of(profile)
    out = []
    for item in found:
        if item["type"] == "experience_years":
            continue
        level = severity(item, policy)
        if level:
            why = item["why"]
            out.append((level, f'{why[0].upper()}{why[1:]}: "{item["quote"][:150]}"'))
    return list(dict.fromkeys(out))
