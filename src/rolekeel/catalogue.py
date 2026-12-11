"""Where to look for work when no program may read a source for you: a maintained list of public pages to open yourself.

`data/links.json` holds national job services, public-sector sites, professional registers, bodies that recognise
foreign qualifications and specialist boards, each with the date its address was last checked (scripts/check_links.py)
and what answered. Nothing here is requested while the program runs. The same module suggests which kinds of employer
hire for a profession, and where public lists of them can be found, so that a careers page can be added by hand.
"""
import json
import re
from pathlib import Path

from . import discovery, occupations, places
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


def links(country="", profession=""):
    """-> entries for a country code (or "") and a profession group (or ""), the most specific first.

    Each: {id, name, url, kind, note, countries, professions, checked, status, status_text, specific}."""
    code = places.country_code(country) if country else ""
    group = profession.strip().lower()
    if group and group not in GROUPS and group != "any":
        found = group_of(group)
        group = found[0] if found else ""
    result = []
    for entry in load():
        everywhere = "*" in entry["countries"]
        if code and not everywhere and code not in entry["countries"]:
            continue
        tags = _tags(entry)
        if group and group != "any" and not tags & {group, "any"}:
            continue
        rank = (0 if group and group in tags else 1, 1 if everywhere else 0, 0 if entry["kind"] != "specialist job board" else 1)
        result.append((rank, {**entry, "status_text": STATUS.get(entry.get("status", "").split(":")[0], "not checked"),
                              "specific": bool(group and group in tags)}))
    result.sort(key=lambda r: (r[0], r[1]["name"].casefold()))
    return [e for _, e in result]


def employer_types(profession=""):
    """-> [(kind of employer, where to find a public list)] for a profession group or word."""
    group = profession.strip().lower()
    found = [group] if group in EMPLOYERS else group_of(group)
    rows = [row for g in found for row in EMPLOYERS.get(g, [])]
    return rows or ANY_EMPLOYERS


def guide(ws, country="", profession=""):
    """The practical route for this person: what Rolekeel can read for them, what to open themselves, and what to do next.

    Country and profession default to the profile's countries and the titles of the search."""
    countries = [places.country_code(country)] if country else sorted(discovery.targeting(ws).get("countries", [])
                                                                       or discovery._wanted_countries(ws))
    try:
        configured, lanes = discovery.configuration(ws)
        titles = discovery.search_titles(ws, lanes=lanes)
    except WorkspaceError:
        titles = []
    if profession:
        groups = [profession.strip().lower()] if profession.strip().lower() in GROUPS else group_of(profession)
        titles = [profession]
    else:
        groups = groups_of(titles)
    sections = []
    for code in countries or [""]:
        for group in groups or [""]:
            found = links(code, group)
            sections.append({"country": code, "profession": group,
                             "label": GROUPS[group][0] if group in GROUPS else "any occupation",
                             "links": found[:12], "employers": employer_types(group),
                             # only pages that name no country do not make a list for this one
                             "no_national_page": bool(code) and not any("*" not in e["countries"] for e in found),
                             "self_help": SELF_HELP if code else []})
    chosen = bool(country or profession)
    return {"countries": countries, "groups": groups, "titles": titles[:6], "sections": sections[:6],
            "automatic": automatic(countries, groups) if chosen else discovery.suggest_sources(ws), "steps": STEPS}


SELF_HELP = [
    "The catalogue has no page for this country yet. Search the web for the government job portal of your country, "
    "its ministry of labour and its public employment service, and the register or chamber of your profession.",
    "Open what you find, then use Import a posting for single jobs and Add from address for employers' careers pages."]


def automatic(countries, groups):
    """The sources Rolekeel can read that fit a country and profession you ask about (not your saved profile)."""
    found = []
    if "SE" in countries:
        found.append({"kind": "jobtech", "board": "", "because": "the Swedish employment service; type your job title as the search words"})
    if "GB" in countries and "education" in groups:
        found.append({"kind": "teaching-vacancies", "board": "england", "because": "school jobs in England"})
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
        out(f"\n== {section['country'] or 'any country'}: {section['label']} ==")
        for e in section["links"]:
            out(f"  {e['name']} ({e['kind']})\n    {e['url']}\n    {e['note']} [checked {e.get('checked', '?')}: {e['status_text']}]")
        if section.get("no_national_page"):
            for line in section["self_help"]:
                out("  " + line)
        if section["employers"]:
            out("  Employers to look for:")
            for kind, where in section["employers"]:
                out(f"    - {kind}: {where}")
