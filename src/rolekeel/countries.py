"""Countries and world regions, in many languages. No country's law is encoded: these are names and lists.

Names come from Unicode CLDR (demo_data/countries.txt, built by scripts/build_countries.py). A region lists members
that are certainly in it (`core`) and members that are arguable (`edge`: is Turkey in "Europe"?). A posting that names
a region includes you only when you are in core; an edge member is a question, never an answer either way.
Your own [regions] in profile.toml always win over a built-in name.
"""
import re
import unicodedata
from functools import lru_cache

from .workspace import demo_resource

_ALIASES = {"UK": "GB", "EL": "GR"}
GROUP_CODES = ("EU", "EZ", "UN")


def _fold(text):
    text = unicodedata.normalize("NFKD", str(text or "").casefold().replace("’", "'"))
    text = "".join(c for c in text if not unicodedata.combining(c))
    return " ".join(re.sub(r"[^\w]+", " ", text).split())


@lru_cache(maxsize=1)
def _data():
    names, by_code, display = {}, {}, {}
    for line in demo_resource("countries.txt").read_text(encoding="utf-8").splitlines():
        if not line or line.startswith("#"):
            continue
        code, *parts = line.split(";")
        by_code[code] = []
        for part in parts:
            if part.startswith("~"):
                spelling = part[1:]
            else:
                lang, _, spelling = part.partition("=")
                display[(code, lang)] = spelling
            by_code[code].append(spelling)
            names.setdefault(_fold(spelling), set()).add(code)
    return names, by_code, display


def all_codes():
    return sorted(_data()[1])


def is_country(code):
    return str(code or "").upper() in _data()[1]


def spellings(code):
    return list(_data()[1].get(str(code).upper(), []))


def name(code, language="en"):
    """The country's name in a language (two letters), English when that language is not known."""
    code = _ALIASES.get(str(code).upper(), str(code).upper())
    shown = _data()[2]
    return shown.get((code, language)) or shown.get((code, "en")) or code


def lookup(text):
    """-> the set of country codes a name or code stands for: {} unknown, one code, or several for a shared name.
    "Germany", "deutschland", "DE", "de" and "UK" all give one code."""
    word = str(text or "").strip().rstrip(".")
    if not word:
        return set()
    names = _data()[0]
    if re.fullmatch(r"[A-Za-z]{2}", word):
        up = _ALIASES.get(word.upper(), word.upper())
        if up in _data()[1] and up not in GROUP_CODES:
            return {up}
    key = _fold(word)
    if key in names:
        return set(names[key])
    key = re.sub(r"^(?:the|der|die|das|le|la|les|el|los|las|o|a|os|as|de|het|il|lo|i|gli|l)\s+", "", key)
    key = re.sub(r"^l'", "", key)
    return set(names.get(key, ()))


def suggest(text, limit=5):
    """Countries whose names begin with, or are close to, what was typed (for a question like "did you mean ...")."""
    import difflib

    key = _fold(text)
    if not key:
        return []
    names = _data()[0]
    starts = [n for n in names if n.startswith(key)]
    close = difflib.get_close_matches(key, list(names), n=limit, cutoff=0.75)
    found = []
    for n in [*sorted(starts, key=len), *close]:
        for c in sorted(names[n]):
            if c not in found:
                found.append(c)
    return found[:limit]


# ---- regions -------------------------------------------------------------------------------------------------------

def _s(text):
    return frozenset(text.split())


_EU = _s("AT BE BG HR CY CZ DK EE FI FR DE GR HU IE IT LV LT LU MT NL PL PT RO SK SI ES SE")
_EEA = _EU | _s("IS LI NO")
_EUROPE_CORE = _EEA | _s("GB CH AD MC SM VA AL BA ME MK RS XK MD UA FO GI IM JE GG")
_AFRICA = _s("DZ AO BJ BW BF BI CM CV CF TD KM CG CD CI DJ EG GQ ER SZ ET GA GM GH GN GW KE LS LR LY MG MW ML MR MU MA "
             "MZ NA NE NG RW ST SN SC SL SO ZA SS SD TZ TG TN UG ZM ZW")
_MIDEAST = _s("AE BH IR IQ IL JO KW LB OM PS QA SA SY YE")
_LATAM = _s("AR BO BR CL CO CR CU DO EC SV GT HN MX NI PA PY PE UY VE PR")
_SEA = _s("BN KH ID LA MY MM PH SG TH TL VN")
_ASIA = _s("AF AM AZ BH BD BT BN KH CN CY GE HK IN ID IR IQ IL JP JO KZ KW KG LA LB MO MY MV MN MM NP KP OM PK PS PH QA "
           "SA SG KR LK SY TW TJ TH TL TR TM AE UZ VN YE")
_OCEANIA = _s("AU NZ FJ PG SB VU WS TO KI FM MH NR PW TV")
_CARIBBEAN = _s("AG BS BB CU DM DO GD HT JM KN LC VC TT PR")
_NAFRICA = _s("DZ EG LY MA TN")

# key -> (names in the main job-market languages, core members, edge members)
REGIONS = {
    "eu": (("eu", "european union", "europäische union", "europaeische union", "union européenne", "unión europea",
            "união europeia", "europese unie", "unione europea", "ue"), _EU, _EUROPE_CORE - _EU),
    "eea": (("eea", "european economic area", "ewr", "eee", "ee", "eer", "see"), _EEA, _EUROPE_CORE - _EEA),
    "europe": (("europe", "european", "europa", "europäisch", "europe", "europeo", "europeu", "europees", "europea", "europeen",
                "européen", "europeos", "europeia", "europese"), _EUROPE_CORE, _s("TR RU BY AM AZ GE KZ")),
    "dach": (("dach", "dach region", "dach-region"), _s("DE AT CH"), _s("LI")),
    "nordics": (("nordics", "nordic", "nordic countries", "scandinavia", "skandinavien", "nordeuropa", "pays nordiques",
                 "países nórdicos", "nordische länder", "noordse landen", "paesi nordici", "países nórdicos"),
                _s("DK FI IS NO SE"), _s("FO AX GL")),
    "benelux": (("benelux",), _s("BE NL LU"), _s("")),
    "baltics": (("baltics", "baltic states", "baltikum", "baltes", "países bálticos", "paesi baltici", "baltische staten"),
                _s("EE LV LT"), _s("")),
    "cee": (("cee", "central and eastern europe", "central eastern europe", "mittel- und osteuropa", "osteuropa",
             "eastern europe", "europe de l'est", "europa del este", "europa oriental", "oost-europa", "europa orientale"),
            _s("PL CZ SK HU RO BG HR SI EE LV LT RS BA ME MK AL XK MD UA"), _s("BY RU")),
    "iberia": (("iberia", "iberian peninsula", "península ibérica", "península ibérica", "ibérica"), _s("ES PT"), _s("AD")),
    "uk&i": (("uk and ireland", "uk & ireland", "uk&i", "uk/ireland", "british isles"), _s("GB IE"), _s("IM JE GG")),
    "emea": (("emea",), _EUROPE_CORE | _AFRICA | _MIDEAST, _s("TR RU BY AM AZ GE KZ")),
    "mena": (("mena", "middle east and north africa", "naher osten und nordafrika", "moyen-orient et afrique du nord"),
             _MIDEAST | _NAFRICA, _s("TR MR DJ SD")),
    "middle east": (("middle east", "mittlerer osten", "naher osten", "moyen-orient", "medio oriente", "oriente medio",
                     "oriente médio", "midden-oosten"), _MIDEAST, _s("TR EG CY")),
    "gcc": (("gcc", "gulf", "gulf states", "gulf cooperation council", "golfstaaten", "pays du golfe", "países del golfo",
             "paesi del golfo", "golfstaten"), _s("BH KW OM QA SA AE"), _s("")),
    "africa": (("africa", "africa", "afrika", "afrique", "áfrica", "africano"), _AFRICA, _s("")),
    "ssa": (("sub-saharan africa", "sub saharan africa", "ssa", "subsahara-afrika", "afrique subsaharienne",
             "áfrica subsahariana"), _AFRICA - _NAFRICA - _s("SD"), _s("SD")),
    "asia": (("asia", "asien", "asie", "asia", "ásia", "azië"), _ASIA, _s("")),
    "apac": (("apac", "asia pacific", "asia-pacific", "asien-pazifik", "asie-pacifique", "asia-pacífico", "ásia-pacífico",
              "azië-pacific", "asia e pacifico", "apj", "apjc"), (_ASIA - _s("AM AZ GE CY TR IR IQ IL JO KW LB OM PS QA SA SY YE AE BH")) | _OCEANIA, _s("")),
    "asean": (("asean", "south east asia", "southeast asia", "sea", "südostasien", "asie du sud-est", "sudeste asiático",
               "sudeste asiático", "zuidoost-azië", "sud-est asiatico"), _SEA, _s("")),
    "south asia": (("south asia", "südasien", "asie du sud", "sur de asia", "sul da ásia", "zuid-azië", "asia meridionale"),
                   _s("AF BD BT IN MV NP PK LK"), _s("")),
    "east asia": (("east asia", "ostasien", "asie de l'est", "asia oriental", "oost-azië", "asia orientale"),
                  _s("CN HK JP KP KR MN MO TW"), _s("")),
    "oceania": (("oceania", "ozeanien", "océanie", "oceanía", "oceânia", "oceanië"), _OCEANIA, _s("")),
    "anz": (("anz", "australia and new zealand", "australasia", "anzac"), _s("AU NZ"), _s("")),
    "north america": (("north america", "nordamerika", "amérique du nord", "américa del norte", "américa do norte",
                       "noord-amerika", "nord america"), _s("US CA"), _s("MX")),
    "latam": (("latam", "latin america", "lateinamerika", "amérique latine", "latinoamérica", "latinoamerica",
               "américa latina", "america latina", "latijns-amerika"), _LATAM, _s("HT")),
    "americas": (("americas", "the americas", "amer", "amerika", "amériques", "américas", "amerika's"),
                 _LATAM | _s("US CA") | _CARIBBEAN, _s("")),
    "caribbean": (("caribbean", "karibik", "caraïbes", "caribe", "caraíbas", "caribisch gebied", "caraibi"), _CARIBBEAN, _s("")),
    "central america": (("central america", "mittelamerika", "amérique centrale", "centroamérica", "américa central",
                         "midden-amerika", "america centrale"), _s("BZ CR SV GT HN NI PA"), _s("MX")),
    "south america": (("south america", "südamerika", "amérique du sud", "sudamérica", "américa do sul", "zuid-amerika",
                       "sud america"), _s("AR BO BR CL CO EC GY PY PE SR UY VE"), _s("GF FK")),
}
# a user's own [regions] entry beats these names; these words are also ordinary words, so only capitals count
SHORT = {"eu", "ue", "ee", "see", "ewr", "eee", "eer", "sea", "amer", "ssa", "apj", "apjc", "gcc", "cee", "anz", "dach"}
WORLDWIDE_WORDS = ("worldwide", "world wide", "global", "globally", "anywhere", "anywhere in the world", "weltweit",
                   "dans le monde entier", "partout dans le monde", "monde entier", "en todo el mundo", "mundial", "todo el mundo",
                   "em todo o mundo", "mundo inteiro", "wereldwijd", "overal ter wereld", "in tutto il mondo", "mondiale")


@lru_cache(maxsize=1)
def _region_names():
    found = {}
    for key, (names, _, _) in REGIONS.items():
        for n in (key, *names):
            found.setdefault(_fold(n), key)
    return found


def region_key(text):
    """-> the built-in region a name stands for ("Europa", "Golfstaaten", "EMEA"), or ""."""
    return _region_names().get(_fold(text), "")


def region_members(key):
    """-> (core, edge) country-code sets of a built-in region."""
    _, core, edge = REGIONS[key]
    return set(core), set(edge)


def is_worldwide(text):
    return _fold(text) in {_fold(w) for w in WORLDWIDE_WORDS}


def resolve_token(token, regions=None):
    """One entry of a country list -> ("country", code) | ("region", key, core, edge) | ("custom", core) |
    ("worldwide",) | ("ambiguous", codes) | ("unknown",). The person's own [regions] come first."""
    word = str(token or "").strip()
    for name, members in (regions or {}).items():
        if _fold(name) == _fold(word):
            return ("custom", {c for x in members for c in (lookup(x) or {str(x).upper()})})
    if is_worldwide(word):
        return ("worldwide",)
    found = lookup(word)
    if len(found) == 1:
        return ("country", next(iter(found)))
    if len(found) > 1:
        return ("ambiguous", found)
    key = region_key(word)
    if key:
        core, edge = region_members(key)
        return ("region", key, core, edge)
    return ("unknown",)


LABELS = {"eu": "the EU", "eea": "the EEA", "europe": "Europe", "emea": "EMEA", "gcc": "the GCC", "asean": "ASEAN",
          "apac": "APAC", "latam": "Latin America", "americas": "the Americas", "dach": "DACH", "nordics": "the Nordics",
          "benelux": "Benelux", "baltics": "the Baltics", "mena": "MENA", "africa": "Africa", "ssa": "Sub-Saharan Africa",
          "asia": "Asia", "cee": "Central and Eastern Europe", "iberia": "Iberia", "uk&i": "the UK and Ireland",
          "middle east": "the Middle East", "south asia": "South Asia", "east asia": "East Asia", "oceania": "Oceania",
          "anz": "Australia and New Zealand", "north america": "North America", "caribbean": "the Caribbean",
          "central america": "Central America", "south america": "South America"}


def describe(members):
    """A set of country codes as short as it can be said: whole regions by name, the rest by country name."""
    rest, labels = set(members), []
    for key in sorted(REGIONS, key=lambda k: -len(REGIONS[k][1])):
        core = set(REGIONS[key][1])
        if core and core <= rest and (len(core) > 2 or core == rest):
            labels.append(LABELS.get(key, key))
            rest -= core
    return ", ".join(labels + sorted(name(c) for c in rest))
