"""Read requirements from a posting written in a language that has a pack. One engine, any language: every word or
pattern comes from the pack (`pack.py`), nothing here knows French or Polish.

The engine produces the same typed requirements as `rules/needs.py` ({"type", "mandatory", "quote", ...}) so that they are
compared with a profile by the same code. What it cannot read it leaves out; it never guesses.
"""
import functools
import re

from .. import document, guard, qualifications, regulators
from . import pack as packs

_YEARS_LIMIT = 20
_DRIVING_CLASS = re.compile(r"(?<![\w+])(C1E|C\+E|CE|C1|D1E|D\+E|D1|D|C)(?![\w+])")
_ROUTINE = ("criminal record check", "measles protection", "vaccination record", "food hygiene instruction",
            "first aid certificate")
_CONNECT = re.compile(r"[;,()–]|\s-\s")


def _clauses(sentence):
    """-> [(start, end)] of the pieces a sentence falls into at commas, semicolons and brackets."""
    spans, start = [], 0
    for cut in _CONNECT.finditer(sentence):
        spans.append((start, cut.start()))
        start = cut.end()
    spans.append((start, len(sentence)))
    return spans


def wished(pack, sentence, start, end):
    """Whether the words at start:end are only wished for: a wish word in their clause, or one that closes the clause
    after them ("Anglais B2, apprécié")."""
    wish = pack.rx("wished")
    spans = _clauses(sentence)
    for index, (a, b) in enumerate(spans):
        if a <= start < b or a < end <= b:
            if wish.search(sentence[a:b]):
                return True
            following = sentence[spans[index + 1][0]:spans[index + 1][1]].strip() if index + 1 < len(spans) else ""
            return bool(following) and len(following.split()) <= 4 and bool(wish.match(following))
    return False


def _number(pack, text):
    text = text.strip().lower()
    if text.isdigit():
        return int(text)
    return pack.data["years"].get("numbers", {}).get(text)


def _years_pattern(pack):
    years = pack.data["years"]
    numbers = "|".join(sorted(map(re.escape, years.get("numbers", {})), key=len, reverse=True))
    word = f"|{numbers}" if numbers else ""
    unit = f"(?:{years['unit']})"
    return re.compile(rf"(?P<n>\d{{1,2}}{word})\s*(?:\+|(?:-|–|{years.get('to', 'to')})\s*(?P<n2>\d{{1,2}}{word}))?\s*{unit}\b",
                      re.I | re.U)


@functools.lru_cache(maxsize=None)
def _compiled(code):
    pack = PACKS[code]
    years = pack.data["years"]
    return {"years": _years_pattern(pack), "experience": re.compile(rf"(?:{years['experience']})", re.I | re.U)}


PACKS = {}  # filled by the package: code -> Pack


def _areas(pack, sentence):
    """-> (areas, any_of) named after the word for experience, cleaned by the guard; ([], True) when none is plain."""
    data = pack.data["area"]
    experience = pack.data["years"]["experience"]
    pattern = re.compile(rf"(?:{experience})\b(?:\s+(?:{data.get('filler', 'zzzzzz')}))*\s+(?:{data['intro']})\s+"
                         rf"(?P<area>[^.;:()!?]{{3,140}})", re.I | re.U)
    found = pattern.search(sentence)
    if not found:
        return [], True
    area = found.group("area")
    wish = pack.rx("wished").search(area)
    area = area[:wish.start()] if wish else area
    parts = [p for p in re.split(rf"[,/]|\b(?:{pack.data['or_words']})\b", area, flags=re.I | re.U)]
    cleaned = [guard.clean_area(part, pack.data["guard"]) for part in parts]
    cleaned = [c for c in cleaned if c]
    any_of = len(cleaned) == 1 or bool(re.search(rf"\b(?:{pack.data['or_words']})\b|/", area, re.I | re.U))
    return cleaned, any_of


def _place(pack, sentence):
    if not pack.has("lives"):
        return None
    found = re.search(rf"(?:{pack.data['lives']})\s+(?P<place>[A-ZÀ-Þ][\w.’'-]+(?:\s+[A-ZÀ-Þ][\w.’'-]+){{0,2}})", sentence, re.U)
    return found.group("place") if found else None


def _vehicle(pack, sentence, match):
    window = sentence[max(match.start() - 6, 0):match.end() + 30]
    found = _DRIVING_CLASS.search(window)
    return {"class": re.sub(r"\W", "", found.group(1)).upper()} if found else {}


def read_sentence(pack, sentence, section, headed, title="", student_role=False):
    """-> [(type, mandatory, data)] for one sentence in the pack's language."""
    if section in (document.BENEFITS, document.ABOUT) or pack.rx("about_us").search(sentence):
        return []
    required, candidate = pack.rx("required"), pack.rx("candidate")
    wished_section = section == document.PREFERRED_SECTION
    asked = section in (document.REQUIREMENTS, document.CONDITIONS) or (
        section != document.TASKS and bool(required.search(sentence) or candidate.search(sentence) or not headed)) or (
        section == document.TASKS and bool(required.search(sentence)))
    if not asked and not wished_section and not pack.rx("wished").search(sentence):
        return []
    out = []

    def add(kind, data, span=(0, 0), plain=None):
        optional = wished_section or wished(pack, sentence, *span) if span != (0, 0) else \
            wished_section or bool(pack.rx("wished").search(sentence))
        out.append((kind, asked and not optional, data))

    # ---- years of experience
    compiled = _compiled(pack.code)
    years_match = compiled["years"].search(sentence)
    if years_match and compiled["experience"].search(sentence):
        low = _number(pack, years_match.group("n"))
        if low and low <= _YEARS_LIMIT and not (pack.has("age") and pack.rx("age").search(sentence)):
            areas, any_of = _areas(pack, sentence)
            data = {"years": low, "plain": bool(section in (document.REQUIREMENTS, document.CONDITIONS)
                                                or (pack.has("minimum") and pack.rx("minimum").search(sentence)) or required.search(sentence))}
            if areas:
                data.update(areas=areas, any_of=any_of)
            add("experience_years", data, years_match.span())
    elif pack.has("several") and pack.rx("several").search(sentence) and not pack.rx("wished").search(sentence):
        add("experience_years", {"years": None, "plain": False}, (0, 0))
    elif compiled["experience"].search(sentence) and not (pack.has("no_experience") and pack.rx("no_experience").search(sentence)):
        areas, any_of = _areas(pack, sentence)
        if areas:
            found = compiled["experience"].search(sentence)
            add("experience_area", {"areas": areas, "similar": bool(pack.rx("similar").search(sentence)), "any_of": any_of},
                found.span())

    # ---- enrolment and degrees
    enrolled = pack.rx("enrolment").search(sentence)
    completed = pack.has("completed") and pack.rx("completed").search(sentence)
    if enrolled:
        other_way = pack.has("anyone") and pack.rx("anyone").search(sentence)
        data = {"or_graduate": bool(pack.has("or_graduate") and pack.rx("or_graduate").search(sentence))}
        if other_way:
            data["optional"] = True
        add("enrolment", data, enrolled.span())
    levels = qualifications.levels_named(sentence)
    study_word = pack.has("study_words") and pack.rx("study_words").search(sentence)
    first = None
    if levels and not (enrolled and not completed):
        first = qualifications.first_match(sentence)
        similar = bool(pack.rx("similar").search(sentence))
        data = {"level": levels[-1], "levels": levels, "similar": similar,
                "plain": levels[0] == "doctorate" and bool(required.search(sentence)) and not similar,
                "or_studying": bool(enrolled)}
        add("degree_level", data, first.span() if first else (0, 0))
    if (levels or study_word) and not (enrolled and not completed and not levels):
        anchor = first.start() if first else study_word.start() if study_word else 0
        window = sentence[anchor:anchor + 120]
        stop = compiled["experience"].search(window)
        window = window[:stop.start()] if stop else window
        named = fields_in(window, pack)
        if named and not (pack.has("any_field") and pack.rx("any_field").search(sentence)):
            branches = _branches(window)
            add("study_field", {"fields": sorted(named), "branches": sorted(branches),
                                "similar": bool(pack.rx("similar").search(sentence)),
                                "other_route": bool(pack.has("other_route") and pack.rx("other_route").search(sentence))},
                (anchor, anchor + len(window)))

    # ---- hours and shifts
    hours = pack.rx("hours", "pattern").search(sentence) if pack.has("hours", "pattern") else None
    if hours:
        low = int(hours.group("low"))
        high = int(hours.group("high") or low)
        if pack.has("hours", "atmost") and pack.rx("hours", "atmost").search(sentence[max(hours.start() - 25, 0):hours.start()]):
            low = 0
        if low <= high <= 80:
            add("hours", {"low": low, "high": high, "internship": bool(pack.has("internship") and pack.rx("internship").search(title))},
                hours.span())
    shift = pack.rx("shifts").search(sentence)
    if shift and not (pack.has("not_a_duty") and pack.rx("not_a_duty").search(sentence)):
        add("hours", {"duty": True, "part": "duty", "routine": True}, shift.span())

    # ---- licences, registration, checks
    # the pack's word for it, or any country's name for a driving licence (rules/regulators.py)
    driving = pack.rx("driving").search(sentence) or regulators.DRIVING.search(sentence)
    if driving and not (pack.has("not_asked") and pack.rx("not_asked").search(sentence[max(driving.start() - 25, 0):driving.start()])):
        add("licence", {"name": "driving licence", **_vehicle(pack, sentence, driving)}, driving.span())
    if pack.has("forklift"):
        forklift = pack.rx("forklift").search(sentence)
        if forklift:
            add("licence", {"name": "forklift licence"}, forklift.span())
    # named regulators, exams, attestations and credentials are the same in every language (rules/regulators.py)
    named = regulators.read(sentence, pack)
    for kind, data, span in named:
        if data.get("name") != "driving licence":
            add(kind, data, span)
    if not any(d.get("name") == "professional registration" for _, d, _ in named):
        for pattern, field in pack.data["registers"]:
            found = pack.rx_text(pattern).search(sentence)
            if found:
                add("licence", {"name": "professional registration", "field": field, "body": found.group().strip()},
                    found.span())
                break
    checks = [(name, pack.rx_text(regex).search(sentence)) for name, regex in pack.data["checks"].items()]
    for position, (name, found) in enumerate(c for c in checks if c[1]):
        add("certification", {"name": name, "check": name, "field": "", "routine": name in _ROUTINE,
                              **({"part": name} if position else {})}, found.span())

    # ---- where the person must live
    place = _place(pack, sentence)
    if place:
        add("residence", {"place": place}, (0, 0))
    return out


def fields_in(text, pack):
    """The study field families a text names, by the pack's words."""
    return {family for family, pattern in _field_patterns(pack) if pattern.search(text)}


def _field_patterns(pack):
    found = pack.__dict__.get("_field_patterns")
    if found is None:
        found = pack.__dict__["_field_patterns"] = tuple(
            (family, re.compile(pattern, re.I | re.U)) for family, pattern in pack.data["fields"].items())
    return found


def _branches(text):
    from .. import needs
    return {name for name, pattern in needs.BRANCHES.items() if pattern.search(text)}


def read(pack, title, description, sentences=None):
    """-> [(type, quote, mandatory, data)] for a whole posting in this pack's language.

    `sentences` limits the reading to those sentences of the posting (a mixed posting is read sentence by sentence)."""
    parsed = document.parse(description)
    headed = any(s.section in (document.REQUIREMENTS, document.PREFERRED_SECTION) for s in parsed)
    found = []
    for sentence in parsed:
        if sentences is not None and sentence.text not in sentences:
            continue
        for kind, mandatory, data in read_sentence(pack, sentence.text, sentence.section, headed, title):
            found.append((kind, sentence.text, mandatory, data))
    return found
