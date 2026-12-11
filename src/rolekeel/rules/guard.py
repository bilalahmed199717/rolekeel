"""A name of a field of work must read as a name of a field of work.

Requirement findings quote "experience in <area>". An area taken from the middle of a sentence can be a fragment
("way", "translate", "expected Automotive", "working at Canonical", "career-defining", "e.g."). `clean_area` returns the
area as a plain noun phrase, or None when nothing in the text is one, and the finding is then not shown at all: a missing
note is better than one that reads as broken.

The word lists are data: English and German here, every other language in its pack (`guard`: function, verbs, generic).
"""
import functools
import re

_FUNCTION = """a an the of in at on to with by for and or is are be was were will would can could may might do does did has have had
    this that these those it its their our your you we they who which what when where how not no if as from into over under about
    each every any some such other more most than then also both either well very much many few new etc usw u.a ua""".split()
_FUNCTION_DE = """der die das den dem des ein eine einen einem einer eines und oder mit von für im in an auf bei zu zum zur als
    ist sind wird werden sein sich auch nicht kein keine wie bis aus nach über unter dieser diese dieses""".split()
# verbs and verb forms that begin a clause rather than name a field
_VERBS = """translate translates translated translating build builds built building run runs ran running work works worked working
    use uses used using make makes made making expect expected expecting need needs needed needing require required requires
    have having has hold holding provide providing provided deliver delivering delivered create creating created develop
    developing developed manage managing managed lead leading led support supporting supported ensure ensuring maintain
    maintaining maintained improve improving improved drive driving driven grow growing grown join joining joined help helping
    helped take taking taken get getting got give giving given set setting see seeing know knowing known understand understanding
    handle handling handled perform performing performed apply applying applied operate operating operated design designing
    designed implement implementing implemented analyse analyze analysing analyzing communicate communicating collaborate
    collaborating contribute contributing demonstrate demonstrated demonstrating establish established define defined defining
    bring bringing brought show showing shown prove proven proving ship shipping shipped speak speaking spoken write writing
    written read reading learn learning learned deal dealing dealt turn turning turned solve solving solved reach reaching
    translate unterstützen entwickeln arbeiten betreuen erstellen durchführen führen sein haben""".split()
# nouns and adjectives that carry no field of work by themselves
_GENERIC = """way ways manner kind kinds type types sort lot bit thing things part parts case time times order basis level levels
    experience experiences expertise knowledge background skill skills ability abilities area areas field fields domain domains
    environment environments setting settings role roles position positions company companies team teams business year years
    career careers professional relevant related similar comparable equivalent strong solid proven prior previous good great
    excellent extensive significant substantial demonstrated practical hands-on real-world real world wide broad deep high
    consumption expected typical general various several multiple different diverse like same own best top key main major minor
    first second third last next current existing present future former recent project projects work works task tasks
    erfahrung bereich bereiche umfeld bereichen position rolle rollen jahre berufserfahrung kenntnisse gute sehr fundierte
    einschlägige relevante ähnliche vergleichbare""".split()
_LEAD_ONLY = frozenset(_FUNCTION + _FUNCTION_DE)
# adjectives that only say how much or how good: dropped from the front of an area, never from the middle
_FILLER = frozenset("""expected relevant related similar comparable equivalent strong solid proven prior previous good great excellent
    extensive significant substantial demonstrated practical hands-on real-world wide broad deep high general various several
    multiple different diverse best top key main current existing recent successful professional commercial industry
    einschlägige relevante ähnliche vergleichbare gute fundierte langjährige mehrjährige erste""".split())
_HEADLESS = frozenset("way ways manner kind kinds sort sorts lot bit thing things type types part order case terms basis".split())
_EMPLOYER = re.compile(r"^(?:working|work|worked|employed|based)\s+(?:at|for|with|by)\b|^(?:bei|chez|en la empresa|na empresa)\b", re.I)
_EXAMPLE_LEAD = re.compile(r"^\W*(?:e\.?\s?g\.?|i\.?\s?e\.?|z\.?\s?b\.?|etc\.?|such as|including|incl\.?|like|e\.?g)\W*", re.I)
_ONLY_PUNCT = re.compile(r"^[\W_]*$")
_ADJECTIVE_COMPOUND = re.compile(r"^[\w]+-(?:defining|driven|based|oriented|focused|centric|minded|related|ready|first)$", re.I)
_TOKEN = re.compile(r"[^\s/]+")


@functools.lru_cache(maxsize=64)
def _extra(function, verbs, generic):
    return (frozenset(re.findall(r"[^\W\d_][\w'’-]*", function.casefold())),
            frozenset(re.findall(r"[^\W\d_][\w'’-]*", verbs.casefold())),
            frozenset(re.findall(r"[^\W\d_][\w'’-]*", generic.casefold())))


def _strip(token):
    return token.strip(" \t.,:;!?()[]\"'“”‘’").casefold()


def clean_area(text, words=None):
    """-> the area as a plain phrase, or None. `words` is a pack's `guard` table (function, verbs, generic)."""
    function, verbs, generic = _extra(*(str((words or {}).get(k, "")) for k in ("function", "verbs", "generic")))
    function = function | _LEAD_ONLY
    verbs = verbs | frozenset(_VERBS)
    generic = generic | frozenset(_GENERIC) | function
    text = str(text or "").strip()
    if not text or _EXAMPLE_LEAD.match(text) or _ONLY_PUNCT.match(text) or _EMPLOYER.match(text):
        return None  # a list of examples with no noun before it is not an area
    tokens = _TOKEN.findall(text)
    # take away what introduces the area, never what is the area: articles, prepositions, "expected", "working"
    while tokens and (_strip(tokens[0]) in function or _strip(tokens[0]) in verbs
                      or _strip(tokens[0]) in _FILLER and len(tokens) > 1):
        if _strip(tokens[0]) in ("working", "work") and len(tokens) > 1 and _strip(tokens[1]) in ("at", "for", "bei"):
            return None  # an employer, not a field
        tokens.pop(0)
    while tokens and (_strip(tokens[-1]) in function or _strip(tokens[-1]) in ("etc", "etc.", "usw")):
        tokens.pop()
    if not tokens:
        return None
    content = [t for t in tokens if _strip(t) and _strip(t) not in function and _strip(t) not in generic
               and _strip(t) not in verbs and not _ADJECTIVE_COMPOUND.match(_strip(t)) and re.search(r"[^\W\d_]", t)]
    if not content:
        return None
    # a sentence fragment rather than a noun phrase: begins with a word that heads nothing, is too long, or holds a verb
    if _strip(tokens[0]) in _HEADLESS or len(tokens) > 8:
        return None
    if len(tokens) >= 5 and any(_strip(t) in verbs for t in tokens[1:]):
        return None
    if len(tokens) > 3 and sum(1 for t in tokens if _strip(t) in verbs or _strip(t) in function) * 2 > len(tokens):
        return None
    return " ".join(tokens).strip(" ,.;:")


def plain(text, words=None):
    """True when the text is a plain name of a field (what `clean_area` would keep unchanged)."""
    return clean_area(text, words) is not None
