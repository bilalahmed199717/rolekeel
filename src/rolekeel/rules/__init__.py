"""Wording rules: what a posting's text says about languages, sponsorship and restrictions.

A language module provides LANGUAGE, STOPWORDS (to recognise a posting written in that language) and
`reasons(text, level)` returning [(severity, text)]. Add it to LANGUAGE_RULES below. Everything else about a vacancy
(places, permits, preferences) is handled outside this package and is the same for every market.
"""
from . import english, german, other

LANGUAGE_RULES = {module.LANGUAGE: module for module in (german, english)}


def language_reasons(text, levels):
    """`levels` is the [languages] table, lower-cased. An empty table means "not said", so nothing is blocked."""
    reasons = []
    for name, module in LANGUAGE_RULES.items():
        found = module.reasons(text, levels.get(name, "none"))
        if not levels:
            found = [("review" if severity == "block" else severity, message) for severity, message in found]
        reasons += found
    reasons += other.reasons(text, levels, covered=tuple(LANGUAGE_RULES))
    reasons += other.readability(text, levels, LANGUAGE_RULES)
    return reasons
