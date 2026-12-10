"""Your own wishes and exclusions. An unmet wish is REVIEW; only what you explicitly exclude is BLOCKED."""
import re

from .duplicates import canonical_company, employer_match
from .location import expand
from .schema import code, is_country_code


def _phrase(phrase, text):
    return re.search(rf"(?<!\w){re.escape(phrase.strip())}(?!\w)", text, re.I)


def exclusions(vacancy, profile):
    exclude = profile.get("exclude", {})
    found = []
    for employer in exclude.get("employers", []):
        name = canonical_company(employer)
        if name and name == canonical_company(vacancy.get("company")):
            found.append(("block", f"You excluded this employer ({employer})."))
        elif employer_match(employer, vacancy.get("company")):
            found.append(("review", f"The employer's name resembles one you excluded ({employer})."))
    for industry in exclude.get("industries", []):
        if industry.strip() and _phrase(industry, str(vacancy.get("industry") or "")):
            found.append(("block", f"You excluded the industry '{industry}'."))
    for title in exclude.get("titles", []):
        if title.strip() and _phrase(title, str(vacancy.get("title") or "")):
            found.append(("block", f"You excluded roles with '{title}' in the title."))
    return found


def own_rules(vacancy, profile):
    text = f"{vacancy.get('title', '')}\n{vacancy.get('description', '')}"
    country = code(vacancy.get("country"))
    found = []
    for rule in profile.get("rules", []):
        places = [code(c) for c in rule.get("countries", [])]
        known = is_country_code(country)
        if places and known and country not in places:
            continue
        hit = next((p for p in rule["phrases"] if p.strip() and _phrase(p, text)), None)
        if hit:
            severity = str(rule.get("decision", "review")).lower()
            if places and not known:
                severity = "review"  # the rule is for certain countries and this one is unknown
            found.append((severity, f"Your rule on '{hit}': {rule.get('reason') or 'check this'}"))
    return found


# only wording about how the work is done: "hybrid cloud" says nothing about it
_HYBRID = re.compile(r"\(\s*hybrid\b|\bhybrid[- ](?:work\w*|role|position|job|arbeit\w*|arbeitsmodell)\b|\bhybrides? arbeit\w*|"
                     r"\bhybrid\b\W{0,3}\d\s*(?:days?|tage)|\b(?:role|position|job) is hybrid\b", re.I)


def _says_hybrid(vacancy):
    text = f"{vacancy.get('title', '')}\n{vacancy.get('description', '')}"
    return bool(_HYBRID.search(text) or re.search(r"\bhybrid\b", str(vacancy.get("location") or ""), re.I))


def wishes(vacancy, profile):
    search = profile.get("search", {})
    found = []

    arrangement = str(vacancy.get("arrangement") or "").lower()
    wanted = {a.lower() for a in search.get("arrangements", [])}
    if wanted and arrangement == "remote":
        _, _, worldwide = expand(vacancy.get("remote_countries"), profile.get("regions", {}))
        kind = "remote-worldwide" if worldwide else "remote-regional"
        if not wanted & {"remote", kind}:
            found.append(("review", f"This is {kind} work, which you did not list."))
    elif wanted and arrangement:
        if arrangement not in wanted:
            found.append(("review", f"This is {arrangement} work, which you did not list."))
    elif wanted and _says_hybrid(vacancy):
        if "hybrid" not in wanted:
            found.append(("review", "This is hybrid work, which you did not list."))
    elif wanted:
        severity = "note" if wanted & {"onsite", "hybrid"} else "review"
        found.append((severity, "The vacancy does not say whether it is remote, hybrid or on-site."))

    country = code(vacancy.get("country"))
    if search.get("countries") and arrangement != "remote" and is_country_code(country):
        targets, _, worldwide = expand(search["countries"], profile.get("regions", {}))
        if not worldwide and country not in targets:
            found.append(("review", f"{country} is not one of your target countries."))

    listed = [str(t).lower() for t in profile.get("employment_types", [])]
    kind = str(vacancy.get("employment_type") or "").lower()
    if kind and listed and kind not in listed:
        found.append(("review", f"Employment type '{kind}' is not one you listed."))

    accepted = [str(t).lower() for t in profile.get("contract_types", [])]
    contract = str(vacancy.get("contract_type") or "").lower()
    if contract and accepted and contract not in accepted:
        found.append(("review", f"This is a {contract} arrangement, which you did not list."))
    elif contract == "contractor":
        found.append(("note", "Contractor arrangement: tax, benefits and permit conditions differ from employment."))

    hours = vacancy.get("hours_per_week")
    if hours not in (None, ""):
        low, high = (hours[0], hours[-1]) if isinstance(hours, list) else (hours, hours)
        if high < search.get("min_hours_per_week", 0) or low > search.get("max_hours_per_week", 168):
            found.append(("review", f"Hours per week ({low:g} to {high:g}) are outside your range."))

    mine, theirs = profile.get("salary", {}), vacancy.get("salary") or {}
    top = theirs.get("max") or theirs.get("min")
    if mine.get("minimum") and top:
        same = (str(mine["currency"]).upper() == str(theirs.get("currency", "")).upper()
                and str(mine["period"]).lower() == str(theirs.get("period", "")).lower())
        if not same:
            found.append(("note", "The salary is in another currency or period and was not compared."))
        elif top < mine["minimum"]:
            found.append(("review", f"The salary shown ({top:g}) is below your minimum ({mine['minimum']:g})."))
    return found
