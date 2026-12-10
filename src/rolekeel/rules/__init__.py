"""Wording rules: what a posting's text says about languages, sponsorship and restrictions.

A language module provides LANGUAGE, STOPWORDS (to recognise a posting written in that language) and
`reasons(text, level)` returning [(severity, text)]. Add it to LANGUAGE_RULES below. Everything else about a vacancy
(places, permits, preferences) is handled outside this package and is the same for every market.
"""
from . import english, german, other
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
    reasons += other.reasons(text, levels, covered=tuple(LANGUAGE_RULES))
    unread = other.readability(text, levels, LANGUAGE_RULES)
    if german.classify_german(text)[0] == "not_required":
        # a posting in German that says German is not needed is not a reason to stop
        unread = [("note", message) if "written in German" in message else (severity, message)
                  for severity, message in unread]
    reasons += unread
    return reasons
