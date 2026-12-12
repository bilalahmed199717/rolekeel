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
ENTRIES, LINES, FIRST_LINES = 2, 2, 3  # two fit paragraphs; the first may say more
WORD_BUDGET = 330  # words after the greeting and before the closing: with the address block, one page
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
           "more_skills": "It also asks for {skills}.",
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
           "more_skills": "Außerdem nennt sie {skills}.",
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
           "more_skills": "Elle mentionne aussi {skills}.",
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
           "more_skills": "También menciona {skills}.",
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
           "more_skills": "Também menciona {skills}.",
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
           "more_skills": "Cita anche {skills}.",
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
           "more_skills": "Er worden ook {skills} genoemd.",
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


# ---------------------------------------------------------------------------------------------------- the contact
# A name is used in the salutation only when the posting itself names a contact person after a label. A first name never
# tells the gender, so without a title in the posting the salutation uses the full name.
_LABEL = (r"contact(?:\s+person)?|hiring\s+manager|recruiter|your\s+contact|ansprechpartner(?:in)?|ansprechperson|kontakt|"
          r"ihr\s+kontakt|personne\s+à\s+contacter|contact\s+(?:rh|recrutement)|persona\s+de\s+contacto|contacto|"
          r"pessoa\s+de\s+contacto|responsável|referente|persona\s+di\s+riferimento|contatto|contactpersoon")
_TITLE = (r"mr|ms|mrs|miss|dr|herr|frau|monsieur|madame|mme|m|sr|sra|señor|señora|signor|signora|sig|sig\.ra|"
          r"dhr|mevr|mevrouw|heer")
_NAME = r"[^\W\d_][^\W\d_'’-]+(?:[ \t]+(?:van|von|de|der|den|da|di|del|le|la|el|al)?[ \t]*[^\W\d_][^\W\d_'’-]+){1,2}"
_CONTACT = re.compile(rf"(?<!\w)(?:{_LABEL})[ \t]*[:\-–][ \t]*(?:({_TITLE})\.?[ \t]+)?({_NAME})", re.I)
_NOT_A_NAME = frozenset("""team teams hr human resources people careers career recruiting recruitment recruiter hiring
    department abteilung personalabteilung personal talent acquisition office service support info information
    gmbh ltd inc llc mbh the our your please apply via online portal""".split())
_GENDER_OF = {"mr": "m", "herr": "m", "monsieur": "m", "m": "m", "sr": "m", "señor": "m", "signor": "m", "sig": "m",
              "dhr": "m", "heer": "m", "ms": "f", "mrs": "f", "miss": "f", "frau": "f", "madame": "f", "mme": "f",
              "sra": "f", "señora": "f", "signora": "f", "sig.ra": "f", "mevr": "f", "mevrouw": "f", "dr": "dr"}
_SALUTATION = {
    "en": {"m": "Dear Mr {surname},", "f": "Dear Ms {surname},", "dr": "Dear Dr {surname},", "": "Dear {name},"},
    "de": {"m": "Sehr geehrter Herr {surname},", "f": "Sehr geehrte Frau {surname},", "dr": "Guten Tag Dr. {surname},",
           "": "Guten Tag {name},"},
    "fr": {"m": "Monsieur {surname},", "f": "Madame {surname},", "dr": "Bonjour Dr {surname},", "": "Bonjour {name},"},
    "es": {"m": "Estimado señor {surname}:", "f": "Estimada señora {surname}:", "dr": "Estimado/a Dr. {surname}:",
           "": "Estimado/a {name}:"},
    "pt": {"m": "Prezado Sr. {surname},", "f": "Prezada Sra. {surname},", "dr": "Prezado(a) Dr. {surname},",
           "": "Prezado(a) {name},"},
    "it": {"m": "Gentile Signor {surname},", "f": "Gentile Signora {surname},", "dr": "Gentile Dr. {surname},",
           "": "Gentile {name},"},
    "nl": {"m": "Geachte heer {surname},", "f": "Geachte mevrouw {surname},", "dr": "Geachte Dr. {surname},",
           "": "Geachte {name},"},
}


def named_contact(description):
    """-> (title as the posting wrote it, full name) of the contact person a posting names after an explicit label
    ("Contact: Anna Meyer", "Ansprechpartnerin: Frau Anna Meyer"), else ("", "")."""
    for found in _CONTACT.finditer(str(description or "")):
        title, name = found.group(1) or "", re.sub(r"\s+", " ", found.group(2)).strip()
        words = name.replace("-", " ").split()
        # every part of a name starts with a capital letter (or is a particle); "Contact: our recruiting team" is no name
        if (len(name) > 40 or any(w.casefold() in _NOT_A_NAME for w in words)
                or any(not (w[0].isupper() or w.casefold() in ("van", "von", "de", "der", "den", "da", "di", "del", "le", "la", "el", "al"))
                       for w in words)):
            continue
        return title.rstrip("."), name
    return "", ""


def salutation(language, title, name):
    """The greeting to a named contact. With a title the posting printed: "Dear Ms Meyer,"; without one, the whole name."""
    kind = _GENDER_OF.get(title.casefold().rstrip("."), "")
    return _SALUTATION[language][kind].format(surname=name.split()[-1], name=name)


# ------------------------------------------------------------------------------------------------ your motivation
# Paragraphs you wrote yourself about why you want a kind of job, saved once and offered as an editable suggestion in
# the marked place of a letter. Rolekeel never writes one for you, never edits one and never adds one to a letter without
# the mark: the mark stays until you delete it for this application.
MOTIVATION_FILE = "motivation.json"
_EMPLOYER_TYPES = {
    "startup": r"start-?up|scale-?up", "public sector": r"public sector|government|ministry|council|municipal|"
    r"öffentlicher dienst|behörde|gemeinde|stadt\b|département|ministère|ayuntamiento|ministerio|prefeitura|comune|gemeente",
    "hospital": r"hospital|clinic|klinik|krankenhaus|hôpital|clinique|hospital|ospedale|ziekenhuis|care home|pflege",
    "university": r"universit|hochschule|college|école|escuela|universidade|università|hogeschool|institute|institut",
    "school": r"\bschool|schule|gymnasium|grundschule|école|lycée|escuela|colegio|escola|scuola|liceo", "agency": r"agency|agentur|agence|agencia|agência|agenzia|bureau",
    "ngo": r"\bngo\b|non-?profit|charity|foundation|stiftung|verein|association|asociación|fundación|ong\b",
    "large company": r"\bgroup\b|corporation|\bag\b|\bplc\b|international|konzern|multinational",
    "small business": r"family|familienunternehmen|small business|mittelstand|pme|pequeña empresa|studio|\bshop\b|boutique"}


def _tags(text):
    return [t for t in dict.fromkeys(re.sub(r"\s+", " ", t).strip().casefold() for t in re.split(r"[,;\n]", str(text or ""))) if t]


def motivations(ws):
    """-> your saved paragraphs: [{"id", "name", "text", "language", "tags"}], in the order you saved them."""
    from . import storage
    path = ws.root / MOTIVATION_FILE
    if not path.is_file():
        return []
    try:
        data = storage.read_json(path)
    except (ValueError, OSError):
        return []
    rows = data.get("paragraphs") if isinstance(data, dict) else None
    return [{"id": str(r["id"]), "name": str(r.get("name") or ""), "text": str(r["text"]), "language": str(r.get("language") or ""),
             "tags": [str(t) for t in r.get("tags", [])]}
            for r in rows or [] if isinstance(r, dict) and r.get("id") and str(r.get("text", "")).strip()]


def save_motivation(ws, name, text, tags=(), language="", ident=""):
    """Save (or, with `ident`, replace) one paragraph exactly as you wrote it. -> the saved list."""
    from . import storage
    from .schema import WorkspaceError
    text = str(text or "").strip()
    if not text:
        raise WorkspaceError("Write the paragraph first: it is kept exactly as you write it.")
    if len(text) > 3000:
        raise WorkspaceError("A saved paragraph is at most 3000 characters: a letter has to fit on one page.")
    language = str(language or "").strip().lower()
    if language and language not in TEXT:
        raise WorkspaceError("The language of a paragraph is one of: " + ", ".join(TEXT) + ", or empty.")
    if isinstance(tags, str):
        tags = _tags(tags)
    rows = motivations(ws)
    name = str(name or "").strip()[:80] or f"Paragraph {len(rows) + 1}"
    if ident:
        if not any(r["id"] == str(ident) for r in rows):
            raise WorkspaceError("That paragraph is no longer saved.")
        rows = [{**r, "name": name, "text": text, "language": language, "tags": _tags(", ".join(tags))}
                if r["id"] == str(ident) else r for r in rows]
    else:
        used = {r["id"] for r in rows}
        number = 1
        while f"m{number}" in used:
            number += 1
        rows.append({"id": f"m{number}", "name": name, "text": text, "language": language, "tags": _tags(", ".join(tags))})
    storage.write_json(ws.root / MOTIVATION_FILE, {"paragraphs": rows})
    return rows


def remove_motivation(ws, ident):
    from . import storage
    rows = [r for r in motivations(ws) if r["id"] != str(ident)]
    storage.write_json(ws.root / MOTIVATION_FILE, {"paragraphs": rows})
    return rows


def motivation_route(ws, body):
    """The one route of the screen: action "list" (default), "save" or "remove" -> {"paragraphs": [...]}."""
    action = str(body.get("action") or "list")
    if action == "save":
        rows = save_motivation(ws, body.get("name"), body.get("text"), body.get("tags") or "", body.get("language") or "",
                               body.get("paragraph") or "")
    elif action == "remove":
        rows = remove_motivation(ws, body.get("paragraph"))
    else:
        rows = motivations(ws)
    return {"paragraphs": rows}


def suggest(paragraphs, *, language, country_names, profession_words, employer_text):
    """-> (the saved paragraph that fits this letter best or None, why). A paragraph in another language than the letter
    is never offered (it would be a stray line in the document). Tags say what a paragraph is for: a profession or
    job-title word, a country, a kind of employer. A paragraph without tags is general and fits weakly."""
    best, best_score, why = None, 0.0, ""
    text = " ".join(employer_text.split()).casefold()
    kinds = {k for k, pattern in _EMPLOYER_TYPES.items() if re.search(pattern, text, re.I)}
    from . import wording
    for row in paragraphs:
        said = row["language"] or wording.guess(row["text"])
        if said and said != language:
            continue
        score, hits = 0.0, []
        for tag in row["tags"]:
            if tag in country_names:
                score += 3; hits.append(tag)
            elif tag in profession_words:
                score += 3; hits.append(tag)
            elif tag in kinds or (tag in _EMPLOYER_TYPES and re.search(_EMPLOYER_TYPES[tag], text, re.I)):
                score += 2; hits.append(tag)
            elif len(tag) > 3 and re.search(rf"(?<!\w){re.escape(tag)}(?!\w)", text):
                score += 1; hits.append(tag)
        if not row["tags"]:
            score = 0.5
        if score > best_score:
            best, best_score = row, score
            why = ("matches " + ", ".join(hits)) if hits else "saved without tags, so it is offered as a general one"
    return best, why


# ------------------------------------------------------------------------------------------- plain, factual wording
# Phrases that inflate or fill ("passionate", "perfect fit"). They are looked for in lines you wrote and in a saved
# paragraph, and only reported: your own words are never changed.
CLICHES = {
    "en": r"passionate|perfect fit|team player|hard-?working|results-?driven|dynamic|go-getter|self-starter|think outside|"
          r"synerg|leverage|proven track record|highly motivated|thrilled|excited to|world-class|best-in-class",
    "de": r"leidenschaftlich|perfekt(?:e[rn]?)? (?:passt|passend)|teamplayer|hochmotiviert|dynamisch|ergebnisorientiert|"
          r"über den tellerrand|bestens geeignet|begeistert",
    "fr": r"passionné|candidat idéal|esprit d'équipe|dynamique|orienté résultats|hautement motivé|ravi de",
    "es": r"apasionad|candidato ideal|trabajo en equipo|dinámic|orientad[oa] a resultados|altamente motivad|encantad[oa] de",
    "pt": r"apaixonad|candidato ideal|trabalho em equipa|trabalho em equipe|dinâmic|orientad[oa] para resultados|altamente motivad",
    "it": r"appassionat|candidato ideale|gioco di squadra|dinamic|orientat[oa] ai risultati|altamente motivat",
    "nl": r"gepassioneerd|perfecte match|teamplayer|dynamisch|resultaatgericht|zeer gemotiveerd|enthousiast om"}


def inflated(text, language):
    """The cliché or inflating phrases a text contains."""
    return sorted({m.group(0).casefold() for m in re.finditer(CLICHES.get(language, CLICHES["en"]), str(text), re.I)})


def word_count(blocks):
    return sum(len(text.split()) for kind, text in blocks if kind in ("body", "bullet"))


def _as_posted(names, text):
    """A skill in the posting's own spelling ("PostgreSQL" as the posting writes it), else as the quoted lines spell it."""
    return _as_written(names, text)


def _order_skills(found, required):
    return sorted(found, key=lambda k: (k not in required, k.casefold()))


def suggestion_mark(language, name):
    """The marked place when a saved paragraph is offered: it still blocks approval until you delete the mark."""
    base = blank(language)[:-1]
    label = str(name or "").replace("]", ")").replace('"', "'")
    return (f'{base}. Suggested from your saved paragraph "{label}": edit the paragraph below for this employer, '
            "then delete this mark to confirm it for this application]")


def compose(language, *, title, company, place, reference, date_line, experience, education, extras, tongues,
            vocabulary, asked, overrides=None, contact=("", ""), motivation=None, education_first=False,
            required=frozenset(), posting_text=""):
    """-> (the letter's blocks after the sender, the posting's skills that the quoted lines name).

    Everything about the person arrives already worded for `language`: see cvgen.letter. The letter is an opening, up to
    two paragraphs of what fits the posting (each introduced by what the posting asks for, in its own words, only when
    a quoted line shows it), your studies (first, when work experience is short) and a closing. `motivation` is a saved
    paragraph of yours offered after the mark, or None."""
    words = {**TEXT[language], **(overrides or {})}
    shown, bridged = [], set()
    if language == "fr" and re.match(r"[AEIOUHÀÂÉÈÊÎÔÛ]", title):  # "au poste d'Adjointe", not "de Adjointe"
        words = {k: v.replace("de {title}", "d'{title}") for k, v in words.items()}
    subject = words["subject"].format(title=title) + (words["reference"].format(ref=reference) if reference else "")
    hello = salutation(language, *contact) if contact[1] else words["hello"]
    if contact[1] and words["bye"] == "Yours faithfully,":  # "Dear Ms Berg" is closed with "Yours sincerely"
        words["bye"] = "Yours sincerely,"
    blocks = [("dateline", date_line), ("recipient", company)]
    if place:
        blocks.append(("recipient", place))
    blocks += [("subject", subject), ("body", hello),
               # German: "bei" only before a name with a legal form; any other would need an article
               ("body", words["apply"].format(title=title, company=company,
                                              at=f" bei {company}" if _FIRM.search(company) else ""))]
    if motivation:
        blocks += [("body", suggestion_mark(language, motivation["name"])), ("body", motivation["text"])]
    else:
        blocks.append(("body", words["blank"]))

    def study_blocks(lines):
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
        return [("body", sentence), *(("bullet", line.strip().rstrip(".")) for line in lines)]

    if education and education_first:  # a student or career changer: studies, placements and projects lead
        blocks += study_blocks(education.get("lines", []))
    if experience:
        for number, entry in enumerate(experience):
            own = set(skills.mentioned(" . ".join(entry["lines"]), vocabulary)) & asked
            new = _order_skills(own - bridged, required)
            labels = [_as_posted(vocabulary[k], posting_text) or _as_written(vocabulary[k], " . ".join(entry["lines"])) or k
                      for k in new]
            if not bridged and not number:
                blocks.append(("body", words["lead_skills"].format(skills=listing(labels, language)) if labels else words["lead"]))
            elif labels:
                blocks.append(("body", words["more_skills"].format(skills=listing(labels, language))))
            bridged |= set(new)
            shown += new
            blocks += _experience(entry, language, words)
    paragraph = []
    if education and not education_first:
        paragraph += [text for kind, text in study_blocks([]) if kind == "body"]
    if extras:
        paragraph.append(words["also"].format(items=listing(extras, language)))
    if tongues:
        paragraph.append(words["languages"].format(items=listing(tongues, language)))
    if paragraph:
        blocks.append(("body", " ".join(paragraph)))
    blocks += [("body", words["close"]), ("closing", words["bye"])]
    return [(kind, _tidy(text) if kind in ("body", "subject") else text) for kind, text in blocks], shown
