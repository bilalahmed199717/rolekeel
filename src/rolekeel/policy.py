"""What each screening policy does with one requirement: one table, read by `rules/compare.py`.

docs/CONFIGURATION.md shows the same table in words, and the tests check every cell. Only a mandatory requirement that
is not met has an effect. A preferred one never changes a decision, and missing information is never confirmation.
From left to right a cell never becomes milder, so Flexible <= Balanced <= Strict holds for every posting.

One exception to the table: a routine condition (shifts and fixed times, the checks every new employee shows) that you
have not answered is listed with its sentence and does not change a Flexible or Balanced decision. Answered "no", or
shown unmet by your own facts, it counts like any other.
"""
POLICIES = ("flexible", "balanced", "strict")
BLOCK, REVIEW = "block", "review"

# stated demands: you meet them or you do not
HARD = ("language", "enrolment", "authorisation", "residence", "licence", "certification", "hours")
BACKGROUND = ("degree_level", "study_field", "experience_area")
YEARS = ("experience_years",)
SOFT = ("skill", "other")
TYPES = HARD + BACKGROUND + YEARS + SOFT

_ASK = (REVIEW, REVIEW, REVIEW)
_ROUTINE = ("note", "note", REVIEW)
# (requirement types, statuses, what flexible, balanced and strict do); every (type, status) appears exactly once
TABLE = (
    (HARD, ("unmet",), (BLOCK, BLOCK, BLOCK)),
    (BACKGROUND, ("unmet",), (REVIEW, BLOCK, BLOCK)),
    (YEARS, ("unmet",), (REVIEW, REVIEW, BLOCK)),  # "unmet" already means: short by more than your tolerance
    (SOFT, ("unmet",), _ASK),
    (TYPES, ("transferable",), _ASK),  # only related to what is asked
    (TYPES, ("unknown",), _ASK),
)
CELLS = {(kind, status): actions for kinds, statuses, actions in TABLE for kind in kinds for status in statuses}


def severity(item, policy):
    """-> "block", "review", "note" or None for one requirement {"type", "mandatory", "status", "routine"}."""
    if not item["mandatory"] or item["status"] == "met":
        return None
    if item.get("routine") and item["status"] == "unknown":
        return _ROUTINE[POLICIES.index(policy)]
    return CELLS.get((item["type"], item["status"]), _ASK)[POLICIES.index(policy)]
