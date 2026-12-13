"""German requirement wording, in English or German postings."""
import functools
import re

from .common import LANGUAGE_CUE, NAMES, NEGATED, PREFERRED, RANK, cefr_for, clause, level_name, sentences

LANGUAGE = "german"
STOPWORDS = frozenset("und der die das mit für ist sind wir du sie ein eine bei von zu im auf deine unser werden "
                      "den dem des einen einem einer oder nicht auch sowie am im nach aus über vom zum zur ihr ihre "
                      "dein unsere unseren uns bist hast suchen bieten aufgaben kenntnisse erfahrung ausbildung "
                      "abgeschlossene bereich mehr deiner ihren ihrer".split())

GERMAN_MENTION = re.compile(r"\b(german|deutsch)\b|deutschkenntnis|deutschsprach|german[- ]speaking|auf deutsch\b|"
                            r"in german\b|deutsche[nrsm]?\s+sprache", re.I)
GERMAN_REQUIRED = re.compile(
    r"(deutschkenntnisse|deutsch\w*\s+(\w+\s+)?(erforderlich|zwingend|vorausgesetzt|notwendig|benötigt)|"
    r"(fließend\w*|verhandlungssicher\w*|sehr gute\w*|gute\w*|muttersprachlich\w*|fundiert\w*)\s+(\w+\s+)?deutsch\w*|"
    r"german\b[^.;]{0,25}\b(a1|a2|b1|b2|c1|c2|fluent|required|mandatory|essential|fluency)\b|"
    r"fluent (in )?german|must (speak|have) german|german (is )?(required|mandatory|essential)|"
    r"(fluent|fluency in|business[- ]fluen\w*|good|very good|excellent|strong|proficient|advanced)\s+(in\s+)?"
    r"(english\s+and\s+german|german\s+and\s+english|german)\b|"
    r"(english\s+and\s+german|german\s+and\s+english)\s+(language\s+)?(skills|proficiency|fluency)|"
    r"language skills[^.;]{0,30}\bgerman\b|"
    r"deutsch\w*[^.;]{0,25}(mindestens|mind\.|mind․|min\.)[^.;]{0,25}\b(a2|b1|b2|c1|c2)\b|"
    r"\b(?:mindestens|mind\.?)\s+[bc][12][- ]?niveau\s+in\s+deutsch\w*|"
    r"native[- ]level\s+german\s+(is\s+)?(a must|required|mandatory|essential)|"
    r"german\b[^.;]{0,25}\bis a must\b|"
    r"in\s+deutscher\s+(sowie|und)\s+englischer\s+sprache|"
    # "Du sprichst und schreibst sehr gut Deutsch", "Sie beherrschen die deutsche Sprache"
    r"\b(du|sie|ihr)\s+(sprichst|schreibst|beherrschst|kommunizierst|sprechen|beherrschen|schreiben|kommunizieren)\b"
    r"[^.;]{0,70}\bdeutsch\w*|"
    # "Deutsch in Wort und Schrift (C2)", "sehr gute schriftliche Ausdrucksweise in Deutsch"
    r"\bdeutsch\w*\s+in\s+wort\s+und\s+schrift\s*\(?(?:mind\.?\s*|mindestens\s+)?[bc][12]\b|"
    r"(?:sehr\s+gute?\w*|gute\w*|sichere\w*|ausgezeichnete\w*)\s+(?:\w+\s+)?ausdrucks\w+\s+(?:in|auf)\s+deutsch\w*|"
    r"\bdeutsch\w*\s+auf\s+(?:sehr\s+gutem|exzellentem|verhandlungssicherem|muttersprachlichem)\s+niveau|"
    r"\bsehr\s+gut(es)?\s+deutsch\b|"
    r"\b(full|professional|working|full working|full professional)\s+(working\s+)?proficiency\s+(in\s+)?(the\s+)?german\b|"
    r"\b(a1|a2|b1|b2|c1|c2)\b[^.;]{0,25}\bin\s+(both\s+)?(english\s+and\s+german|german(\s+and\s+english)?)\b|"
    r"\bgerman[- ]speaker\b|\(german[- ]speaking\)|"
    # "Deutsch auf C1-Niveau", "C1 Deutsch"
    r"\bdeutsch\w*\s*:?\s*(?:auf\s+)?(?:mindestens\s+)?(?:dem\s+)?(?:niveau\s+)?\(?[bc][12]\b|\b[bc][12][- ]?(?:(?:niveau|level)[- ]?(?:of\s+)?)?(?:deutsch|german)|"
    # "business fluency in written and spoken German", "communication skills in English and German"
    r"(?:fluency|fluent|proficiency|proficient)\s+(?:in\s+)?(?:both\s+)?(?:written\s+(?:and|&)\s+spoken|spoken\s+(?:and|&)\s+written)\s+(?:english\s+(?:and|&)\s+)?german\b|"
    r"(?:excellent|very good|good|strong)\s+(?:\w+\s+)?(?:communication|language)\s+skills\s+in\s+(?:both\s+)?(?:english\s+(?:and|&)\s+german|german)\b|"
    r"\bdeutsch\w*\s+auf\s+top[- ]?niveau|\bkommunikationsstark\s+(?:auf|in)\s+deutsch|"
    # "gute Deutsch- und Englischkenntnisse", "sichere Kenntnisse in Deutsch"
    r"(?:fließend\w*|verhandlungssicher\w*|sicher\w*|gute\w*|exzellent\w*|ausgezeichnet\w*|hervorragend\w*)\s+(?:\w+\s+)?"
    r"(?:(?:sprach)?kenntnisse\s+(?:der|in)\s+(?:der\s+)?)?(?:englisch\w*-?\s*(?:und|&|sowie|\+|/)\s*)?deutsch|"
    r"communicat\w+\s+(?:in\s+)?(?:both\s+)?(?:english\s+and\s+german|german\s+and\s+english)|"
    r"fluency\s+in\s+both\s+(?:english\s+and\s+german|german\s+and\s+english)|"
    r"\bdein\s+deutsch\s+ist\s+(?:sehr\s+gut|fließend|verhandlungssicher)|"
    r"\bdeutsch\s+(?:verhandlungssicher|fließend)\b|"
    r"(?:fließend\w*|verhandlungssicher\w*)\s*\([^)]{0,20}\)\s*deutsch)", re.I)
_QUALITY_WORD = re.compile(
    r"(?P<high>\bfließend\w*|\bfluen\w*|\bverhandlungssicher\w*|\bbusiness[- ](?:fluen\w*|level)|\bvery good\b|\bsehr\s+gut\w*|"
    r"\bexcellent\b|\bexzellent\w*|\bausgezeichnet\w*|\bhervorragend\w*|\bproficien\w*|\badvanced\b)|"
    r"(?P<good>\bgood\b|\bstrong\b|\bgute\w*|\bsicher\w*)|"
    r"(?P<basic>\bbasic\w*|\bgrundkenntnisse\b|\bgrundlegend\w*|\bconversational\b|\bsome\b|\berste\b)", re.I)


def _quality(sentence):
    """The level that the quality word belonging to German asks for, or None: "fluent English and basic German" asks
    for basic German."""
    for part in _SEGMENT.split(sentence):
        mention = re.search(r"german|deutsch", part, re.I)
        if not mention:
            continue
        words = list(_QUALITY_WORD.finditer(part))
        before = [w for w in words if w.start() < mention.start()]
        after = [w for w in words if w.start() >= mention.start()
                 and not re.search(r"english|englisch", part[w.end():], re.I)]
        word = before[-1] if before else after[0] if after else None
        if word:
            return {"high": RANK["c1"], "good": RANK["b1"], "basic": None}[word.lastgroup]
    return None


STRONG_REQUIREMENT = re.compile(r"(erforderlich|zwingend|vorausgesetzt|notwendig|required|mandatory|\bmust\b|essential|"
                                r"fließend|fluent|verhandlungssicher|\b(b2|c1|c2)\b)", re.I)
_DE = r"(?:german|deutsch)\w*(?:[-\s]+(?:language|skills?|knowledge|proficiency|kenntnisse|sprachkenntnisse))*"
_NEEDED = (r"(?:required|needed|necessary|a requirement|a must|a prerequisite|mandatory|erforderlich|notwendig|"
           r"nötig|voraussetzung|zwingend|ein muss)")
# German counts as "not required" only on wording that actually says so.
GERMAN_NOT_NEEDED = re.compile(
    rf"(\b(?:no|keine?)\s+(?:\w+\s+){{0,2}}{_DE}\s+(?:(?:is|are|ist|sind)\s+)?{_NEEDED}"
    rf"|\b(?:no|keine?)\s+(?:german(?:\s+language)?\s+(?:skills?|knowledge)|deutsch(?:sprach)?kenntnisse)\b"
    rf"|\b{_DE}\b[^.;]{{0,30}}?\b(?:not|nicht)\s+(?:\w+\s+)?{_NEEDED}"
    rf"|\b(?:not|nicht)\s+(?:required|necessary|needed|erforderlich|notwendig|nötig)\s+to\s+(?:speak|know)\s+german"
    rf"|\b(?:do(?:es)?\s+not|don't|doesn't)\s+(?:need|require)\s+(?:to\s+speak\s+|any\s+)?german"
    rf"|\b(?:without|ohne)\s+(?:\w+\s+){{0,2}}{_DE}[^.;]{{0,40}}?\b(?:(?:also\s+)?(?:welcome|possible|fine|ok(?:ay)?)|"
    rf"also\s+(?:be\s+)?considered|willkommen|möglich|kein problem)"
    rf"|\b(?:no|keine?)\s+german\b(?=\s*(?:$|,|\)|:)))", re.I)
GERMAN_LACK_REJECTS = re.compile(
    r"(\b(?:without|with no|having no|who have no|ohne|lacking|lack of|fehlende\w*)\b[^.;]{0,120}?\b(?:german|deutsch)\w*[^.;]{0,120}?"
    r"\b(?:(?:may |can |will |would |could )?(?:not|cannot|can't|won't)\s+be\s+(?:considered|accepted|processed)|"
    r"will be rejected|(?:nicht|leider nicht)\s+(?:berücksichtigt|bearbeitet)))", re.I)
GERMAN_OR_ENGLISH = re.compile(r"(deutsch\w*[-\s]+(oder|or|bzw\.?)\s+englisch\w*|"
                               r"englisch\w*\s+(oder|or|bzw\.?)\s+deutsch\w*|german\s+or\s+english|english\s+or\s+german)", re.I)

# "our German office", "German GAAP": the country, not the language. Only these known pairs are set aside, and only
# in a sentence with nothing about using a language. Anything else stays in, so an unusual wording is never lost.
_COUNTRY_ADJECTIVE = re.compile(
    r"\b(?:our|the|a|an|their|its|of|with|to|for|include|includes|including|large|major|leading|strong|good|licensed|"
    r"certified|registered|established)\s+german\s+"
    r"(?:office|market|subsidiary|entity|company|companies|customers?|clients?|law|banks?|branch|site|headquarters|"
    r"government|tax|economy|operations|colleagues|region|locations?|authorities|regulations?|automotive|industry|"
    r"manufacturer|provider|firm|startup|"
    r"stakeholders|gaap|work ethic|engineering standards|public holidays)\b", re.I)


# "a German work permit" is never about the language, whatever else the sentence says.
_NEVER_LANGUAGE = re.compile(r"\bgerman\s+(?-i:[A-Z])\w+\s+(?:center|centre|institute|agency|association)\b|\bgerman[- ]based\b|\bgerman\s+(?:public holidays|healthcare system|driving licen[cs]e|driver'?s licen[cs]e|work permit|residence permit|"
                             r"labou?r law|employment law|tax law|passport|citizenship|engineering|health and safety|universit\w*|"
                             r"(?:legal )?entity|data protection)\b", re.I)
# Wording that turns a demand round or offers a choice: a person has to read it.
_DOUBTFUL = re.compile(r"n't\b|\bnot\b(?!\s+(?:only|just|optional))|\bnor\b|\bkein muss\b", re.I)
_OTHER = rf"(?:{'|'.join(n for n in NAMES if n not in ('german', 'english'))})"
_GERMAN_OR_OTHER = re.compile(rf"\b(?:german\s*(?:/|\bor\b)\s*(?:fluent\s+)?{_OTHER}|{_OTHER}\s*(?:/|\bor\b)\s*"
                              rf"(?:fluent\s+)?german)\b", re.I)
_SEGMENT = re.compile(r"[,;]|\b(?:but|although|while)\b", re.I)


def _in_doubt(sentence):
    mention = GERMAN_MENTION.search(sentence) or GERMAN_REQUIRED.search(sentence)
    return bool(_GERMAN_OR_OTHER.search(sentence) or _DOUBTFUL.search(clause(sentence, mention)))


def _optional_elsewhere(sentence):
    """True when the "plus" belongs to another part of the sentence than German does."""
    return not any(GERMAN_MENTION.search(part) and PREFERRED.search(part) for part in _SEGMENT.split(sentence))


_HELPS = re.compile(r"\b(?:german|deutsch\w*)\b[^.;,]{0,20}\b(?:helps|(?:is|would be) helpful)\b|"
                    r"\b(?:german|deutsch\w*)\b[^.;,]{0,25}\ban?\s+(?:\w+\s+)?\+(?!\w)|"
                    r"\bwould be (?:great|nice|good|amazing|helpful)\b[^.;]{0,60}\bgerman\b", re.I)
# German you will be taught, not German you must bring: learning it, or courses the employer offers.
_LEARNING = re.compile(r"\blearn(?:ing)?\s+(?:the\s+)?german(?:\s+language)?\b(?:\s+(?:up\s+)?to\s+[abc][12](?:\s+level)?)?|"
                       r"\bdeutsch\s+(?:zu\s+)?lernen\b", re.I)
_COURSES = re.compile(r"\bgerman\s+(?:language\s+)?(?:courses?|classes|lessons)\b(?:\s+(?:up\s+)?(?:to|until)\s+[abc][12])?|"
                      r"\bdeutsch(?:sprach)?(?:kurs\w*|unterricht)\b(?:\s+bis\s+[abc][12])?", re.I)
_OFFERED = re.compile(r"\boffer|\bprovid|\bfree\b|\bsupport|\bpa(?:y|id)\b|\bbenefit|\bbieten|angebot|kostenlos|zuschuss", re.I)
_TEACHING = re.compile(r"\bteach|\bunterrichte", re.I)
_PARTS = re.compile(r"([,;]|\b(?:und|and|sowie|but|while)\b)", re.I)


def _without_english_wishes(sentence):
    """"... fluent German and ideally good English": the wish is about English, so it does not soften German. A wish
    that follows a pair ("German and English skills are a plus") covers both and is kept."""
    parts, kept = _PARTS.split(sentence), []
    for index, part in enumerate(parts):
        english, wish = re.search(r"english|englisch", part, re.I), PREFERRED.search(part)
        apart = index and parts[index - 1] in (",", ";")
        if english and wish and not re.search(r"german|deutsch", part, re.I) and (apart or wish.start() < english.start()):
            continue
        kept.append(part)
    return "".join(kept)


@functools.lru_cache(maxsize=4000)
def classify_german(text):
    """-> (status, evidence); status: mandatory | ambiguous | preferred | not_required | not_mentioned."""
    found = {"mandatory": [], "ambiguous": [], "preferred": [], "not_required": []}
    for original in sentences(text):
        low = original.lower()
        if "german" not in low and "deutsch" not in low:  # every pattern below needs one of the two
            continue
        original = _LEARNING.sub(" ", _NEVER_LANGUAGE.sub(" ", original))
        if _OFFERED.search(original) and not _TEACHING.search(original):
            original = _COURSES.sub(" ", original)
        s = original if LANGUAGE_CUE.search(original) else _COUNTRY_ADJECTIVE.sub(" ", original)
        if not GERMAN_MENTION.search(s) and not GERMAN_REQUIRED.search(s):
            continue
        if GERMAN_OR_ENGLISH.search(s):
            found["not_required"].append(s)
            continue
        required = bool(GERMAN_REQUIRED.search(s))
        preferred = bool(PREFERRED.search(_without_english_wishes(s)) or _HELPS.search(s))
        negated = bool(NEGATED.search(s))
        not_needed = bool(GERMAN_NOT_NEEDED.search(s))
        if GERMAN_LACK_REJECTS.search(s):
            found["mandatory"].append(s)
        elif not_needed and not STRONG_REQUIREMENT.search(GERMAN_NOT_NEEDED.sub(" ", s)):
            found["not_required"].append(s)
        elif not_needed:
            found["ambiguous"].append(s)
        elif required and not preferred and not negated and not _in_doubt(s):
            found["mandatory"].append(s)
        elif preferred and not negated and not (required and (STRONG_REQUIREMENT.search(s) or _optional_elsewhere(s))):
            found["preferred"].append(s)
        else:
            found["ambiguous"].append(s)
    for status in ("mandatory", "ambiguous", "preferred", "not_required"):
        if found[status]:
            return status, found[status][0][:200]
    return "not_mentioned", ""


def _name(rank):
    return next(name.upper() for name, value in RANK.items() if value == rank)


def reasons(text, level):
    status, evidence = classify_german(text)
    if status == "mandatory":
        explicit = cefr_for(evidence, "german")
        needed = explicit
        if needed is None:
            needed = _quality(evidence)
        native = re.search(r"\bnative\b|muttersprach", evidence, re.I)
        if native and RANK["none"] < RANK[level] <= RANK["c1"] and re.search(r"\b(?:muss|must|zwingend|mandatory)\b",
                                                                           evidence, re.I):
            return [("block", f'A native speaker is required and your profile says {level_name(level)}: "{evidence}"')]
        if level not in ("none", "native") and native:
            return [("review", f'A native speaker may be asked for; your profile says {level_name(level)}: "{evidence}"')]
        if level == "none":
            return [("block", f'German is required and your profile has none: "{evidence}"')]
        if needed is not None and RANK[level] >= needed:
            return [("note", f'German requirement is covered by your {level_name(level)}: "{evidence}"')]
        # "fluent", "good" or B1 and up is unmet with only the basics; a nearer gap is for you to judge
        if needed is not None and needed >= RANK["b1"] and RANK[level] <= RANK["a2"] and RANK[level] < needed:
            return [("block", f'German is required above your {level_name(level)}: "{evidence}"')]
        if explicit is not None and RANK[level] < explicit:
            # a plainly required level above yours is unmet
            return [("block", f'German {_name(explicit)} is required and your profile says {level_name(level)}: "{evidence}"')]
        if RANK[level] >= RANK["c1"]:
            return [("note", f'German is required; your profile says {level_name(level)}: "{evidence}"')]
        return [("review", f'German is required; check your {level_name(level)} is enough: "{evidence}"')]
    if status == "ambiguous" and level in ("c2", "native"):
        return [("note", f'German is mentioned; your {level_name(level)} covers whatever is meant: "{evidence}"')]
    if status == "ambiguous":
        return [("review", f'German is mentioned but the requirement is unclear: "{evidence}"')]
    if status == "preferred":
        return [("note", f'German is a plus, not a requirement: "{evidence}"')]
    return []
