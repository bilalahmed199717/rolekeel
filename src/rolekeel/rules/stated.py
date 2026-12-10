"""Requirements a posting states about the person: where they live, their right to work, test scores, degrees and
citizenship (English and German wording). Degrees and enrolment are typed requirements (`needs`, `compare`).

As everywhere: block only on plain wording that your profile demonstrably does not meet. Anything with a "not", an
"or", an "equivalent" or a "preferred" around it goes to a person. No law is encoded; place names are only names.
"""
import re

from .common import DOUBT, PREFERRED, sentences

COUNTRIES = {
    "argentina": "AR", "australia": "AU", "austria": "AT", "bangladesh": "BD", "belgium": "BE", "brazil": "BR",
    "bulgaria": "BG", "canada": "CA", "chile": "CL", "china": "CN", "colombia": "CO", "croatia": "HR", "cyprus": "CY",
    "czechia": "CZ", "czech republic": "CZ", "denmark": "DK", "egypt": "EG", "estonia": "EE", "finland": "FI",
    "france": "FR", "germany": "DE", "deutschland": "DE", "ghana": "GH", "greece": "GR", "hong kong": "HK",
    "hungary": "HU", "iceland": "IS", "india": "IN", "indonesia": "ID", "ireland": "IE", "israel": "IL", "italy": "IT",
    "japan": "JP", "jordan": "JO", "kenya": "KE", "latvia": "LV", "lithuania": "LT", "luxembourg": "LU",
    "malaysia": "MY", "malta": "MT", "mexico": "MX", "morocco": "MA", "netherlands": "NL", "the netherlands": "NL",
    "new zealand": "NZ", "nigeria": "NG", "norway": "NO", "pakistan": "PK", "peru": "PE", "philippines": "PH",
    "poland": "PL", "portugal": "PT", "qatar": "QA", "romania": "RO", "saudi arabia": "SA", "serbia": "RS",
    "singapore": "SG", "slovakia": "SK", "slovenia": "SI", "south africa": "ZA", "south korea": "KR", "spain": "ES",
    "sri lanka": "LK", "sweden": "SE", "switzerland": "CH", "taiwan": "TW", "thailand": "TH", "tunisia": "TN",
    "turkey": "TR", "ukraine": "UA", "united arab emirates": "AE", "uae": "AE", "united kingdom": "GB", "uk": "GB",
    "u.k": "GB", "great britain": "GB", "united states": "US", "usa": "US", "u.s": "US", "us": "US", "vietnam": "VN",
}
NATIONALITIES = {
    "american": "US", "us": "US", "u.s": "US", "british": "GB", "uk": "GB", "canadian": "CA", "australian": "AU",
    "german": "DE", "french": "FR", "dutch": "NL", "swiss": "CH", "indian": "IN", "swedish": "SE", "italian": "IT",
    "spanish": "ES", "polish": "PL", "irish": "IE",
}
_PLACE = "(" + "|".join(sorted((re.escape(n) for n in COUNTRIES), key=len, reverse=True)) + r")(?!\w)"
_THE = r"(?:the\s+)?"
_RESIDE = re.compile(
    rf"\b(?:must|need to|needs to|have to|has to|should|required to)\s+(?:currently\s+)?(?:be\s+)?(?:physically\s+)?"
    rf"(?:based|located|living|resident|residing|live|reside)\s+(?:in|within)\s+{_THE}{_PLACE}|"
    rf"\b(?:only\s+(?:open|available)\s+to|open\s+only\s+to)\s+(?:candidates|applicants|people|residents)\s+"
    rf"(?:based\s+|living\s+|residing\s+|located\s+)?(?:in|within|of)\s+{_THE}{_PLACE}|"
    rf"\b(?:candidates|applicants)\s+must\s+be\s+(?:{_THE}{_PLACE})[- ]based|"
    rf"\b{_PLACE}[- ]based\s+(?:candidates|applicants)\s+only", re.I)
_TIMEZONE = re.compile(r"\btime[- ]?zones?\b|\b(?:CET|CEST|GMT|UTC|EST|PST|IST|CST|EMEA|APAC)\b[^.;]{0,40}\b(?:hours|overlap)\b|"
                       r"\b(?:US|European|UK)\s+(?:business|working|office)\s+hours\b", re.I)
_RIGHT = re.compile(
    rf"\b(?:must|need to|needs to|have to|has to|required to|requires?)\b[^.;]{{0,40}}?\b(?:right|authori[sz](?:ed|ation)|"
    rf"permission|eligib(?:le|ility)|permit)\s+(?:to\s+)?(?:live\s+and\s+)?work\s+"
    rf"(?:(?:full[- ]time|part[- ]time|permanently|legally)\s+)?in\s+{_THE}{_PLACE}|"
    rf"\b(?:right|authori[sz]ation|permission)\s+to\s+work\s+in\s+{_THE}{_PLACE}\s+(?:is\s+)?(?:required|essential|mandatory)",
    re.I)
_CITIZEN = re.compile(
    r"\b(?:must|only|required to)\b[^.;]{0,30}?\b(?:be\s+)?(?:a\s+|an\s+)?(" + "|".join(map(re.escape, NATIONALITIES)) +
    r")\s+(?:citizens?|nationals?)\b", re.I)

_ACROSS = re.compile(r"\bacross\b[^.;]{0,40}\btime[- ]?zones?\b", re.I)
_EUROPEAN_ZONE = re.compile(r"\b(?:CET|CEST|European?)\b")
_FAR_ZONE = re.compile(r"\b(?:US|PST|EST|CST|PT|ET|APAC|IST|American|Pacific|Eastern)\b")
_HIRING_LIST = re.compile(r"\b(?:able to|can(?: only)?|only)\s+(?:currently\s+)?hire\w*\s+(?:\w+\s+){0,2}?in the following\b",
                          re.I)

_TESTS = {"ielts": r"IELTS", "toefl": r"TOEFL", "toeic": r"TOEIC", "duolingo": r"Duolingo"}
_SCORE = re.compile(r"\b(" + "|".join(_TESTS.values()) + r")\b[^;\d]{0,40}?(?<![\d.,])(\d{1,3}(?:[.,]\d)?)(?![\d])", re.I)
_RANGE = {"ielts": (1, 9), "toefl": (30, 120), "toeic": (100, 990), "duolingo": (55, 160)}

_LEVELS = {"bachelor": 1, "master": 2, "phd": 3}
_DEGREE_WORDS = {
    "phd": r"ph\.?\s?d|dphil|doctorate|doctoral degree|abgeschlossene promotion",
    # "master" alone is also a Scrum Master or master data, so a degree word has to follow
    "master": r"master['’]?s|master\s+(?:degree|of|in)|m\.?sc|m\.s\.|m\.?eng|m\.?tech|mba|diplom",
    "bachelor": r"bachelor['’]?s?|b\.?sc|b\.s\.|b\.a\.|b\.?eng|b\.?tech|bca|bba|bs|ba|be(?=\s+in\b)|licen[cs]iatura",
}


def highest_degree(profile):
    """The highest finished degree your qualifications name, 0 if none names one. "student", "ongoing" do not count."""
    best = 0
    for text in profile.get("qualifications", []):
        if re.search(r"\bstudent\b|\bongoing\b|\bin progress\b|\benrolled\b|\bexpected\b|\bcandidate\b", text, re.I):
            continue
        for level, words in _DEGREE_WORDS.items():
            if re.search(rf"(?<!\w)(?:{words})(?!\w)", text, re.I):
                best = max(best, _LEVELS[level])
    return best


_DOTTED = ((r"\bPh\.\s?D\b\.?", "PhD"), (r"\bM\.\s?Sc\b\.?", "MSc"), (r"\bB\.\s?Sc\b\.?", "BSc"),
           (r"\bB\.\s?Eng\b\.?", "BEng"), (r"\bM\.\s?Eng\b\.?", "MEng"), (r"\bB\.\s?Tech\b\.?", "BTech"),
           (r"\bM\.\s?Tech\b\.?", "MTech"), (r"\bB\.S\.", "BSc"), (r"\bM\.S\.", "MSc"), (r"\bB\.A\.", "BA"),
           (r"\bU\.S\.(?:A\.)?", "US"), (r"\bU\.K\.", "UK"))


def _undot(text):
    """'U.S.' or 'B.Sc.' would otherwise split the sentence it stands in."""
    for pattern, plain in _DOTTED:
        text = re.sub(pattern, plain, text, flags=re.I)
    return text


_MORE_PLACES = re.compile(rf"\s*(?:,\s*(?:and\s+|or\s+)?|and\s+|or\s+|&\s*|/\s*){_THE}{_PLACE}", re.I)


def _places(sentence, match):
    """The country matched, and every further one listed after it."""
    found = {COUNTRIES[next(g for g in match.groups() if g).lower()]}
    position = match.end()
    while more := _MORE_PLACES.match(sentence, position):
        found.add(COUNTRIES[more.group(1).lower()])
        position = more.end()
    return found


def _named_countries(text):
    """Every country named in a text; the short forms ("US", "UK") only in capitals."""
    found = set()
    for name, code in COUNTRIES.items():
        short = len(name) <= 3
        if re.search(rf"(?<!\w){re.escape(name.upper() if short else name)}(?!\w)", text, 0 if short else re.I):
            found.add(code)
    return found


def _plain(sentence):
    return not (DOUBT.search(sentence) or PREFERRED.search(sentence))


def reasons(vacancy, profile):
    """-> [(severity, text)] from the posting's own wording."""
    text = f"{vacancy.get('title', '')}. {vacancy.get('description', '')}"
    home = profile.get("location", {})
    residence = str(home.get("country", "")).upper().replace("UK", "GB")
    relocate = str(home.get("relocate", "")).lower()
    authorised = {str(c).upper().replace("UK", "GB") for c in profile.get("work_authorisation", [])}
    sponsored = {str(c).upper().replace("UK", "GB") for c in profile.get("needs_sponsorship", [])}
    citizen = {str(c).upper().replace("UK", "GB") for c in profile.get("citizenships", [])}
    scores = {str(k).lower(): v for k, v in profile.get("test_scores", {}).items()}
    from .. import places  # it reads COUNTRIES from this module

    found = []
    for sentence in sentences(_undot(text)):
        short = sentence[:150]

        match = _RESIDE.search(sentence)
        if match:
            places = _places(sentence, match)
            if residence not in places:
                named = ", ".join(sorted(places))
                if residence and relocate == "no" and _plain(sentence):
                    found.append(("block", f'Applicants must live in {named}; you live in {residence}: "{short}"'))
                else:
                    found.append(("review", f'Applicants are expected to live in {named}: "{short}"'))
        elif _TIMEZONE.search(sentence):
            # helping people "across" several zones describes the work; a European zone suits a European residence
            fits = (_ACROSS.search(sentence)
                    or (places.included(sentence, residence)
                        or _EUROPEAN_ZONE.search(sentence) and places.included("Europe", residence))
                    and not _FAR_ZONE.search(sentence))
            found.append(("note" if fits else "review", f'Working hours or time zone are specified: "{short}"'))

        if _HIRING_LIST.search(sentence) and residence:
            rest = text[max(text.find(sentence), 0):]
            listed = _named_countries(rest)
            if listed and residence not in listed:
                # a region in the list may well hold your country, so then it stays a question
                clear = relocate == "no" and not places.names_region(rest)
                found.append(("block" if clear else "review",
                              f'The employer hires only in listed countries, without yours: "{short}"'))

        match = _RIGHT.search(sentence)
        if match and not _places(sentence, match) & authorised:
            code = COUNTRIES[next(g for g in match.groups() if g).lower()]
            offered = vacancy.get("sponsorship") == "offered" or re.search(r"\bsponsor", text, re.I) and not re.search(r"\b(?:no|not|cannot|unable)\b[^.;]{0,40}sponsor",
                                                                            text, re.I)
            if code in sponsored and _plain(sentence) and not offered:
                found.append(("block", f'The right to work in {code} is required and you would need sponsorship: "{short}"'))
            else:
                found.append(("review", f'The right to work in {code} is asked: "{short}"'))


        match = _CITIZEN.search(sentence)
        if match:
            code = NATIONALITIES[match.group(1).lower()]
            if code in citizen:
                found.append(("note", f"The {code} citizenship asked for is in your profile."))
            elif citizen and _plain(sentence) and not re.match(r"\s*(?:/|,|or\b|and/or\b)", sentence[match.end():]):
                found.append(("block", f'{code} citizenship is required: "{short}"'))
            else:
                found.append(("review", f'{code} citizenship may be required: "{short}"'))

        match = _SCORE.search(sentence)
        if match:
            low, high = _RANGE[match.group(1).lower()]
            if not low <= float(match.group(2).replace(",", ".")) <= high:
                match = None  # a date, a count: not a score
        if match:
            name, needed = match.group(1).lower(), float(match.group(2).replace(",", "."))
            mine = scores.get(name)
            label = f"{match.group(1).upper()} {needed:g}"
            if PREFERRED.search(sentence):
                found.append(("note", f"{label} is mentioned as helpful."))
            elif mine is None:
                found.append(("review", f'A test result is asked ({label}) and your profile lists none: "{short}"'))
            elif float(mine) >= needed:
                found.append(("note", f"{label} is covered by your {mine:g}."))
            elif DOUBT.search(sentence):
                found.append(("review", f'{label} is mentioned; your score is {mine:g}: "{short}"'))
            else:
                found.append(("block", f'{label} is required and your score is {mine:g}: "{short}"'))
    seen, unique = set(), []
    for item in found:
        if item not in seen:
            seen.add(item)
            unique.append(item)
    unique.sort(key=lambda item: ("block", "review", "note").index(item[0]))
    return unique[:8]
