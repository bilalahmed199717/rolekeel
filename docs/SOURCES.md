# Job sources: what each provider's pages said

Read on 2026-12-10 and again on 2026-12-11 from the providers' own pages (a few requests each, no account or key). This
is a record of what was read and what Rolekeel does, not legal advice and not a statement that any use complies with any
terms. Pages change. Rolekeel's own licence (including a non-commercial one) covers Rolekeel only: it grants nothing over
the data of any source, which stays under its provider's terms.

**Tiers.** A: the exact endpoint is documented for third-party reading and no term against it was found (open licence or
developer API). B: documented for third parties with conditions. C: public and reachable, but documented for the
employer's own careers site, or not clearly for third-party programs. D: prohibited, key needed, robots.txt refuses, or
undocumented. C sources are read only when you add one; Rolekeel never offers them as a source.

| Source | Tier | Requested | What the pages say (summary) | Rolekeel |
|---|---|---|---|---|
| Greenhouse | C | `boards-api.greenhouse.io/v1/boards/<name>/jobs?content=true`, `.../jobs/<id>` | [Job Board API](https://developers.greenhouse.io/job-board.html): your company's published jobs, to build careers pages; reading needs no authentication; may be rate limited | kept, not suggested |
| Lever (and EU) | C | `api.lever.co/v0/postings/<name>?mode=json`, `.../<id>`, `api.eu.lever.co` alike | [Postings API](https://github.com/lever/postings-api): for a company's own job site; notes that published postings are public and third parties may scrape them. robots.txt: 1 s between requests | kept, not suggested |
| Ashby | C | `api.ashbyhq.com/posting-api/job-board/<name>?includeCompensation=true` | [Job Postings API](https://developers.ashbyhq.com/docs/public-job-posting-api): your organization's postings, for a careers page you host | kept, not suggested |
| Personio | C | `<name>.jobs.personio.de/xml?language=en`, its robots.txt | [Retrieving open positions](https://developer.personio.de/docs/retrieving-open-job-positions): XML feed of an account, in the integration documentation. The `language` parameter is not on that page | kept, not suggested |
| Recruitee | C, D from 2027-02-10 | `<name>.recruitee.com/api/offers/`, its robots.txt | [Authentication](https://docs.recruitee.com/reference/authentication-1): Careers Site API; the employer's token is required from 10 February 2027 | kept for now, not suggested |
| Workable | C | `www.workable.com/api/accounts/<name>?details=true` | [Public endpoint](https://workable.readme.io/reference/jobs-1): the public jobs of an account, `details` documented; the page names no audience. Rate limits are stated for token calls | kept, not suggested |
| Teamtailor feed | C | `<site>/jobs.rss`, its robots.txt | [RSS how-to](https://support.teamtailor.com/en/articles/11171756-rss-feed-how-to-guide): feed of your careers site, to send data to other systems; the data is public; first 100 jobs | kept, not suggested |
| Any other RSS or Atom feed | your choice | the address you give, its robots.txt | the site's own terms; Rolekeel cannot know them | read only when you add it and robots.txt allows |
| Arbeitnow | B, commercial restriction | `www.arbeitnow.com/api/job-board-api`, up to 14 pages a search (50 to 300 entries a page), 5 s apart | [API post](https://www.arbeitnow.com/blog/job-board-api): free, no key; commercial use needs an agreed monthly fee. [Terms](https://www.arbeitnow.com/terms) section 11: link back; permission can be revoked. Their website licence is personal and non-commercial | off until you confirm its terms; shown where it is configured |
| Jobicy | B | `jobicy.com/api/jobs?count=100&tag=<words>[&cursor=]`, `jobicy.com/api/jobs/status?ids=<id>` | [API and fair use](https://jobicy.com/jobs-rss-feed), [README](https://github.com/Jobicy/remote-jobs-api), [terms 4.7](https://jobicy.com/terms-and-conditions): commercial and personal use; credit and link; 30 requests a second; synchronise at most hourly, not at minute 00; mark closed jobs | named and linked; one read per source per hour; default daily time 08:17 |
| Himalayas | B | `himalayas.app/jobs/api/search?q=<words>&sort=recent[&country=XX]` | [API docs](https://himalayas.app/docs/remote-jobs-api), [terms 113](https://himalayas.app/terms): commercial and personal use; apply through their link; visible source credit; do not pass jobs to other boards; remove expired jobs; keyless callers share one allowance | their link is the posting's address; named and linked in the window; closed and expired jobs are no longer listed |
| JobTech (Platsbanken) | A | `jobsearch.api.jobtechdev.se/search?q=<words>&limit=100&sort=pubdate-desc[&offset=]`, `/ad/<id>` | [Data page](https://data.arbetsformedlingen.se/dataservice/jobsearch/): CC0, public, no key | kept |
| Teaching Vacancies | A | `teaching-vacancies.service.gov.uk/api/v1/jobs.json`, `next` pages up to the page budget (100 entries a page) | [API terms](https://teaching-vacancies.service.gov.uk/pages/terms-and-conditions): [Open Government Licence v3.0](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/); reusers must not charge respondents a fee | credit names the licence |
| Remotive | B | `remotive.com/api/remote-jobs` (no `search` parameter: its robots.txt disallows `/*search=`) | [API notice](https://github.com/remotive-com/remote-jobs-api), also sent in every answer: free, no key; link back to the listing and name Remotive; do not pass its jobs to other job sites; no sign-up harvesting; jobs are delayed 24 hours; "max 4 times a day", more than 2 requests a minute are blocked | one read per source per 6 hours; credit and link shown; filtered here by your titles |
| Remote OK | B | `remoteok.com/api`, its robots.txt (allows `/`) | `legal` entry of the API answer: link back (follow) and name Remote OK as the source or API access may be suspended; no use of its logo. No rate figure stated | one read per source per hour (our caution); credit and link shown; the logo is not used |
| NHS Jobs | retired | nothing | not clearly allowed | website link only |
| US seasonal jobs (Department of Labor) | A | `api.seasonaljobs.dol.gov/datahub-search/sjCaseData/zip/h2b/<date>`, one zip a day (about 3 MB) | [Data feeds page](https://seasonaljobs.dol.gov/feeds) (read 2026-12-13): the data is published so that job search sites can index newly posted jobs; no key | offered for US hospitality, landscaping and similar titles; non-farm (H-2B) work only, searches read it at most twice a day, and checking one job reads it again; contacts, e-mail, telephone and tax numbers are not kept; credit and link |
| We Work Remotely | B | `weworkremotely.com/remote-jobs.rss` | [RSS page](https://weworkremotely.com/remote-job-rss-feed) (read 2026-12-13): anyone may use the feed, with the links attributed; robots.txt allows | offered for remote work; newest 100, at most hourly; credit and link |

`file` reads a list on your computer and requests nothing.

## How sources are read (speed and politeness)

- **At most one request in flight to a host.** A search reads up to `[budget] workers` sources at once (default 4, 1 to 8),
  only ones on different hosts. Each host keeps its own pause between requests (1 s, 5 s for Arbeitnow), its robots.txt
  check, Retry-After, and the quarter-hour between Arbeitnow readings. A 429 stops the rest of that search for that host.
- **Not again too soon.** A source read without error is not downloaded again for `[budget] min_hours` (default 6;
  `min_hours_<kind> = n` overrides it for one kind; 0 turns it off). `rolekeel fetch --force` or `--all` reads it anyway.
- **Conditional requests.** For a source whose whole list is one request, Rolekeel remembers the ETag or Last-Modified the
  server sent and asks with If-None-Match or If-Modified-Since; a 304 costs the server almost nothing. Paged lists (Arbeitnow,
  Teaching Vacancies, Jobicy, JobTech) and searches (Himalayas) are always read normally.
- **Source health.** `rolekeel source-health` shows, per source, active / quiet / unreachable / not found / unproductive,
  from `source_health.json` in the workspace. It only advises; it never pauses or removes a source.

## Audit of further sources (2026-12-11)

Question: which sources can be read without an account or paid plan and may be read by a free, distributed desktop
app. Pages were read once each, no key was requested, nothing was registered. "Live" means one real request to the
endpoint that day; "documented" means only the provider's pages were read.

| Source | Result | What was read |
|---|---|---|
| Remotive | added, tier B | live (one request; shape and legal notice) and its GitHub README |
| Remote OK | added, tier B | live (one request; `legal` entry and robots.txt) |
| SmartRecruiters Posting API | **manual link only** | the API pages name an API key or OAuth and say nothing on third-party programs. One live request to a public company list answered without a key, but a list has no description (one request per posting would be needed) and no term allows it. Its careers addresses are recognised and answered with "use Import a posting" |
| The Muse API | not added | its documentation answered 403 to the fetch; terms unread |
| We Work Remotely feeds, Working Nomads API | not added | their pages answered 403 to the fetch; terms unread |
| NAV Arbeidsplassen feed (Norway) | not added | the address tried answered 404; unconfirmed whether it needs a token |
| Job Bank Canada open data | not added | the address tried answered 404; Job Bank stays a manual link |
| Swedish open-data page (Arbetsformedlingen) | not read | 404; JobTech's own data page (above) stays the reference |
| Bundesagentur Jobsuche, France Travail, USAJOBS, Adzuna, Jooble, EURES API and similar | rejected | each needs a key or registration, which this project does not use; pages not read. The public job pages of those services are in the link catalogue for you to open |
| Employer pages with schema.org JobPosting data | supported one posting at a time | you paste text or a saved page, or name one address that robots.txt allows; Rolekeel does not crawl them |
| Any hiring system not listed above (Workday, iCIMS, Taleo, BambooHR and others) | manual | recognised by address and answered with "use Import a posting" |

Where no permitted automatic source exists (most health, teaching, trade, hospitality and public sector work), the
**link catalogue** (`src/rolekeel/data/links.json`, 171 public pages in 54 countries plus worldwide pages: national
employment services, public sector sites, professional registers, qualification recognition bodies, specialist boards,
and 38 pages for students, graduates, people changing career and people starting out) is shown on the Sources screen, in the guided setup and by
`rolekeel guide` and `rolekeel links`. Each address was requested once with `scripts/check_links.py` (on 2026-12-11, and
on 2026-12-12 for the 62 new ones); the file records the date and what answered: 137 answered, 17 refuse automatic
requests (403 or similar), 3 answer with an error or a redirect a plain request could not follow, 14 did not answer from
the checking computer. Those 34 stay listed, marked as not confirmed. "Answered" means only that a page answered a plain
request, not that it suits you or says anything about its terms: the entries were chosen from general knowledge of these
institutions and their purpose text is ours.

**Pages for people starting out (added 2026-12-12).** Entries with a `stage` list (`student`, `early-career`,
`career-change`, `newcomer`) are shown, first after the pages of the person's own profession, only to someone whose
profile says they are starting out (under two years of experience, or a current student); nobody else sees them. All are
link only: no automatic reader was added, and none of these sites' terms were read. Of 35 addresses tried on
2026-12-12, 14 answered or refused a plain request and were added (student and graduate boards for the UK, Germany,
the Netherlands, Sweden, France, Nigeria and Kenya; Erasmus Intern; Irish careers information; UNHCR's pages on refugee
livelihoods; Canada's refugee pages); 18 did not answer from the checking computer, 2 moved and 1 was gone, and those 21 were left out
rather than listed unchecked (US, Australian, Indian, Brazilian, South African, Italian and several UK pages among them). A second round on 2026-12-12 tried 48 more addresses for the regions with the biggest gaps (US, Australia, Canada, UK, India, 
Philippines, Kenya, Nigeria, Brazil, Mexico, South Africa, UAE and worldwide): 38 answered or refused a plain request and were added, 
link only (student and graduate boards, apprenticeship and vocational-training bodies, teachers' and nurses' registers and school job 
boards where public, public service student schemes, pages for changing career); 10 were left out (2 gone, 5 did not answer, 3 moved to 
another host). No terms were read and nothing is requested while the program runs. A page tagged `career-change` is shown to someone 
whose searched titles are in a field neither their work nor their qualifications are in or next to. Gaps that remain: the addresses 
tried for Kenya's teachers' service and for UAE labour pages did not answer, and no source of these is read automatically.

**What is verified live and what is documented only.** Live on 2026-12-11: Remotive and Remote OK answer in the shape
the readers expect; the 66 catalogue addresses. Tests use fictional data shaped like those answers. Documented only
(not requested again by us): every other row of this file as stated in its own read date.

## What each page permits (read 2026-12-11)

"Not said" means the pages read say nothing about it, which is not permission.

| Source | Personal use | Commercial use | Redistribution | Access, key | Attribution | Rate limit | Keeping data | Announced |
|---|---|---|---|---|---|---|---|---|
| Greenhouse | not said (for your own careers pages) | not said | not said | no key to read | none stated | "may be rate limited" | not said | one form field to be deprecated |
| Lever | not said (for a company's own job site) | not said | not said; says third parties may scrape | no key | none stated | stated for applications only | not said | none found |
| Ashby | not said (your organisation's careers page) | not said | not said | no key shown | none stated | not said | not said | none found |
| Personio | not said (your jobsite) | not said | not said | no key shown | none stated | not said | not said | none found |
| Recruitee | not said | not said | not said | token required from 2027-02-10, made by a user of the employer's account | none stated | not said | not said | the token |
| Workable | not said | not said | not said | no key stated | none stated | not stated for this call | not said | none found |
| Teamtailor feed | not said | not said | to send data to other channels | public | none stated | not said; 100 jobs a page | not said | none found |
| Arbeitnow | API: no restriction found; website licence: personal, non-commercial | agree a monthly fee | website materials: no mirroring or transfer | no key; permission revocable | link back | not said | website materials: destroy on termination | none found |
| Jobicy | yes | yes | yes, with credit | no key for the public feed | credit and link, apply links kept | 30 a second; a new pass at most hourly, not at minute 00 | allowed; mark closed jobs, leave them out of active lists | none found |
| Himalayas | yes | yes | only on sites and apps you operate; never to other boards | no key needed (shared allowance) | visible credit and link, their apply link | keyed: 60 a minute; keyless: shared | cache; remove expired jobs; re-read daily | `offset` to be removed |
| JobTech | CC0 | CC0 | CC0 | no key | none required | not said | not said | none found on the data page |
| Teaching Vacancies | OGL v3.0 | OGL; no fee to respondents | OGL | no key | OGL statement | not said | not said for reusers | none found |
| NHS Jobs | not said for job seekers | employer terms mention platforms taking a feed (seen in a search summary only) | not said | feed and specifications published for employers and job boards; terms pages answered 403 and were not read | not said | not said | not said | feed "subject to change" |
| We Work Remotely | yes | not said | not said | public feed | attribute the links | not said | not said | none found |

**NHS Jobs stays a link.** Read on 2026-12-13: NHSBSA's [API specification V1.07](https://www.nhsbsa.nhs.uk/sites/default/files/2026-05/NHS%20Jobs%20Self-Serve%20Job%20Adverts%20API%20V1.07_0.docx)
describes an XML search address that website developers may use, but it is written mainly for showing adverts on other
websites, chiefly an employer's own, while the [candidate terms](https://www.jobs.nhs.uk/candidate/acceptable-use) allow
personal, non-commercial use only and no other republishing. Nothing read says plainly that a program distributed to job
seekers may use it, so Rolekeel does not until that is clear.

**Reported by a search on 2026-12-13, not checked again, not added.** All-profession open data from the Czech Republic,
Taiwan and Hong Kong (government posts); New York City and Edmonton city jobs; Lithuania, Latvia and France open data;
ReliefWeb's RSS; INSPIRE-HEP. These are the places to look next.

**What the code enforces:** credit lines and the provider's posting links; Arbeitnow off until you confirm its terms
(a source you saved earlier keeps working and shows them); Jobicy at most hourly; closed or expired Himalayas jobs are no
longer listed in the window's Vacancies list or `rolekeel list` unless you worked on them (the file stays on your computer); waiting postings are dropped when they pass
their closing date or after 30 days; a Retry-After answer is honoured; Recruitee is not requested from 2027-02-10.
**Left to you:** commercial use, and what you do with the data.

## Search budget

One search takes by default 100 new jobs, 20 pages of a long list and 10 minutes; change it on the Sources screen or in
`sources.toml`:

```toml
[budget]
jobs = 100     # 1 to 1000
pages = 20     # 2 to 60; each provider's ceiling below still applies
minutes = 10   # 1 to 60
```

Jobs that match but find no room wait in `waiting.json` and are taken in by a later search without another download.
A long list that was not read to its end is continued by the next search: it reads the newest pages until it meets what
the last one saw, then jumps to where that one stopped. Time is checked between pages and sources, so a search can end a
little late.

## Requests per run

| Source | Requests for each `[[source]]` |
|---|---|
| Greenhouse, Lever, Ashby, Workable | 1 |
| Personio, Recruitee, RSS | 2 (robots.txt and the list) |
| JobTech | up to 5 pages of 100 (the API's offset ends at 2000) |
| Jobicy | up to 5 pages of 100, at most once an hour |
| We Work Remotely | 1 (the newest 100), at most once an hour |
| US seasonal jobs | 1 file (up to 4 requests when the newest day is not out yet), at most every 12 hours |
| Himalayas | 1, or one per country when you search 2 or 3 countries (20 jobs each, first page only) |
| Arbeitnow | up to 14 pages a search, newest first, 5 s apart (about 27 pages in all on 2026-12-10); 5 when Germany is not among the countries you search; a later search goes on |
| Teaching Vacancies | up to the page budget (20; 57 pages on 2026-12-11); 5 when the United Kingdom is not among the countries you search; a later search goes on |

Neither provider's page (Arbeitnow's API post, Teaching Vacancies' API terms, read 2026-12-10) states a rate limit;
Arbeitnow's answer asks not to abuse its API, and on 2026-12-10 it answered 429 at the 15th request made one second
apart, so Rolekeel waits 5 s between requests to it, and reads its list at most every 15 minutes (our own
caution, not a figure from Arbeitnow). Pages are read newest first, one second apart elsewhere. When a list is
longer than what was read, the window says so and, where the source gives a total, by how much (Jobicy and Arbeitnow give none).

Job titles multiply requests only where each title is its own source (JobTech, Himalayas, Jobicy). The suggestions offer
at most 3 titles each for JobTech and Himalayas: up to 15 requests for JobTech (5 pages for each title), up to 9 for Himalayas, and up to 14 for Arbeitnow. Rolekeel waits one
second between requests to one host within one program; two programs running at once do not coordinate this.

**Check now and the daily check** ask about one vacancy at a time: 1 request for Greenhouse and Lever (the board is read
as well after a "not found"), Jobicy and JobTech; for the others the source's listing is read again (for Arbeitnow and
Teaching Vacancies until the vacancy is found, at most 12 and 20 requests). Jobicy's status lookup is not held to once an hour here.

## Finding an employer's own job page by name (user-initiated)

The window can fill the box with employers seen in your own search results, five at a time; nothing is asked until you
press Find.

`rolekeel find-boards NAME [NAME ...]` and the Sources screen's "Find an employer's own job page" look for the public
job list of the employers whose names **you** type (or, with `--from-history`, the employers of your own applications
that have no source yet). For each name, at most 3 board names are made (the name without its legal form, joined or
hyphenated, and its first word if that is distinctive) and tried against the list of Greenhouse, Lever (and its EU host),
Ashby and Personio, the same request a source of that kind makes (`docs/SOURCES.md`, "Requests per run": 1 request each,
2 for Personio with its robots.txt). Nothing runs by itself, in the background or at start-up.

- **Pace and count.** One request at a time, never in parallel, at least one second apart. One run makes at most 40
  requests (`--budget N`, up to 200). When the budget ends the run, the window and the command say so and which employers
  were not reached. A provider that answers 429 or 403 is not asked again in that run, and this is said. For Personio the
  robots.txt of the employer's own host is read first and followed, as for a source.
- **What is reported.** Per employer: the provider, the board name, the number of open jobs, how many match your lanes or
  titles (when you have any) and up to 3 titles; a board with no open jobs is "found, no open jobs". "Nothing found" says
  nothing about the employer: its jobs may be under another name or on another system. A board with the same name can
  belong to a different employer, so the company the board names is shown.
- **Nothing is added by itself.** Without `--add` the command prints the exact `[[source]]` blocks. `--add` appends them to
  `sources.toml` (existing text and comments are kept, a copy is saved as `sources.toml.bak`, nothing already there is added
  twice); boards with no open jobs are not added. In the window, Add puts the board among "Your sources" and it is kept
  with "Save sources". `rolekeel add-boards FILE` adds boards from a plain list (`greenhouse acme-corp`, `lever:name`,
  `kind,board` CSV, careers-page addresses, or a simple YAML list with `ats:` and `board:` keys), only the five kinds
  above, and reports what was added, skipped and invalid.
- **What the providers' pages say.** As recorded above ("What each page permits", read 2026-12-11), the pages of
  Greenhouse, Lever, Ashby and Personio document the list for the employer's own careers page and say nothing that permits
  or forbids other programs reading it (Lever notes that published postings are public). That is not permission. Rolekeel
  does this only when you press the button, makes as few requests as it can and offers no provider's list as a source.
- **No list of boards is shipped or suggested.** Rolekeel does not carry a list of employers or board names, and no
  name is ever tried that you did not send yourself (typed, or filled in from your own results) or that is not in your
  own application history.

## Announced changes

- Recruitee: token required from 10 February 2027.
- Himalayas: the `offset` parameter will be removed; Rolekeel does not use it.
- Jobicy: an older `/api/v2` address remains; Rolekeel uses `/api/jobs`.
- JobTech: an old taxonomy address will be removed; Rolekeel does not use it. Its getting-started page still mentions a
  key; the data page says none, and a request without one was answered.
- None found for the job endpoints of Ashby, Personio, Lever, Teaching Vacancies or Arbeitnow. Greenhouse's changelog
  needs a sign-in; no changelog page was found for Workable or Recruitee.

## Other notes

- Terms pages of Greenhouse, Lever, Ashby, Personio, Recruitee, Workable and Teamtailor are mostly customer agreements,
  or were not found; no clause on outside programs reading job lists was found. That is not the same as permission.
- Ashby's API host answers 401 for robots.txt, which counts as no robots file (RFC 9309).
- Careers pages found inside listings are shown as links to open yourself.
- Other network use, only when you ask: finding an employer's job page or board, reading a posting address you give,
  reading your own mailbox over IMAP, and the AI endpoint you choose. Place
  data is a file shipped with Rolekeel (GeoNames, CC BY 4.0); nothing is looked up online.

## Lanes: career and immediate income

A `[[lane]]` collects titles to search for. Mark a lane `kind = "income"` when its titles name a kind of job rather than an
occupation (for example student jobs or temporary work): jobs found only by that lane are shown on their own track after your
career roles and are never described as being in your field. Without `kind`, a lane is a career lane.

```toml
[[lane]]
name = "student-income"
kind = "income"
titles = ["student job", "temporary"]
```
