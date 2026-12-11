"""A language pack: the words and patterns one language needs, as plain data, compiled on first use.

A pack is a module in `rules/lang/packs/` with one dictionary, DATA (see docs/ADDING_A_LANGUAGE.md for every key, and
fr.py for a complete example). Nothing in a pack is code: strings are regular-expression fragments (matched
case-blind), lists and dictionaries are word lists. `validate` says what is missing or does not compile, so that a
contributor finds the mistake before a posting does.
"""
import functools
import re

REQUIRED = ("code", "name", "stopwords", "languages", "level_words", "years", "required", "wished", "candidate",
            "about_us", "or_words", "headings", "degrees", "fields", "enrolment", "hours", "shifts", "driving",
            "registers", "checks", "authorisation", "area", "guard", "examples")
HEADINGS = ("requirements", "preferred", "tasks", "benefits", "about")
LANGUAGE_KEYS = ("english", "german", "french", "spanish", "portuguese", "italian", "dutch", "polish", "swedish",
                 "russian", "turkish", "arabic", "chinese", "japanese", "hindi", "urdu")
FAMILIES = ("computing", "business", "engineering", "mathematics and science", "psychology",
            "marketing and communication", "law", "social sciences", "languages and humanities", "design", "health")
_SPLIT = re.compile(r"[^\W\d_]+(?:['’][^\W\d_]+)?", re.U)


class Pack:
    def __init__(self, data):
        self.data = data
        self.code = data["code"]
        self.name = data["name"]
        self.stopwords = frozenset(data["stopwords"].split())

    @functools.lru_cache(maxsize=None)
    def rx(self, *path):
        """The compiled pattern at a path of keys, e.g. rx("years", "unit"). A list of strings is one alternation."""
        value = self.data
        for key in path:
            value = value[key]
        if isinstance(value, (list, tuple)):
            value = "|".join(f"(?:{v})" for v in value)
        return self.rx_text(value)

    @functools.lru_cache(maxsize=None)
    def rx_text(self, text):
        """A pattern that starts and ends at a word: "requis" is not found inside "Requisitos"."""
        return re.compile(rf"(?<!\w)(?:{text})(?!\w)", re.I | re.U)

    def has(self, *path):
        value = self.data
        for key in path:
            if not isinstance(value, dict) or key not in value:
                return False
            value = value[key]
        return bool(value)

    def score(self, words):
        """How many of the words are frequent words of this language."""
        return sum(1 for w in words if len(w) > 1 and w in self.stopwords)


def words(text):
    return [w.lower() for w in _SPLIT.findall(text)]


def validate(data):
    """-> [problem]: what is missing or wrong in a pack's DATA. Empty when the pack is complete."""
    problems = [f"missing key: {key}" for key in REQUIRED if key not in data]
    if problems:
        return problems

    def compile_all(value, where):
        if isinstance(value, str):
            try:
                re.compile(value, re.I | re.U)
            except re.error as error:
                problems.append(f"{where}: {error}")
        elif isinstance(value, (list, tuple)):
            for index, item in enumerate(value):
                compile_all(item[0] if isinstance(item, (list, tuple)) and item and isinstance(item[0], str) else item,
                            f"{where}[{index}]")
        elif isinstance(value, dict):
            for key, item in value.items():
                if key not in ("numbers", "examples", "code", "name", "stopwords"):
                    compile_all(item, f"{where}.{key}")

    for key in REQUIRED:
        if key not in ("code", "name", "stopwords", "examples", "numbers"):
            compile_all(data[key], key)
    if not re.fullmatch(r"[a-z]{2,3}", str(data["code"])):
        problems.append("code must be a lower-case ISO 639 code such as fr")
    if len(str(data["stopwords"]).split()) < 15:
        problems.append("stopwords: give at least 15 very frequent words (they recognise the language)")
    for section in HEADINGS:
        if section not in data["headings"]:
            problems.append(f"headings: no pattern for {section}")
    for family in data["fields"]:
        if family not in FAMILIES:
            problems.append(f"fields: unknown family {family!r}; use one of {', '.join(FAMILIES)}")
    for language in data["languages"]:
        if language not in LANGUAGE_KEYS:
            problems.append(f"languages: unknown key {language!r}")
    for index, example in enumerate(data["examples"]):
        if not {"text", "expect"} <= set(example):
            problems.append(f"examples[{index}] needs text and expect")
    if len(data["examples"]) < 6:
        problems.append("examples: give at least six sentences with their expected readings")
    return problems
