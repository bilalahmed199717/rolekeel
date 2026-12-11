"""From where a job may be done, as the posting words it (English and German).

"Remote" is not "remote worldwide". Four things are kept apart:

  where the job is   the recorded country, else the countries the location line names
  remote scope       worldwide, named countries or a region, or not stated
  residency          where applicants must live, or where the employer hires
  right to work      the countries whose work permission is asked (time zones are noted beside these)

Only a plain sentence can block. A hedged one ("ideally", "or equivalent", "if") is a question, and what a posting does
not state stays a question too. No law is encoded: regions are only lists of names.
"""
import functools
import re

from .. import places
from ..schema import code, is_country_code
from . import document
from .common import DOUBT, PREFERRED, sentences, wished
from .stated import COUNTRIES, _undot, named_countries

WORLD = "worldwide"
_GERMAN = {
    "österreich": "AT", "oesterreich": "AT", "schweiz": "CH", "niederlande": "NL", "den niederlanden": "NL",
    "frankreich": "FR", "großbritannien": "GB", "grossbritannien": "GB", "vereinigten königreich": "GB",
    "vereinigtes königreich": "GB", "irland": "IE", "polen": "PL", "spanien": "ES", "italien": "IT", "belgien": "BE",
    "luxemburg": "LU", "dänemark": "DK", "schweden": "SE", "norwegen": "NO", "finnland": "FI", "tschechien": "CZ",
    "ungarn": "HU", "rumänien": "RO", "bulgarien": "BG", "griechenland": "GR", "indien": "IN", "den usa": "US",
    "vereinigten staaten": "US", "deutschlands": "DE", "österreichs": "AT", "kanada": "CA", "türkei": "TR", "der schweiz": "CH", "der türkei": "TR",
}
_EEA = places._STRICT["eu"] | {"IS", "LI", "NO"}
_REGIONS = {**places._STRICT, "eea": _EEA, "european economic area": _EEA, "europa": places._STRICT["europe"],
            "europäischen union": places._STRICT["eu"], "europäische union": places._STRICT["eu"],
            "ewr": _EEA, "dach-region": places._STRICT["dach"], "dach region": places._STRICT["dach"]}
_NAMES = {**{n: {c} for n, c in COUNTRIES.items()}, **{n: {c} for n, c in _GERMAN.items()}, **_REGIONS}
# "us", "uk" and "eu" are words too: these short names count only in capitals
_SHORT = {"amer", "us", "usa", "uk", "uae", "eu", "eea", "ewr", "u.s", "u.k"}
_NAME = "|".join((re.escape(n.upper()) if n in _SHORT else f"(?i:{re.escape(n)})")
                 for n in sorted(_NAMES, key=len, reverse=True))
# the wrapper each place pattern has, cut off here (Python 3.11 allows no backslash inside an f-string expression)
_HEAD, _TAIL = len(r"(?<!\w)(?:"), len(r")(?!\w)")
_CITY = "|".join(f"(?i:{p.pattern[_HEAD:-_TAIL]})" for p in places._PATTERNS.values())
_ONE = rf"(?:(?i:the|der|die|den|dem)\s+)?(?:{_NAME}|{_CITY})(?!\w)"
_LIST = rf"(?P<where>{_ONE}(?:\s*(?:,|/|&|\bor\b|\band\b|\boder\b|\bund\b)\s*(?:(?i:and|or)\s+)?{_ONE})*)"
_EVERY = re.compile(rf"(?<!\w)(?:{_NAME}|{_CITY})(?!\w)")
# every pattern with a list of places needs one of these names, so a sentence without any is not tried against them
_SOME_PLACE = re.compile(rf"(?:{_NAME}|{_CITY})(?!\w)")


def _countries(text):
    found = set()
    for name in _EVERY.findall(text):
        low = name.lower()
        if low in _NAMES:
            found |= _NAMES[low]
        else:
            found |= {c for c, pattern in places._PATTERNS.items() if pattern.search(name)}
    return found


def _rx(*patterns):
    """Patterns in which {L} is a list of places. Letter case is ignored except inside the place names."""
    return [re.compile("(?i:" + p.replace("{L}", ")" + _LIST + "(?i:") + ")") for p in patterns]


_IN = r"(?:(?:from\s+)?any\s+(?:location|place|city|town)\s+(?:in|within)|(?:from\s+)?anywhere\s+(?:in|within)|in|within|inside|from|across|throughout)"
_MUST = r"(?:must|need(?:s)?\s+to|have\s+to|has\s+to|should|required\s+to)"
_LIVE = r"(?:based|located|living|resident|residing|domiciled)"
_PEOPLE = r"(?:candidates|applicants|people|residents|employees|those)"

# remote scope: from where the work may be done
_SCOPE = _rx(
    rf"\bremote(?:ly)?(?:\s+(?:work|working|role|position|job))?(?:\s+is)?(?:\s+(?:only|possible|available))*\s+{_IN}\s+{{L}}",
    rf"\bwork(?:ing)?\s+(?:remotely|from\s+home)\s+(?:only\s+)?{_IN}\s+{{L}}",
    rf"\bwork(?:ing)?\s+from\s+anywhere\s+(?:in|within)\s+{{L}}",
    rf"\bremote\s*(?:[-–—:,|/(]\s*|\bin\s+)(?:only\s+)?{{L}}",
    rf"{{L}}\s*[- ]\s*(?:wide\s+)?(?:only\s+)?remote\b",
    rf"{{L}}\s*[-(,]\s*remote\b",
    rf"\bremote(?:ly)?\s+(?:innerhalb|aus|in|von)\s+(?:ganz\s+)?{{L}}",
    rf"\b(?:remote|home[- ]?office|mobil\w*\s+arbeit\w*)[^.;]{{0,40}}?\b(?:innerhalb|aus|von überall in)\s+(?:ganz\s+)?{{L}}",
    rf"\bvon\s+überall\s+(?:in|innerhalb)\s+{{L}}",
    rf"\b(?:aus|in)\s+ganz\s+{{L}}\s+(?:remote|arbeiten|tätig)",
    rf"\barbeite\w*\s+(?:remote\s+)?aus\s+ganz\s+{{L}}",
    rf"\b(?:based|located|live|living|work(?:ing)?)\s+anywhere\s+(?:in|within)\s+{{L}}",
    rf"\b(?:from|in)\s+any\s+{{L}}\s+(?:member\s+state|country)",
    rf"\bvon\s+jedem\s+ort\s+(?:in|innerhalb)\s+{{L}}",
    rf"{{L}}[- ]based\s+remote\s+(?:position|role|job)",
)
_COMPOUND = (("deutschlandweit", {"DE"}), ("österreichweit", {"AT"}), ("schweizweit", {"CH"}),
             ("europaweit", _REGIONS["europe"]), ("eu-weit", _REGIONS["eu"]))
_COMPOUND_REMOTE = re.compile(r"remote|home[- ]?office|mobil\w*\s+arbeit|von zu ?hause", re.I)
_WORLDWIDE = re.compile(
    r"\bwork(?:ing)?\s+(?:remotely\s+)?from\s+anywhere\b(?!\s+(?:in|within)\s+(?!the world))|"
    r"\banywhere\s+in\s+the\s+world\b|\bfrom\s+anywhere\s+on\s+(?:earth|the planet)\b|"
    r"\bremote(?:ly)?\s*[-–—:,(]?\s*(?:worldwide|globally)\b|\b(?:worldwide|globally)[- ]remote\b|\bfully\s+global\s+remote\b|"
    r"\bwe\s+hire\s+(?:globally|worldwide|anywhere)\b|\bhire\s+(?:people\s+)?(?:in|from)\s+any\s+country\b|"
    r"\banywhere\s+(?:across|around)\s+the\s+(?:globe|world)\b|\bweltweit\s+(?:remote|arbeiten)\b|\bremote\s+weltweit\b|"
    r"\bvon\s+überall\s+(?:auf\s+der\s+welt|aus\s+arbeiten)\b", re.I)
# working abroad for a while is a benefit, not the scope of the job
_FOR_A_WHILE = re.compile(r"\b(?:up\s+to|for)\s+(?:\w+\s+){0,2}?(?:days?|weeks?|months?)\b|\b(?:days?|weeks?)\s+(?:per|a)\s+year\b|"
                          r"\bworkation|\bbis zu\s+\d+\s+(?:tage|wochen)|\b(?:tage|wochen)\s+(?:im|pro)\s+jahr\b", re.I)

# residency, and where the employer hires
_RESIDENCY = _rx(
    rf"\b{_MUST}\s+(?:currently\s+)?(?:be\s+)?(?:physically\s+)?(?:{_LIVE}|live|reside)\s+{_IN}\s+(?:one\s+of\s+(?:the\s+following(?:\s+countries)?|these\s+countries)\s*:?\s*)?{{L}}",
    rf"\b{_MUST}\s+be\s+(?:a\s+)?residents?\s+of\s+{{L}}",
    rf"\b(?:exclusively|only|limited|restricted|reserved)\b[^.;]{{0,50}}?\b(?:residing\s+in|living\s+in|based\s+in|located\s+in|residents?\s+(?:of|in))\s+{{L}}",
    rf"\b(?:available|open|limited|restricted)\s+(?:only\s+)?to\s+{{L}}\s+residents\b",
    rf"\bopen\s+to\s+{_PEOPLE}\s+(?:across|throughout|within|in|from)\s+{{L}}(?!\s+and\s+beyond)",
    rf"\b(?:only\s+(?:open|available)\s+to|open\s+(?:only\s+)?to)\s+{_PEOPLE}\s+(?:who\s+(?:are|live|reside)\s+)?(?:{_LIVE}\s+)?(?:in|within|of|from)\s+{{L}}",
    rf"\b{_PEOPLE}\s+(?:must|need\s+to|should|have\s+to)\s+be\s+{{L}}[- ]based",
    rf"{{L}}[- ]based\s+{_PEOPLE}(?:\s+only)?\b",
    rf"\b(?:we\s+)?(?:can\s+|are\s+able\s+to\s+)?only\s+(?:hire|employ|consider|accept)\s+(?:\w+\s+){{0,3}}?(?:{_LIVE}\s+|who\s+(?:live|reside|are\s+{_LIVE})\s+)?(?:in|within|from)\s+{{L}}",
    rf"\b(?:for|seek(?:ing)?|looking\s+for|hir(?:e|ing)|open\s+to)\s+(?:\w+\s+)?(?:candidates|applicants|people|contractors|"
    rf"developers|engineers)\s+(?:who\s+are\s+)?{_LIVE}\s+in\s+{{L}}",
    rf"\b(?:looking\s+for|seeking)\s+(?:someone|a\s+\w+|candidates)\s+(?:who\s+is\s+)?{_LIVE}\s+in\s+{{L}}",
    rf"\bresiden(?:cy|ce)\s+in\s+{{L}}\s+(?:is\s+)?(?:required|mandatory|essential|a\s+must)",
    rf"\byou\s+(?:live|reside|are\s+{_LIVE})\s+in\s+{{L}}",
    rf"\b(?:role|position|job)\s+(?:is|must\s+be)\s+{_LIVE}\s+in\s+{{L}}",
    rf"\b(?:wohnsitz|wohnort|lebensmittelpunkt)\s+(?:in|innerhalb)\s+{{L}}",
    rf"\bdu\s+(?:lebst|wohnst)\s+(?:bereits\s+)?(?:in|innerhalb)\s+{{L}}",
    rf"\bdu\s+(?:musst|solltest)\s+(?:in|innerhalb)\s+{{L}}\s+(?:leben|wohnen|ansässig)",
    rf"\bnur\s+(?:bewerber\w*|bewerbungen|personen|kandidat\w*)(?:[*:_]\w+)?\s+(?:mit\s+(?:wohnsitz|wohnort)\s+)?(?:aus|in)\s+{{L}}",
)
# a residence noun alone ("Wohnsitz in X") asks something only with a demanding word, or under the requirements
_NOUN = re.compile(r"\b(?:wohnsitz|wohnort|lebensmittelpunkt|residen(?:cy|ce))\b", re.I)

_PERMIT = r"(?:right|authori[sz](?:ed|ation)|permission|eligib(?:le|ility)|permit|entitled|permitted|allowed)"
_RIGHT = _rx(
    rf"\b(?:{_MUST}|requires?|you\s+(?:have|hold|possess))\b[^.;]{{0,60}}?\b{_PERMIT}\s+(?:to\s+)?(?:live\s+and\s+)?work\s+"
    rf"(?:(?:full[- ]time|part[- ]time|permanently|legally|remotely)\s+)?in\s+{{L}}",
    rf"\b(?:right|authori[sz]ation|permission|eligibility|permit)\s+to\s+(?:live\s+and\s+)?work\s+in\s+{{L}}",
    rf"\b(?:legally\s+)?(?:eligible|authori[sz]ed|entitled|permitted)\s+to\s+work\s+in\s+{{L}}",
    rf"\b(?:valid\s+)?work\s+(?:permit|authori[sz]ation|visa)\s+(?:for|in)\s+{{L}}",
    rf"\b(?:arbeitserlaubnis|arbeitsberechtigung|arbeitsgenehmigung)\s+(?:für|in)\s+{{L}}",
)
_HERE = re.compile(r"\b(?:right|authori[sz](?:ed|ation)|permission|eligib(?:le|ility))\s+to\s+work\s+in\s+(?:this|the)\s+"
                   r"country\b", re.I)
# the employer talking about its help, or about the subject, asks nothing
_NOT_ASKED = re.compile(r"\bwe\s+(?:will\s+|can\s+)?(?:help|assist|support|sponsor)\b|\bexperience\s+(?:with|in|of)\b|"
                        r"\bknowledge\s+of\b|\bwir\s+(?:helfen|unterstützen)\b", re.I)
_NEGATED = re.compile(r"\b(?:no|not|don't|doesn't|needn't)\b(?:\s+(?:need|have|required|necessary))?(?:\s+(?:to|for))?"
                      r"(?:\s+(?:you|candidates|applicants))?\s+(?:to\s+)?be\b|\bno\s+need\b|\bnot\s+(?:limited|restricted)\s+to\b|"
                      r"\b(?:regardless|irrespective)\s+of\b|\bkein\w*\s+wohnsitz\b|\bmust\s+not\b", re.I)


# a privacy notice ("If you are located in the EEA, you have the right to ...") says nothing about who may apply
_PRIVACY = re.compile(r"(?=.*(?:data protection|privacy (?:notice|policy|laws?)|personal (?:data|information)|\bGDPR\b|"
                      r"\bDSGVO\b|datenschutz))(?=.*(?:\bif you\b|\brights?\b|\bwenn (?:du|sie)\b))", re.I)
# where a salary range applies is not a limit on who may apply
_ABOUT_PAY = re.compile(r"\bsalary\b|\bcompensation\b|\bpay (?:range|band)\b", re.I)


# "without sponsorship" and "applicants without it cannot be considered" make a demand firmer, not softer
_FIRM = re.compile(r"\bwithout\s+(?:the\s+need\s+for\s+)?(?:visa\s+)?sponsorship\b|"
                   r"\bwithout\b[^.;]*\b(?:cannot|can't|will\s+not|won't)\s+be\s+considered\b", re.I)


def _plain(sentence, span):
    """A demand, not a wish or a choice. The list of places itself may say "or"."""
    firm = _FIRM.search(sentence)
    if firm:
        sentence = sentence[:firm.start()] + " " * len(firm.group(0)) + sentence[firm.end():]
    rest = sentence[:span[0]] + " " + sentence[span[1]:]
    return not (DOUBT.search(rest) or PREFERRED.search(rest))


@functools.lru_cache(maxsize=4000)
def _read(title, location, description):
    found = []

    def add(kind, allowed, sentence, plain):
        found.append((kind, WORLD if allowed == WORLD else frozenset(allowed), sentence.strip()[:200], plain))

    # a short line of its own ("Location: Remote - UK") reads like a title: its dash does not end a sentence
    headings = [line.strip() for line in description.splitlines()
                if len(line) <= 80 and re.search(r"\s[-–—]\s", line) and re.search(r"remote", line, re.I)
                and not _NEGATED.search(line) and not wished(line)]
    for part in (title, location, *headings):
        for pattern in _SCOPE:
            for match in pattern.finditer(part):
                add("scope", _countries(match.group("where")), part, True)
        if _WORLDWIDE.search(part):
            add("scope", WORLD, part, True)
    parsed = document.parse(description)
    wishes = {s.text for s in parsed if s.section == document.PREFERRED_SECTION}
    for sentence in sentences(_undot(description)):
        wish = wished(sentence) or any(sentence in text or text in sentence for text in wishes)
        negated = _NEGATED.search(sentence)
        if _WORLDWIDE.search(sentence) and not _FOR_A_WHILE.search(sentence) and not negated:
            add("scope", WORLD, sentence, True)
        if negated or _NOT_ASKED.search(sentence) or _PRIVACY.search(sentence):
            continue
        low = sentence.lower()
        named_here = _SOME_PLACE.search(sentence)
        for word, allowed in _COMPOUND:
            if word in low and _COMPOUND_REMOTE.search(sentence):
                add("scope", allowed, sentence, not PREFERRED.search(sentence))
        for kind, patterns in (("scope", _SCOPE), ("residency", _RESIDENCY), ("right", _RIGHT)) if named_here else ():
            for pattern in patterns:
                match = pattern.search(sentence)
                if not match or kind == "scope" and _FOR_A_WHILE.search(sentence):
                    continue
                if wish and kind != "scope":
                    continue  # a wish restricts nobody
                if kind == "residency" and _ABOUT_PAY.search(sentence):
                    continue
                plain = _plain(sentence, match.span("where"))
                if kind == "residency" and _NOUN.search(match.group(0)):
                    plain = plain and bool(re.search(r"erforderlich|voraus|zwingend|voraussetzung|required|mandatory|"
                                                     r"essential|must|nur\b|ausschließlich|only", sentence, re.I))
                where = match.group("where")
                # "must live in Hamburg" asks more than the country: whether you are in the town is judged by `compare`
                town = kind == "residency" and not any(n.lower() in _NAMES for n in _EVERY.findall(where))
                add("town" if town else kind, _countries(where), sentence, plain)
                break
        if _HERE.search(sentence) and not wish:
            found.append(("right", None, sentence.strip()[:200], _plain(sentence, (0, 0))))
    return tuple(dict.fromkeys(found))


def read(vacancy):
    """-> [(kind, countries | "worldwide" | None for "the job's country", sentence, plain)]; kind is scope, residency,
    town (residency in a named town, given as its country) or right."""
    return list(_read(str(vacancy.get("title") or ""), str(vacancy.get("location") or ""),
                      str(vacancy.get("description") or "")))


def scope(vacancy):
    """What the posting says about where applicants may be: WORLD, a set of countries, or None when it does not say."""
    allowed, world = set(), False
    for kind, where, _, _ in read(vacancy):
        if where == WORLD:
            world = True
        elif kind != "right" and where:
            allowed |= where
    return WORLD if world else allowed or None


def _list(countries):
    for name, label in (("europe", "Europe"), ("emea", "EMEA"), ("eea", "the EEA"), ("eu", "the EU"), ("dach", "DACH"),
                        ("latam", "Latin America"), ("americas", "the Americas"), ("apac", "APAC")):
        if countries == _REGIONS[name]:
            return label
    # "EMEA or the Americas" by its regions, not as a long row of codes
    labels, rest = [], set(countries)
    for name, label in (("emea", "EMEA"), ("europe", "Europe"), ("eu", "the EU"), ("americas", "the Americas"),
                        ("apac", "APAC")):
        if _REGIONS[name] <= rest:
            labels.append(label)
            rest -= _REGIONS[name]
    return ", ".join(labels + sorted(rest))


def _item(kind, status, quote, why, fact=""):
    return {"type": kind, "mandatory": True, "status": status, "quote": quote, "why": why, **({"fact": fact} if fact else {})}


def findings(vacancy, profile):
    """-> ([(severity, text)], [requirement]) for residency, remote scope and right to work."""
    home = profile.get("location", {})
    residence = code(home.get("country"))
    relocate = str(home.get("relocate", "")).lower()
    authorised = {code(c) for c in profile.get("work_authorisation", [])}
    sponsored = {code(c) for c in profile.get("needs_sponsorship", [])}
    text = f"{vacancy.get('title', '')}\n{vacancy.get('description', '')}"
    offered = vacancy.get("sponsorship") == "offered" or re.search(r"\bsponsor", text, re.I) and not re.search(
        r"\b(?:no|not|cannot|unable)\b[^.;]{0,40}sponsor", text, re.I)
    reasons, items = [], []
    limits = read(vacancy)
    for kind, where, sentence, plain in limits:
        short = sentence[:150]
        if where == WORLD:
            continue
        if kind == "right":
            if where is None:
                where = {code(vacancy.get("country"))} if is_country_code(vacancy.get("country")) else set()
            named = _list(where) if where else "the job's country"
            if where & authorised:
                reasons.append(("note", f'The right to work in {named} is asked; your profile has it: "{short}"'))
                items.append(_item("authorisation", "met", sentence, f"Right to work in {named}: your profile has it"))
                continue
            if where and where <= sponsored and plain and not offered:
                severity, status = "block", "unmet"
                why = f"The right to work in {named} is required and you would need sponsorship"
            else:
                severity, status = "review", "unknown"
                why = f"The right to work in {named} is asked"
            reasons.append((severity, f'{why}: "{short}"'))
            fact = "work_authorisation" if status == "unknown" and not (authorised or sponsored) else ""
            items.append(_item("authorisation", status, sentence, why, fact))
            continue
        if not where:
            continue
        named = _list(where)
        if residence in where:
            if kind == "town":
                continue
            reasons.append(("note", f'Applicants may be in {named}, which includes you: "{short}"'))
            items.append(_item("residence", "met", sentence, f"Open to people in {named}"))
            continue
        # a second sentence that does include you means the posting offers a choice: yours to read
        elsewise = any(w == WORLD or k != "right" and w and residence in w for k, w, _, _ in limits)
        if residence and relocate == "no" and plain and not elsewise:
            why = f"Applicants must be in {named}; you live in {residence} and will not relocate"
            reasons.append(("block", f'{why}: "{short}"'))
            items.append(_item("residence", "unmet", sentence, why))
        else:
            why = f"Applicants are expected to be in {named}" + ("" if residence else "; add [location] country")
            reasons.append(("review", f'{why}: "{short}"'))
            items.append(_item("residence", "unknown", sentence, why, "" if residence else "location.country"))
    order = {"block": 0, "review": 1, "note": 2}
    reasons = sorted(dict.fromkeys(reasons), key=lambda r: order[r[0]])
    unique = {(i["type"], i["status"], i["quote"]): i for i in items}
    return reasons[:8], list(unique.values())[:8]


def elsewhere(vacancy, wanted):
    """Why a posting is outside the countries you search, or "". This is your search, not eligibility.

    What the posting itself says wins: worldwide or a list with one of your countries keeps it. A plain limit to other
    countries leaves it out. Otherwise the place it is listed in counts, so that "remote" alone does not open it."""
    if not wanted:
        return ""
    limits = read(vacancy)
    if any(where == WORLD for _, where, _, _ in limits):
        return ""
    stated = [(where, sentence, plain) for kind, where, sentence, plain in limits if kind != "right" and where]
    if any(where & wanted for where, _, _ in stated):
        return ""
    for where, sentence, plain in stated:
        if plain:
            return f'Limited to {_list(where)}: "{sentence[:150]}"'
    remote = vacancy.get("remote_countries")
    if remote:
        from ..location import expand

        countries, unknown, world = expand(remote, {})
        if world or unknown or countries & wanted:
            return ""
        return f"Remote only from {_list(countries)}, as the source records it."
    for kind, where, sentence, plain in limits:
        if kind == "right" and where and plain and not where & wanted:
            return f'Asks the right to work in {_list(where)}: "{sentence[:150]}"'
    line = str(vacancy.get("location") or "")
    named = places.named(line) or places.restriction(line)  # a line of regions only ("LATAM, Canada, USA")
    if is_country_code(vacancy.get("country")):
        named.add(code(vacancy["country"]))
    # a region on the location line ("Remote, Europe") may hold your country
    if not named or named & wanted or any(places.included(line, c) for c in wanted) or places._EVERYWHERE.search(line):
        return ""
    return (f'Listed in {_list(named)}{f" ({line[:60]})" if line else ""} and the posting does not say it may be done '
            "from the countries you search.")
