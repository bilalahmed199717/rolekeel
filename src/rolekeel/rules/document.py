"""One posting, read once: its lines with the section each stands in, and the sentences of every line.

A section is what the heading above a line says it holds. Lines before any heading, or under a heading this module does
not know, have the section "". Quotes are always sentences of the posting itself.
"""
import functools
import re
from typing import NamedTuple

from .common import sentences

REQUIREMENTS, PREFERRED_SECTION, TASKS, CONDITIONS, BENEFITS, ABOUT = (
    "requirements", "preferred", "tasks", "conditions", "benefits", "about")


class Sentence(NamedTuple):
    text: str
    section: str


# first match wins: "preferred qualifications" is not "qualifications", "what we offer" is not "what you offer"
_HEADINGS = tuple((section, re.compile(pattern, re.I)) for section, pattern in (
    (PREFERRED_SECTION, r"^(?:nice[- ]to[- ]haves?\b|(?:preferred|bonus|desirable|desired|additional)\b[^.]{0,40}$|good to have|"
                        r"(?:a )?plus(?:es)?\b|bonus points|even better|it(?:'|’)?s a (?:plus|bonus)|extra (?:points|credit)|"
                        r"von vorteil|w(?:ü|ue)nschenswert|das w(?:ä|ae)re|idealerweise\W*$|pluspunkte|optional\W*$)"),
    (BENEFITS, r"^(?:what we(?:'|’)?ll? ?(?:offer|provide)|what(?:'|’)?s in it|we offer|our offer|benefits\b|perks\b|"
               r"compensation|salary\b|(?:unsere?|our|your|deine|ihre) (?:benefits|perks)|wir bieten|das bieten wir|was wir (?:dir |ihnen |euch )?bieten|unser angebot|"
               r"deine (?:benefits|vorteile)|ihre (?:benefits|vorteile)|vorteile\b|was dich erwartet bei uns|"
               r"was du bekommst|darauf kannst du dich freuen|how to apply|so (?:bewirbst|läuft)|bewerbung\W*$|"
               r"application process|hiring process|interview process|equal opportunity|datenschutz)"),
    (ABOUT, r"^(?:about (?:us|the (?:company|team))|who we are|why (?:us|join|work)|(?:ü|ue)ber uns|wer wir sind|"
            r"was uns (?:antreibt|ausmacht)|our (?:company|mission|values|story)|das sind wir|dein ansprechpartner|contact\b)"),
    (TASKS, r"^(?:(?:deine|ihre|die|your|key|main) )?(?:aufgaben|tasks\b|responsibilities|duties|mission\b|rolle\b)|"
            r"^(?:what you(?:'|’| wi)?ll (?:do|be doing|get to do|own)|what you do|das (?:machst|erwartet) (?:du|dich)|"
            r"was (?:du bei uns machst|dich erwartet|sie erwartet|deine aufgaben)|about the (?:role|job|position)|"
            r"the (?:role|opportunity)\W*$|role (?:overview|description|summary)|job description|in this role|"
            r"deine mission|dein job\b|your impact|worum es geht)"),
    (CONDITIONS, r"^(?:rahmenbedingungen|eckdaten|facts?\W*$|conditions\b|the details|good to know|das solltest du wissen)"),
    (REQUIREMENTS, r"(?:requirements?|qualifications?|qualifikation\w*|must[- ]haves?|anforderung\w*)\b|"
                   r"^(?:(?:dein|ihr|your|das) )?(?:\w+[- ])?(?:profil|profile)\b|"
                   r"^(?:what you(?:'|’|´| wi)?(?:ll| will)?\s*(?:bring|need|have|offer)|what we(?:'|’)?(?:re| are)?\s*"
                   r"(?:looking for|expect|need)|who you are|who we(?:'|’)?re looking for|about you\b|you(?:'|’)?re\b|you are\b|"
                   r"you (?:have|bring|offer|should have|might be)|skills\b|your (?:skills|experience|background)|"
                   r"das (?:bringst du|solltest du|bringen sie|zeichnet (?:dich|sie)|macht dich aus|erwarten wir|"
                   r"wünschen wir)|was du (?:mit(?:bringst|bringen)|brauchst)|was (?:sie|ihr) mitbring|"
                   r"was wir (?:uns )?(?:wünschen|erwarten|suchen)|wir (?:erwarten|wünschen)|womit du|wen wir suchen|"
                   r"damit (?:überzeugst|punktest)|(?:experience|skills) (?:and|&)|ideal candidate|"
                   r"the (?:person|candidate)\b|du passt\b|das passt\b|das bist du\b|dein background\b|what makes you\b|"
                   r"du solltest dich bewerben|you should apply\b|(?:please )?apply if\b|you(?:'|’| wi)?ll (?:thrive|succeed)|you may be a (?:good |great )?fit)"),
))

@functools.lru_cache(maxsize=1)
def _all_headings():
    """The headings of English and German, widened by the headings of every language pack."""
    from . import lang  # a pack adds the way its language heads a section; imported late (packs read this module)
    added = lang.headings()
    return tuple((section, re.compile(f"(?:{pattern.pattern})|^(?:{'|'.join(added[section])})", re.I) if section in added else pattern)
                 for section, pattern in _HEADINGS)


_HEADING_START = re.compile(r"(?:your|our|dein\w*|ihr\w*|what|das|was|who|about|wen|wir|the ideal|du solltest|you should)\b", re.I)
_BULLET = re.compile(r"^\s*(?:[-*•·‣▪◦►✓✔→]|\d{1,2}[.)])\s+")
_DECORATION = re.compile(r"^[^\w]+|[^\w?!)]+$")


def _heading(line):
    """-> the section a line opens, "" for a heading this module does not know, None when it is no heading."""
    text = line.strip()
    if not text or len(text) > 80 or _BULLET.match(line) or text.endswith((".", ",", ";")):
        return None
    text = _DECORATION.sub("", text)
    words = len(text.split())
    # a heading is short, or opens the way headings do; "You are fluent in German" and "3 years of x" are content
    if words > 9 or any(c.isdigit() for c in text) or (
            words > 4 and not line.rstrip().endswith((":", "?")) and not text.isupper()
            and not _HEADING_START.match(text)):
        return None
    for section, pattern in _all_headings():
        if pattern.search(text):
            return section
    # a title in capitals ends whatever came before it, even when it is not recognised
    return "" if text.isupper() and len(text.split()) >= 2 else None


@functools.lru_cache(maxsize=4000)
def parse(description):
    """-> a tuple of Sentence(text, section), in the order of the posting. Heading lines are left out."""
    section, found = "", []
    for line in str(description or "").split("\n"):
        opened = _heading(line)
        if opened is not None:
            section = opened
            continue
        stripped = _BULLET.sub("", line).strip()
        found += [Sentence(s, section) for s in sentences(stripped)]
    return tuple(found)
