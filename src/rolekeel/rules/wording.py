"""What a posting says about visa sponsorship and about who may apply at all (English and German wording)."""
import re

from .common import sentences

_CONTEXT = re.compile(r"visa|work permit|work(?:ing)? (?:authori[sz]ation|rights)|authori[sz]ed to work|"
                      r"right to work|immigration|sponsorship|arbeitserlaubnis", re.I)
_NO_SPONSOR = re.compile(
    r"\b(?:no|not(?!\s+(?:only|just))|cannot|can't|unable to|don't|doesn't|won't|without)\b"
    r"(?:(?!\bbut\b|\bif\b|\band\s+(?:we\s+|will\s+|do\s+)?(?:offer|provide|sponsor))[^.;,:]){0,45}\bsponsor|"
    r"\bsponsor\w*[^.;,:]{0,25}\b(?:not|cannot|won't)\b(?:\s+be)?(?:\s+\w+)?\s+(?:available|offered|provided|possible)|"
    r"\bsponsor\w*(?:\s+\w+){0,2}?\s+(?:is\s+|are\s+)?unavailable|\bkein\w*\s+(?:visa[- ]?)?sponsor", re.I)
_OFFERS = re.compile(
    r"\bsponsorship\b[^.;,]{0,20}\b(?:available|offered|provided|possible)\b|"
    r"\b(?:we|company)\s+(?:will\s+|can\s+|do\s+)?(?:offer|provide|sponsor)\w*\b[^.;]{0,20}\b(?:visas?|sponsorship|work permit)",
    re.I)
_NEGATION = re.compile(r"\b(?:not(?!\s+(?:only|just|currently|yet))|cannot|can't|won't|unable)\b", re.I)
# Who may apply at all. "national banks" is not meant: only citizens, nationals (plural), "a ... national", nationality.
_WHO = re.compile(r"\b(?:citizens?|nationals|citizenship|nationality)\b|\bbe (?:a|an) \w+ national\b|"
                  r"\bpermanent residents?\b|\bclearance\b", re.I)
_LIMIT = re.compile(r"\b(?:only|must|required|require\w*|mandatory|essential|need\w*|have to|has to|open to|reserved|"
                    r"eligible|applicants?|candidates?|hold|active|security)\b", re.I)
_NO_LIMIT = re.compile(r"\b(?:do(?:es)? not|don't|no) need\b|\bnot (?:required|necessary)\b|\bregardless\b|\bwithout regard\b|\bno clearance\b",
                       re.I)


# sponsorship that has nothing to do with visas
_COMMERCIAL = re.compile(r"\bsponsorships?\s+(?:sales|deals?|revenue|management|manager|marketing|activation|packages?|"
                         r"partnerships?|events?)\b", re.I)
_EITHER_WAY = re.compile(r"\bwith or without\b|\bwhether\b|\bor not\b", re.I)


def _conditional(sentence, match):
    """"If you do not have the right to work we can sponsor" and "whether or not you need a visa" refuse nothing."""
    before = re.split(r"[,;:]", sentence[:match.start()])[-1]
    return bool(_EITHER_WAY.search(sentence) or re.search(r"\bif\b", before + match.group(0), re.I))


def sponsorship(text):
    """-> (status, evidence); status: offered | not_offered | unclear | not_mentioned."""
    found = {}
    hedged = ""
    for sentence in sentences(text):
        sentence = _COMMERCIAL.sub(" ", sentence)
        if not _CONTEXT.search(sentence):
            continue
        refusal = _NO_SPONSOR.search(sentence)
        if refusal and _conditional(sentence, refusal):
            hedged = hedged or sentence[:200]
        elif refusal:
            found.setdefault("not_offered", sentence[:200])
        elif _OFFERS.search(sentence) and not _NEGATION.search(sentence):
            found.setdefault("offered", sentence[:200])
    if len(found) == 2:
        return "unclear", found["not_offered"]
    return next(iter(found.items()), ("unclear", hedged) if hedged else ("not_mentioned", ""))


def restrictions(text):
    return [("review", f'The posting restricts who may apply: "{s[:160]}"') for s in sentences(text)
            if _WHO.search(s) and _LIMIT.search(s) and not _NO_LIMIT.search(s)][:2]
