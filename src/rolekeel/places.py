"""Which countries a listing's location line names, so that postings clearly elsewhere need not be imported.

Deliberately cautious: anything not recognised, a region ("Europe", "EMEA") or "anywhere" counts as unknown, and unknown
is kept. A name used in several countries counts for all of them.
"""
import re
import urllib.parse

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
_US_STATES = set("AL AK AZ AR CA CO CT FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH "
                 "OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY DC DE".split())
_SUFFIX = re.compile(r",\s*([A-Z]{2})(?![\w-])")
_OPEN_ENDED = re.compile(r"\b(europe|european|emea|apac|latam|americas|amer|dach|benelux|nordics|eu|global|worldwide|anywhere|"
                         r"international|multiple|various)\b", re.I)
_FILLER = re.compile(r"\b(remote|home|hybrid|on[- ]?site|office|hq|headquarters|greater|metro|area|only|based)\b|[^\w]+", re.I)


def _in_part(part):
    found = {c for name, c in COUNTRIES.items() if re.search(rf"(?<!\w){re.escape(name)}(?!\w)", part, re.I)}
    found |= {country for country, pattern in _PATTERNS.items() if pattern.search(part)}
    for suffix in _SUFFIX.findall(part):
        if suffix in _US_STATES:
            town = {c for c, pattern in _PATTERNS.items() if pattern.search(part)}
            if town and suffix not in town:  # "Berlin, CT" or "Hanover, MA" is the American town
                found -= town
            elif suffix in COUNTRIES.values():
                found.add(suffix)  # "Berlin, DE" is Germany, "Dover, DE" is Delaware: keep both readings
            found.add("US")
        elif found:
            found.add(code(suffix))
    return found


def named(text):
    """-> the countries a location line names, or an empty set when any part of it is not understood."""
    found = set()
    for part in re.split(r"[;|/•\n]|\bor\b|\band\b|\boder\b|&", str(text or "")):
        if _OPEN_ENDED.search(part):
            return set()
        here = _in_part(part)
        if not here and _FILLER.sub("", part):
            return set()
        found |= here
    return found


_EU = "AT BE BG HR CY CZ DK EE FI FR DE GR HU IE IT LV LT LU MT NL PL PT RO SK SI ES SE".split()
_EUROPE = {*_EU, "GB", "CH", "NO", "IS", "LI", "RS", "UA", "AL", "BA", "ME", "MK", "MD", "TR"}
_REGIONS = {
    # read generously ("EU" as all of Europe): the only use is to exclude people who are clearly far outside
    "europe": _EUROPE, "european union": _EUROPE, "eu": _EUROPE, "dach": {"DE", "AT", "CH"},
    "emea": _EUROPE | set("AE SA IL EG ZA NG KE MA TN JO QA KW BH OM GH".split()),
    "apac": set("IN CN JP KR SG AU NZ HK TW TH ID MY PH VN PK BD LK".split()),
    "latam": (latam := set("AR BR CL CO MX PE UY EC CR PA DO GT BO PY VE HN NI SV".split())),
    "latin america": latam, "north america": {"US", "CA", "MX"},
    "americas": {"US", "CA", *latam}, "amer": {"US", "CA", *latam},
    "nordics": {"DK", "FI", "IS", "NO", "SE"}, "benelux": {"BE", "NL", "LU"},
}
_REGION = re.compile(r"(?<!\w)(" + "|".join(_REGIONS) + r")(?!\w)", re.I)


def restriction(text):
    """-> the countries a remote posting's location line limits it to, or an empty set when it does not clearly say."""
    line = str(text or "")
    regions = [r.lower() for r in _REGION.findall(line)]
    rest = _REGION.sub(" ", line)
    if _OPEN_ENDED.search(rest):  # "worldwide", "anywhere", a region not listed here
        return set()
    found = set().union(*(_REGIONS[r] for r in regions)) if regions else set()
    if _FILLER.sub("", rest):
        others = named(rest)
        if not others:
            return set()
        found |= others
    return found


_STRICT = {**_REGIONS, "eu": set(_EU), "european union": set(_EU), "european": _EUROPE}
_STRICT_REGION = re.compile(r"(?<!\w)(" + "|".join(sorted(_STRICT, key=len, reverse=True)) + r")(?!\w)", re.I)
_EVERYWHERE = re.compile(r"\b(?:worldwide|anywhere in the world|global(?:ly)?)\b", re.I)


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
    if not wanted:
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
    """"Germany", "de" or "UK" -> the two-letter code; anything else is returned upper-cased, to be refused."""
    word = str(text or "").strip()
    return COUNTRIES.get(word.lower().rstrip("."), code(word))
