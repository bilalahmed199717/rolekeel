"""Languages without dedicated wording rules. This module only ever asks for REVIEW: it never blocks."""
import re
import unicodedata

from .common import ALIASES, LANGUAGE_CUE, NAMES, STRONG, clause, sentences, soft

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


_ONE = rf"(?:{'|'.join(NAMES)})"
_LIST = re.compile(rf"\b{_ONE}(?:\s*(?:,|/|\bor\b)\s*(?:(?:fluent|native|good|in)\s+)?{_ONE}\b)+", re.I)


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
    for sentence in sentences(text):
        if _FOREIGN_NAME.search(sentence) and _FOREIGN_DEMAND.search(sentence):
            found.append(("review", f'A language requirement written in another language: "{sentence[:160]}"'))
            continue
        matches = list(_WORD.finditer(sentence))
        if not matches or not (LANGUAGE_CUE.search(sentence) or STRONG.search(sentence)):
            continue
        spoken = {ALIASES.get(m.group(0).lower(), m.group(0).lower()): m for m in matches}
        choices = _alternatives(sentence)
        for language, match in sorted(spoken.items()):
            mine = levels.get(language, "none")
            if language in covered or mine in ("c2", "native"):
                continue
            known_alternative = any(language in c and any(levels.get(o, "none") != "none" for o in c - {language})
                                    for c in choices)
            if soft(sentence, clause(sentence, match)) or known_alternative:
                found.append(("note", f'{language.title()} is mentioned but does not look required: "{sentence[:160]}"'))
            else:
                have = f"your profile says {mine.upper()}" if mine != "none" else "your profile does not list it"
                found.append(("review", f'{language.title()} appears to be required and {have}: "{sentence[:160]}"'))
    return found[:4]


def _script(text):
    """The writing system of most letters: 'latin' or the first word of the Unicode name (CYRILLIC, CJK, ARABIC...)."""
    counts = {}
    for char in text:
        if char.isalpha():
            name = unicodedata.name(char, "?").split()[0]
            counts[name] = counts.get(name, 0) + 1
    return max(counts, key=counts.get) if counts else "LATIN"


def readability(text, levels, modules):
    """REVIEW when the posting is written in something the wording rules cannot read, or you do not list."""
    script = _script(text)
    if script != "LATIN":
        return [("review", f"The posting is mostly in {script.title()} script. Its requirements were not checked.")]
    for sentence in sentences(text):
        letters = [c for c in sentence if c.isalpha()]
        if len(letters) >= 4 and _script(sentence) != "LATIN":
            return [("review", f'Part of the posting was not read: "{sentence[:80]}"')]
    words = re.findall(r"[^\W\d_]+", text.lower())
    if len(words) < 4:
        return []
    stopwords = {**{name: module.STOPWORDS for name, module in modules.items()}, **OTHER_STOPWORDS}
    share = {name: sum(w in set(items) for w in words) / len(words) for name, items in stopwords.items()}
    best = max(share, key=share.get)
    if len(words) < 8:
        foreign = best not in modules and share[best] >= 0.3
        return [("review", f"The posting appears to be in {best.title()}; its requirements were not checked.")] if foreign else []
    if share[best] < 0.08:
        if len(words) < 25:
            return []
        return [("review", "The language of the posting was not recognised. Check its requirements yourself.")]
    if best not in modules:
        return [("review", f"The posting appears to be in {best.title()}. There are no wording rules for it, "
                           "so its requirements were not checked.")]
    if levels and levels.get(best, "none") == "none":
        return [("review", f"The posting is written in {best.title()}, which your profile does not list.")]
    return []
