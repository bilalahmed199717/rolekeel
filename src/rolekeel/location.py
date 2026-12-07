"""Where you live, where the job is, where you may work, and from where a remote job may be done.

These are four different facts and none is inferred from another. No country's law is encoded here: the profile
states where you may work, and anything the profile and the posting do not settle is REVIEW.
"""
from .rules import wording
from .schema import GROUP_CODES, code, is_country_code

WORLDWIDE = ("worldwide", "anywhere", "global")


def expand(tokens, regions):
    """-> (country codes, names that are not defined, worldwide?)."""
    tokens = [tokens] if isinstance(tokens, str) else list(tokens or [])
    defined = {name.lower(): [code(c) for c in members] for name, members in regions.items()}
    countries, unknown, worldwide = set(), [], False
    for token in (str(t).strip() for t in tokens):
        if token.lower() in WORLDWIDE:
            worldwide = True
        elif token.lower() in defined:
            countries.update(defined[token.lower()])
        elif is_country_code(token):
            countries.add(code(token))
        elif token:
            unknown.append(token.upper() if code(token) in GROUP_CODES else token)
    return countries, unknown, worldwide


def sponsorship_status(vacancy):
    if vacancy.get("sponsorship"):
        return str(vacancy["sponsorship"]).lower(), "as recorded in the vacancy"
    return wording.sponsorship(vacancy.get("description", ""))


def reasons(vacancy, profile):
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

    def condition(place):
        if place in conditions:
            found.append(("review", f"Your permission to work in {place} has conditions: {conditions[place]}"))

    if arrangement == "remote":
        allowed, unknown, worldwide = expand(vacancy.get("remote_countries"), profile.get("regions", {}))
        eligible_place = worldwide or (residence and residence in allowed)
        if not vacancy.get("remote_countries"):
            stated = f' Its location reads "{vacancy["location"][:80]}".' if vacancy.get("location") else ""
            found.append(("review", "Remote, but the vacancy does not record from which countries it may be done "
                                    f"(remote_countries).{stated}"))
        elif eligible_place:
            pass
        elif unknown:
            found.append(("review", f"Remote from {', '.join(unknown)}, which is not defined in [regions]."))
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
    elif not country:
        found.append(("review", "No country given, so work authorisation cannot be checked."))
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
    else:
        extra = " The posting says it does not sponsor." if status == "not_offered" else ""
        found.append(("review", f"Your profile does not confirm work authorisation for {country}.{extra}"))

    if arrangement != "remote" and is_country_code(country) and residence and country != residence:
        if relocate == "no":
            found.append(("review", f"The job is in {country}, you live in {residence} and will not relocate."))
        else:
            found.append(("note", f"The job is in {country}; you live in {residence}."))
    return found + wording.restrictions(vacancy.get("description", ""))
