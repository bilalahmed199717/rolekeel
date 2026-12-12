"""A vacancy from something you already have: pasted text, a saved page, or one page address you open yourself.

Nothing is crawled and no account is used. A page is read for schema.org JobPosting data (the JSON-LD many employers
and boards publish, which Google's job search reads too); without it the visible text is taken and you complete what
is missing. A page address is fetched only over https, once, and only when the site's robots.txt allows it. Pasting the
text or saving the page yourself needs no request at all and is always the safer way.
"""
import html as html_lib
import ipaddress
import json
import re
import urllib.parse

from . import boards, places
from .schema import WorkspaceError

_SCRIPT = re.compile(r"<script\b[^>]*type\s*=\s*[\"']?application/ld\+json[\"']?[^>]*>(.*?)</script>", re.I | re.S)
_NOISE = re.compile(r"<(script|style|noscript|svg|head|nav|footer|form)\b.*?</\1\s*>", re.I | re.S)
_ARRANGEMENT = {"TELECOMMUTE": "remote"}
_PERIOD = {"YEAR": "year", "MONTH": "month", "HOUR": "hour", "WEEK": "week", "DAY": "day"}
# the labels a pasted posting puts in front of a field, in the seven languages Rolekeel writes documents in
_LABELS = (("company", r"company|company name|employer|organi[sz]ation|hiring organi[sz]ation|hiring company|"
                       r"firma|arbeitgeber|unternehmen|empresa|empleador|empresa contratante|empregador|organiza[cç][aã]o|"
                       r"entreprise|soci[eé]t[eé]|employeur|organisme|azienda|societ[aà]|datore di lavoro|ente|"
                       r"bedrijf|werkgever|organisatie"),
           ("title", r"job title|position title|position|role|title|vacancy|stelle|stellenbezeichnung|stellentitel|titel|"
                     r"berufsbezeichnung|puesto|cargo|t[ií]tulo|t[ií]tulo del puesto|vaga|poste|intitul[eé](?: du poste)?|"
                     r"titre(?: du poste)?|posizione|ruolo|funzione|functie|functietitel|vacature"),
           ("location", r"job location|work location|workplace|location|place of work|place|city|standort|ort|arbeitsort|"
                        r"einsatzort|dienstort|ubicaci[oó]n|lugar de trabajo|lugar|ciudad|localiza[cç][aã]o|localidade|"
                        r"local de trabalho|local|cidade|lieu de travail|lieu|localisation|ville|sede|luogo di lavoro|luogo|"
                        r"citt[aà]|locatie|werklocatie|werkplek|plaats|standplaats|lokalizacja|miejsce pracy|miejscowo[sś][cć]|miasto|"
                        r"arbetsort|plats|ubicaci[oó]n del puesto|vestiging|werkort|localidad"))
_COLON = r"\s*[:\uff1a\-\u2013\u2014]\s*"
# longest label first, so "job title" is not read as "title" and "place of work" not as "place"


def _label_pattern(names):
    return "|".join(sorted(names.split("|"), key=len, reverse=True))


def _as_list(value):
    return value if isinstance(value, list) else [] if value in (None, "") else [value]


def _types(node):
    return {str(t).lower().rsplit("/", 1)[-1] for t in _as_list(node.get("@type"))}


def _nodes(data):
    """Every JSON object in a JSON-LD document, @graph and lists included."""
    if isinstance(data, list):
        for item in data:
            yield from _nodes(item)
    elif isinstance(data, dict):
        yield data
        for value in data.values():
            if isinstance(value, (list, dict)):
                yield from _nodes(value)


def _text(value):
    return value.get("name") if isinstance(value, dict) else value


def _place(item):
    address = item.get("address") if isinstance(item, dict) else None
    if isinstance(address, str):
        return address, ""
    address = address or {}
    country = address.get("addressCountry")
    country = _text(country) if isinstance(country, dict) else country
    words = [address.get(k) for k in ("addressLocality", "addressRegion")]
    return ", ".join(str(w) for w in words if w), str(country or "")


def _money(pay):
    value = (pay or {}).get("value") or {}
    if not isinstance(value, dict):
        value = {"value": value}
    low, high = value.get("minValue", value.get("value")), value.get("maxValue", value.get("value"))
    period = _PERIOD.get(str(value.get("unitText") or "").upper())
    try:
        low, high = float(low), float(high)
    except (TypeError, ValueError):
        return None
    if low <= 0 or high < low or not period or not pay.get("currency"):
        return None
    number = lambda x: int(x) if x == int(x) else x  # noqa: E731
    return {"min": number(low), "max": number(high), "currency": str(pay["currency"]).upper(), "period": period}


def from_jsonld(page):
    """-> [vacancy fields] for every JobPosting in the page's JSON-LD."""
    found = []
    for raw in _SCRIPT.findall(page):
        raw = re.sub(r"^\s*<!--|-->\s*$", "", raw.strip())
        try:
            data = json.loads(raw)
        except ValueError:
            continue
        for node in _nodes(data):
            if "jobposting" not in _types(node):
                continue
            where = [_place(p) for p in _as_list(node.get("jobLocation"))]
            where = [w for w in where if w[0] or w[1]]
            employer = node.get("hiringOrganization")
            job = {"title": html_lib.unescape(str(node.get("title") or "")).strip(),
                   "company": html_lib.unescape(str(_text(employer) or "")).strip(),
                   "description": boards.plain_text(node.get("description")),
                   "location": "; ".join(dict.fromkeys(w[0] for w in where if w[0])),
                   "url": str(node.get("url") or ""), "requisition_id": str(_text(node.get("identifier")) or "")}
            code = places.country_code(where[0][1]) if where and where[0][1] else ""
            if len(code) == 2 and code.isalpha():
                job["country"] = code
            elif job["location"] and country_of(job["location"]):
                job["country"] = country_of(job["location"])
            if str(node.get("jobLocationType") or "").upper() in _ARRANGEMENT:
                job["arrangement"] = "remote"
            kinds = boards.employment_kinds(" ; ".join(str(t) for t in _as_list(node.get("employmentType"))).replace("_", "-"))
            if len(kinds) == 1:
                job["employment_type"] = next(iter(kinds))
            pay = _money(node.get("baseSalary"))
            if pay:
                job["salary"] = pay
            job["published"], job["expires"] = boards._day(node.get("datePosted")), boards._day(node.get("validThrough"))
            found.append({k: v for k, v in job.items() if v})
    return found


def _visible(page):
    return boards.plain_text(re.sub(r"<!--.*?-->", " ", _NOISE.sub(" ", page), flags=re.S))


def _meta(page, name):
    for tag in re.findall(r"<meta\b[^>]*>", page, re.I):
        if re.search(rf"(?:property|name)\s*=\s*[\"']{re.escape(name)}[\"']", tag, re.I):
            found = re.search(r"content\s*=\s*([\"'])(.*?)\1", tag, re.I | re.S)
            if found:
                return html_lib.unescape(found.group(2)).strip()
    return ""


_PIECES = re.compile(r"\s[·•|]\s|\s[-–—]\s(?=[A-ZÄÖÜÉÈÀÁÓÚÑÇ])|\t|\s{3,}")


def country_of(line, unlabelled=False):
    """The country a location line names ("Manchester, United Kingdom", "Dubai, UAE", "Ort: Berlin, Deutschland"), as a
    two-letter code, or "" when it names none, several, or only a region ("UK or EU"). A town alone never gives one. For a
    line that is not labelled as the location the town must also be a known place of that country."""
    line = str(line or "").strip()
    if not line or places._OPEN_ENDED.search(line):
        return ""
    found = set()
    for one in places.resolve(line):
        explicit = one["status"] == "resolved" and ("is given" in one["evidence"] or one["evidence"] == "the country named")
        if not explicit or unlabelled and not (set(one["countries"]) <= set(one["known_in"]) and one["known_in"]):
            return ""
        found |= set(one["countries"])
    return next(iter(found)) if len(found) == 1 else ""


def _unlabelled_place(lines):
    """-> (location, country) from a short line of the opening, such as "Acme Ltd - Manchester, United Kingdom"."""
    for line in lines[:8]:
        for piece in _PIECES.split(line):
            piece = piece.strip(" ,;")
            if "," not in piece or len(piece) > 60 or len(piece.split()) > 6 or re.search(r"\d|[.!?:]$|@|https?:", piece):
                continue
            country = country_of(piece, unlabelled=True)
            if country:
                return piece, country
    return "", ""


# company names end in their legal form, in every country of the language packs; without one nothing is taken
_LEGAL = (r"GmbH(?:\s*&\s*Co\.?\s*KG)?|gGmbH|mbH|AG|SE|KGaA|KG|OHG|UG(?:\s*\(haftungsbeschr[aä]nkt\))?|e\.\s?V\.?|eG|"
          r"Ltd\.?|Limited|LLC|LLP|L\.L\.C\.|Inc\.?|Incorporated|Corp\.?|Corporation|PLC|plc|Co\.|"
          r"S\.A\.S\.?|S\.A\.R\.L\.?|SARL|SAS|SA|S\.A\.|S\.L\.U?\.?|SLU|SL|S\.r\.l\.?|Srl|S\.p\.A\.?|SpA|Ltda\.?|"
          r"B\.V\.?|BV|N\.V\.?|NV|AB|ApS|A/S|Oy|Oyj|ASA|AS|Sp\.\s?z\s?o\.o\.?|Pty\.?\s*Ltd\.?|S\.A\.U\.?")
_COMPANY = re.compile(rf"^(?P<name>[^,;|·•\d][^,;|·•]{{1,70}}?\s(?:{_LEGAL}))$")
_AT = re.compile(r"\s(?:bei|at|chez|presso|bij|hos|@)\s+(?P<rest>\S.*)$", re.I)
_CITY_AFTER = re.compile(r"^(?:in|à|en|em|te)\s+", re.I)


def _known_town(text):
    """The town written in `text`, when the bundled list of towns knows it (so "Berlin", never "Team Berlin Nord")."""
    piece = str(text or "").strip(" ,;.")
    if not piece or len(piece) > 40 or len(piece.split()) > 4 or re.search(r"\d|@|https?:", piece):
        return ""
    found = places.resolve(piece)
    return piece if len(found) == 1 and found[0]["known_in"] else ""


def header_guess(lines):
    """-> {"company", "location", "country", "line"} read from an unlabelled header line such as "Acme Solutions GmbH, Berlin"
    or "Sales Manager at Acme Ltd - Manchester". A company is only taken when it ends in a legal form (GmbH, Ltd, S.L. ...),
    a town only when it is a known town. What is found is offered for you to check; nothing is taken from a body sentence."""
    for line in lines[:8]:
        if len(line) > 140 or line.endswith((".", ":", "!", "?")):
            continue
        at = _AT.search(line)
        head = at.group("rest") if at else line
        pieces = [p.strip(" ,;") for p in re.split(r"\s[·•|]\s|\s[-\u2013\u2014]\s|,\s*(?=\S)|\t|\s{3,}", head) if p.strip(" ,;")]
        for i, piece in enumerate(pieces):
            inline = re.match(rf"^(?P<c>.+?\s(?:{_LEGAL}))\s+(?P<t>(?:in|à|en|em|te)\s+\S.*)$", piece)
            match = _COMPANY.match(inline.group("c") if inline else piece)
            if not match:
                continue
            company = match.group("name").strip()
            after = inline.group("t") if inline else pieces[i + 1] if i + 1 < len(pieces) else ""
            town = _known_town(_CITY_AFTER.sub("", after))
            out = {"company": company, "line": line}
            if town:
                out["location"] = town
                country = country_of(", ".join(pieces[i + 1:i + 3])) if not inline and len(pieces) > i + 2 else ""
                if country:
                    out["country"] = country
            return out
    return {}


def from_text(text, url=""):
    """Plain text of a posting -> the fields it states. Labelled lines ("Company: ...") are read, nothing is guessed."""
    lines = [line.strip() for line in str(text).splitlines() if line.strip()]
    job = {"description": "\n".join(lines)}
    for key, names in _LABELS:
        for line in lines[:40]:
            found = re.match(rf"(?i)(?:{_label_pattern(names)}){_COLON}(.{{2,120}})$", line)
            if found:
                job[key] = found.group(1).strip()
                break
    labelled = re.compile(rf"(?i)(?:{_label_pattern('|'.join(n for _, n in _LABELS))}){_COLON}")
    first = next((line for line in lines[:5] if not labelled.match(line)), "")
    if "title" not in job and first and len(first) <= 120 and not first.endswith((".", ":")):
        job["title"] = first  # a posting usually opens with its title; you can correct it before adding
    if job.get("location"):
        country = country_of(job["location"])
    else:
        job["location"], country = _unlabelled_place([l for l in lines if not labelled.match(l)])
    if country:
        job["country"] = country
    guess = header_guess([l for l in lines if not labelled.match(l)]) if not job.get("company") or not job.get("location") else {}
    taken = []
    for key in ("company", "location", "country"):
        if guess.get(key) and not job.get(key):
            job[key] = guess[key]
            taken.append(key)
    if taken:
        job["_suggested"] = {"fields": [k for k in taken if k != "country"] or taken, "line": guess["line"][:140]}
    if url:
        job["url"] = url
    else:  # only an address the text itself labels as the posting's ("Link: https://...", "Apply: ..."), never a stray one
        link = next((m.group(1) for m in (re.match(r"(?i)(?:posting |job |apply |application |apply here |vacancy )?"
                                                    r"(?:link|url|address|apply|apply at|apply online|stellenanzeige|bewerbung)"
                                                    r"\s*[:\uff1a]\s*(https://[^\s<>\"]{4,300})\s*$", line) for line in lines[:60]) if m), "")
        if link:
            job["url"] = link.rstrip(".,;)")
    return {k: v for k, v in job.items() if v}


def from_page(page, url=""):
    """-> {"fields", "source": "json-ld" | "text", "several": other postings in the page}."""
    found = from_jsonld(page)
    if found:
        job = {**found[0], **({"url": url} if url and not found[0].get("url") else {})}
        return {"fields": job, "source": "json-ld", "several": [j.get("title", "") for j in found[1:]][:20]}
    job = from_text(_visible(page), url)
    title = _meta(page, "og:title") or (re.search(r"<title[^>]*>(.*?)</title>", page, re.I | re.S) or [None, ""])[1]
    title = html_lib.unescape(re.sub(r"\s+", " ", title)).strip()
    if title:
        job["title"] = title[:200]
    site = _meta(page, "og:site_name")
    if site and "company" not in job:
        job["company"] = site
    return {"fields": job, "source": "text", "several": []}


def looks_like_page(text):
    return bool(re.search(r"<(html|head|body|script|div|p|h1)\b", str(text)[:200_000], re.I))


def fetch_page(url, get=None, timeout=30):
    """One page you name. Refused: anything but https, a local or private address, a site whose robots.txt says no."""
    parts = urllib.parse.urlsplit(str(url or "").strip())
    host = (parts.hostname or "").lower()
    if parts.scheme != "https" or not host or "." not in host and ":" not in host:
        raise WorkspaceError("Give the page's https address, or paste its text instead.")
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        address = None
    if address is not None and not address.is_global or host.endswith((".local", ".localhost", ".internal")):
        raise WorkspaceError("That address is on your own network. Paste the posting's text instead.")
    get = get or boards.download
    if not boards.robots_allow(parts.geturl(), timeout, get):
        raise WorkspaceError("That site's robots.txt does not allow automated reading of this page. Open it yourself "
                             "and paste the text, or save the page and import the file.")
    return get(parts.geturl(), timeout).decode("utf-8", "replace")


def read(text="", url="", page_file=None, get=None):
    """Pasted text, the text of a saved page file, or a page address -> {"fields", "source", "several", "missing"}."""
    text = str(text or "")
    if not text.strip() and url:
        text, how = fetch_page(url, get), "address"
    else:
        how = "pasted"
    if not text.strip():
        raise WorkspaceError("Paste the posting, give a saved page, or give its address.")
    found = from_page(text, url) if looks_like_page(text) else {"fields": from_text(text, url), "source": "text",
                                                                  "several": []}
    found["how"] = how
    found["suggested"] = found["fields"].pop("_suggested", None) or {}
    found["missing"] = [k for k in ("company", "title", "description") if not found["fields"].get(k)]
    return found
