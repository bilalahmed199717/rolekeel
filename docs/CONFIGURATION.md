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
citizenships = []          # only if you want citizenship demands compared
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

[screening]
# experience_tolerance_years = 1   # missing years that are only a note
# policy = "balanced"             # "flexible", "balanced" or "strict": what an unmet or related-only requirement does
#                                   (table under "How a decision is made")

[test_scores]
# ielts = 6.5              # also toefl, toeic, duolingo

[authorisation.PT]         # one section per country where you may work, or would need sponsorship. Any country.
# status = "visa"          # citizen | permanent | visa | sponsorship (you would need the employer to sponsor)
# hours_per_week = 20      # limits, all optional: weekly hours, one employer, one sector, an end date.
# employer = "Example Ltd" # A limit you do not meet, or an end date in the past, is a question for you, never a block.
# sector = "education"
# expires = "2027-03-31"
# note = "renewal pending"
# The window's "Right to work" rows write these sections; the older lists above keep working and are merged in.

[authorisation_hours]      # a weekly limit of your permit. Stated hours within it give a note, with your permit
# DE = 20                  # condition quoted, instead of a question. Leave it out if other limits matter too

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

## Background facts (optional)

Requirements such as enrolment, a degree, a study field, experience in a named area or a licence are compared with
this table. Every fact is stated, stated as absent (`"no"`, `"none"`, `0`, `[]`) or left out. **Left out is never read
as absent**: it can make a vacancy `REVIEW`, never `BLOCKED`.

```toml
[background]
student = "no"                    # "yes" | "no"
graduation = "2027-03"            # expected (student) or past completion month
degree_level = "bachelor"         # none | school | vocational | bachelor | master | doctorate: highest COMPLETED
study_fields = ["business informatics"]   # of completed degrees/training and of current studies
experience_complete = true        # [background.experience] lists all your professional areas
licences = ["driving licence"]    # [] = none

[background.experience]           # years of professional experience per area, skill or technology; 0 = none
"data analysis" = 2
"sql" = 2
"sap" = 0
```

Certifications and other qualifications stay in `qualifications`. `[background]` is never sent to a model.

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
| On-site or hybrid in another country, `relocate = "no"`, and that country is not in your `[search]` countries | block |
| Remote, the location line names only places that do not include yours, and `relocate = "no"` | block |
| A rule of yours with `decision = "block"` matches | block |
| No country, or a country in neither authorisation list | review |
| Sponsorship needed and offered, or not mentioned | review |
| Remote without saying from where, or an undefined region in `remote_countries` (including `EU` or `EMEA`: define it) | review |
| Remote only from elsewhere, and you might relocate | review |
| Remote, and your profile does not confirm you may work where you live | review |
| The posting plainly limits residence or remote work to places without yours, and `relocate = "no"`, with the sentence quoted | block |
| A language demand the rules can only half read, or a posting the rules cannot read | review |
| Citizenship or security-clearance wording | review |
| A time zone or working hours of an office are named, or the right to work in a country you did not list is asked | review or note |
| Preferences not met: arrangement, target country, employment or contract type, hours, salary | review |
| German asked as "fluent", "good" or B1 and above, and your German is A2 or lower | block |
| Hiring limited to named countries that do not include yours | block or review |
| Qualifications or required skills missing | review |
| Residency limit in the text elsewhere: block if `relocate = "no"` and the wording is plain | block or review |
| Right to work required where you would need sponsorship that is not offered | block |
| A test score above yours, plainly required (none listed: review) | block |
| Citizenship, right to work or residence wording that cannot be settled | review |

"Remote" is not "remote worldwide". Where the job is, from where it may be done (worldwide, named countries or a
region such as the EU, EEA or EMEA, or not stated), where applicants must live and whose right to work is asked are read
separately, in seven languages (`rules/geography.py`). Only plain wording blocks; a wish restricts nobody; what a
posting does not state stays a question.

Your search is a separate matter from eligibility. When you name `[search]` (or `[target]`) countries, a posting from a
source is not imported, or not shortlisted if already stored, when it is plainly limited to other countries, or is listed
in another country and does not say it may be done from yours. It is shown with the reason under "Left out by your
filters"; one you add from there, or by hand, stays.

Requirements are read from the posting once and typed: enrolment, degree level, study field, experience years,
experience area, skill, licence, certification, residence and hours. Each is compared with your facts and is `met`,
`unmet`, `unknown` or `transferable`, with the sentence it comes from. Wished-for ("ideally", "a plus", "von Vorteil")
never affects the decision.

What `[screening] policy` does with a **mandatory** requirement. "block" is `BLOCKED`, "review" is `REVIEW`. A
requirement that is met has no effect. A preferred one never changes a decision, and missing information is never
treated as confirmation. A stricter policy never gives a milder decision. The table is one data structure in
`src/rolekeel/policy.py`.

<!-- policy table -->
| Requirement | Status | `flexible` | `balanced` (default) | `strict` |
| --- | --- | --- | --- | --- |
| `language`, `enrolment`, `authorisation`, `residence`, `licence`, `certification`, `hours` | `unmet` | block | block | block |
| Degree level, study field, experience in a named area: `degree_level`, `study_field`, `experience_area` | `unmet` (0 years, or absent from a complete list) | review | block | block |
| Total years of experience: `experience_years` | `unmet` (short by more than your tolerance, 1 year) | review | review | block |
| A skill or tool, or anything else: `skill`, `other` | `unmet` | review | review | review |
| Any requirement | `transferable` (only related to yours) | review | review | review |
| Any requirement | `unknown` | review | review | review |
<!-- end of policy table -->

How the statuses are reached:

- One requirement is listed once. A tool asked as experience ("experience with Git") counts as a skill, unless your
  profile states 0 years of it, which counts as that area unmet.
- "N years in X" is compared with your years in X. If you give years per area but none for X, it is unknown (or unmet
  when even your total is too small). Without `[background.experience]`, your total is used for your own field.
  Without `years_experience`, your longest area is a lower bound; areas are never added up.
- "A or B" needs one of them; "A, B and C" needs all of them.
- An area is read with the same occupation families the shortlist uses. With a complete list it is unmet only when every
  telling word of the area belongs to another occupation; anything else stays a question.
- "Knowledge of X" is asked as a skill even when the word list does not know X. It is met by your listed areas and
  skills, and otherwise unknown.
- A named language level (C1) above yours is unmet. Wording such as "fluent" or "very good" one step above your level
  stays a question, because it names no level.
- Weekly hours: unmet when even the lowest number asked is above your limit. A range that only reaches above it is a
  question. Without a limit, a stated number is a question unless you search full-time work and it is a full week.
- Shifts, nights, weekends, on-call duty and fixed times of day, and routine checks (criminal record, measles or
  vaccination proof, food hygiene instruction, first aid), are listed with their sentence and a question. Unanswered,
  they change nothing under Flexible and Balanced; Strict reviews them. Answered "no", they block like any stated demand.
  A weekly number of hours against your limit, registrations, licences and other certificates are decided as usual.
- Professional registration and state recognition are met when your qualifications show them, and checks (criminal
  record, measles protection, food hygiene instruction, first aid) when your qualifications or licences name them.
  Otherwise they are a question; not listing a check is never read as not having it.
- A lorry or bus licence class (C, CE, D) is not met by a car licence.
- The shortlist puts your own field before a neighbouring one and roles far above your years after both, and only then
  eligible before to-be-checked.
- When you will not relocate, an on-site job more than 100 km from your city is unmet only if the posting asks you to be
  there; if it says nothing about it, or also mentions remote work or other sites, it is a question.

- "A degree or ongoing studies" is met by either. A missing tool is a question even when only first or basic knowledge
  of it is asked.
- Company and founder descriptions are not read as requirements.
- Questions are also raised for a volunteer role, commission-only pay, and a team-lead title when your profile states no
  leadership experience.

Unmet needs a stated fact: `student = "no"`, a `degree_level`, `study_fields`, `licences`, a `0` in
`[background.experience]`, or `experience_complete = true`. A plainly required PhD with none in `qualifications` also
blocks. Each open item that a fact of yours would settle names that `profile.toml` key.

The lists keep their answers in `cache/assessments.json` inside the workspace, so they open quickly after a restart.
Deleting the file loses nothing. An approval review never reads it, and it is no part of what an approval covers.

**Answering an open line.** Where a requirement is "not known" or "close to yours", the vacancy screen lets you answer
whether you meet it. The answer is kept in `profile.toml` and applies to that sentence in that employer's postings:

```toml
[[confirmed]]
employer = "Example Ltd"
type = "experience_area"
sentence = "You have looked after a community garden."
answer = "no"              # "yes" | "partly" (only related) | "no" (nothing like it)
```

"no" counts as not met and "partly" as only related, so the table above applies to them. "yes" settles that line, but a job never becomes ELIGIBLE
through your answers alone: the program may not have read everything the posting asks. An answer never overrides what
your profile already shows.

Two more answers are given beside the decision and never change it: **relevance** (is it your occupation; senior titles
and other fields count here) and **competitiveness** (strong, fair, weak or unknown, from experience, qualifications and
wished-for requirements). It is never "strong" while something required is not known or not met.

Salaries are compared only in the same currency and period. There is no currency conversion.

## Language rules

| Language of the requirement | What the rules do |
| --- | --- |
| German and English | built-in wording rules (`src/rolekeel/rules/`); clear requirements can block |
| French, Spanish, Portuguese, Italian, Dutch, Polish, Swedish | rule packs ([ADDING_A_LANGUAGE](ADDING_A_LANGUAGE.md)); clear requirements can block |
| Other languages named in English wording ("fluent French required") | `REVIEW` |
| `required_languages` in the vacancy file, any language | compared with your levels |
| A posting written in another language or script | `REVIEW`: its requirements were not checked. This applies even if you speak it |

To add a language, see [CONTRIBUTING](../CONTRIBUTING.md).

## Job sources and lanes

Add vacancies one by one (`rolekeel add`), from a file, or from public sources listed in `sources.toml` in your
workspace. `rolekeel daily` or `rolekeel fetch` reads them.

```toml
# Lanes are your search directions, most important first. A title belongs to the first lane that matches.
# Without lanes, every title is taken.
[[lane]]
name = "data"
titles = ["data analyst", "business intelligence"]
exclude_titles = ["senior", "director"]

[[lane]]
name = "support"
titles = ["it support", "help desk"]

[[source]]
kind = "greenhouse"
board = "example-company"
# match = "analyst"        # title contains
# limit = 10               # at most this many new ones from this source per search; see [budget] in SOURCES.md
# lane = "data"            # use only this lane for this source
```

Do not know an employer's board name? `rolekeel find-boards "Employer Name"` (or Sources, "Find an employer's own job
page") tries a few spellings of the names you give against Greenhouse, Lever, Ashby and Personio, one request at a time,
at most 40 per run, and prints the `[[source]]` blocks it would add; `--add` appends them, and `rolekeel add-boards FILE`
adds boards from a plain list. See [SOURCES.md](SOURCES.md), "Finding an employer's own job page by name".

| `kind` | `board` | A missing vacancy means |
|---|---|---|
| `greenhouse`, `lever`, `lever-eu`, `ashby`, `personio` | the company's name in its careers-page address | closed |
| `workable` | the company's name in its careers-page address (`apply.workable.com/<name>`): Workable's [public endpoint](https://workable.readme.io/reference/jobs-1) | nothing |
| `recruitee` | the company's name in `<name>.recruitee.com`. Recruitee [documents](https://docs.recruitee.com/reference/authentication-1) that from 10 February 2027 it answers only with the employer's token, which Rolekeel does not use | nothing |
| `arbeitnow` | any word, for example `germany`; off until you confirm its terms (`rolekeel fetch arbeitnow germany --accept-terms`, or the window's question); reads arbeitnow.com newest first, up to 14 pages a search, 5 s apart, goes on from there next time, and says when the list was cut off. Its terms ask for a link back; commercial use of its API needs their agreement | nothing |
| `rss` | the https address of a feed (for example a Teamtailor careers site); `company` names the employer | nothing |
| `jobicy` | a search tag such as `data`; credit Jobicy and apply through its link. Up to 5 pages of 100 a search, at most once an hour | nothing |
| `himalayas` | the words to search for, such as `data analyst`; remote jobs, the newest 20 results (per country, when you search at most three). Its API terms ask you to name and link Himalayas, apply through its link and not pass jobs on to other boards | nothing, until the expiry date it gives |
| `jobtech` | the words to search for, such as `data analyst`: Platsbanken, the Swedish Public Employment Service's [JobSearch API](https://data.arbetsformedlingen.se/dataservice/jobsearch/) (CC0, no key), newest first, up to 5 pages of 100 a search | nothing, until the application deadline passes |
| `teaching-vacancies` | `england`: school jobs from the Department for Education's [API](https://teaching-vacancies.service.gov.uk/api/v1/jobs.json) (Open Government Licence v3.0, no key), newest first, up to the search budget's pages (20); a longer list is reported and continued by the next search. Its terms forbid charging applicants a fee | nothing, until the closing date passes |
| `file` | the path of a JSON list of vacancies | nothing |

What each provider's pages said, with requests per run, is in [SOURCES.md](SOURCES.md). Employer careers pages
(Greenhouse, Lever, Ashby, Personio, Recruitee, Workable, Teamtailor) are documented for the employer's own site, or not
clearly for programs like this one: Rolekeel reads one only when you add it and never offers it as a source.

Check a source's terms before you add it. Feeds are read only where the site's `robots.txt` allows. A source that
fails or brings nothing new several days running rests for a few days; `--all` reads it anyway, and changing the
source or your lanes ends the rest.

**How often:** Jobicy is read at most once an hour, as it asks. Arbeitnow is read at most every 15 minutes (our own
caution: its list takes many requests); a search in between says so and leaves what is known as it is.

**Verification states:** `verified open` (listed in the last three days), `open when last checked`, `closed`,
`inaccessible` (the source could not be read, which says nothing about the vacancy) and `unverified`.
`rolekeel verify <id> --seen open|closed` records what you saw yourself.

#### Targeting

An optional `[target]` table says what to import. It applies to every source, on top of your lanes. It may stand alone in the file, before the first
`[[source]]` is added; nothing is read until there is one.

```toml
[target]
titles = ["data analyst", "business intelligence"]   # the title must hold one of these
exclude_titles = ["senior", "lead"]
countries = ["DE", "Sweden"]          # replaces the countries taken from your profile
cities = ["Berlin"]                   # added to the places in area.toml
radius_km = 50                        # around those cities
arrangements = ["remote", "hybrid"]   # remote, hybrid, onsite
employment_types = ["working-student", "internship"]   # also full-time, part-time, temporary
only_my_titles = true                 # take nothing beyond your titles; off unless set
```

Every key is optional. What a posting does not say never excludes it: an unstated arrangement or employment type, or an
unclear location, is kept. The employment type is read from the title first (`Werkstudent`, `Praktikum`, `Teilzeit`),
then from what the source states; a working student job also counts as part-time. Remote jobs are not filtered by city,
and a source with `anywhere = true` ignores countries and cities. The run counts what was left out.

A title in `[target]` or a lane matches when **all of its words** are in the posting's title, in any order and with
other words between them: `social media manager` finds "Social Media & Content Manager*in". Gender markers are ignored,
hyphens are read as spaces, common German and English names for the same job are known (`data analyst` finds
`Datenanalyst`), and so are word forms and the usual compounds (`software developer` finds "Software Engineering
Intern" and "Werkstudent Software Development"; `Lagermitarbeiter` finds "Mitarbeiter im Lager"). `Junior` is not asked
for unless the posting's title is a senior one. Excluded titles are read as written, so they never exclude more.

A different job does not match, however close: list those titles too. `discovery.suggest_titles(workspace)` proposes
some from the titles you have and from your profile's skills, study fields and experience; nothing is added by itself.

Titles name only one wording each, so a posting whose title matches none of yours is **still imported when it reads as
your field**: its field is one of yours and the field of a title you search for, or its title is close to one of them. It is marked "not one of your job
titles" with the reason. This never happens for a title in `exclude_titles`, for a title usually too senior for your
`years_experience`, or past a source's `match`; the other filters above still apply. Under a source's `limit`, jobs that
match your titles are imported first (a title of another field, or too senior for you, after the rest), then the others
closest to your field first.

With `only_my_titles = true` (the box "Only my job titles" under Sources) none of this widening happens: a posting is
imported only when its title matches one in `[target]` or in a lane, in the sense above (German and English names, word
forms and compounds included). The others are held back and listed as left out. It has no effect while you name no
titles, and it does not remove anything already imported.

#### What was left out

Postings that your titles, lanes, `match`, arrangements, employment types or a source's `limit` held back are not
silently lost. Each run counts them by title, and the last reading of each source keeps up to 100 of them (those closest
to what you search first) in `left_out.json` in your workspace. `discovery.left_out(workspace)` lists them and
`discovery.keep(workspace, ids)` imports the ones you pick, without asking the source again. Postings outside your
countries are listed too, each with the reason; those outside your radius are only counted.

#### Which sources earn their place

`discovery.source_relevance(workspace)` counts, per source, how many imported vacancies are on your field.

`discovery.suggest_sources(workspace)` names public sources you have not added that cover your titles and countries (it
requests nothing), and `employers.suggest(workspace)` names employers seen in job-board listings that fit your lanes.

Not included, because they need a key or registration: USAJOBS, France Travail and the Norwegian vacancy feed (its open
token is rotated; a lasting one needs an e-mail registration).

Not included for other reasons: Canada's Job Bank (its XML feed is for registered job boards with a Canadian business
number, and its terms restrict automated use); service.bund.de (its RSS items carry no advert text, and its
`robots.txt` shuts out the advert pages); Rippling and Pinpoint public boards (no vendor documentation permitting this
use was found).

Not included, because automated reading is not clearly permitted: SmartRecruiters (its API host's `robots.txt` shuts
out all but one named crawler), Remotive (`robots.txt` disallows `/api/`), Bundesagentur fuer Arbeit (no official
public API or permission was found; the community-documented one needs a key), The Muse (terms page refused our request) and
Remote OK (its feed adds a tracking tag tied to the requester to the posting text).

### Preferred places and radius

`area.toml` in your workspace (separate from `profile.toml`, so a model is never told it):

```toml
places = ["Lisbon", "Porto, PT"]
radius_km = 50               # 1 to 2000
```

New on-site and hybrid vacancies farther than the radius from every place are not imported; the run counts them.
Remote jobs, unknown or unclear locations, a country, state or region on its own, and sources with `anywhere = true` are never filtered. If one of your own
places is unknown, nothing is filtered. Distances are straight lines between town centres, from an offline list of
places with 15,000 people or more: [GeoNames](https://www.geonames.org), CC BY 4.0
(`src/rolekeel/demo_data/places.txt`). A small village that shares its name with a larger town elsewhere in the same
country can be misjudged.

### Age, disappeared listings and source health

Each fetched vacancy keeps the posted date (when the source gives one), the day first seen and the day last seen. It is
labelled `new` (up to 3 days), `recent` (14), `ageing` (30) or `old`; `gone` when a successful read no longer lists it
(on a source that shows only its newest entries that does not mean closed), and `closed`. Each source has a status:
`ok`, `failing`, `empty` (nothing listed, or nothing fits your lanes), `resting` or `never run`.

### Employers seen on job boards

From the listings of job boards and feeds (never by crawling), Rolekeel counts which employers have openings that fit
your lanes and which of your skills they name. It links an employer's own careers page, for you to open, only when that
address appears
in a listing (a link to one Workable posting does not name the employer, so it is not used) (including a Greenhouse, Lever or Ashby widget or API address, and a Teamtailor site). To read it, add
it as a source yourself.

Sources rarely say who may apply, so imported vacancies often start as `REVIEW`. Complete `country`,
`remote_countries` or `sponsorship` in the vacancy file from the posting.

## Facts you may claim (optional)

`facts.toml` in the workspace:

```toml
[[fact]]
kind = "education"         # education, employment, skill, project, qualification, language, other
name = "BSc Computer Science"
status = "verified"        # verified, confirmed, inferred, unsupported
evidence = "evidence/degree.pdf"   # required for "verified": a file inside the workspace
also = ["B.Sc."]           # other names for the same thing

[[fact]]
kind = "skill"
name = "Kubernetes"
status = "inferred"        # a document mentioning it cannot be approved
```

For a CV draft, facts may also use `kind = "summary"`, `organisation`, `start`, `end` and `details` (a list of
sentences in your own words, used as written). `rolekeel facts --start` writes a first file from your profile, and
`rolekeel cv <id>` builds `documents/<id>/cv-draft.docx` from verified and confirmed facts only.

### Wording in German and English

Nothing is translated. Where a fact reads differently in the other language, record that wording too:

```toml
[[fact]]
kind = "employment"
name = "Registered Nurse"
status = "confirmed"
start = "2022-10"
details = ["Carried out wound care as prescribed."]
name_de = "Pflegefachfrau"          # also: name_en, organisation_de, organisation_en
details_de = ["Wundversorgung nach ärztlicher Anordnung."]   # also: details_en
```

Language names, levels such as "native", and country names are the only words put into the other language for you.
A line that exists only in the other language is left as it is in a CV, with a note, and is not quoted in a letter,
which gets a marked place instead.

### Filling in facts from a CV you have

`rolekeel facts --import my-cv.docx` (or "Fill in from a CV you already have" under CV in the window) reads a Word,
PDF or text CV in English, German, French, Spanish, Portuguese, Italian or Dutch and proposes facts, each with the lines it was read from. Reading stores nothing.
You confirm one fact at a time; it is added as `confirmed`, never `verified`. Contact details are not taken over, and
lines that cannot be placed are listed. PDF needs the optional reader. Check every proposal: unusual layouts (columns,
text boxes) can be read in the wrong order or not at all.

### The cover letter

`rolekeel cv <id> --letter` writes a letter from your facts in English, German, French, Spanish, Portuguese, Italian or Dutch: subject, salutation without a gender
("Guten Tag," / "Dear Hiring Team,"), the lines of up to three jobs or projects that match the posting, your latest
education, qualifications and languages. A skill is named only when a quoted line shows it. An English line that starts
with a past tense gets "I" in front; nothing else is reworded. Why you want this job is a highlighted place for your own
words, and the package cannot be approved until no such place is left.

## Countries, towns and regions

Rolekeel assumes no country. Anywhere a country is asked for you may write its name in almost any language
("Germany", "Deutschland", "Allemagne", "德国") or its code; the window lists them as you type. The names come from
Unicode CLDR (`demo_data/countries.txt`, built by `scripts/build_countries.py`; Unicode License v3). A name that
fits two countries, or none, gets a question with suggestions.

A town name several countries share ("Cambridge", "Birmingham", "Santiago", "Valencia") is never guessed. A state,
province or country after it settles it ("Cambridge, MA", "Berlin, Connecticut"), as does the vacancy's recorded
country; otherwise the question names the countries and says which of them is one where your profile lets you work. A
town far larger than its namesakes ("London") may confirm a country but never excludes a posting. Towns come from the
bundled GeoNames list (15,000 people or more), states from a short list for the countries where names are most shared.

Remote scope is read in English, German, French, Spanish, Portuguese, Dutch and Italian, for worldwide, a country list,
a region (EU, EEA, Europe, EMEA, MENA, GCC, ASEAN, APAC, LATAM, North America, Africa and others), where applicants must
live, and the right to work. A region lists the members that are certainly in it and the arguable ones (is Turkey in
"Europe"?); you are excluded only by a plain sentence that leaves you out, and an arguable member is a question. A
wish, a negation or a condition ("ideally", "no need to live in", "si possible") restricts nobody. In `[regions]` and in
a vacancy's `remote_countries` a region is still only what you list yourself.

## Search countries

With `[search] countries` set, a posting whose location clearly names only other countries is not imported; the run
says how many. Your own country and `work_authorisation` always count, and anything unrecognised is kept. Add
`anywhere = true` to a `[[source]]` to take everything from it.

## The app, skills, mail and schedule

| Command | What it does |
|---|---|
| `rolekeel app` | opens the window; `--no-window` only prints the address |
| `rolekeel skills` | skills named by postings you could still consider, with and without yours |
| `rolekeel mail <file or folder>` | suggestions from `.eml` or `.mbox` files; changes nothing |
| `rolekeel mail --imap HOST --user ADDRESS` | the same from the last 30 days of an inbox, read-only; asks for the password |
| `rolekeel schedule show` / `install` / `remove` | the daily task (`--time HH:MM`) |
| `rolekeel daily --save` | writes the result to `reports/` in the workspace |

## Past applications

`rolekeel import-history applications.csv --dry-run` previews; without `--dry-run` it imports; `--undo` takes the latest
import back. Required columns: `company`, `title`, `status` (`seen`, `applied`, `assessment`, `interview`, `offer`,
`rejected`, `withdrawn`). A row with no status but an `applied_on` date is taken as `applied`, and the preview says so;
notes are not read for a status. On the command line such rows also need `--assume-applied`. Optional: `applied_on`, `status_on` (`YYYY-MM-DD` or `03.09.2026`; a slash date that reads two ways is refused), `furthest_stage`, `url`,
`requisition_id`, `location`, `country`, `source`, `category`, `cv_variant`, `note`. Leave unknown values empty. One
invalid row stops the whole import (in the window you can instead leave out the rows the preview lists). Imported records are history, not approvals or new submissions.

## Optional readers

```bash
python -m pip install ".[pdf,phone]"
```

`pdf` (pypdf, BSD) lets the document check read PDFs; `phone` (phonenumbers, Apache-2.0) recognises national phone
formats. Without them a PDF is listed as unchecked and has to be acknowledged.

## Testing in a sandbox

Anyone who tests Rolekeel (a tester, a coding agent, the test suite) starts it with `ROLEKEEL_SANDBOX` set to a folder
made for testing. One line, in PowerShell, for the command line (use the path of `Rolekeel.exe` for the window):

```powershell
$env:ROLEKEEL_SANDBOX="$env:TEMP\rolekeel-sandbox"; rolekeel-cli app
```

and in a POSIX shell: `ROLEKEEL_SANDBOX="${TMPDIR:-/tmp}/rolekeel-sandbox" rolekeel app`. `app` starts with an empty data
folder; for fictional data run `demo -w <sandbox>/workspace` in the same shell first.

- Settings go to `config/` and data to `workspace/` inside that folder when nothing else is said.
- Any other data, settings, backup, export or input file path outside it (also through `~`, a stored setting, an
  environment variable or a folder dialog) is refused with an error. Nothing is used in its place.
- The Windows Task Scheduler is not changed.
- A sandbox that is your whole user folder, a drive, or holds your own Rolekeel data is refused.
- It guards Rolekeel's own paths against mistakes. It is not a security boundary around other programs.

**Folders Rolekeel must never touch**, sandbox or not: put an empty file named `.rolekeel-private` at the top of one
(a private job-search project, for example). `ROLEKEEL_PRIVATE_MARKERS` names further files or folders that mark such a
folder, separated like `PATH`.

## What a model is told

Only when you use `prompt` or `ask`: experience years, skills, qualifications, languages, work authorisation,
sponsorship needs, employment and contract types, the country you live in, whether you would relocate, your `[search]`
section and your `[regions]`, plus the vacancy. **Never** your name, contact details, city, salary wishes,
exclusions, permit conditions, your own rules or `never_claim`.
