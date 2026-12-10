"""Which sentences of a posting stand under a "requirements" heading and which under a "nice to have" one."""
import functools
import re

from .common import sentences

_REQUIREMENTS = re.compile(
    r"^\W*(?:(?:minimum|minimal|basic|required|key)\s+)?(?:requirements?|qualifications)\b|^\W*must[- ]haves?\b|"
    r"^\W*you might be a (?:good|great) fit|^\W*you are\s*:|^\W*(?:deine |ihre )?qualifikation|"
    r"^\W*(?:what you(?:'|’|´)?(?:ll)?\s*(?:bring|need|have)|what we(?:'|’)?(?:re| are)\s+looking for|who you are|about you|"
    r"your (?:profile|skills|experience|background)|you (?:have|bring|should have)|(?:dein|ihr) (?:\w+[- ])?profil|"
    r"das bringst du(?: \w+)? mit|das solltest du mitbringen|das bringen sie mit|anforderungen|was du mitbringst|"
    r"was sie mitbringen|womit du|wir erwarten|(?:skills|experience) (?:and|&) (?:experience|qualifications|skills)|"
    r"our expectations|requirements profile|profil)\b", re.I)
_PREFERRED_HEADING = re.compile(
    r"^\W*(?:nice[- ]to[- ]haves?|(?:preferred|bonus|desirable|additional)\b[^.]{0,30}$|good to have|(?:a )?plus(?:es)?\b|"
    r"bonus points|even better|it(?:'|’)?s a plus|von vorteil|w(?:ü|ue)nschenswert|das w(?:ä|ae)re)", re.I)
_NOT_REQUIREMENTS = re.compile(
    r"^\W*(?:what we offer|we offer|benefits|perks|why |"
    r"about (?:us|the company|the team|the role)|what you(?:'|’)?ll (?:do|get)|your (?:tasks|responsibilities)|"
    r"responsibilities|(?:deine|ihre) aufgaben|aufgaben|wir bieten|das bieten wir|unser angebot|(?:ü|ue)ber uns|"
    r"how to apply|our (?:offer|benefits)|was wir (?:dir |ihnen |euch )?bieten|was dich erwartet|was sie erwartet|"
    r"was du bekommst|darauf kannst du dich freuen)", re.I)


@functools.lru_cache(maxsize=4000)
def split(text):
    """-> (sentences under a requirements heading, sentences under a "nice to have" heading)."""
    inside, required, preferred = None, set(), set()
    for line in str(text or "").split("\n"):
        heading = len(line.strip()) <= 70
        if heading and _PREFERRED_HEADING.search(line):
            inside = preferred
        elif heading and _NOT_REQUIREMENTS.search(line):
            inside = None
        elif heading and _REQUIREMENTS.search(line):
            inside = required
        elif inside is not None:
            inside.update(sentences(line))
    return frozenset(required), frozenset(preferred)
