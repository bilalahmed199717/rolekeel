"""The cover letter: your confirmed facts that the posting asks about, in plain English or German letter form.

Nothing is written about you that a fact does not state. A skill is mentioned only when one of the lines quoted in the
letter names it. Your lines are quoted as you wrote them; an English line that starts with a past tense gets "I" in
front, and nothing else is changed. What only you can say (why this job, and anything your facts lack in the letter's
language) is left as a marked place, and the document check refuses approval while one is there.
"""
import re

from . import skills, wording

BLANK = "[Your own words: why this position and this employer]"
BLANK_DE = "[Your own words (in German): why this position and this employer]"
MARKER = re.compile(r"\[Your own words[^\]]*\]")
ENTRIES, LINES, FIRST_LINES = 3, 2, 3  # the first job may say more
_STUDY = re.compile(r"\b([bm]\.\s?(sc|a|eng)|bsc|msc|bachelor|master|diplom|studium)", re.I)
_MONTHS = {"en": ("January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
                  "November", "December"),
           "de": ("Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August", "September", "Oktober",
                  "November", "Dezember")}
# a company's name ends with its legal form; only then can "bei" go in front of it without an article
_FIRM = re.compile(r"\b(GmbH|AG|KG|SE|mbH|Ltd|Inc|LLC|PLC)\b\.?(?:\s*\([^)]*\))?\s*$")

TEXT = {
    "en": {"subject": "Application for {title}", "reference": " (reference {ref})", "hello": "Dear Hiring Team,",
           "apply": "I am applying for the position of {title} at {company}.", "blank": BLANK,
           "gap": "[Your own words: what you did there]",
           "lead_skills": "Your posting mentions {skills}. Here is the part of my background that shows this.",
           "lead": "Here is the part of my background that is closest to the role.",
           "now": "In my current role as {role}{at} (since {start}), ", "then": "As {role}{at} ({period}), ",
           "now_list": "My current role, since {start}, is {role}{at}. It includes:",
           "then_list": "My work as {role}{at} ({period}) included:",
           "now_bare": "Since {start}, I have been working as {role}{at}.",
           "then_bare": "I worked as {role}{at} ({period}).", "project": "In the project \"{name}\"{period}, ",
           "project_list": "Project \"{name}\"{period}:", "studying": "My current studies: {name} (since {start}).",
           "studied": "My education: {name}{period}.", "also": "Additional qualifications: {items}.",
           "languages": "My languages are {items}.", "and": " and ",
           "close": "I would be glad to tell you more in an interview.", "bye": "Kind regards,",
           "enclosure": "Enclosure: CV"},
    "de": {"subject": "Bewerbung als {title}", "reference": ", Kennziffer {ref}", "hello": "Guten Tag,",
           "apply": "ich bewerbe mich{at} um die ausgeschriebene Stelle „{title}“.", "blank": BLANK_DE,
           "gap": "[Your own words (in German): what you did there]",
           "lead_skills": "Ihre Ausschreibung nennt {skills}. Dazu aus meinem Werdegang:",
           "lead": "Aus meinem Werdegang, soweit er für die Stelle wichtig ist:",
           "now_list": "Seit {start} arbeite ich als {role}{at}. Dazu gehören unter anderem:",
           "then_list": "Zu meinen Aufgaben als {role}{at} ({period}) gehörten unter anderem:",
           "now_bare": "Seit {start} arbeite ich als {role}{at}.",
           "then_bare": "Zuvor war ich als {role}{at} tätig ({period}).",
           "project_list": "Projekt „{name}“{period}:", "studying": "Meine laufende Ausbildung: {name} (seit {start}).",
           "studied": "Meine Ausbildung: {name}{period}.", "also": "Zusätzliche Qualifikationen: {items}.",
           "languages": "Meine Sprachkenntnisse: {items}.", "and": " und ",
           "close": "Über die Einladung zu einem Gespräch freue ich mich.", "bye": "Mit freundlichen Grüßen",
           "enclosure": "Anlage: Lebenslauf"},
}


_ALSO_ADJECTIVES = frozenset("""assembled automated calculated configured cut delivered developed documented handled
    improved increased installed managed planned processed produced scheduled served set supervised tested
    trained""".split())
_OBJECT = frozenset("a an the our their its all new up over more".split())


def listing(items, language):
    items = list(items)
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + TEXT[language]["and"] + items[-1]


def written_date(day, language):
    dot = "." if language == "de" else ""
    return f"{day.day}{dot} {_MONTHS[language][day.month - 1]} {day.year}"


def first_person(line, language, ongoing):
    """The line as a sentence about yourself, or "" when that cannot be done without rewording it."""
    text = line.strip().rstrip(".")
    if re.match(r"(I|Ich)\s", text):
        return text + "."
    if language != "en":
        return ""
    words = text.split()
    verb = words[0].casefold() if words and words[0][1:].islower() else ""
    # "Automated test suite" describes a thing: such a first word is a verb only with an article or a number after it
    object_follows = len(words) > 1 and (words[1].casefold() in _OBJECT or words[1][:1].isdigit())
    if verb in wording.PAST_VERBS and (verb not in _ALSO_ADJECTIVES or object_follows):
        return f"I {' '.join([words[0].lower(), *words[1:]])}."
    if text.casefold().startswith("responsible for "):
        return f"I {'am' if ongoing else 'was'} r{text[1:]}."
    return ""


def _as_written(names, text):
    """A skill as your quoted lines spell it, in lower case where they do ("wound care", not "Wound care")."""
    found = [m for name in names for m in re.findall(rf"(?<!\w){re.escape(name)}(?!\w)", text, re.I)]
    return next((m for m in found if m[0].islower()), found[0] if found else "")


def _at(organisation, language):
    if not organisation:
        return ""
    if language == "en":
        return f" at {organisation}"
    return f" bei {organisation}" if _FIRM.search(organisation) else f" ({organisation})"


def _experience(entry, language, words):
    """-> blocks for one job or project."""
    lines, start, period = entry["lines"], entry["start"], entry["period"]
    sentences = [first_person(line, language, entry["ongoing"]) for line in lines]
    now = bool(entry["ongoing"] and start)
    if entry["project"]:
        period = f" ({period})" if period else ""
        lead, listed, bare = "project", "project_list", "project_list"
    else:
        lead, listed, bare = ("now", "now_list", "now_bare") if now else ("then", "then_list", "then_bare")
    slots = {"role": entry["name"], "name": entry["name"], "at": _at(entry["organisation"], language),
             "start": start, "period": period}

    if language == "de" and lead == "then" and slots["at"].startswith(" (") and period:  # one bracket, not two
        slots["period"], slots["at"] = f"{entry['organisation']}, {period}", ""

    def written(key):
        return words[key].format(**slots).replace(" ()", "")

    if lines and all(sentences) and lead in words:
        also = [re.sub(r"^I (?!also )", "I also ", s) for s in sentences[1:]]
        return [("body", written(lead) + " ".join([sentences[0], *also]))]
    if lines and all(sentences):  # German lines already written as sentences
        return [("body", " ".join([written(bare), *sentences]))]
    if lines:
        return [("body", written(listed)), *(("bullet", line.strip().rstrip(".")) for line in lines)]
    if entry["gap"]:
        return [("body", written(bare)), ("body", words["gap"])]
    return [("body", written(bare))]


def compose(language, *, title, company, place, reference, date_line, experience, education, extras, tongues,
            vocabulary, asked):
    """-> (the letter's blocks after the sender, the posting's skills that the quoted lines name).

    Everything about the person arrives already worded for `language`: see cvgen.letter."""
    words = TEXT[language]
    quoted = " . ".join(line for entry in experience for line in entry["lines"])
    shown = sorted(set(skills.mentioned(quoted, vocabulary)) & asked, key=str.casefold)
    labels = [_as_written(vocabulary[k], quoted) or k for k in shown]
    subject = words["subject"].format(title=title) + (words["reference"].format(ref=reference) if reference else "")
    blocks = [("dateline", date_line), ("recipient", company)]
    if place:
        blocks.append(("recipient", place))
    blocks += [("subject", subject), ("body", words["hello"]),
               # German: "bei" only before a name with a legal form; any other would need an article
               ("body", words["apply"].format(title=title, company=company,
                                              at=f" bei {company}" if _FIRM.search(company) else "")), ("body", words["blank"])]
    if experience:
        blocks.append(("body", words["lead_skills"].format(skills=listing(labels, language))
                       if labels else words["lead"]))
        for entry in experience:
            blocks += _experience(entry, language, words)
    paragraph = []
    if education:
        key = "studying" if education["ongoing"] and education["start"] else "studied"
        name = ", ".join(x for x in (education["name"], education["organisation"]) if x)
        sentence = words[key].format(name=name, start=education["start"],
                                     period=f" ({education['period']})" if education["period"] else "")
        if language == "de" and _STUDY.search(education["name"]):
            sentence = sentence.replace("Meine laufende Ausbildung", "Mein laufendes Studium")
            sentence = sentence.replace("Meine Ausbildung", "Mein Studium")
        if language == "de" and education["name"].startswith(("Ausbildung", "Studium")):  # not twice
            sentence = re.sub(r"^(Meine?|Mein) (laufende[s]? )?(Ausbildung|Studium): ",
                              "Laufend: " if key == "studying" else "Abgeschlossen: ", sentence)
        paragraph.append(sentence)
    if extras:
        paragraph.append(words["also"].format(items=listing(extras, language)))
    if tongues:
        paragraph.append(words["languages"].format(items=listing(tongues, language)))
    if paragraph:
        blocks.append(("body", " ".join(paragraph)))
    blocks += [("body", words["close"]), ("closing", words["bye"])]
    return blocks, shown
