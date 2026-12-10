"""Licences, and skills a posting lists as requirements that your profile does not name."""
import functools
import re

from ..workspace import demo_resource
from . import sections
from .common import PREFERRED, sentences

_LICENCE = re.compile(r"\bdriv(?:ing|er'?s?|er’s)[- ]licen[cs]e\b|\bführerschein\b|\bfahrerlaubnis\b", re.I)
_NO_LICENCE = re.compile(r"\b(?:no|not|kein\w*|ohne)\b", re.I)


def licence(text, profile):
    """A profile that lists no licence is silent about it, so this only ever asks."""
    if _LICENCE.search(" ".join(map(str, profile.get("qualifications", [])))):
        return []
    for sentence in sentences(text):
        if _LICENCE.search(sentence) and not PREFERRED.search(sentence) and not _NO_LICENCE.search(sentence):
            return [("review", f'A driving licence is asked and your profile lists none: "{sentence[:150]}"')]
    return []


@functools.lru_cache(maxsize=1)
def _vocabulary():
    found = []
    for line in demo_resource("skills.txt").read_text(encoding="utf-8").splitlines():
        if line.strip() and not line.startswith("#"):
            names = [n.strip() for n in line.split("|") if n.strip()]
            parts = [re.escape(n) if len(n) <= 2 else f"(?i:{re.escape(n)})" for n in sorted(names, key=len, reverse=True)]
            found.append((names, re.compile(rf"(?<![\w+#.-])(?:{'|'.join(parts)})(?![\w+#-])")))
    return found


def missing_skills(text, profile):
    """Skills named in the requirements section that you do not list: a question when they outnumber the ones you do."""
    listed, wished = sections.split(text)
    wanted = " . ".join(s for s in sorted(listed - wished) if not PREFERRED.search(s))
    if not wanted:
        return []
    mine = {str(s).casefold() for s in profile.get("skills", [])}
    held, missing = [], []
    for names, pattern in _vocabulary():
        if pattern.search(wanted):
            (held if mine & {n.casefold() for n in names} else missing).append(names[0])
    if len(missing) >= 2 and len(missing) > len(held):
        return [("review", "The requirements name skills your profile does not list: " + ", ".join(sorted(missing)[:6]))]
    return []


# study fields in a few broad families; a posting that names fields none of which is yours is a question
_FAMILIES = {
    "computing": r"informatik|informatics|computer science|software engineering|data science|information (?:systems|technology)|"
                 r"wirtschaftsinformatik|computing",
    "business": r"business|bwl|betriebswirtschaft\w*|wirtschaft\w*|economics|vwl|management|finance|accounting",
    "engineering": r"engineering|ingenieur\w*|maschinenbau|elektrotechnik|mechatronik\w*",
    "mathematics and science": r"mathemati\w*|physics|physik|statistics|statistik|chemistry|chemie|biology|biologie|"
                               r"naturwissenschaft\w*|stem\b|mint\b",
    "psychology": r"psychology|psychologie|psychology-based",
    "marketing and communication": r"marketing|communications?\b|kommunikation\w*|journalism\w*|medien\w*|media studies",
    "law": r"law\b|jura|rechtswissenschaft\w*",
    "social sciences": r"social science\w*|sozialwissenschaft\w*|sociology|soziologie|political science|politikwissenschaft\w*|"
                       r"pedagogy|pädagogik",
    "design": r"design|architecture|architektur",
    "health": r"medicine|medizin\w*|nursing|pflege\w*|pharma\w*",
}
_FAMILY = {name: re.compile(rf"\b(?:{words})", re.I) for name, words in _FAMILIES.items()}
_STUDY = re.compile(r"\bdu studierst\b|\bsie studieren\b|\bstudium\b|\bstudiengang\w*|\bhochschulabschluss\b|"
                    r"\b(?:degree|bachelor\w*|master\w*|studies|studying)\b[^.;]{0,25}\b(?:in|of)\b", re.I)
_ANY_FIELD = re.compile(r"\bany (?:field|discipline|subject|major|background)\b|\ball (?:disciplines|fields|majors)\b|"
                        r"\begal welche|fachrichtung (?:egal|ist egal)", re.I)


def _families(text):
    found = {name for name, pattern in _FAMILY.items() if pattern.search(text)}
    if re.search(r"business informatics|wirtschaftsinformatik", text, re.I):
        found |= {"business", "computing"}
    return found


def study_field(text, profile):
    """A degree or study asked in named fields, none of which your qualifications belong to."""
    listed, wished = sections.split(text)
    own = " . ".join(map(str, [*profile.get("qualifications", []), *profile.get("authorisation_conditions", {}).values()]))
    mine = _families(own)
    asked, evidence = set(), ""
    for sentence in sentences(text):
        if (sentence not in listed or sentence in wished or PREFERRED.search(sentence) or not _STUDY.search(sentence)
                or _ANY_FIELD.search(sentence)):
            continue
        named = _families(sentence)
        if named:
            asked |= named
            evidence = evidence or sentence
    if asked and not asked & mine:
        return [("review", f'The study field asked is not one your qualifications show: "{evidence[:150]}"')]
    return []
