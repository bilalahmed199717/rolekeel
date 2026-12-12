"""Your preferred places and a radius around them, judged with a small offline gazetteer.

The settings live in area.toml in the workspace: they say where you live, so they are not part of anything a model is
told. No online geocoder is used. The gazetteer (demo_data/places.txt) is from GeoNames, CC BY 4.0, and lists places of
15,000 people or more.

A vacancy is left out only when every place on its location line is known and every one of them is farther away than your
radius. An unknown place, a remote job or an unclear line never excludes anything.
"""
import math
import re
import tomllib
import unicodedata
from functools import lru_cache

from . import storage
from .rules.stated import COUNTRIES
from .schema import WorkspaceError, code, is_country_code
from .workspace import demo_resource

CREDIT = ("GeoNames (CC BY 4.0)", "https://www.geonames.org")
DEFAULT_RADIUS_KM = 50
_SPLIT = re.compile(r"[;|/•\n]|\s[-–—]\s|\bor\b|\boder\b|\band\b|\bund\b|&|\+")
_FILLER = re.compile(r"\([^)]*\)|\b(?:hybrid|on[- ]?site|office|hq|headquarters|greater|metropolitan|metro|area|region|"
                     r"based|near|bei)\b", re.I)
_REMOTE = re.compile(r"\b(?:remote|anywhere|worldwide|home[- ]?(?:office|based))\b", re.I)


_NOT_WORD = re.compile(r"[^\w]+")


def _spelling(name):
    text = str(name).casefold()
    if not text.isascii():  # for plain ASCII the normalisation and the accent strip change nothing
        text = unicodedata.normalize("NFKD", text)
        text = "".join(c for c in text if not unicodedata.combining(c))
    return " ".join(_NOT_WORD.sub(" ", text).split())


_key = lru_cache(maxsize=20000)(_spelling)  # the places of a list of postings repeat; the gazetteer uses _spelling


RANK = {}  # place -> its place in the list by size (0 is the largest), filled with the gazetteer


@lru_cache(maxsize=1)
def _gazetteer():
    """-> {spelling: [(name, country, latitude, longitude)]}, largest place first."""
    found = {}
    for line in demo_resource("places.txt").read_text(encoding="utf-8").splitlines():
        if not line or line.startswith(("#", "!")):
            continue
        name, country, latitude, longitude, others = line.split(";")
        place = (name, country, float(latitude), float(longitude))
        RANK[place] = len(RANK)  # the file lists the largest places first
        for spelling in {_spelling(n) for n in [name, *others.split("|")]}:
            if spelling:
                found.setdefault(spelling, []).append(place)
    return found


@lru_cache(maxsize=1)
def _wide():
    """Names of countries, states and regions. A town may share one, so alone they say nothing about where."""
    lines = demo_resource("places.txt").read_text(encoding="utf-8").splitlines()
    return {_key(line[1:]) for line in lines if line.startswith("!")} | {_key(name) for name in COUNTRIES}


def _country(text):
    word = str(text or "").strip()
    if word.lower() in COUNTRIES:
        return COUNTRIES[word.lower()]
    return code(word) if re.fullmatch(r"[A-Z]{2}", word) and is_country_code(word) else ""


def lookup(name, country=""):
    """-> the places with this name, [(name, country, latitude, longitude)], optionally in one country only."""
    found = _gazetteer().get(_key(name), [])
    return [p for p in found if p[1] == code(country)] if country else list(found)


def _preferred(text):
    """"Town" or "Town, CC" -> the largest place of that name, or None."""
    name, _, rest = str(text).partition(",")
    if rest.strip() and not _country(rest):
        return None
    found = lookup(name, _country(rest))
    return found[0] if found else None


def _describe(places, radius, problem=""):
    resolved, unknown = [], []
    for text in places:
        place = _preferred(text)
        if place:
            resolved.append({"place": text, "name": place[0], "country": place[1], "lat": place[2], "lon": place[3]})
        else:
            unknown.append(text)
    # with a place we cannot locate, "too far from all of them" cannot be known, so nothing is filtered
    return {"places": list(places), "radius_km": radius, "resolved": resolved, "unknown": unknown,
            "active": bool(resolved) and not unknown, "problem": problem}


def _check(places, radius):
    if not (isinstance(places, list) and len(places) <= 20 and all(isinstance(p, str) for p in places)):
        raise WorkspaceError('area.toml: places is a list of at most 20 names, for example ["Lisbon", "Porto, PT"].')
    if isinstance(radius, bool) or not isinstance(radius, int) or not 1 <= radius <= 2000:
        raise WorkspaceError("area.toml: radius_km is a whole number from 1 to 2000.")
    return [p.strip()[:80] for p in places if p.strip()]


def around(places, radius_km=DEFAULT_RADIUS_KM):
    """The same shape as load(), for places given elsewhere (nothing is saved)."""
    return _describe([p.strip() for p in places if p.strip()], radius_km)


def load(ws):
    """-> {"places", "radius_km", "resolved": [{"place", "name", "country", "lat", "lon"}], "unknown", "active",
    "problem"}. A damaged file is reported in "problem" and filters nothing."""
    path = ws.root / "area.toml"
    if not path.is_file():
        return _describe([], DEFAULT_RADIUS_KM)
    try:
        data = tomllib.loads(storage.read_user_text(path))
        if set(data) - {"places", "radius_km"}:
            raise WorkspaceError("area.toml knows only places and radius_km.")
        radius = data.get("radius_km", DEFAULT_RADIUS_KM)
        return _describe(_check(data.get("places", []), radius), radius)
    except (ValueError, OSError, WorkspaceError) as error:
        return _describe([], DEFAULT_RADIUS_KM, f"area.toml is not usable: {error}")


def save(ws, places, radius_km=DEFAULT_RADIUS_KM):
    """Write area.toml (an empty list removes it). -> the same shape as load()."""
    from .forms import toml_value

    places = _check(places, radius_km)
    path = ws.root / "area.toml"
    if not places:
        path.unlink(missing_ok=True)
    else:
        storage.write_text(path, f"places = {toml_value(places)}\nradius_km = {radius_km}\n")
    return load(ws)


def _line_places(job):
    """-> [the candidates of each place the location line names], or None when any of it is not understood."""
    line = str(job.get("location") or "")
    if str(job.get("arrangement") or "").lower() == "remote" or _REMOTE.search(f"{line} {job.get('title', '')}"):
        return None
    stated = code(job.get("country"))
    found = []
    for part in _SPLIT.split(_FILLER.sub(" ", line)):
        segments = [s.strip() for s in part.split(",") if s.strip()]
        if not segments:
            continue
        if _country(segments[0]) or _key(segments[0]) in _wide():
            return None
        country = next((c for c in map(_country, segments[1:]) if c), "") or stated
        here = lookup(segments[0], country)  # no namesake in that country means we do not know the place
        if not here:
            return None
        for segment in segments[1:]:  # "District, City": either may be the nearer one
            if not _country(segment):
                here += lookup(segment, country)
        found.append(here)
    return found or None


def _km(lat1, lon1, lat2, lon2):
    a, b, c, d = map(math.radians, (lat1, lon1, lat2, lon2))
    h = math.sin((c - a) / 2) ** 2 + math.cos(a) * math.cos(c) * math.sin((d - b) / 2) ** 2
    return 2 * 6371 * math.asin(min(1.0, math.sqrt(h)))


def distance_km(job, area):
    """Kilometres from the nearest preferred place to the nearest place the job names, or None when unknown."""
    named = _line_places(job)
    if not named or not area.get("resolved"):
        return None
    return round(min(_km(p["lat"], p["lon"], x[2], x[3]) for p in area["resolved"] for here in named for x in here))


def outside(job, area):
    """Is the job clearly farther than your radius from every preferred place? False whenever there is doubt."""
    if not area.get("active"):
        return False
    far = distance_km(job, area)
    return far is not None and far > area["radius_km"]
