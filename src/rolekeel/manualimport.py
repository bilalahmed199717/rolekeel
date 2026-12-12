"""Manual vacancy import: postings you copy yourself from sites that do not allow automated reading.

You open the posting in your own browser, copy it and paste it here. Rolekeel then removes the page furniture (buttons,
"N applicants", cookie lines, "Similar jobs"), reads the header into fields, splits several postings pasted together,
and shows what it found for you to confirm before anything is stored.

Pasted text is data. Nothing in it is followed, and no address in it is ever requested: an address of a restricted
job site is only kept as a reminder to open that posting yourself and paste it.
"""
import re
import urllib.parse
from datetime import date

from . import boards, duplicates, places, postings, tracker
from .schema import WorkspaceError

# Sites that do not allow automated reading (login walls, bot checks, terms). Their addresses are never requested.
# (name used in the address, name shown)
RESTRICTED_SITES = (("linkedin", "LinkedIn"), ("indeed", "Indeed"), ("stepstone", "StepStone"), ("xing", "Xing"),
                    ("glassdoor", "Glassdoor"), ("monster", "Monster"), ("ziprecruiter", "ZipRecruiter"),
                    ("naukri", "Naukri"), ("bayt", "Bayt"), ("jobstreet", "JobStreet"), ("seek", "Seek"),
                    ("reed", "Reed"), ("totaljobs", "Totaljobs"), ("computrabajo", "Computrabajo"),
                    ("rozee", "Rozee"), ("kununu", "kununu"), ("arbeitsagentur", "Bundesagentur fuer Arbeit"),
                    ("smartrecruiters", "SmartRecruiters"), ("lnkd", "LinkedIn"))
MOST_LINKS = 200
MOST_STORED_LINKS = 500
MOST_ROWS = 100
_SECOND_LEVEL = {"co", "com", "org", "net", "ac", "gov", "edu"}
_TRACKING_PARAMS = re.compile(r"(?:utm_\w*|refid|trackingid|trk|tracking\w*|ref|referrer|src|source|gclid|fbclid|"
                              r"originalsubdomain|eboost|lipi|midtoken|midsig|otptoken|trkemail|ebp|mcid|mid)$", re.I)
_URL = re.compile(r"https?://[^\s<>\"'“”]+", re.I)


# ------------------------------------------------------------------------------------------------------------ addresses
def clean_address(text):
    """The first web address in `text`, without tracking parts, or "" when there is none. Nothing is requested."""
    found = _URL.search(str(text or ""))
    if not found:
        return ""
    raw = found.group(0).rstrip(".,;:)]}>”")
    try:
        parts = urllib.parse.urlsplit(raw)
        host = (parts.hostname or "").lower()
    except ValueError:
        return ""
    if not host or "." not in host or len(raw) > 2000:
        return ""
    keep = [q for q in parts.query.split("&") if q and not _TRACKING_PARAMS.match(q.split("=", 1)[0])]
    host_part = parts.netloc.rsplit("@", 1)[-1]  # never keep a user name or password written into an address
    return urllib.parse.urlunsplit((parts.scheme.lower(), host_part, parts.path, "&".join(keep), ""))


def _brand(host):
    labels = host.lower().strip(".").split(".")
    if len(labels) >= 3 and labels[-2] in _SECOND_LEVEL and len(labels[-1]) == 2:
        return labels[-3]
    return labels[-2] if len(labels) >= 2 else labels[0]


def source_of(url):
    """-> {"name", "restricted"} for an address. A restricted site is one Rolekeel never requests."""
    try:
        host = (urllib.parse.urlsplit(str(url or "")).hostname or "").lower()
    except ValueError:
        host = ""
    if not host:
        return {"name": "", "restricted": False}
    brand = _brand(host)
    for key, name in RESTRICTED_SITES:
        if brand == key or key == "lnkd" and host == "lnkd.in":
            return {"name": name, "restricted": True}
    return {"name": host[4:] if host.startswith("www.") else host, "restricted": False}


_GENERIC_SEGMENTS = {"jobs", "job", "view", "viewjob", "search", "collections", "stellenangebote", "stellenangebot",
                     "jobsuche", "company", "cmp", "pagead", "rc", "clk", "inline", "detail", "details", "jobdetail",
                     "en", "de", "emp", "currentjobid", "apply", "application", "recommended", "alerts", "stellen",
                     "vacancy", "vacancies", "careers", "career", "position", "positions", "opening", "openings"}


def title_from_address(url):
    """A job title the address itself carries ("senior-data-analyst-at-acme-381234" gives "Senior Data Analyst At Acme"),
    or "". An address without such a slug gives nothing."""
    try:
        path = urllib.parse.unquote(urllib.parse.urlsplit(url).path)
    except ValueError:
        return ""
    for segment in reversed([s for s in path.split("/") if s]):
        segment = re.sub(r"\.(?:html?|php|aspx?)$", "", segment, flags=re.I)
        segment = re.sub(r"^stellenangebote--", "", segment, flags=re.I)
        words = [w for w in re.split(r"[-_+\s]+", segment) if w]
        words = [w for w in words if not re.fullmatch(r"\d{4,}|[0-9a-f]{10,}|inline", w, re.I) and len(w) > 1]
        words = [w for w in words if re.search(r"[^\W\d_]", w)]
        if len(words) >= 2 and len(words) <= 14 and not {w.lower() for w in words} <= _GENERIC_SEGMENTS:
            return " ".join(w[:1].upper() + w[1:] for w in words)[:120]
    return ""


def classify_addresses(text):
    """Pasted lines -> ([unread items], number of lines that held no web address). An item is
    {"url", "source", "restricted", "title", "instruction"}. No address is requested."""
    items, seen, ignored = [], set(), 0
    for line in str(text or "").splitlines():
        if not line.strip():
            continue
        url = clean_address(line)
        if not url:
            ignored += 1
            continue
        key = duplicates.canonical_url(url, loose=True)
        if key in seen:
            continue
        seen.add(key)
        source = source_of(url)
        title = title_from_address(url)
        name = source["name"] or "a web page"
        items.append({"url": url, "source": name, "restricted": source["restricted"], "title": title,
                      "title_from_address": bool(title),
                      "instruction": f"Open it in your own browser, copy the posting from {name} and paste it into "
                                     "Add vacancies."})
        if len(items) >= MOST_LINKS:
            break
    return items, ignored


# --------------------------------------------------------------------------------------------------------------- cleanup
def _rx(*alternatives):
    return re.compile(r"^(?:" + "|".join(alternatives) + r")$", re.I)


_NOISE = (
    _rx(r"easy apply", r"apply now", r"apply", r"apply on (?:the )?company (?:web)?site", r"einfach bewerben",
        r"jetzt bewerben", r"bewerben", r"schnellbewerbung", r"auf (?:der )?unternehmenswebsite bewerben",
        r"join to apply.*", r"jetzt online bewerben"),
    _rx(r"save", r"saved", r"save (?:this )?job", r"job speichern", r"speichern", r"gespeichert", r"merken", r"share",
        r"share (?:this )?job", r"teilen", r"copy link", r"link kopieren", r"print", r"drucken",
        r"report(?: this)?(?: job)?", r"stelle melden", r"(?:diese )?anzeige melden", r"melden",
        r"not interested", r"nicht interessiert", r"hide (?:this )?job", r"report this job.*"),
    _rx(r"show more", r"show less", r"see more", r"see less", r"(?:…|\.\.\.)\s?more", r"more", r"mehr anzeigen",
        r"weniger anzeigen", r"mehr", r"weniger", r"mehr lesen", r"read more", r"read less", r"alle anzeigen",
        r"see all", r"show all"),
    _rx(r"try premium.*", r"premium", r"get premium.*", r"reactivate premium.*", r"premium testen.*",
        r"jetzt premium.*", r".*premium.{0,20}free trial.*", r"premium.{0,30}(?:kostenlos|testen).*"),
    _rx(r"promoted(?: by hirer)?", r"sponsored", r"gesponsert", r"anzeige", r"promoted by .*",
        r"actively (?:recruiting|hiring)", r"aktiv(?:e)? rekrutier\w*", r"responses managed off \w+",
        r"(?:über|via) \w+ hinaus verwaltet.*", r"be an early applicant", r"als einer der ersten bewerben"),
    _rx(r"(?:over |more than |mehr als |über )?\d[\d.,]*\+? (?:applicants?|bewerber(?:\*?innen|:innen)?|"
        r"bewerbungen|people clicked apply|clicks? on apply|personen haben .*|clicked apply).*",
        r"be among the first \d+ applicants.*", r"zu den ersten \d+ bewerber\w* gehören.*",
        r"no applicants yet", r"noch keine bewerber.*"),
    _rx(r"people you can reach out to", r"people you may know", r"meet the hiring team", r"meet the team",
        r"personen, die sie erreichen können", r"kontakte, mit denen sie .*",
        r"\d+ (?:connections?|school alumni|alumni|mutual connections?|kontakte?) .{0,40}",
        r"\d+ (?:mitarbeiter|employees) .{0,20}(?:work|arbeiten) here"),
    _rx(r"skip to main content", r"zum hauptinhalt springen", r"back to search results",
        r"zurück zu den suchergebnissen", r"back to jobs", r"zurück zur(?: stellen)?suche",
        r"(?:company )?logo(?: for .+)?", r"\d+ notifications?", r"my network", r"messaging",
        r"zurück zu allen jobs"),
)
# lines that only mean something as sign-in or consent furniture are removed when they are short
_SHORT_NOISE = re.compile(
    r"(?:sign in|log ?in|sign up|join now|join (?:linkedin|us)|anmelden|einloggen|registrieren|jetzt registrieren|"
    r"new to \w+\??|neu bei \w+\??|welcome back|willkommen zurück|forgot password|passwort vergessen|"
    r"e-?mail(?: or phone)?|e-mail oder telefon|password|passwort|continue with \w+|mit \w+ fortfahren|"
    r"sign in to .*|by clicking continue.*|mit klick auf .*weiter.*|agree (?:&|and) join|"
    r"create (?:a )?job alert.*|get notified.*|job ?alerts?.*|set alert|turn on job alerts|stellen ?alarm.*|"
    r"jobbenachrichtigung.*|benachrichtigung.*erstellen|jobs per e-?mail.*|alert erstellen)$", re.I)
_COOKIE = re.compile(r"(?:we|wir|this site|this website|diese (?:website|seite)|our site).{0,50}\bcookies?\b|"
                     r"\bcookies? (?:settings|einstellungen|policy|richtlinie|banner|preferences|akzeptieren|accept)|"
                     r"accept (?:all )?cookies|(?:alle )?cookies (?:akzeptieren|ablehnen|zulassen)|"
                     r"cookie-?(?:hinweis|einstellungen|banner|zustimmung)|"
                     r"(?:manage|change|withdraw|give) (?:your )?(?:cookie |privacy )?(?:consent|preferences)|"
                     r"einwilligung (?:verwalten|widerrufen|erteilen)|datenschutzeinstellung|accept all|"
                     r"alle akzeptieren|alles akzeptieren|nur notwendige|reject all|alle ablehnen|"
                     r"einstellungen verwalten", re.I)
_LEGAL_LINE = re.compile(r"(?:user agreement|nutzungsbedingungen|privacy policy|datenschutzerkl\u00e4rung|cookie policy).{0,40}",
                         re.I)
_PRIVACY_SHORT = re.compile(r"(?:impressum|datenschutz|privacy|terms(?: of use)?|agb|help center|hilfe|"
                            r"about|accessibility|barrierefreiheit|community guidelines|cookie policy)$", re.I)
_SIMILAR = re.compile(r"(?:similar jobs|ähnliche (?:jobs|stellen|stellenangebote|stellenanzeigen)|"
                      r"jobs you may be interested in|jobs, die sie interessieren könnten|more jobs (?:from|at) .*|"
                      r"weitere (?:jobs|stellenangebote|stellenanzeigen)(?: von| bei)? .*|people also viewed|"
                      r"andere sahen sich auch an|recommended jobs|empfohlene (?:jobs|stellen)|show similar jobs|"
                      r"other jobs you might like|das könnte sie auch interessieren|"
                      r"mehr jobs (?:von|bei) .*|jobs similar to .*)$", re.I)
_ABOUT_COMPANY = re.compile(r"(?:about the company|about (?:the )?employer|über das unternehmen|"
                            r"zum unternehmen|über den arbeitgeber)$", re.I)
_COUNT_LINE = re.compile(r"\d[\d.,]*\+?\s*(?:followers?|follower|employees?|mitarbeiter\w*|on linkedin|auf linkedin)", re.I)
_POSTED = re.compile(r"(?:(?:re)?posted|veröffentlicht|aktualisiert|updated)\b.*|vor \d+ \w+(?: veröffentlicht)?|"
                     r"\d+ (?:minutes?|hours?|days?|weeks?|months?) ago|(?:today|yesterday|heute|gestern)|just now", re.I)


_MARK = "\x00"


def _is_noise(line):
    text = line.strip(" \t•·*-–—|>")
    if not text:
        return False
    if len(text) <= 160 and any(rx.match(text) for rx in _NOISE):
        return True
    if len(text) <= 90 and _SHORT_NOISE.match(text):
        return True
    if len(text) <= 140 and _COOKIE.search(text):
        return True
    if len(text) <= 100 and _LEGAL_LINE.fullmatch(text):
        return True
    if len(text) <= 40 and _PRIVACY_SHORT.match(text):
        return True
    return not re.search(r"\w", text)  # icons and rules


def clean(text):
    """Pasted page text -> (lines of the posting, how many lines were removed, the posting's age line or "").
    Interface noise in English and German is removed; the body is kept as written."""
    raw = [re.sub(r"[​-‏⁠﻿]", "", l).replace(" ", " ").rstrip() for l in str(text or "").splitlines()]
    lines, removed, posted = [], 0, ""
    for line in raw:
        stripped = line.strip()
        if not stripped:
            if lines and lines[-1] != "":
                lines.append("")
            continue
        if _is_noise(stripped):
            removed += 1
            continue
        if _POSTED.fullmatch(stripped.strip(" •·")) and len(stripped) <= 60:
            posted = posted or stripped
            removed += 1
            continue
        pieces = [p.strip() for p in _SPLIT.split(stripped) if p.strip()]
        if pieces and len(stripped) <= 120 and all(_AGE.match(p) or _COUNTS.match(p) for p in pieces):
            posted = posted or next((p for p in pieces if _AGE.match(p)), "")
            removed += 1
            if _COUNT_LINE.search(stripped):
                lines.append(_MARK)  # a follower or employee count: the footer rule below looks for where one was
            continue
        lines.append(stripped)
    # a section of other postings, and an "About the company" footer, ends the posting
    for number, line in enumerate(lines):
        before = sum(1 for l in lines[:number] if l)
        if _SIMILAR.match(line):
            if before >= 5:
                removed += sum(1 for l in lines[number:] if l)
                lines = lines[:number]
            else:
                lines[number] = ""
                removed += 1
            break
    for number, line in enumerate(lines):
        if not _ABOUT_COMPANY.match(line):
            continue
        after = [l for l in lines[number + 1:] if l]
        near = [l for l in lines[number + 1:number + 6] if l]
        if (sum(1 for l in lines[:number] if l) >= 8 and len(after) <= 25 and any(l == _MARK or _COUNT_LINE.search(l) for l in near)):
            removed += 1 + len(after)
            lines = lines[:number]
        break
    lines = [l for l in lines if l != _MARK]
    while lines and lines[-1] == "":
        lines.pop()
    return lines, removed, posted


# ------------------------------------------------------------------------------------------------------------- the header
_SECTION = re.compile(r"(?:about the (?:job|role|position|company)|job (?:description|details|summary)|"
                      r"stellenbeschreibung|stellenangebot|über die stelle|über (?:uns|den job)|"
                      r"your (?:tasks|role|responsibilities|profile)|aufgaben|deine aufgaben|ihre aufgaben|"
                      r"responsibilities|what you(?:'ll| will) do|requirements|qualifications|anforderungen|"
                      r"ihr profil|dein profil|dein job|wir bieten|we offer|benefits|overview|"
                      r"die stelle|das bieten wir|was dich erwartet|was sie erwartet|description|"
                      r"your mission|überblick)\s*:?$", re.I)
_AGE = re.compile(r"(?:(?:re)?posted\s+)?(?:vor\s+)?\d+\s*(?:minutes?|mins?|hours?|hrs?|days?|weeks?|months?|"
                  r"minuten?|stunden?|tagen?|wochen?|monaten?)(?:\s+ago)?(?:\s+veröffentlicht)?$|"
                  r"(?:today|yesterday|heute|gestern|just now|new|neu)$", re.I)
_COUNTS = re.compile(r"(?:over |more than |mehr als |über )?\d[\d.,]*\+?\s*(?:applicants?|bewerber\w*|"
                     r"bewerbungen|people clicked apply|clicks)\b.*|\d[\d,.]*\s*[-–]\s*\d[\d,.]*\s*"
                     r"(?:employees|mitarbeiter\w*)|\d[\d.,]*\+?\s*(?:employees|mitarbeiter\w*|followers?)", re.I)
_LEVEL = re.compile(r"(?:(?:entry|mid|mid-senior|senior|junior|associate|executive|director|internship|not applicable)"
                    r"(?:[- ]level)?|berufseinsteiger|berufserfahren\w*|mit berufserfahrung|einsteiger|"
                    r"(?:level|stufe)\s*:?.*|(?:easy apply|actively hiring))$", re.I)
_TYPE_ONLY = re.compile(r"(?:full[- ]?time|part[- ]?time|contract(?:or)?|temporary|permanent|internship|volunteer|"
                        r"vollzeit|teilzeit|festanstellung|unbefristet|befristet|werkstudent\w*|praktikum|praktikant\w*|"
                        r"minijob|ausbildung|freelance|freiberuflich|working student|student(?:enjob)?|"
                        r"vollzeit/teilzeit|zeitarbeit|arbeitnehmerüberlassung|duales studium|trainee|"
                        r"direkteinstieg|berufseinstieg)(?:\s*[,/]\s*[\w\- ]+)*$", re.I)
_ARRANGEMENT = (
    ("hybrid", re.compile(r"\bhybrid\b|homeoffice möglich|home-office möglich|teilweise (?:home-?office|remote)|"
                          r"mobiles arbeiten|home-?office (?:optional|teilweise)|remote möglich", re.I)),
    ("remote", re.compile(r"\bremote\b|\b100\s?% remote|vollständig remote|\bhome-?office\b|work from home|"
                          r"fully remote|remote-first|von zu hause", re.I)),
    ("onsite", re.compile(r"\bon-?site\b|\bvor ort\b|\bpräsenz\b|\bin office\b|\bim büro\b", re.I)),
)
_PAREN = re.compile(r"\s*\(([^()]{2,40})\)\s*$")
_SPLIT = re.compile(r"\s[·•|]\s|\s[-–—]\s|\t|\s{3,}")
_AREA_SUFFIX = re.compile(r"\s+(?:und umgebung|area|metropolitan area|metropolregion|region|and surroundings|"
                          r"und umland|metro area)$", re.I)
_CUR = {"€": "EUR", "eur": "EUR", "£": "GBP", "gbp": "GBP", "usd": "USD", "us$": "USD", "chf": "CHF"}
_PERIODS = (("year", r"a year|per year|per annum|p\.?\s?a\.?|annual(?:ly)?|yearly|pro jahr|jährlich|im jahr|/\s?(?:year|yr|jahr)|"
                     r"jahresgehalt|jahresbrutto|brutto/jahr"),
            ("month", r"a month|per month|monthly|pro monat|monatlich|im monat|/\s?(?:month|mo|monat)|monatsgehalt"),
            ("week", r"a week|per week|weekly|pro woche|wöchentlich|/\s?(?:week|woche)"),
            ("day", r"a day|per day|daily|pro tag|täglich|/\s?(?:day|tag)"),
            ("hour", r"an hour|per hour|hourly|pro stunde|stündlich|/\s?(?:hour|hr|h|std|stunde)\b"))
_MONEY = re.compile(r"(?P<c1>€|eur(?![a-z])|£|gbp(?![a-z])|usd(?![a-z])|us\$|chf(?![a-z]))\s?(?P<a>\d[\d.,\s]*\d|\d)\s?(?P<ka>k)?"
                    r"(?:\s?(?:-|–|—|to|bis)\s?(?:(?:€|eur|£|gbp|usd|us\$|chf)\s?)?"
                    r"(?P<b>\d[\d.,\s]*\d|\d)\s?(?P<kb>k)?)?|"
                    r"(?P<a2>\d[\d.,]*\d|\d)\s?(?P<ka2>k)?\s?(?P<c2>€|eur(?![a-z])|£|gbp(?![a-z])|usd(?![a-z])|chf(?![a-z]))"
                    r"(?:\s?(?:-|–|—|to|bis)\s?(?P<b2>\d[\d.,]*\d|\d)\s?(?P<kb2>k)?\s?(?:€|eur|£|gbp|usd|chf)?)?",
                    re.I)


def _number(text):
    """"50,000" and "50.000" are fifty thousand, "12.50" and "12,50" are twelve and a half. None when unclear."""
    text = re.sub(r"\s", "", text)
    if not re.fullmatch(r"\d[\d.,]*", text):
        return None
    dots, commas = text.count("."), text.count(",")
    if dots and commas:
        decimal = "." if text.rfind(".") > text.rfind(",") else ","
        thousands = "," if decimal == "." else "."
        text = text.replace(thousands, "").replace(decimal, ".")
    elif dots + commas:
        mark = "." if dots else ","
        parts = text.split(mark)
        if len(parts) > 2 or len(parts[-1]) == 3 and len(parts[0]) <= 3:
            text = "".join(parts)  # thousands marks
        else:
            text = ".".join(parts)
    try:
        return float(text)
    except ValueError:
        return None


def parse_salary(text):
    """-> ({"min", "max", "currency", "period"} or None, the wording found or ""). A figure without a clear currency or
    period is reported as wording only: it is never turned into numbers."""
    for line in str(text or "").splitlines():
        found = _MONEY.search(line)
        if not found:
            continue
        wording = line.strip()[:120]
        symbol = (found.group("c1") or found.group("c2") or "").lower()
        low = found.group("a") or found.group("a2")
        high = found.group("b") or found.group("b2")
        low_k, high_k = found.group("ka") or found.group("ka2"), found.group("kb") or found.group("kb2")
        a, b = _number(low or ""), _number(high or low or "")
        if a is None or b is None:
            return None, wording
        if low_k or high_k:  # "50-60k" and "50k-60k" both mean thousands
            a, b = a * 1000 if a < 1000 else a, b * 1000 if b < 1000 else b
        period = next((name for name, rx in _PERIODS if re.search(rf"(?:^|[\s/(])(?:{rx})(?!\w)", line, re.I)), "")
        currency = _CUR.get(symbol, "")
        if not currency or not period or a <= 0 or b < a:
            return None, wording
        number = lambda x: int(x) if x == int(x) else round(x, 2)  # noqa: E731
        return {"min": number(a), "max": number(b), "currency": currency, "period": period}, wording
    return None, ""


def _arrangement_of(text):
    found = [name for name, rx in _ARRANGEMENT if rx.search(text)]
    if "hybrid" in found:
        return "hybrid"
    return found[0] if len(found) == 1 else ""


def _town(piece):
    """(location, country) when `piece` is a known place; ("", "") otherwise."""
    piece = piece.strip(" ,;")
    base = _AREA_SUFFIX.sub("", piece)
    if not base or len(base) > 70 or re.search(r"\d|@|https?:", base):
        return "", ""
    if "," in base:
        country = postings.country_of(base, unlabelled=True)
        return (piece, country) if country else ("", "")
    if postings._known_town(base):
        return piece, ""
    country = postings.country_of(base) if len(base.split()) <= 3 else ""
    return (piece, country) if country else ("", "")


def _merge_labels(lines):
    """"Job type" on one line and "Full-time" on the next are read as "Job type: Full-time"."""
    names = r"|".join(p for _, p in postings._LABELS)
    extra = (r"job type|employment type|contract type|pay|salary|gehalt|vergütung|anstellungsart|beschäftigungsart|"
             r"arbeitszeit|vertragsart|anstellung|work arrangement|arbeitsmodell")
    label = re.compile(rf"(?:{names}|{extra})\s*:?$", re.I)
    out, skip = [], False
    for number, line in enumerate(lines):
        if skip:
            skip = False
            continue
        nxt = lines[number + 1] if number + 1 < len(lines) else ""
        if label.match(line) and nxt and len(nxt) <= 120 and not label.match(nxt) and not _SECTION.match(nxt):
            out.append(f"{line.rstrip(':')}: {nxt}")
            skip = True
        else:
            out.append(line)
    return out


def read_header(lines, title=""):
    """The fields the opening lines of a posting state, in the usual layouts of job-board pages:
    "Company · City, Country (Hybrid) · 2 weeks ago · 54 applicants", title / company / place on separate lines,
    "Company - City". A field that cannot be read is not in the answer."""
    found, header = {}, []
    for line in lines:
        if not line:
            continue
        if _SECTION.match(line) or len(line) > 160 or len(header) >= 9:
            break
        header.append(line)
    if title in header:
        header = header[header.index(title) + 1:]
    unclassified = []
    for line in header:
        if re.match(r"^[^:]{2,30}:\s*\S", line) or line == title:
            continue  # labelled lines are read elsewhere
        for piece in _SPLIT.split(line):
            piece = piece.strip(" ,;")
            if not piece:
                continue
            if _AGE.match(piece):
                found.setdefault("posted", piece)
                continue
            if _COUNTS.match(piece) or _LEVEL.match(piece):
                continue
            paren = _PAREN.search(piece)
            mode = _arrangement_of(paren.group(1)) if paren else ""
            if mode and "arrangement" not in found:
                found["arrangement"] = mode
                piece = _PAREN.sub("", piece).strip(" ,;")
            if not piece:
                continue
            if _TYPE_ONLY.match(piece):
                kind = boards._employment(piece)
                if kind and "employment_type" not in found:
                    found["employment_type"] = kind
                continue
            if _MONEY.search(piece):
                continue
            only_mode = _arrangement_of(piece)
            if only_mode and len(piece.split()) <= 4 and "," not in piece:
                found.setdefault("arrangement", only_mode)
                continue
            place, country = _town(piece)
            if place and "location" not in found:
                found["location"] = place
                if country:
                    found["country"] = country
                continue
            if place:
                continue
            unclassified.append(piece)
    for piece in unclassified:
        if (len(piece) <= 80 and len(piece.split()) <= 8 and not piece.endswith((".", ":", "!", "?")) and re.search(r"[^\W\d_]", piece)
                and not _SECTION.match(piece) and not re.search(r"https?:|@", piece)):
            found["company"] = piece
            break
    return found


# --------------------------------------------------------------------------------------------------- one posting's text
_ADDRESS_ONLY = re.compile(r"^\s*(?:<)?(https?://\S+?)(?:>)?\s*$", re.I)
def _split_arrangement(location):
    """"Hamburg, Germany (Hybrid)" -> ("Hamburg, Germany", "hybrid")."""
    paren = _PAREN.search(location or "")
    mode = _arrangement_of(paren.group(1)) if paren else ""
    return (_PAREN.sub("", location).strip(" ,;"), mode) if mode else (location, "")


def read_one(text, address=""):
    """The text of one posting -> {"fields", "source", "posted", "removed", "missing", "needed", "suggested", ...}."""
    kept, url = [], ""
    for line in str(text or "").splitlines():  # a line that is only an address says where it came from; never requested
        only = _ADDRESS_ONLY.match(line)
        if only:
            url = url or clean_address(only.group(1))
        else:
            kept.append(line)
    url = url or clean_address(address)
    joined = "\n".join(kept)
    removed, posted, suggested = 0, "", {}
    if postings.looks_like_page(joined):
        found = postings.read(joined, url)  # pasted page source: read as it is, nothing is requested
        fields, suggested = dict(found["fields"]), found.get("suggested") or {}
    else:
        cleaned, removed, posted = clean(joined)
        cleaned = _merge_labels(cleaned)
        fields = postings.from_text("\n".join(cleaned), url) if any(cleaned) else {}
        suggested = fields.pop("_suggested", None) or {}
        head = read_header(cleaned, fields.get("title", ""))
        guessed = set(suggested.get("fields") or [])
        for key in ("company", "location", "country"):  # a place in the header beats a guess, never a labelled line
            if head.get(key) and (not fields.get(key) or key in guessed):
                fields[key] = head[key]
                guessed.discard(key)
        suggested = {"fields": sorted(guessed), "line": suggested.get("line", "")} if guessed else {}
        posted = posted or head.get("posted", "")
        if fields.get("location"):
            fields["location"], mode = _split_arrangement(fields["location"])
            if mode:
                head.setdefault("arrangement", mode)
        mode = head.get("arrangement") or _arrangement_of(fields.get("title", ""))
        if mode:
            fields["arrangement"] = mode
        zone = " ; ".join([fields.get("title", "")] + [l for l in cleaned if l and len(l) <= 80][:10])
        kind = boards._employment(zone) or head.get("employment_type")
        if kind:
            fields["employment_type"] = kind
        salary, wording = parse_salary("\n".join(l for l in cleaned[:30] if len(l) <= 140))
        if salary:
            fields["salary"] = salary
        elif wording:
            fields["salary_text"] = wording
    if url:
        fields["url"] = url
    fields = {k: v for k, v in fields.items() if v not in ("", None, {}, [])}
    missing = [name for name, key in (("company", "company"), ("job title", "title"), ("location", "location"),
                                      ("employment type", "employment_type"), ("description", "description"))
               if not fields.get(key)]
    return {"fields": fields, "source": source_of(fields.get("url")) if fields.get("url") else {"name": "", "restricted": False},
            "posted": posted, "removed": removed, "missing": missing,
            "needed": [m for m in missing if m in ("company", "job title", "description")],
            "suggested": suggested, "characters": len(fields.get("description", ""))}


# ------------------------------------------------------------------------------------------------------ several postings
_DIVIDER = re.compile(r"^\s*(?:-{3,}|={3,})\s*$")
_LABEL_START = re.compile(rf"(?i)^(?:{postings._label_pattern(postings._LABELS[1][1])}|"
                          rf"{postings._label_pattern(postings._LABELS[0][1])})\s*[:：]\s*\S")


def _meta_line(line):
    pieces = [p.strip() for p in _SPLIT.split(line) if p.strip()]
    return len(pieces) >= 2 and any(_AGE.match(p) or _COUNTS.match(p) for p in pieces) and len(line) <= 200


def split_blocks(text):
    """One pasted text -> a list of postings' texts. Divided by a line of --- or ===; without one, by a repeated clear
    header (a labelled "Job title:" line, or a "Company · place · 2 weeks ago · 54 applicants" line, appearing again)."""
    lines = str(text or "").replace("\r\n", "\n").replace("\r", "\n").split("\n")
    if any(_DIVIDER.match(l) for l in lines):
        blocks, current = [], []
        for line in lines:
            if _DIVIDER.match(line):
                blocks.append(current)
                current = []
            else:
                current.append(line)
        blocks.append(current)
        return ["\n".join(b).strip() for b in blocks if any(l.strip() for l in b)]
    starts = [n for n, l in enumerate(lines) if _LABEL_START.match(l.strip())]
    first = None
    if starts:  # the label that opens the first labelled block opens the others
        first = re.match(r"(?i)^([^:：]+)", lines[starts[0]].strip()).group(1).strip().lower()
        starts = [n for n in starts if re.match(r"(?i)^([^:：]+)", lines[n].strip()).group(1).strip().lower() == first]
        if len(starts) >= 2 and starts[0] <= 2:
            return _cut(lines, starts)
    metas = [n for n, l in enumerate(lines) if _meta_line(l.strip())]
    if len(metas) >= 2:
        opening = []
        for number in metas:
            start = number
            while start > 0 and number - start < 3 and lines[start - 1].strip() and len(lines[start - 1]) <= 100 \
                    and not lines[start - 1].rstrip().endswith((".", ":", "!", "?")):
                start -= 1
            opening.append(start)
        if len(set(opening)) == len(opening) and all(b - a >= 4 for a, b in zip(opening, opening[1:])):
            return _cut(lines, opening)
    whole = "\n".join(lines).strip()
    return [whole] if whole else []


def _cut(lines, starts):
    starts = sorted(set(starts))
    blocks = [lines[a:b] for a, b in zip(starts, starts[1:] + [len(lines)])]
    lead = [l for l in lines[:starts[0]] if l.strip()]
    if lead:
        blocks[0] = lines[:starts[0]] + blocks[0]
    return ["\n".join(b).strip() for b in blocks if any(l.strip() for l in b)]


# ------------------------------------------------------------------------------------------------------------- the preview
_APPLIED = duplicates.APPLIED_STATUSES | {"rejected"}


def _vacancy_view(fields):
    return {k: fields.get(k, "") for k in ("company", "title", "location", "country", "url", "requisition_id")}


def notes_for(fields, same_stored, index):
    """-> [{"kind": "saved" | "applied" | "employer", "text"}]. "saved": the same vacancy is already stored. "applied":
    your history holds this vacancy as applied or rejected. "employer": you applied to this employer before (another or
    unknown vacancy; information only, it never stops anything). `index`: a duplicates.Index of the history, or None."""
    company = fields.get("company")
    if not company:
        return []
    notes, view = [], _vacancy_view(fields)
    stored = same_stored(view) if fields.get("title") else None
    if stored:
        notes.append({"kind": "saved", "id": stored.get("id", ""),
                      "text": f"Same vacancy already saved: {stored.get('title', '')}, {stored.get('company', '')}."})
    if index is None:
        return notes
    verdict = duplicates.check(view, index) if fields.get("title") else {"decision": duplicates.NEW}
    if verdict["decision"] in duplicates.BLOCKING and not stored:
        word = "rejected" if verdict["decision"] == duplicates.PREVIOUSLY_REJECTED else "applied"
        notes.append({"kind": "applied", "text": f"Your history holds this vacancy as {word}."})
    elif not stored:
        titles = [str(r.get("title") or "an earlier job") for r in index.records
                  if str(r.get("status") or "").lower() in _APPLIED and duplicates.employer_match(company, r.get("company"))]
        if titles:
            more = f" and {len(titles) - 1} more" if len(titles) > 1 else ""
            notes.append({"kind": "employer", "text": f"You applied to this employer before: {titles[0]}{more}. "
                          "Information only."})
    return notes


def preview(ws, text, address="", same_stored=lambda vacancy: None):
    """Pasted text -> {"rows": [...], "links": [...]}. Nothing is stored or requested."""
    records = tracker.records(ws)
    index = None if records is None else duplicates.Index(records)
    postings_, links = [], []
    for block in split_blocks(text):
        if all(_ADDRESS_ONLY.match(l) or not l.strip() for l in block.splitlines()):
            links.extend(classify_addresses(block)[0])  # a block of only addresses is a list of links
        else:
            postings_.append(block)
    rows = []
    for block in postings_[:MOST_ROWS]:
        one = read_one(block, address if len(postings_) == 1 else "")
        one["number"] = len(rows) + 1
        one["notes"] = notes_for(one["fields"], same_stored, index)
        for earlier in rows:  # the same posting pasted twice
            if one["fields"].get("title") and duplicates.compare(_vacancy_view(one["fields"]), _vacancy_view(earlier["fields"]))[0]:
                one["notes"].append({"kind": "batch", "text": f"Looks the same as number {earlier['number']} in this paste."})
                break
        blocking = [n for n in one["notes"] if n["kind"] in ("saved", "applied", "batch")]
        one["suggest"] = "fix" if one["needed"] else "skip" if blocking else "add"
        rows.append(one)
    return {"rows": rows, "links": links, "more": max(0, len(postings_) - MOST_ROWS)}


# ------------------------------------------------------------------------------------------------------ addresses to open
def stored_links(ws):
    from . import appstate
    return appstate.load(ws)["links"]


def save_links(ws, items):
    """Keep addresses you have not opened yet. Returns the list that is kept. Nothing is requested."""
    from . import appstate
    data = appstate.load(ws)
    have = {duplicates.canonical_url(l["url"], loose=True) for l in data["links"]}
    today = date.today().isoformat()
    for item in items:
        key = duplicates.canonical_url(item["url"], loose=True)
        if key in have or len(data["links"]) >= MOST_STORED_LINKS:
            continue
        have.add(key)
        data["links"].append({"url": item["url"], "source": item["source"], "title": item.get("title", ""),
                              "restricted": bool(item.get("restricted")), "added": today})
    appstate.store(ws, data)
    return data["links"]


def drop_links(ws, urls):
    from . import appstate
    data = appstate.load(ws)
    gone = {duplicates.canonical_url(u, loose=True) for u in urls if u}
    data["links"] = [l for l in data["links"] if duplicates.canonical_url(l["url"], loose=True) not in gone]
    appstate.store(ws, data)
    return data["links"]


def waiting_items(ws):
    """The saved addresses as "not read yet" rows for a list. They are never recommendations."""
    return [{"url": l["url"], "source": l.get("source", ""), "title": l.get("title", ""),
             "title_from_address": bool(l.get("title")), "unread": True,
             "instruction": "Open it in your own browser, copy the posting and paste it into Add vacancies."}
            for l in stored_links(ws)]


def check_rows(rows):
    """Rows sent back from the window -> ([(fields, confirm)], [problems]). Only the fields the window may set."""
    if not isinstance(rows, list) or not rows:
        raise WorkspaceError("Nothing was chosen to add.")
    if len(rows) > MOST_ROWS:
        raise WorkspaceError(f"At most {MOST_ROWS} vacancies at a time.")
    clean_rows = []
    for row in rows:
        if not isinstance(row, dict):
            raise WorkspaceError("Expected one entry per vacancy.")
        clean_rows.append({k: row[k] for k in ("company", "title", "description", "country", "location", "url",
                                               "arrangement", "employment_type", "salary", "requisition_id") if k in row})
    return clean_rows
