"""Requirement wording in many languages, from data.

Each language is a pack (`packs/<code>.py`, one dictionary DATA, documented in docs/ADDING_A_LANGUAGE.md). The engine
(`engine.py`) is the same for all of them. English and German keep their own, older rule modules; this package covers
every other language that has a pack, sentence by sentence, so that a posting in a mixed language is read in each of
its languages.

Public functions:
    read(title, description)            typed requirements (as `rules.needs`) from sentences in pack languages
    language_demands(text)              [{"language", "level", "mandatory", "quote"}] for those sentences
    language_reasons(text, levels)      [(severity, message)] comparing those demands with your languages
    conditions(text)                    [(severity, message)] for work permits and other conditions of who may apply
    headings()                          {section: [regex]} the packs add to the section headings of a posting
    families(text)                      study field families named in any pack language
"""
import functools
import importlib
import pkgutil
import re

from .. import qualifications
from ..common import RANK, level_name
from . import engine, pack as packs_module
from .pack import Pack, words

BUILT_IN = ("fr", "es", "pt", "it", "nl", "pl", "sv")
PACKS = engine.PACKS  # code -> Pack
PROBLEMS = {}  # code -> what is wrong with a pack that was not loaded


def _discover():
    from . import packs
    names = set(BUILT_IN)
    try:
        names |= {m.name for m in pkgutil.iter_modules(packs.__path__) if not m.name.startswith("_")}
    except Exception:  # a frozen program lists its modules differently; the built-in list still works
        pass
    for name in sorted(names):
        try:
            data = importlib.import_module(f"{packs.__name__}.{name}").DATA
        except Exception as error:  # a broken contribution must not stop the program
            PROBLEMS[name] = [f"cannot be imported: {error}"]
            continue
        problems = packs_module.validate(data)
        if problems:
            PROBLEMS[name] = problems
            continue
        PACKS[data["code"]] = Pack(data)
        qualifications.register(data["degrees"])


_discover()


def _stopwords():
    from .. import english, german
    return {"en": frozenset(english.STOPWORDS), "de": frozenset(german.STOPWORDS)}


@functools.lru_cache(maxsize=1)
def _builtin_stopwords():
    return _stopwords()


# kinds of wording that are not shared with English or German: a posting that uses several is in that language
_SIGNALS = ("hours", "enrolment", "shifts", "wished", "required", "candidate", "driving", "authorisation", "registers", "checks")


def _signal_patterns(pack):
    """The compiled pattern of each kind of requirement wording the pack has, built once per pack."""
    found = pack.__dict__.get("_signal_patterns")
    if found is None:
        found = []
        for kind in _SIGNALS:
            value = pack.data.get(kind)
            if isinstance(value, dict):
                value = value.get("pattern")
            if isinstance(value, list):
                value = "|".join(entry[0] if isinstance(entry, (list, tuple)) else entry for entry in value)
            if isinstance(value, dict) or not value:
                continue
            found.append(pack.rx_text(value))
        found.append(pack.rx_text(rf"\d\s*(?:{pack.data['years']['unit']})\b"))
        found = pack.__dict__["_signal_patterns"] = tuple(found)
    return found


_NO_UNION = False
_BACKREFERENCE = re.compile(r"\\[1-9]|\(\?P=")


def _signal_union(pack):
    """One pattern that matches wherever any of the pack's signal patterns does, or False when they cannot be joined.
    A text it does not match uses no signal, which is the common case for a text in another language."""
    found = pack.__dict__.get("_signal_union")
    if found is None:
        patterns = _signal_patterns(pack)
        found = False
        if patterns and len({p.flags for p in patterns}) == 1 and not any(
                _BACKREFERENCE.search(p.pattern) for p in patterns):
            try:
                found = re.compile("|".join(p.pattern for p in patterns), patterns[0].flags)
            except re.error:
                found = False
        pack.__dict__["_signal_union"] = found
    return found


def signals(pack, text):
    """How many kinds of this language's requirement wording the text uses (a figure and a unit of years count as one)."""
    union = _signal_union(pack)
    if union and not union.search(text):
        return 0
    return sum(1 for pattern in _signal_patterns(pack) if pattern.search(text))


@functools.lru_cache(maxsize=40000)  # the same wording recurs across postings; callers only read the result
def _scores(text):
    tokens = words(text)
    scores = {code: pack.score(tokens) + 3 * signals(pack, text) for code, pack in PACKS.items()}
    for code, stop in _builtin_stopwords().items():
        scores[code] = sum(1 for t in tokens if t in stop)
    return scores


@functools.lru_cache(maxsize=40000)
def _builtin_leads(text):
    """-> (the score of the best of English and German, whether it beats every language pack even when each pack's wording
    is counted at its most). Then the ranking is settled without reading the wording of the packs at all."""
    tokens = words(text)
    own = sorted((sum(1 for t in tokens if t in stop) for stop in _builtin_stopwords().values()), reverse=True)
    ceiling = max((pack.score(tokens) + 3 * len(_signal_patterns(pack)) for pack in PACKS.values()), default=-1)
    top = own[0] if own else -1
    return top, top > max(ceiling, own[1] if len(own) > 1 else -1)


@functools.lru_cache(maxsize=4000)
def detect(text):
    """The pack of the language a posting is mostly written in, or None (English, German, or not recognised)."""
    text = str(text)
    if len(words(text)) < 4:
        return None
    if _builtin_leads(text)[1]:  # English or German clearly leads: no pack can win
        return None
    scores = _scores(text)
    ranked = sorted(scores, key=scores.get, reverse=True)
    best, runner = ranked[0], scores[ranked[1]]
    # English and German postings are read by their own rules; a pack must clearly win
    if best in PACKS and scores[best] >= 4 and scores[best] > runner:
        return PACKS[best]
    return None


def sentence_pack(sentence, default):
    """The pack for one sentence: its own language when the evidence is clear, else the posting's."""
    top, clear = _builtin_leads(sentence)
    if clear:  # English or German clearly leads: the answer is "no pack", or the posting's own if the lead is slight
        return None if top >= 3 else default
    scores = _scores(sentence)
    ranked = sorted(scores, key=scores.get, reverse=True)
    best, runner = ranked[0], scores[ranked[1]]
    if scores[best] >= 3 and scores[best] > runner and (default is None or best != default.code):
        pack = PACKS.get(best)
        # one shared word ("Nachtdienste") is not enough to take a short sentence away from English or German
        if pack is not None and pack.score(words(sentence)) == 0 and signals(pack, sentence) < 2:
            return default
        return pack  # None for English and German
    return default


@functools.lru_cache(maxsize=2000)
def _read(title, description):
    posting = detect(f"{title}. {description}")
    from .. import document
    parsed = document.parse(description)
    if posting is None and not any(sentence_pack(s.text, None) for s in parsed):
        return ()
    by_pack = {}
    for sentence in parsed:
        pack = sentence_pack(sentence.text, posting)
        if pack is not None:
            by_pack.setdefault(pack.code, set()).add(sentence.text)
    found = []
    for code, texts in by_pack.items():
        found += engine.read(PACKS[code], title, description, texts)
    return tuple(found)


def read(title, description):
    """-> [(type, quote, mandatory, data)] for sentences written in a language that has a pack."""
    return list(_read(str(title or ""), str(description or "")))


def foreign_sentences(title, description):
    """The sentences of a posting that are written in a language with a pack, whether or not they hold a requirement."""
    from .. import document
    posting = detect(f"{title}. {description}")
    return {s.text for s in document.parse(str(description or "")) if sentence_pack(s.text, posting) is not None}


def headings():
    found = {}
    for pack in PACKS.values():
        for section, pattern in pack.data["headings"].items():
            found.setdefault(section, []).append(pattern)
    return found


def families(text):
    return set(_families(text))


@functools.lru_cache(maxsize=20000)  # the same phrases come back in every posting
def _families(text):
    found = set()
    for pack in PACKS.values():
        found |= engine.fields_in(text, pack)
    return frozenset(found)


# ------------------------------------------------------------------------------------------------ language demands
_CEFR = re.compile(r"(?<![\w])([abc][12])(?![\w])", re.I)
_SCALES = (  # (pattern, level or a function of the match): national and international scales on the CEFR
    (re.compile(r"\bnt2\b[^;.,]{0,25}?\b(?:programma\s*)?(ii|2)\b", re.I), "b2"),
    (re.compile(r"\bnt2\b[^;.,]{0,25}?\b(?:programma\s*)?(i|1)\b", re.I), "b1"),
    (re.compile(r"\bcelpe[- ]?bras\b[^;.,]{0,15}\b(intermedi[aá]rio|avan[cç]ado)\b", re.I), None),
    (re.compile(r"\bcils\s+(uno|due|tre|quattro)\b", re.I), {"uno": "b1", "due": "b2", "tre": "c1", "quattro": "c2"}),
    (re.compile(r"\bceli\s*([1-5])\b", re.I), {"1": "a2", "2": "b1", "3": "b2", "4": "c1", "5": "c2"}),
    (re.compile(r"\btestdaf\b[^;.,]{0,10}\btdn\s*([345])\b", re.I), {"3": "b2", "4": "c1", "5": "c2"}),
    (re.compile(r"\bdsh[- ]?([123])\b", re.I), {"1": "b2", "2": "c1", "3": "c2"}),
    (re.compile(r"\bhsk\s*([1-6])\b", re.I), {"1": "a1", "2": "a2", "3": "b1", "4": "b2", "5": "c1", "6": "c2"}),
    (re.compile(r"\bjlpt\s*n([1-5])\b", re.I), {"5": "a2", "4": "a2", "3": "b1", "2": "b2", "1": "c1"}),
    (re.compile(r"\btopik\s*([1-6])\b", re.I), {"1": "a1", "2": "a2", "3": "b1", "4": "b2", "5": "c1", "6": "c2"}),
    (re.compile(r"\b(?:cambridge )?\b(cpe|cae|fce)\b", re.I), {"cpe": "c2", "cae": "c1", "fce": "b2"}),
)


def _ielts(text):
    found = re.search(r"\bielts\b[^;\d]{0,25}?(\d(?:[.,]\d)?)", text, re.I)
    if not found:
        return None
    band = float(found.group(1).replace(",", "."))
    return "c2" if band >= 8.5 else "c1" if band >= 7.0 else "b2" if band >= 5.5 else "b1" if band >= 4.0 else None


def scale_level(text):
    """The CEFR level a national or international exam named in the text stands for, or None."""
    for pattern, mapping in _SCALES:
        found = pattern.search(text)
        if found and isinstance(mapping, dict) and found.group(1).lower() in mapping:
            return mapping[found.group(1).lower()]
        if found and isinstance(mapping, str):
            return mapping
    return _ielts(text)


def _mentions(pack, sentence):
    """-> [(language, start, end)] of language names in the sentence, in this pack's wording and in English."""
    found = []
    for language, pattern in pack.data["languages"].items():
        for match in re.finditer(rf"(?<![\w])(?:{pattern})(?![\w])", sentence, re.I | re.U):
            found.append((language, match.start(), match.end()))
    return sorted(found, key=lambda m: m[1])


_AND_ONLY = re.compile(r"^\s*(?:,|/|&|\b(?:and|et|y|e|och|en|und|oraz|i|a|ou|o|of|eller|or)\b)\s*$", re.I)
_SEGMENT = re.compile(r"[;()]")
_ORDER = ("native", "c1", "b2", "b1", "a2")


def _group(sentence, mention, mentions):
    """The names around this one that are joined to it by nothing but "and" or a comma: "français et anglais"."""
    index = mentions.index(mention)
    low = high = index
    while low > 0 and _AND_ONLY.match(sentence[mentions[low - 1][2]:mentions[low][1]]):
        low -= 1
    while high + 1 < len(mentions) and _AND_ONLY.match(sentence[mentions[high][2]:mentions[high + 1][1]]):
        high += 1
    return mentions[low:high + 1]


def _level_for(pack, sentence, mention, mentions):
    """The level the sentence attaches to one language name: a CEFR letter, an exam, or a level word."""
    group = _group(sentence, mention, mentions)
    tokens = list(_CEFR.finditer(sentence))
    if tokens:
        def near(token, m):
            return min(abs(token.start() - m[2]), abs(m[1] - token.end()))
        own = [t for t in tokens if min(mentions, key=lambda m: near(t, m)) is mention]
        if not own and len(tokens) == 1 and len(group) > 1:
            own = tokens  # one level for names joined by "and" counts for each of them
        if own:  # "C1/C2" and "C1 or native" ask for the lower
            return min((t.group(1).lower() for t in own), key=lambda lv: RANK[lv])
    scaled = scale_level(sentence)
    if scaled:
        return scaled
    start, end = group[0][1], group[-1][2]
    bounds = [0, *(m.end() for m in _SEGMENT.finditer(sentence[:start]))]
    after = _SEGMENT.search(sentence, end)
    segment = sentence[bounds[-1]:after.start() if after else len(sentence)]
    for level in _ORDER:
        if pack.has("level_words", level) and pack.rx("level_words", level).search(segment):
            return level
    return None


def language_demands(text):
    """-> [{"language", "level", "mandatory", "quote"}] for sentences written in a language that has a pack."""
    from .. import document
    posting = detect(text)
    parsed = document.parse(text)
    headed = any(s.section in (document.REQUIREMENTS, document.PREFERRED_SECTION) for s in parsed)
    found = []
    for sentence in parsed:
        pack = sentence_pack(sentence.text, posting)
        if pack is None or sentence.section in (document.BENEFITS, document.ABOUT) or pack.rx("about_us").search(sentence.text):
            continue
        mentions = _mentions(pack, sentence.text)
        if not mentions:
            continue
        cue = (_CEFR.search(sentence.text) or scale_level(sentence.text) or pack.rx("required").search(sentence.text)
               or pack.rx("wished").search(sentence.text) or any(
                   pack.has("level_words", k) and pack.rx("level_words", k).search(sentence.text)
                   for k in ("native", "c1", "b2", "b1", "a2")) or (pack.has("language_cue") and pack.rx("language_cue").search(sentence.text)))
        if not cue:
            continue
        asked = sentence.section in (document.REQUIREMENTS, document.CONDITIONS) or (
            sentence.section != document.TASKS and bool(pack.rx("required").search(sentence.text)
                                                         or pack.rx("candidate").search(sentence.text) or not headed))
        seen = set()
        for mention in mentions:
            if mention[0] in seen:
                continue
            seen.add(mention[0])
            optional = sentence.section == document.PREFERRED_SECTION or engine.wished(pack, sentence.text, mention[1], mention[2])
            found.append({"language": mention[0], "level": _level_for(pack, sentence.text, mention, mentions),
                          "mandatory": bool(asked and not optional), "quote": sentence.text,
                          "alternative": bool(re.search(rf"\b(?:{pack.data['or_words']})\b", sentence.text, re.I))
                          and len({m[0] for m in mentions}) > 1})
    return found


def language_reasons(text, levels):
    """-> ([(severity, message)], {sentences read}) comparing the demands in pack languages with `levels`."""
    demands = language_demands(text)
    reasons = []
    for need in demands:
        language, wanted, quote = need["language"], need["level"], need["quote"]
        mine = levels.get(language)
        label = language.title()
        shown = level_name(wanted) if wanted else ""
        asked = f"{label} {shown}".strip() if shown else label
        quote = quote[:160]
        if not need["mandatory"]:
            reasons.append(("note", f'{label} is mentioned but does not look required: "{quote}"'))
            continue
        if wanted is None:
            wanted_rank = RANK["b2"] if mine in (None, "none") else 0
        else:
            wanted_rank = RANK.get(wanted, 0)
        if need.get("alternative"):
            reasons.append(("review", f'{asked} appears to be one of several languages that are asked; your profile says '
                                      f'{level_name(mine) if mine else "nothing about it"}: "{quote}"'))
            continue
        if not levels:
            reasons.append(("review", f'{asked} appears to be required and your profile does not list your languages: "{quote}"'))
        elif mine is None:
            reasons.append(("review", f'{asked} appears to be required and your profile does not list it: "{quote}"'))
        elif mine == "none" and wanted is not None or mine == "none" and wanted is None:
            reasons.append(("block", f'{asked} is required and your profile has none: "{quote}"'))
        elif wanted == "native" and mine not in ("native", "c2"):
            reasons.append(("block", f'Native {label} is required; your profile says {level_name(mine)}: "{quote}"'))
        elif wanted and RANK.get(mine, 0) < wanted_rank:
            severity = "block" if wanted_rank >= RANK["b2"] and RANK.get(mine, 0) <= RANK["a2"] else "review"
            reasons.append((severity, f'{asked} is asked above your {level_name(mine)}: "{quote}"'))
        else:
            reasons.append(("note", f'{asked} is asked and your profile says {level_name(mine)}; that is covered: "{quote}"'))
    return reasons, {need["quote"] for need in demands}


def conditions(text):
    """-> [(severity, message)]: work permits and similar, in the languages that have a pack. Never blocks."""
    from .. import document
    posting = detect(text)
    found = []
    for sentence in document.parse(text):
        pack = sentence_pack(sentence.text, posting)
        if pack is None or sentence.section in (document.BENEFITS, document.ABOUT):
            continue
        if pack.rx("authorisation").search(sentence.text):
            found.append(("review", f'The posting asks for work authorisation: "{sentence.text[:150]}"'))
    return list(dict.fromkeys(found))[:2]
