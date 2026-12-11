"""How strong an application would be. Separate from eligibility: it never blocks, asks or reorders a decision.

Read from experience, qualifications and what the posting only wishes for. "unknown" means the posting asks nothing of
that kind that could be compared.
"""
from . import relevance

STRONG, FAIR, WEAK, UNKNOWN = "strong", "fair", "weak", "unknown"
_COUNTED = ("experience_years", "experience_area", "skill", "degree_level", "study_field", "certification", "licence")
_CENTRAL = ("experience_area", "degree_level", "study_field", "certification")
_ALSO_REQUIRED = ("language", "enrolment")
_QUALIFICATIONS = ("degree_level", "study_field", "certification", "licence")
_MOST = 8


def judge(vacancy, profile, requirements, experience_gap):
    """-> {"level": strong|fair|weak|unknown, "strengths": [text], "gaps": [text], "unknown": [text]}"""
    # a routine condition you have not answered says nothing about how strong you are
    requirements = [r for r in requirements if not (r.get("routine") and r["status"] == "unknown")]
    counted = [r for r in requirements if r["type"] in _COUNTED]
    line = lambda r: f"{r['why']}{'' if r['mandatory'] else ' (wished, not required)'}"
    strengths = [line(r) for r in counted if r["status"] == "met"]
    gaps = [line(r) for r in counted if r["status"] == "unmet"]
    unclear = [line(r) for r in counted if r["status"] in ("unknown", "transferable")]
    missing = [r for r in counted if r["mandatory"] and r["status"] == "unmet"]

    # nothing required may be open or unmet in a "strong" application, whatever else is in its favour
    # a qualification that is only close to the one required is not held either
    open_ = any(r["mandatory"] and r["type"] in _COUNTED + _ALSO_REQUIRED
                and r["status"] in ("unknown", "unmet", *(["transferable"] if r["type"] in _QUALIFICATIONS else []))
                for r in requirements)

    years = profile.get("years_experience")
    senior = relevance.senior_title(vacancy.get("title")) and years is not None and float(years) < 3
    if senior:
        gaps.insert(0, f"The title suggests a senior role; your profile has {float(years):g} year(s)")

    if not counted and not senior:
        level = UNKNOWN
    elif senior or experience_gap >= 2 or len(missing) >= 2 or any(r["type"] in _CENTRAL for r in missing):
        level = WEAK
    elif not open_ and len(strengths) >= 2 and len(strengths) > len(unclear):
        level = STRONG
    else:
        level = FAIR
    unique = lambda items: list(dict.fromkeys(items))[:_MOST]
    return {"level": level, "strengths": unique(strengths), "gaps": unique(gaps), "unknown": unique(unclear)}
