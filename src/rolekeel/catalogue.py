"""Where to look for work when no program may read a source for you: a maintained list of public pages to open yourself.

`data/links.json` holds national job services, public-sector sites, professional registers, bodies that recognise
foreign qualifications and specialist boards, each with the date its address was last checked (scripts/check_links.py)
and what answered. Nothing here is requested while the program runs. The same module suggests which kinds of employer
hire for a profession, and where public lists of them can be found, so that a careers page can be added by hand.
"""
import json
import re
from pathlib import Path

from . import countries, discovery, occupations, places, relevance
from .schema import WorkspaceError

DATA = Path(__file__).with_name("data") / "links.json"
STATUS = {"ok": "answered when checked", "refused": "refuses automatic checks; open it in your browser",
          "gone": "address changed: search for the new one", "unreachable": "did not answer from the checking computer",
          "error": "answered with an error or a redirect a plain request could not follow", "moved": "address moved"}

# profession group -> (label, occupation families that belong to it)
GROUPS = {
    "health": ("Health and care", {occupations.HEALTH}),
    "education": ("Teaching and education", {occupations.EDUCATION}),
    "trades": ("Trades, building and engineering",
               {occupations.MECHANICAL, occupations.ELECTRICAL, occupations.BUILDING, occupations.CONSTRUCTION}),
    "hospitality": ("Hospitality and retail", {occupations.HOSPITALITY, occupations.RETAIL}),
    "logistics": ("Transport and warehousing", {occupations.DRIVING, occupations.LOGISTICS}),
    "public": ("Public sector and administration", {occupations.PUBLIC, occupations.OFFICE}),
    "law": ("Law", {occupations.LAW}),
    "science": ("Science and research", {occupations.SCIENCE}),
    "office": ("Office, finance and business", {occupations.FINANCE, occupations.HR, occupations.BUSINESS,
                                                 occupations.OPERATIONS, occupations.OFFICE}),
    "tech": ("Software, data and IT", {occupations.SOFTWARE, occupations.DATA, occupations.IT_OPS}),
    "creative": ("Media, design and marketing", {occupations.DESIGN, occupations.MARKETING, occupations.CULTURE}),
}
# a link tagged with one of these words belongs to the group on the left too
_ALSO = {"trades": ("construction", "mechanics")}

# What kinds of employer hire for a group, and where public lists of them can be found. Written by hand, not data
# from any site: names and lists differ by country, so each line says what to look for rather than naming a company.
EMPLOYERS = {
    "health": [
        ("Hospital groups and public health services", "The health ministry or health authority of your region lists its hospitals; most have a careers page."),
        ("Care homes, home-care and community providers", "The care regulator's public register of providers lists every registered service by area."),
        ("Clinics, practices and private hospital chains", "The professional register or the chamber of your profession often links to practices."),
        ("Staffing agencies for health workers", "Agencies for locum and temporary posts; check the regulator's rules for them.")],
    "education": [
        ("State schools and school districts", "The education ministry or school district publishes a list of schools and its vacancies."),
        ("Private and international schools", "Lists of international schools by city are published by school associations and accreditation bodies."),
        ("Colleges, universities and training providers", "Their own careers pages; research and academic boards cover many at once."),
        ("Tutoring and language schools", "Accreditation bodies of language schools publish member lists.")],
    "trades": [
        ("Local contractors and trade businesses", "The trade chamber or guild of your region lists member companies."),
        ("Large employers with maintenance teams", "Manufacturers, utilities, property managers and municipalities; city websites list them."),
        ("Apprenticeship and training employers", "The apprenticeship authority or chamber publishes registered training companies."),
        ("Staffing agencies for skilled trades", "Agencies recruit electricians, welders, fitters and drivers for short and long contracts.")],
    "hospitality": [
        ("Hotels, restaurants and catering companies", "The tourism board or hotel association lists members; chains post on their own careers pages."),
        ("Retail chains and shopping centres", "Larger chains hire centrally; centre websites list tenants with local vacancies."),
        ("Events, venues and seasonal employers", "Tourism boards and venue operators advertise seasonal posts early.")],
    "logistics": [
        ("Logistics, freight and courier companies", "The transport association or chamber lists members; big carriers have a careers page."),
        ("Warehouses and distribution centres", "Industrial-park and port authority websites list the companies on site."),
        ("Public transport operators", "City and regional transport authorities publish their own vacancies.")],
    "public": [
        ("National and regional government bodies", "The government's official jobs portal; each ministry and agency also lists posts."),
        ("Municipalities and councils", "Every city or county website has a vacancies page."),
        ("Agencies, courts and public companies", "Listed on the central government website under agencies or state-owned enterprises.")],
    "law": [
        ("Law firms", "The bar or law society publishes a directory of firms."),
        ("Companies' legal departments", "Large employers list in-house counsel posts on their careers pages."),
        ("Courts, ministries and public prosecutors", "The justice ministry's recruitment page.")],
    "science": [
        ("Universities and research institutes", "Research job portals and the institutes' own pages; funding bodies list institutes they fund."),
        ("Hospitals and laboratories", "Clinical research posts appear on hospital and laboratory careers pages."),
        ("Companies with research departments", "Industry associations list members by sector.")],
    "office": [
        ("Mid-sized companies in your city", "The chamber of commerce lists member companies; many use a careers page on a hiring service."),
        ("Banks, insurers and accountancies", "The regulator's register of firms lists those licensed locally."),
        ("Public bodies and non-profits", "Their own pages and national charity or public sector boards.")],
    "tech": [
        ("Software companies and start-ups", "Their careers pages usually run on a hiring service Rolekeel can read once you paste the address."),
        ("Companies with an IT department", "Large employers in every sector; check their careers pages."),
        ("Consultancies and agencies", "Industry directories list them by city.")],
    "creative": [
        ("Agencies and studios", "Industry associations and award sites list agencies by city."),
        ("Publishers, broadcasters and cultural institutions", "Their own careers pages."),
        ("Companies' in-house marketing teams", "Large employers list posts on their careers pages.")],
}
ANY_EMPLOYERS = [("Employers in your city", "The chamber of commerce or city website lists local companies; many have a careers page."),
                 ("The public employment service of your country", "It lists vacancies and often employers who hire in your trade.")]


def load():
    try:
        data = json.loads(DATA.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise WorkspaceError(f"The list of discovery links could not be read: {error}")
    return data


def group_of(text):
    """The profession groups a job title or profession word belongs to."""
    families = occupations.families(text) if isinstance(text, str) else set()
    return [name for name, (_, members) in GROUPS.items() if families & members]


def groups_of(titles):
    return list(dict.fromkeys(g for t in titles for g in group_of(t)))


def _tags(entry):
    tags = set(entry["professions"])
    for name, extra in _ALSO.items():
        if name in tags or tags & set(extra):
            tags |= {name}
    return tags


# registers and regulators answer for one profession; the words are what a job title may say
_KIND_ORDER = {"professional register": 0, "education authority": 0, "health authority": 1, "public sector jobs": 1, "public employment service": 2,
               "recognition of qualifications": 3, "association": 4, "specialist job board": 5}


def _fits(entry, titles):
    """1 when the entry names a profession that the titles name, -1 when it names others, 0 when it names none."""
    words = [w.lower() for w in entry.get("for", [])]
    if not words or not titles:
        return 0
    text = " ".join(t.lower() for t in titles)
    return 1 if any(w in text for w in words) else -1


def inferred(ws):
    """The profession groups this person works in, read from what the profile and the facts say: the titles searched, the
    jobs held, qualifications, licences and registrations. -> ([group, ...] most likely first, [the texts it was read from]).

    Titles weigh most, then what was done and qualified for, then fields of study and skills. Nothing is asked."""
    texts = []  # (text, weight)
    try:
        configured, lanes = discovery.configuration(ws)
        texts += [(t, 4) for t in discovery.search_titles(ws, lanes=lanes)]
    except WorkspaceError:
        pass
    try:
        profile = ws.profile()
    except (WorkspaceError, OSError, ValueError):
        profile = {}
    background = profile.get("background") if isinstance(profile.get("background"), dict) else {}
    experience = background.get("experience") if isinstance(background.get("experience"), dict) else {}
    texts += [(str(t), 3) for t in (*profile.get("qualifications", []), *background.get("licences", []),
                                    *background.get("job_titles", []), *profile.get("job_titles", []))]
    texts += [(str(t), 2) for t in (*background.get("study_fields", []), *(k for k, y in experience.items() if y))]
    texts += [(str(t), 1) for t in profile.get("skills", [])]
    try:
        from . import facts
        for fact in facts.load(ws):
            weight = {"employment": 3, "qualification": 3, "education": 2, "skill": 1, "summary": 1}.get(fact["kind"], 0)
            if weight and fact["status"] in facts.CLAIMABLE:
                texts += [(fact["name"], weight), *((a, weight) for a in fact.get("also", []))]
    except (WorkspaceError, OSError, ValueError):
        pass
    score, evidence = {}, []
    abbreviations = _abbreviations()
    for text, weight in texts:
        text = str(text).strip()
        if not text or len(text) > 200:
            continue
        found = set(group_of(text))
        for pattern, groups in abbreviations:  # "NMC registration", "PGCE": a register names its own profession
            if pattern.search(text):
                found |= set(groups)
        for group in found:
            score[group] = score.get(group, 0) + weight
        if found:
            evidence.append(text)
    if not score:
        return [], []
    best = max(score.values())
    groups = [g for g, v in sorted(score.items(), key=lambda kv: (-kv[1], kv[0])) if v >= max(2, best / 2)][:3]
    return groups, list(dict.fromkeys(evidence))[:12]


def _abbreviations():
    """-> [(pattern, groups)]: the initials of a register or an authority ("NMC", "KHDA") and what it covers."""
    found = []
    for entry in load():
        groups = [g for g in entry["professions"] if g in GROUPS]
        if entry["kind"] not in ("professional register", "education authority") or not groups or len(groups) > 2:
            continue
        name = re.sub(r"\(.*?\)", "", entry["name"])
        initials = {m for m in re.findall(r"\(([A-Z]{3,6})\)", entry["name"])}
        initials.add("".join(w[0] for w in re.findall(r"[A-Z][a-z]+", name)).upper())
        for letters in initials:
            if 3 <= len(letters) <= 6:
                found.append((re.compile(rf"(?<![A-Za-z]){letters}(?![A-Za-z])"), groups))
    found.append((re.compile(r"(?<![A-Za-z])(?:PGCE|QTS|QTLS)(?![A-Za-z])"), ["education"]))
    return found


# Pages for people with little experience carry a "stage" list: "student", "early-career", "career-change" (for people
# changing direction) and "newcomer" (schemes for refugees and people new to a country). They are shown only to a person
# whose profile says they are starting out, and first.
STAGES = ("student", "early-career", "career-change", "newcomer")


def _changing_field(profile, titles):
    """True when the titles searched for belong to families that neither your qualifications nor the work you have done
    for a year or more are in, nor next to: a clear change of direction, never a guess from one word."""
    background = (profile or {}).get("background") or {}
    past = set()
    for area, years in (background.get("experience") or {}).items():
        if isinstance(years, (int, float)) and not isinstance(years, bool) and years >= 1:
            past |= occupations.families(str(area))
    for text in [*(profile or {}).get("qualifications", []), *background.get("study_fields", [])]:
        past |= occupations.families(str(text))
    target = set().union(*map(occupations.families, [str(t) for t in titles])) if titles else set()
    return bool(past and target and not target & (past | occupations.neighbours(past)))


def stage_of(profile, titles=()):
    """-> the stages that apply to this profile: students and people under two years of experience are starting out; a
    person whose titles are in neither a field of their own past nor one next to it is changing career."""
    if not relevance.early_career(profile or {}):
        return {"career-change"} if _changing_field(profile, titles) else set()
    student = str(((profile or {}).get("background") or {}).get("student") or "").casefold() == "yes"
    return set(STAGES) if student else set(STAGES) - {"student"}


def links(country="", profession="", titles=(), stage=()):
    """-> entries for a country code (or "") and a profession group (or ""), the most specific first.

    Each: {id, name, url, kind, note, countries, professions, checked, status, status_text, specific}.
    Without a profession group the titles name it; without either, only what is for any occupation is listed: a nursing
    board is for nurses. A register of one profession is kept out for another one (`titles` say which)."""
    code = places.country_code(country) if country else ""
    group = profession.strip().lower()
    if group and group not in GROUPS and group != "any":
        found = group_of(group)
        group = found[0] if found else ""
    wanted = {group} if group and group != "any" else set(groups_of(titles))
    stage, result = set(stage), []
    for entry in load():
        everywhere = "*" in entry["countries"]
        if code and not everywhere and code not in entry["countries"]:
            continue
        starting = bool(entry.get("stage"))
        if starting and not stage & set(entry["stage"]):
            continue  # a page for people starting out is not shown to anyone else
        tags = _tags(entry)
        if not tags & (wanted | {"any"}):
            continue
        fit = _fits(entry, titles)
        mine = bool(tags & wanted)
        if fit < 0 and mine and "any" not in tags:
            continue  # a register of another profession ("nurse") is not one for this one ("physician")
        rank = (0 if mine else 0.5 if starting else 1, -fit, _KIND_ORDER.get(entry["kind"], 6) if mine else 0,
                1 if everywhere else 0, 0 if entry["kind"] != "specialist job board" else 1)
        result.append((rank, {**entry, "status_text": STATUS.get(entry.get("status", "").split(":")[0], "not checked"),
                              "specific": mine, "starting": starting}))
    result.sort(key=lambda r: (r[0], r[1]["name"].casefold()))
    return [e for _, e in result]


def employer_types(profession=""):
    """-> [(kind of employer, where to find a public list)] for a profession group or word."""
    group = profession.strip().lower()
    found = [group] if group in EMPLOYERS else group_of(group)
    rows = [row for g in found for row in EMPLOYERS.get(g, [])]
    return rows or ANY_EMPLOYERS


def _scopes(ws, text):
    """-> [("country", code) | ("region", key-or-name, label, core codes)], in the order the person gave them.

    A country asked for by name is one scope; a region ("EU", "Gulf") is one scope, never its members one by one."""
    try:
        profile = ws.profile()
    except (WorkspaceError, OSError):
        profile = {}
    if text:
        tokens = [t.strip() for t in re.split(r"[,;\n]+", text) if t.strip()]
    else:
        tokens = [str(t) for t in discovery.targeting(ws).get("countries", [])] or \
                 [str(t) for t in profile.get("search", {}).get("countries", [])]
    regions = profile.get("regions", {})
    scopes = []
    for token in tokens:
        kind = countries.resolve_token(token, regions)
        if kind[0] == "country":
            scope = ("country", kind[1])
        elif kind[0] == "region":
            scope = ("region", kind[1], countries.LABELS.get(kind[1], token), set(kind[2]))
        elif kind[0] == "custom":
            scope = ("region", token.lower(), token, {places.code(c) for c in kind[1]})
        elif kind[0] == "worldwide":
            continue
        else:
            scope = ("country", places.country_code(token))  # not known: still a section, with the way to find pages
        if scope not in scopes:
            scopes.append(scope)
    scopes = _collapse(scopes)
    if not text:  # where you live and where your papers allow work count too, after what you asked for
        home = [places.code(profile.get("location", {}).get("country")), *(places.code(c) for c in profile.get("work_authorisation", []))]
        covered = {s[1] for s in scopes if s[0] == "country"}.union(*[s[3] for s in scopes if s[0] == "region"])
        scopes += [("country", c) for c in dict.fromkeys(home) if c and c not in covered]
    return scopes


def _collapse(scopes):
    """The setup window stores a region as its member countries. When every member of a larger region (the EU, CEE, MENA ...)
    is there, they are one regional scope at the place of the first of them, and the countries kept apart stay as they are."""
    named = [s[1] for s in scopes if s[0] == "country"]
    rest = set(named)
    found = []
    for key in sorted(countries.REGIONS, key=lambda k: -len(countries.REGIONS[k][1])):
        core = set(countries.REGIONS[key][1])
        if len(core) >= 8 and core <= rest:
            found.append((key, core))
            rest -= core
    if not found:
        return scopes
    out, placed = [], set()
    for scope in scopes:
        if scope[0] != "country":
            out.append(scope)
            continue
        hit = next(((k, core) for k, core in found if scope[1] in core), None)
        if not hit:
            out.append(scope)
        elif hit[0] not in placed:
            placed.add(hit[0])
            out.append(("region", hit[0], countries.LABELS.get(hit[0], hit[0]), hit[1]))
    return out


def _compact(core, own, groups, titles):
    """A region's member countries, each with its national employment service and, for a profession, its own pages."""
    rows = []
    for code in sorted(core - own, key=lambda c: countries.name(c).casefold()):
        own = lambda e: len(e["countries"]) <= 3  # a page for many countries is the region's, not this country's
        national = [e for e in links(code, "", titles) if own(e)]
        pick = [e for g in groups for e in links(code, g, titles) if e["specific"] and own(e)][:1]
        pick += [e for e in national if e["kind"] == "public employment service"][:1]
        pick += [] if pick else national[:1]
        for e in list(dict.fromkeys(e["id"] for e in pick)):
            e = next(x for x in pick if x["id"] == e)
            rows.append({"country": code, "country_name": countries.name(code), "name": e["name"], "url": e["url"],
                         "checked": e.get("checked", ""), "status_text": e["status_text"], "unconfirmed": e.get("unconfirmed", "")})
    return rows


def guide(ws, country="", profession="", titles_text=""):
    """The practical route for this person: what Rolekeel can read for them, what to open themselves, and what to do next.

    Country and profession default to the profile's countries and the titles of the search. Sections come in the order
    the countries were given: one per country, one per region (with its national services as a short list), and one
    "worldwide" section for what is not tied to a country."""
    scopes = _scopes(ws, str(country or "").strip())
    codes = [s[1] for s in scopes if s[0] == "country"]
    every = list(dict.fromkeys(codes + [c for s in scopes if s[0] == "region" for c in sorted(s[3])]))
    try:
        configured, lanes = discovery.configuration(ws)
        titles = discovery.search_titles(ws, lanes=lanes)
    except WorkspaceError:
        titles = []
    typed = [t.strip() for t in re.split(r"[\n;]+", str(titles_text or "")) if t.strip()]
    if profession:
        groups = [profession.strip().lower()] if profession.strip().lower() in GROUPS else group_of(profession)
        titles = [profession]
    elif typed:  # the titles being typed in the setup, not saved yet
        titles = typed
        groups = groups_of(titles)
    else:
        groups = groups_of(titles)
    read_from = []
    if not groups and not profession:  # nothing was typed or searched for: what the profile and the facts say
        groups, read_from = inferred(ws)
        titles = titles or read_from

    try:
        stage = stage_of(ws.profile(), titles)
    except (WorkspaceError, OSError, ValueError):
        stage = set()

    def merged(code):
        """Every page for the country, those for the profession first (several professions: each one's pages first)."""
        seen, rows = set(), []
        for found in [links(code, g, titles, stage) for g in groups or [""]]:
            for e in found:
                if e["id"] not in seen and "*" not in e["countries"]:
                    seen.add(e["id"])
                    rows.append(e)
        # pages for your own profession first, its register before a page for beginners; then beginners' pages
        rows.sort(key=lambda e: (not e["specific"], not (e["starting"] and not e["specific"])))
        return rows

    label = ", ".join(GROUPS[g][0] for g in groups if g in GROUPS) or "any occupation"
    employers = [row for g in groups or [""] for row in employer_types(g)]
    employers = list(dict.fromkeys(employers))
    sections = []
    for scope in scopes:
        if scope[0] == "country":
            found = merged(scope[1]) if scope[1] else []
            sections.append({"kind": "country", "country": scope[1], "country_name": countries.name(scope[1]) if scope[1] else "",
                             "profession": groups[0] if groups else "", "label": label, "links": found[:14], "employers": employers,
                             # only pages that name no country do not make a list for this one
                             "no_national_page": bool(scope[1]) and not found, "self_help": SELF_HELP if scope[1] else []})
        else:
            _, key, name, core = scope
            regional = [e for e in merged("") if "*" not in e["countries"] and core and core <= set(e["countries"])]
            sections.append({"kind": "region", "country": "", "country_name": name, "profession": groups[0] if groups else "",
                             "label": label, "links": regional[:8], "employers": [], "no_national_page": False, "self_help": [],
                             "nationals": _compact(core, set(codes), groups, titles)})
    # one block for what is not tied to a country: United Nations, research and aid boards ...
    world, seen = [], set()
    for g in groups or [""]:
        for e in links("", g, titles, stage):
            if "*" in e["countries"] and e["id"] not in seen:
                seen.add(e["id"])
                world.append(e)
    if world:
        sections.append({"kind": "worldwide", "country": "", "country_name": "Worldwide", "profession": "", "label": label,
                         "links": world[:10], "employers": [], "no_national_page": False, "self_help": []})
    chosen = bool(country or profession or typed)
    named = [s[1] if s[0] == "country" else s[2] for s in scopes]
    return {"countries": named, "groups": groups, "titles": titles[:6], "sections": sections, "read_from": read_from[:6],
            "automatic": automatic(every, groups, titles) if chosen else discovery.suggest_sources(ws), "steps": STEPS}


SELF_HELP = [
    "The catalogue has no page for this country yet. Search the web for the government job portal of your country, "
    "its ministry of labour and its public employment service, and the register or chamber of your profession.",
    "Open what you find, then use Import a posting for single jobs and Add from address for employers' careers pages."]


def automatic(countries, groups, titles=()):
    """The sources Rolekeel can read that fit a country and profession you ask about (not your saved profile)."""
    found = []
    if "SE" in countries:
        found.append({"kind": "jobtech", "board": "", "because": "the Swedish employment service; type your job title as the search words"})
    if "GB" in countries and "education" in groups:
        found.append({"kind": "teaching-vacancies", "board": "england", "because": "school jobs in England"})
    if "US" in countries and discovery.seasonal_work(titles):
        found.append({"kind": "us-seasonal", "board": "all", "because": "temporary non-farm jobs in the United States"})
    if "DE" in countries:
        found.append({"kind": "arbeitnow", "board": "germany", "because": "a job board for Germany; off until you confirm its terms"})
    if set(groups) & {"tech", "office", "creative"}:
        found += [{"kind": k, "board": b, "because": "remote jobs"} for k, b in
                  (("himalayas", "your title"), ("remotive", "all"), ("remoteok", "all"))]
    return found


STEPS = [
    "Open the national job service and the sector pages below in your browser and search for your title there.",
    "When you find a posting, paste its text, or the saved page, under Vacancies, Add a job, Import a posting. "
    "Rolekeel reads schema.org job data when the page has it and checks for duplicates.",
    "Note employers that fit. Open their careers page, copy its address into Sources, Add from address: if it runs on "
    "Greenhouse, Lever, Ashby, Personio, Workable, Teamtailor or an RSS feed, Rolekeel reads it from then on. For an employer's own website it can look once at that page for the system behind it.",
    "For regulated professions check the register and the qualification recognition body first: without them many "
    "postings are closed to you.",
]


def render(sections, out=print):
    for section in sections:
        kind = section.get("kind", "country")
        name = section.get("country_name") or section["country"] or "any country"
        out(f"\n== {name}: {section['label']} ==" if kind != "worldwide" else "\n== Worldwide (not tied to a country) ==")
        for e in section["links"]:
            out(f"  {e['name']} ({e['kind']})\n    {e['url']}\n    {e['note']} [checked {e.get('checked', '?')}: {e['status_text']}]"
                + (f" Unconfirmed: {e['unconfirmed']}" if e.get("unconfirmed") else ""))
        for row in section.get("nationals", []):
            out(f"  {row['country_name']}: {row['name']} - {row['url']}")
        if section.get("no_national_page"):
            for line in section["self_help"]:
                out("  " + line)
        if section["employers"]:
            out("  Employers to look for:")
            for kind_, where in section["employers"]:
                out(f"    - {kind_}: {where}")
