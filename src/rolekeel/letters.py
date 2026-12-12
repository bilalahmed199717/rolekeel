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
NAMES = {"en": "English", "de": "German", "fr": "French", "es": "Spanish", "pt": "Portuguese", "it": "Italian",
         "nl": "Dutch"}


def blank(language):
    """The marked place for why this job, in the letter's language. The check refuses approval while it is there."""
    return BLANK if language == "en" else f"[Your own words (in {NAMES[language]}): why this position and this employer]"


def gap(language):
    return "[Your own words: what you did there]" if language == "en" else \
        f"[Your own words (in {NAMES[language]}): what you did there]"

MARKER = re.compile(r"\[Your own words[^\]]*\]")
ENTRIES, LINES, FIRST_LINES = 3, 2, 3  # the first job may say more
_STUDY = re.compile(r"\b([bm]\.\s?(sc|a|eng)|bsc|msc|bachelor|master|diplom|studium)", re.I)
_MONTHS = {"en": ("January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
                  "November", "December"),
           "de": ("Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August", "September", "Oktober",
                  "November", "Dezember"),
           "fr": ("janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre",
                  "novembre", "décembre"),
           "es": ("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre",
                  "noviembre", "diciembre"),
           "pt": ("janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro",
                  "novembro", "dezembro"),
           "it": ("gennaio", "febbraio", "marzo", "aprile", "maggio", "giugno", "luglio", "agosto", "settembre", "ottobre",
                  "novembre", "dicembre"),
           "nl": ("januari", "februari", "maart", "april", "mei", "juni", "juli", "augustus", "september", "oktober",
                  "november", "december")}
# a company's name ends with its legal form; only then can "bei" go in front of it without an article
_FIRM = re.compile(r"\b(GmbH|AG|KG|SE|mbH|Ltd|Inc|LLC|PLC)\b\.?(?:\s*\([^)]*\))?\s*$")

TEXT = {
    "en": {"subject": "Application for {title}", "reference": " (reference {ref})", "hello": "Dear Hiring Team,",
           "apply": "I am applying for the position of {title} at {company}.", "blank": BLANK,
           "gap": "[Your own words: what you did there]",
           "lead_skills": "Your posting mentions {skills}. Here is the part of my background that shows this.",
           "lead": "Here is the part of my background that is closest to the role.",
           "now": "{since}, I have worked as {role}{at}. In this role, ", "cur": "I currently work as {role}{at}. In this role, ",
           "then": "{when}, I worked as {role}{at}. In this role, ",
           "now_list": "{since}, I have worked as {role}{at}. In this role:",
           "cur_list": "I currently work as {role}{at}. In this role:",
           "then_list": "{when}, I worked as {role}{at}. My duties included:",
           "now_bare": "{since}, I have worked as {role}{at}.", "cur_bare": "I currently work as {role}{at}.",
           "then_bare": "{when}, I worked as {role}{at}.", "project": "In the project \"{name}\"{period}, ",
           "project_list": "Project \"{name}\"{period}:", "studying": "My current studies: {name} ({since_l}).",
           "studied": "My education: {name}{period}.", "also": "Additional qualifications: {items}.",
           "languages": "My languages are {items}.", "and": " and ",
           "close": "I would be glad to tell you more in an interview.", "bye": "Kind regards,",
           "enclosure": "Enclosure: CV"},
    "de": {"subject": "Bewerbung als {title}", "reference": ", Kennziffer {ref}", "hello": "Guten Tag,",
           "apply": "ich bewerbe mich{at} um die ausgeschriebene Stelle „{title}“.", "blank": BLANK_DE,
           "gap": "[Your own words (in German): what you did there]",
           "lead_skills": "Ihre Ausschreibung nennt {skills}. Dazu aus meinem Werdegang:",
           "lead": "Aus meinem Werdegang, soweit er für die Stelle wichtig ist:",
           "now_list": "{since} bin ich als {role}{at} tätig{tail}. Aus dieser Tätigkeit:",
           "cur_list": "Derzeit bin ich als {role}{at} tätig{tail}. Aus dieser Tätigkeit:",
           "then_list": "{when} war ich als {role}{at} tätig{tail}. Zu meinen Aufgaben gehörten unter anderem:",
           "now_bare": "{since} bin ich als {role}{at} tätig{tail}.", "cur_bare": "Derzeit bin ich als {role}{at} tätig{tail}.",
           "then_bare": "{when} war ich als {role}{at} tätig{tail}.",
           "project_list": "Projekt „{name}“{period}:", "studying": "Meine laufende Ausbildung: {name} ({since_l}).",
           "studied": "Meine Ausbildung: {name}{period}.", "also": "Zusätzliche Qualifikationen: {items}.",
           "languages": "Meine Sprachkenntnisse: {items}.", "and": " und ",
           "close": "Über die Einladung zu einem Gespräch freue ich mich.", "bye": "Mit freundlichen Grüßen",
           "enclosure": "Anlage: Lebenslauf", "employer": ", Arbeitgeber: {x}"},
}

TEXT.update({
    "fr": {"subject": "Candidature au poste de {title}", "reference": ", réf. {ref}", "hello": "Madame, Monsieur,",
           "apply": "Je candidate au poste de {title} chez {company}.", "lead_skills": "Votre annonce mentionne {skills}. "
           "Voici la partie de mon parcours qui s'y rapporte :", "lead": "Voici la partie de mon parcours la plus proche du poste :",
           "now_list": "{since}, je travaille comme {role}{at}. Dans ce poste :",
           "cur_list": "Actuellement, je travaille comme {role}{at}. Dans ce poste :",
           "then_list": "{when}, j'ai travaillé comme {role}{at}. Mes missions comprenaient :",
           "now_bare": "{since}, je travaille comme {role}{at}.", "cur_bare": "Actuellement, je travaille comme {role}{at}.",
           "then_bare": "{when}, j'ai travaillé comme {role}{at}.",
           "project_list": "Projet « {name} »{period} :", "studying": "Ma formation en cours : {name} ({since_l}).",
           "studied": "Ma formation : {name}{period}.", "also": "Qualifications complémentaires : {items}.",
           "languages": "Mes langues : {items}.", "and": " et ", "close": "Je me tiens à votre disposition pour un entretien.",
           "bye": "Je vous prie d'agréer, Madame, Monsieur, l'expression de mes salutations distinguées.",
           "enclosure": "Pièce jointe : CV", "at": " chez {x}"},
    "es": {"subject": "Candidatura al puesto de {title}", "reference": " (ref. {ref})", "hello": "Estimados señores:",
           "apply": "Me dirijo a ustedes para presentar mi candidatura al puesto de {title} en {company}.",
           "lead_skills": "Su oferta menciona {skills}. Esta es la parte de mi trayectoria que lo demuestra:",
           "lead": "Esta es la parte de mi trayectoria más cercana al puesto:",
           "now_list": "{since}, trabajo como {role}{at}. En este puesto:",
           "cur_list": "Actualmente trabajo como {role}{at}. En este puesto:",
           "then_list": "{when}, trabajé como {role}{at}. Mis funciones incluyeron:",
           "now_bare": "{since}, trabajo como {role}{at}.", "cur_bare": "Actualmente trabajo como {role}{at}.",
           "then_bare": "{when}, trabajé como {role}{at}.",
           "project_list": "Proyecto «{name}»{period}:", "studying": "Mi formación actual: {name} ({since_l}).",
           "studied": "Mi formación: {name}{period}.", "also": "Otras cualificaciones: {items}.",
           "languages": "Mis idiomas: {items}.", "and": " y ", "close": "Quedo a su disposición para ampliar esta información en una entrevista.",
           "bye": "Atentamente,", "enclosure": "Adjunto: CV", "at": " en {x}"},
    "pt": {"subject": "Candidatura à vaga de {title}", "reference": " (ref. {ref})", "hello": "Prezados senhores,",
           "apply": "Venho candidatar-me à vaga de {title} em {company}.",
           "lead_skills": "O anúncio menciona {skills}. Segue a parte do meu percurso que o demonstra:",
           "lead": "Segue a parte do meu percurso mais próxima da vaga:",
           "now_list": "{since}, trabalho como {role}{at}. Neste cargo:",
           "cur_list": "Atualmente, trabalho como {role}{at}. Neste cargo:",
           "then_list": "{when}, trabalhei como {role}{at}. As minhas funções incluíram:",
           "now_bare": "{since}, trabalho como {role}{at}.", "cur_bare": "Atualmente, trabalho como {role}{at}.",
           "then_bare": "{when}, trabalhei como {role}{at}.",
           "project_list": "Projeto «{name}»{period}:", "studying": "Formação em curso: {name} ({since_l}).",
           "studied": "Formação: {name}{period}.", "also": "Outras qualificações: {items}.",
           "languages": "Idiomas: {items}.", "and": " e ", "close": "Fico à disposição para uma entrevista.",
           "bye": "Atenciosamente,", "enclosure": "Anexo: CV", "at": " em {x}"},
    "it": {"subject": "Candidatura per la posizione di {title}", "reference": " (rif. {ref})", "hello": "Gentili signori,",
           "apply": "Mi candido per la posizione di {title} presso {company}.",
           "lead_skills": "Il vostro annuncio cita {skills}. Ecco la parte del mio percorso che lo dimostra:",
           "lead": "Ecco la parte del mio percorso più vicina alla posizione:",
           "now_list": "{since} lavoro come {role}{at}. In questo ruolo:",
           "cur_list": "Attualmente lavoro come {role}{at}. In questo ruolo:",
           "then_list": "{when} ho lavorato come {role}{at}. Le mie attività comprendevano:",
           "now_bare": "{since} lavoro come {role}{at}.", "cur_bare": "Attualmente lavoro come {role}{at}.",
           "then_bare": "{when} ho lavorato come {role}{at}.",
           "project_list": "Progetto «{name}»{period}:", "studying": "Formazione in corso: {name} ({since_l}).",
           "studied": "Formazione: {name}{period}.", "also": "Ulteriori qualifiche: {items}.",
           "languages": "Lingue: {items}.", "and": " e ", "close": "Resto a disposizione per un colloquio.",
           "bye": "Cordiali saluti,", "enclosure": "Allegato: CV", "at": " presso {x}"},
    "nl": {"subject": "Sollicitatie voor de functie {title}", "reference": " (kenmerk {ref})", "hello": "Geachte heer/mevrouw,",
           "apply": "Hierbij solliciteer ik naar de functie {title} bij {company}.",
           "lead_skills": "In uw vacature worden {skills} genoemd. Dit is het deel van mijn achtergrond dat dat laat zien:",
           "lead": "Dit is het deel van mijn achtergrond dat het dichtst bij de functie ligt:",
           "now_list": "{since} werk ik als {role}{at}. In deze functie:",
           "cur_list": "Op dit moment werk ik als {role}{at}. In deze functie:",
           "then_list": "{when} werkte ik als {role}{at}. Mijn taken omvatten:",
           "now_bare": "{since} werk ik als {role}{at}.", "cur_bare": "Op dit moment werk ik als {role}{at}.",
           "then_bare": "{when} werkte ik als {role}{at}.",
           "project_list": "Project \"{name}\"{period}:", "studying": "Mijn huidige opleiding: {name} ({since_l}).",
           "studied": "Mijn opleiding: {name}{period}.", "also": "Aanvullende kwalificaties: {items}.",
           "languages": "Mijn talen: {items}.", "and": " en ", "close": "Ik kom graag langs voor een gesprek.",
           "bye": "Met vriendelijke groet,", "enclosure": "Bijlage: CV", "at": " bij {x}"},
})
# Where a language is written in more than one place, the fixed phrases differ: Brazilian Portuguese puts the pronoun
# before the verb ("Venho me candidatar", not "Venho candidatar-me") and says trajetória and idiomas; Latin American
# Spanish says postulación and calificaciones; Canadian French says entrevue. The tag is chosen by the region (see
# conventions.letter_variant). These phrases are customary usage, not read from a named source: they are marked
# "customary, check" in the region's notes. The base text above is the European form of each language.
VARIANTS = {
    "pt-BR": {"apply": "Venho me candidatar à vaga de {title} em {company}.",
              "lead_skills": "O anúncio menciona {skills}. Segue a parte da minha trajetória profissional que mostra isso:",
              "lead": "Segue a parte da minha trajetória mais próxima da vaga:",
              "languages": "Idiomas: {items}.", "enclosure": "Anexo: currículo"},
    "pt-PT": {"apply": "Venho candidatar-me à vaga de {title} em {company}.", "languages": "Línguas: {items}.",
              "enclosure": "Anexo: CV"},
    "es-419": {"subject": "Postulación al puesto de {title}",
               "apply": "Me dirijo a ustedes para postularme al puesto de {title} en {company}.",
               "also": "Otras calificaciones: {items}."},
    "es-ES": {"subject": "Candidatura al puesto de {title}", "also": "Otras cualificaciones: {items}."},
    "fr-CA": {"apply": "Je pose ma candidature au poste de {title} chez {company}.",
              "close": "Je demeure disponible pour une entrevue.", "languages": "Langues : {items}."},
    "en-resume": {"enclosure": "Enclosure: Resume"},
}


def variant_words(tag):
    """The fixed phrases that differ for a region's variant tag (see conventions.letter_variant); {} for the base text."""
    return dict(VARIANTS.get(tag, {}))


for _code, _words in TEXT.items():
    _words.setdefault("blank", blank(_code))
    _words.setdefault("gap", gap(_code))


_ALSO_ADJECTIVES = frozenset("""assembled automated calculated configured cut delivered developed documented handled
    improved increased installed managed planned processed produced scheduled served set supervised tested
    trained""".split())
_OBJECT = frozenset("a an the our their its all new up over more".split())


def _tidy(text):
    """One full stop where a sentence's own full stop meets one that ends a name ("Acme Inc." + "." is "Acme Inc.")."""
    return re.sub(r"(?<!\.)\.\.(?!\.)", ".", text)


def listing(items, language):
    items = list(items)
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + TEXT[language]["and"] + items[-1]


def written_date(day, language, style=""):
    """"11 December 2026", "December 11, 2026" (style "mdy"), "11. Dezember 2026", "11 de diciembre de 2026" ("es")."""
    month = _MONTHS[language][day.month - 1]
    if style == "mdy" and language == "en":
        return f"{month} {day.day}, {day.year}"
    if language == "de":
        return f"{day.day}. {month} {day.year}"
    if language in ("es", "pt"):
        return f"{day.day} de {month} de {day.year}"
    if language == "fr" and day.day == 1:
        return f"1er {month} {day.year}"
    return f"{day.day} {month} {day.year}"


_ISO = re.compile(r"(\d{4})-(0[1-9]|1[0-2])(?:-\d\d)?")
_UNTIL_NOW = {"en": "to present", "de": "bis heute", "fr": "à ce jour", "es": "hasta la actualidad",
              "pt": "até a atualidade", "it": "a oggi", "nl": "tot heden"}
_TO = {"en": "to", "de": "bis", "fr": "à", "es": "a", "pt": "a", "it": "a", "nl": "tot"}
_FROM = {"en": "From", "de": "Von", "fr": "De", "es": "De", "pt": "De", "it": "Da", "nl": "Van"}
_SINCE = {"en": "since", "de": "seit", "fr": "depuis", "es": "desde", "pt": "desde", "it": "da", "nl": "sinds"}
_EARLIER = {"en": "Earlier", "de": "Zuvor", "fr": "Auparavant", "es": "Anteriormente", "pt": "Anteriormente",
            "it": "In precedenza", "nl": "Eerder"}
_PRESENT_WORDS = ("present", "current", "ongoing", "today", "heute", "laufend", "à ce jour", "actuellement", "en cours",
                  "actualidad", "actualmente", "atualidade", "atualmente", "em curso", "oggi", "in corso", "heden", "nu")


def month_year(value, language, document=False):
    """"2021-03" as "March 2021", "märz 2021" ... in the language's own month names ("marzo de 2021" in Spanish and
    Portuguese prose, "marzo 2021" in a CV); a year, or a date as you wrote it, stays as it is. Never "03/2021"."""
    text = str(value or "").strip()
    found = _ISO.fullmatch(text)
    if not found:
        return text
    month = _MONTHS[language][int(found.group(2)) - 1]
    joiner = " de " if language in ("es", "pt") and not document else " "
    return f"{month}{joiner}{found.group(1)}"


def _ended(end):
    return str(end or "").strip().casefold() in _PRESENT_WORDS


def range_text(start, end, language):
    """"March 2021 to June 2022", "März 2021 bis heute", "mars 2021 à ce jour"; "" without a start."""
    first, last = month_year(start, language), str(end or "").strip()
    if not first:  # only an end (a year of completion): just that
        return "" if _ended(last) else month_year(last, language)
    if _ended(last) or not last:
        return f"{first} {_UNTIL_NOW[language]}"
    return f"{first} {_TO[language]} {month_year(last, language)}"


def since(start, language, capital=True):
    """"Since March 2021", "Seit März 2021", "Depuis mars 2021", "Dal 2021" ("Da marzo 2021" with a month)."""
    word = _SINCE[language]
    if language == "it" and re.fullmatch(r"\d{4}", str(start)):
        word = "dal"
    return f"{word.capitalize() if capital else word} {start}"


def when(start, end, language):
    """The start of a sentence about a past job: "From March 2019 to June 2022", "Von März 2019 bis Juni 2022"; "Earlier"
    when no start was recorded."""
    span = range_text(start, end, language) if str(start or "").strip() else ""
    if not span:
        return _EARLIER[language]
    word = _FROM[language]
    if language == "fr" and span[:1].casefold() in "aeiouhàâéèêîôû":
        word = "D'"
        return f"{word}{span}"
    return f"{word} {span}"


_PARTICIPLE = {"ran": "run", "wrote": "written", "rewrote": "rewritten"}


def first_person(line, language, ongoing):
    """The line as a sentence about yourself, or "" when that cannot be done without rewording it. A line about a job
    that is still going on gets the present perfect in English ("I have managed ..."), because it is still true."""
    text = line.strip().rstrip(".")
    if re.match(r"(I|Ich|Je|J'|Eu|Io|Ik)(?:\s|(?<=')\w)", text):
        return text + "."
    if language != "en":
        return ""
    words = text.split()
    verb = words[0].casefold() if words and words[0][1:].islower() else ""
    # "Automated test suite" describes a thing: such a first word is a verb only with an article or a number after it
    object_follows = len(words) > 1 and (words[1].casefold() in _OBJECT or words[1][:1].isdigit())
    if verb in wording.PAST_VERBS and (verb not in _ALSO_ADJECTIVES or object_follows):
        rest = " ".join(words[1:])
        if ongoing:
            return f"I have {_PARTICIPLE.get(verb, verb)}{' ' + rest if rest else ''}."
        return f"I {verb}{' ' + rest if rest else ''}."
    if text.casefold().startswith("responsible for "):
        return f"I {'am' if ongoing else 'was'} r{text[1:]}."
    return ""


def same_line(line):
    """The key that makes two lines the same line: case, spacing and a final full stop do not tell them apart."""
    return re.sub(r"\W+", " ", str(line).casefold()).strip()


def unique(lines, seen=None):
    """The lines without a repeat (and without any line already in `seen`, which is added to)."""
    seen = set() if seen is None else seen
    out = []
    for line in lines:
        key = same_line(line)
        if key and key not in seen:
            seen.add(key)
            out.append(line)
    return out


def _as_written(names, text):
    """A skill as your quoted lines spell it, in lower case where they do ("wound care", not "Wound care")."""
    found = [m for name in names for m in re.findall(rf"(?<!\w){re.escape(name)}(?!\w)", text, re.I)]
    return next((m for m in found if m[0].islower()), found[0] if found else "")


def _at(organisation, language):
    """-> (the employer inside the sentence, the employer after it). The name is used as it was recorded."""
    if not organisation:
        return "", ""
    if language == "en":
        return f" at {organisation}", ""
    if language == "de":  # "bei" goes before a name with a legal form; any other would need an article
        return (f" bei {organisation}", "") if _FIRM.search(organisation) else ("", TEXT["de"]["employer"].format(x=organisation))
    return TEXT[language]["at"].format(x=organisation), ""


def _experience(entry, language, words):
    """-> blocks for one job or project."""
    lines, start, period = entry["lines"], entry["start"], entry["period"]
    ongoing = entry["ongoing"]
    sentences = [first_person(line, language, ongoing) for line in lines]
    if entry["project"]:
        period = f" ({period})" if period else ""
        lead, listed, bare = "project", "project_list", "project_list"
    elif ongoing:
        lead, listed, bare = ("now", "now_list", "now_bare") if start else ("cur", "cur_list", "cur_bare")
    else:
        lead, listed, bare = "then", "then_list", "then_bare"
    at, tail = _at(entry["organisation"], language)
    slots = {"role": entry["name"], "name": entry["name"], "at": at, "tail": tail, "start": start, "period": period,
             "since": since(start, language) if start else "", "since_l": since(start, language, False) if start else "",
             "when": when(entry.get("from", ""), entry.get("to", ""), language)}

    def written(key):
        return words[key].format(**slots).replace(" ()", "")

    if lines and all(sentences) and lead in words:
        also = [re.sub(r"^I (have |am |was )?(?!also )", lambda m: f"I {m.group(1) or ''}also ", s) for s in sentences[1:]]
        return [("body", written(lead) + " ".join([sentences[0], *also]))]
    if lines and all(sentences):  # lines already written as sentences
        return [("body", " ".join([written(bare), *sentences]))]
    if lines:
        return [("body", written(listed)), *(("bullet", line.strip().rstrip(".")) for line in lines)]
    if entry["gap"]:
        return [("body", written(bare)), ("body", words["gap"])]
    return [("body", written(bare))]


def compose(language, *, title, company, place, reference, date_line, experience, education, extras, tongues,
            vocabulary, asked, overrides=None):
    """-> (the letter's blocks after the sender, the posting's skills that the quoted lines name).

    Everything about the person arrives already worded for `language`: see cvgen.letter."""
    words = {**TEXT[language], **(overrides or {})}
    quoted = " . ".join(line for entry in experience for line in entry["lines"])
    shown = sorted(set(skills.mentioned(quoted, vocabulary)) & asked, key=str.casefold)
    labels = [_as_written(vocabulary[k], quoted) or k for k in shown]
    if language == "fr" and re.match(r"[AEIOUHÀÂÉÈÊÎÔÛ]", title):  # "au poste d'Adjointe", not "de Adjointe"
        words = {k: v.replace("de {title}", "d'{title}") for k, v in words.items()}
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
        started = education["start"]
        sentence = words[key].format(name=name, start=started, since_l=since(started, language, False) if started else "",
                                     period=f", {education['period']}" if education["period"] else "")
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
    return [(kind, _tidy(text) if kind in ("body", "subject") else text) for kind, text in blocks], shown
