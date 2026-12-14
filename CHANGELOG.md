# Changelog

## Documentation after 0.2.0 (the app and installer are unchanged)

- README rewritten for the desktop app, with technical highlights, testing and the author's role.
- Screenshots retaken from 0.2.0 on fictional data; social preview image no longer says release candidate.
- Status is now described as maintenance mode: no scheduled feature releases, occasional improvements when useful.
- Upgrade and limitation notes describe going back when no data was converted. Package classifier set to stable.

## 0.2.0

The stable release, and the final planned one: from here Rolekeel is maintenance only. Changes since 0.2.0rc2:

- Going back to the previous version now works when the upgrade had not converted any data (for example from a release
  candidate). Before, the check said yes and going back then failed.
- Guided setup states what a search sends (Himalayas is also sent the countries you search).
- The "facts that would settle open questions" card answers student status, degree, licences and years of experience
  in place.
- Two more job sources: We Work Remotely (remote work in many professions) and the US Department of Labor's
  seasonal jobs (temporary non-farm work in the United States).
- Guided setup now lists the public job sources that fit your countries and titles and adds the ticked ones when you
  finish. Before, a new user ended setup with no source unless they pasted an employer's address.
- Jobicy is offered for remote work, and two-word titles such as "data analyst" can now be searched there.
- "Find an employer's own job page" can fill in the employers your searches turned up, five at a time.
- More job-board location formats are understood: a country code in front ("IN-Bengaluru"), the country first
  ("India, Hyderabad"), office words ("Mannheim Büro") and street addresses with a postcode. A remote job open to a
  list of countries is read to the end of the list.
- In your recommendations, jobs in your own occupation now come before entry-level jobs in neighbouring ones, and
  courses teaching a job are no longer treated as that job. "Leader" and "Expert" titles count as senior.
- A completed degree answers a request for a school-leaving certificate.

## 0.2.0rc2 (release candidate)

- Sites that forbid automated reading are refused on every way of asking for a page, not only for pasted lists: import by
  address, the careers-page lookup, feeds and redirects. Refused addresses are not contacted at all, `robots.txt` included.
- An address you name that redirects is judged again (permitted, public, `robots.txt`) before the new one is asked.
- One request at a time to a site, and the pause is measured from when the last request really went, so a busy computer
  can no longer send two close together.
- The window and a scheduled search now share that pause and never ask one site at the same time (small lock files in
  the settings folder).
- Addresses written so that they could be read two ways (percent signs, backslashes, look-alike letters or dots) are
  judged by the host they really reach; short forms of local addresses such as `127.1` are refused.
- German requirements written with the level attached ("C1-level German", "Deutsch: C2") or next to a wish about English
  are now recognised as requirements instead of "unclear"; "German engineering", "a German university" and the like are
  no longer read as a language requirement.
- Open applications and talent pools are set aside, and a role that only mentions your field in its text is no longer
  listed among the best matches.
- German that you will be taught (offered courses, "willing to learn German") or that would merely be nice no longer
  blocks a job.

## Repository update after 0.2.0rc1 (no new release)

Documentation, pictures, tests and continuous integration only. The released installer, its checksum, the tag
`v0.2.0-rc1` and the program in `src/` are unchanged.

- README rewritten around the desktop app; command-line material moved to [docs/COMMAND_LINE.md](docs/COMMAND_LINE.md).
- Corrected: the licence header, release availability, network and privacy statements, reading and document languages.
  Where an older entry below says "German or English", later entries supersede it.
- New screenshots of the published build; obsolete draft pages removed (they remain in the history).
- Tests: the sandbox guard judges folder-relative deletions correctly on Linux and macOS; a test folder name that could
  collide on Windows is now unique; three process and timing tests no longer depend on how fast the machine is. Tests run
  for every push to `main`.

## 0.2.0rc1 (release candidate)

Published on 2026-12-13: source and Windows installer under the Rolekeel Community Licence 0.4 (provisional, not reviewed by a lawyer); earlier versions stay MIT. The installer is not code signed.

First release candidate of the standalone Windows app. Feature scope is frozen: from here only blocking defects are fixed. The
list below is everything added since 0.1.0.

Search lanes can be marked `kind = "income"` in `sources.toml` for immediate-income work (student jobs, side jobs). Such a lane's
titles name a kind of job, not your occupation, so a job found only by it is never called "in your field": it gets its own
`track`, is graded by its own fit and distance, and is listed after the career track. Lanes without `kind` behave as before.
A beginner's list is now ordered by career stage after the occupational fit, never before it, and an employer you applied to
before is named in the reasons without being treated as a repeat of the vacancy. Permit conditions and postings in a language
you did not list are review notes, no longer questions to answer.

Manual vacancy import, for sites that do not allow automated reading (LinkedIn, Indeed, StepStone, Xing, Glassdoor, Monster and
similar): you open the posting yourself, copy it and paste it into Vacancies, Add vacancies (or `rolekeel add-pasted FILE`, with
`--dry-run`). Page furniture in English and German is removed, the header is read into company, place, work arrangement, kind
of employment and pay (a field that cannot be read stays empty and is listed as not found), and several postings divided by a
line of `---` are shown in one table to check, edit and tick before anything is added, with a note when you already have the
vacancy or applied to the employer before. Web addresses of such sites can be pasted as a list: they are kept as "open it, copy
it, paste it" reminders, never requested, never judged and never recommended.

Window fixes after an independent test:

- Guided setup has no German default any more (one English language row, neutral placeholders; the Germany job board is offered
  only to someone who searches there). The guide of public pages shows every country asked for, in the order given, one
  "Worldwide" block for what is not tied to a country, one block for a region with its national services as a short list, a
  nurse's own register first, and new entries (Brazil, the Gulf states, Philippines, Singapore, Nigeria, international school
  boards, link only); an entry not confirmed says so.
- Today states what the last search read; a running search shows its source and count, can be stopped, and a reload with typed
  input asks inside the window instead of the browser's own box (which stopped the window).
- In the approval screen every open requirement of the posting is answered Yes / Only related / No; a No to a right-to-work or
  residence requirement needs the sentence "I understand this may exclude me."
- At 125 % scaling or a low window the menu scrolls with the page, so Close Rolekeel is reached without a second scrollbar.

Faster reading of many sources, and source health:

- A search reads up to 4 sources at once (`[budget] workers = 1..8` in sources.toml; 1 reads one after the other as before).
  Only sources on different hosts run together: a host is never asked by two readings at once, every host keeps its pause
  between requests, robots.txt rules, Retry-After and the Arbeitnow limits (15 minutes, 14 pages, 5 s apart), and a host that
  answers 429 is left alone for the rest of that search. Results are judged and printed in the order of your sources.
- Sources are not downloaded needlessly: a source read fine less than `min_hours` ago (default 6; `min_hours_<kind>` for one
  kind, 0 turns it off) is shown as resting, `rolekeel fetch --force` (or "Read resting sources too") reads it now. Where a
  server sends an ETag or Last-Modified, the next reading asks conditionally, and a 304, or a list of the same jobs as last
  time, means nothing to process (the jobs stay marked as listed today). One source failing never stops the others.
- `rolekeel source-health [--json]` and a "Source activity" card on Sources: per source when it last read fine, how many jobs
  it lists and matches, when a new job last appeared, and a word: active, quiet (nothing new for 30 days), unreachable
  (3 failures in a row), not found (404), unproductive (many jobs, no match in the last 5 readings). Pausing is only
  suggested in words; nothing is paused, changed or removed. The record is source_health.json; if it cannot be read it is
  started again with a notice.

Sources, worldwide:

- Find an employer's own job page by name: `rolekeel find-boards NAME ...` (and a section under Sources) tries a few board
  names for the employers you type against Greenhouse, Lever, Ashby and Personio, one request at a time, at least a second
  apart, at most 40 a run, and only when you press the button; nothing is added until you say so (`--add`, the Add button).
  `rolekeel add-boards FILE` adds boards from a plain list. No list of boards is shipped.

- Two more remote job feeds with their own terms and credit lines: Remotive (read at most every 6 hours) and Remote OK.
  The audit of further sources, what was rejected and why, is in docs/SOURCES.md.
- A maintained catalogue of public pages to open yourself (national employment services, public sector, professional
  registers, qualification recognition, specialist boards) for 45 countries, by profession, each with its last-checked
  date: on the Sources screen, in the guided setup, `rolekeel guide` and `rolekeel links`.
- Import a vacancy from pasted text, a saved page or one address (schema.org JobPosting data when present), with
  duplicate detection: under Vacancies, Add a job, or `rolekeel posting`.
- An employer's own website can be looked at once (after your yes, robots.txt respected) to find the hiring system
  behind it; unsupported systems are named and point to the import.

Worldwide places and permission:

- Countries by name in any language or by code, everywhere one is asked; towns, states and provinces give a specific
  question when a town name is shared ("Which Cambridge: United Kingdom, Canada, United States or New Zealand?").
- Remote scope, residence and right to work read in English, German, French, Spanish, Portuguese, Dutch and Italian;
  regions such as GCC, ASEAN, MENA, LATAM and APAC, with arguable members as questions, never blocks.
- Work permission per country with a status (citizen, permanent, visa, sponsorship) and optional limits: hours,
  employer, sector, end date. The guided setup edits it as rows.
- Removed the Germany, Austria and Switzerland special case for bare town names. One test changed with it:
  `TownNames` in `test_window_additions` now tests `inferred_country` (no language or country is a default).

Documents:

- Facts can be proposed from a CV you already have (Word, PDF or text; English or German), to be confirmed one by one
  (`rolekeel facts --import`, or under CV in the window).
- The cover letter is a letter now: German or English form, prose from your lines, a skill named only when a quoted
  line shows it, no list of unbacked skills, gender-neutral salutation, marked places for what only you can say.
- A second wording per fact in German or English (`name_de`, `details_de`, ...); language and country names follow the
  document's language.
- The CV puts the employer under the role and no longer assembles a "Profile" line from your job titles.
- Regional conventions as data (`conventions.py`, 21 regions: paper, dates, spelling, what is customary, section order,
  salutation, length), chosen per application and defaulting to the vacancy's country; professions change the section
  set; letters in English, German, French, Spanish, Portuguese, Italian and Dutch; local money formats (`money.py`).
- A line in another language than the document is replaced by a marked place and blocks approval; Rolekeel never
  translates. CV import reads French, Spanish, Portuguese, Italian and Dutch CVs and skips birth date, marital status
  and ID lines. Plain-text export for application forms. `personal` facts for details you choose to include.
Across occupations:

- Shifts, weekends, on-call and fixed times, professional registration or state recognition, and checks (DBS,
  Führungszeugnis, measles, food hygiene, first aid) are now read as requirements. Registrations are open points to
  confirm. Shifts and routine checks are listed with their sentence and stop only a Strict search, until you answer one
  with "no".
- More professions are recognised from the title (among them transport, food trades, allied health, culture, public
  administration, environmental science).
- The shortlist puts your own field first, then neighbouring ones, then roles far above your years, and only then
  eligible before to-be-checked.
- A posting is read once, however many lists name it; large readings are faster. Remote job boards are only suggested
  for titles that are commonly done remotely; the school vacancies source for any education title in the UK.
Fixes: a registration or licence number (for example "NMW0001234567") is no longer reported as a wrong phone number; the
requirements table no longer shows "[duty]"; the CV import no longer repeats the same "Read from" line for every skill; the
terms of a source (Arbeitnow) are asked when it is added, not only when sources are saved. The notice of the Unicode CLDR
country names (Unicode License v3) is shipped with the other third-party notices.

Licensing (draft, not legally reviewed): work added after commit `8e7b8e3` is not offered under the MIT Licence. An
About screen shows the draft Rolekeel licence (PolyForm Noncommercial 1.0.0 plus additional terms, not approved, not in
force), the earlier MIT text and the third-party notices, and the Windows package ships them. The package no longer picks up Universal C Runtime files from the build machine.

Fixes after testing:

- "Remote" no longer counts as open to everywhere. The posting's own wording (English and German) about remote scope,
  residence and right to work is read; one plainly limited to other countries is left out with the sentence quoted, one
  that says nothing stays a question. A search limited to your countries now leaves out remote postings listed
  elsewhere, from every source, and shows them with the reason. Right-to-work sentences are listed as requirements.
  arbeitnow.fr postings are recorded as French.
- Search budget (`[budget]`: jobs, pages, minutes) replaces the fixed 10 per source. What finds no room waits and
  is taken in later without a download; long lists are continued where the last search stopped.
- Arbeitnow is off until you confirm its terms; saved sources keep working and show them. Recruitee is announced as
  ending and is not requested from 10 February 2027. Closed or expired Himalayas jobs are no longer listed.
- The window no longer shows a package as approved once the approval is void: it checks after every action (a refused
  "I submitted it" included), when it comes to the front, and every few seconds, so a document edited elsewhere is noticed.
- A test sandbox (`ROLEKEEL_SANDBOX`): outside it every data, settings and file path is refused. A folder marked with
  `.rolekeel-private` is refused always.
- An Arbeitnow posting from its UK, Dutch or Swiss site (or one that says "Jobs in ... on Arbeitnow") records that
  country. Already stored ones are judged with it, and the shortlist leaves out those outside the countries you search.
- History import takes a row with a date applied and no status as applied, and the preview says so (command line:
  `--assume-applied`).
- After "I submitted it", documents added or changed since the approval are marked; added ones can be removed. A package
  approved with an earlier build and changed since cannot be told apart per file, and the window says that.
- Every required qualification has its own line, open point and answer.
- Application strength is not "strong" while something required is not known or unmet.
- Dismiss, "I saw it", adding a left-out job and "Check now" no longer answer "busy" while sources are being read; what
  you do meanwhile is kept. Large readings are merged faster.
- A new choice, "Only my job titles" (`only_my_titles` in `[target]`, off by default), imports nothing beyond your titles.
- Arbeitnow is read at most every 15 minutes; a search in between says why it was not read again.
- Arbeitnow and Teaching Vacancies are read much further (Arbeitnow 5 s apart), and a list that was cut off says so,
  with how many were left unread where the source tells. A mistyped careers page is named instead of "404".
- Adding the same job by hand again asks first. Country names such as "Germany" are accepted in the forms.
- History import accepts common column headings and dotted dates, and can leave out bad rows you have seen listed.
  Dates that can be read two ways are never guessed.
- A submitted package stays viewable; "Check now" is offered only where a source can be asked; Sources has a second
  Save button and no longer loses unsaved changes on "Find jobs now"; messages name applications, not internal ids.

- Sources checked against their providers' pages (docs/SOURCES.md). **Changed behaviour:** employer careers pages found in
  listings are links to open, not sources to add; Jobicy is read at most once an hour; requests to one host are a second
  apart; the default daily time is 08:17; vacancy lists name the source that asks for credit
- An open requirement can be answered on the vacancy screen: "yes", "only related" or "no". "no" counts as not met;
  "yes" settles the line but never makes a job ELIGIBLE by itself
- Fixed: typed input survives a redraw of the same screen; e-mail suggestions stay after one is recorded; guided setup
  finishes with job titles and no source; an import filter is kept without sources; damaged files are named and no
  longer stop the whole window
- A document can be removed from a package in the window; it is moved to `removed/` in your data folder, not deleted.
  An e-mail address is checked when you save it, and an outcome cannot be dated before the application
- Screening policies follow one table (docs/CONFIGURATION.md). **Changed behaviour:** a named language level above
  yours now excludes; years in an area are compared with your years in that area; on-site jobs far from your city
  exclude when you will not relocate and the posting asks you to be there
- The window and the daily run of a built program share their stored assessments
- A desktop window (`app`) with light and dark themes, and a one-file build (`scripts/build_app.py`)
- Review and approval in the window; forms for setup, sources, facts and vacancies; background discovery with progress
- A self-contained Windows build with installer and uninstaller (`scripts/build_windows.py`)
- Sources: Recruitee, Workable and Arbeitnow
- Fixed: "5 years, ideally in retail" was read as only a wish; ranges such as "3–5 years in audit" are read
- `cv` (a draft from recorded facts), `skills` (gaps), `mail` (read-only suggestions), `schedule`, `daily --save`
- Postings clearly outside your search countries are not imported (`anywhere = true` on a source turns this off)
- Screening reads more German wording, enrolment, right to work, remote location lines and requirement sections.
  **Changed behaviour:** on-site work abroad is now excluded when you will not relocate and do not search that country
- `daily`, `shortlist`, `verify`, `dismiss`, `sources`: lanes, source health and verification states
- Sources: Lever EU, Ashby, Personio, Jobicy and RSS/Atom. A limit now counts new vacancies, newest first
  (before, vacancies beyond the first ten matches could never be imported)
- `import-history` (preview, backup, undo) and `stats`
- Open questions must be answered at approval. **Changed behaviour:** approving a `REVIEW` vacancy now asks them, and
  an approval made with 0.1.0 for such a vacancy has to be repeated
- Screening reads residency, right to work, citizenship, test scores, degrees; your experience and weekly-hour policy
- DOCX and optional PDF checks; optional fact registry
- Fewer missed duplicates; much faster with a long history
- Optional quoted-requirement checklist from a model
- Guided setup in small steps; vacancy search, filters, order and saved searches
- Screening policies Flexible, Balanced (default) and Strict. **Changed behaviour:** balanced never excludes on years
  of experience alone; `experience_shortfall = "block"` is read as strict
- Relevance to your field, shown and used for ordering only
- Source health, freshness of postings, preferred places with a distance, employer suggestions, Himalayas
- Windows notification after the daily run; tailored CV ordering and coverage; career directions (`careers`)
- Screening reads typed requirements and compares them with new `[background]` facts (student status, degree, field,
  experience by area, licences). **Changed behaviour:** enrolment, degree, field, licence or stated-experience
  requirements you do not meet now exclude, and some approvals have to be repeated
- Competitiveness (strong, fair, weak) shown apart from eligibility, with the evidence for each requirement
- Assessments are kept on disk, so long lists open quickly after a restart
- Targeting of imported jobs by title, country, city, place of work and kind of job; sources JobTech (Sweden) and
  Teaching Vacancies (England)
- German cover letters
- Title matching covers translations, word forms and German compounds; jobs held back by filters are listed and can be
  added
- Damaged records are reported and can be recovered (window, or `rolekeel recover`); the damaged file is moved aside,
  never deleted, and rolling copies are kept. A damaged approvals ledger means nothing is approved
- An application sent earlier can be recorded with its real date and corrected later; contradictory new status entries
  are refused, stored history is never rewritten
- CV drafts show which recorded fact backs each requirement; follow-ups can be stopped or marked done
  (`rolekeel follow-up`); Insights states sample sizes and uncertainty
- Your job titles now come first instead of being the only way in: close matches are also taken and marked, and the
  shortlist ranks postings of your field higher
- NHS Jobs is not read automatically (its terms do not clearly allow it): a website link is given instead. The Sources screen suggests sources and more job titles are matched
- Stored postings are read in the background at start and after changes
- Alternatives such as "or ongoing studies" are read; founders' and company descriptions are not read as requirements;
  a country or town named in the location counts; volunteer, commission-only and unled team-lead roles are questioned
- Jobs of another occupation are recognised better and ordered lower
- The Vacancies screen says which missing profile facts keep jobs open; documents can be removed (moved aside)
- Fixed: typed input lost on redraw, filter discarded without sources, double question when closing during a search
- Measured limits: [docs/LIMITATIONS.md](docs/LIMITATIONS.md)

## Documentation updates published on `main` in December 2026 (no change to the software)

- README: the release candidate 0.2.0rc1 of the Windows app is announced (not yet downloadable); the published command-line version 0.1.0 is described below it. `docs/STATUS.md`, `ROADMAP.md`, `KNOWN_LIMITATIONS.md` and the first screenshot updated to the release candidate.
- Added `docs/STATUS.md`, `docs/ROADMAP.md`, `docs/KNOWN_LIMITATIONS.md` and `docs/FEEDBACK.md`, and a status note in the README that separates the published MIT-licensed versions from later, unpublished work on v0.2.0.
- Added screenshots of the upcoming, unreleased Windows app, on fictional data, in `docs/screenshots/`.
- Added `docs/DOCUMENTATION-LICENCE.md`: the new documentation and screenshots are offered under CC BY-NC 4.0; the software stays under MIT.
- `CONTRIBUTING.md`: issues are welcome; pull requests are not being accepted for now.
- Refreshed `docs/STATUS.md`, `docs/ROADMAP.md` and `docs/KNOWN_LIMITATIONS.md` to match the current local build; added issue forms for bug reports and feature requests under `.github/ISSUE_TEMPLATE/`.


## 0.1.0 (2026-12-07)

First public version: a small core extracted and generalised from a private personal system.

### What it does

- Configurable for different countries: residence, work authorisation, sponsorship, relocation, remote restrictions,
  arrangements, employment and contract types, hours, salary, exclusions, own regions and own rules
- Screens vacancies against those facts: English and German requirement wording, other languages as `REVIEW`,
  experience, qualifications and skills
- Detects duplicates against everything recorded in its tracker
- Checks text documents for contact details, unfinished placeholders and terms you must not claim
- Records a human approval bound to the exact package; one approval records one submission
- Keeps a local JSON tracker with locked, atomic writes
- Optionally takes advice from a model through a copy-and-paste prompt, Ollama or an OpenAI-compatible endpoint
- Optionally imports vacancies from public Greenhouse and Lever boards or your own JSON list
- Runs a demo on fictional data with no account, AI service or network

### Know before you use it

- It never submits an application or sends a message.
- It knows no country's law. `ELIGIBLE` is not a legal statement.
- Data is stored locally by default. A remote AI model you enable, or a web assistant you paste into, receives
  selected profile facts and the vacancy.
- Tested on Windows 11 with Python 3.11 and 3.14. On Linux and macOS only the automated checks have run (CI).
- ChatGPT, Gemini, hosted APIs, Codex, Gemini CLI and Claude Code support is experimental.
- See "Known limitations" in the README.
