"""What the screens need to let anyone choose countries, regions and towns without knowing codes.

Everything is answered from the bundled lists (countries.py, area.py): nothing is looked up online.
"""
from . import area, countries, places, subdivisions
from .schema import WorkspaceError

LIMIT = 12


def countries_list(language="en"):
    """-> every country as {code, name}, sorted by name in the language, plus the built-in regions as quick picks."""
    rows = sorted(({"code": c, "name": countries.name(c, language)} for c in countries.all_codes()),
                  key=lambda r: r["name"].casefold())
    regions = [{"key": k, "label": countries.LABELS.get(k, k.title()), "members": sorted(core), "edge": sorted(edge)}
               for k in countries.REGIONS for core, edge in [countries.region_members(k)]]
    return {"countries": rows, "regions": sorted(regions, key=lambda r: r["label"].casefold())}


def find_country(text, language="en"):
    """-> {status: ok | ambiguous | unknown, code, name, options: [{code, name}], message} for what a person typed:
    "Germany", "Deutschland", "de", "UK" ..."""
    word = str(text or "").strip()
    found = countries.lookup(word)
    if len(found) == 1:
        c = next(iter(found))
        return {"status": "ok", "code": c, "name": countries.name(c, language), "options": [], "message": ""}
    options = [{"code": c, "name": countries.name(c, language)} for c in (sorted(found) or countries.suggest(word))]
    return {"status": "ambiguous" if found else "unknown", "code": "", "name": "", "options": options,
            "message": places.country_problem(word)}


def find_places(text, country="", language="en"):
    """-> up to LIMIT towns whose name begins with the text (largest first), each {name, country, country_name}; with a
    country, only that country's. A name several countries share is marked, so the person is asked which."""
    key = area._key(text)
    if len(key) < 2:
        return []
    wanted = places.country_code(country) if country else ""
    seen, rows = set(), []
    for spelling, entries in area._gazetteer().items():
        if not spelling.startswith(key):
            continue
        for place in entries:
            if wanted and place[1] != wanted:
                continue
            if (place[0], place[1], place[2]) in seen:
                continue
            seen.add((place[0], place[1], place[2]))
            rows.append(place)
    rows.sort(key=lambda p: area.RANK[p])
    shared = {}
    for name, c, *_ in rows:
        shared.setdefault(name.casefold(), set()).add(c)
    return [{"name": n, "country": c, "country_name": countries.name(c, language), "shared": len(shared[n.casefold()]) > 1}
            for n, c, *_ in rows[:LIMIT]]


def check_place(city, country=""):
    """-> what the screen shows beside a town name: the question when several countries share it, else a plain line."""
    line = str(city or "").strip()
    if not line:
        return {"status": "empty", "message": "", "options": []}
    recorded = places.country_code(country) if str(country or "").strip() else ""
    found = [one for one in places.resolve(line, recorded if len(recorded) == 2 else "") if one["countries"]]
    if not found:
        return {"status": "unknown", "options": [], "message": f'"{line}" is not a place in the bundled list of towns of '
                "15,000 people or more. That is fine: it is kept as you wrote it."}
    one = found[0]
    names = [{"code": c, "name": countries.name(c)} for c in one["countries"]]
    if one["status"] == "ambiguous":
        listed = ", ".join(n["name"] for n in names)
        return {"status": "ambiguous", "options": names,
                "message": f'There is a "{one["place"]}" in {listed}. Which one do you mean? Add the country (or a state or '
                           'province) after the name, for example "Cambridge, MA".'}
    if recorded and one["known_in"] and recorded not in one["known_in"] and not one["also"]:
        elsewhere = ", ".join(countries.name(c) for c in one["known_in"][:4])
        return {"status": "check", "options": names,
                "message": f'I know no town called "{one["place"]}" of 15,000 people or more in {countries.name(recorded)}; '
                           f"the name is used in {elsewhere}. If it is a smaller town, it is kept as you wrote it."}
    if one["status"] == "conflict":
        return {"status": "conflict", "options": names, "message": f'"{line}" does not fit the country you chose.'}
    return {"status": "ok", "options": names, "message": f'{one["place"]}, {names[0]["name"]}'}


def authorisation_rows(profile):
    """-> the work-permission rows the screen edits, from every way the profile states them."""
    from . import authorisation

    rows = []
    for c, entry in sorted(authorisation.entries(profile).items()):
        rows.append({"country": c, "country_name": countries.name(c), "status": entry["status"],
                     "hours_per_week": entry.get("hours_per_week", ""), "employer": entry.get("employer", ""),
                     "sector": entry.get("sector", ""), "expires": entry.get("expires", ""), "note": entry.get("note", "")})
    return rows


def authorisation_table(rows):
    """-> ({code: entry}, [citizenship codes]) from the screen's rows; a country named twice or not known is refused."""
    from . import authorisation

    table, citizen = {}, []
    for row in rows:
        if not isinstance(row, dict) or not str(row.get("country") or "").strip():
            continue
        found = find_country(row["country"])
        if found["status"] != "ok":
            raise WorkspaceError(found["message"] or f'Choose a country for "{row["country"]}".')
        c = found["code"]
        if c in table:
            raise WorkspaceError(f"{found['name']} is listed twice in your right to work. Keep one row for it.")
        entry = {"status": str(row.get("status") or "visa")}
        for key in ("employer", "sector", "expires", "note"):
            if str(row.get(key) or "").strip():
                entry[key] = str(row[key]).strip()[:200]
        hours = row.get("hours_per_week")
        if hours not in (None, ""):
            try:
                entry["hours_per_week"] = float(hours) if "." in str(hours) else int(hours)
            except ValueError:
                raise WorkspaceError(f"Hours a week for {found['name']} must be a number.")
        table[c] = entry
        if entry["status"] == "citizen":
            citizen.append(c)
    authorisation.check(table)
    return table, citizen
