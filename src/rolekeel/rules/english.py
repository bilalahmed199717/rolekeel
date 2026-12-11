"""English requirement wording, in English or German postings."""
import re

from .common import BOARD_FOOTER, DOUBT, LEVEL_WORD, NAMES, NEGATED, PREFERRED, RANK, cefr_for, clause, level_name, sentences, soft

LANGUAGE = "english"
STOPWORDS = frozenset("the and you with for our are is will your we of to in a an be as on this have or".split())

ENGLISH_MENTION = re.compile(r"\benglish\b|\benglisch\w*", re.I)
ENGLISH_LEVEL = re.compile(
    r"(\b(c1|c2|b2)\b[^.;]{0,25}\benglis(?:h|ch)|\benglis(?:h|ch)\w*[^.;]{0,30}\b(c1|c2|b2)\b|fluent (in )?english|"
    r"\bfluen(?:t|cy)\s+(?:in\s+)?(?:(?:both|written|spoken|verbal|oral|and|&|business)\s+){1,4}english|"
    r"\bfluency\s+in\s+english|"
    r"english fluen\w*|business[- ]fluent|verhandlungssicher\w* englisch\w*|englisch\w* verhandlungssicher\w*|"
    r"fließend\w* englisch\w*|englisch\w* fließend\w*)", re.I)
ENGLISH_NATIVE = re.compile(r"(native[- ](level )?english|english[^.;]{0,20}\bnative\b|native[- ]speaker[^.;]{0,20}english|"
                            r"muttersprach\w* englisch\w*|englisch\w*[^.;]{0,20}muttersprach\w*)", re.I)


# "native or fluent" asks for fluency, not for a native speaker
ENGLISH_NATIVE_OPTIONAL = re.compile(
    r"\bnative\b[^.;]{0,15}\bor\b[^.;]{0,15}\b(?:fluen\w*|c1|c2|near|proficien\w*|bilingual)|"
    r"\b(?:fluen\w*|c1|c2|proficien\w*|bilingual)\b[^.;]{0,15}\bor\b[^.;]{0,15}\bnative|\bnear[- ]native", re.I)


# "German native speaker", "native Spanish": native belongs to that language, not to English.
_OTHER = rf"(?:{'|'.join(n for n in NAMES if n != 'english')})"
_NATIVE_ELSEWHERE = re.compile(
    rf"\b(?:{_OTHER}\s+native(?:[- ]speakers?)?|native(?:[- ]level)?(?:[- ]speakers?(?:\s+(?:of|in))?)?\s+{_OTHER})\b"
    rf"(?!\s*(?:and|&|/)\s*english)", re.I)


def classify_english(text):
    """-> (status, evidence); status: native | level | unclear | not_demanding | not_mentioned."""
    level_hit = unclear = mention = ""
    for s in sentences(BOARD_FOOTER.sub(" ", text)):
        if not ENGLISH_MENTION.search(s):
            continue
        mention = mention or s
        either = ENGLISH_NATIVE_OPTIONAL.search(s)
        for pattern, status in ((ENGLISH_NATIVE, "native"), (ENGLISH_LEVEL, "level")):
            searched = _NATIVE_ELSEWHERE.sub(lambda m: " " * len(m.group(0)), s) if status == "native" else s
            match = pattern.search(searched) or (either if status == "level" else None)
            if not match or (status == "native" and either):
                continue
            part = clause(s, match)
            if soft(s, part):
                continue
            if DOUBT.search(s) or NEGATED.search(part):
                unclear = unclear or s
            elif status == "native":
                return "native", s[:200]
            else:
                level_hit = level_hit or s
    for status, evidence in (("level", level_hit), ("unclear", unclear)):
        if evidence:
            return status, evidence[:200]
    return ("not_demanding", mention[:200]) if mention else ("not_mentioned", "")


# "good English": a demand that someone with only the basics does not meet, whatever exact level is meant
_SOLID = re.compile(
    r"\b(?:sehr\s+gute\w*|gute\w*|good|very good|strong|excellent|sichere\w*|fließende\w*)\s+(?:[\w-]+\s+){0,5}?"
    r"(?:(?:deutsch-?\s*(?:und|&|sowie)|german\s+and)\s+)?(?:english|englisch)", re.I)


def _solid(text):
    """The first sentence that plainly asks for solid English, or ""."""
    for sentence in sentences(BOARD_FOOTER.sub(" ", text)):
        match = _SOLID.search(sentence)
        if match and not (PREFERRED.search(sentence) or DOUBT.search(sentence) or NEGATED.search(sentence)):
            return sentence[:200]
    return ""


def reasons(text, level):
    status, evidence = classify_english(text)
    if level == "a2" or level == "a1":
        solid = _solid(text)
        if solid and status != "native":
            return [("block", f'Good English is required and your profile says {level_name(level)}: "{solid}"')]
    if status == "native" and level != "native":
        return [("block", f'Native English is required: "{evidence}"')]
    if status == "unclear" and level not in ("c2", "native"):
        return [("review", f'English is mentioned but the requirement is unclear: "{evidence}"')]
    if status == "level":
        explicit = cefr_for(evidence, "english")
        if explicit is None and LEVEL_WORD.search(evidence) and not re.search(r"fluen|fließend|verhandlungssicher", evidence, re.I):
            return []  # the level in this sentence belongs to German
        needed = RANK["c1"] if explicit is None else explicit
        if level == "none":
            return [("block", f'English is required and your profile has none: "{evidence}"')]
        if explicit is not None and explicit >= RANK["b2"] and RANK[level] <= RANK["a2"]:
            return [("block", f'English is required above your {level_name(level)}: "{evidence}"')]
        if RANK[level] < needed:
            return [("review", f'Asks for more English than your profile states ({level_name(level)}): "{evidence}"')]
    if status == "not_demanding" and level == "none" and not PREFERRED.search(evidence) and not NEGATED.search(evidence):
        return [("review", f'English is mentioned and your profile has none: "{evidence}"')]
    return []
