"""The shape of profile.toml and of a vacancy file, and the checks on both.

A misspelt or invented entry would silently switch a check off, so unknown entries are errors. Free text of your own
goes under `notes`.
See docs/CONFIGURATION.md.
"""
import difflib
import re


class WorkspaceError(Exception):
    """A problem the user can fix; shown without a traceback."""


LEVELS = ("none", "a1", "a2", "b1", "b2", "c1", "c2", "native")
LIST_KEYS = ("work_authorisation", "needs_sponsorship", "employment_types", "contract_types", "skills",
             "qualifications", "never_claim", "citizenships")
TABLES = {
    "location": ("country", "city", "relocate"),
    "search": ("countries", "arrangements", "min_hours_per_week", "max_hours_per_week"),
    "salary": ("minimum", "currency", "period"),
    "exclude": ("employers", "industries", "titles"),
    "regions": None,                    # free names
    "authorisation": None,              # [authorisation.XX] per country, see authorisation.py
    "authorisation_conditions": None,   # country codes
    "authorisation_hours": None,        # country codes -> weekly hour limit
    "languages": None,                  # language names
    "contact": None,
    "screening": ("policy", "experience_tolerance_years", "experience_shortfall"),
    "test_scores": None,                # test names
    "background": ("student", "graduation", "degree_level", "study_fields", "experience_complete", "licences",
                   "experience"),
}
PROFILE_KEYS = ("name", "years_experience", "rules", "confirmed", "notes", *LIST_KEYS, *TABLES)
ARRANGEMENTS = ("remote", "remote-worldwide", "remote-regional", "hybrid", "onsite")
CONTRACT_TYPES = ("employee", "contractor")
RELOCATE = ("", "yes", "maybe", "no")
PERIODS = ("", "year", "month", "hour")
DEGREE_LEVELS = ("none", "school", "vocational", "bachelor", "master", "doctorate")
RULE_KEYS = ("phrases", "countries", "decision", "reason")
CONFIRMED_KEYS = ("employer", "type", "sentence", "answer")

VACANCY_KEYS = ("company", "title", "description", "country", "location", "url", "requisition_id", "arrangement",
                "remote_countries", "sponsorship", "employment_type", "contract_type", "hours_per_week", "salary",
                "industry", "required_skills", "required_qualifications", "required_languages", "notes")

_ALIASES = {"UK": "GB", "EL": "GR"}
# Two-letter codes that look like countries but name groups. They are never expanded here: define them in [regions].
GROUP_CODES = ("EU", "EZ", "UN")


def code(value):
    text = str(value or "").strip().upper()
    return _ALIASES.get(text, text)


def is_country_code(value):
    return bool(re.fullmatch(r"[A-Z]{2}", code(value))) and code(value) not in GROUP_CODES


def check_list(value, what):
    if not (isinstance(value, list) and all(isinstance(item, str) for item in value)):
        raise WorkspaceError(f'{what} must be a list, for example ["SQL", "Python"].')


def _check_countries(values, what):
    for value in values:
        if not is_country_code(value):
            from . import places  # it reads this module

            raise WorkspaceError(f"{what}: '{value}' is not a two-letter country code such as PK, US or DE. "
                                 f"{places.country_problem(value)}".strip())


def _known(key, known, where):
    if key in known:
        return
    close = difflib.get_close_matches(key.lower(), known, 1, 0.6)
    hint = f" Did you mean '{close[0]}'?" if close else " Put your own remarks under 'notes'."
    raise WorkspaceError(f"{where}: unknown entry '{key}'.{hint}")


def _number(value, what):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or value < 0:
        raise WorkspaceError(f"{what} must be a number, for example 20")


def _choice(value, allowed, what):
    if str(value).lower() not in allowed:
        raise WorkspaceError(f"{what} must be one of: {', '.join(a for a in allowed if a)}")


def _check_background(table):
    where = "profile.toml: [background]"
    if "student" in table:
        _choice(table["student"], ("yes", "no"), f"{where} student")
    graduation = table.get("graduation")
    if graduation is not None and not (isinstance(graduation, str)
                                       and re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", graduation)):
        raise WorkspaceError(f'{where} graduation is a month in quotes, for example "2027-03".')
    if "degree_level" in table:
        _choice(table["degree_level"], DEGREE_LEVELS, f"{where} degree_level")
    for key in ("study_fields", "licences"):
        check_list(table.get(key, []), f"{where} {key}")
    if not isinstance(table.get("experience_complete", False), bool):
        raise WorkspaceError(f"{where} experience_complete is true or false, without quotes.")
    experience = table.get("experience", {})
    if not isinstance(experience, dict):
        raise WorkspaceError('profile.toml: write the years per area under [background.experience], for example "sql" = 2')
    for name, years in experience.items():
        _number(years, f"profile.toml: [background.experience] {name}")


def check_profile(data):
    for key in data:
        _known(key, PROFILE_KEYS, "profile.toml")
    for key in LIST_KEYS:
        check_list(data.get(key, []), f"profile.toml: {key}")
    _number(data.get("years_experience", 0), "profile.toml: years_experience")
    for name, known in TABLES.items():
        table = data.get(name, {})
        if not isinstance(table, dict):
            raise WorkspaceError(f"profile.toml: {name} must be a [{name}] section")
        for key in table:
            if key in PROFILE_KEYS and name != "regions":
                raise WorkspaceError(f"profile.toml: '{key}' is inside [{name}]. Move it above the first [section].")
            if known:
                _known(key, known, f"profile.toml: [{name}]")

    _check_countries(data.get("work_authorisation", []), "profile.toml: work_authorisation")
    _check_countries(data.get("needs_sponsorship", []), "profile.toml: needs_sponsorship")
    both = {code(c) for c in data.get("work_authorisation", [])} & {code(c) for c in data.get("needs_sponsorship", [])}
    if both:
        raise WorkspaceError(f"profile.toml: {', '.join(sorted(both))} is in both work_authorisation and "
                             "needs_sponsorship. Keep it in one.")
    for item in data.get("contract_types", []):
        _choice(item, CONTRACT_TYPES, "profile.toml: contract_types")

    location = data.get("location", {})
    if location.get("country"):
        _check_countries([location["country"]], "profile.toml: [location] country")
    _choice(location.get("relocate", ""), RELOCATE, "profile.toml: [location] relocate")

    regions = data.get("regions", {})
    for name, members in regions.items():
        check_list(members, f"profile.toml: [regions] {name}")
        _check_countries(members, f"profile.toml: [regions] {name}")

    search = data.get("search", {})
    check_list(search.get("countries", []), "profile.toml: [search] countries")
    defined = {name.upper() for name in regions}
    for item in search.get("countries", []):
        from . import countries

        if not is_country_code(item) and item.upper() not in defined and not (
                countries.lookup(item) or countries.is_worldwide(item)):
            raise WorkspaceError(f"profile.toml: [search] countries: '{item}' is neither a country nor a name "
                                 "defined in [regions].")
    check_list(search.get("arrangements", []), "profile.toml: [search] arrangements")
    for item in search.get("arrangements", []):
        _choice(item, ARRANGEMENTS, "profile.toml: [search] arrangements")
    for key in ("min_hours_per_week", "max_hours_per_week"):
        if key in search:
            _number(search[key], f"profile.toml: [search] {key}")

    salary = data.get("salary", {})
    if "minimum" in salary:
        _number(salary["minimum"], "profile.toml: [salary] minimum")
        if salary["minimum"] and not (salary.get("currency") and salary.get("period")):
            raise WorkspaceError("profile.toml: [salary] needs currency and period together with minimum.")
    _choice(salary.get("period", ""), PERIODS, "profile.toml: [salary] period")

    for key in TABLES["exclude"]:
        check_list(data.get("exclude", {}).get(key, []), f"profile.toml: [exclude] {key}")

    from . import authorisation

    authorisation.check(data.get("authorisation", {}))
    both = {code(c) for c in data.get("authorisation", {})} & {code(c) for c in data.get("needs_sponsorship", [])}
    if both:
        raise WorkspaceError(f"profile.toml: {', '.join(sorted(both))} has an [authorisation] section and is also in "
                             "needs_sponsorship. Keep it in one place.")
    for key, text in data.get("authorisation_conditions", {}).items():
        _check_countries([key], "profile.toml: [authorisation_conditions]")
        if not isinstance(text, str):
            raise WorkspaceError("profile.toml: [authorisation_conditions] values are short texts.")

    for key, value in data.get("authorisation_hours", {}).items():
        _check_countries([key], "profile.toml: [authorisation_hours]")
        _number(value, f"profile.toml: [authorisation_hours] {key}")

    for key, value in data.get("contact", {}).items():
        if not isinstance(value, str):
            raise WorkspaceError(f'profile.toml: [contact] {key} must be in quotes, for example "+234 801 000 0000".')

    _check_background(data.get("background", {}))
    _check_countries(data.get("citizenships", []), "profile.toml: citizenships")
    policy = data.get("screening", {})
    if "experience_tolerance_years" in policy:
        _number(policy["experience_tolerance_years"], "profile.toml: [screening] experience_tolerance_years")
    _choice(policy.get("policy", "balanced"), ("flexible", "balanced", "strict"), "profile.toml: [screening] policy")
    _choice(policy.get("experience_shortfall", "review"), ("review", "block"), "profile.toml: [screening] experience_shortfall")
    for name, value in data.get("test_scores", {}).items():
        _number(value, f"profile.toml: [test_scores] {name}")

    for language, level in data.get("languages", {}).items():
        for covered in ("english", "german"):  # the languages with wording rules: a typo would switch them off
            if language.lower() != covered and difflib.SequenceMatcher(None, language.lower(), covered).ratio() >= 0.8:
                raise WorkspaceError(f"profile.toml: [languages] '{language}': did you mean '{covered}'?")
        _choice(level, LEVELS, f"profile.toml: language level for {language}")

    confirmed = data.get("confirmed", [])
    if not (isinstance(confirmed, list) and all(isinstance(entry, dict) for entry in confirmed)):
        raise WorkspaceError("profile.toml: write each answer under its own [[confirmed]] heading.")
    for entry in confirmed:
        if set(entry) != set(CONFIRMED_KEYS) or not all(isinstance(v, str) for v in entry.values()):
            raise WorkspaceError(f"profile.toml: every [[confirmed]] entry has {', '.join(CONFIRMED_KEYS)}, in quotes.")
        _choice(entry["answer"], ("yes", "partly", "no"), "profile.toml: [[confirmed]] answer")

    rules = data.get("rules", [])
    if not (isinstance(rules, list) and all(isinstance(rule, dict) for rule in rules)):
        raise WorkspaceError("profile.toml: write each of your rules under its own [[rules]] heading.")
    for rule in rules:
        for key in rule:
            if key not in RULE_KEYS:
                raise WorkspaceError(f"profile.toml: [[rules]] knows only {', '.join(RULE_KEYS)}; found '{key}'.")
        check_list(rule.get("phrases", []), "profile.toml: [[rules]] phrases")
        if not [p for p in rule.get("phrases", []) if p.strip()]:
            raise WorkspaceError("profile.toml: every [[rules]] entry needs phrases.")
        check_list(rule.get("countries", []), "profile.toml: [[rules]] countries")
        _check_countries(rule.get("countries", []), "profile.toml: [[rules]] countries")
        _choice(rule.get("decision", "review"), ("review", "block"), "profile.toml: [[rules]] decision")


def check_vacancy(data, name="vacancy"):
    if not isinstance(data, dict):
        raise WorkspaceError(f"{name}: a vacancy is one JSON object.")
    for key in data:
        if key != "id":
            _known(key, VACANCY_KEYS, name)
    for key in ("company", "title", "description", "country", "location", "url", "industry", "employment_type"):
        if not isinstance(data.get(key) or "", str):
            raise WorkspaceError(f"{name}: {key} must be text.")
    if data.get("country") and not is_country_code(data["country"]):
        raise WorkspaceError(f"{name}: country '{data['country']}' is not a two-letter code such as AE, JP or NG. "
                             "Leave it empty if you do not know it.")
    for key in ("required_skills", "required_qualifications"):
        check_list(data.get(key, []), f"{name}: {key}")
    remote = data.get("remote_countries", [])
    check_list([remote] if isinstance(remote, str) else remote, f"{name}: remote_countries")
    for key, allowed in (("arrangement", ("remote", "hybrid", "onsite")), ("sponsorship", ("offered", "not_offered")),
                         ("contract_type", CONTRACT_TYPES)):
        if data.get(key):
            _choice(data[key], allowed, f"{name}: {key}")
    hours = data.get("hours_per_week")
    if hours not in (None, ""):
        values = hours if isinstance(hours, list) else [hours]
        if not 1 <= len(values) <= 2:
            raise WorkspaceError(f"{name}: hours_per_week is a number or [lowest, highest].")
        for value in values:
            _number(value, f"{name}: hours_per_week")
    salary = data.get("salary")
    if salary not in (None, "", {}):
        if not isinstance(salary, dict):
            raise WorkspaceError(f'{name}: salary looks like {{"min": 1, "max": 2, "currency": "EUR", "period": "year"}}')
        for key in salary:
            _choice(key, ("min", "max", "currency", "period"), f"{name}: salary entry")
        for key in ("min", "max"):
            if salary.get(key) not in (None, ""):
                _number(salary[key], f"{name}: salary {key}")
        _choice(salary.get("period", ""), PERIODS, f"{name}: salary period")
    languages = data.get("required_languages", {})
    if not isinstance(languages, dict):
        raise WorkspaceError(f'{name}: required_languages looks like {{"french": "b2"}}')
    for language, level in languages.items():
        _choice(level, LEVELS[1:], f"{name}: required_languages {language}")
