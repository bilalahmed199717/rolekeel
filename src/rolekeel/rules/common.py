"""Shared by the wording rules."""
import functools
import re

RANK = {"none": 0, "a1": 1, "a2": 2, "b1": 3, "b2": 4, "c1": 5, "c2": 6, "native": 7}

PREFERRED = re.compile(r"(von vorteil|\bplus\b|advantag\w*|preferred|wünschenswert|nice[- ]to[- ]have|bonus|welcome|"
                       r"\basset\b|optional|ideally|idealerweise|gerne|desirable|beneficial|vorzugsweise|\bbevorzugt\b|hilfreich)", re.I)
# every requirement, years included, is "only wished for" by the same words
_WISHED = re.compile(
    PREFERRED.pattern[:-1] + r"|bestenfalls|optimalerweise|im idealfall|would be (?:an? )?(?:great|nice|good|helpful|big)|"
    r"\ba bonus\b|\bnot (?:a )?(?:requirement|required|necessary)\b|kein muss|\bgern(?:e)? gesehen\b|pluspunkt|"
    r"erfahrung\w*\b[^.;]{0,40}\b(?:wäre[n]? (?:gut|schön|toll)|"
    r"(?:ist|sind) willkommen))", re.I)
# "gerne" and "welcome" describe attitude as often as a wish ("du gehst gerne"): only these make a wish of a sentence
_SOFT_ONLY = re.compile(r"\bgerne?\b(?!\s+gesehen)", re.I)


_GLADLY_SEEN = re.compile(r"(?i)^\W*gern(?:e)? (?:erste )?(?:vor)?erfahrung")  # "Gern Vorerfahrung im ..."


@functools.lru_cache(maxsize=60000)  # the same sentences come back across postings; the answer is a bool
def wished(text):
    if _GLADLY_SEEN.search(text):
        return True
    return bool(_WISHED.search(_SOFT_ONLY.sub(" ", text)))


NEGATED = re.compile(r"(\bkeine\b|\bno\b|not (required|necessary|needed)|nicht (erforderlich|notwendig|nötig)|"
                     r"\bohne\b|without)", re.I)
LEVEL_WORD = re.compile(r"\b(a1|a2|b1|b2|c1|c2)\b", re.I)


NAMES = ("afrikaans", "albanian", "amharic", "arabic", "armenian", "azerbaijani", "bengali", "bosnian", "bulgarian",
         "burmese", "cantonese", "catalan", "chinese", "croatian", "czech", "danish", "dutch", "english", "estonian",
         "farsi", "filipino", "finnish", "french", "georgian", "german", "greek", "gujarati", "hausa", "hebrew",
         "hindi", "hungarian", "icelandic", "igbo", "indonesian", "italian", "japanese", "kannada", "kazakh", "khmer",
         "korean", "kurdish", "latvian", "lithuanian", "malay", "malayalam", "mandarin", "marathi", "mongolian",
         "nepali", "norwegian", "pashto", "persian", "polish", "portuguese", "punjabi", "romanian", "russian",
         "serbian", "sindhi", "sinhala", "slovak", "slovenian", "somali", "spanish", "swahili", "swedish", "tagalog",
         "tamil", "telugu", "thai", "turkish", "ukrainian", "urdu", "uzbek", "vietnamese", "yoruba", "zulu", "welsh", "gaelic")

# People write a language under several names; levels are compared under one.
ALIASES = {"deutsch": "german", "englisch": "english", "filipino": "tagalog", "farsi": "persian",
           "mandarin": "chinese"}
# A requirement is blocked on only when the sentence is plain. A "not", "or" or "without" makes it a matter for a person.
# ("C1 or above" names a minimum and offers no choice)
DOUBT = re.compile(r"\bnot\b|n't\b|\bnor\b|\bor\b(?!\s+(?:above|higher|better)\b)|\bwithout\b|\bif\b|\bunless\b", re.I)
STRONG = re.compile(r"\b(?:required|requirement|needed|necessary|mandatory|compulsory|essential|prerequisite|must|"
                    r"erforderlich|zwingend)\b", re.I)
# Words that show a sentence is about using a language, not about a country.
LANGUAGE_CUE = re.compile(r"fluen|native|proficien|bilingu|multilingu|trilingu|speak|spoken|written|language|convers|"
                          r"communicat|mother tongue|\b(?:a1|a2|b1|b2|c1|c2|level)\b|sprach|kenntnis|fließend|muttersprach", re.I)


_LANGUAGE_NAMES = re.compile(r"\b(?:german|deutsch\w*|english|englisch\w*)", re.I)


_OWN_QUALITY = re.compile(r"\b(?:sowie|und|and)\s+(?:sehr\s+)?(?:gute\w*|good|solide\w*|sichere\w*|basic|grundlegende)\s+"
                          r"(?:german|deutsch|english|englisch)", re.I)


_OWN_WORD = re.compile(r"\b(?:sowie|und|and)\s+(?:sehr\s+)?(?:gute\w*|good|solide\w*|sichere\w*|basic|grundlegende)\s*$",
                       re.I)


def cefr_for(sentence, language):
    """The CEFR level the sentence attaches to "german" or "english". Each level belongs to the nearest language name;
    one level for two names ("English and German at C1") counts for both; "C1/C2" asks for the lower one."""
    names = list(_LANGUAGE_NAMES.finditer(sentence))
    levels = list(LEVEL_WORD.finditer(sentence))
    if not names or not levels:
        return None
    spoken = {"german" if n.group(0).lower()[0] in "gd" and not n.group(0).lower().startswith("eng") else "english"
              for n in names}
    found = []
    for level in levels:
        def distance(name):
            low, high = sorted([(name.start(), name.end()), (level.start(), level.end())])
            # "Deutsch (C2) / Englisch": a level does not reach across a slash that parts two statements ("C1/C2" does not)
            between = sentence[low[1]:high[0]]
            # nor across "... (C2) sowie gute Englischkenntnisse", where the second language has its own word
            parted = re.search(r"\)\s*/|\s/\s", between) or name.start() > level.start() and _OWN_WORD.search(between)
            return high[0] - low[1] + (1000 if parted else 0)
        nearest = "english" if min(names, key=distance).group(0).lower().startswith("eng") else "german"
        # one level counts for both names unless the other language has its own word: "C2 Deutsch sowie gutes Englisch"
        shared = len(levels) == 1 and len(spoken) == 2 and not _OWN_QUALITY.search(sentence)
        if nearest == language or shared:
            found.append(RANK[level.group(1).lower()])
    return min(found) if found else None


def soft(sentence, part):
    """True when the sentence says the thing is optional."""
    if re.search(r"\bnot\s+(?:just|only|optional)\b", sentence, re.I):
        return False
    if re.search(r"\bnot\s+(?:a\s+)?(?:required|requirement|necessary|needed|mandatory)\b|\bdon't need\b|\bno need\b",
                 part, re.I):
        return True
    return bool(PREFERRED.search(part))


# a job board's own link under an advert: "Find more English Speaking Jobs in United Kingdom on Arbeitnow"
BOARD_FOOTER = re.compile(r"\bfind\s+(?:more\s+)?[a-z]+[- ]speaking\s+jobs\b[^.\n<]*", re.I)


def level_name(level):
    """A language level as it is written in a sentence: "B2", but "native level" and "none"."""
    return "native level" if level == "native" else level if level == "none" else level.upper()


def language_key(name):
    """"Brazilian Portuguese" and "Filipino" are compared as the language they name."""
    words = str(name).lower().split()
    return ALIASES.get(words[-1], words[-1]) if words else ""


_CLAUSE = re.compile(r"[,;:()]|\b(?:but|and|although|while)\b", re.I)


def clause(sentence, match):
    """The part of a sentence around `match`, so that a "plus" or a "no" elsewhere does not cancel a requirement."""
    start, end = 0, len(sentence)
    for boundary in _CLAUSE.finditer(sentence):
        if boundary.end() <= match.start():
            start = boundary.end()
        elif boundary.start() >= match.end():
            end = boundary.start()
            break
    return sentence[start:end]


# a full stop after these does not end a sentence: "muttersprachlich bzw. mindestens C1", "prawo jazdy kat. C"
_ABBREVIATION = re.compile(r"\b(bzw|ca|inkl|ggf|min|mind|max|vgl|sog|evtl|incl|approx|kat|np|tzn|inż|mgr|godz|tys|nr|aprox|env|cat)\.", re.I)


_END = re.compile(r"\.(?!(?<=\d\.)\d)|[;\n!?•·。！？]|\s[-–]\s")


# the dots of these belong to the word: "B.Sc. in Informatics", "e.g. SQL"
_DOTTED = re.compile(r"\b(?:[BM]\.\s?(?:Sc|S|A|Eng|Tech|Ed|Com)|Ph\.\s?D|LL\.\s?[BM]|e\.g|i\.e|z\.\s?B|o\.\s?ä)\.?", re.I)


@functools.lru_cache(maxsize=8000)
def _split(text):
    text = _DOTTED.sub(lambda m: m.group(0).replace(".", "\u2024"), text)
    parts = _END.split(_ABBREVIATION.sub("\\1\u2024", text))
    return tuple(s.strip().replace("\u2024", ".") for s in parts if s.strip())


def sentences(text):
    """The sentences of a text. A posting is split once, however many rules read it."""
    return list(_split(str(text or "")))
