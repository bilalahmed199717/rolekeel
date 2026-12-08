# Limitations: what changed, how it is tested, what remains

The starting point is the "Known limitations" list of version 0.1.0. This page tracks each one on the development
branch for 0.2.0. Status: **resolved**, **partly**, **open**.

## How it was measured

80 screening cases and 60 duplicate pairs, all fictional, were written by an AI agent that had not seen the rules.
Odd-numbered cases were used while developing. Even-numbered cases were only counted, never read, so they show how
the rules do on wording they were not built for. The same AI family wrote cases and code, so this is weaker than a
test by independent people on real postings.

| Unseen half (40 screening cases) | 0.1.0 | 0.2.0 dev |
|---|---|---|
| Agrees with the expected result | 18 | 18 |
| Wrongly `BLOCKED` | 0 | 0 |
| Expected `BLOCKED` (22): blocked / only `REVIEW` / `ELIGIBLE` | 7 / 10 / 5 | 7 / 10 / 5 |
| `REVIEW` answers (8 expected) | 23 | 23 |

**Screening did not improve on unseen wording.** On the development half it rose from 26 to 28 of 40. Read the
posting; `ELIGIBLE` still misses requirements phrased in unexpected ways.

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
| Degrees not read | common degree names and abbreviations | partly | a missing PhD plainly required blocks; others review | `test_v02.StatedRequirements` | subject of the degree is not compared |
| Permit limits always `REVIEW` | `[authorisation_hours]` answers it when weekly hours are stated | partly | within the limit gives a note | `test_v02.Policies` | day-count limits; hours stated in other ways |
| Wording rules are pattern matching | optional model checklist with verified quotes | open | a quote not in the posting is rejected; no decision changes | `test_v02.QuotedRequirements` | see the measurement above |
| English and German rules only | unchanged | open | | `test_review_wording`, `test_international` | other languages give `REVIEW` |
| Country codes not checked | unchanged | open | | | |
| `REVIEW` does not stop approval | each open question needs a written answer; answers are part of the digest | resolved | no approval without answers; a new question voids the approval | `test_v02.OpenQuestions`, `test_international` | the program cannot judge whether an answer is true |
| Doubtful duplicates do not stop approval | same mechanism | resolved | as above | as above | |
| Past applications cannot be entered | CSV or JSON import with preview, all-or-nothing, backup and undo | resolved | an import creates no approval; undo keeps records you changed | `test_v02.History` | dates must be `YYYY-MM-DD` |
| No outcome view | `stats` | resolved | no percentage under 10 applications; no causes | `test_v02.History` | counts only |
| PDF and DOCX not checked | DOCX built in; PDF with the optional `pypdf` | partly | nothing unreadable passes silently | `test_v02.Documents`, `test_optional_readers.RealPdf` (pypdf 7.3.1) | no OCR; AES-encrypted files also need `cryptography` and are otherwise listed as unchecked |
| Only `+`/`00` phone numbers | national formats with the optional `phonenumbers` | resolved | another number in national format is reported; years and codes are not | `test_optional_readers.RealPhoneNumbers` (phonenumbers 9.0.45) | numbers without a recognisable format |
| True claims cannot be verified | `facts.toml`: inferred or unsupported items cannot appear in documents | partly | "verified" needs an evidence file | `test_v02.Documents` | only listed items are caught |
| No scheduled search | `daily` does a run on request; Task Scheduler or cron can call it | partly | resting sources are skipped | `test_v02.Discovery` | no built-in timer |
| Greenhouse and Lever only | also Lever EU, Ashby, Personio, Jobicy, RSS/Atom | resolved | each read and a vacancy verified live on 2026-12-07 (RSS: tests only) | `test_v02.Boards` | job boards that forbid automated reading are left out |
| No freshness check | open / closed / inaccessible / unverified | resolved | an unreadable source never closes a vacancy | `test_v02.Discovery`, `Boards` | a listed vacancy may still be filled |
| Only the first 10 matches imported, forever | the limit counts new ones, newest first | resolved | the next run takes the next ones | `test_v02.Discovery` | |
| No prioritisation | `shortlist` with reasons and next step | partly | blocked, closed and already-applied are left out | `test_v02.Shortlist` | no measure yet that its order is good |
| Imported vacancies often lack remote countries | listings naming only other countries rank lower | partly | ranking only, nothing excluded | `test_v02.Shortlist` | you still complete `remote_countries` |
| One person, one computer | unchanged | open | | | |
| No evidence of better interview rates | unchanged | open | | | needs months of real use |

## Considered, not built

| Idea | Verdict |
|---|---|
| SQLite instead of JSON | Not needed. 10,000 history records load in 0.01 s. The slow part was comparing, now indexed: shortlist of 500 vacancies against 2,000 records takes about 3 s, 2,000 against 10,000 about 12 s. |
| Built-in scheduler | Not now: the operating system's scheduler already does it. |
| Read-only e-mail status updates | Useful, but needs sign-in to a mailbox and careful matching. A separate, opt-in module with its own privacy review. |
| CV generation | Not now: invented content is the main risk. The fact registry is the groundwork. |
| Graphical interface | Later, if the command line proves a real obstacle. |
| Form filling | Only assisted, never submitting, and never past a sign-in or bot check. Platform terms differ; needs its own review. |
