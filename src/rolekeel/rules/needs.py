"""What a posting asks of the applicant, as typed requirements. Nothing here looks at a profile.

Each requirement is {"type", "mandatory", "quote", ...}: the quote is a sentence of the posting (or its title). Types:
enrolment, degree_level, study_field, experience_years, experience_area, skill, licence, certification, residence,
hours. Languages, work authorisation and citizenship are read by their own modules.
"""
import functools
import re

from .. import occupations
from . import document, duties, experience, guard, lang, regulators
from .common import NEGATED, clause, wished
from .conditions import vocabulary

# ------------------------------------------------------------------------------------------ is it asked, or only wished
# what makes a sentence outside a requirements heading a demand
_CUE = re.compile(
    r"\bmust\b|\brequired\b|\brequires?\b|\brequirement\b|\bessential\b|\bmandatory\b|\byou (?:have|bring|hold|are|will need|"
    r"should have|possess|need)\b|\byou(?:'|’)(?:re|ve)\b|\bwe (?:expect|require)\b|\blooking for\b[^.]{0,60}\b(?:with|who)\b|"
    r"\bdu (?:hast|bringst|verfügst|studierst|bist|besitzt|lebst|wohnst)\b|\bsie (?:haben|bringen|verfügen|studieren|sind|"
    r"besitzen)\b|^(?:location\s*:\s*)?(?:currently )?based in\b(?![^.]*\bwe\b)|voraussetzung|vorausgesetzt|erforderlich|zwingend|\bnotwendig\b|\bmitbring|\bcandidates?\b|\bapplicants?\b", re.I)
# what is plainly a demand in a posting that has no headings at all
_BARE = re.compile(r"\bat least\b|\bminimum\b|\bmindestens\b|\bexperience\b|erfahrung|\bdegree\b|\bstudium\b|abgeschlossen", re.I)
# "..., ideally in retail": what follows is a wish, what stands before is still asked
_TAIL = re.compile(r"[,;(]\s*(?:and\s+|und\s+)?(?:ideally|preferably|idealerweise|vorzugsweise|bevorzugt|bestenfalls|"
                   r"optimalerweise)\b", re.I)
_OFFER_LINE = re.compile(r"(?:benefits|wir bieten|we offer|unser angebot)\s*:", re.I)  # a heading and its line in one


def candidates(description):
    """-> [(sentence, part of it to read, mandatory)] for the sentences that can hold a requirement."""
    found = []
    parsed = document.parse(description)
    headed = any(s.section in (document.REQUIREMENTS, document.PREFERRED_SECTION) for s in parsed)
    for sentence in parsed:
        if (sentence.section in (document.BENEFITS, document.ABOUT) or experience.not_about_you(sentence.text)
                or _OFFER_LINE.match(sentence.text)):
            continue
        text = sentence.text
        asked = sentence.section in (document.REQUIREMENTS, document.CONDITIONS) or (
            sentence.section != document.TASKS and bool(_CUE.search(text) or not headed and _BARE.search(text)
                                                        and not experience.EMPLOYER_HISTORY.search(text))) or (
            sentence.section == document.TASKS and bool(re.search(r"\bmust\b|\brequired\b|voraussetzung", text, re.I)))
        optional = sentence.section == document.PREFERRED_SECTION
        tail = _TAIL.search(text)
        head = text[:tail.start()] if tail else text
        if tail and not wished(head):
            found.append((text, head, asked and not optional))
            found.append((text, text[tail.end():], False))
        elif optional or wished(text):
            found.append((text, text, False))
        elif asked:
            found.append((text, text, True))
    return found


# ------------------------------------------------------------------------------------------------------------ studies
FAMILIES = {name: re.compile(rf"(?<![a-zäöü])(?:{words})", re.I) for name, words in {
    "computing": r"informatik|informatics|computer science|computer engineering|software engineering|data science|"
                 r"information (?:systems|technology)|wirtschaftsinformatik|computing|softwaretechnik|\bit\b(?=-studium)",
    "business": r"business|bwl\b|betriebswirt\w*|wirtschaftswissenschaft\w*|wirtschaftsingenieur\w*|wirtschaftsinformatik|"
                r"economics|vwl\b|management|finance|finanz\w*|accounting|controlling|kaufmännisch\w*|sportmanagement|"
                r"commerce|volkswirt\w*|wirtschaft\w*|human resources|personal(?:wesen|management)|taxation|steuer(?:fach|lehre|wesen)|"
                r"rechnungswesen|hospitality|touris\w*",
    "engineering": r"engineering(?<!software engineering)|ingenieur\w*|maschinenbau|mechanic\w*|mechanik\w*|elektro\w*|"
                   r"mechatronik\w*|\w*technik\b(?<!informationstechnik)(?<!softwaretechnik)|bauingenieur\w*|technische[rn]?\b|"
                   r"heizung\w*|sanitär\w*|anlagenmechani\w*|\bshk\b",
    "mathematics and science": r"mathemati\w*|physics|physik|statistics|statistik|chemistry|chemie|biology|biologie|"
                               r"naturwissenschaft\w*|biochem\w*|biotechn\w*|biologisch\w*|life science\w*|stem\b|mint\b|quantitative|science(?<!computer science)(?<!data science)(?<!social science)",
    "psychology": r"psycholog\w*",
    "marketing and communication": r"marketing|communications?\b|kommunikation\w*|journalism\w*|publizistik|medien\w*|"
                                   r"media(?: studies| management)?\b|public relations",
    "law": r"law\b|llb|ll\.b|jura\b|rechtswissenschaft\w*|legal studies|wirtschaftsrecht",
    "social sciences": r"social science\w*|sozialwissenschaft\w*|sociology|soziologie|political science|politikwissenschaft\w*|"
                       r"pedagogy|pädagogik|erziehungswissenschaft\w*|soziale arbeit|lehramt|"
                       r"(?:primary|secondary|elementary|early childhood|special(?: needs)?|physical|inclusive|adult) education|"
                       r"education (?:degree|studies|major)|(?:bachelor|master)s? (?:of|in) (?:\w+ )?(?:education|teaching)|\bb\.?s?ed\b",
    "languages and humanities": r"english\b(?=[ -](?:literature|studies|philology))|literature|linguistics|germanistik|anglistik|"
                                r"history|philosophy|geisteswissenschaft\w*|humanities",
    "design": r"design|architecture|architektur|fashion|mode\b",
    "health": r"medicine|medizin\w*|nursing|pflege\w*|pharma\w*|health\w*|gesundheits\w*",
}.items()}
# within engineering the branch matters: a mechanic is not a civil engineer
BRANCHES = {name: re.compile(words, re.I) for name, words in {
    "civil": r"\bcivil\b|bauingenieur|\bbauwesen",
    "electrical": r"electri\w*|elektr\w*|electronics",
    "mechanical": r"mechanic\w*|mechani\w*|maschinenbau|mechatronik",
    "building services": r"gebäudetechnik|energietechnik|versorgungstechnik|building services|heizung|sanitär|lüftung|"
                         r"klimatechnik|kältetechnik|\bshk\b",
}.items()}


def families(text):
    found = {name for name, pattern in FAMILIES.items() if pattern.search(text)} | lang.families(text)
    if re.search(r"business informatics|wirtschaftsinformatik", text, re.I):
        found |= {"business", "computing"}
    return found


_ENROLMENT = re.compile(
    r"\bin the process of\s+(?:earning|completing|obtaining|pursuing|getting|working (?:on|towards?))\b|"
    r"\b(?:working|studying)\s+(?:toward|towards)\s+(?:a|an|your)\s+(?:[\w’'/-]+\s+){0,3}(?:bachelor|master|degree|ph\.?d)|"
    r"\bcurrently\s+(?:enrolled|studying|pursuing)\b|\byou(?:'|’)re\s+(?:currently\s+)?(?:studying|pursuing|an?\s+(?:\w+\s+)?student\b)|"
    r"\byou\s+are\s+(?:currently\s+)?(?:enrolled|studying|pursuing|an?\s+(?:\w+\s+)?student\b)|"
    r"\benrolled\s+(?:as\s+an?\s+(?:\w+\s+)?student|(?:in|at)\s+(?:an?\s+|the\s+|your\s+)?(?:[\w’'-]+\s+){0,3}"
    r"(?:bachelor|master|degree|university|college|stud\w+|programme|program\b|course|school))|"
    r"\bpursuing\s+(?:a|an|your)\s+(?:[\w’'/-]+\s+){0,3}(?:bachelor|master|degree|ph\.?d)|"
    r"\b(?:final|penultimate|last)\s+year\s+of\s+(?:your\s+)?(?:\w+\s+)?(?:stud|degree|university|bachelor|master)|"
    r"\bcurrent\s+students?\b|\bdu\s+studierst\b|\bdu\s+absolvierst\s+(?:\w+\s+){0,2}\w*studium|\bsie\s+studieren\b|\bimmatrikuliert|"
    r"\b(?:du\s+bist|sie\s+sind)\s+(?:\w+\s+){0,3}(?:student(?:in|:in)?\b|eingeschrieben)|\beingeschrieben\w*\s+(?:student|in\b|an\b)|"
    r"\b(?:laufende|fortgeschrittene)[nsm]?\s+(?:\w+[- ]){0,2}studium|\bim\s+(?:laufenden\s+)?(?:\w+)?studium\b|\bstudierende[rn]?\b|"
    r"\beingeschriebene[rn]?\s+student|\b(?:am ende|kurz vor (?:dem )?(?:ab)?schluss)\s+(?:des|deines|ihres|eines)\s+(?:[\w-]+[- ]\s*(?:oder|und)\s+)?"
    r"(?:\w+)?studiums\b|\b(?:near|towards) the end of (?:your|a)\s+(?:\w+\s+){0,2}(?:degree|studies)\b", re.I)
_OR_GRADUATE = re.compile(
    r"\b(?:or|oder)\s+(?:(?:a|ein\w*|have|has|bereits)\s+){0,2}(?:recent(?:ly)?\s+)?(?:\w+\s+)?"
    r"(?:graduate[ds]?\b|absolvent\w*|completed\b|abgeschlossen\w*)|recently graduated|"
    r"\b(?:completed|graduated|abgeschlossen\w*)\b[^.;]{0,30}\b(?:or|oder)\b[^.;]{0,25}\b(?:enrolled|current\w*|ongoing|laufend\w*)|"
    # "Bachelor or Master (or currently studying)": the degree is one way, studying the other
    r"\b(?:bachelor|master|degree|abschluss)\b[^.;]{0,30}(?:\(|,\s*)?\b(?:or|oder)\s+(?:a\s+|ein\s+)?(?:laufend\w*|ongoing|currently|enrolled)",
    re.I)
# "studying X - or looking for an orientation placement": being enrolled is only one of the ways in
_NOT_ONLY_STUDENTS = re.compile(
    r"\b(?:or|oder)\b[^.;]{0,40}?\b(?:orientierung\w*|quereinsteig\w*|du suchst|du hast bereits|you(?:'re| are) looking|"
    r"gap year|career (?:changer|starter)\w*|self[- ]taught)", re.I)
# "whether you are a student or ...", "du studierst, hast abgeschlossen oder bringst eine Ausbildung mit"
_ANYONE = re.compile(r"\bwhether you(?:'|’| a)?re\b|\bdu studierst\b[^.;]{0,60}\boder\b[^.;]{0,30}"
                     r"\b(?:ausbildung|berufserfahrung)\b", re.I)
# "we are looking for someone to do this alongside their studies"
_ALONGSIDE = re.compile(r"\b(?:looking for|seeking)\b.{0,200}\balongside (?:their|your) studies\b", re.I)
STUDENT_TITLE = re.compile(r"werkstudent|working[- ]student|studentische|\bstudent(?:ische)?\s+(?:assistant|job|hilfskraft)|"
                           r"\bpflichtpraktikum", re.I)

_LEVELS = (
    ("doctorate", r"\bph\.?\s?d\b|\bdphil\b|\bdoctorate\b|\bdoctoral degree\b|abgeschlossene promotion"),
    ("master", r"\bmaster(?:'|’)?s\b|\bmaster(?:'|’)?s?\s+(?:degree|of|in)\b|\bm\.?sc\b|\bm\.?eng\b|\bm\.?tech\b|\bmba\b|"
               r"\bm\.\s?(?:sc|s|a|eng|tech)\b|\bdiplom\b|masterabschluss|master[- ]?studium|\bmaster\b(?=\s+(?:or|oder)\b)|(?:bachelor|studium)[^.;]{0,15}\bmaster\b"),
    ("bachelor", r"\bbachelor|\bb\.\s?(?:sc|s|a|eng|tech)\b|\bb\.?sc\b|\bb\.?eng\b|\bb\.?tech\b|\b(?:BA|BS)\b(?=\s+(?:in|degree|is)\b)|\bdegree\b(?!\s+of\s+(?!science|arts|engineering))|"
                 r"\b(?:fach)?hochschul\w*abschluss|\bhochschulstudium|\buniversitätsabschluss|\bstudienabschluss|"
                 r"\bstudium\b|\bstudiengang\w*|\buniversity education|\blaw degree"),
    ("vocational", r"\bausbildung\b|\bberufsausbildung|\bberufsabschluss|\bvocational\b|\bapprenticeship\b|"
                   r"\bmeister\b(?!\w)|\bstaatlich\w* geprüft\w* techniker|\btechnikerabschluss"),
)
LEVELS = {name: re.compile(words, re.I) for name, words in _LEVELS}
_HIGHER_DEGREE = re.compile(r"\b(?:master(?:'|’)?s?|doctoral|ph\.?\s?d)\s+degree\b", re.I)
_PLAIN_BA = re.compile(r"\b(?:B\.A\.|B\.S\.|(?:BA|BS|BBA|BCA)\b)(?=[^.;]{0,40}\b(?:required|mandatory|essential|in\b|degree))")
_STUDY_WORD = re.compile(r"degree|\bstudies\b|\bstudy\b|studier|studium|studiengang|abschluss|ausbildung|bachelor|master|"
                         r"diplom|fachrichtung|graduate in|absolvent|ph\.?\s?d|doctorate|apprenticeship|vocational", re.I)
_BACKGROUND = re.compile(r"\b(?:academic|educational|quantitative|technical|scientific|STEM)\s+(?:and\s+\w+\s+)?background\b|"
                         r"\bbackground in\b[^.;]{0,40}\b(?:science|engineering|mathematics|economics)\b", re.I)
SIMILAR = re.compile(r"\bor\s+(?:a\s+|an\s+)?(?:similar|related|comparable|equivalent|relevant|other|closely)|\bequivalent\b|"
                     r"\bcomparable\b|\boder\s+(?:eine[rns]?\s+)?(?:\w+\s+)?(?:vergleichbar|ähnlich|verwandt|gleichwertig)|"
                     r"vergleichbar|\brelated (?:field|discipline|subject|area)|\bo\.\s?ä\b|oder ähnlich", re.I)
ANY_FIELD = re.compile(r"\bany (?:field|discipline|subject|major|background)\b|\ball (?:disciplines|fields|majors)\b|"
                       r"\begal welche|fachrichtung (?:egal|ist egal)|\bany degree\b", re.I)


def _neutral(text):
    """A degree that is only the thing being attested ("degree attestation") or a teaching certificate that is not a
    master's degree (PGCE) is not read as a degree asked."""
    return regulators.PAPERWORK.sub(" attestation ", regulators.TEACHING_QUALIFICATION.sub(" PGCE ", text))


def _studies(text, part, student_role):
    text, part = _neutral(text), _neutral(part)
    # "a placement or a project during your studies is enough" asks for no current enrolment
    enrolled = None if re.search(r"\b(?:reicht|genügt)\b", part, re.I) else _ENROLMENT.search(part)
    if _ALONGSIDE.search(text):
        enrolled = enrolled or True
    if enrolled:
        other_way = bool(_NOT_ONLY_STUDENTS.search(text) or _ANYONE.search(text))
        yield "enrolment", {"or_graduate": bool(_OR_GRADUATE.search(text)), **({"optional": True} if other_way else {})}
    cue = (_STUDY_WORD.search(part) or _BACKGROUND.search(part) or _PLAIN_BA.search(part)
           or next(filter(None, (p.search(part) for p in LEVELS.values())), None))
    if not cue:
        return
    # the "degree" of a "master's degree" is not a second, lower level
    plain = _HIGHER_DEGREE.sub(" masters ", part)
    levels = [name for name, pattern in LEVELS.items() if pattern.search(part if name != "bachelor" else plain)]
    if "vocational" in levels and not _TRAINING_ASKED.search(part):
        levels.remove("vocational")
    if _PLAIN_BA.search(part) and "bachelor" not in levels:
        levels.append("bachelor")
    completed = re.search(r"abgeschlossen|completed|achieved|abschluss|degree|\bBA\b|\bBSc?\b|ph\.?\s?d|doctorate", part, re.I)
    # "Studium der BWL" in a student job means studying it now
    if student_role and not completed and not enrolled and re.search(r"studium|studiengang", part, re.I):
        enrolled = True
        yield "enrolment", {"or_graduate": bool(_OR_GRADUATE.search(text))}
    if levels and not (enrolled and not re.search(r"abgeschlossen|completed|achieved", part, re.I)):
        yield "degree_level", {"level": levels[-1], "levels": levels, "similar": bool(_OTHER_ROUTE.search(text) or _EXAMPLE.search(text) or _BROKEN_OFF.search(text)),
                               "plain": bool(_PHD_PLAIN.search(part)),
                               "or_studying": bool(enrolled or re.search(r"\b(?:or|oder)\b[^.;]{0,20}\b(?:laufend|ongoing|enrolled)|"
                                                                         r"\b(?:laufend\w*|ongoing)\s+(?:or|oder)\b|"
                                                                         r"\b(?:enrolled in|pursuing|studying),?\s+(?:or|oder)\b", text, re.I))}
    window = part[max(cue.start() - 40, 0):]
    end = _AFTER_STUDY.search(window, cue.start() - max(cue.start() - 40, 0))
    window = _NOT_A_FIELD.sub(" ", window[:end.start()] if end else window)
    named = families(window)
    if named and not ANY_FIELD.search(text):
        branches = {name for name, pattern in BRANCHES.items() if pattern.search(window)}
        yield "study_field", {"fields": sorted(named), "branches": sorted(branches),
                              "similar": bool(SIMILAR.search(text)), "other_route": bool(_OTHER_ROUTE.search(text))}


_BROKEN_OFF = re.compile(r"(?:\bor|\boder|\band/or)\s*$", re.I)
# "or equivalent experience": another route to the same thing. "or a similar field" widens the field, not the degree
_OTHER_ROUTE = re.compile(
    r"\b(?:equivalent|comparable|similar)\s+(?:practical\s+|professional\s+|work\s+|relevant\s+)?(?:experience|qualification|"
    r"training|knowledge|skills)|\bor\s+(?:the\s+)?equivalent\b(?!\s+(?:field|subject|discipline|degree|area))|"
    r"\bexperience\s+in\s+lieu|vergleichbar\w*\s+(?:praktische\w*\s+)?(?:\w*erfahrung|qualifikation|ausbildung|kenntnisse|praxis)|"
    r"gleichwertig", re.I)
_TRAINING_ASKED = re.compile(
    r"abgeschlossen|completed|erfolgreich|\beine\b[^.;]{0,30}ausbildung|ausbildung\s+(?:als|im|in|zum|zur|oder|bzw)|"
    r"(?:oder|bzw\.?)\s+(?:\w+\s+){0,2}\w*ausbildung|vocational|apprenticeship|berufsabschluss|meister|techniker", re.I)
# a degree named as one example of several ways is not a demand for it
_EXAMPLE = re.compile(r"\be\.g\.|\bsuch as\b|\bfor example\b|\bz\.\s?b\.|beispielsweise|\bor\s+(?:through\s+)?(?:strong\s+|relevant\s+)?"
                      r"(?:publications|open[- ]source|a portfolio)", re.I)
# only wording that names the PhD as the requirement itself may exclude someone whose degree level is not stated
_PHD_PLAIN = re.compile(
    r"\b(?:ph\.?\s?d|dphil|doctorate|doctoral degree)(?:\s+degree)?(?:\s+in\s+[\w &-]{2,40}?)?\s+"
    r"(?:is\s+)?(?:strictly\s+)?(?:required|mandatory|essential|a must|a prerequisite|erforderlich|zwingend|vorausgesetzt)\b|"
    r"\b(?:must\s+(?:hold|have|possess)|requires?)\s+a\s+(?:completed\s+)?(?:ph\.?\s?d|doctorate|doctoral degree)\b|"
    r"\babgeschlossene promotion\b", re.I)
# where the sentence turns from the studies to something else
_AFTER_STUDY = re.compile(r"\b(?:and (?:have|has|a |an |strong|experience)|with (?:experience|a (?:strong|passion))|plus\b|sowie|"
                          r"und (?:hast|bringst|verfügst|bist|erste|idealerweise|mehr|konntest)|experience|erfahrung|skills|"
                          r"kenntnisse)", re.I)
_NOT_A_FIELD = re.compile(r"\b(?:communication|management|business|design)\s+(?:skills?|abilit\w*)|\bhealth insurance\b", re.I)


# ---------------------------------------------------------------------------------------------- experience in an area
_AREA = tuple(re.compile(pattern, re.I) for pattern in (
    r"(?:experience|background|expertise|exposure|track record)\s+(?:of\s+working\s+)?(?:in|with|as|of|within|working (?:in|with|as)|"
    r"providing|supporting|managing|delivering)\s+(?P<area>[^.;:()!?]{3,160})",
    r"(?:erfahrung(?:en)?|berufspraxis|praxis|know[- ]?how)\s+(?:(?:im|in der|in den|in einem|in einer|in|mit der|mit dem|mit|als|rund um|bei der|beim|an der|an)\s+)"
    r"(?:(?:bereich|umfeld|umgang mit)\s+)?(?P<area>[^.;:()!?]{3,120})",
    r"(?:berufserfahrung|praxiserfahrung|praktika|praktikum|werkstudententätigkeit)\s+(?:im bereich|im|in der|in|als)\s+"
    r"(?P<area>[^.;:()!?]{3,120})",
    r"\bbackground in\s+(?P<area>[^.;:()!?]{3,120})",
    # "experience designing and building APIs": what is done to it is not part of the area
    r"\bexperience\s+(?:(?:successfully|actively)\s+)?(?:(?:designing|building|developing|leading|managing|working with|"
    r"selling|supporting|implementing|deploying|running|delivering|handling|maintaining|operating|planning|creating|"
    r"optimi[sz]ing|scaling|conducting|performing|installing|administering|configuring|testing|processing|preparing|"
    r"caring for|teaching|recruiting)(?:\s*,\s*|\s+and\s+|\s+or\s+|\s+))+(?P<area>[^.;:()!?]{3,120})",
    r"\btrack record\s+(?:of|in)\s+(?:successfully\s+)?(?:\w+ing\s+)+(?P<area>[^.;:()!?]{3,120})",
    r"(?:fundierte[ns]?\s+(?:fach)?kenntnisse\s+(?:in der|im bereich|in|im)|(?:deep|proven) knowledge of)\s+"
    r"(?P<area>[^.;:()!?]{3,120})",
    # the area stands before the word: "payroll experience", "SAP-Erfahrung", "Beratungserfahrung"
    r"(?P<area>(?:[\w+#&/]+[- ]){0,3}[\w+#&/]+)[- ](?:experience|expertise)\b(?!\s+(?:level|requirement|varies))",
    # "3+ years in a data engineering role"
    r"(?:years?|yrs|jahre[n]?)\s+(?:of\s+)?(?:in|as|als)\s+(?:an?\s+)?(?P<area>[^.;:()!?]{3,120})",
    r"\b(?P<area>[A-ZÄÖÜ][\w+#]{1,30}?)(?:-|s)?(?:berufs|praxis)?erfahrung(?:en)?\b",
    # "5+ years of in-house recruiting", with no word "experience"
    r"(?:years?|jahre[n]?)(?:'|’)?\s+(?:of\s+)?(?P<area>(?:[\w&/-]+\s+){0,3}(?:recruiting|selling|sales|accounting|bookkeeping|"
    r"nursing|marketing|management|development|engineering|design|teaching))\b",
))
_STOP = re.compile(r"\b(?:sowie|und hast|und bist|and you|and are|and have|but|which|that|where|who|so that|um\s|"
                   r"is a plus|ist von|would be|you |du )", re.I)
_GENERIC_AREA = frozenset("""a an the in of as with and or to for on at is are be you your our experience experienced erfahrung
professional relevant related similar field fields role roles position environment working work hands proven commercial
practical industry industrial full time preferably required minimum plus least more than years year strong solid prior
previous first area areas bereich berufserfahrung praktische einschlägige vergleichbaren vergleichbarer expected desired
needed der die das den dem und oder im bei mit von einer einem eines ein eine you'll have similar fast paced startup start up
b2b b2c beruf berufs praxis praxi skills skill knowledge kenntnisse years jahre technical technischen technische technischer
team teams company environments settings setting some any initial basic erste ersten erster mehrjährige mehrjährigen
langjährige relevante gute fundierte entsprechende idealerweise ideally comparable equivalent level high deep demonstrated
successful successfully extensive significant direct practical-based hands-on post graduate internships internship praktika
praktikum werkstudententätigkeit position jobs job life role roles generalist small agile studium study studies university academic both either other etc
remote hybrid office environment environments driven paced multiple several various different new great good excellent real-world real world track record career umfeld bereichs
umgang einem ähnlichen ähnlichem vergleichbares berufliche beruflicher arbeits arbeit tätigkeit tätigkeiten""".split())
_OFFICE = frozenset(("excel", "ms excel", "microsoft excel", "ms office", "microsoft office", "word", "powerpoint", "outlook",
                     "microsoft 365", "office 365", "google workspace"))


@functools.lru_cache(maxsize=20000)  # the same phrases are compared with every posting; callers only compare the sets
def stems(text):
    return frozenset(w[:6] for w in re.findall(r"[a-zäöüß0-9+#&]{2,}", occupations.same_words(str(text).lower()))
                     if w not in _GENERIC_AREA and not w.rstrip("+").isdigit())


def is_tool(phrase):
    """The spellings of a tool or technology when the phrase is nothing but its name, else ()."""
    name = phrase.strip().casefold()
    return next((spellings for spellings, _, plain in _skill_patterns() if name in plain), ())


_AT_EMPLOYER = re.compile(r"(?:\s+(?:role|position))?\s+(?:at|for|within|bei)\s+(?:an?\s+|einem\s+|einer\s+)?(?:[\w&/-]+\s+){0,3}"
                          r"(?:company|startup|start-up|firm|agency|business|scale-?up|unternehmen|agentur)$", re.I)
_SETTING = re.compile(r"(?:environment|setting|company|companies|start[- ]?up|team|culture|umfeld|unternehmen|agentur)\s*$", re.I)


_LEFTOVER = re.compile(r"^(?:years?|jahre\w*)\s+|\s+(?:in|within|at|mit|with|and|und|of)\s*(?:a|an|remote|hybrid)?$", re.I)


_HOW_LONG = re.compile(r"\s+(?:von|of)\s+(?:mindestens|at least|über|rund|ca\.?)?\s*[\w-]+\s+(?:jahren?|years?)$", re.I)

# "A or B", or a list of examples: one of them is enough
_ANY_OF = re.compile(r"\bor\b|\boder\b|\bbzw\b|/|\bsuch as\b|\be\.g\b|\bz\.\s?b\b|\binsbesondere\b|\bespecially\b|"
                     r"\bincluding\b|\bbeispielsweise\b|\blike\b", re.I)


# an area never starts with a word of this kind: "experience in if you ...", "experience by applying ..."
_NOT_FIRST = frozenset("""if so by not when that this also additional qualifications no any we you with on to of and the in
    from for at or as is are be""".split())


def _alternatives(area):
    """"private equity, M&A or consulting" -> the ones that name something."""
    stop = _STOP.search(area)
    area = area[:stop.start()] if stop else area
    parts = [p.strip(" -") for p in re.split(r",|\bor\b|\boder\b|\band/or\b|\bbzw\b|\s/\s", area) if p.strip(" -")]
    # "a data-driven environment" is a setting, not an area of experience; "sales at a SaaS company" is sales
    parts = [_HOW_LONG.sub("", p) for p in parts]  # "in der Küche von mindestens zwei Jahren"
    parts = [_LEFTOVER.sub("", _AT_EMPLOYER.sub("", re.sub(r"^(?:an?|the)\s+", "", p, flags=re.I))) for p in parts]
    parts = [guard.clean_area(p) for p in parts]  # "way", "translate", "e.g.", "working at X" name no field of work
    return [p for p in parts if p and stems(p) and len(p.split()) <= 8 and not _SETTING.search(p)
            and p.split()[0].casefold() not in _NOT_FIRST]


# "customer experience" is a thing a company makes, and "no experience needed" asks for none
_NOT_AN_AREA = re.compile(r"\b(?:customer|user|candidate|employee|client|guest|patient|developer|member|player|shopping|"
                          r"learning|interview|inclusive|responsive|great|seamless|best)\s+experience\b|"
                          # a word that rates the experience, not a field of work ("you will gain invaluable experience")
                          r"\b(?:invaluable|priceless|valuable|rewarding|enriching)\s+(?:[\w-]+\s+)?experience\b"
                          r"(?!\s+(?:in|with|as|of|on|at|working|using|from|im|mit|als|bei)\b)", re.I)
_NONE_ASKED = re.compile(r"\bno\s+(?:[\w-]+\s+){0,4}experience\b|\bkeine?\s+(?:\w+\s+){0,3}\w*erfahrung|"
                         r"\b(?:based on|depending on|talk (?:through|about)|discuss|assess|review)\s+your\s+[\w ]{0,20}experience|"
                         r"experience (?:requirements?\s+)?(?:vary|varies)|experience (?:doesn't|does not|don't)|"
                         r"experience in both is\b|(?:of|in) the following\b|"
                         # experience you are offered, and the founders' own, are not asked of you
                         r"erfahrung\w*\b[^.;]{0,60}\bzu sammeln\b|\bgain(?:ing)?\b[^.;]{0,30}\bexperience\b|\bfounded by\b", re.I)
_ARTICLE = re.compile(r".*\b(?:the|a|an|your|our|their|this|to|of|and|with|have|has|bring)\b[- ]", re.I)


_JOINING = frozenset("with on to of and the in from by for at your or".split())


def _areas(text, part):
    if _NONE_ASKED.search(text):
        return
    part = _NOT_AN_AREA.sub(" ", part)
    for pattern in _AREA:
        match = pattern.search(part)
        if not match:
            continue
        before = pattern.pattern.startswith("(?P<area>(?:")
        # "the way with experience", "adjusted based on experience": no area stands before the word
        if before and match.group("area").split()[-1].casefold() in _JOINING:
            continue
        found = _alternatives(_ARTICLE.sub("", match.group("area")) if before
                              else match.group("area"))
        if not found or all(p.casefold() in _OFFICE for p in found):
            continue
        yield "experience_area", {"areas": found, "similar": bool(SIMILAR.search(text)),
                                  "any_of": len(found) == 1 or bool(_ANY_OF.search(match.group("area")))}
        return


# ------------------------------------------------------------------------------------- licences, certificates, places
_LICENCES = {
    "driving licence": regulators.DRIVING,
    "forklift licence": re.compile(r"\bforklift\s+(?:licen[cs]e|certificat\w+|ticket)|\bstaplerschein|\bflurförderschein|"
                                   r"\b(?:gabel)?staplerführerschein", re.I),
}
# a lorry or bus licence is not the car licence most people mean
_VEHICLE_CLASS = re.compile(r"(?i:\b(?:klasse|category|class|cat\.?)\s+)(?P<class>(?:C1\+?E|C\+?E|C1|C|D1|D)(?![\w+]))")


def _vehicle(text):
    found = _VEHICLE_CLASS.search(text)
    return {"class": re.sub(r"\W", "", found.group("class")).upper()} if found else {}


_NO_LICENCE = re.compile(r"\b(?:no|not|kein\w*|ohne)\b", re.I)
_PROFESSION = re.compile(
    r"\b(?:qualified|admitted|licen[cs]ed|registered|chartered|certified)\s+(?:as\s+an?\s+)?(?P<name>lawyer|solicitor|barrister|attorney|"
    r"nurse|accountant|physician|pharmacist|electrician|teacher)\b(?!\s+status)|\b(?P<bar>admitted to the bar|approbation|staatsexamen als \w+)", re.I)
_CERTIFICATE = re.compile(r"\b(?:certification|certificate|certified|zertifikat\w*|zertifizierung\w*|zertifiziert\w*|"
                          r"sachkundenachweis|befähigungsnachweis)\b", re.I)
_PROFESSION_FIELD = {"lawyer": "law", "solicitor": "law", "barrister": "law", "attorney": "law", "nurse": "health",
                     "physician": "health", "pharmacist": "health", "teacher": "social sciences", "accountant": "business",
                     "electrician": "engineering"}

# a certificate you need not bring, one for a sick day, one the employer offers you or holds itself
_NOT_ASKED_CERTIFICATE = re.compile(
    r"\b(?:no|kein\w*|ohne)\s+(?:[\w-]+\s+){0,2}(?:certificat|zertifi)|"
    r"(?:certificate|certification|zertifikat)\s+(?:is\s+)?not\s+(?:required|needed|necessary)|"
    r"\b(?:medical|doctor'?s|sick)[ -](?:certificate|note)|\b(?:ärztliche\w*|krankheits)\w*[^.;]{0,20}attest|"
    r"\bzertifizierungsangebot|\b(?:weiterbildungs?|schulungs)-\s*und\s+zertifizierungs|"
    r"\b(?:we are|we're|is|are|ist|sind)\s+(?:\w+\s+){0,2}(?:iso|gmp)\b[^.;]{0,30}certified", re.I)
_PLACE = r"(?P<place>(?:the\s+)?(?:greater\s+)?[A-ZÄÖÜ][\w.’'-]+(?:\s+(?:am\s+|an der\s+)?[A-ZÄÖÜ][\w.’'-]+){0,3}(?:\s+Bay Area)?)"
_LIVES = re.compile(
    rf"(?:(?i:\b(?:you|candidates|applicants)\s+(?:must|need to|have to|should)\s+(?:currently\s+)?(?:live|be based|reside|be located)\s+(?:in|near|within)\s+)|"
    rf"(?i:\byou\s+(?:are\s+)?(?:currently\s+)?(?:based|located|living|live)\s+(?:in|near)\s+)|"
    rf"(?i:\bdu\s+(?:lebst|wohnst)\s+(?:bereits\s+)?(?:in|im raum|in der nähe von)\s+)|"
    rf"(?i:\b(?:dein|ihr)\s+wohnort\s+(?:ist|liegt)\s+(?:in|im raum)\s+)|"
    rf"^(?i:(?:location\s*:\s*)?(?:currently\s+)?(?:based|located)\s+in\s+)){_PLACE}")

_INTERNSHIP = re.compile(r"\bintern(?:ship)?\b|praktik", re.I)
_HOURS = re.compile(r"(?<![\d.,])(\d{1,2})\s*(?:(?:-|–|bis|to)\s*(\d{1,2})\s*)?\+?\s*(?:wochenstunden|(?:stunden|std\.?|hours?|hrs?|h)\s*"
                    r"(?:/|pro|per|a|die|in der|je)\s*(?:woche|week|wk))", re.I)


_EXAMINED_NURSE = re.compile(r"\b(?:examinierte|anerkannte|ausgebildete)[rn]?\s+(?:pflege\w*|altenpfleg\w*|"
                             r"(?:gesundheits- und )?(?:kranken|kinderkranken)pfleg\w*)", re.I)


# A named further training or qualification level: "Weiterbildung zur Pflegedienstleitung", "CIPD Level 7", "ACCA
# qualification". It is a requirement of its own: holding the profession it builds on does not show it.
_NAMED = (
    re.compile(r"(?i:\b(?:(?:fach|zusatz)?weiterbildung|fortbildung|(?:zusatz)?qualifikation)\s+(?:zur|zum|als)\s+"
               r"(?:(?:eine[rm]?|der|dem)\s+)?)(?P<name>[A-ZÄÖÜ][\w:*/-]+(?:\s+(?:für\s+)?[A-ZÄÖÜ][\w:*/-]+){0,2})"),
    re.compile(r"(?i:\b(?:fachweiterbildung|zusatzqualifikation)\s+(?:(?:in|für)\s+(?:der\s+|die\s+)?)?)"
               r"(?P<name>(?!Ist\b|Wird\b)[A-ZÄÖÜ][\w/-]{3,}(?:\s+(?:und\s+)?[A-ZÄÖÜ][\w/-]{3,}){0,2})"),
    re.compile(r"\b(?P<name>(?!IT\b|UK\b|US\b|EU\b)[A-Z][A-Za-z&]*[A-Z][A-Za-z&]*|[A-Z]{2,})\s+(?i:level)\s*(?P<level>\d)\b"),
    re.compile(r"(?i:\blevel\s*(?P<level>\d)\s+(?:(?P<body>[\w&]+)\s+)?(?:diploma|certificate|qualification|award|nvq)"
               r"(?:\s+in\s+(?P<name>[\w&]+(?:\s+(?!is\b|or\b|are\b|would\b)[\w&]+){0,3}))?)"),
    re.compile(r"\b(?P<name>(?:[A-Z]{3,}(?:\s*[/,]\s*|\s+(?:or|oder)\s+))*(?!IT\b|UK\b|US\b|EU\b)[A-Z]{3,})(?:[- ]qualified\b|\s+(?i:qualification|diploma|membership)\b)"),
)
_CERTIFICATE_SUBJECT = re.compile(r"\blevel\s*\d\s+(?:[\w&]+\s+)?(?:diploma|certificate|qualification|award)\s+in\b", re.I)
# training the employer offers, or that you only need to be ready for
_NOT_BROUGHT = re.compile(r"\bwir (?:bieten|ermöglichen|unterstützen|fördern|finanzieren|übernehmen)|\bmöglichkeit|\bangebot|"
                          r"\bbereitschaft\b|\binteresse an\b|\bwe offer\b|\bwe(?:\s+will|\s+can|(?:'|’)ll)\s+(?:offer|support|fund|pay|sponsor)|\bfunded\b|"
                          r"\bwilling(?:ness)?\b|\bopportunit", re.I)


def _trainings(part):
    """-> [{"label", "words": text whose words a qualification of yours must hold, "level"}]."""
    found = []
    for pattern in _NAMED:
        for match in pattern.finditer(part):
            groups = match.groupdict()
            words = " ".join(x for x in (groups.get("body"), groups.get("name")) if x)
            level = int(groups["level"]) if groups.get("level") else None
            around = clause(part, match)  # an offer or a "no" elsewhere in the sentence cancels nothing
            if not words and level is None or _NOT_BROUGHT.search(around) or NEGATED.search(around):
                continue
            # two patterns read "CIPD Level 7 qualification" once with its body and once without: one requirement
            start, end = match.span()
            if any(level == other["level"] and (start < b and a < end or words.casefold() == other["words"].casefold()
                                                and (words or level is not None)) for other, a, b in found):
                continue
            found.append(({"label": match.group(0).strip(), "words": words, "level": level}, start, end))
    return [training for training, _, _ in found]


def _documents(text, part):
    for name, pattern in _LICENCES.items():
        if pattern.search(part) and not _NO_LICENCE.search(part):
            yield "licence", {"name": name, **(_vehicle(part) if name == "driving licence" else {})}
    match = _PROFESSION.search(part)
    trainings = _trainings(part)
    # two named qualifications are two requirements, each answered by itself; "X or Y" stays one
    apart = len(trainings) > 1 and not re.search(r"\bor\b|\boder\b", part, re.I)
    if apart:
        for training in trainings:
            yield "certification", {"name": part, "field": "", "training": [training], "part": training["label"]}
        trainings = []
    more = {"training": trainings} if trainings else {}
    if not match and _EXAMINED_NURSE.search(part):
        yield "certification", {"name": "pflege", "field": "health", **more}
    elif match:
        name = (match.group("name") or match.group("bar")).lower()
        yield "certification", {"name": name, "field": _PROFESSION_FIELD.get(name, "law" if "bar" in name else "health"),
                                **more}
    elif trainings:
        yield "certification", {"name": part, "field": "", **more}
    elif not apart and _CERTIFICATE.search(part) and not _NOT_ASKED_CERTIFICATE.search(part) \
            and not any(p.search(part) for p in _LICENCES.values()):
        yield "certification", {"name": part, "field": ""}


@functools.lru_cache(maxsize=64)
def _skill_patterns():
    return tuple((names, pattern, tuple(n.casefold() for n in names)) for names, pattern in vocabulary()
                 if names[0].casefold() not in _OFFICE and names[0].casefold() not in ("english", "german"))


# "knowledge of X", "Kenntnisse in X": a skill is asked even when the word list does not know its name
_KNOWLEDGE = re.compile(
    r"\b(?:(?:working |sound |solid |strong |good |deep )?knowledge of|proficien(?:t|cy) (?:in|with)|familiar(?:ity)? with|"
    r"command of|(?:fundierte|gute|sehr gute|sichere)[ns]?\s+(?:\w+)?kenntnisse\s+(?:in der|in den|im bereich|in|im|der)|"
    r"sichere[rn]? (?:und \w+ )?(?:umgang|anwendung) (?:mit|von)|sicher im umgang mit)\s+(?:the |a |an |der |den |dem )?"
    r"(?:(?:den\s+)?bereich(?:en)?\s+)?(?P<name>[^.;:()!?]{3,80})", re.I)
_NOT_A_SKILL = re.compile(r"\b(?:english|german|englisch\w*|deutsch\w*|language skills|sprachkenntnisse|office|excel|word|"
                          r"powerpoint|our|your|unser\w*|markt|market(?!ing)|wort|schrift|written|spoken|verbal|"
                          r"communication\w*|kommunikation\w*|following|folgende\w*|pc)\b", re.I)


# what follows names examples, up to the end of the brackets or the sentence: one of them is enough
_EXAMPLES = re.compile(r"\be\.g\.|\bsuch as\b|\bfor example\b|\bz\.\s?b\.|\bbeispielsweise\b", re.I)


@functools.lru_cache(maxsize=1)
def _skill_names():
    """Matches wherever the text holds any name of the vocabulary as a substring (the cheap first test of each skill)."""
    names = {n for _, _, plain in _skill_patterns() for n in plain if n}
    return re.compile("|".join(re.escape(n) for n in sorted(names, key=len, reverse=True))) if names else None


def _skills(part):
    low = part.casefold()
    gate = _skill_names()
    found = [] if gate is not None and not gate.search(low) else [
        (names, pattern.search(part)) for names, pattern, plain in _skill_patterns() if any(n in low for n in plain)]
    found = [(names, match.start()) for names, match in found if match]
    if found:
        cue = _EXAMPLES.search(part)
        start, end = cue.end() if cue else len(part), len(part)
        if cue and part[:cue.start()].count("(") > part[:cue.start()].count(")") and ")" in part[start:]:
            end = part.index(")", start)
        examples = [names for names, at in found if start <= at < end]
        asked = [names for names, at in found if not start <= at < end]
        either = bool(re.search(r"\bor\b|\boder\b|/", part, re.I))
        for group, choice, extra in ((asked, either, {}), (examples, True, {"part": "examples"} if asked else {})):
            if group:
                yield "skill", {"names": [n[0] for n in group], "spellings": group, "choice": choice, **extra}
        return
    match = _KNOWLEDGE.search(part)
    if match:
        name = _STOP.split(match.group("name"))[0].split(",")[0].strip(" -")
        if stems(name) and len(name.split()) <= 7 and not _NOT_A_SKILL.search(name):
            yield "skill", {"names": [name], "spellings": [(name,)], "free": True}


def _fresh(items):
    """Typed items copied one level down: the caller may change a dictionary without touching the cache."""
    return [(kind, {k: (list(v) if isinstance(v, (list, set)) else v) for k, v in data.items()}) for kind, data in items]


@functools.lru_cache(maxsize=30000)
def _candidate(text, part, student_role, apprenticeship):
    """-> the studies, experience areas, documents and skills one sentence of a posting names, as (type, data). They
    depend on the sentence and on three facts of the title, so a sentence that many postings share is read once."""
    studies = [(k, d) for k, d in _studies(text, part, student_role)
               if not (apprenticeship and k == "degree_level")]
    # "CIPD Level 7 Diploma in Human Resource Management" is one certificate, not also a degree subject
    if _CERTIFICATE_SUBJECT.search(part) and not any(k == "degree_level" for k, _ in studies):
        studies = [(k, d) for k, d in studies if k != "study_field"]
    areas = list(_areas(text, part))
    # what is already read as experience, study or a certificate is not asked a second time as a skill
    skills = [(k, d) for k, d in _skills(part) if not (d.get("free") and (areas or studies))]
    return (*studies, *areas, *_documents(text, part), *skills)


@functools.lru_cache(maxsize=30000)
def _tools(part):
    return tuple((k, d) for k, d in _skills(part) if not d.get("free"))


@functools.lru_cache(maxsize=4000)
def _read(title, description):
    found, seen = [], set()

    def add(kind, quote, mandatory, data):
        key = (kind, quote, mandatory, data.get("part"))
        if key not in seen:
            seen.add(key)
            found.append({"type": kind, "mandatory": mandatory, "quote": quote, **data})

    student_role = bool(STUDENT_TITLE.search(title))
    apprenticeship = bool(re.search(r"\bausbildung\b|\bapprentice|\bazubi", title, re.I))
    if student_role:
        add("enrolment", title, True, {"or_graduate": False})
    # sentences written in a language with a pack are read by the pack's words (rules/lang); only tool names are read here
    foreign_items = lang.read(title, description)
    foreign = {quote for _, quote, _, _ in foreign_items} | lang.foreign_sentences(title, description)
    for text, part, mandatory in candidates(description):
        if text in foreign:
            for kind, data in _fresh(_tools(part)):
                add(kind, text, mandatory, data)
            continue
        for kind, data in _fresh(_candidate(text, part, student_role, apprenticeship)):
            add(kind, text, mandatory and not data.pop("optional", False), data)
        match = _LIVES.search(part)
        if match:
            add("residence", text, mandatory, {"place": match.group("place")})
        hours = _HOURS.search(part)
        if hours:
            low = int(hours.group(1))
            low, high = duties.hours_range(part, hours.start(), low, int(hours.group(2) or low))
            add("hours", text, mandatory, {"low": low, "high": high,
                                           "internship": bool(_INTERNSHIP.search(title))})
    for kind, quote, mandatory, data in foreign_items:
        add(kind, quote, mandatory, dict(data))
    # shifts, registration and checks, wherever they stand and however briefly
    for kind, text, mandatory, data in duties.read(description):
        if text in foreign:
            continue
        if data.get("typed"):
            data = {k: v for k, v in data.items() if k != "typed"}
            if kind == "licence" and data.get("regulators") is not None:
                # a named regulator answers for the profession's title and for an older reading of the same line
                named = set(data["regulators"])
                found[:] = [r for r in found if not (r["quote"] == text and (
                    r["type"] == "certification" and (r.get("field") and not r.get("check") and not r.get("training")
                                                      or any(named & set(regulators.codes_in(t["label"])) for t in r.get("training", ())))
                    or r["type"] == "licence" and r.get("name") == "professional registration"))]
            elif kind == "certification":  # a named exam, attestation or credential says more than "a certificate"
                found[:] = [r for r in found if not (r["quote"] == text and r["type"] == "certification" and not r.get("check")
                                                     and not r.get("training") and not r.get("field"))]
            if data.get("name") == "driving licence":
                data = {**data, **_vehicle(text)}
            add(kind, text, mandatory, data)
            continue
        same = [r for r in found if r["quote"] == text and r["type"] in ("hours", "licence", "certification")]
        if kind == "hours" and any(r["type"] == "hours" for r in same) and not data.get("duty"):
            continue  # the number of hours was read already and the sentence asks nothing else
        if kind == "licence" and same:
            continue  # the licence or the profession was read already
        if kind == "certification":  # a named check says more than "a certificate"
            if any(r.get("training") or r.get("field") for r in same):
                continue
            if data.get("routine") and _CERTIFICATE.search(duties.without_routine(text)):
                data = {**data, "part": data["name"]}  # another certificate in the same sentence stays asked
                add(kind, text, mandatory, data)
                continue
            found[:] = [r for r in found
                        if not (r["quote"] == text and r["type"] == "certification" and not r.get("check"))]
            seen.discard((kind, text, mandatory, None))
        if data.get("name") == "driving licence":
            data = {**data, **_vehicle(text)}
        add(kind, text, mandatory, data)
    # a sentence about years is read wherever it stands, by the experience rules
    for sentence, years, mandatory in experience.asked(description):
        if sentence in foreign:
            continue
        data = {"years": years, "plain": mandatory is True}
        if years is not None:
            tail = _TAIL.search(sentence)
            for _, area in _areas(sentence, sentence[:tail.start()] if tail else sentence):
                data.update(areas=area["areas"], any_of=area["any_of"])
        add("experience_years", sentence, mandatory is not None, data)
    return tuple(_once(found))


def _once(found):
    """One item per quoted term: a tool inside an asked area is not asked again as a skill, and a term repeated in
    another sentence is one requirement. What is required is kept over what is only wished for."""
    areas = " . ".join(a for r in found for a in r.get("areas", ())).casefold()
    covered = lambda spellings: any(
        re.search(rf"(?<![\w+#]){re.escape(s.casefold())}(?![\w+#])", areas) for s in spellings)
    keep, seen = {}, set()
    for index in sorted(range(len(found)), key=lambda i: not found[i]["mandatory"]):
        item = found[index]
        if item["type"] == "skill":
            pairs = [(name, spellings) for name, spellings in zip(item["names"], item["spellings"])
                     if name not in seen and not covered(spellings)]
            if not pairs:
                continue
            if item.get("choice"):  # a choice stays whole: what was asked elsewhere may be the one of it you have
                pairs = list(zip(item["names"], item["spellings"]))
            seen.update(name for name, _ in pairs)
            item = {**item, "names": [p[0] for p in pairs], "spellings": [p[1] for p in pairs]}
        elif item.get("check"):  # the same check named in a second sentence is one requirement
            if item["check"] in seen:
                continue
            seen.add(item["check"])
        elif item["type"] == "experience_area":
            key = tuple(sorted(a.casefold() for a in item["areas"]))
            if key in seen:
                continue
            seen.add(key)
        keep[index] = item
    return [keep[i] for i in sorted(keep)]


def read(vacancy):
    """-> a tuple of requirements; do not change the dictionaries, they are cached."""
    return _read(str(vacancy.get("title") or ""), str(vacancy.get("description") or ""))
