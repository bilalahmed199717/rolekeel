"""Wording rules: what a posting's text says about languages, sponsorship and restrictions.

A language module provides LANGUAGE, STOPWORDS (to recognise a posting written in that language) and
`reasons(text, level)` returning [(severity, text)]. Add it to LANGUAGE_RULES below. Everything else about a vacancy
(places, permits, preferences) is handled outside this package and is the same for every market.
"""
from . import english, german, lang, other
import re

from . import common
from .common import BOARD_FOOTER

LANGUAGE_RULES = {module.LANGUAGE: module for module in (german, english)}


def language_reasons(text, levels):
    """`levels` is the [languages] table, lower-cased. An empty table means "not said", so nothing is blocked."""
    text = BOARD_FOOTER.sub(" ", text)
    reasons = []
    for name, module in LANGUAGE_RULES.items():
        found = module.reasons(text, levels.get(name, "none"))
        if not levels:
            found = [("review" if severity == "block" else severity, message) for severity, message in found]
        reasons += found
    foreign, handled = lang.language_reasons(text, levels)
    reasons += foreign
    # a sentence that a language pack read is not also reported as "written in another language"
    reasons += [r for r in other.reasons(text, levels, covered=tuple(LANGUAGE_RULES))
                if not any(sentence[:160] in r[1] for sentence in handled)]
    unread = other.readability(text, levels, LANGUAGE_RULES)
    if german.classify_german(text)[0] == "not_required":
        # a posting in German that says German is not needed is not a reason to stop
        unread = [("note", message) if "written in German" in message else (severity, message)
                  for severity, message in unread]
    reasons += unread
    return reasons


def language_needs(text):
    """-> [{"language", "level", "mandatory"}]: the languages a posting asks for, whichever language it is written in.

    "level" is a CEFR letter, "native", or None when the posting names the language without a level."""
    found = [{"language": need["language"], "level": need["level"], "mandatory": need["mandatory"]}
             for need in lang.language_demands(text)]
    for name, module, classify in (("german", german, german.classify_german), ("english", english, english.classify_english)):
        status, evidence = classify(text)
        if status in ("native", "level"):
            level = "native" if status == "native" else next(
                (k for k, v in common.RANK.items() if v == common.cefr_for(evidence, name)), None)
            found.append({"language": name, "level": level, "mandatory": True})
    for severity, message in other.reasons(text, {}, covered=tuple(LANGUAGE_RULES)):
        said = re.match(r"(\w+) (?:appears to be required|is mentioned but does not look required)", message)
        if said and not any(n["language"] == said.group(1).lower() for n in found):
            found.append({"language": said.group(1).lower(), "level": None, "mandatory": "appears" in message})
    return found
