# Limitations: what changed, how it is tested, what remains

The starting point is the "Known limitations" list of version 0.1.0. This page tracks each one on the development
branch for 0.2.0. Status: **resolved**, **partly**, **open**.

## The Windows app

- A reply or outcome dated before the application is refused; correct the application date first.
- Recovery needs an earlier good copy to bring anything back. Data written only by an older build has none until the
  new one saves it once. Copies in `last-good/` keep removed data for some days, and `damaged/` is never emptied.
- The Recruitee source needs a token from February 2027 and Rolekeel has none. NHS Jobs is not read
  automatically.
- Reason texts change with the rules, so an approval made before may have to be repeated.

- The installer and program are not code signed, so Windows SmartScreen warns before first use.
- The window needs the Microsoft Edge WebView2 runtime (part of Windows 11); without it Rolekeel opens in a browser.
- Closing the window does not warn about a form you have typed into and not saved.
- Reading 400 new vacancies takes several seconds. The window does it in the background at start, after a change and
  at the end of a search; a list opened before that has finished takes about as long as it would without it (7 seconds
  for 400). Saving a profile fact that screening reads starts the reading again.
- Moving the data folder waits for the window's own changes, but not for a daily run or a command started elsewhere.
- Links (symlinks) inside the data folder are not moved or backed up.
- Tested on one Windows 11 computer. Not tested: Windows 10, an account without WebView2, high contrast, screen readers.
- No installer for macOS or Linux.
- Distance filtering uses an offline town list; an unknown place never excludes a job.
- Notifications are sent only by the installed Windows app, after the daily run.
- CV and cover letter drafts use English, German, French, Spanish, Portuguese, Italian or Dutch framing; your own facts are not translated. Record the other
  wording (`name_de`, `details_de`, ...) or fill the marked places.
- The cover letter is assembled from fixed sentence frames and your lines. It reads plainly, does not argue why you
  suit the job, and German lines that are not full sentences appear as a short list. Edit it before you send it.
- CV import reads common one-column and table layouts. Columns, text boxes, headers and pictures of text are not read
  reliably, and it takes over no free-text skill claims from job descriptions.
  It can confuse a job title with the employer, above all when neither has a typical ending; check each proposal.

## How screening was measured

**The newest check (2026-12-10, third round, one policy table).** 220 new postings, five fictional people, three of them
in occupations not used before (accounting, nursing, HR). Two AI labellers agreed on 194: 50 suitable, 26 borderline,
118 unsuitable. Run once, after the code was committed.

| Balanced | Previous build | Now |
|---|---|---|
| Suitable jobs shown `ELIGIBLE` | 31 of 50 | 32 of 50 |
| Share of `ELIGIBLE` jobs that are suitable | 31 of 50 | 32 of 51 |
| Suitable jobs wrongly excluded | 3 | 3 |
| Unsuitable jobs shown `ELIGIBLE` | 11 of 118 | 11 of 118 |
| Unsuitable jobs excluded | 40 | 36 |
| Jobs of another occupation recognised | 30 of 60 | 37 of 60 |
| Shortlist order, nDCG (first ten) | 0.785 (0.666) | 0.786 (0.679) |

Flexible, which now asks instead of passing related experience or a missing skill: suitable shown `ELIGIBLE` fell from
38 to 32, unsuitable shown `ELIGIBLE` from 14 to 11. Strict: 31 to 32 suitable, 53 to 50 unsuitable excluded.

Read it as: screening decisions did not improve on unseen postings, although they did on development data. Fewer jobs
are excluded than before (they are left as `REVIEW`). The engine reads under half of the mandatory requirements the
labellers listed (435 of 1021 for one, 402 of 982 for the other), and hours, residence, certificates and free-form
requirements almost not at all. The five people are invented, and the occupation word lists were extended after
reading their profiles, so occupation figures for them are not blind. A hyphen bug found
afterwards ("SQL-Kenntnisse" was not read as SQL) is fixed; on the same postings no verdict count changed. With three typed search titles, the title filter still drops 20 of the 50 suitable
jobs. The higher shares than in earlier rounds come from different people and postings and are not a trend.

**The check before it (2026-12-10, second round).** 130 postings from employers not used before, 66 in German and 64 in
English, five fictional people with fuller `[background]` facts, chosen so that more of them are attainable. Two AI
labellers worked separately without the code, judging each posting `suitable`, `borderline` or `unsuitable`; they
agreed on 116, used below. Development used a separate set split by employer. Run once, after the code was committed.

| 20 suitable, 14 borderline, 82 unsuitable (Balanced) | Previous build | Now |
|---|---|---|
| Suitable jobs shown `ELIGIBLE` (recall) | 2 | 6 |
| Share of `ELIGIBLE` jobs that are suitable (precision) | 2 of 9 | 6 of 13 |
| Suitable jobs wrongly excluded | 0 | 0 |
| Suitable jobs left in `REVIEW` | 18 | 14 |
| Unsuitable jobs excluded | 23 | 31 |
| Unsuitable jobs shown `ELIGIBLE` | 6 | 6 |
| Share of excluded jobs that are unsuitable | 23 of 25 | 31 of 35 |
| Jobs of another occupation recognised | 6 of 32 | 11 of 32 |
| Related jobs wrongly marked another field | 7 of 57 | 0 of 57 |
| Shortlist order, nDCG (first ten) | 0.610 (0.512) | 0.691 (0.620) |

Flexible: suitable shown `ELIGIBLE` 2 before, 9 now, but unsuitable shown `ELIGIBLE` 6 before, 11 now. Strict: suitable
shown `ELIGIBLE` 2 before, 6 now; unsuitable excluded 34 before, 41 now.

The labellers also listed each posting's requirements, a stricter measure. By those lists, of the 13 `ELIGIBLE` jobs
2 should be, 6 have an open mandatory requirement and 5 an unmet one (before: 1, 3 and 5 of 9). Borderline jobs excluded
rose from 2 to 4 of 14.

Read it as: better, and still a first sort. Most suitable jobs still say `REVIEW`, 45 of 82 unsuitable jobs are not
excluded, and two in three jobs of another occupation are not recognised. The labellers are AI, the people fictional.
On the development set the same changes looked far larger (suitable `ELIGIBLE` 5 to 13 of 17): treat development
figures as optimistic.

**The check before it (2026-12-10, screening from typed requirements and candidate facts).** 110 postings from employers
not used before, 58 in German and 52 in English, five fictional people whose profiles state the new `[background]`
facts. Two AI labellers worked separately without seeing the code and agreed on the eligibility answer for 99 of 110
(101 for Strict); the figures are for those they agreed on. The code was committed after the run without rule changes.

| Balanced and Flexible (same result): 56 should be excluded, 38 need your look, 5 are suitable | Previous build | Now |
|---|---|---|
| Unsuitable jobs excluded | 0 | 17 |
| Unsuitable jobs shown `ELIGIBLE` | 12 (Flexible 15) | 1 |
| "Needs your look" jobs wrongly excluded | 0 | 2 |
| "Needs your look" jobs shown `ELIGIBLE` | 20 | 7 |
| Suitable jobs wrongly excluded | 0 | 0 |
| Suitable jobs shown `ELIGIBLE` | 2 | 1 |
| Agrees with the label | 20 of 99 | 47 of 99 |

Flexible was changed after this run so that missing experience in a named area is a question there, not an exclusion;
after that change Flexible excludes 13 of 56 (not 17), wrongly excludes 1 of 38 and agrees on 44 of 99. These Flexible
figures are not from a fresh test.

Strict: unsuitable excluded 11 before, 28 of 61 now; shown `ELIGIBLE` 12 before, 1 now; agreement 28 before, 55 of 101
now.

Read it as: far fewer unsuitable jobs look clean, but most answers are still `REVIEW` (80 of 110 in Balanced, 74
before) and `ELIGIBLE` became rare (9 of 110, 36 before). The program found 318 of the 568 mandatory requirements one
labeller listed (360 of 650 for the other), and about three in four of the requirements it reported matched a listed
one. **Exclusions depend on your facts:** with no `[background]` section the same set gives 2 exclusions of 56, and 53
become `REVIEW`. Only 5 postings were clearly suitable, so this set says little about how well good jobs are
recognised.

Relevance did not improve: it found 9 of the 31 postings in another occupation. A BM25 text ranking and role-level
corrections gained on development data but not on this set, so they were removed. ESCO, spaCy, Snowball, RapidFuzz and
others were tried on development data and gave no change to any eligibility answer.

**Fewer suitable jobs are marked `ELIGIBLE` than before.** On the previous development set (120 postings), 23 of 26
suitable jobs were `ELIGIBLE` before and 12 to 13 are now; the others moved to `REVIEW`, none was excluded.

**The check before it (after the three screening policies): no gain in eligibility.** 120 postings from
employers not used before, 64 in English and 56 in German, five fictional people, labelled by an AI labeller that had
not read the code. Run once; no rule was changed afterwards.

| 54 should be excluded, 40 need your look, 26 are suitable | Previous build | Flexible | Balanced (default) | Strict |
|---|---|---|---|---|
| Unsuitable jobs excluded | 0 | 0 | 0 | 6 |
| Unsuitable jobs shown `ELIGIBLE` | 23 | 33 | 23 | 23 |
| Suitable jobs wrongly excluded | 0 | 0 | 0 | 0 |
| Suitable jobs shown `ELIGIBLE` | 23 | 23 | 23 | 23 |
| "Needs your look" jobs shown `ELIGIBLE` | 25 | 29 | 25 | 25 |
| Agrees with the label | 38 | 34 | 38 | 42 |

**`ELIGIBLE` does not mean you qualify.** On this set almost half of the unsuitable jobs were shown as eligible. The
misses are mostly demands no rule reads: a required field of study or degree, experience in a particular area, and a
stated city of residence abroad. Enrolment is read, but the profile cannot yet say "I am not a student", so such jobs
stay `REVIEW`. The earlier gains below did not carry over to these profiles and postings.

Relevance (your field, a related field, another field; new, orders the list only) agreed with the labeller on 67 of 120.
It never called one of the 41 in-field postings "another field", but found only 13 of the 34 that were.

Caveats: summaries of the author's own eligibility rules were in the labeller's context, one labeller, long postings
were partly labelled from shortened text, one profile has a single suitable case.

**The check before it (2026-12-10, previous build).** 102 postings from 92 employers not used before, 54 in German and 45 in English,
labelled by an AI labeller that had read neither the code nor the rules, for four fictional people. Both versions were
run once; no rule was written from these cases.

| 39 should be excluded, 40 need your look, 23 are suitable | Before | Now | Now, excluding experience gaps |
|---|---|---|---|
| Unsuitable jobs excluded | 6 | 12 | 22 |
| Unsuitable jobs shown `ELIGIBLE` | 1 | 1 | 1 |
| Suitable jobs wrongly excluded | 0 | 0 | 0 |
| Suitable jobs shown `ELIGIBLE` | 3 | 12 | 12 |
| "Needs your look" jobs shown `ELIGIBLE` | 1 | 5 | 5 |
| All answers `REVIEW` | 91 | 72 | 62 |
| Agrees with the label | 48 of 102 | 59 of 102 | 69 of 102 |

Read it as: better, and still a first sort. Most answers are still `REVIEW`, two in three unsuitable jobs are not
excluded unless you choose to exclude experience gaps, and 5 jobs that deserved a question were shown as clean.

Caveats of this set: the labeller was told to ignore the author's own eligibility rules, but summaries of them were in
its context, so it was not fully blind to them. For one profile 8 postings were added after other postings for it had
been read, 2 of them from employers already seen. Two of the four profiles have no suitable case, all 23 suitable cases
are German-language postings, and skills are recognised mostly in technical fields.

**An earlier check.** 83 postings collected on 2026-12-08, mostly German working-student and early-career
roles, 45 in German, labelled by an AI labeller that had not read the rules, for four fictional people. Run without any
rule having been written from them:

| 30 should be excluded, 53 should not | Default | Excluding experience gaps |
|---|---|---|
| Excluded | 5 | 9 |
| Only `REVIEW` | 25 | 21 |
| Shown `ELIGIBLE` | 0 | 0 |
| Wrongly excluded | 3 | 3 |
| Agrees with the label | 37 of 83 | 41 of 83 |

The labeller's context held summaries of the author's own eligibility rules, so it was not fully blind. After this
run, the 3 wrong exclusions (all a "remote" flag beside a bare city or country) were fixed; the same cases then give 3
excluded and 0 wrongly excluded, a figure that is no longer from unseen cases.

So treat screening as a first sort, not a judgement: it rarely clears a job it should not, and leaves most of the
reading to you. Two further things were tried on these cases and not adopted: reading the country from the location line
(more suitable jobs shown eligible, but also 3 unsuitable ones and 9 more unsettled ones; a much narrower version,
for bare town names only, was adopted later), and ordering the shortlist by
a BM25 retrieval score (ranked suitable above excluded jobs 58% of the time, against 61% for counting your skills).

**Real postings, earlier set.** 120 public postings from 28 employers, each labelled for one of three fictional people by an AI
labeller that had not seen the rules, split by employer. Half (62) was read while writing rules; the other half (58)
was only counted. The posting texts belong to the employers and are not in this repository.

| Unread half: 44 should be excluded, 14 should not | Before | Now | Now, excluding experience gaps |
|---|---|---|---|
| Excluded | 14 | 17 | 23 |
| Only `REVIEW` | 29 | 26 | 20 |
| Shown `ELIGIBLE` | 1 | 1 | 1 |
| Wrongly excluded | 1 | 1 | 1 |
| Agrees with the label | 23 of 58 | 26 of 58 | 32 of 58 |

The counts of the unread half were seen after several rounds of changes; no rule was written from them. The last column
uses `experience_shortfall = "block"`. On the half that was read, exclusions rose from 11 to 19 of 47:
rules do much better on wording they were written from. Later wording fixes raised the read half from 22 to 29 with the
experience setting and changed nothing on the unread half or the newest set. Limits of this test: one labeller, no second opinion, mostly
senior and tech roles, only 5 postings labelled eligible, so it says little about over-caution.

**Fictional cases** (an older set, 40 unread): no change from version 0.1.0. Agreement 18; of 22 that should be
excluded, 7 are and 5 show as eligible.

| Duplicate pairs, both halves (30 same job, 30 different) | 0.1.0 | 0.2.0 dev |
|---|---|---|
| Same job reported as new | 8 | 0 |
| Different job blocked | 0 | 0 |
| Different job needing a look | 1 | 1 |

**A local model does not close the screening gap.** `qwen3.5:4b` and `granite4:micro` each quoted requirements from all
80 postings. Used as open questions, they turned all 20 "eligible" results into `REVIEW`: 6 usefully, 14 not. So quoted
requirements are now a checklist and change no decision.

## Matrix

| Limitation in 0.1.0 | Now | Status | Accepted when | Tests (`tests/`) | Remaining |
|---|---|---|---|---|---|
| Test scores not read | IELTS, TOEFL, TOEIC and Duolingo scores compared with `[test_scores]` | resolved | a plain higher demand blocks; "preferred" does not | `test_v02.StatedRequirements` | other tests; band scores per skill |
| Always tolerates one missing year | your `[screening]` policy; every shortfall is shown | resolved | tolerance and review/block follow the setting | `test_v02.Policies` | years per technology are not separated |
| Residency and time zone in the text not read | residency, right-to-work, citizenship and time-zone wording read | partly | plain wording blocks only against a stated fact; softer wording reviews | `test_v02.StatedRequirements` | many phrasings still missed |
| Degrees not read | common degree names and abbreviations | partly | a missing PhD plainly required blocks; others review | `test_v02.StatedRequirements` | the subject is compared only with `[background]`, by a coarse list of related fields |
| Permit limits always `REVIEW` | `[authorisation_hours]` answers it when weekly hours are stated | partly | within the limit gives a note | `test_v02.Policies` | day-count limits; hours stated in other ways |
| Wording rules are pattern matching | optional model checklist with verified quotes | open | a quote not in the posting is rejected; no decision changes | `test_v02.QuotedRequirements` | see the measurement above |
| English and German rules only | rule packs for French, Spanish, Portuguese, Italian, Dutch, Polish and Swedish added in 0.2.0 | partly | | `test_review_wording`, `test_international` | other languages give `REVIEW` |
| Country codes not checked | unchanged | open | | | |
| `REVIEW` does not stop approval | each open question needs a written answer; answers are part of the digest | resolved | no approval without answers; a new question voids the approval | `test_v02.OpenQuestions`, `test_international` | the program cannot judge whether an answer is true |
| Doubtful duplicates do not stop approval | same mechanism | resolved | as above | as above | |
| Past applications cannot be entered | CSV or JSON import with preview, all-or-nothing, backup and undo | resolved | an import creates no approval; undo keeps records you changed | `test_v02.History` | dates must be `YYYY-MM-DD` |
| No outcome view | `stats` | resolved | no percentage under 10 applications; no causes | `test_v02.History` | counts only |
| PDF and DOCX not checked | DOCX built in; PDF with the optional `pypdf` | partly | nothing unreadable passes silently | `test_v02.Documents`, `test_optional_readers.RealPdf` (pypdf 7.3.1) | no OCR; AES-encrypted files also need `cryptography` and are otherwise listed as unchecked |
| Only `+`/`00` phone numbers | national formats with the optional `phonenumbers` | resolved | another number in national format is reported; years and codes are not | `test_optional_readers.RealPhoneNumbers` (phonenumbers 9.0.45) | numbers without a recognisable format |
| True claims cannot be verified | `facts.toml`: inferred or unsupported items cannot appear in documents | partly | "verified" needs an evidence file | `test_v02.Documents` | only listed items are caught |
| No scheduled search | `schedule install` adds one Windows task that runs `daily --save`; a crontab line elsewhere | partly | nothing is scheduled unless asked; no run can approve or submit | `test_features.Scheduling` | registration tested with a stand-in, not on a real machine |
| Greenhouse and Lever only | also Lever EU, Ashby, Personio, Jobicy, RSS/Atom | resolved | each read and a vacancy verified live on 2026-12-07 (RSS: tests only) | `test_v02.Boards` | job boards that forbid automated reading are left out |
| No freshness check | open / closed / inaccessible / unverified | resolved | an unreadable source never closes a vacancy | `test_v02.Discovery`, `Boards` | a listed vacancy may still be filled |
| Only the first 10 matches imported, forever | the limit counts new ones, newest first | resolved | the next run takes the next ones | `test_v02.Discovery` | |
| No prioritisation | `shortlist` with reasons and next step | partly | blocked, closed and already-applied are left out | `test_v02.Shortlist` | no measure yet that its order is good |
| Imported vacancies often lack remote countries | the location line is read; with `relocate = "no"` a line without your country excludes | partly | a region such as EMEA that includes you stays a question | `test_screening_wording.Places` | restrictions written only in the text |
| Postings from anywhere fill the import limit | those clearly outside `[search] countries` are skipped and counted | resolved | anything unrecognised is kept | `test_places` | on 7 public employer boards searched for Germany, 850 of 1,087 openings were outside |
| One person, one computer | unchanged | open | | | |
| No evidence of better interview rates | unchanged | open | | | needs months of real use |

## Considered

| Idea | Verdict |
|---|---|
| SQLite instead of JSON | Not needed. 10,000 history records load in 0.01 s. The slow part was comparing, now indexed: shortlist of 500 vacancies against 2,000 records takes about 3 s, 2,000 against 10,000 about 12 s. |
| Built-in scheduler | The operating system's scheduler is used. |
| Read-only e-mail suggestions | Built: saved mail or read-only IMAP, suggestions only. Not yet run against a real mailbox. |
| CV generation | Built from recorded facts only; no text is invented. |
| Graphical interface | Built: a local window. |
| Form filling | Only assisted, never submitting, and never past a sign-in or bot check. Platform terms differ; needs its own review. |
