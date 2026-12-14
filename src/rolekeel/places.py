"""Which countries a listing's location line names, so that postings clearly elsewhere need not be imported.

Deliberately cautious: anything not recognised, a region ("Europe", "EMEA") or "anywhere" counts as unknown, and unknown
is kept. A name used in several countries counts for all of them; `resolve` says which readings there are and what
evidence settled it, and `question` turns several readings into a question that names them.
Places come from the bundled GeoNames list (area.py), country names from CLDR (countries.py), states from subdivisions.py.
"""
import re
import urllib.parse

from . import area, countries, subdivisions
from .rules.stated import COUNTRIES
from .schema import code

_CITIES = {
    "DE": "berlin|munich|münchen|muenchen|hamburg|cologne|köln|koeln|frankfurt|stuttgart|düsseldorf|dusseldorf|duesseldorf|"
          "leipzig|dresden|hannover|hanover|nuremberg|nürnberg|nuernberg|bremen|essen|dortmund|duisburg|bochum|bonn|"
          "mannheim|karlsruhe|heidelberg|freiburg|münster|muenster|aachen|augsburg|jena|erfurt|magdeburg|potsdam|"
          "wiesbaden|mainz|kiel|rostock|chemnitz|braunschweig|kassel|darmstadt|erlangen|regensburg|ulm|wolfsburg|"
          "ingolstadt|paderborn|bielefeld|walldorf|saarbrücken|würzburg|konstanz|göttingen",
    "AT": "vienna|wien|graz|linz|salzburg|innsbruck", "CH": "zurich|zürich|geneva|basel|bern|lausanne|zug",
    "NL": "amsterdam|rotterdam|utrecht|eindhoven|the hague|delft", "BE": "brussels|antwerp|ghent",
    "FR": "paris|lyon|toulouse|nantes|lille|grenoble", "ES": "madrid|barcelona|valencia|málaga|malaga|seville",
    "PT": "lisbon|porto", "IT": "milan|rome|turin|bologna", "PL": "warsaw|krakow|kraków|wroclaw|wrocław|gdansk|poznan",
    "CZ": "prague|brno", "SE": "stockholm|gothenburg|malmö|malmo", "DK": "copenhagen|aarhus", "NO": "oslo",
    "FI": "helsinki|espoo", "EE": "tallinn|tartu", "LT": "vilnius|kaunas", "LV": "riga", "RO": "bucharest|cluj",
    "BG": "sofia", "HU": "budapest", "GR": "athens|thessaloniki", "RS": "belgrade", "UA": "kyiv", "TR": "istanbul|ankara",
    "GB": "london|edinburgh|glasgow|bristol|leeds|oxford|belfast|cambridge|manchester|birmingham",
    "IE": "dublin|cork|galway",
    "US": "new york|nyc|san francisco|seattle|boston|austin|chicago|los angeles|denver|atlanta|washington|san jose|"
          "palo alto|mountain view|sunnyvale|menlo park|miami|dallas|houston|portland|philadelphia|san diego|cambridge|"
          "manchester|birmingham|bay area",
    "CA": "toronto|montreal|ottawa|vancouver|waterloo",
    "IN": "bangalore|bengaluru|mumbai|delhi|hyderabad|pune|chennai|gurgaon|gurugram|noida",
    "PK": "karachi|lahore|islamabad", "JP": "tokyo|osaka", "KR": "seoul", "CN": "shanghai|beijing|shenzhen",
    "TW": "taipei", "TH": "bangkok", "ID": "jakarta", "PH": "manila", "MY": "kuala lumpur", "VN": "hanoi|ho chi minh",
    "AE": "dubai|abu dhabi", "SA": "riyadh", "IL": "tel aviv", "AU": "sydney|melbourne|brisbane|perth",
    "NZ": "auckland|wellington", "BR": "são paulo|sao paulo|rio de janeiro", "MX": "mexico city|guadalajara",
    "AR": "buenos aires", "CO": "bogota|bogotá|medellin|medellín", "CL": "santiago", "ZA": "cape town|johannesburg",
    "KE": "nairobi", "NG": "lagos", "EG": "cairo",
}
_PATTERNS = {country: re.compile(rf"(?<!\w)(?:{names})(?!\w)", re.I) for country, names in _CITIES.items()}
_OPEN_ENDED = re.compile(r"\b(europe|european|emea|apac|latam|americas|amer|dach|benelux|nordics|eu|global|worldwide|anywhere|"
                         r"international|multiple|various|weltweit|nationwide|bundesweit)\b", re.I)
_FILLER = re.compile(r"\b(remote|home|hybrid|on[- ]?site|office|hq|headquarters|greater|metro|metropolitan|area|only|based|"
                     r"region|city|télétravail|teletrabajo|remoto|telewerken|thuiswerken|homeoffice)\b|[^\w]+", re.I)
_SPLIT = re.compile(r"[;|/•\n]|\bor\b|\band\b|\boder\b|\bund\b|\bou\b|\bet\b|&|\+")
# words of the gazetteer that are not places in a location line
_NOT_PLACES = {"central", "mobile", "apac", "international", "field", "flexible", "mitte", "other", "various"}


# "DE-Berlin", "IN-Bengaluru", "US-SF-HQ": the country code employer job boards put in front
_PREFIXED = re.compile(r"^\s*([A-Z]{2})-([A-Z]\S*(?:[ -][^,]*)?)")
_POSTCODE = re.compile(r"^(?:[A-Z]{1,2}-)?\d{4,6}\s+(?=\D)")


def _rearranged(segments):
    """A street address ("Hauptstr. 7, 10249 Berlin"): the town is the last part, its postcode aside."""
    if len(segments) > 1 and re.search(r"\d", segments[0]):
        town = _POSTCODE.sub("", segments[-1])
        if not re.search(r"\d", town) and area.lookup(town):
            return [town]
    return segments


def _clean(part):
    """The part without words that are no place ("Remote", "Hybrid", "Greater ... Area")."""
    return re.sub(r"\b(?:remote|hybrid|on[- ]?site|office|hq|headquarters|greater|metro|metropolitan|area|only|based|region|"
                  r"homeoffice|home[- ]?office|télétravail|teletrabajo|remoto|telewerken|büro|oficina|bureau|ufficio|kontor|"
                  r"escritório|biuro|ncr)\b", " ", part, flags=re.I)


def _segments(part):
    text = re.sub(r"\(([^)]*)\)", r",\1,", _clean(part))
    return [s.strip(" .") for s in re.split(r",|\s[-–—]\s", text) if s.strip(" .")]


DOMINANT = 8  # a place this many times higher in the list of largest places than the next of its name leads it


def _label(found):
    return countries.name(found)


def resolve_part(part, recorded=""):
    """One place of a location line. -> {"text", "status": resolved | ambiguous | conflict | unknown,
    "countries": [codes, the likeliest first], "evidence": how it was settled, "place": the town name}."""
    result = {"text": part.strip(), "status": "unknown", "countries": [], "evidence": "", "place": "", "also": [],
              "known_in": []}
    prefixed = _PREFIXED.match(part)
    if prefixed and countries.lookup(prefixed[1]) == {prefixed[1]}:
        town = next(iter(_segments(prefixed[2])), "")
        found = {r[1] for r in area.lookup(town)} if town else set()
        # "CA-San Francisco" is California, not Canada: a code that is also a state needs the town to be in the country
        if prefixed[1] in found or not found and not subdivisions.read(prefixed[1]):
            result.update(status="resolved", countries=[prefixed[1]], evidence="the country code in front", place=town or prefixed[1])
            return result
    segments = _rearranged(_segments(part))
    if not segments:
        return result
    head, rest = segments[0], segments[1:]
    result["place"] = head
    rows = [] if head.casefold() in _NOT_PLACES and not rest else area.lookup(head)
    place_countries = list(dict.fromkeys(r[1] for r in rows))
    result["known_in"] = list(place_countries)
    largest = {c: min(area.RANK[r] for r in rows if r[1] == c) for c in place_countries}
    as_country = countries.lookup(head)
    # "India, Hyderabad": the country first, then a town in it, and no second country
    if as_country and len(as_country) == 1 and rest and not any(countries.lookup(s) for s in rest) \
            and as_country <= {r[1] for r in area.lookup(rest[0])}:
        result.update(status="resolved", countries=sorted(as_country), evidence="the country named", place=rest[0])
        return result
    if as_country and (not place_countries or set(place_countries) <= as_country) and not rest:
        result.update(status="resolved" if len(as_country) == 1 else "ambiguous", countries=sorted(as_country),
                      evidence="the country named")
        return result
    # evidence: every later part that is a country, a state or a province; later parts not understood are ignored
    allowed, evidence, exact = None, "", False
    for segment in rest:
        readings = {(c, "") for c in countries.lookup(segment)} | set(subdivisions.read(segment))
        if not readings:
            continue
        here = {c for c, _ in readings}
        both = [c for c in here if c in place_countries]
        # "DE" is Germany and Delaware: the town decides, the state reading stays in `also` (a town in a state that is
        # also a country code, "Hanover, MA", is the state's)
        if both and not any(a for c, a in readings if c in both):
            result["also"] += [c for c, a in readings if a and c not in both]
        # a reading under which the town exists beats one under which it does not ("Dover, DE" is Delaware)
        states = {c for c, a in readings if a}
        if both:
            use = set(both)
        elif place_countries and states:  # a town known elsewhere is not "in" a country code: it is a state ("Hanover, MA")
            use = states
        else:
            use = here
        allowed = use if allowed is None else allowed & use
        evidence = f'"{segment}"'
        exact = exact or any(a for _, a in readings)
    if recorded:
        wanted = {code(recorded)}
        allowed = wanted if allowed is None else allowed & wanted
        evidence = evidence or "the recorded country"
        if not allowed:
            result.update(status="conflict", countries=sorted(set(place_countries) or wanted),
                          evidence="the recorded country and the location line disagree")
            return result
    if allowed:
        order = [c for c in place_countries if c in allowed] + sorted(allowed - set(place_countries))
        result.update(status="resolved" if len(order) == 1 else "ambiguous", countries=order,
                      evidence=f"{evidence} is given" if len(order) == 1 else f"{evidence} fits more than one country")
        return result
    if place_countries:
        place_countries.sort(key=largest.get)
        if len(place_countries) == 1:
            result.update(status="resolved", countries=place_countries, evidence="the only place of this name")
        elif largest[place_countries[1]] >= DOMINANT * max(largest[place_countries[0]], 1):
            # by far the largest of its name ("London"): enough to confirm, never to exclude
            result.update(status="likely", countries=place_countries, evidence="by far the largest place of this name")
        else:
            result.update(status="ambiguous", countries=place_countries, evidence="the name is shared by several countries")
    return result


def resolve(line, recorded=""):
    """-> the places a location line names, each from `resolve_part`; parts that are only filler are dropped."""
    found = []
    for part in _SPLIT.split(str(line or "")):
        if _OPEN_ENDED.search(part) and not re.search(r"\w", _OPEN_ENDED.sub("", part)):
            continue
        one = resolve_part(part, recorded)
        if one["place"]:
            found.append(one)
    return found


def assess(line, recorded="", profile=None):
    """-> (severity, text) about a location line whose country is not recorded, or None when it is plain. A name shared by
    several countries gives a question that names them when one is a country of yours, else the statement that none of
    them is; a state or country in the line, or the recorded country, settles it."""
    profile = profile or {}
    mine = {code(c) for c in profile.get("work_authorisation", [])} | {code(profile.get("location", {}).get("country"))}
    mine.discard("")
    for one in resolve(line, recorded):
        if one["status"] == "conflict":
            return ("review", f'The location "{one["text"]}" does not fit the recorded country; correct the country or '
                              "the location of this vacancy.")
        if one["status"] != "ambiguous":
            continue
        names = [_label(c) for c in one["countries"]]
        listed = (", ".join(names[:-1]) + f" or {names[-1]}") if len(names) > 1 else names[0]
        yours = [c for c in one["countries"] if c in mine]
        if not yours:
            return ("review", f'"{one["place"]}" is a place name used in {listed}, and your profile confirms work in none '
                              "of them.")
        return ("review", f'Which "{one["place"]}" is it: {listed}? You may work in {_label(yours[0])}. Add the country or '
                          "the state to the vacancy's location, or set its country.")
    return None


def partly_read(text):
    """A list of countries with an item not understood: it may be your own place, so it never excludes a job."""
    return bool(_country_list(text)) and not _country_list(text, whole=True)


def _country_list(text, whole=False):
    """-> the countries of a line that lists them ("Canada, France, UK, USA", or a hundred of them), else an empty set.
    A list is three countries or more with hardly anything else in it; "town, state, country" is not one. A line that
    also names a region is not answered here: "APAC, Canada, USA" allows more than its countries."""
    items = [item.strip() for item in re.split(r"[,;|/•]", _clean(str(text or ""))) if item.strip()]
    if any(_OPEN_ENDED.search(item) for item in items):
        return set()  # "..., Worldwide" or "... and more" allows more than the countries named
    found = set()
    for item in items:
        known = countries.lookup(item)
        if len(known) == 1 and (len(item) > 3 or item.upper() in ("UK", "US", "USA", "UAE")):
            found |= known
        elif whole or _REGION.fullmatch(item):
            return set()
    return found if len(found) >= 3 and len(found) >= 0.8 * len(items) else set()


def named(text):
    """-> the countries a location line names, or an empty set when any part of it is not understood."""
    listed = _country_list(text)
    if listed:
        return listed
    found = set()
    for part in _SPLIT.split(str(text or "")):
        if _OPEN_ENDED.search(part):
            return set()
        if not re.search(r"\w", _FILLER.sub("", part)):
            continue  # only filler ("Remote", "Hybrid")
        one = resolve_part(part)
        if not one["countries"]:
            return set()
        found |= set(one["countries"]) | set(one["also"])
    return found


# ---- regions: built-in lists live in countries.py; strict = certainly in, generous = possibly in ----
_REGIONS, _STRICT = {}, {}
for _key, (_names, _core, _edge) in countries.REGIONS.items():
    for _name in (_key, *_names):
        _REGIONS.setdefault(_name.lower(), set(_core) | set(_edge))
        _STRICT.setdefault(_name.lower(), set(_core))
_REGION = re.compile(r"(?<!\w)(" + "|".join(re.escape(n) for n in sorted(_REGIONS, key=len, reverse=True)) + r")(?!\w)", re.I)


def restriction(text):
    """-> the countries a remote posting's location line limits it to, or an empty set when it does not clearly say."""
    line = str(text or "")
    regions = [r.lower() for r in _REGION.findall(line)]
    rest = _REGION.sub(" ", line)
    if _OPEN_ENDED.search(re.sub(_REGION, " ", rest)):  # "worldwide", "anywhere"
        return set()
    found = set().union(*(_REGIONS[r] for r in regions)) if regions else set()
    if _FILLER.sub("", rest):
        others = set() if partly_read(rest) else named(rest)
        if not others:
            return set()
        found |= others
    return found


_STRICT_REGION = _REGION
_EVERYWHERE = re.compile(r"\b(?:worldwide|anywhere in the world|global(?:ly)?|weltweit|dans le monde entier|en todo el mundo|"
                         r"em todo o mundo|wereldwijd|in tutto il mondo)\b", re.I)


def included(text, country):
    """Does this wording name a region that certainly contains the country? ("EU" means members only.)"""
    if not country:
        return False
    return any(country in _STRICT[r.lower()] for r in _STRICT_REGION.findall(str(text or "")))


def names_region(text):
    """Does a text name a region ("Europe", "EMEA", "worldwide") rather than only countries?"""
    return bool(_STRICT_REGION.search(str(text or "")) or _EVERYWHERE.search(str(text or "")))


def remote_includes(line, country):
    """Does a remote posting's location line certainly allow this country: it says worldwide."""
    return bool(country) and bool(_EVERYWHERE.search(str(line or "")))


def searched(profile):
    """-> the countries you want postings from, or an empty set when you did not say (or said anywhere)."""
    from .location import expand  # it uses this module

    chosen = profile.get("search", {}).get("countries", [])
    countries, _, worldwide = expand(chosen, profile.get("regions", {}))
    if worldwide or not countries:
        return set()
    countries.add(code(profile.get("location", {}).get("country")))
    countries |= {code(c) for c in profile.get("work_authorisation", [])}
    countries.discard("")
    return countries


def outside(job, wanted):
    """Is this posting clearly located outside the countries you search? False whenever there is doubt."""
    if not wanted or partly_read(job.get("location")):
        return False
    found = named(job.get("location"))
    # a remote posting's country field is often the employer's seat, not where you must be
    if str(job.get("arrangement") or "").lower() != "remote" and job.get("country"):
        found.add(code(job["country"]))
    return bool(found) and not found & wanted


# Arbeitnow names no country, but a posting says where it was published: the address of its national site, or its own
# line "Find more English Speaking Jobs in United Kingdom on Arbeitnow". arbeitnow.com says nothing either way.
_ARBEITNOW_SITES = {"arbeitnow.co.uk": "GB", "arbeitnow.nl": "NL", "arbeitnow.ch": "CH",
                    "arbeitnow.fr": "FR"}
_ARBEITNOW_LINE = re.compile(r"\bJobs in (?:the )?([A-Z][A-Za-z ]{2,30}?) on Arbeitnow\b")


def with_source_country(job):
    """The job with the country its source shows, where it records none. Unchanged when the source shows none, or when
    what it shows disagrees with itself or with the countries the location line names."""
    if job.get("country"):
        return job
    try:
        host = (urllib.parse.urlsplit(str(job.get("url") or "")).hostname or "").removeprefix("www.")
    except ValueError:
        return job
    if host != "arbeitnow.com" and host not in _ARBEITNOW_SITES:
        return job
    shown = {_ARBEITNOW_SITES.get(host)}
    shown |= {COUNTRIES.get(name.lower()) for name in _ARBEITNOW_LINE.findall(str(job.get("description") or ""))}
    shown.discard(None)
    here = named(job.get("location"))
    if len(shown) != 1 or here and not shown & here:
        return job
    return {**job, "country": shown.pop()}


def country_code(text):
    """A name in any language, or a code ("Germany", "Deutschland", "de", "UK") -> the two-letter code. A name that fits
    two countries, or none, is returned upper-cased so that it is refused with a question (see `country_problem`)."""
    word = str(text or "").strip()
    found = countries.lookup(word)
    return next(iter(found)) if len(found) == 1 else COUNTRIES.get(word.lower().rstrip("."), code(word))


def country_problem(text):
    """-> why a country entry is not usable, with what it may have meant, or "" when it names one country."""
    word = str(text or "").strip()
    found = countries.lookup(word)
    if len(found) == 1:
        return ""
    if found:
        return f'"{word}" fits more than one country ({", ".join(countries.name(c) for c in sorted(found))}). Which one?'
    near = [f"{countries.name(c)} ({c})" for c in countries.suggest(word)]
    return f'"{word}" is not a country I know.' + (f' Did you mean {", ".join(near)}?' if near else "")
