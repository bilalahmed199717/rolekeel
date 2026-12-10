# Job sources: what each provider's pages said

Read on 2026-12-10 from the providers' own pages (a few requests each, no account or key). This is a record of what was
read and what Rolekeel does, not legal advice and not a statement that any use complies with any terms. Pages change.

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
| Arbeitnow | B, commercial restriction | `www.arbeitnow.com/api/job-board-api`, up to 13 `next` pages (50 to 300 entries a page), 5 s apart | [API post](https://www.arbeitnow.com/blog/job-board-api): free, no key; commercial use needs an agreed monthly fee. [Terms](https://www.arbeitnow.com/terms) section 11: link back; permission can be revoked. Their website licence is personal and non-commercial | kept; condition shown where it is offered; **owner decision open** |
| Jobicy | B | `jobicy.com/api/jobs?count=50&tag=<words>`, `jobicy.com/api/jobs/status?ids=<id>` | [API and fair use](https://jobicy.com/jobs-rss-feed), [README](https://github.com/Jobicy/remote-jobs-api), [terms 4.7](https://jobicy.com/terms-and-conditions): commercial and personal use; credit and link; 30 requests a second; synchronise at most hourly, not at minute 00; mark closed jobs | named and linked; one read per source per hour; default daily time 08:17 |
| Himalayas | B | `himalayas.app/jobs/api/search?q=<words>&sort=recent[&country=XX]` | [API docs](https://himalayas.app/docs/remote-jobs-api), [terms 113](https://himalayas.app/terms): commercial and personal use; apply through their link; visible source credit; do not pass jobs to other boards; remove expired jobs; keyless callers share one allowance | their link is the posting's address; named and linked in the window; expired jobs are marked closed and leave the shortlist, but stay in the Vacancies list |
| JobTech (Platsbanken) | A | `jobsearch.api.jobtechdev.se/search?q=<words>&limit=100&sort=pubdate-desc`, `/ad/<id>` | [Data page](https://data.arbetsformedlingen.se/dataservice/jobsearch/): CC0, public, no key | kept |
| Teaching Vacancies | A | `teaching-vacancies.service.gov.uk/api/v1/jobs.json`, up to 59 `next` pages (100 entries a page) | [API terms](https://teaching-vacancies.service.gov.uk/pages/terms-and-conditions): [Open Government Licence v3.0](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/); reusers must not charge respondents a fee | credit names the licence |
| NHS Jobs | retired | nothing | not clearly allowed | website link only |

`file` reads a list on your computer and requests nothing.

## Requests per run

| Source | Requests for each `[[source]]` |
|---|---|
| Greenhouse, Lever, Ashby, Workable | 1 |
| Personio, Recruitee, RSS | 2 (robots.txt and the list) |
| JobTech | 1 (at most 100 jobs) |
| Jobicy | 1, at most once an hour (at most 50 jobs) |
| Himalayas | 1, or one per country when you search 2 or 3 countries (20 jobs each, first page only) |
| Arbeitnow | up to 14 pages, newest first (the whole list was 27 pages, about 4,600 jobs, on 2026-12-10, so older jobs are not read and the window says so), 5 s apart; 5 when Germany is not among the countries you search |
| Teaching Vacancies | up to 60 pages (about 6,000 jobs); 5 when the United Kingdom is not among the countries you search |

Neither provider's page (Arbeitnow's API post, Teaching Vacancies' API terms, read 2026-12-10) states a rate limit;
Arbeitnow's answer asks not to abuse its API, and on 2026-12-10 it answered 429 at the 15th request made one second
apart, so Rolekeel waits 5 s between requests to it, and reads its whole list at most every 15 minutes (our own
caution, not a figure from Arbeitnow). Pages are read newest first, one second apart elsewhere. When a list is
longer than what was read, the window says so and, where the source gives a total, by how much (Jobicy and Arbeitnow give none).

Job titles multiply requests only where each title is its own source (JobTech, Himalayas, Jobicy). The suggestions offer
at most 3 titles each for JobTech and Himalayas: 3 plus up to 9 requests, and up to 14 for Arbeitnow. Rolekeel waits one
second between requests to one host within one program; two programs running at once do not coordinate this.

**Check now and the daily check** ask about one vacancy at a time: 1 request for Greenhouse and Lever (the board is read
as well after a "not found"), Jobicy and JobTech; for the others the source's listing is read again (for Arbeitnow and
Teaching Vacancies until the vacancy is found, at most 12 and 20 requests). Jobicy's status lookup is not held to once an hour here.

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
- Other network use, only when you set it up: reading your own mailbox over IMAP, and the AI endpoint you choose. Place
  data is a file shipped with Rolekeel (GeoNames, CC BY 4.0); nothing is looked up online.
