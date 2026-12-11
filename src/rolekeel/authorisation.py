"""Where you may work, and on what terms: one reader for every way the profile says it.

Nothing about any country's law is encoded. The profile states, per country, a status and its limits:

    [authorisation.PT]
    status = "visa"             # citizen | permanent | visa | sponsorship (you would need the employer to sponsor)
    hours_per_week = 20         # optional limits: weekly hours, one employer, one sector, an end date
    employer = "Example Ltd"
    sector = "education"
    expires = "2027-03-31"
    note = "renewal pending"

The older keys (work_authorisation, needs_sponsorship, citizenships, authorisation_hours, authorisation_conditions) keep
working and are merged in. `normalise` returns a profile in which the older keys hold the merged result, so every check
that reads them sees the same facts. A limit that is not met, or an expired permission, is a question and never a block.
"""
from datetime import date

from .schema import WorkspaceError, code, is_country_code

STATUSES = ("citizen", "permanent", "visa", "sponsorship")
KEYS = ("status", "hours_per_week", "employer", "sector", "expires", "note")
FREE = ("citizen", "permanent")  # no limits are implied


def check(table):
    if not isinstance(table, dict):
        raise WorkspaceError("profile.toml: [authorisation] holds one [authorisation.XX] section per country.")
    for key, entry in table.items():
        if not is_country_code(key):
            raise WorkspaceError(f"profile.toml: [authorisation.{key}] must be named with a two-letter country code, "
                                 "for example [authorisation.PT].")
        if not isinstance(entry, dict):
            raise WorkspaceError(f"profile.toml: [authorisation.{key}] is a section with status, limits and a note.")
        for name, value in entry.items():
            if name not in KEYS:
                raise WorkspaceError(f"profile.toml: [authorisation.{key}] knows only {', '.join(KEYS)}; found '{name}'.")
            if name == "hours_per_week" and (isinstance(value, bool) or not isinstance(value, (int, float)) or value < 0):
                raise WorkspaceError(f"profile.toml: [authorisation.{key}] hours_per_week is a number, for example 20.")
            if name != "hours_per_week" and not isinstance(value, str):
                raise WorkspaceError(f"profile.toml: [authorisation.{key}] {name} is text in quotes.")
        if entry.get("status", "visa") not in STATUSES:
            raise WorkspaceError(f"profile.toml: [authorisation.{key}] status is one of {', '.join(STATUSES)}.")
        if entry.get("expires"):
            try:
                date.fromisoformat(entry["expires"])
            except ValueError:
                raise WorkspaceError(f'profile.toml: [authorisation.{key}] expires is a date such as "2027-03-31".')


def entries(profile, today=None):
    """-> {country: {status, hours_per_week, employer, sector, expires, note, expired}} from every older and newer key."""
    today = today or date.today()
    found = {}
    for place in profile.get("work_authorisation", []):
        found[code(place)] = {"status": "visa"}
    for place in profile.get("citizenships", []):
        found.setdefault(code(place), {"status": "citizen"})
    for place in profile.get("needs_sponsorship", []):
        found[code(place)] = {"status": "sponsorship"}
    for place, entry in profile.get("authorisation", {}).items():
        found[code(place)] = {"status": "visa", **entry}
    for place, hours in profile.get("authorisation_hours", {}).items():
        found.setdefault(code(place), {"status": "visa"}).setdefault("hours_per_week", hours)
    for place, text in profile.get("authorisation_conditions", {}).items():
        found.setdefault(code(place), {"status": "visa"}).setdefault("note", text)
    for entry in found.values():
        entry["expired"] = bool(entry.get("expires")) and date.fromisoformat(entry["expires"]) < today
    return found


def normalise(profile, today=None):
    """The profile with the older keys filled from the merged view; the input is not changed."""
    found = entries(profile, today)
    authorised = [c for c, e in found.items() if e["status"] != "sponsorship" and not e["expired"]]
    out = dict(profile)
    out["work_authorisation"] = sorted(authorised)
    out["needs_sponsorship"] = sorted(c for c, e in found.items() if e["status"] == "sponsorship")
    out["authorisation_hours"] = {c: e["hours_per_week"] for c, e in found.items() if "hours_per_week" in e}
    out["authorisation_conditions"] = {c: e["note"] for c, e in found.items() if e.get("note")}
    return out


def limits(profile, place, vacancy, hours):
    """-> [(severity, text)] for the limits of the permission in one country, judged against this vacancy."""
    entry = entries(profile).get(code(place))
    if not entry:
        return []
    found = []
    if entry["expired"]:
        found.append(("review", f"Your permission to work in {place} ended on {entry['expires']}; it is not counted."))
        return found
    if entry.get("expires"):
        found.append(("note", f"Your permission to work in {place} runs until {entry['expires']}."))
    if entry.get("employer") and str(vacancy.get("company") or "").strip().casefold() != entry["employer"].strip().casefold():
        found.append(("review", f"Your permission in {place} is tied to {entry['employer']}; this job is at "
                                f"{vacancy.get('company') or 'another employer'}."))
    if entry.get("sector"):
        found.append(("review", f"Your permission in {place} is limited to the sector {entry['sector']}: check that this "
                                "job is in it."))
    return found
