"""Periods in a CV line ("03/2021 - présent", "von März 2019 bis Juni 2021", "desde mayo de 2020 hasta la actualidad").

The words are plain data per language: month names (with the short forms and the forms after "de" or a Polish genitive),
the words that open a period (since, from), the words that join its two ends, and the words that mean "still
today". `RANGE` finds one period in a line; `month` turns one end of it into "2021-03" or "2021".
"""
import re
import unicodedata

_MONTH_WORDS = {
    1: "january jan jänner jän januar janv janvier ene enero gen gennaio janeiro januari styczeń stycznia sty",
    2: "february feb februar febr février fevrier fév fev febrero febbraio fevereiro februari luty lutego lut",
    3: "march mar märz maerz mär mrz marzo março marco mars mrt maart marzec marca",
    4: "april apr avril avr abril abr aprile kwiecień kwietnia kwi",
    5: "may mai mayo maio maggio mag mei maj",
    6: "june jun juni juin junio junho giugno giu czerwiec czerwca cze",
    7: "july jul juli juil juillet julio julho luglio lug lipiec lipca lip",
    8: "august aug augustus augusti août aout agosto ago sierpień sierpnia sie",
    9: "september sep sept septembre septiembre setiembre setembro settembre set sett wrzesień września wrz",
    10: "october oct okt oktober octobre octubre outubro ottobre out ott październik października paź paz",
    11: "november nov novembre noviembre novembro listopad listopada lis",
    12: "december dec dez dezember décembre decembre déc diciembre dic dezembro dicembre grudzień grudnia gru",
}
MONTH_NUMBER = {word: number for number, words in _MONTH_WORDS.items() for word in words.split()}
MONTH = r"(?:" + "|".join(sorted((re.escape(w) for w in MONTH_NUMBER), key=len, reverse=True)) + r")\.?"
_YEAR = r"(?:19|20)\d\d"
_NUMERIC = rf"(?:\d{{1,2}}\s?[./]\s?)?(?:0?[1-9]|1[0-2])\s?[./]\s?{_YEAR}"
_WRITTEN = (rf"(?:\d{{1,2}}(?:er|st|nd|rd|th|\.|º)?\s+(?:de\s+|of\s+)?)?{MONTH},?\s*(?:de\s|del\s|of\s|d')?{_YEAR}")
WHEN = rf"(?:{_NUMERIC}|{_YEAR}[-/.](?:0[1-9]|1[0-2])(?!\d)|{_WRITTEN}|{_YEAR})"

# "still today", longest first; several are two words ("ad oggi", "la actualidad") that follow a joining word
_OPEN_WORDS = (
    "present", "today", "current", "now", "ongoing", "to date", "till date", "date", "currently", "till now", "to now",
    "heute", "laufend", "jetzt", "dato", "aktuell", "derzeit", "gegenwart", "gegenwärtig", "heutiger tag", "heutigen tag",
    "à ce jour", "ce jour", "actuellement", "actuel", "aujourd[’']hui", "en cours", "présent", "maintenant", "ce jour",
    "actualidad", "la actualidad", "actualmente", "actual", "la fecha", "hoy", "presente", "el presente", "en curso",
    "la actualidad", "hasta hoy", "al presente",
    "atualidade", "a atualidade", "atualmente", "atual", "atualidade", "o presente", "ao presente", "hoje", "o momento",
    "em curso", "em andamento", "até hoje", "até ao presente", "até à data", "à data",
    "oggi", "ad oggi", "attuale", "attualmente", "in corso", "al presente",
    "heden", "nu", "huidig", "momenteel", "lopend", "tot heden", "tot nu", "nu toe", "actueel", "tot op heden",
    "obecnie", "dziś", "dzisiaj", "teraz", "obecny", "nadal", "aktualnie", "chwili obecnej", "tej pory", "w toku",
    "do dziś", "do dzisiaj", "do teraz", "do chwili obecnej", "do tej pory", "po dziś dzień",
    "idag", "pågående", "nuvarande", "dags dato", "till dags dato", "nuläget", "dagens datum", "i dag", "pågår",
)
OPEN = r"(?:" + "|".join(sorted((w if "[" in w else re.escape(w).replace(r"\ ", r"\s+") for w in set(_OPEN_WORDS)),
                                key=len, reverse=True)) + r")"
SINCE = (r"since|seit|ab|depuis|desde|dès|dal|da|sinds|vanaf|sedan|från|od|a partir de|a partire da|ab dem|"
         r"à partir de|desde el|desde o|desde la|dal giorno")
FROM = SINCE + r"|from|von|vom|de|du|van|des|de la|de l[’']"
JOIN = (r"-|‐|‑|‒|–|—|−|~|→|->|\bto\b|\buntil\b|\btill\b|\bthrough\b|\bthru\b|\bbis\b|\bbis zum\b|\bà\b|\bau\b|"
        r"\bjusqu[’']à\b|\bjusqu[’']au\b|\bjusqu[’']en\b|\bjusqu[’']à\b|\bhasta\b|\bhasta el\b|\bhasta la\b|\ba\b|\bal\b|"
        r"\batté\b|\baté\b|\baté ao\b|\baté à\b|\bfino al\b|\bfino a\b|\bfino ad\b|\btot\b|\btot en met\b|\bt/m\b|\btm\b|"
        r"\bdo\b|\bdo dnia\b|\btill\b|\bfram till\b|\btill och med\b|\btom\b|\bsamt\b")
RANGE = re.compile(
    rf"(?<![\w.])(?:(?:(?:{FROM})\s+)?(?P<start>{WHEN})\s*(?:(?:{JOIN})\s*|,\s*(?={OPEN}(?![\w])))(?P<end>{WHEN}|{OPEN})"
    rf"|(?P<since>{SINCE})\s+(?P<one>{WHEN}))(?![\w])",
    re.I | re.U)
SINGLE = re.compile(rf"(?<![\w.]){WHEN}(?![\w.])", re.I | re.U)
_OPEN_ONLY = re.compile(OPEN, re.I | re.U)
_ISO = re.compile(rf"({_YEAR})\s?[-/.]\s?(0?[1-9]|1[0-2])(?!\d)")
_NUM = re.compile(rf"(?:(\d{{1,2}})\s?[./]\s?)?(0?[1-9]|1[0-2])\s?[./]\s?({_YEAR})")
_WORD = re.compile(MONTH, re.I | re.U)


def is_open(text):
    return bool(_OPEN_ONLY.fullmatch(text.strip()))


def month(value):
    """"03/2021", "1. März 2021", "mars de 2021", "2021-03", "2021" -> "2021-03", "2021-03", "2021-03", "2021-03", "2021"."""
    value = unicodedata.normalize("NFC", value.strip())
    year = re.search(_YEAR, value)
    year = year.group() if year else ""
    iso = _ISO.fullmatch(value)
    if iso:
        return f"{iso.group(1)}-{int(iso.group(2)):02d}"
    numeric = _NUM.fullmatch(value)
    if numeric:
        return f"{numeric.group(3)}-{int(numeric.group(2)):02d}"
    for word in _WORD.finditer(value):
        number = MONTH_NUMBER.get(word.group().rstrip(".").casefold())
        if number:
            return f"{year}-{number:02d}"
    return year
