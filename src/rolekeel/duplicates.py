"""History-wide duplicate detection: have I already seen or applied to this vacancy?

Compares employer, requisition ID, canonical URL, title and place. An unreadable history gives NEEDS_REVIEW,
never NEW.
"""
import re
import unicodedata

from .schema import code

NEW, ALREADY_APPLIED, PREVIOUSLY_REJECTED = "NEW", "ALREADY_APPLIED", "PREVIOUSLY_REJECTED"
PREVIOUSLY_SEEN, NEEDS_REVIEW = "PREVIOUSLY_SEEN", "NEEDS_REVIEW"
BLOCKING = (ALREADY_APPLIED, PREVIOUSLY_REJECTED)
APPLIED_STATUSES = {"applied", "assessment", "interview", "offer", "withdrawn"}

# letters that Unicode does not decompose
_PLAIN = str.maketrans({"ł": "l", "ø": "o", "đ": "d", "æ": "ae", "œ": "oe", "ı": "i", "ħ": "h"})
# company forms written without spaces
_ATTACHED = re.compile(r"股份有限公司|株式会社|有限会社|合同会社|有限公司|주식회사|\(주\)")
_UMLAUTS = str.maketrans({"ä": "ae", "ö": "oe", "ü": "ue", "ß": "ss"})
# Company-form words from several markets; they say nothing about which employer it is.
_LEGAL = {"gmbh", "ag", "se", "ltd", "limited", "inc", "llc", "llp", "kg", "co", "mbh", "ug", "plc", "sa", "bv", "nv", "group",
          "ev", "pvt", "private", "pte", "pty", "sarl", "sas", "srl", "spa", "oy", "oyj", "aps", "kk", "sdn", "bhd", "jsc",
          "fze", "fzco", "fzllc", "ltda", "corp", "corporation", "company", "ооо", "ذمم", "شمم",
          "sp", "z", "zoo", "oo", "cv", "de"}
_GENERIC_EMPLOYER = {"deutsche", "german", "germany", "global", "international", "digital", "technology", "technologies",
                     "systems", "solutions", "services", "europe", "software", "consulting", "engineering"}
_PLACE_STOP = {"germany", "deutschland", "remote", "hybrid", "onsite", "office", "based", "europe", "home", "area"}
_GENDER = re.compile(r"\b(?:m|w|d|f|x|div|gn)(?:\s*[/|]\s*(?:m|w|d|f|x|div|gn))+\b|\ball genders\b", re.I)
# Sites that list many employers, so a shared host says nothing about two vacancies being one.
_AGGREGATORS = ("linkedin", "indeed", "stepstone", "xing", "arbeitsagentur", "arbeitnow", "glassdoor", "monster",
                "ziprecruiter", "naukri", "rozee", "seek", "bayt", "jobstreet", "reed", "totaljobs", "computrabajo",
                "greenhouse", "lever", "workable", "ashbyhq", "smartrecruiters", "myworkdayjobs")
_TRACKING = re.compile(r"(?:utm_\w*|refid|referrer|referer|source|src|trk|trackingid|gclid|fbclid)(?:=|$)", re.I)
_URL_IDS = [re.compile(r"gh_jid=(\d+)"), re.compile(r"[?&](?:id|jobid|job_id|jid|reqid)=([\w-]{4,})", re.I),
            re.compile(r"[-/](\d{5,})(?=[/?#.\-]|$)")]

# a US Department of Labor case number: its middle part is the filing day, so only the whole number names a job
_CASE_NUMBER = re.compile(r"\b[a-z]{1,2}(?:-[a-z])?-\d{3}-\d{5}-\d{6}\b")


def _fold(value, umlauts=True):
    """Lower case, one Unicode form, accents removed from Latin letters. Other writing systems are left intact."""
    text = unicodedata.normalize("NFKC", str(value or "")).casefold()
    if umlauts:
        text = text.translate(_UMLAUTS)
    text = text.translate(_PLAIN)
    kept = []
    for char in unicodedata.normalize("NFD", text):
        if unicodedata.combining(char) and kept and kept[-1].isascii():
            continue
        kept.append(char)
    return unicodedata.normalize("NFC", "".join(kept))


def _words(text):
    """Runs of letters, digits and their marks, in any writing system."""
    return "".join(c if c.isalnum() or unicodedata.category(c).startswith("M") else " " for c in text).split()


def canonical_company(name):
    text = _ATTACHED.sub(" ", _fold(re.sub(r"\([^)]*\)", " ", str(name or ""))))
    text = re.sub(r"(?<!\w)(\w)\.\s?(?=\w(?!\w))", r"\1", text)  # "S.A.", "S. A." and "B.V." are one word each
    words = _words(text)
    return " ".join(w for w in words if w not in _LEGAL)


def employer_match(a, b):
    left, right = canonical_company(a), canonical_company(b)
    if not left or not right:
        return False
    one, two = set(left.split()), set(right.split())
    if one == two:
        return True
    for small, big in ((one, two), (two, one)):  # one distinctive word inside the longer legal name
        word = next(iter(small))
        if len(small) == 1 and len(word) >= 5 and word not in _GENERIC_EMPLOYER and word in big:
            return True
    return False


# The same city under its local and English names (after accents and umlauts are folded).
_CITY = {"muenchen": "munich", "munchen": "munich", "koeln": "cologne", "koln": "cologne", "nuernberg": "nuremberg",
         "nurnberg": "nuremberg", "hannover": "hanover", "frankfurt/main": "frankfurt", "wien": "vienna",
         "zuerich": "zurich", "genf": "geneva", "praha": "prague", "warszawa": "warsaw", "krakow": "cracow",
         "lisboa": "lisbon", "milano": "milan", "roma": "rome", "torino": "turin", "bruxelles": "brussels",
         "brussel": "brussels", "antwerpen": "antwerp", "den haag": "hague", "kobenhavn": "copenhagen",
         "koebenhavn": "copenhagen", "goeteborg": "gothenburg", "goteborg": "gothenburg", "bengaluru": "bangalore",
         "gurugram": "gurgaon", "mumbai": "bombay", "sevilla": "seville", "napoli": "naples", "athina": "athens", "cassel": "kassel"}


def place_words(location):
    """Both spellings of an accented name ("Göteborg" gives "goeteborg" and "goteborg"). Short names count too."""
    text = re.sub(r"\([^)]*\)", " ", str(location or ""))
    found = set()
    for word in _words(_fold(text)) + _words(_fold(text, umlauts=False)):
        if not word.isdigit() and len(word) >= (3 if word.isascii() else 2) and word not in _PLACE_STOP:
            found.add(_CITY.get(word, word))
    return found


def title_key(title, stop=(), brackets=False):
    text = _GENDER.sub(" ", _fold(title) if brackets else re.sub(r"\([^)]*\)", " ", _fold(title)))
    words = [w for w in _words(text) if w not in stop and w not in _PLACE_STOP]
    while words and words[-1] in {"in", "at", "bei", "am", "im", "en", "em", "a"}:
        words.pop()
    return " ".join(words)


def canonical_url(url, loose=False):
    """host + path without scheme, www or known tracking parameters. Every other parameter is kept, because many sites
    tell two vacancies apart only by one (`?jk=...`, `?vacancy=...`), and so is the fragment. `loose` also drops a "ref"
    and a fragment that carry no number: they may or may not mean something, so then the titles have to agree."""
    url = re.sub(r"^https?://(?:www\.)?", "", str(url or "").strip().rstrip(".,;)"), flags=re.I)
    url, _, fragment = url.partition("#")
    url, _, query = url.partition("?")
    keep = [kv for kv in query.split("&") if kv and not _TRACKING.match(kv)]
    if loose:
        keep = [kv for kv in keep if not re.match(r"ref(?:=\D*)?$", kv, re.I)]
        if not ("/" in fragment or re.search(r"\d", fragment)):
            fragment = ""
    path = re.sub(r"/{2,}", "/", url).rstrip("/").lower()
    fragment = fragment.lower().rstrip("/")
    return path + ("?" + "&".join(sorted(keep)).lower() if keep else "") + ("#" + fragment if fragment else "")


def _identity(record):
    url = canonical_url(record.get("url"))
    rest = _CASE_NUMBER.sub("", url)
    ids = {m.group(1).lower() for rx in _URL_IDS for m in rx.finditer(rest)} | set(_CASE_NUMBER.findall(url))
    if record.get("requisition_id"):
        ids.add(str(record["requisition_id"]).lower())
    return url, ids


def compare(vacancy, record):
    """-> ('definitive' | 'probable' | None, basis)."""
    url, ids = _identity(vacancy)
    other_url, other_ids = _identity(record)
    if url and "/" in url and url == other_url:
        return "definitive", "same job URL"
    loose = canonical_url(vacancy.get("url"), loose=True)
    if (loose and "/" in loose and loose == canonical_url(record.get("url"), loose=True)
            and title_key(vacancy.get("title")) == title_key(record.get("title"))):
        return "definitive", "same job URL"
    same_employer = employer_match(vacancy.get("company"), record.get("company"))
    shared = ids & other_ids
    own_host = url and other_url and url.split("/")[0] == other_url.split("/")[0] and not any(a in url for a in _AGGREGATORS)
    if shared and (same_employer or own_host):
        return "definitive", f"same requisition ID {sorted(shared)[0]}"
    if not same_employer:
        return None, ""
    # Different numbers mean different jobs only within one system; another site numbers the same job differently.
    one_system = (url and other_url and url.split("/")[0] == other_url.split("/")[0]) or (
        vacancy.get("requisition_id") and record.get("requisition_id"))
    if ids and other_ids and not shared and one_system:
        return None, "different requisition ID"
    countries = {code(r.get("country")) for r in (vacancy, record)}
    if "" not in countries and len(countries) == 2:
        return None, "different country"
    here, there = place_words(vacancy.get("location")), place_words(record.get("location"))
    # "Tokyo" and "東京" cannot be compared, so different writing systems never prove two different places.
    comparable = {w.isascii() for w in here} & {w.isascii() for w in there}
    if here and there and here.isdisjoint(there) and comparable:
        return None, "different location"
    key = title_key(vacancy.get("title"), here | there)
    other = title_key(record.get("title"), here | there)
    if key and key == other:
        return "probable", "same employer and title"
    # "Analyst, Data" and "Data Analyst", "Developer (Java)" and "Java Developer"
    full = title_key(vacancy.get("title"), here | there, brackets=True).split()
    if len(full) > 1 and sorted(full) == sorted(title_key(record.get("title"), here | there, brackets=True).split()):
        return "probable", "same employer and the same title words in another order"
    return None, ""


class Index:
    """Finds the records that could match at all (a shared employer word, link or number), so that a long history stays
    fast. `compare` still decides."""

    def __init__(self, records):
        self.records = []
        self.keys = {}
        for record in records:
            self.add(record)

    def add(self, record):
        for key in _index_keys(record):
            self.keys.setdefault(key, set()).add(len(self.records))
        self.records.append(record)

    def has(self, vacancy):
        """Whether a record is definitively this vacancy. That takes the same link or number, so records that only
        share an employer are not compared."""
        found = set()
        for key in _index_keys(vacancy):
            if key[0] != "word":
                found |= self.keys.get(key, set())
        return any(compare(vacancy, self.records[number])[0] == "definitive" for number in found)

    def candidates(self, vacancy):
        found = set()
        for key in _index_keys(vacancy):
            found |= self.keys.get(key, set())
        return [self.records[number] for number in sorted(found)]


def _index_keys(record):
    url, ids = _identity(record)
    keys = {("word", w) for w in canonical_company(record.get("company")).split()}
    keys |= {("id", i) for i in ids}
    loose = canonical_url(record.get("url"), loose=True)
    keys |= {("url", u) for u in (url, loose) if u}
    return keys


def employer_history(vacancy, records):
    """-> what the history says about this EMPLOYER, whatever the vacancy: {"count", "last_on", "last_status", "titles"}
    or None. That a company was applied to before is not that this vacancy was; `check` answers the second question."""
    if records is None:
        return None
    index = records if isinstance(records, Index) else Index(records)
    mine = vacancy.get("company")
    rows = [r for r in index.records if r.get("status") in APPLIED_STATUSES | {"rejected", "withdrawn"}
            and employer_match(mine, r.get("company"))]
    if not rows:
        return None
    rows.sort(key=lambda r: str(r.get("applied_on") or r.get("status_on") or ""))
    last = rows[-1]
    return {"count": len(rows), "last_on": str(last.get("applied_on") or ""), "last_status": str(last.get("status") or ""),
            "titles": [str(r.get("title") or "") for r in rows[-3:]]}


def check(vacancy, records):
    """-> {"decision": ..., "evidence": [(record id, strength, basis)]}. `records` is None if history is unreadable; an
    `Index` of the history may be passed instead when many vacancies are checked."""
    if records is None:
        return {"decision": NEEDS_REVIEW, "evidence": [], "note": "history could not be read"}
    if not str(vacancy.get("company") or "").strip() or not str(vacancy.get("title") or "").strip():
        return {"decision": NEEDS_REVIEW, "evidence": [], "note": "company or title missing"}
    index = records if isinstance(records, Index) else Index(records)
    hits = []
    for record in index.candidates(vacancy):
        if record.get("id") == vacancy.get("id") and record.get("status") in (None, "", "seen"):
            continue
        strength, basis = compare(vacancy, record)
        if strength:
            hits.append((strength, str(record.get("status") or "seen").lower(), record.get("id", "?"), basis))
    hits.sort(key=lambda h: (h[0] != "definitive", h[1] not in APPLIED_STATUSES | {"rejected"}))
    decision = NEW
    if hits:
        strength, status = hits[0][0], hits[0][1]
        if strength == "definitive":
            decision = (PREVIOUSLY_REJECTED if status == "rejected"
                        else ALREADY_APPLIED if status in APPLIED_STATUSES else PREVIOUSLY_SEEN)
        else:
            decision = NEEDS_REVIEW if status in APPLIED_STATUSES | {"rejected"} else PREVIOUSLY_SEEN
    return {"decision": decision, "evidence": [(h[2], h[0], h[3]) for h in hits[:3]]}
