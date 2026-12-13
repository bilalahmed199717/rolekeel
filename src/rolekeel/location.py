"""Where you live, where the job is, where you may work, and from where a remote job may be done.

These are four different facts. The one inference: where a vacancy records no country, an unambiguous location line may
confirm that you can work there; it can never exclude. No country's law is encoded here: the profile
states where you may work, and anything the profile and the posting do not settle is REVIEW.
"""
import re

from . import authorisation, countries
from .rules import document, geography, needs, sections, stated, wording
from .schema import GROUP_CODES, code, is_country_code

WORLDWIDE = ("worldwide", "anywhere", "global")


def expand(tokens, regions):
    """-> (country codes, names that are not understood, worldwide?). A token is a country in any language or a code,
    "worldwide", or a name you defined under [regions] (yours come first). A region such as "EMEA" is never expanded
    here, because who belongs to it is not this program's to say: define it under [regions]. (What a posting's own
    sentence says about a region is read by `rules.geography`, with its certain and arguable members apart.)"""
    tokens = [tokens] if isinstance(tokens, str) else list(tokens or [])
    found, unknown, worldwide = set(), [], False
    for token in (str(t).strip() for t in tokens):
        if not token:
            continue
        kind = countries.resolve_token(token, regions)
        if kind[0] == "worldwide":
            worldwide = True
        elif kind[0] == "country":
            found.add(kind[1])
        elif kind[0] == "custom":
            found |= {code(c) for c in kind[1]}
        else:
            unknown.append(token.upper() if code(token) in GROUP_CODES else token)
    return found, unknown, worldwide


_HOURS = re.compile(r"(?<![\d.,])(\d{1,2}(?:[.,]\d{1,2})?)(?:\s*(?:-|–|to|bis)\s*(\d{1,2}(?:[.,]\d{1,2})?))?"
                    r"\s*(?:hours?|hrs|h|stunden|std\.?)\s*"
                    r"(?:per|a|/|pro|each|je)\s*(?:week|woche|wk)\b", re.I)


def weekly_hours(vacancy):
    """The highest weekly hours the vacancy states (its own field first, then its text), or None."""
    stated = vacancy.get("hours_per_week")
    if stated not in (None, ""):
        return float(stated[-1] if isinstance(stated, list) else stated)
    found = [float((m.group(2) or m.group(1)).replace(",", ".")) for m in _HOURS.finditer(str(vacancy.get("description") or ""))]
    return max(found) if found else None


def sponsorship_status(vacancy):
    if vacancy.get("sponsorship"):
        return str(vacancy["sponsorship"]).lower(), "as recorded in the vacancy"
    return wording.sponsorship(vacancy.get("description", ""))


_REMOTE_CUE = re.compile(r"\bremote\b|\bhome[- ]?(?:office|based)\b|\banywhere\b", re.I)
_PRESENCE = re.compile(
    r"\b(?:office|on[- ]?site)\b[^.;]{0,40}\b(?:\d|one|two|three|four|five|once|twice)\s*(?:times|days)?\s*(?:a|per)\s+week|"
    r"\b(?:\d|one|two|three|four|five)\s+days?\s+(?:a|per)\s+week\s+(?:in|at|from)\s+(?:the|our)\b|"
    r"\bat least \d (?:times|days) a week\b|\bfrom our (?-i:[A-Z])\w+ (?:HQ|office)\b|"
    r"\b(?-i:[A-Z])\w+[- ]based\b[^.;]{0,20}\brelocat|\binternship in (?-i:[A-Z])\w+|"
    r"\b(?:role|position|job) is (?:fully )?on[- ]?site\b|\bon[- ]?site (?:role|position)\b", re.I)
# any of these and the text does not clearly ask for presence
_WORKS_AWAY = re.compile(r"\bremote\b|\bhome[- ]?(?:office|based)\b|\bwork(?:ing)? from home\b|\bmobiles? arbeiten\b|"
                         r"\banywhere\b", re.I)


def _named(vacancy):
    """The countries the location line writes out. Town names do not count here: "Manchester" is in two countries."""
    return stated.named_countries(str(vacancy.get("location") or ""))


def _understood(vacancy):
    """Was anything the posting asks recognised? If not, a town on the location line is not enough to go on."""
    description = vacancy.get("description", "")
    return bool(sections.split(description)[0]) \
        or any(s.section == "requirements" for s in document.parse(description)) \
        or any(need["mandatory"] for need in needs.read(vacancy))


def inferred_country(vacancy):
    """The one country the location line names, for an on-site looking job; "" whenever there is any doubt."""
    from . import places

    line = str(vacancy.get("location") or "")
    if _REMOTE_CUE.search(f"{line} {vacancy.get('title', '')}"):
        return ""
    if not _understood(vacancy):
        return ""
    found = places.resolve(line)
    if found and all(one["status"] in ("resolved", "likely") for one in found):
        lead = {one["countries"][0] for one in found}
        if len(lead) == 1:
            return next(iter(lead))
    return ""


_IN_OFFICE = re.compile(r"\bim büro\b|\boffice[- ]based\b|\bin[- ]office\b|\bin (?:our|the) (?:[\w-]+ )?office\b", re.I)
FAR_KM = 100  # beyond a daily journey
# wording that asks for you to be there; a town on the location line alone does not
_ATTEND = re.compile(r"\bvor ort\b|\bon[- ]?site\b|\bin[- ]person\b|\boffice[- ]based\b|\bworking from (?:the )?office\b|"
                     r"\bstandort\w*|\bim büro\b|\beinsatz(?:ort|gebiet)?\s+(?:in\s+)?(?-i:[A-ZÄÖÜ])|\bhybrid\b|"
                     r"\bin (?:our|the) (?:[\w-]+ )?office\b|\d\s*(?:days?|tage)\s*(?:/|a|per|pro|die|in der)\s*(?:week|woche)", re.I)
_SEVERAL_SITES = re.compile(r"standorten\b|\bmultiple locations\b|\bseveral (?:sites|locations)\b|bundesweit|nationwide", re.I)


# a stated rhythm of attendance settles it, whatever else is said about working from home
_REGULAR = re.compile(r"\b(?:\d|two|three|four|five|zwei|drei|vier|fünf)\s*(?:days?|tage[n]?)\s*(?:/|a|per|pro|die|in der)\s*"
                      r"(?:week|woche)[^.;]{0,40}\b(?:office|on[- ]?site|büro|vor ort|hq)\b|"
                      r"\b(?:office|on[- ]?site|büro|vor ort|hq)\b[^.;]{0,40}\b(?:\d|two|three|four|five|zwei|drei|vier|fünf)\s*"
                      r"(?:days?|tage[n]?)\s*(?:/|a|per|pro|die|in der)\s*(?:week|woche)|"
                      r"\b(?:\d|two|three|four|five)\s+days?\s*(?:/|a|per)\s*week from our\b|\bworking from (?:the )?office\b", re.I)


def _out_of_reach(vacancy, home, residence, arrangement):
    """You will not move and every place the posting names is far from your town. Where the posting asks you to be there
    that excludes; where it also speaks of working from home or of several sites, or says nothing, it is your call."""
    from . import area

    here = area.lookup(str(home.get("city") or ""), residence)
    if not here:
        return []
    # "Standort Erfurt" is Erfurt, and "Burg bei Magdeburg" is as far as Magdeburg
    line = re.sub(r"\b(?:standort|filiale|niederlassung|stadtgebiet|großraum)\b", " ", str(vacancy.get("location") or ""),
                  flags=re.I)
    line = re.sub(r"[^,;|/]+\bbei\s+", "", line)
    # the job is in the country you live in (recorded, or read from this line), so a name borne elsewhere too is yours
    far = area.distance_km({**vacancy, "location": line.strip(), "country": residence}, {"resolved": [{"lat": here[0][2], "lon": here[0][3]}]})
    if far is None and (known := area.lookup(line.strip(), residence)):
        # a town whose English name is also a region elsewhere ("Hanover"): in your country it is that town
        far = area.distance_km({**vacancy, "location": known[0][0], "country": residence},
                               {"resolved": [{"lat": here[0][2], "lon": here[0][3]}]})
    if far is None or far <= FAR_KM:
        return []
    place = str(vacancy.get("location"))[:60]
    text = f"{vacancy.get('title', '')}\n{vacancy.get('description', '')}"
    away = _WORKS_AWAY.search(f"{text} {place}") or _SEVERAL_SITES.search(text)
    presence = arrangement in ("onsite", "hybrid") or _PRESENCE.search(text) or _ATTEND.search(f"{text} {place}")
    if arrangement != "onsite" and not _REGULAR.search(text) and (away or not presence):
        why = "mentions remote work or other sites" if away else "does not say how often you would have to be there"
        return [("review", f"The job is located in {place}, about {far} km from you, and you will not move. The posting "
                           f"{why}: check it.")]
    return [("block", f"The job is on site in {place}, about {far} km from where you live, and you will not move.")]


def reasons(vacancy, profile):
    profile = authorisation.normalise(profile)
    home = profile.get("location", {})
    residence = code(home.get("country"))
    relocate = str(home.get("relocate", "")).lower()
    authorised = {code(c) for c in profile.get("work_authorisation", [])}
    sponsored = {code(c) for c in profile.get("needs_sponsorship", [])}
    conditions = {code(k): v for k, v in profile.get("authorisation_conditions", {}).items()}
    country = code(vacancy.get("country"))
    arrangement = str(vacancy.get("arrangement") or "").lower()
    status, evidence = sponsorship_status(vacancy)
    found = []

    limits = {code(k): v for k, v in profile.get("authorisation_hours", {}).items()}
    hours = weekly_hours(vacancy)

    def condition(place):
        found.extend(authorisation.limits(profile, place, vacancy, hours))
        limit = limits.get(place)
        if limit is not None and hours is not None and hours <= limit:
            other = f" Your permit note still applies: {conditions[place]}" if place in conditions else ""
            found.append(("note", f"{hours:g} hours a week is within your {limit:g}-hour limit for {place}.{other}"))
        elif limit is not None and hours is not None:
            found.append(("review", f"{hours:g} hours a week is above your {limit:g}-hour limit for {place}."))
        elif place in conditions:
            found.append(("review", f"Your permission to work in {place} has conditions: {conditions[place]}"))
        elif limit is not None:
            found.append(("review", f"Weekly hours are not stated; your limit in {place} is {limit:g}."))

    if arrangement == "remote":
        allowed, unknown, worldwide = expand(vacancy.get("remote_countries"), profile.get("regions", {}))
        eligible_place = worldwide or (residence and residence in allowed)
        if not vacancy.get("remote_countries"):
            from . import places  # it uses expand() from this module

            whole = str(vacancy.get("location") or "")
            line = whole[:80]  # what is shown; a list of countries is read to its end
            limit = places.restriction(whole)
            said = geography.scope(vacancy)
            if said == geography.WORLD or said and residence in said:
                eligible_place = True
                found.append(("note", "Remote; the posting says it may be done from where you live."))
            elif said:
                pass  # limited elsewhere: said with its sentence by `geography`
            elif places.remote_includes(line, residence):
                eligible_place = True
                found.append(("note", f'Remote; its location "{line}" includes where you live.'))
            elif residence and residence in places.named(whole):  # a country or city, not just a region such as EMEA
                eligible_place = True
                found.append(("note", f'Remote; its location "{line}" includes where you live.'))
            elif (limit and residence and residence not in limit and relocate == "no"
                  # a bare place beside a "remote" flag is often just the employer's seat
                  and (places.names_region(line)  # a region is nobody's seat
                       or any(word in line.lower() for word in ("remote", "home", "anywhere in", " only")))):
                found.append(("block", f'Remote, limited to "{line}"; you live in {residence} and will not relocate.'))
            else:
                stated = f' Its location reads "{line}".' if line else ""
                found.append(("review", "Remote, but the vacancy does not record from which countries it may be done "
                                        f"(remote_countries).{stated}"))
        elif eligible_place:
            pass
        elif unknown:
            found.append(("review", f"Remote from {', '.join(unknown)}, which is not defined in [regions] "
                                    "(a region is only what you list there)."))
        elif not residence:
            found.append(("review", "Remote only from certain countries; add [location] country to your profile."))
        else:
            places = ", ".join(sorted(allowed))
            if relocate == "no":
                found.append(("block", f"Remote only from {places}; you live in {residence} and will not relocate."))
            elif status == "not_offered" and allowed <= sponsored:
                found.append(("block", f"Remote only from {places}, where you need sponsorship that is not offered."))
            else:
                found.append(("review", f"Remote only from {places}; you live in {residence}, so you would have to "
                                        "move there with permission to work."))
        if not residence:
            if not found:
                found.append(("review", "Add [location] country: a remote job is worked from where you live."))
        elif eligible_place:
            if residence not in authorised:
                found.append(("review", f"Your profile does not confirm that you may work in {residence}, "
                                        "where you live."))
            condition(residence)
    elif not country and (guess := inferred_country(vacancy)) and guess in authorised:
        # a country read from the location line may only confirm that you can work there; it never blocks
        country = guess
        found.append(("note", f'No country is recorded; the location "{str(vacancy.get("location"))[:60]}" '
                              f"is in {guess}."))
        condition(guess)
    elif not country and residence in authorised and residence in _named(vacancy):
        found.append(("note", f'No country is recorded; its location names {residence}, where you live and may work.'))
        condition(residence)
    elif not country:
        from . import places

        line = str(vacancy.get("location") or "")
        asked = places.assess(line, "", profile)
        read = [one for one in places.resolve(line) if one["countries"]]
        if asked:
            found.append(asked)
        elif len(read) == 1 and read[0]["status"] in ("resolved", "likely") and not _REMOTE_CUE.search(line):
            where = read[0]["countries"][0]
            if where in authorised:  # the posting itself was not understood, so the line alone does not clear it
                found.append(("review", f'No country is recorded; the location "{line[:60]}" reads as '
                                        f"{countries.name(where)}, but nothing else in the posting could be read to confirm it."))
            else:
                found.append(("review", f'No country is recorded; the location "{line[:60]}" is in {countries.name(where)}, '
                                        "where your profile does not confirm work authorisation."))
        else:
            found.append(("review", "No country given, so work authorisation cannot be checked."
                          + (f' The location "{line[:60]}" is not a place I could place.' if line else "")))
    elif not is_country_code(country):
        found.append(("review", f"'{vacancy.get('country')}' is not a two-letter country code, so work authorisation "
                                "cannot be checked."))
    elif country in authorised:
        condition(country)
    elif country in sponsored:
        if status == "not_offered":
            found.append(("block", f'You need sponsorship in {country} and it is not offered ({evidence}).'))
        elif status == "offered":
            found.append(("review", f"You need sponsorship in {country}; the posting offers it. Confirm the visa route "
                                    "applies to you."))
        else:
            found.append(("review", f"You need sponsorship in {country} and the posting does not clearly say it is "
                                    "offered."))
    elif authorisation.entries(profile).get(country, {}).get("expired"):
        found += authorisation.limits(profile, country, vacancy, hours)
    else:
        extra = " The posting says it does not sponsor." if status == "not_offered" else ""
        found.append(("review", f"Your profile does not confirm work authorisation for {country}.{extra}"))

    recorded = code(vacancy.get("country"))  # an inferred country is never a reason to exclude
    if arrangement != "remote" and is_country_code(recorded) and residence and recorded != residence:
        wished = {str(a).lower() for a in profile.get("search", {}).get("arrangements", [])}
        remote_only = bool(wished) and not wished & {"onsite", "hybrid"}
        text = f"{vacancy.get('title', '')}\n{vacancy.get('description', '')}"
        presence = arrangement in ("onsite", "hybrid") or (
            _PRESENCE.search(text) and not _WORKS_AWAY.search(f"{text} {vacancy.get('location', '')}"))
        if relocate == "no" and remote_only and presence:
            found.append(("block", f"The job needs presence in {country}; you live in {residence}, look for remote "
                                   "work only and will not relocate."))
        elif relocate == "no":
            from . import places

            wanted = places.searched(profile)  # block only when your own country list rules it out as well
            there = arrangement in ("onsite", "hybrid") or presence or (
                _IN_OFFICE.search(text) and not _WORKS_AWAY.search(f"{text} {vacancy.get('location', '')}"))
            severity = "block" if there and wanted and country not in wanted else "review"
            found.append((severity, f"The job is in {country}, you live in {residence} and will not relocate."))
        else:
            found.append(("note", f"The job is in {country}; you live in {residence}."))
    if arrangement != "remote" and not is_country_code(recorded) and relocate == "no" and residence:
        guess = inferred_country(vacancy)  # read from the location line: a question, never a block
        if guess and guess != residence:
            found.append(("review", f"The location puts the job in {countries.name(guess)}; you live in "
                                    f"{countries.name(residence)} and will not relocate."))
    if arrangement != "remote" and relocate == "no" and residence and (recorded or country) == residence:
        found += _out_of_reach(vacancy, home, residence, arrangement)
    return found + wording.restrictions(vacancy.get("description", ""))
