# Configuration

Everything about you is in `profile.toml` in your workspace. Nothing about any country is built into your profile:
you state the facts, the rules compare them with each vacancy, and whatever cannot be settled becomes `REVIEW`.

Rolekeel does **not** know any country's immigration, tax or employment law. It never decides that you are legally
allowed to work somewhere. It only compares what you wrote with what the vacancy says.

## profile.toml

Countries are two-letter codes (`PK`, `US`, `DE`, `BR`, ...). `UK` is read as `GB`. An empty value means "not said".
Top-level entries must come **before** the first `[section]`. Unknown entries are errors, in the profile and in
vacancy files, so that a typo cannot switch a check off; keep your own remarks under `notes`.

```toml
name = "Your Name"
years_experience = 0
skills = []
qualifications = []        # degrees, licences, certificates, spelled as vacancies spell them
never_claim = []           # tools you have not used; a document naming one cannot be approved

work_authorisation = []    # countries where you may work today
needs_sponsorship = []     # countries where you could work only if the employer sponsors a visa
employment_types = []      # full-time, part-time, internship, working-student, temporary ...
contract_types = []        # employee, contractor

[location]
country = ""               # where you live
city = ""
relocate = ""              # "yes", "maybe" or "no"

[search]
countries = []             # where you want on-site or hybrid work: codes or your own region names
arrangements = []          # remote, remote-worldwide, remote-regional, hybrid, onsite
# min_hours_per_week = 20
# max_hours_per_week = 40

[salary]
# minimum = 40000
currency = ""              # EUR, USD, PKR ...
period = ""                # year, month, hour

[exclude]
employers = []
industries = []
titles = []                # words or phrases, for example "sales"

[regions]                  # your own names for groups of countries
# dach = ["DE", "AT", "CH"]

[authorisation_conditions] # a permit with limits: such vacancies are always REVIEW
# DE = "student permit, limited working days"

[languages]                # any language: none, a1, a2, b1, b2, c1, c2, native
# english = "c1"

[contact]                  # used only to check your documents
email = ""
phone = ""                 # with + and the country code

# Your own screening rules, as many as you like:
# [[rules]]
# phrases = ["security clearance"]
# countries = ["US"]       # optional: only for jobs in these countries
# decision = "review"      # or "block"
# reason = "I have no clearance"
```

Five complete fictional examples are in [`examples/profiles/`](../examples/profiles).

## Vacancy files

`company`, `title` and `description` are required. Everything else is optional, but a missing fact usually means
`REVIEW`.

| Field | Meaning |
| --- | --- |
| `country`, `location` | where the job is based (two-letter code, free-text city) |
| `arrangement` | `remote`, `hybrid` or `onsite` |
| `remote_countries` | from where a remote job may be done: codes, your region names, or `worldwide` |
| `sponsorship` | `offered` or `not_offered` |
| `employment_type`, `contract_type` | as in your profile; `employee` or `contractor` |
| `hours_per_week` | a number, or `[20, 30]` |
| `salary` | `{"min": 50000, "max": 60000, "currency": "USD", "period": "year"}` |
| `required_skills`, `required_qualifications` | lists |
| `required_languages` | `{"french": "b2"}` |
| `industry`, `url`, `requisition_id` | used for exclusions and duplicate detection |
| `notes` | your own remarks; ignored by the rules |

## How a decision is made

Any `block` reason gives `BLOCKED`, otherwise any `review` reason gives `REVIEW`, otherwise `ELIGIBLE`.
`ELIGIBLE` means "nothing in the rules stops this", not "you qualify".

| Situation | Result |
| --- | --- |
| Excluded employer, industry or title | block |
| A language the vacancy lists in `required_languages`, or clearly requires (English or German), and you have none (with an empty `[languages]`: review) | block |
| Native English required and yours is not native | block |
| Job in a country in `needs_sponsorship` and the posting says it does not sponsor | block |
| Remote only from countries that do not include yours, and `relocate = "no"` | block |
| A rule of yours with `decision = "block"` matches | block |
| No country, or a country in neither authorisation list | review |
| Sponsorship needed and offered, or not mentioned | review |
| Remote without saying from where, or an undefined region (including `EU` or `EMEA`: define it) | review |
| Remote only from elsewhere, and you might relocate | review |
| Remote, and your profile does not confirm you may work where you live | review |
| A language demand the rules can only half read, or a posting the rules cannot read | review |
| Citizenship or security-clearance wording | review |
| Preferences not met: arrangement, target country, employment or contract type, hours, salary | review |
| More than a year of experience, qualifications or most required skills missing | review |

Salaries are compared only in the same currency and period. There is no currency conversion.

## Language rules

| Language of the requirement | What the rules do |
| --- | --- |
| German and English | dedicated wording rules (`src/rolekeel/rules/`); clear requirements can block |
| Other languages named in English wording ("fluent French required") | `REVIEW` |
| `required_languages` in the vacancy file, any language | compared with your levels |
| A posting written in another language or script | `REVIEW`: its requirements were not checked. This applies even if you speak it |

To add a language, see [CONTRIBUTING](../CONTRIBUTING.md).

## Job sources

Add vacancies one by one (`rolekeel add`), from a file, or from public company boards. Your own list lives in
`sources.toml` in the workspace; `rolekeel fetch` without arguments reads all of it.

```toml
[[source]]
kind = "greenhouse"        # greenhouse, lever or file
board = "example-company"  # for kind = "file": the path of a JSON list of vacancies
match = "analyst"          # optional: title contains
limit = 10
```

Boards rarely say who may apply, so imported vacancies often start as `REVIEW`. Complete `country`,
`remote_countries` or `sponsorship` in the vacancy file from the posting.

## What a model is told

Only when you use `prompt` or `ask`: experience years, skills, qualifications, languages, work authorisation,
sponsorship needs, employment and contract types, the country you live in, whether you would relocate, your `[search]`
section and your `[regions]`, plus the vacancy. **Never** your name, contact details, city, salary wishes,
exclusions, permit conditions, your own rules or `never_claim`.
