"""Conditions of the job itself: shifts and fixed times, professional registration, and checks you have to show.

These are worded as short facts ("Alternate weekends", "NMC registration") far more often than as "you must", so every
sentence of the posting is read, apart from its benefits and what it says about the employer. Nothing here looks at a
profile, and nothing read here is ever taken as proof that you lack it.
"""
import functools
import re

from . import document, experience, regulators
from .common import wished

_DUTY = re.compile(
    # "a fundamental shift in business operations" is a change, not a shift to work
    r"(?<!fundamental )(?<!paradigm )(?<!cultural )(?<!strategic )(?<!seismic )(?<!mindset )(?<!major )(?<!significant )"
    r"\bshifts?\b(?!\s+(?:towards?\b|away from|left\b|in (?:business|how|the way|mindset|focus|approach|thinking)))|"
    r"nachtwache|\bdauernacht|\bshift (?:work|pattern|system)|\brota\b|\bnights?\b(?! (?:club|market))|\bweekends?\b|\bsaturdays?\b|"
    r"\bsundays?\b|\bbank holiday|\bon[- ]call\b|\bevenings?\b|\blate surger|\bterm[- ]time\b|"
    r"\w*schicht(?:\b|dienst|betrieb|system|en\b)|nachtdienst|nachtbereitschaft|wochenend|sonn- und feiertag|feiertags|"
    r"\ban feiertagen|samstag|rufbereitschaft|bereitschaftsdienst|notdienst|(?:spät|früh)(?:- und \w+)?dienst|"
    r"\bspätdienste|montageeins[aä]tz|"
    # fixed times of day, and a fixed number of days
    r"\b\d{1,2}(?:[.:]\d\d)?\s*(?:am|pm)?\s*(?:to|bis|-|–)\s*\d{1,2}(?:[.:]\d\d)?\s*(?:am\b|pm\b|uhr\b)|"
    r"\b(?:ab|um|bis) \d{1,2}(?:[.:]\d\d)? uhr\b|"
    r"\b(?:\d|one|two|three|four|five|ein\w*|zwei|drei|vier|fünf) (?:fixed |feste[n]? )?(?:days?|mornings?|afternoons?|"
    r"evenings?|tage[n]?|vormittage[n]?|nachmittage[n]?) (?:a|per|each|pro|in der|die) (?:week|woche)", re.I)
_WEEKLY = re.compile(r"\b\d{1,2}(?:[.,]\d)?\s*(?:wochenstunden|(?:stunden|std\.?|hours?|hrs?)\s*(?:/|pro|per|a|die|in der|"
                     r"je)?\s*(?:woche|week|wk|wöchentlich|weekly))|\b\d{1,2}\s*stunden[,]? (?:verteilt|wöchentlich)|"
                     r"\b\d{1,2}\s*hours? (?:per week|weekly)|\bfull[- ]time, \d\d hours\b", re.I)
# money, time off and offers are not duties; a duty the posting rules out is none either
_NOT_A_DUTY = re.compile(r"zuschl[aä]g|zulage|pauschale|\ballowances?\b|\benhancements?\b|\bpremium|\benhanced \w+ rate|"
                         r"\bwe (?:offer|pay)\b|\bwir (?:bieten|zahlen)|\bunser angebot|\bgeboten:|^benefits:|"
                         r"\bnot used\b|\brarely\b|\bnur (?:sehr )?selten|"
                         r"\b(?:no|never|keine?[rn]?|ohne|nie)\s+(?:[\w-]+\s+){0,2}(?:shift|night|weekend|evening|on[- ]call|"
                         r"\w*schicht|nacht|wochenend|rufbereitschaft)|\b(?:weekends?|wochenenden?) (?:off|free|frei)\b|"
                         r"\b(?:plan|erstell\w*|koordinier\w*|manag\w*|organi[sz]\w*)\b[^.;]{0,20}\b(?:rota|shift|schicht|dienst)",
                         re.I)

# registration or state recognition: -> the field of study it stands on
_REGISTRATION = (
    (re.compile(r"(?i:\bexamen\b[^.;]{0,30}pflege|\bexaminierte[rn]? (?:\w+- und )?\w*(?:pflege|kranken|alten))"), "health"),
    (re.compile(r"(?i:berufsurkunde|berufszulassung|berufserlaubnis|erlaubnis zum führen der berufsbezeichnung|"
                r"staatliche[rn]? anerkennung|staatlich anerkannt\w*|anerkennung als \w+)"), ""),
)
_HEALTH_WORDS = re.compile(r"pflege|kranken|medizin|therap|pharma|\bnurs", re.I)
_SOCIAL_WORDS = re.compile(r"erzieh|pädagog|sozial", re.I)
_CHECKS = {name: re.compile(words, re.I) for name, words in {
    "criminal record check": r"\bDBS\b|führungszeugnis(?!antr)|criminal record (?:check|disclosure)|"
                             r"\bbackground (?:check|screening)|pre-employment (?:check|screening)s?|criminal background|"
                             r"enhanced disclosure|\bAccessNI\b|disclosure scotland|casier judiciaire|antecedentes penales",
    "police clearance": r"\bgarda vetting\b|\bpolice (?:clearance|check)\b|\bpolice (?:clearance )?certificate\b|\bpolice (?:report|record)\b|\bnational police check\b|"
                        r"\b(?:certificate|letter) of good conduct\b|\bgood conduct certificate\b|\bPCC\b|\bverklaring omtrent gedrag\b|"
                        r"\bcertificado de (?:antecedentes|buena conducta)\b|\bcertificat\w* (?:penal|giudiziale)\b",
    "children and vulnerable people check": r"working with children(?: check| card)?|\bWWCC\b|\bPVG\b|vulnerable sector|"
                                            r"\bchild(?:ren)? protection (?:check|clearance)|\bvulnerable adults? check|\bblue card\b",
    "measles protection": r"masern|measles",
    "vaccination record": r"impfnachweis|impfschutz gegen(?! masern)|hepatitis[- ]b (?:impf|vaccin|immun)",
    "food hygiene instruction": r"infektionsschutz(?!gesetz\b)|infektionsschutzgesetz|gesundheitszeugnis|\bifsg\b|"
                                r"belehrung vom gesundheitsamt",
    "first aid certificate": r"\bfirst aid\b(?=[^.;]{0,30}(?:certificat|course|training|qualif))|\b(?:paediatric|current) first aid|"
                             r"erste[- ]hilfe[- ](?:kurs|schein|nachweis|bescheinigung)",
    "professional driver certificate": r"\bdriver (?:cpc|qualification card)\b|\bcpc\b(?=[^.;]{0,30}(?:driver|lorry|hgv|bus))|"
                                       r"berufskraftfahrer\w*|fahrerqualifizierung\w*|\bcode ?95\b|\bykb\b|\bcqc\b|\bfimo\b|\bfco\b",
    "electrical authorisation": r"electrical (?:safety )?(?:authori[sz]ation|certification)|elektrofachkraft|unterwiesene person|"
                                r"habilitation [ée]lectrique",
    "security guard instruction (§ 34a)": r"§\s*34\s*a|sachkundeprüfung",
}.items()}
# what nearly every new employee shows or gets on the way in; the others are conditions of one job
_ROUTINE_CHECKS = ("criminal record check", "police clearance", "children and vulnerable people check", "measles protection",
                   "vaccination record", "food hygiene instruction", "first aid certificate")
_ITS_PAPER = r"[\w-]*(?:\s+(?:certificat\w+|zertifikat\w*|course|training|check|clearance|disclosure))?"
_CREDENTIAL = re.compile(r"\bmeisterbrief|facharztanerkennung|bestellfähigkeit|\bHLTA\b|\baccreditation\b[^.;]{0,20}(?:held|required)|"
                         # a special truck class on top of the basic forklift licence
                         r"(?:schubmaststapler|reach[- ]truck)\b[^.;]{0,40}(?:certificat|training|ticket|schein)",
                         re.I)
# the employer's offer or own task, and what is explicitly not needed
_NOT_HELD = re.compile(r"\bwir (?:bieten|übernehmen die kosten für (?:deine|ihre) (?:fort|weiter))|\bwe offer\b|"
                       r"\b(?:no|not|kein\w*|ohne)\b[^.;]{0,25}(?:required|needed|necessary|erforderlich|nötig|DBS\b)|"
                       r"\b(?:carry out|process\w*|prüf\w*|check applicants)\b[^.;]{0,25}(?:DBS|führungszeugnis)", re.I)


_DRIVING = regulators.DRIVING
_NO_DRIVING = re.compile(r"(?i)\b(?:no|not|kein\w*|ohne)\b|stapler|forklift")


def shows(check, qualifications):
    """Whether a qualification of yours names this check."""
    return bool(_CHECKS[check].search(qualifications))


_RANGE = re.compile(r"(\d{1,2})\s*(?:-|–|bis|to)\s*(\d{1,2})\s*\+?\s*(?:wochenstunden|stunden|std\b|hours?\b|hrs?\b|h\b)", re.I)
_AT_MOST = re.compile(r"(?i)\b(?:up to|no more than|a maximum of|max\.?|maximal|höchstens|bis zu)\s*$")


def hours_range(text, start, low, high):
    """-> (the least, the most) hours asked. "Up to 20 hours" asks for no minimum.

    `start` is where the number already read begins; a range written around it is taken instead."""
    for found in _RANGE.finditer(text):
        if found.start() <= start < found.end():
            low, high, start = int(found.group(1)), int(found.group(2)), found.start()
    return (0 if _AT_MOST.search(text[:start]) else low), high


# said to be of use, not asked
_OF_USE = re.compile(r"(?i)\b(?:useful|helpful|beneficial|an advantage|hilfreich|von nutzen)\b")


def without_routine(text):
    """The sentence without its routine checks and their paperwork: does it still ask for a certificate?"""
    for name in _ROUTINE_CHECKS:
        text = re.sub(f"(?:{_CHECKS[name].pattern}){_ITS_PAPER}", " ", text, flags=re.I)
    return text


def _fresh(found):
    """Entries a reader returns, copied one level down: a caller may change what it gets without touching the cache."""
    return [(kind, text, mandatory, {k: (list(v) if isinstance(v, (list, set)) else v) for k, v in data.items()})
            for kind, text, mandatory, data in found]


@functools.lru_cache(maxsize=30000)
def _sentence(text, preferred):
    """-> what one sentence of a posting holds of hours, registration and checks. It depends on the sentence and on
    whether it stands under a "preferred" heading, so a sentence that many postings share is read once."""
    found = []
    mandatory = not preferred and not wished(text) and not _OF_USE.search(text)
    if not _NOT_A_DUTY.search(text):
        weekly = _WEEKLY.search(text)
        if weekly:  # the number of hours is its own question: "permanent nights, 20 hours a week" asks both
            number = int(re.search(r"\d{1,2}", weekly.group()).group())
            low, high = hours_range(text, weekly.start(), number, number)
            found.append(("hours", text, mandatory, {"low": low, "high": high, "internship": False}))
        if _DUTY.search(text):
            found.append(("hours", text, mandatory, {"duty": True, "part": "duty", "routine": True}))
    if _NOT_HELD.search(text) or re.match(r"(?i)benefits:", text):
        return tuple(found)
    mine = regulators.read(text)
    for kind, data, _ in mine:
        found.append((kind, text, mandatory, {**data, "typed": True}))
    if not any(k == "licence" and d.get("name") == "professional registration" for k, d, _ in mine):
        for pattern, field in _REGISTRATION:
            if pattern.search(text):
                field = field or ("health" if _HEALTH_WORDS.search(text) else
                                  "social sciences" if _SOCIAL_WORDS.search(text) else "")
                found.append(("licence", text, mandatory, {"name": "professional registration", "field": field}))
                break
    if (_DRIVING.search(text) and not _NO_DRIVING.search(text)
            and not any(k == "licence" and d.get("name") == "driving licence" for k, d, _ in mine)):
        found.append(("licence", text, mandatory, {"name": "driving licence"}))
    # a sentence that also names a condition of this one job is asked about that, not passed as routine
    checks = sorted((name for name, pattern in _CHECKS.items() if pattern.search(text)),
                    key=_ROUTINE_CHECKS.__contains__)
    for position, name in enumerate(checks):  # each check is asked and answered by itself
        found.append(("certification", text, mandatory, {"name": name, "check": name, "field": "",
                                                         "routine": name in _ROUTINE_CHECKS,
                                                         **({"part": name} if position else {})}))
    if _CREDENTIAL.search(text) and (not checks or checks[0] in _ROUTINE_CHECKS):
        found.append(("certification", text, mandatory, {"name": text, "field": "", "part": "credential"}))
    return tuple(found)


def read(description):
    """-> [(kind, sentence, mandatory, data)] with kind hours, licence or certification."""
    found = []
    for sentence in document.parse(description):
        text = sentence.text
        if sentence.section in (document.BENEFITS, document.ABOUT) or experience.not_about_you(text):
            continue
        found += _fresh(_sentence(text, sentence.section == document.PREFERRED_SECTION))
    return found
