"""Languages without dedicated wording rules.

They ask for REVIEW. They block only on a plain demand ("fluent Dutch", "Dutch is required") for a language your profile
lists as "none", or on a required native speaker where it lists a lower level. A language it does not mention is a question.
"""
import re
import unicodedata
from collections import Counter

from .common import ALIASES, LANGUAGE_CUE, NAMES, PREFERRED, STRONG, clause, level_name, sentences, soft

# Language names as German postings write them. Only the bare form ("Französisch", "Französischkenntnisse"):
# "französische Küche" is not a language demand.
_IN_GERMAN = {"französisch": "french", "spanisch": "spanish", "italienisch": "italian", "niederländisch": "dutch",
              "polnisch": "polish", "russisch": "russian", "türkisch": "turkish", "chinesisch": "chinese",
              "arabisch": "arabic", "portugiesisch": "portuguese", "japanisch": "japanese", "schwedisch": "swedish",
              "tschechisch": "czech", "dänisch": "danish"}
_GERMAN_NAME = re.compile(rf"\b({'|'.join(_IN_GERMAN)})(?:-?(?:sprach)?kenntnisse\w*|\b)", re.I)
_WORD = re.compile(rf"\b(?:{'|'.join(NAMES)})\b", re.I)
# A requirement written in another Latin-script language: a language name there next to "required" or "fluent".
_FOREIGN_NAME = re.compile(r"\b(?:anglais|français|inglés|inglês|inglese|francés|francês|francese|alemán|alemão|allemand|"
                           r"tedesco|espagnol|español|espanhol|spagnolo|portugués|português|engels|duits|frans|angielski\w*|"
                           r"niemiecki\w*|ingilizce|italiano|italienisch|italien|japonais|japonés|japonês|arabe|árabe)", re.I)
_FOREIGN_DEMAND = re.compile(r"\b(?:exigée?|requis\w*|obligatoire|imprescindible|indispensable|obrigatóri[oa]|requerid[oa]|"
                             r"necessári[oa]|obbligatori[oa]|richiest[oa]|vereist|verplicht|wymagan\w+|zorunlu|fluide|"
                             r"fluente|fluido|courant|vloeiend|bilingue\w*|bilinguisme|nativ[oe]|avanzado|avançado|madrelingua|ottim[oa]|"
                             r"conoscenza|richiest[oa])", re.I)

# Frequent words, used only to recognise a posting that no wording rule can read.
OTHER_STOPWORDS = {
    "french": "le la les des et vous nous pour avec dans une est sur votre notre aux".split(),
    "spanish": "el los las y para con una por nuestro nuestra experiencia equipo del que".split(),
    "portuguese": "o os uma para com em não nosso nossa você equipe experiência das dos".split(),
    "italian": "il gli che per con una del della nostro sei siamo esperienza nel".split(),
    "dutch": "het een en van voor met je wij zijn ons onze bij ervaring".split(),
    "polish": "i w na do z oraz się dla jest naszej praca doświadczenie".split(),
    "turkish": "ve bir için ile olarak bu deneyim çalışma".split(),
    "indonesian": "dan yang untuk dengan di kami anda akan pengalaman".split(),
    "tagalog": "ang mga ng sa na kami para lamang aming".split(),
}

_OTHER_SETS = {name: frozenset(words) for name, words in OTHER_STOPWORDS.items()}

_ONE = rf"(?:{'|'.join(NAMES)})"
_LIST = re.compile(rf"\b{_ONE}(?:\s*(?:,(?:\s*or\b)?|/|\bor\b)\s*(?:(?:fluent|native|good|in)\s+)?{_ONE}\b)+", re.I)


_QUALITY = r"(?:native|fluent|fluency in|proficient in|business[- ]fluent|excellent|perfect|c1|c2)"
_DEMANDED = r"(?:is |are )?(?:strictly )?(?:required|mandatory|essential|a must|a prerequisite)"
# "Bonus if fluent in ...": a wish stated first covers the whole sentence
_WISH_FIRST = re.compile(r"\W*(?:bonus|nice[- ]to[- ]have|ideally|preferably|optional(?:ly)?|desirable|a (?:big )?plus|plus:|"
                         r"von vorteil|wünschenswert|idealerweise)\b", re.I)


def _wished_aside(language, sentence):
    """"Spanish (strongly preferred)": a wish written in brackets right after the language."""
    aside = re.search(rf"\b{language}\b\s*\(([^)]{{0,40}})\)", sentence, re.I)
    return bool(aside and PREFERRED.search(aside.group(1)))


def _plain_demand(language, sentence, part):
    """True when this part of the sentence, with nothing optional or open about it, asks for the language."""
    if _WISH_FIRST.match(sentence) or soft(sentence, part) or _wished_aside(language, sentence) or re.search(r"\bor\b|/|\bif\b|\bnot\b|n't\b|\bunless\b", part, re.I):
        return False
    return bool(re.search(rf"\b{_QUALITY}\b[^,;.]{{0,25}}?\b{language}\b|\b{language}\b\s*{_DEMANDED}|"
                          rf"\b{language}\b[^,;.]{{0,12}}\b(?:native|c1|c2)\b", part, re.I))


_PEOPLE = re.compile(r"\s+(?:republic|engineers|colleagues|team|teams|office|entity|subsidiary|market|headquarters|government|law)\b",
                     re.I)


def _alternatives(sentence):
    """Sets of languages the sentence offers as a choice: "French or Spanish", "French, Dutch or English"."""
    choices = []
    for run in _LIST.finditer(sentence):
        if re.search(r"\bor\b|/", run.group(0), re.I):
            choices.append({ALIASES.get(w.lower(), w.lower()) for w in _WORD.findall(run.group(0))})
    return choices


def reasons(text, levels, covered):
    """A sentence that names a language and talks about using or requiring it is shown to the person."""
    found = []
    for written in sentences(text):
        # read with the English name, shown as written
        sentence = _GERMAN_NAME.sub(lambda m: _IN_GERMAN[m.group(1).lower()].title() + " language", written)
        if _FOREIGN_NAME.search(sentence) and _FOREIGN_DEMAND.search(sentence):
            found.append(("review", f'A language requirement written in another language: "{written[:160]}"'))
            continue
        # "our French engineers" are people, not a language demand
        matches = [m for m in _WORD.finditer(sentence) if not _PEOPLE.match(sentence, m.end())]
        if not matches or not (LANGUAGE_CUE.search(sentence) or STRONG.search(sentence)):
            continue
        spoken = {ALIASES.get(m.group(0).lower(), m.group(0).lower()): m for m in matches}
        choices = _alternatives(sentence)
        for language, match in sorted(spoken.items()):
            mine = levels.get(language, "none")
            native_only = (mine not in ("none", "native", "c2")
                           and re.search(rf"\bnative\s+{language}\b[^.;]{{0,15}}\b(?:required|mandatory|essential)", sentence, re.I))
            if language not in covered and (levels.get(language) == "none" or native_only) \
                    and _plain_demand(language, sentence, clause(sentence, match)):
                known = any(language in c and any(levels.get(o, "none") != "none" for o in c - {language}) for c in choices)
                if not known:
                    have = f"your profile says {level_name(mine)}" if mine != "none" else "your profile does not list it"
                    found.append(("block", f'{language.title()} is required and {have}: "{written[:160]}"'))
                    continue
            if language in covered or mine in ("c2", "native"):
                continue
            known_alternative = any(language in c and any(levels.get(o, "none") != "none" for o in c - {language})
                                    for c in choices)
            if _WISH_FIRST.match(sentence) or soft(sentence, clause(sentence, match)) or _wished_aside(language, sentence) or known_alternative:
                found.append(("note", f'{language.title()} is mentioned but does not look required: "{written[:160]}"'))
            else:
                have = f"your profile says {level_name(mine)}" if mine != "none" else "your profile does not list it"
                found.append(("review", f'{language.title()} appears to be required and {have}: "{written[:160]}"'))
    found.sort(key=lambda item: ("block", "review", "note").index(item[0]))
    return found[:4]


def _script(text):
    """The writing system of most letters: 'latin' or the first word of the Unicode name (CYRILLIC, CJK, ARABIC...)."""
    if text.isascii():
        return "LATIN"
    counts = {}
    for char, times in Counter(text).items():  # each distinct character is looked up once
        if char.isalpha():
            name = unicodedata.name(char, "?").split()[0]
            counts[name] = counts.get(name, 0) + times
    return max(counts, key=counts.get) if counts else "LATIN"


# countries in which a posting is mostly written in English
_ENGLISH_PLACES = frozenset("GB IE US CA AU NZ IN PK SG AE QA KW BH OM SA ZA NG KE GH PH HK MY LK BD".split())


def _english_place(text):
    """True when the text names a town or country of a mostly English-writing market (Dubai, Manchester, Lagos)."""
    from .. import area, countries

    for token in dict.fromkeys(re.findall(r"\b[A-Z][a-zA-Z]{3,}(?:\s+[A-Z][a-zA-Z]+){0,2}\b", text))[:60]:
        for part in (token, token.split()[0]):
            if any(place[1] in _ENGLISH_PLACES for place in area.lookup(part)[:3]):
                return True
            if countries.lookup(part) & _ENGLISH_PLACES:
                return True
    return False


def _by_vocabulary(text):
    """The language ("english", "german", ...) a posting is written in, found from its everyday and job words and the
    places it names, or "" when that does not settle it."""
    from .. import wording

    scores = sorted(wording._scores(text).items(), key=lambda kv: -kv[1])
    (best, top), (_, second) = scores[0], scores[1]
    # letters and word endings alone ("ä", "ö" in Finnish) never decide: the language's own words must be there
    seen = {w for w in re.findall(r"[^\W\d_]+", text.casefold()) if best in wording._SHARED.get(w, ())}
    if len(seen) < 3:
        return ""
    if top >= 3 and top > second * 1.3:
        return wording.LANGUAGES[best].lower()
    # English only: a place of an English-writing market is added evidence, and nothing else may come close
    if best == "en" and top >= 2 and second <= top * 0.35 and _english_place(text):
        return "english"
    return ""


def readability(text, levels, modules):
    """REVIEW when the posting is written in something the wording rules cannot read, or you do not list."""
    script = _script(text)
    if script != "LATIN":
        return [("review", f"The posting is mostly in {script.title()} script. Its requirements were not checked.")]
    for sentence in sentences(text):
        if sentence.isascii():
            continue
        letters = [c for c in sentence if c.isalpha()]
        if len(letters) >= 4 and _script(sentence) != "LATIN":
            return [("review", f'Part of the posting was not read: "{sentence[:80]}"')]
    words = re.findall(r"[^\W\d_]+", text.lower())
    if len(words) < 4:
        return []
    from . import lang  # languages with a pack are read by it: their stopwords stand in for the short built-in lists
    packed = {pack.name.lower(): pack.stopwords for pack in lang.PACKS.values()}
    stopwords = {**{name: module.STOPWORDS for name, module in modules.items()}, **_OTHER_SETS, **packed}
    counts = Counter(words)
    share = {name: sum(counts[w] for w in items if w in counts) / len(words) for name, items in stopwords.items()}
    best = max(share, key=share.get)
    if len(words) < 8:
        foreign = best not in modules and share[best] >= 0.3
        return [("review", f"The posting appears to be in {best.title()}; its requirements were not checked.")] if foreign else []
    if share[best] < 0.08:
        if len(words) < 25:
            return []
        # a list of nouns has few of the small words that tell a language: its everyday and job words and the places it
        # names say it instead. Never a guess: two languages close together, or one word in doubt, leave it unrecognised.
        known = _by_vocabulary(text)
        if known:
            if levels and levels.get(known, "none") == "none":
                return [("review", f"The posting is written in {known.title()}, which your profile does not list.")]
            return []
        return [("review", "The language of the posting was not recognised. Check its requirements yourself.")]
    if best not in modules and best not in packed:
        return [("review", f"The posting appears to be in {best.title()}. There are no wording rules for it, "
                           "so its requirements were not checked.")]
    if levels and levels.get(best, "none") == "none":
        return [("review", f"The posting is written in {best.title()}, which your profile does not list.")]
    return []
