"""Optional vacancy sources. Read-only, no key, no login.

docs/SOURCES.md records, per source, what its provider's pages said and when they were read. UNCLEAR kinds are read only
when the user adds them: Rolekeel never offers them as a source.

Employer boards (the whole list of openings, so absence means "no longer listed"): greenhouse, lever, lever-eu,
ashby, personio. Partial listings (presence confirms, absence proves nothing): workable, recruitee (its own documents say
that from 10 February 2027 it answers only with an employer's token, which Rolekeel does not use), weworkremotely (remote work; its
public RSS feed, with the links attributed), rss (any RSS or
Atom feed you give, including Teamtailor career sites), arbeitnow (Germany-focused board, newest pages first; link
back to it; commercial use of its API needs its agreement), jobicy (remote work; credit Jobicy and use its links) and himalayas (remote work; the same,
see its API terms), jobtech (the Swedish Public Employment Service's own search API, CC0, no key), teaching-vacancies
(school jobs in England from the Department for Education's API, Open Government Licence, no key), us-seasonal
(temporary non-farm work in the United States, from the data feed the Department of Labor publishes for job sites). "file" reads a list you already have. Only add sources whose terms allow this use. To add one, write a parser and register it here.
"""
import contextlib
import email.utils
import hashlib
import html
import http.client
import io
import json
import re
import socket
import ssl
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from . import access, settings, storage, wording
from .rules.stated import COUNTRIES
from .schema import WorkspaceError

AGENT = "rolekeel"
META = ("published", "updated", "expires", "links")  # kept in discovery state, not in the vacancy file
# ends a description that is only the start of the advert: screening asks you to read the rest (never ELIGIBLE on it)
SUMMARY_ONLY = "[Only the opening lines are published here. Open the posting for the requirements.]"
OPEN, CLOSED, INACCESSIBLE, UNVERIFIED = "open", "closed", "inaccessible", "unverified"
_LARGEST = 25_000_000
# api.lever.co's robots.txt asks for one second between requests, and Himalayas' keyless callers share one allowance
SECONDS_BETWEEN = 1.0
# longer where a host refused that pace: www.arbeitnow.com answered 429 at the 15th request, and not at 5 s apart
SLOWER = {"www.arbeitnow.com": 5.0}
_asked, _turn = {}, threading.Lock()
_one_at_a_time = {}  # host -> the lock a request to it holds from before the pause until its answer is read
MOST_REDIRECTS = 5
BUSY_WAIT = 120.0  # the longest to wait for another program's request to the same host
_REDIRECTS = (301, 302, 303, 307, 308)


class SourceError(WorkspaceError):
    """kind: "gone" (404/410), "refused" (401/403/429), "unreachable" (anything else)."""

    def __init__(self, message, kind="unreachable", wait=0):
        super().__init__(message)
        self.kind, self.wait = kind, wait  # wait: the seconds the provider asked us to stay away (Retry-After)


def plain_text(raw):
    text = html.unescape(str(raw or ""))
    text = re.sub(r"(?i)<\s*(br|/p|/li|/h\d|/div)[^>]*>", "\n", text)
    text = html.unescape(re.sub(r"<[^>]+>", " ", text))
    return re.sub(r"[ \t\xa0]+", " ", re.sub(r"\n\s*\n+", "\n", text)).strip()


def _links(raw):
    """The https addresses a posting's HTML links to: the text we keep no longer shows them."""
    return " ".join(dict.fromkeys(re.findall(r"href=[\"'](https://[^\"'<>\s]+)", html.unescape(str(raw or "")))))[:4000]


def _day(value):
    """Any of the date forms the sources use -> YYYY-MM-DD, or "" when unreadable. Never guessed."""
    try:
        if isinstance(value, (int, float)) and value > 0:
            return datetime.fromtimestamp(value / 1000 if value > 10 ** 11 else value, timezone.utc).date().isoformat()
        text = str(value or "").strip()
        if re.match(r"\d{4}-\d{2}-\d{2}", text):
            return datetime.strptime(text[:10], "%Y-%m-%d").date().isoformat()
        return email.utils.parsedate_to_datetime(text).date().isoformat() if text else ""
    except (ValueError, TypeError, OverflowError, OSError, IndexError):
        return ""


def _country(value):
    text = str(value or "").strip()
    return COUNTRIES.get(text.lower(), text.upper() if re.fullmatch(r"[A-Za-z]{2}", text) else "")


_PERIODS = {"per-year-salary": "year", "per-month-salary": "month", "per-hour-wage": "hour"}


def _arrangement(value):
    word = re.sub(r"[^a-z]", "", str(value or "").lower())
    return {"remote": "remote", "fullyremote": "remote", "hybrid": "hybrid", "onsite": "onsite"}.get(word, "")


_KINDS_STATED = (
    ("working-student", r"working[ _-]?student|werkstudent|studentische|studentjobb|studentenjob|studentjob|job étudiant|"
                        r"trabajo para estudiantes|emprego para estudantes|lavoro per studenti|praca dla studentów"),
    ("internship", r"\bintern(?:ship)?\b|praktik(?:um|ant|plats)|\bstagiaire|\bstagiair|prácticas|pasant[íi]a|"
                   r"est[áa]gi(?:o|ári[oa])|tirocin\w+|stażyst\w*|\bstaż\b"),
    ("temporary", r"\btemporary\b|(?<!un)\bbefristet|visstid|vikariat|tillfällig|tijdelijk|durée déterminée|\bcdd\b|"
                  r"\btemporal\b|\btemporário|tempo determinad|tymczasow|czas określony|sommarjobb|sommerjob|ferienjob|"
                  r"summer job"),
    ("part-time", r"part[ _-]?time|teilzeit|\bdeltid\b|minijob|\bhalvtid|temps partiel|tiempo parcial|jornada parcial|"
                  r"meio[ -]período|tempo parcial|tempo parziale|deeltijd|niepełny etat|extrajobb|sidojobb|bijbaan|"
                  r"nebenjob|nebentätigkeit|side job|timanställ|timarbete|aushilfe|auf abruf|vid behov|on[- ]call|"
                  r"casual (?:work|job|staff|position)"),
    ("full-time", r"full[ _-]?time|vollzeit|\bheltid\b|temps plein|tiempo completo|jornada completa|tempo integral|"
                  r"tempo pieno|voltijd|pełny etat"),
)


def employment_kinds(text):
    """-> the employment types a wording names (full-time, part-time, internship, working-student, temporary)."""
    return {kind for kind, pattern in _KINDS_STATED if re.search(pattern, str(text or ""), re.I)}


def _employment(*values):
    """The one type the source states, or "" when it states none or several. A student or intern wording wins."""
    found = employment_kinds(" ; ".join(str(v) for v in values if v))
    for kind in ("working-student", "internship", "temporary"):
        if kind in found:
            return kind
    return found.pop() if len(found) == 1 else ""


# --------------------------------------------------------------------------------------------------------------- parse
def _greenhouse(board, data):
    for item in data.get("jobs", []):
        location = (item.get("location") or {}).get("name", "")
        word = re.search(r"\b(remote|hybrid)\b", location, re.I)
        yield {"title": item.get("title"), "location": location, "url": item.get("absolute_url"),
               "description": plain_text(item.get("content")), "company": item.get("company_name") or board,
               "arrangement": word.group(1).lower() if word else "", "requisition_id": str(item.get("id", "")),
               "published": _day(item.get("first_published") or item.get("updated_at")),
               "updated": _day(item.get("updated_at"))}


def _lever(board, data):
    for item in data:
        lists = "\n".join(f"{x.get('text', '')}\n{plain_text(x.get('content'))}" for x in item.get("lists", []))
        job = {"title": item.get("text"), "location": (item.get("categories") or {}).get("location", ""),
               "url": item.get("hostedUrl"), "company": board, "country": _country(item.get("country")),
               "description": "\n".join(filter(None, [item.get("descriptionPlain"), lists, item.get("additionalPlain")])),
               "arrangement": _arrangement(item.get("workplaceType")), "requisition_id": str(item.get("id", "")),
               "published": _day(item.get("createdAt")),
               "employment_type": _employment((item.get("categories") or {}).get("commitment"))}
        pay = item.get("salaryRange") or {}
        if pay.get("currency") and pay.get("interval") in _PERIODS:
            job["salary"] = {"min": pay.get("min"), "max": pay.get("max"), "currency": pay["currency"],
                             "period": _PERIODS[pay["interval"]]}
        yield job


def _ashby(board, data):
    for item in data.get("jobs", []):
        if item.get("isListed") is False:
            continue
        address = (item.get("address") or {}).get("postalAddress") or {}
        url = item.get("jobUrl") or ""
        yield {"title": item.get("title"), "location": item.get("location") or "", "url": url, "company": board,
               "country": _country(address.get("addressCountry")),
               "description": item.get("descriptionPlain") or plain_text(item.get("descriptionHtml")),
               "arrangement": _arrangement(item.get("workplaceType")) or ("remote" if item.get("isRemote") else ""),
               "requisition_id": str(item.get("id") or url.rstrip("/").rsplit("/", 1)[-1]),
               "employment_type": _employment(item.get("employmentType")),
               "published": _day(item.get("publishedAt"))}


def _personio(board, root):
    for item in root.iter("position"):
        number = (item.findtext("id") or "").strip()
        parts = [f"{p.findtext('name') or ''}\n{plain_text(p.findtext('value'))}" for p in item.iter("jobDescription")]
        yield {"title": item.findtext("name"), "location": item.findtext("office") or "", "company": board,
               "description": "\n".join(parts), "requisition_id": number,
               "url": f"https://{board}.jobs.personio.de/job/{number}", "published": _day(item.findtext("createdAt")),
               "employment_type": _employment(item.findtext("employmentType"), item.findtext("schedule"))}


def _recruitee(board, data):
    for item in data.get("offers", []):
        spots = [x for x in item.get("locations") or [] if isinstance(x, dict)]
        codes = {_country(x.get("country_code")) for x in spots or [item]} - {""}
        where = "; ".join(dict.fromkeys(", ".join(filter(None, (x.get("city"), x.get("country")))) for x in spots))
        yield {"title": item.get("title"), "url": item.get("careers_url"), "location": where,
               "company": item.get("company_name") or board, "country": codes.pop() if len(codes) == 1 else "",
               "description": "\n".join(filter(None, (plain_text(item.get("description")),
                                                      plain_text(item.get("requirements"))))),
               "arrangement": "remote" if item.get("remote") else "hybrid" if item.get("hybrid") else
               "onsite" if item.get("on_site") else "",
               "requisition_id": str(item.get("id", "")), "published": _day(str(item.get("published_at") or "")[:10]),
               "employment_type": _employment(str(item.get("employment_type_code") or "").replace("_", " "))}


def _workable(board, data):
    # a job offered in several places is listed once per place, under one shortcode
    places = {}
    for number, item in enumerate(data.get("jobs", [])):
        places.setdefault(str(item.get("shortcode") or f"#{number}"), []).append(item)
    for same in places.values():
        item = same[0]
        codes = {_country(x.get("country")) for x in same}
        where = dict.fromkeys(", ".join(filter(None, (x.get("city"), x.get("country")))) for x in same)
        yield {"title": item.get("title"), "url": item.get("url") or item.get("shortlink"),
               "company": data.get("name") or board, "country": codes.pop() if len(codes) == 1 else "",
               "location": "; ".join(filter(None, where)),
               "description": plain_text(item.get("description")),
               "arrangement": _arrangement(item.get("workplace_type")) or
               ("remote" if item.get("telecommuting") else ""),
               "requisition_id": str(item.get("shortcode") or ""), "published": _day(item.get("published_on")),
               "employment_type": _employment(item.get("employment_type"))}


def _arbeitnow(board, data):
    from .places import with_source_country

    for item in data.get("data", []):
        yield with_source_country(
            {"title": item.get("title"), "url": item.get("url"), "company": item.get("company_name"),
             "location": item.get("location") or "", "description": plain_text(item.get("description")),
             "arrangement": "remote" if item.get("remote") else "",
             "requisition_id": str(item.get("slug") or ""), "published": _day(item.get("created_at")),
             "links": _links(item.get("description")),
             "employment_type": _employment(*(item.get("job_types") or []))})


def _local(element):
    return element.tag.rsplit("}", 1)[-1]


def _feed(board, root, company=""):
    for item in (e for e in root.iter() if _local(e) in ("item", "entry")):
        values = {}
        for child in item.iter():
            name = _local(child)
            if name == "link" and child.get("href"):
                values.setdefault("link", child.get("href"))
            elif child.text and child.text.strip():
                values.setdefault(name, child.text.strip())
        url = values.get("link", "")
        host = urllib.parse.urlsplit(url or board).hostname or "feed"
        yield {"title": values.get("title"), "url": url, "company": company or host, "location": values.get("city", ""),
               "country": _country(values.get("country")), "arrangement": _arrangement(values.get("remoteStatus")),
               "description": plain_text(values.get("encoded") or values.get("content") or values.get("description")
                                         or values.get("summary") or ""),
               "requisition_id": values.get("guid") or values.get("id") or "",
               "published": _day(values.get("pubDate") or values.get("published") or values.get("updated")),
               "links": _links(values.get("encoded") or values.get("content") or values.get("description"))}


def _jobicy(board, data):
    for item in data.get("jobs", []):
        yield {"title": html.unescape(str(item.get("jobTitle") or "")), "url": item.get("url"),
               "company": html.unescape(str(item.get("companyName") or "")), "location": item.get("jobGeo") or "",
               "description": plain_text(item.get("jobDescription") or item.get("jobExcerpt")), "arrangement": "remote",
               "requisition_id": str(item.get("id", "")), "published": _day(item.get("pubDate")),
               "links": _links(item.get("jobDescription")),
               "employment_type": _employment(*(item.get("jobType") if isinstance(item.get("jobType"), list)
                                                else [item.get("jobType")]))}


_HIMALAYAS_TIME = {"Full Time": "full-time", "Part Time": "part-time", "Intern": "internship", "Temporary": "temporary"}
_HIMALAYAS_PAY = {"annual": "year", "monthly": "month", "hourly": "hour"}


def _himalayas(board, data):
    for item in data.get("jobs", []):
        limits = [str(x) for x in item.get("locationRestrictions") or []]
        codes = [_country(x) for x in limits]
        job = {"title": item.get("title"), "company": item.get("companyName"), "url": item.get("applicationLink"),
               "description": plain_text(item.get("description")), "arrangement": "remote",
               # documented: an empty list means no country restriction
               "location": ", ".join(limits) or "Worldwide", "requisition_id": str(item.get("guid") or ""),
               "employment_type": _HIMALAYAS_TIME.get(item.get("employmentType"), ""),
               "contract_type": "contractor" if item.get("employmentType") == "Contractor" else "",
               "published": _day(item.get("pubDate")), "expires": _day(item.get("expiryDate")),
               "links": _links(item.get("description"))}
        if not limits:
            job["remote_countries"] = ["worldwide"]
        elif all(codes):
            job["remote_countries"] = codes
        pay = {k: v for k, v in (("min", item.get("minSalary")), ("max", item.get("maxSalary")))
               if isinstance(v, (int, float)) and v > 0}
        period = _HIMALAYAS_PAY.get(item.get("salaryPeriod"))
        if pay and period and item.get("currency"):
            job["salary"] = {**pay, "currency": str(item["currency"]), "period": period}
        yield job


def _mended(text):
    """Text that was read as Latin-1 although it is UTF-8 (RemoteOK sends "Â" before spaces) -> the right text."""
    text = str(text or "")
    if "Â" in text or "Ã" in text:
        try:
            return text.encode("cp1252", "ignore").decode("utf-8", "ignore") or text
        except (UnicodeError, ValueError):
            return text
    return text


_REMOTIVE_TIME = {"full_time": "full-time", "part_time": "part-time", "internship": "internship"}


def _remotive(board, data):
    for item in data.get("jobs", []):
        place = str(item.get("candidate_required_location") or "").strip()
        job = {"title": html.unescape(str(item.get("title") or "")), "url": item.get("url"),
               "company": html.unescape(str(item.get("company_name") or "")), "location": place or "Worldwide",
               "description": plain_text(item.get("description")), "arrangement": "remote",
               "requisition_id": str(item.get("id", "")), "published": _day(item.get("publication_date")),
               "links": _links(item.get("description")),
               "employment_type": _REMOTIVE_TIME.get(str(item.get("job_type") or ""), ""),
               "contract_type": "contractor" if item.get("job_type") in ("contract", "freelance") else ""}
        if place.lower() in ("", "worldwide", "anywhere"):
            job["remote_countries"] = ["worldwide"]
        yield job


def _remoteok(board, data):
    for item in data if isinstance(data, list) else []:
        if not isinstance(item, dict) or "legal" in item or not item.get("position"):
            continue  # the first entry is the provider's notice, not a job
        place = _mended(item.get("location")).strip()
        job = {"title": html.unescape(_mended(item.get("position"))), "url": item.get("url") or item.get("apply_url"),
               "company": html.unescape(_mended(item.get("company"))), "location": place or "Worldwide",
               "description": plain_text(_mended(item.get("description"))), "arrangement": "remote",
               "requisition_id": str(item.get("id", "")), "published": _day(item.get("date") or item.get("epoch")),
               "links": _links(_mended(item.get("description")))}
        if place.lower() in ("", "worldwide", "anywhere"):
            job["remote_countries"] = ["worldwide"]
        yield job


def _jobtech(board, data):
    for item in data.get("hits", []):
        if item.get("removed"):
            continue
        address = item.get("workplace_address") or {}
        sweden = address.get("country") == "Sverige"
        town = address.get("municipality") or address.get("region")
        employer = item.get("employer") or {}
        apply = (item.get("application_details") or {}).get("url")
        yield {"title": item.get("headline"), "url": item.get("webpage_url"),
               "company": employer.get("name") or employer.get("workplace"),
               "location": ", ".join(filter(None, (town, "Sweden" if sweden else address.get("country")))),
               "country": "SE" if sweden else "", "description": plain_text((item.get("description") or {}).get("text")),
               "requisition_id": str(item.get("id") or ""), "published": _day(item.get("publication_date")),
               "expires": _day(item.get("application_deadline")),
               "employment_type": _employment((item.get("working_hours_type") or {}).get("label")),
               "links": " ".join(u for u in (apply, employer.get("url")) if str(u or "").startswith("https://"))}


def _teaching(board, data):
    for item in data.get("data", []):
        place = (item.get("jobLocation") or {}).get("address") or {}
        url = str(item.get("url") or "")
        yield {"title": html.unescape(str(item.get("title") or "")), "url": url,
               "company": html.unescape(str((item.get("hiringOrganization") or {}).get("name") or "")),
               "location": ", ".join(filter(None, (place.get("addressLocality"), "United Kingdom"))), "country": "GB",
               "description": plain_text(item.get("description")), "requisition_id": url.rstrip("/").rsplit("/", 1)[-1],
               "published": _day(item.get("datePosted")), "expires": _day(item.get("validThrough")),
               "employment_type": _employment(*(item.get("employmentType") or []))}


_WWR_TIME = {"full-time": "full-time", "part-time": "part-time"}


def _weworkremotely(board, root):
    for item in (e for e in root.iter() if _local(e) == "item"):
        values = {_local(child): (child.text or "").strip() for child in item}
        company, colon, title = values.get("title", "").partition(": ")
        if not colon:
            continue
        region = values.get("region", "")
        job = {"title": title, "company": company, "url": values.get("link"), "location": region or "Worldwide",
               "description": plain_text(values.get("description")), "arrangement": "remote",
               "requisition_id": values.get("guid") or values.get("link", ""), "published": _day(values.get("pubDate")),
               "expires": _day(values.get("expires_at")), "links": _links(values.get("description")),
               "employment_type": _WWR_TIME.get(values.get("type", "").lower(), ""),
               "contract_type": "contractor" if values.get("type", "").lower() == "contract" else ""}
        if "anywhere" in region.lower():
            job["remote_countries"] = ["worldwide"]
        yield job


_SEASONAL_UNZIPPED = 60_000_000  # one day's file was 20 MB in December 2026
_MAIL_OR_PHONE = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+|(?<!\d)(?:\+?1[ .-]?)?\(?\d{3}\)?[ .-]?\d{3}[ .-]?\d{4}(?!\d)")


def _us_date(text):
    try:
        return datetime.strptime(str(text or ""), "%d-%b-%Y").date()
    except ValueError:
        return None


def _us_seasonal(board, data):
    """The U.S. Department of Labor's H-2B records. Only what describes the job is read: the records also name contacts,
    e-mail addresses, telephone and tax numbers, and none of those is kept. The posting's page says how to apply."""
    for item in data:
        value = lambda key: "" if item.get(key) in (None, "None", "N/A") else str(item.get(key)).strip()
        number, start = value("caseNumber"), _us_date(item.get("tempneedStart"))
        if not re.fullmatch(r"[A-Z0-9-]{6,40}", number) or (start and start < date.today()):
            continue  # work that has begun is no longer recruiting
        title, town = value("tempneedJobtitle"), value("jobCity")
        title, town = (t.title() if t.isupper() else t for t in (title, town))
        wage = value("wageFrom") and f"Pay: ${value('wageFrom')} per {value('wagePer').lower() or 'hour'}."
        months = value("jobMinexpmonths")
        facts = ["Temporary, seasonal work" + (f" from {start.isoformat()}" if start else "")
                 + (f" to {_us_date(item.get('tempneedEnd')).isoformat()}" if _us_date(item.get("tempneedEnd")) else "")
                 + ".", wage,
                 f"Experience required: {months} months." if months.isdigit() and int(months) else "",
                 value("jobMinspecialreq"), value("jobDuties")]
        hours = value("jobHoursTotal")
        yield {"title": title, "company": value("empBusinessName"), "country": "US", "arrangement": "onsite",
               "location": ", ".join(filter(None, (town, value("jobState"), "United States"))),
               "url": f"https://seasonaljobs.dol.gov/jobs/{number}", "requisition_id": number,
               "description": _MAIL_OR_PHONE.sub("[on the posting]", "\n".join(plain_text(f) for f in facts if f)),
               "published": _day(item.get("dateAcceptanceLtrIssued")),
               "employment_type": "full-time" if hours.isdigit() and int(hours) >= 35 else ""}


def _zipped_json(data):
    """-> the one JSON file inside a zip, refused when it would unpack to more than the limit."""
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            entry = archive.infolist()[0]
            if entry.file_size > _SEASONAL_UNZIPPED:
                raise SourceError("The source's file is larger than Rolekeel reads.")
            return _json(archive.read(entry))
    except (zipfile.BadZipFile, IndexError):
        raise SourceError("The source did not answer with the expected data.")


class Listing(list):
    """The usable vacancies, plus `ids`: every number the source listed, including entries too incomplete to import.

    `cut` is None when the whole list was read, else {"read": entries read, "total": what the source says it has, or
    None when it does not say}."""

    ids = frozenset()
    cut = None
    resume = None  # where the next search of a paged list goes on: {"next", "head", "at"}
    sliced = False  # the start and a later part were read, not what lies between


def listed_ids(jobs):
    return set(getattr(jobs, "ids", ())) | {str(j.get("requisition_id")) for j in jobs if j.get("requisition_id")}


def parse(kind, board, payload, company=""):
    """Source data -> vacancy dicts. Entries without a title or a description are left out."""
    parsers = {"greenhouse": _greenhouse, "lever": _lever, "lever-eu": _lever, "ashby": _ashby,
               "personio": _personio, "jobicy": _jobicy, "recruitee": _recruitee, "workable": _workable,
               "arbeitnow": _arbeitnow, "himalayas": _himalayas,
               "jobtech": _jobtech, "teaching-vacancies": _teaching, "remotive": _remotive, "remoteok": _remoteok,
               "weworkremotely": _weworkremotely,
               "us-seasonal": _us_seasonal}
    try:
        jobs = list(_feed(board, payload, company) if kind == "rss" else parsers[kind](board, payload))
        found = Listing({k: v for k, v in job.items() if v not in ("", None)} for job in jobs
                        if job.get("title") and job.get("description") and job.get("company"))
        found.ids = frozenset(str(job["requisition_id"]) for job in jobs if job.get("requisition_id"))
    except (KeyError, AttributeError, TypeError, ValueError):  # not the shape this kind of source sends
        raise SourceError("The source did not answer with the expected data.")
    return found


# ------------------------------------------------------------------------------------------------------------- network
def _check_name(board):
    if not re.fullmatch(r"[A-Za-z0-9_.-]{1,80}", board or "") or set(board) <= {"."}:
        raise WorkspaceError("That does not look like a board name.")
    return urllib.parse.quote(board)


def _wait_turn(url):
    """Leave SECONDS_BETWEEN between two requests to one host, within this program. The pause is measured from when
    the last one really went, not from when it was planned to: a thread that wakes late does not shorten the next one."""
    host = _site(url)
    while True:
        with _turn:
            now = time.monotonic()
            last = _asked.get(host)
            wait = 0 if last is None else last + SLOWER.get(host, SECONDS_BETWEEN) - now
            if wait <= 0:
                _asked[host] = now
                return
        time.sleep(wait)


def _host_lock(url):
    """-> the lock of this address's host, so that a second request to it starts only when the first has been read."""
    host = _site(url)
    with _turn:
        return _one_at_a_time.setdefault(host, threading.RLock())


def _site(url):
    """One name for one host, however the address spells it."""
    return access.host_of(url) or urllib.parse.urlsplit(url).netloc.lower()


@contextlib.contextmanager
def _across_programs(url):
    """The same two rules between programs of one person (the window and a scheduled search): one request at a time to
    a host, and the pause after the other program's last one. A small lock file per host in the settings folder; the
    system frees the lock when a program dies."""
    host = _site(url)
    path = settings.folder() / "pace" / hashlib.sha256(host.encode("utf-8")).hexdigest()[:16]
    try:
        held = storage.locked(path, timeout=BUSY_WAIT)
        held.__enter__()
    except PermissionError:
        raise SourceError(f"Another Rolekeel search is still reading {host}. Try again when it has finished.")
    except (OSError, WorkspaceError):
        raise SourceError("The settings folder cannot be written, so requests cannot be paced; nothing was requested.")
    try:
        gap = SLOWER.get(host, SECONDS_BETWEEN)
        try:
            last = float(path.read_text(encoding="ascii"))
        except (OSError, ValueError):
            last = 0.0
        wait = min(gap, last + gap - time.time())  # a clock that was set back never makes the pause longer
        if wait > 0:
            time.sleep(wait)
        with contextlib.suppress(OSError):
            path.write_text(repr(time.time()), encoding="ascii")
        yield
    finally:
        held.__exit__(None, None, None)


class Restricted(SourceError):
    """An address Rolekeel does not request (access.refusal). Never read as "there is no robots file"."""

    def __init__(self, message):
        super().__init__(message, "restricted")


class Moved(SourceError):
    """An address a person named answered with a redirect: the new one is judged before it is asked."""

    def __init__(self, url):
        super().__init__("The page has moved.")
        self.url = url


class _CheckedRedirects(urllib.request.HTTPRedirectHandler):
    """A redirect is a request too. An address a person named is not followed here at all (read_named does it, with
    every check); a source's own redirect is followed only to an address that may be requested."""

    def redirect_request(self, request, fp, code, message, headers, newurl):
        if getattr(_reading, "named", False):
            return None  # urllib then raises the 3xx, which download turns into Moved
        reason = access.refusal(newurl)
        if reason:
            raise Restricted("The source redirected to an address that is not requested. " + reason)
        if _site(newurl) == _site(request.full_url):
            _wait_turn(newurl)
        else:  # the lock of the first host is held already; take the new one only for its pause
            with _across_programs(newurl):
                _wait_turn(newurl)
        return super().redirect_request(request, fp, code, message, headers, newurl)


urllib.request.install_opener(urllib.request.build_opener(_CheckedRedirects()))


class Unchanged(SourceError):
    """The server answered 304 to a conditional request: nothing changed since the last reading."""

    def __init__(self):
        super().__init__("The source says nothing changed since the last reading (304).", "unchanged")


_reading = threading.local()  # what the reading in this thread may ask conditionally, and what the server sent back
_VALIDATORS = (("etag", "ETag", "If-None-Match"), ("modified", "Last-Modified", "If-Modified-Since"))


@contextlib.contextmanager
def conditional(known=None):
    """Within the block, a request to an address in `known` ({address: {"etag", "modified"}}) carries If-None-Match and
    If-Modified-Since, and a 304 raises Unchanged. Yields a dict that collects the validators the servers send."""
    before = (getattr(_reading, "known", None), getattr(_reading, "seen", None))
    _reading.known, _reading.seen = dict(known or {}), {}
    try:
        yield _reading.seen
    finally:
        _reading.known, _reading.seen = before


def _validator(value):
    return value if isinstance(value, str) and 0 < len(value) <= 300 and value.isprintable() else ""


def host_of(kind, board):
    """The host a reading of this source asks, or "" when it asks none (a file) or the address is not usable."""
    try:
        if kind == "rss":
            return urllib.parse.urlsplit(str(board)).netloc.lower()
        if kind in _URLS:
            return urllib.parse.urlsplit(_URLS[kind].format(_check_name(board))).netloc.lower()
    except (WorkspaceError, ValueError, IndexError, KeyError):
        pass
    return ""


def _plain_network(error):
    """What a failed request means, in words (never "[WinError 10061] ..."): it did not get through, so nothing was read."""
    reason = getattr(error, "reason", error)
    text = str(reason).lower()
    if isinstance(reason, socket.gaierror) or "getaddrinfo" in text or "name or service" in text or "11001" in text:
        return "no internet connection, or the address does not exist"
    if isinstance(reason, (TimeoutError, socket.timeout)) or "timed out" in text:
        return "the site took too long to answer"
    if isinstance(reason, ConnectionRefusedError) or "10061" in text or "refused" in text:
        return "the site did not accept the connection"
    if isinstance(reason, ssl.SSLError) or "certificate" in text or "ssl" in text:
        return "a secure connection to the site could not be made"
    if isinstance(reason, ConnectionError) or "10054" in text or "10053" in text:
        return "the connection was interrupted"
    if isinstance(error, (http.client.HTTPException, ValueError)):
        return "the site's answer could not be understood"
    return "the site did not answer"


def download(url, timeout=30):
    if not url.startswith("https://"):
        raise WorkspaceError("Sources are read over https only.")
    reason = access.refusal(url)
    if reason:
        raise Restricted(reason)
    with _host_lock(url), _across_programs(url):
        _wait_turn(url)
        return _answer_of(url, timeout)


def _answer_of(url, timeout):
    headers, known = {"User-Agent": AGENT}, (getattr(_reading, "known", None) or {}).get(url) or {}
    for field, header, name in _VALIDATORS:
        if _validator(known.get(field)):
            headers[name] = known[field]
    request = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            if not response.geturl().startswith("https://"):
                raise SourceError("The source redirected to an unencrypted address.")
            data = response.read(_LARGEST + 1)
            seen, sent = getattr(_reading, "seen", None), getattr(response, "headers", None)
            if seen is not None and sent is not None and not url.endswith("/robots.txt"):
                found = {field: _validator(sent.get(header)) for field, header, _ in _VALIDATORS}
                found = {k: v for k, v in found.items() if v}
                if found:
                    seen[url] = found
    except urllib.error.HTTPError as error:
        if error.code == 304 and len(headers) > 1:
            raise Unchanged()
        if error.code in _REDIRECTS and getattr(_reading, "named", False):
            target = error.headers.get("Location") if error.headers else None
            if target:
                error.close()
                raise Moved(urllib.parse.urljoin(url, target))
        wait = error.headers.get("Retry-After") if error.headers else None
        kind = "gone" if error.code in (404, 410) else "refused" if error.code in (401, 403, 429) else "unreachable"
        raise SourceError(f"The source answered {error.code}" + (f" (retry after {wait} s)." if wait else "."), kind,
                          int(wait) if str(wait or "").isdigit() else 0)
    except SourceError:
        raise
    except (urllib.error.URLError, http.client.HTTPException, TimeoutError, OSError, ValueError) as error:
        raise SourceError(f"Could not read the source: {_plain_network(error)}. Check your internet connection, "
                          "then try again later.")
    if len(data) > _LARGEST:
        raise SourceError("The source's answer is implausibly large.")
    return data


def _rules(text):
    """-> [(allowed, path pattern)] of the group for Rolekeel, else the group for everyone."""
    groups, names, open_ = {}, [], False
    for line in text.splitlines():
        key, colon, value = line.split("#", 1)[0].partition(":")
        key, value = key.strip().lower(), value.strip()
        if not colon:
            continue
        if key == "user-agent":
            if open_:
                names, open_ = [], False
            names.append(value.lower())
            groups.setdefault(names[-1], [])
        elif key in ("allow", "disallow"):
            open_ = True
            if value:
                for name in names:
                    groups[name].append((key == "allow", value))
    return groups.get(AGENT, groups.get("*", []))


def robots_allow(url, timeout=30, fetch=None):
    """RFC 9309: no robots file (4xx) allows; a server error or no answer does not. "*" and "$" are honoured and the
    longest matching rule wins (urllib.robotparser does neither before Python 3.14)."""
    parts = urllib.parse.urlsplit(url)
    try:
        text = (fetch or download)(f"https://{parts.netloc}/robots.txt", timeout).decode("utf-8-sig", "replace")
    except SourceError as error:
        return error.kind in ("gone", "refused") and "429" not in str(error)
    path = (parts.path or "/") + (f"?{parts.query}" if parts.query else "")
    best = (0, True)
    for allowed, rule in _rules(text):
        body = rule[:-1] if rule.endswith("$") else rule
        pattern = ".*?".join(map(re.escape, body.split("*"))) + ("$" if rule.endswith("$") else "")
        if re.match(pattern, path):
            best = max(best, (len(rule), allowed))
    return best[1]


def read_named(url, timeout, get, robots_message):
    """An address a person gave, or that a source names per employer: permitted, allowed by its site's robots.txt, and
    the same again for every address it redirects to, before that address is asked."""
    for _ in range(MOST_REDIRECTS + 1):
        reason = access.refusal(url)
        if reason:
            raise Restricted(reason)
        if not robots_allow(url, timeout, get):
            raise SourceError(robots_message, "refused")
        before = getattr(_reading, "named", False)
        _reading.named = True
        try:
            return get(url, timeout)
        except Moved as moved:
            url = moved.url
        finally:
            _reading.named = before
    raise SourceError("The address redirects too many times. Open it yourself and paste the text.")


def _json(data):
    try:
        return json.loads(data.decode("utf-8-sig"))
    except (UnicodeDecodeError, ValueError):
        raise SourceError("The source did not answer with the expected data.")


def _xml(data):
    try:
        return storage.parse_xml(data)
    except ValueError as error:
        raise SourceError(f"The source did not answer with the expected data ({error}).")


_URLS = {"greenhouse": "https://boards-api.greenhouse.io/v1/boards/{}/jobs?content=true",
         "lever": "https://api.lever.co/v0/postings/{}?mode=json",
         "lever-eu": "https://api.eu.lever.co/v0/postings/{}?mode=json",
         "ashby": "https://api.ashbyhq.com/posting-api/job-board/{}?includeCompensation=true",
         "personio": "https://{}.jobs.personio.de/xml?language=en",
         "recruitee": "https://{}.recruitee.com/api/offers/",
         "workable": "https://www.workable.com/api/accounts/{}?details=true",
         "arbeitnow": "https://www.arbeitnow.com/api/job-board-api",
         "jobicy": "https://jobicy.com/api/jobs?count=100&tag={}",
         "himalayas": "https://himalayas.app/jobs/api/search?q={}&sort=recent",
         "jobtech": "https://jobsearch.api.jobtechdev.se/search?q={}&limit=100&sort=pubdate-desc",
         "teaching-vacancies": "https://teaching-vacancies.service.gov.uk/api/v1/jobs.json",
         "remotive": "https://remotive.com/api/remote-jobs",
         "remoteok": "https://remoteok.com/api",
         "weworkremotely": "https://weworkremotely.com/remote-jobs.rss",
         "us-seasonal": "https://api.seasonaljobs.dol.gov/datahub-search/sjCaseData/zip/h2b/{}"}
_SINGLE = {"greenhouse": "https://boards-api.greenhouse.io/v1/boards/{}/jobs/{}",
           "lever": "https://api.lever.co/v0/postings/{}/{}",
           "lever-eu": "https://api.eu.lever.co/v0/postings/{}/{}"}
# absence from the list means removed
COMPLETE = ("greenhouse", "lever", "lever-eu", "ashby", "personio")
# recruitee and workable boards were read live, but nothing says their lists are whole, so absence there closes nothing
LIVE = COMPLETE + ("rss", "jobicy", "arbeitnow", "himalayas", "recruitee", "workable", "jobtech",
                   "teaching-vacancies", "remotive", "remoteok", "weworkremotely",
                   "us-seasonal")  # presence: it is open
# Documented for the employer's own careers site, or not clearly for third-party programs (docs/SOURCES.md): read when
# the user adds one, never offered as a source. "rss" stands for the Teamtailor feeds found in listings.
UNCLEAR = ("greenhouse", "lever", "lever-eu", "ashby", "personio", "recruitee", "workable", "rss")
# Seconds between two readings of a source. Jobicy's API notes ask to start a synchronization no more than once an hour.
# Arbeitnow names no figure we know of: its whole list is dozens of requests and it answers 429 when asked too much, so
# the quarter of an hour is our own caution.
# Remotive asks for no more than 4 reads a day (its API notice), RemoteOK names no figure: an hour is our caution.
# We Work Remotely names no figure: an hour is our caution.
# The U.S. seasonal file is made once a day.
LEAST_SECONDS = {"us-seasonal": 43200, "jobicy": 3600, "arbeitnow": 900, "remotive": 21600, "remoteok": 3600, "weworkremotely": 3600}
# Sources that ask to be named and linked: shown next to their vacancies.
CREDIT = {"arbeitnow": ("Arbeitnow", "https://www.arbeitnow.com"), "jobicy": ("Jobicy", "https://jobicy.com"),
          "himalayas": ("Himalayas", "https://himalayas.app"), "remotive": ("Remotive", "https://remotive.com"),
          "remoteok": ("Remote OK", "https://remoteok.com"),
          "teaching-vacancies": ("Teaching Vacancies. Contains public sector information licensed under the "
                                 "Open Government Licence v3.0", "https://teaching-vacancies.service.gov.uk"),
          "nhs-jobs": ("NHS Jobs", "https://www.jobs.nhs.uk"),
          "weworkremotely": ("We Work Remotely", "https://weworkremotely.com"),
          "us-seasonal": ("SeasonalJobs.dol.gov, U.S. Department of Labor", "https://seasonaljobs.dol.gov")}
# The most pages one search reads of a paged list, newest first, whatever budget you set: Arbeitnow sends 50 to 300
# entries a page and has refused a long reading; Teaching Vacancies and Jobicy send 100, as does one JobTech request.
PAGES = {"arbeitnow": 14, "teaching-vacancies": 60}
MOST_PAGES = {**PAGES, "jobicy": 5, "jobtech": 5}
_CURSOR_HOURS = 23  # Jobicy's cursor stays valid for 24 hours
_JOBTECH_LAST = 2000  # the largest offset JobTech's API accepts

# A source that is off until you have seen its terms and said yes. A source you had already saved keeps working.
TERMS = {"arbeitnow": {
    "name": "Arbeitnow",
    "text": ("Arbeitnow's terms ask for a link back to Arbeitnow, which Rolekeel shows beside its jobs. Its API page "
             "asks anyone using the API commercially to agree a monthly fee with them. Its terms give a licence for its "
             "website for personal, non-commercial viewing only, say API permission can be revoked at any time, and "
             "give no warranty. Rolekeel's own licence gives you no rights over Arbeitnow's data."),
    "links": [["Arbeitnow's terms", "https://www.arbeitnow.com/terms"],
              ["Arbeitnow's API page", "https://www.arbeitnow.com/blog/job-board-api"]]}}
# Their terms ask that closed or expired postings are removed, so the lists no longer show them
REMOVE_EXPIRED = ("himalayas",)
RECRUITEE_ENDS = date(2027, 2, 10)
_RECRUITEE_BEFORE = ("From 10 February 2027 Recruitee answers only with a token the employer creates in its own "
                     "account. As a job seeker you normally cannot get one, so Rolekeel will stop reading Recruitee "
                     "sources then. Jobs already found stay; add later ones by hand from the employer's careers page.")
_RECRUITEE_AFTER = ("Recruitee answers only with the employer's own token since 10 February 2027, which you normally "
                    "cannot get, so Rolekeel no longer reads it. Open the employer's careers page and add jobs by "
                    "hand, then remove this source.")


def terms_text(kind):
    found = TERMS[kind]
    return found["text"] + " " + " ".join(f"{label}: {url}" for label, url in found["links"])


def retired(kind, today=None):
    """-> why this kind is not requested any more, or ""."""
    if kind == "recruitee" and (today or date.today()) >= RECRUITEE_ENDS:
        return _RECRUITEE_AFTER
    return RETIRED.get(kind, "")


def notice(kind, today=None):
    """-> what to show beside a source of this kind: why it is not read, an announced end, or its terms."""
    return (retired(kind, today) or (_RECRUITEE_BEFORE if kind == "recruitee" else "")
            or (terms_text(kind) if kind in TERMS else ""))
# The country such a list is about. A search that leaves that country out reads only the first AWAY_PAGES.
HOME = {"arbeitnow": "DE", "teaching-vacancies": "GB"}
AWAY_PAGES = 5
CHECK_PAGES = {"arbeitnow": 12, "teaching-vacancies": 20}  # the most "Check now" reads looking for one vacancy
# a board address that holds nothing: said by name instead of by number
_NAMED = {"greenhouse": "Greenhouse", "lever": "Lever", "lever-eu": "Lever (EU)", "ashby": "Ashby",
          "personio": "Personio", "recruitee": "Recruitee", "workable": "Workable"}


def from_file(path):
    """A JSON list of vacancies from anywhere: your own export, a spreadsheet conversion, another tool."""
    name = Path(path).name
    how = (f"{name}: a file source must be a JSON file, a list of vacancies, each with company, title and description "
           "(set under Sources, kind \"file\"). ")
    try:
        text = Path(path).expanduser().read_text(encoding="utf-8-sig")
    except FileNotFoundError:
        raise WorkspaceError(f"Source file not found: {name}")
    except UnicodeDecodeError:
        raise WorkspaceError(how + "It is not text, so it was not read.")
    except PermissionError as error:
        raise WorkspaceError(f"{name} cannot be opened: {error.strerror or 'the system refused it'}.")
    except OSError as error:
        raise WorkspaceError(f"{name} cannot be read: {error.strerror or error}.")
    try:
        data = json.loads(text)
        starts_like_xml = False
    except ValueError as error:
        starts_like_xml = text.lstrip().startswith("<")
        shape = ("It looks like XML or an RSS feed: add it as a source of kind rss with its https address instead."
                 if starts_like_xml else
                 "It looks like a table (CSV): convert it to JSON first." if name.lower().endswith((".csv", ".tsv")) else
                 f"It is not valid JSON ({error}).")
        raise WorkspaceError(how + shape)
    del text  # the postings are held once, not twice, while a long file is judged
    if not (isinstance(data, list) and all(isinstance(item, dict) for item in data)):
        raise WorkspaceError(how + "This file holds JSON, but not a list of vacancies.")
    return [item for item in data if item.get("company") and item.get("title") and item.get("description")]


KINDS = (*_URLS, "rss", "file")
# Kinds that earlier builds read and this one does not. A saved source stays in sources.toml and is never requested.
RETIRED = {"nhs-jobs": "Rolekeel no longer reads NHS Jobs automatically: its terms do not clearly allow it. Search at "
                       "https://www.jobs.nhs.uk and add the jobs you want by hand, then remove this source."}


def fetch(kind, board, timeout=30, company="", get=None, countries=(), pages=None, resume=None, deadline=None):
    """The vacancies a source lists now (see Listing.cut). `countries` narrows a himalayas search and shortens an
    arbeitnow or teaching-vacancies reading that is about a country you do not search.

    For a paged list: `pages` is the most to read (never above MOST_PAGES), `resume` is Listing.resume of the last
    reading, and no further page is asked for after `deadline` (time.monotonic())."""
    get = get or download
    if retired(kind):
        raise SourceError(retired(kind), "refused")
    if kind not in KINDS:
        raise WorkspaceError(f"Source kind must be one of: {', '.join(sorted(KINDS))}.")
    if kind == "file":
        return from_file(board)
    if kind == "rss":
        if not str(board).startswith("https://"):
            raise WorkspaceError("For rss, give the feed's https address.")
        try:
            data = read_named(board, timeout, get, "The site's robots.txt does not allow reading this feed.")
        except SourceError as error:
            if error.kind == "restricted":  # a source saved before the site was refused
                raise Restricted(f"{error} Remove this source.")
            if error.kind == "gone":
                raise SourceError("There is no feed at that address (404). Check it for a typing mistake.", "gone")
            raise
        return parse(kind, board, _xml(data), company)
    most = max(1, min(pages or MOST_PAGES.get(kind, 1), MOST_PAGES.get(kind, 1)))
    if kind in PAGES:
        if countries and HOME[kind] not in countries:
            most = min(most, AWAY_PAGES)
        return _pages(kind, board, _URLS[kind], timeout, get, most, resume=resume, deadline=deadline)
    if kind == "himalayas":
        return _search(board, timeout, company, get, countries)
    if kind == "weworkremotely":
        return parse(kind, board, _xml(get(_URLS[kind], timeout)), company)
    if kind == "us-seasonal":  # a file per day; today's may not be there yet
        for back in range(4):
            day = datetime.now(timezone.utc).date() - timedelta(days=back)
            try:
                data = get(_URLS[kind].format(day.isoformat()), timeout)
            except SourceError as error:
                if error.kind == "gone" and back < 3:
                    continue
                raise
            return parse(kind, board, _zipped_json(data), company)
    if kind == "jobtech":
        return _jobtech_search(_words(board, kind), timeout, company, get, most, resume, deadline)
    if kind == "jobicy":
        return _jobicy_feed(urllib.parse.quote_plus(_words(board, kind)), board, timeout, company, get, most, resume, deadline)
    url = _URLS[kind].format(_check_name(board))
    try:
        if kind in ("personio", "recruitee"):  # each employer has its own host
            data = read_named(url, timeout, get, "This employer's site does not allow automated reading (robots.txt).")
        else:
            data = get(url, timeout)
    except SourceError as error:
        if kind == "recruitee" and error.kind == "refused" and "401" in str(error):
            raise SourceError("Recruitee now asks for the employer's token (401). Rolekeel uses none: remove this "
                              "source and add the employer's jobs by hand.", "refused")
        if error.kind == "gone" and kind in _NAMED:
            raise SourceError(f"{_NAMED[kind]} has no careers page named '{board}' (404). Check the spelling against "
                              "the address of the employer's own list of jobs.", "gone")
        raise
    payload = _xml(data) if kind == "personio" else _json(data)
    return parse(kind, board, payload, company)


# One search at a time runs in a window: whether it was asked to stop, and where it has got to. A stopped list is
# kept as far as it was read, like one that ran out of time, and the next search goes on from there.
WATCH = {"stop": threading.Event(), "count": None}


def _walk(read, first, ahead, most, deadline, resume, number, wanted=None):
    """Read a newest-first list page by page: from its start, and, where an earlier search stopped part way, jump
    to that place once the start has caught up with what that search saw. A later page that cannot be read keeps the
    earlier ones.

    read(token) -> (entries, the next token or None, total or None); number(entry) -> the entry's id;
    ahead(saved, following, overlap) -> the token to go on with after the jump. `overlap`: step a page back, which is
    left out when no page would then remain for anything new.
    -> (entries, total, the token still to read or None, whether the jump was made, ids of the first page)."""
    saved = (resume or {}).get("next")
    known = set((resume or {}).get("head") or ())
    entries, total, head, token, used, jumped = [], None, [], first, 0, False
    while token is not None:
        try:
            page, following, count = read(token)
        except SourceError:
            if not used:
                raise
            if jumped and token == saved:
                token = None  # the saved place no longer works: the next search starts over
            break
        used += 1
        entries += page
        total = count if count is not None else total
        ids = [str(number(x)) for x in page if isinstance(x, dict)]
        head = head or ids[:50]
        if WATCH["count"]:
            WATCH["count"](len(entries))
        if following is not None and saved is not None and not jumped and known.intersection(ids):
            jumped, following = True, ahead(saved, following, most - used > 1)
        token = following
        if wanted and wanted in ids or used >= most or deadline and time.monotonic() > deadline or WATCH["stop"].is_set():
            break
    return entries, total, token, jumped, head


def _paged(found, entries, total, token, jumped, head):
    if token is not None:
        found.cut = {"read": len(entries), "total": total if total and total > len(entries) else None}
        found.resume = {"next": token, "head": head, "at": time.time()}
    found.sliced = jumped
    return found


def _page_of(url):
    match = re.search(r"[?&]page=(\d+)", str(url))
    return int(match.group(1)) if match else 0


def _later_page(saved, following, overlap):
    """Where we stopped, or one page before, as postings that were removed move the rest up."""
    page = _page_of(saved) - overlap
    if not _page_of(following) or page <= _page_of(following):
        return following
    return re.sub(r"([?&]page=)\d+", lambda m: m.group(1) + str(page), following)


def _pages(kind, board, url, timeout, get, most, wanted=None, resume=None, deadline=None):
    """Follow the source's own "next" links, on the same host only, for at most `most` pages. A later page that cannot
    be read keeps the earlier ones, as a cut-off list. `wanted`: stop as soon as this vacancy has been read."""
    host = urllib.parse.urlsplit(url).netloc

    def read(address):
        data = _json(get(address, timeout))
        if not (isinstance(data, dict) and isinstance(data.get("data"), list)):
            raise SourceError("The source did not answer with the expected data.")
        meta = data.get("meta")
        count = meta.get("count") if isinstance(meta, dict) else None
        following = str((data.get("links") or {}).get("next") or "")
        if urllib.parse.urlsplit(following)[:2] != ("https", host):
            following = None
        return data["data"], following, count if isinstance(count, int) else None

    if resume and urllib.parse.urlsplit(str(resume.get("next")))[:2] != ("https", host):
        resume = None

    def number(item):
        return next(iter(listed_ids(parse(kind, board, {"data": [item]}))), "")

    entries, total, token, jumped, head = _walk(read, url, _later_page, most, deadline, resume, number, wanted)
    return _paged(parse(kind, board, {"data": entries}), entries, total, token, jumped, head)


def _jobtech_search(words, timeout, company, get, most, resume, deadline):
    url = _URLS["jobtech"].format(urllib.parse.quote_plus(words))

    def read(offset):
        data = _json(get(url + (f"&offset={offset}" if offset else ""), timeout))
        if not (isinstance(data, dict) and isinstance(data.get("hits"), list)):
            raise SourceError("The source did not answer with the expected data.")
        total = data.get("total")
        total = total.get("value") if isinstance(total, dict) else None
        total = total if isinstance(total, int) else None
        more = len(data["hits"]) >= 100 and (total is None or total > offset + len(data["hits"]))
        following = offset + 100 if more and offset + 100 <= _JOBTECH_LAST else None
        return data["hits"], following, total

    entries, total, token, jumped, head = _walk(read, 0, lambda saved, following, overlap: max(following, saved - 100 * overlap), most,
                                                deadline, resume, lambda x: x.get("id"))
    found = _paged(parse("jobtech", words, {"hits": entries}, company), entries, total, token, jumped, head)
    if token is None and not jumped and total and total > len(entries):  # beyond what the API lets anyone page to
        found.cut = {"read": len(entries), "total": total}
    return found


def _jobicy_feed(quoted, board, timeout, company, get, most, resume, deadline):
    url = _URLS["jobicy"].format(quoted)
    if resume and time.time() - resume.get("at", 0) > _CURSOR_HOURS * 3600:
        resume = None

    def read(cursor):
        data = _json(get(url + (f"&cursor={urllib.parse.quote(cursor, safe='')}" if cursor else ""), timeout))
        if not (isinstance(data, dict) and isinstance(data.get("jobs"), list)):
            raise SourceError("The source did not answer with the expected data.")
        following = data.get("nextCursor")
        return data["jobs"], following if isinstance(following, str) and following else None, None

    entries, total, token, jumped, head = _walk(read, "", lambda saved, following, overlap: saved, most, deadline, resume,
                                                lambda x: x.get("id"))
    found = _paged(parse("jobicy", board, {"jobs": entries}, company), entries, total, token, jumped, head)
    if token is not None and resume and (jumped or token == resume.get("next")):
        found.resume["at"] = resume.get("at", 0)  # the cursor is as old as the first request of its reading
    return found


def _words(words, kind):
    words = str(words or "").strip()
    if not 0 < len(words) <= 80:
        raise WorkspaceError(f"For {kind}, give the words to search for (at most 80 characters).")
    return words


HIMALAYAS_COUNTRIES = 3  # one request each; with more countries than this, one unfiltered search is made


def _search(words, timeout, company, get, countries=()):
    """Himalayas: `words` is what to search for, for example "data analyst". Only the newest 20 are read: its
    robots.txt shuts out addresses with a page number."""
    words = _words(words, "himalayas")
    url = _URLS["himalayas"].format(urllib.parse.quote_plus(words))
    wanted = sorted(countries)
    asked = [f"{url}&country={c}" for c in wanted] if 0 < len(wanted) <= HIMALAYAS_COUNTRIES else [url]
    entries, totals = {}, []
    for address in asked:
        data = _json(get(address, timeout))
        if not (isinstance(data, dict) and isinstance(data.get("jobs"), list)):
            raise SourceError("The source did not answer with the expected data.")
        totals.append((data.get("totalCount"), len(data["jobs"])))
        for item in data["jobs"]:
            entries.setdefault(str(item.get("guid") or item.get("applicationLink")), item)
    found = parse("himalayas", words, {"jobs": list(entries.values())}, company)
    if any(total > sent if isinstance(total, int) else sent >= 20 for total, sent in totals):
        # one job can be listed for two countries, so the totals of several searches are not added up
        total = totals[0][0] if len(totals) == 1 else None
        found.cut = {"read": len(entries), "total": total if isinstance(total, int) else None}
    return found


def check_one(kind, board, requisition_id, timeout=30, get=None):
    """Is this one vacancy still listed? -> (open | closed | inaccessible | unverified, what was observed)."""
    get = get or download
    if retired(kind):
        return UNVERIFIED, "Rolekeel no longer checks this source; open the posting"
    try:
        if kind in _SINGLE:
            url = _SINGLE[kind].format(_check_name(board), urllib.parse.quote(str(requisition_id), safe=""))
            try:
                get(url, timeout)
                return OPEN, "the employer's board still returns it"
            except SourceError as error:
                if error.kind != "gone":
                    return INACCESSIBLE, str(error)
            fetch(kind, board, timeout, get=get)  # a 404 counts only if the board itself still answers
            return CLOSED, "removed: the board answers, but not for this vacancy"
        if kind == "jobicy":
            data = _json(get(f"https://jobicy.com/api/jobs/status?ids={int(requisition_id)}", timeout))
            items = data.get("jobs") if isinstance(data, dict) else None
            word = next((str(j.get("status")).lower() for j in items or [] if isinstance(j, dict)
                         and str(j.get("id")) == str(requisition_id)), "")
            if word == "active":
                return OPEN, "Jobicy reports it active"
            if word in ("closed", "expired", "inactive", "removed"):
                return CLOSED, f"Jobicy reports it {word}"
            return UNVERIFIED, "Jobicy does not know its state"
        if kind == "jobtech":
            url = f"https://jobsearch.api.jobtechdev.se/ad/{urllib.parse.quote(str(requisition_id), safe='')}"
            try:
                found = _json(get(url, timeout))
            except SourceError as error:
                if error.kind != "gone":
                    return INACCESSIBLE, str(error)
                return UNVERIFIED, "the service no longer returns it; open the posting"
            if not isinstance(found, dict) or str(found.get("id")) != str(requisition_id):
                return UNVERIFIED, "the service's answer says nothing about it"
            return (CLOSED, "the service reports it removed") if found.get("removed") else (OPEN, "still published")
        jobs = (_pages(kind, board, _URLS[kind], timeout, get, CHECK_PAGES[kind], str(requisition_id)) if kind in PAGES
                else fetch(kind, board, timeout, get=get))
    except (WorkspaceError, ValueError) as error:
        return INACCESSIBLE, str(error)
    if str(requisition_id) in listed_ids(jobs):
        return OPEN, "still listed"
    if kind in COMPLETE and jobs:
        return CLOSED, "no longer listed on the employer's board"
    return UNVERIFIED, "not in the listing, which does not prove it is closed; open the posting"


def slug(job):
    """A vacancy id made of a-z, 0-9 and '-'. Names in other writing systems get a stable short code instead."""
    folded = wording.fold(f"{job['company']} {job['title']}")  # accents come off; other alphabets are transliterated or hashed
    words = re.findall(r"[a-z0-9]+", folded.lower())
    name = "-".join(words)[:50].strip("-")
    number = str(job.get("requisition_id", ""))
    if "/" in number or ":" in number:
        tail = hashlib.sha256(number.encode()).hexdigest()[:8]
    else:
        tail = re.sub(r"[^a-z0-9]", "", number.lower())[-8:]
    if not name or (not tail and not folded.isascii()):
        key = "|".join(str(job.get(k, "")) for k in ("company", "title", "location", "url"))
        name = "-".join(filter(None, [name or "job", hashlib.sha256(key.encode()).hexdigest()[:8]]))
    return name + (f"-{tail}" if tail else "")
