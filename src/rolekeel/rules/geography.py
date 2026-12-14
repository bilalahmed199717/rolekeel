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

from .. import authorisation, countries, places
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
_REGIONS = places._STRICT  # name -> the members certainly in it
_NAMES = {}  # lower-cased name -> the countries it stands for (any of the main job-market languages)
_EDGE = {}   # a region's name -> the members that are arguable
_SHORT = {"amer", "us", "usa", "uk", "uae", "eu", "eea", "ewr", "u.s", "u.k", "ue", "see", "sea", "ssa", "gcc", "cee", "anz",
          "apj", "apjc", "eee", "eer", "mena", "dach"}  # words too: these count only in capitals
# short or common words that are also a country's name in some language: only capitals and a list context would be safe,
# and the frames below give that context, so they stay; a few that are far more often something else do not
_NOT_A_NAME = {"man", "jersey", "guinea", "niger", "georgia", "jordan", "turkey", "chile", "chad", "mali", "peru", "cuba",
               "oman", "iran", "samoa", "tonga", "togo", "laos", "malta", "congo"}
_READING_LANGUAGES = ("en", "de", "fr", "es", "pt", "nl", "it")
for _name, _members in places._STRICT.items():
    _NAMES[_name] = set(_members)
    _EDGE[_name] = set(places._REGIONS[_name]) - set(_members)
for _code in countries.all_codes():
    for _lang in _READING_LANGUAGES:
        _NAMES.setdefault(countries.name(_code, _lang).lower(), set()).add(_code)
for _label, _code in {**COUNTRIES, **_GERMAN}.items():
    _NAMES.setdefault(_label, set()).add(_code)
# these are real countries, so they are kept when written with a capital letter (see the pattern below)
_NAMES = {n: c for n, c in _NAMES.items() if len(n) > 3 or n in _SHORT}
_CAPITAL_ONLY = {n for n in _NAMES if n in _NOT_A_NAME}
_ARTICLES = r"(?:(?i:the|der|die|den|dem|das|le|les|la|el|los|las|het|il|lo|gli)\s+|(?i:l|d)['’])?"
_NAME = "|".join((re.escape(n.upper()) if n in _SHORT else re.escape(n.title()) if n in _CAPITAL_ONLY
                  else f"(?i:{re.escape(n)})") for n in sorted(_NAMES, key=len, reverse=True))
# the wrapper each place pattern has, cut off here (Python 3.11 allows no backslash inside an f-string expression)
_HEAD, _TAIL = len(r"(?<!\w)(?:"), len(r")(?!\w)")
_CITY = "|".join(f"(?i:{p.pattern[_HEAD:-_TAIL]})" for p in places._PATTERNS.values())
# every place the text names is replaced once by a token, so the patterns below stay small however many names there are
_EVERY = re.compile(rf"(?<!\w){_ARTICLES}(?:{_NAME}|{_CITY})(?!\w)")
_SOME_PLACE = re.compile(r"\u27e6\d+\u27e7")
_TOKEN = re.compile(r"\u27e6(\d+)\u27e7")
# words that wrap a place without naming another: "an EU country", "any of the EU countries", "un pays de l'UE",
# "einem EU-Land", "um país da UE". They stand between the places of a list without ending it.
_KIND = (r"(?:countr(?:y|ies)|member\s+states?|states?|nations?|länder|land|staat(?:en)?|mitgliedst(?:aat|aaten)|pays|"
         r"paí[sz]e?s?|paese|paesi|landen|lidstaten?)")
_FILL = (r"(?:(?i:(?:an?|another|any|one|each|every|einem|einer|einen|jedem|jedes|irgendeinem|un|une|uno|una|um|uma|een|elk|"
         r"cualquier|qualquer|qualsiasi|chaque)(?:\s+of)?(?:\s+(?:the|these|those|our))?(?:\s+(?:other|andere[nrms]?|autre|otro|otra|outro|outra|altro|altra|ander))?)\s+"
         rf"(?:(?i:{_KIND})\s+(?:(?i:of|in|within|from|de|du|des|del|da|do|dos|das|dell|d)(?:['’]\s*|\s+)))?)")
_AFTER = rf"(?:(?i:[-\s]{_KIND})(?!\w))?"
# a determiner the mask left
_DET = r"(?:(?i:de|het|la|le|les|el|los|las|il|i|gli|o|a|os|as|den|der|die|das|dem|the)\s+|" + _FILL + r")?"
_ONE = rf"(?:(?i:and|or|and\s+in|or\s+in)\s+)?{_DET}\u27e6\d+\u27e7{_AFTER}"
_SEP = (r"(?:\s*(?:,|/|&|\band/or\b|\bor\b|\band\b|\boder\b|\bund\b|\bsowie\b|\bbzw\.?|\bbeziehungsweise\b|\bou\b|\bet\b|"
        r"\bou\s+bien\b|\bainsi\s+que\b|\by\b|\bo\b|\bu\b|\be\b|\be/ou\b|\bbem\s+como\b|\bassim\s+como\b|\bnonché\b|\boppure\b|"
        r"\bovvero\b|\bof\b|\ben\b|\bevenals\b|\bof\s+wel\b|\basí\s+como\b|\bplus\b|\bas\s+well\s+as\b)\s*"
        r"(?:(?i:in|im|ins|innerhalb(?:\s+von)?|en|el|la|em|au|aux|dans|vanuit|van|de|du|des|no|na|nos|nas|nel|nella|nello|negli|"
        r"nelle|nell['’]|dal|dalla|uit|binnen|bij|aan|within|across|from)(?:\s+|(?<=['’]))){0,2})")
_LIST = rf"(?P<where>{_ONE}(?:{_SEP}{_ONE})*)"


def _mask(text):
    """-> (text with each place replaced by a token, the places in order)"""
    found = []

    def put(match):
        found.append(match.group(0))
        return f"\u27e6{len(found) - 1}\u27e7"

    return _EVERY.sub(put, text), found


def _plain_name(name):
    return re.sub(rf"^{_ARTICLES}", "", name.strip()).strip()


def _countries(where, names, edge=None):
    """The countries of the places a matched list holds (`names` are the places of the masked text)."""
    found = set()
    for number in _TOKEN.findall(where):
        name = _plain_name(names[int(number)])
        low = name.lower().rstrip(".")
        if low in _NAMES:
            found |= _NAMES[low]
            if edge is not None:
                edge |= _EDGE.get(low, set())
        else:
            found |= {c for c, pattern in places._PATTERNS.items() if pattern.search(name)}
    return found


# "the whole of": toda la, toute l', tutta, heel ... in front of a list of places
_ALL = r"(?:(?:toda|todo|toute|tout|tutta|tutto|heel|geheel)\s+)?"


def _rx(*patterns):
    """Patterns in which {L} is a list of places (as tokens). Letter case is ignored."""
    return [re.compile("(?i:" + p.replace("{L}", ")" + _LIST + "(?i:") + ")") for p in patterns]


def _rxx(*patterns):
    """Like `_rx`, for the other languages: the list of places may follow "toda la", "toute l'", "heel" ..."""
    return _rx(*(p.replace("{L}", _ALL + "{L}") for p in patterns))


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
    rf"\b(?:hir(?:e|es|ing)|recruit(?:s|ing)?|accept(?:s|ing)?)\s+(?:people\s+|candidates\s+|applicants\s+)?from\s+anywhere\s+(?:in|within|across)\s+{{L}}",
    rf"\bany\s+(?:country|location|city|place)\s+(?:in|within|across)\s+{{L}}",
    rf"\bremote\b[,;:]?\s+(?:from\s+)?anywhere\s+(?:in|within)\s+{{L}}",
    rf"\bapplications?\s+(?:are\s+)?(?:welcome|accepted|open)\s+from\s+(?:anywhere\s+in\s+)?{{L}}",
    rf"\banyone\s+(?:living\s+|based\s+|located\s+)?(?:in|from|across)\s+{{L}}(?:\s+(?:region|countries))?\s+(?:can|may)\s+apply",
    rf"\bhome[- ]?office\s+(?:in|aus|innerhalb)\s+(?:ganz\s+)?{{L}}\s+(?:möglich|erlaubt|verfügbar)",
    # (the other languages follow in _SCOPE_X)
)
_SCOPE_X = _rxx(
    # French
    rf"\b(?:télétravail|travail\s+(?:à\s+distance|en\s+remote)|à\s+distance|remote)(?:\s+(?:possible|uniquement|seulement|exclusivement|100\s*%))*\s+"
    rf"(?:depuis|en|au|aux|dans|à\s+partir\s+d[eu]s?|partout\s+en|dans\s+toute\s+l[ae]|sur\s+tout)\s+{{L}}",
    rf"\b(?:depuis|de)\s+(?:n['’]importe\s+où\s+(?:en|au|aux|dans)|toute\s+l[ae]|partout\s+(?:en|au|aux|dans))\s+{{L}}",
    # Spanish
    rf"\b(?:trabajo\s+|teletrabajo\s+)?(?:remoto|a\s+distancia|teletrabajo)(?:\s+(?:posible|disponible|solo|solamente|únicamente|"
    rf"exclusivamente|100\s*%))*\s+(?:desde|en|dentro\s+de)\s+{{L}}",
    rf"\bdesde\s+cualquier\s+(?:lugar|parte|punto)\s+(?:de|del|de\s+la)\s+{{L}}",
    rf"\b(?:en|por)\s+(?:toda|todo)\s+{{L}}\s+(?:en\s+remoto|remot[oa])",
    # Portuguese
    rf"\b(?:trabalho\s+remoto|remoto|teletrabalho|home\s*office)(?:\s+(?:possível|disponível|apenas|somente|só|exclusivamente|100\s*%))*\s+"
    rf"(?:em|no|na|nos|nas|dentro\s+d[eoa]s?|a\s+partir\s+d[eoa]s?|para)\s+{{L}}",
    rf"\bde\s+qualquer\s+(?:lugar|parte|ponto)\s+(?:d[eoa]s?|do)\s+{{L}}",
    # Dutch
    rf"\b(?:remote|thuis|op\s+afstand)(?:\s+werken)?(?:\s+(?:kan|is|mogelijk|alleen|uitsluitend|enkel))*\s+(?:vanuit|in|binnen)\s+{{L}}",
    rf"\bvanuit\s+(?:heel|geheel)\s+{{L}}",
    # Italian
    rf"\b(?:lavoro\s+)?(?:da\s+)?(?:remoto|smart\s*working)(?:\s+(?:possibile|disponibile|solo|soltanto|esclusivamente|100\s*%))*\s*"
    rf"(?:da|in|dall['’]|dal|dallo|dalla|dai|dagli|dalle|all['’]interno\s+d[eil]l?['’]?)\s*{{L}}",
    rf"\bda\s+(?:qualsiasi|qualunque)\s+(?:parte|luogo|città)\s+d(?:i|el|ella|ell['’])\s*{{L}}",
)
_SCOPE += _SCOPE_X
_COMPOUND = (("deutschlandweit", {"DE"}), ("österreichweit", {"AT"}), ("schweizweit", {"CH"}),
             ("europaweit", _REGIONS["europe"]), ("eu-weit", _REGIONS["eu"]))
_COMPOUND_REMOTE = re.compile(r"remote|home[- ]?office|mobil\w*\s+arbeit|von zu ?hause", re.I)
_WORLDWIDE = re.compile(
    r"\bwork(?:ing)?\s+(?:remotely\s+)?from\s+anywhere\b(?!\s+(?:in|within)\s+(?!the world))|"
    r"\banywhere\s+in\s+the\s+world\b|\bfrom\s+anywhere\s+on\s+(?:earth|the planet)\b|"
    r"\bremote(?:ly)?\s*[-–—:,(]?\s*(?:worldwide|globally)\b|\b(?:worldwide|globally)[- ]remote\b|\bfully\s+global\s+remote\b|"
    r"\bwe\s+hire\s+(?:globally|worldwide|anywhere)\b|\bwork(?:ing)?\s+from\s+wherever\b|\bhire\s+(?:people\s+)?(?:in|from)\s+any\s+country\b|"
    r"\banywhere\s+(?:across|around)\s+the\s+(?:globe|world)\b|\bweltweit\s+(?:remote|arbeiten)\b|\bremote\s+weltweit\b|"
    r"\bvon\s+überall\s+(?:auf\s+der\s+welt|aus\s+arbeiten)\b|"
    # French, Spanish, Portuguese, Dutch, Italian
    r"\b(?:télétravail|remote|à\s+distance)\s+(?:partout\s+dans\s+le\s+monde|dans\s+le\s+monde\s+entier|depuis\s+n['’]importe\s+(?:où|quel\s+pays))|"
    r"\bdepuis\s+n['’]importe\s+où\s+dans\s+le\s+monde|\bpartout\s+dans\s+le\s+monde\b|\bremote\s+monde\s+entier\b|"
    r"\b(?:remoto|teletrabajo)\s+(?:global|desde\s+cualquier\s+(?:lugar|parte|país)(?:\s+del\s+mundo)?|en\s+todo\s+el\s+mundo)|"
    r"\bdesde\s+cualquier\s+(?:lugar|parte|país)\s+del\s+mundo\b|\bcontratamos\s+en\s+todo\s+el\s+mundo\b|"
    r"\b(?:remoto|home\s*office)\s+(?:global|em\s+qualquer\s+(?:lugar|parte|país)(?:\s+do\s+mundo)?|de\s+qualquer\s+(?:lugar|país)(?:\s+do\s+mundo)?)|"
    r"\bde\s+qualquer\s+(?:lugar|parte|país)\s+do\s+mundo\b|\bem\s+qualquer\s+(?:lugar|parte)\s+do\s+mundo\b|"
    r"\b(?:remote|thuis)(?:\s+werken)?\s+(?:wereldwijd|overal\s+ter\s+wereld|vanuit\s+elk\s+land)|\bvanuit\s+(?:elk\s+land|elke\s+plek)\s+ter\s+wereld\b|"
    r"\bwereldwijd\s+remote\b|\boveral\s+ter\s+wereld\b|"
    r"\b(?:remoto|smart\s*working)\s+(?:globale|da\s+qualsiasi\s+(?:parte|luogo|paese)(?:\s+del\s+mondo)?|in\s+tutto\s+il\s+mondo)|"
    r"\bda\s+qualsiasi\s+(?:parte|luogo|paese)\s+del\s+mondo\b", re.I)
# working abroad for a while is a benefit, not the scope of the job
_FOR_A_WHILE = re.compile(r"\b(?:up\s+to|for)\s+(?:\w+\s+){0,2}?(?:days?|weeks?|months?)\b|\b(?:days?|weeks?)\s+(?:per|a)\s+year\b|"
                          r"\bworkation|\bbis zu\s+\d+\s+(?:tage|wochen)|\b(?:tage|wochen)\s+(?:im|pro)\s+jahr\b|"
                          r"\b(?:jusqu['’]à|hasta|até|tot|fino\s+a)\s+\d+\s+(?:jours|días|dias|dagen|giorni|semaines|semanas|weken|settimane)\b", re.I)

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
    rf"\b(?:sie|du|ihr)\s+(?:müssen|musst|müsst|sollten|solltest|sollt)\s+(?:\w+\s+){{0,2}}?(?:in|im|innerhalb)\s+{{L}}\s+(?:leben|wohnen|ansässig|wohnhaft|ihren?\s+wohnsitz\s+haben|sitzen)",
    rf"\b(?:wohnhaft|ansässig)\s+(?:in|im|innerhalb)\s+{{L}}",
    rf"\bmit\s+(?:wohnsitz|wohnort)\s+(?:in|im|innerhalb)\s+{{L}}",
    rf"\bnur\s+(?:bewerber\w*|bewerbungen|personen|kandidat\w*)(?:[*:_]\w+)?\s+(?:mit\s+(?:wohnsitz|wohnort)\s+)?(?:aus|in)\s+{{L}}",
    rf"\b(?:hiring|recruiting)\s+(?:only\s+)?(?:in|from)\s+{{L}}",
    rf"\bfor\s+(?:candidates|applicants|people|professionals)\s+(?:in|from|across|within)\s+{{L}}",
    rf"\b(?:applicants|candidates|people|professionals)\s+from\s+{{L}}\s+only\b",
    rf"\bonly\s+(?:applicants|candidates|people|professionals)\s+from\s+{{L}}",
    rf"\b(?:ouvert|ouverte|abierto|abierta|aberto|aberta|aperto|aperta)\s+(?:aux?|a|à|a\s+los)\s+(?:candidats|candidatos|candidati|personnes|personas|pessoas|persone)\s+"
    rf"(?:de|du|des|en|au|aux|dans|da|di|do|dos|em|no|na|in|nel|nella)\s+{_ALL}{{L}}",
    rf"\bopen\s+voor\s+(?:kandidaten|sollicitanten|mensen)\s+(?:uit|in|van)\s+{{L}}",
    # French
    rf"\b(?:candidats|personnes|profils)\s+(?:résidant|vivant|habitant|basés?|domiciliés)\s+(?:en|au|aux|dans|à)\s+{{L}}",
    rf"\b(?:vous\s+)?(?:devez|doit|doivent|dois|faut)\s+(?:impérativement\s+)?(?:être\s+)?(?:résider|vivre|habiter|être\s+(?:basé|domicilié|résident|installé)e?s?)\s+"
    rf"(?:en|au|aux|dans|à)\s+{{L}}",
    rf"\brésidents?\s+(?:en|au|aux|de|du|des)\s+{{L}}",
    rf"\b(?:uniquement|exclusivement|seulement)\s+(?:ouvert\s+)?(?:aux?\s+|pour\s+(?:les\s+)?)?(?:candidats|candidatures|personnes|résidents)\s+"
    rf"(?:résidant|basés|vivant|habitant|résidents)\s+(?:en|au|aux|dans|à)\s+{{L}}",
    rf"\b(?:nous\s+)?(?:recrutons|embauchons)\s+(?:uniquement|exclusivement|seulement)\s+(?:en|au|aux|dans)\s+{{L}}",
    rf"\bposte\s+(?:ouvert\s+)?(?:uniquement|exclusivement|seulement)\s+(?:aux?\s+)?(?:résidents|personnes)\s+(?:en|au|aux|de)\s+{{L}}",
    rf"\b(?:candidatos|pessoas)\s+que\s+(?:moram|morem|residem|residam|vivem|vivam)\s+(?:em|no|na|nos|nas)\s+{{L}}",
    # Spanish
    rf"\b(?:debes?|deben|deberás?|deberán|debe\s+usted|es\s+(?:necesario|imprescindible|obligatorio))\s+(?:que\s+)?(?:vivir|residir|estar\s+(?:ubicad[oa]|radicad[oa]|basad[oa]|domiciliad[oa]))\s+en\s+{{L}}",
    rf"\b(?:residir|vivir)\s+en\s+{{L}}\s+(?:es\s+)?(?:obligatorio|imprescindible|requisito)",
    rf"\bresidentes?\s+(?:legales\s+)?en\s+{{L}}",
    rf"\b(?:solo|solamente|únicamente|exclusivamente)\s+(?:para\s+)?(?:candidatos|personas|aspirantes|residentes)\s+(?:residentes\s+|que\s+residan\s+|que\s+vivan\s+)?(?:en|de)\s+{{L}}",
    rf"\b(?:solo|solamente|únicamente|exclusivamente)\s+(?:contratamos|aceptamos)\s+(?:a\s+personas\s+)?(?:en|de|desde)\s+{{L}}",
    # Portuguese
    rf"\b(?:deve|devem|deves|precisa|precisam|precisas|é\s+necessário|é\s+obrigatório)\s+(?:que\s+)?(?:residir|morar|viver|estar\s+(?:baseado|localizado|sediado|domiciliado)|ser\s+residente)\s+(?:em|no|na|nos|nas)\s+{{L}}",
    rf"\bresidentes?\s+(?:legais\s+)?(?:em|no|na|nos|nas)\s+{{L}}",
    rf"\b(?:apenas|somente|só|exclusivamente)\s+(?:para\s+)?(?:candidatos|pessoas|residentes)\s+(?:residentes\s+|que\s+residam\s+|que\s+vivam\s+)?(?:em|no|na|nos|nas)\s+{{L}}",
    rf"\b(?:apenas|somente|só|exclusivamente)\s+(?:contratamos|aceitamos)\s+(?:pessoas\s+)?(?:em|no|na|nos|nas)\s+{{L}}",
    # Dutch
    rf"\b(?:je|u)\s+(?:moet|dient|woont)\s+(?:woonachtig\s+)?(?:te\s+)?(?:wonen\s+)?(?:in|binnen)\s+{{L}}",
    rf"\b(?:moet|moeten|dient|dienen)\s+(?:woonachtig\s+zijn|wonen)\s+in\s+{{L}}",
    rf"\bwoonachtig\s+in\s+{{L}}",
    rf"\b(?:alleen|uitsluitend|enkel)\s+(?:voor\s+)?(?:kandidaten|sollicitanten|mensen|personen|inwoners)\s+(?:die\s+)?(?:woonachtig\s+|wonen\s+)?(?:in|uit|van)\s+{{L}}",
    rf"\b(?:alleen|uitsluitend|enkel)\s+(?:werknemers|mensen|personen)\s+(?:aan\s+te\s+nemen|aannemen)\s+in\s+{{L}}",
    # Italian
    rf"\b(?:devi|deve|devono|è\s+(?:necessario|obbligatorio|richiesto))\s+(?:che\s+)?(?:risiedere|vivere|abitare|essere\s+(?:residente|basato|domiciliato))\s+(?:in|a|nel|nella|negli|nelle)\s+{{L}}",
    rf"\bresidenti?\s+(?:in|nel|nella|negli)\s+{{L}}",
    rf"\b(?:solo|soltanto|esclusivamente)\s+(?:per\s+)?(?:candidati|persone|residenti)\s+(?:residenti\s+|che\s+risiedono\s+|che\s+vivono\s+)?(?:in|nel|nella|negli)\s+{{L}}",
    rf"\b(?:assumiamo|selezioniamo)\s+(?:solo|soltanto|esclusivamente)\s+(?:persone\s+)?(?:in|nel|nella)\s+{{L}}",
)
# a residence noun alone ("Wohnsitz in X") asks something only with a demanding word, or under the requirements
_NOUN = re.compile(r"\b(?:wohnsitz|wohnort|lebensmittelpunkt|residen(?:cy|ce))\b", re.I)

_PERMIT = r"(?:right|authori[sz](?:ed|ation)|permission|eligib(?:le|ility)|permit|entitled|permitted|allowed|able)"
_RIGHT = _rx(
    rf"\b(?:{_MUST}|requires?|you\s+(?:have|hold|possess))\b[^.;]{{0,60}}?\b{_PERMIT}\s+(?:to\s+)?(?:live\s+and\s+)?work\s+"
    rf"(?:(?:full[- ]time|part[- ]time|permanently|legally|remotely)\s+)?in\s+{{L}}",
    rf"\b(?:right|authori[sz]ation|permission|eligibility|permit)\s+to\s+(?:live\s+and\s+)?work\s+in\s+{{L}}",
    rf"\b(?:legally\s+)?(?:eligible|authori[sz]ed|entitled|permitted)\s+to\s+work\s+in\s+{{L}}",
    rf"\b(?:valid\s+)?work\s+(?:permit|authori[sz]ation|visa)\s+(?:for|in)\s+{{L}}",
    rf"\b(?:arbeitserlaubnis|arbeitsberechtigung|arbeitsgenehmigung)\s+(?:für|in)\s+{{L}}",
    # French, Spanish, Portuguese, Dutch, Italian
    rf"\b(?:autorisation|permis|droit)\s+de\s+travail(?:ler)?\s+(?:en|au|aux|dans|pour)\s+{{L}}",
    rf"\b(?:être\s+)?(?:légalement\s+)?autorisé(?:e)?\s+à\s+travailler\s+(?:en|au|aux|dans)\s+{{L}}",
    rf"\b(?:permiso|autorización)\s+de\s+trabajo\s+(?:en|para|válido\s+en)\s+{{L}}",
    rf"\b(?:derecho|autorización)\s+(?:a|para)\s+trabajar\s+(?:legalmente\s+)?en\s+{{L}}",
    rf"\b(?:estar\s+)?(?:legalmente\s+)?autorizad[oa]\s+para\s+trabajar\s+en\s+{{L}}",
    rf"\b(?:autorização|permissão)\s+de\s+(?:trabalho|residência)\s+(?:em|no|na|para)\s+{{L}}",
    rf"\b(?:direito|autorização)\s+(?:a|para)\s+trabalhar\s+(?:legalmente\s+)?(?:em|no|na)\s+{{L}}",
    rf"\b(?:estar\s+)?(?:legalmente\s+)?autorizad[oa]\s+a\s+trabalhar\s+(?:em|no|na)\s+{{L}}",
    rf"\bwerkvergunning\s+(?:voor|in)\s+{{L}}",
    rf"\b(?:recht|toestemming|vergunning)\s+om\s+(?:legaal\s+)?te\s+werken\s+in\s+{{L}}",
    rf"\b(?:wettelijk\s+)?(?:gerechtigd|toegestaan|bevoegd)\s+om\s+te\s+werken\s+in\s+{{L}}",
    rf"\bpermesso\s+di\s+lavoro\s+(?:per|in|nel|nella)\s+{{L}}",
    rf"\b(?:diritto|autorizzazione)\s+(?:di|a)\s+lavorare\s+(?:legalmente\s+)?(?:in|nel|nella)\s+{{L}}",
    rf"\b(?:essere\s+)?(?:legalmente\s+)?autorizzato\s+a\s+lavorare\s+(?:in|nel|nella)\s+{{L}}",
)
_HERE = re.compile(r"\b(?:right|authori[sz](?:ed|ation)|permission|eligib(?:le|ility))\s+to\s+work\s+in\s+(?:this|the)\s+"
                   r"country\b", re.I)
# a work permit asked without naming the country: it is the job's country ("Valid work permit", "South African work permit
# or permanent residence")
_BARE_PERMIT = re.compile(
    r"\b(?:valid|current|appropriate|relevant)\s+(?:[A-Za-z-]+\s+){0,2}?(?:work|working|employment)\s+(?:permit|visa|authori[sz]ation|permission)\b|"
    r"\b(?:work(?:ing)?|employment)\s+(?:permit|visa|authori[sz]ation|permission)s?\s+(?:is\s+|are\s+)?(?:required|needed|necessary|essential|mandatory)\b|"
    r"\b(?:must|need\s+to|should|have\s+to)\s+(?:have|hold|possess|obtain)\s+(?:a\s+|the\s+)?(?:valid\s+)?(?:[A-Za-z-]+\s+){0,2}?"
    r"(?:work(?:ing)?\s+(?:permit|visa)|permanent\s+residen\w+)\b|"
    r"\b[A-Za-z]+\s+work\s+permit\s+or\s+(?:permanent\s+)?residen\w+|"
    r"\b(?:aufenthaltstitel|aufenthaltserlaubnis)\s+(?:mit|und)\s+arbeitserlaubnis\b|\bgültige[rn]?\s+(?:arbeitserlaubnis|aufenthaltstitel)\b", re.I)
# the employer talking about its help, or about the subject, asks nothing
_NOT_ASKED = re.compile(r"\bwe\s+(?:will\s+|can\s+)?(?:help|assist|support|sponsor)\b|\bexperience\s+(?:with|in|of)\b|"
                        r"\bknowledge\s+of\b|\bwir\s+(?:helfen|unterstützen)\b|"
                        r"\bnous\s+(?:vous\s+)?(?:aidons|accompagnons|soutenons)\b|\bnosotros\s+(?:te\s+)?(?:ayudamos|apoyamos)\b|"
                        r"\bnós\s+(?:te\s+)?(?:ajudamos|apoiamos)\b|\bwij\s+(?:helpen|ondersteunen)\b|"
                        r"\bti\s+(?:aiutiamo|supportiamo)\b|\b(?:expérience|experiencia|experiência|ervaring|esperienza)\s+"
                        r"(?:en|de|em|met|con|in)\b", re.I)
_NEGATED = re.compile(r"\b(?:no|not|don't|doesn't|needn't)\b(?:\s+(?:need|have|required|necessary))?(?:\s+(?:to|for))?"
                      r"(?:\s+(?:you|candidates|applicants))?\s+(?:to\s+)?be\b|\bno\s+need\b|\bnot\s+(?:limited|restricted)\s+to\b|"
                      r"\b(?:regardless|irrespective)\s+of\b|\bkein\w*\s+wohnsitz\b|\bmust\s+not\b|"
                      r"\b(?:pas|aucune?)\s+(?:obligatoire|nécessaire|requis|d['’]obligation)|\bsans\s+(?:obligation|condition)\b|"
                      r"\bindépendamment\b|\bno\s+(?:es|hace\s+falta)\s+(?:necesario|obligatorio|requisito)|\bsin\s+(?:importar|necesidad)\b|"
                      r"\bindependientemente\b|\bnão\s+(?:é|se)\s+(?:necessário|obrigatório|exige)|\bindependentemente\b|"
                      r"\bsem\s+(?:necessidade|obrigação)\b|\b(?:niet|geen)\s+(?:nodig|verplicht|vereist)|\bongeacht\b|"
                      r"\bnon\s+(?:è|sono)\s+(?:necessari[oa]|obbligatori[oa]|richiest[oa])|\bindipendentemente\b|"
                      r"\bsenza\s+(?:necessità|obbligo)\b", re.I)
# a wish, an option or a condition in the other languages (English and German are in `common`)
_HEDGE = re.compile(r"\b(?:idéalement|de\s+préférence|souhaité[es]?|souhaitable|serait\s+un\s+plus|un\s+plus|si\s+possible|"
                    r"idealmente|preferiblemente|de\s+preferencia|se\s+valorar[áa]|valorable|deseable|preferencialmente|"
                    r"de\s+preferência|desejável|será\s+valorizado|bij\s+voorkeur|idealiter|een\s+pré|wenselijk|"
                    r"preferibilmente|gradito|auspicabile|sarebbe\s+un\s+plus|sauf|salvo|exceto|tenzij|tranne)\b", re.I)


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
    return not (DOUBT.search(rest) or PREFERRED.search(rest) or _HEDGE.search(rest))


def _from_text(where, names):
    edge = set()
    return _countries(where, names, edge), edge


def _entry(kind, allowed, sentence, plain, edge=()):
    return (kind, WORLD if allowed == WORLD else frozenset(allowed), sentence.strip()[:200], plain, frozenset(edge))


@functools.lru_cache(maxsize=30000)
def _sentence(sentence, wish):
    """-> what one sentence says about scope, residency and right to work. It depends on the sentence and on whether the
    posting only wishes it (a preferred section) and on nothing else, so a sentence that many postings share is read
    once. The entries are immutable."""
    found = []
    add = lambda *args: found.append(_entry(*args))
    negated = _NEGATED.search(sentence)
    if _WORLDWIDE.search(sentence) and not _FOR_A_WHILE.search(sentence) and not negated:
        add("scope", WORLD, sentence, True)
    if negated or _NOT_ASKED.search(sentence) or _PRIVACY.search(sentence):
        return tuple(found)
    low = sentence.lower()
    masked, names = _mask(sentence)
    named_here = _SOME_PLACE.search(masked)
    for word, allowed in _COMPOUND:
        if word in low and _COMPOUND_REMOTE.search(sentence):
            add("scope", allowed, sentence, not PREFERRED.search(sentence))
    for kind, patterns in (("scope", _SCOPE), ("residency", _RESIDENCY), ("right", _RIGHT)) if named_here else ():
        for pattern in patterns:
            match = pattern.search(masked)
            if not match or kind == "scope" and _FOR_A_WHILE.search(sentence):
                continue
            if wish and kind != "scope":
                continue  # a wish restricts nobody
            if kind == "residency" and _ABOUT_PAY.search(sentence):
                continue
            plain = _plain(masked, match.span("where"))
            if kind == "residency" and _NOUN.search(match.group(0)):
                plain = plain and bool(re.search(r"erforderlich|voraus|zwingend|voraussetzung|required|mandatory|"
                                                 r"essential|must|nur\b|ausschließlich|only|obligatoire|requis|"
                                                 r"obligatorio|imprescindible|obrigatório|verplicht|obbligatori", sentence, re.I))
            where = match.group("where")
            # "must live in Hamburg" asks more than the country: whether you are in the town is judged by `compare`
            town = kind == "residency" and not any(_plain_name(names[int(n)]).lower() in _NAMES
                                                   for n in _TOKEN.findall(where))
            here, edge = _from_text(where, names)
            add("town" if town else kind, here, sentence, plain, edge)
            break
    if (_HERE.search(sentence) or _BARE_PERMIT.search(sentence)) and not wish:
        found.append(("right", None, sentence.strip()[:200], _plain(sentence, (0, 0)), frozenset()))
    return tuple(found)


@functools.lru_cache(maxsize=4000)
def _read(title, location, description):
    found = []

    def add(kind, allowed, sentence, plain, edge=()):
        found.append((kind, WORLD if allowed == WORLD else frozenset(allowed), sentence.strip()[:200], plain,
                      frozenset(edge)))

    def from_text(kind, where, names):
        edge = set()
        return _countries(where, names, edge), edge

    # a short line of its own ("Location: Remote - UK") reads like a title: its dash does not end a sentence
    headings = [line.strip() for line in description.splitlines()
                if len(line) <= 80 and re.search(r"\s[-–—]\s", line) and re.search(r"remote|remoto|télétravail|thuis", line, re.I)
                and not _NEGATED.search(line) and not wished(line)]
    for part in (title, location, *headings):
        masked, names = _mask(part)
        for pattern in _SCOPE:
            for match in pattern.finditer(masked):
                here, edge = from_text("scope", match.group("where"), names)
                add("scope", here, part, True, edge)
        if _WORLDWIDE.search(part):
            add("scope", WORLD, part, True)
    parsed = document.parse(description)
    wishes = {s.text for s in parsed if s.section == document.PREFERRED_SECTION}
    for sentence in sentences(_undot(description)):
        wish = wished(sentence) or any(sentence in text or text in sentence for text in wishes)
        found.extend(_sentence(sentence, wish))
    return tuple(dict.fromkeys(found))


def read_full(vacancy):
    return list(_read(str(vacancy.get("title") or ""), str(vacancy.get("location") or ""),
                      str(vacancy.get("description") or "")))


def read(vacancy):
    """-> [(kind, countries | "worldwide" | None for "the job's country", sentence, plain)]; kind is scope, residency,
    town (residency in a named town, given as its country) or right."""
    return [item[:4] for item in read_full(vacancy)]


def scope(vacancy):
    """What the posting says about where applicants may be: WORLD, a set of countries, or None when it does not say."""
    allowed, world = set(), False
    for kind, where, _, _ in read(vacancy):
        if where == WORLD:
            world = True
        elif kind != "right" and where:
            allowed |= where
    return WORLD if world else allowed or None


def _list(members):
    return countries.describe(members)


# the employer hires only where it has an entity, or only in its own country
_ENTITY = re.compile(
    r"\b(?:countries|länder\w*|pays|países|paises|landen|paesi)\s+(?:where|in\s+(?:denen|cui)|où|donde|onde|waar)\s+(?:we|wir|nous|nosotros|nós|wij|noi)?\s*"
    r"(?:have|haben|avons|tenemos|temos|hebben|abbiamo|operate|operieren|sont\s+présents|estamos\s+presentes)\s+(?:an?\s+|eine?n?\s+|une?\s+|una?\s+|uma?\s+|een\s+)?"
    r"(?:legal\s+)?(?:entity|entities|niederlassung|gesellschaft|entité|filiale|entidad|entidade|vestiging|entità|sede|office|büro|bureau|oficina|escritório|ufficio)\b|"
    r"\bemployer\s+of\s+record\b[^.;]{0,60}\b(?:only|nur|limited)\b|"
    r"\bonly\s+hire\s+(?:\w+\s+){0,3}?(?:where|in\s+countries\s+where)\s+we\s+(?:have|operate)", re.I)
_OWN_COUNTRY = re.compile(
    r"\b(?:same\s+country\s+as\s+(?:our|the)\s+(?:office|hq|headquarters|company|team)|"
    r"im\s+selben\s+land\s+wie\s+(?:unser|das)|dans\s+le\s+même\s+pays\s+que\s+(?:notre|le)|"
    r"en\s+el\s+mismo\s+país\s+que\s+(?:nuestra|la)|no\s+mesmo\s+país\s+que\s+(?:a\s+nossa|o)|"
    r"in\s+hetzelfde\s+land\s+als\s+(?:ons|het)|nello\s+stesso\s+paese\s+(?:della|dell['’]))", re.I)


def _employer_limits(vacancy, residence, relocate):
    """-> [(severity, text)]: hiring only where the employer has an entity, or only in its own country."""
    found = []
    text = f"{vacancy.get('title', '')}\n{vacancy.get('description', '')}"
    for sentence in sentences(_undot(text)):
        if _ENTITY.search(sentence) and not _NEGATED.search(sentence):
            found.append(("review", f"The employer hires only where it has an entity; whether that includes "
                                    f"{countries.name(residence) if residence else 'where you live'} is not stated: "
                                    f'"{sentence.strip()[:150]}"'))
        elif _OWN_COUNTRY.search(sentence) and not _NEGATED.search(sentence):
            seat = code(vacancy.get("country")) if is_country_code(vacancy.get("country")) else ""
            clear = seat and residence and seat != residence and relocate == "no" and _plain(sentence, (0, 0))
            found.append(("block" if clear else "review",
                          f"Applicants must live in the employer's country" + (f" ({countries.name(seat)})" if seat else "")
                          + f': "{sentence.strip()[:150]}"'))
    return found


def _item(kind, status, quote, why, fact=""):
    return {"type": kind, "mandatory": True, "status": status, "quote": quote, "why": why, **({"fact": fact} if fact else {})}


def _answers(profile, vacancy):
    """-> {(type, sentence key, employer key): answer} from [[confirmed]]; the same key the typed requirements use."""
    from . import compare

    return {compare.answer_key(a.get("type"), a.get("sentence"), a.get("employer")): str(a.get("answer"))
            for a in profile.get("confirmed", [])}, compare


def findings(vacancy, profile):
    """-> ([(severity, text)], [requirement]) for residency, remote scope and right to work."""
    profile = authorisation.normalise(profile)
    home = profile.get("location", {})
    residence = code(home.get("country"))
    relocate = str(home.get("relocate", "")).lower()
    authorised = {code(c) for c in profile.get("work_authorisation", [])}
    sponsored = {code(c) for c in profile.get("needs_sponsorship", [])}
    text = f"{vacancy.get('title', '')}\n{vacancy.get('description', '')}"
    offered = vacancy.get("sponsorship") == "offered" or re.search(r"\bsponsor", text, re.I) and not re.search(
        r"\b(?:no|not|cannot|unable|without|ohne|sans|sin|sem|zonder|senza)\b[^.;]{0,40}sponsor", text, re.I)
    reasons, items = [], []
    given, compare = _answers(profile, vacancy)

    def emit(severity, kind, status, sentence, why, fact="", short=""):
        """One line for the reasons and one typed row. An open row can be answered; your answer settles that line only."""
        answer = given.get(compare.answer_key(kind, sentence, vacancy.get("company")))
        if status == "unknown" and answer in compare.ANSWERS:
            status, why = compare.ANSWERS[answer]
            severity = {"met": "note", "transferable": "review", "unmet": "block"}[status]
            fact = ""
        item = _item(kind, status, sentence, why, fact)
        if status == "unknown":
            item.update(answerable=True, answers=list(compare.ANSWERS))  # "partly" is shown as "related"
        elif answer in compare.ANSWERS:
            item["answered"] = answer
        reasons.append((severity, f'{why}: "{short}"'))
        items.append(item)

    limits = read(vacancy)
    said = []
    for kind, where, sentence, plain, edge in read_full(vacancy):
        short = sentence[:150]
        if where == WORLD:
            continue
        # the same statement twice ("Remote (UK or EU only)" in the title and "Location: Remote (UK or EU only)"): once
        shown = compare.sentence_key(sentence)
        if any(k == kind and w == where and (shown in q or q in shown) for k, w, q in said):
            continue
        said.append((kind, where, shown))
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
            fact = "work_authorisation" if status == "unknown" and not (authorised or sponsored) else ""
            emit(severity, "authorisation", status, sentence, why, fact, short)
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
        if residence in edge:  # a region whose borders are arguable ("Europe", "EMEA"): never a block
            why = f"Whether {countries.name(residence)} counts as part of {named} is not clear"
            emit("review", "residence", "unknown", sentence, why, "", short)
            continue
        # a second sentence that does include you means the posting offers a choice: yours to read
        elsewise = any(w == WORLD or k != "right" and w and residence in w for k, w, _, _ in limits)
        if residence and relocate == "no" and plain and not elsewise:
            why = f"Applicants must be in {named}; you live in {residence} and will not relocate"
            reasons.append(("block", f'{why}: "{short}"'))
            items.append(_item("residence", "unmet", sentence, why))
        else:
            why = f"Applicants are expected to be in {named}" + ("" if residence else "; add [location] country")
            emit("review", "residence", "unknown", sentence, why, "" if residence else "location.country", short)
    reasons += _employer_limits(vacancy, residence, relocate)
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
    edges = {sentence: edge for _, _, sentence, _, edge in read_full(vacancy)}
    stated = [(where, sentence, plain) for kind, where, sentence, plain in limits if kind != "right" and where]
    if any((where | edges.get(sentence, frozenset())) & wanted for where, sentence, _ in stated):
        return ""
    for where, sentence, plain in stated:
        if plain:
            return f'Limited to {_list(where)}: "{sentence[:150]}"'
    remote = vacancy.get("remote_countries")
    if remote:
        from ..location import expand

        members, unknown, world = expand(remote, {})
        if world or unknown or members & wanted:
            return ""
        return f"Remote only from {_list(members)}, as the source records it."
    for kind, where, sentence, plain in limits:
        if kind == "right" and where and plain and not where & wanted:
            return f'Asks the right to work in {_list(where)}: "{sentence[:150]}"'
    line = str(vacancy.get("location") or "")
    if places.partly_read(line):
        return ""
    named = places.named(line) or places.restriction(line)  # a line of regions only ("LATAM, Canada, USA")
    if is_country_code(vacancy.get("country")):
        named.add(code(vacancy["country"]))
    # a region on the location line ("Remote, Europe") may hold your country
    if not named or named & wanted or any(places.included(line, c) for c in wanted) or places._EVERYWHERE.search(line):
        return ""
    return (f'Listed in {_list(named)}{f" ({line[:60]})" if line else ""} and the posting does not say it may be done '
            "from the countries you search.")
