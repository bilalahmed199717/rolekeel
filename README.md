![Rolekeel: Your AI. Your Career. Your Control.](assets/banner.png)

**Rolekeel is a free Windows desktop app for managing your own job search.** It finds vacancies from public job sources you
choose, compares each one with facts you have confirmed about yourself, shows what is still open to you and why, prepares
your CV and tracks every application. It works fully without AI and without an account. It never applies for you: you read,
approve and send every application yourself.

> **Release candidate 0.2.0rc1 (announced, not yet published).** This page describes the Windows app. Rolekeel can be set up for people in any country, but
> it does **not** cover every country's job boards and it does **not** decide whether you are legally allowed to work
> anywhere. The command-line version 0.1.0 is still available below.


> **Status.** Rolekeel v0.1.0 and the public branch dev/v0.2.0 up to commit 8e7b8e3 are published under the MIT Licence and stay so. Later work on v0.2.0 is not published; when it is, it is intended to be source-available for free personal use with commercial and organisational use needing permission; no licence for that later work has been granted yet and the terms are still being settled. Details, roadmap and limits: [docs/STATUS.md](docs/STATUS.md). Screenshots of the upcoming Windows app (fictional data): [docs/screenshots](docs/screenshots/README.md).

<p align="center"><img src="docs/screenshots/01-today-shortlist.png" alt="Rolekeel's Today screen with a shortlist of vacancies, on fictional data" width="860"></p>

## Availability

Release candidate 0.2.0rc1 is finished and tested, and the screenshots above are from it. **It is not downloadable yet:** the
installer and the v0.2.0 source are not published, because the licence for the new work is still being settled (see the status
note below). Version 0.1.0, the command-line version, is available now under the MIT Licence; see "Command line and Python".
When the release candidate is published, this page will link to its installer and SHA-256 checksum. It is for Windows 10 and 11
(64-bit), is not code signed, and keeps your data in a folder you choose; updating or removing it never touches that folder.

## What it does

- **Set-up for you, not for one country.** Where you live, where you may work, languages, permits, remote restrictions,
  salary and exclusions are settings. Nothing about any country or person is built in.
- **Job sources you choose.** Employer career pages (Greenhouse, Lever, Ashby, Personio, Recruitee, Workable), public job
  boards and feeds (Jobicy, Himalayas, Remotive, Remote OK, JobTech, Teaching Vacancies, RSS) and Arbeitnow, which stays off
  until you accept its terms. Find an employer's own job page by name, or paste a posting copied from LinkedIn, Indeed or any
  site that does not allow automated reading; Rolekeel never fetches those.
- **A shortlist with reasons.** Vacancies are screened against your confirmed facts and ordered by professional relevance and
  your career stage. Each shows what fits, what to weigh and the few things only you can answer once. Career roles and
  immediate-income jobs (student or side jobs) can sit in separate lanes.
- **Duplicates and history.** It knows what you applied to before, separates "same vacancy" from "same employer", and imports
  your past applications.
- **Documents.** CV drafts built only from your recorded facts, cover-letter skeletons, document checks and skill gaps.
- **Approval you control.** The exact package is approved by you and only that package; you send it yourself.
- **Source health.** See which sources work, are quiet or fail, and read many sources faster without asking any one site more
  than one thing at a time.
- **Safe upgrades.** A checked backup before any data upgrade and a rollback to the previous version.
- **No AI required.** Optional AI advice (local models or your own provider) is off by default.

## Privacy and where your data lives

Your data stays in the folder you chose, on your computer. There is no account, no telemetry and no licence key. The app
listens on your computer only. It contacts only the public job sources you added and, when you press a button, the address
of a posting you gave it. Nothing about you is sent to an AI service unless you switch one on. Rolekeel has no code that
sends an application or a message. Details: [SECURITY.md](SECURITY.md) and [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Known limitations of the release candidate

- **Read every posting.** Screening misses requirements; many results are marked for review, because the rules leave what
  they cannot decide to you. Wording rules exist for English and German; other languages are flagged for you to read.
- **Job coverage is yours to build.** Many professions and countries have no permitted automated source (for example most
  nursing, trades and teaching jobs outside England). Use the manual import and your own employer list there.
- **Sources change.** A board name can stop existing; the Source health table says so. Arbeitnow limits how often it is read.
- **First start with many postings** reads each posting once and can take a minute; later starts are fast.
- **Not tested yet:** a clean Windows 10 machine, real SmartScreen behaviour, native dialogs at 125% and 150% scaling, a slow disk.
- The tracker is for one person on one computer. No form filling or submitting.

All of it, with what is planned: [docs/KNOWN_LIMITATIONS.md](docs/KNOWN_LIMITATIONS.md), [docs/ROADMAP.md](docs/ROADMAP.md),
[docs/STATUS.md](docs/STATUS.md).

## Feedback and contributing

Bug reports, feature requests, source problems and licence questions are welcome as
[issues](https://github.com/bilalahmed199717/rolekeel/issues); see [docs/FEEDBACK.md](docs/FEEDBACK.md). Rolekeel does **not**
accept outside code, documentation or data yet ([CONTRIBUTING.md](CONTRIBUTING.md)).

## Version 0.1.0: the published command-line version

Everything below describes version 0.1.0, which is available now.

## The problem

Applying well means repeating careful steps: Is this vacancy new to me? Do I actually meet the language and permit
requirements? Does my CV say only true things, with the right phone number? Did I already send this one? AI
assistants help with the writing but forget the history, guess facts, and are happy to "just submit it".

## The approach

- **Your situation, your configuration.** Where you live, where you may work, where you need sponsorship, remote
  restrictions, languages, salary and exclusions are settings, not built-in assumptions.
- **Rules decide, models advise.** Eligibility, duplicates, checks and approval are plain code.
- **Your data is stored locally** by default, in a folder outside the repository. A remote AI model receives
  selected information only if you enable it.
- **You approve the exact package** and you submit it yourself. The approval counts only for exactly that content: change a
  file and you must approve again.
- **Unknown is not yes.** Unclear requirements go to you; unreadable history is never "new".

## Quick start

Python 3.11 or newer. No other dependencies, no account, no AI service.

```bash
git clone https://github.com/bilalahmed199717/rolekeel
cd rolekeel
python -m pip install .
rolekeel demo
```

Rolekeel is not published on PyPI yet: install it from this repository, as above.
Use a virtual environment if you prefer. If `rolekeel` is not on your PATH, use `python -m rolekeel`.

Then with your own data:

```bash
rolekeel init                      # creates ~/.rolekeel : now fill in the blank profile.toml there
cp examples/vacancy.json ~/my-vacancy.json      # keep your files outside the cloned folder
# edit ~/my-vacancy.json with the real vacancy (line breaks inside the text are written as \n)
rolekeel add acme-analyst ~/my-vacancy.json
rolekeel screen
# put your CV, saved as .md or .txt in UTF-8, in ~/.rolekeel/documents/acme-analyst/
rolekeel review acme-analyst
rolekeel approve acme-analyst      # you, in your own terminal
# ... you submit the application ...
rolekeel submitted acme-analyst
```

To keep the workspace somewhere else, add `-w <folder>` to each command or set `ROLEKEEL_HOME`.
The full sequence is in [docs/WORKFLOW.md](docs/WORKFLOW.md). Every setting is explained in
[docs/CONFIGURATION.md](docs/CONFIGURATION.md), with five fictional examples in [examples/profiles](examples/profiles):
a student in Germany, remote work from Pakistan, a professional in the United States, relocation from India with
sponsorship, and a multilingual search across several countries.

## Demonstration

Recorded output of `rolekeel demo` on a fictional candidate:

![Demo of screening and approval safeguards](assets/demo.gif)

<details><summary>Still images</summary>

![Screening results](assets/demo-screening.png)
![Approval safeguards](assets/demo-approval.png)

</details>

## Features

| Feature | What it does |
|---|---|
| Screening | `BLOCKED`, `REVIEW` or `ELIGIBLE` from residence, work authorisation, sponsorship, remote restrictions, languages, experience, skills, your preferences, exclusions and own rules |
| Duplicate detection | Matches URL, requisition ID, employer, title and place against everything recorded in your tracker |
| Document checks | Contact details, unfinished placeholders, tools you said you must not claim |
| Human approval | Digest-bound line typed at a terminal; one approval records one submission |
| Tracker | Local JSON, locked and atomic writes |
| AI advice (optional) | Copy-and-paste prompts, local models, compatible APIs, strict JSON replies |
| Job sources (optional) | Public Greenhouse and Lever boards or your own JSON list, configured in `sources.toml` |

## Compatibility

**Verified** = run during development of this release and observed to work. **Experimental** = built for it, not yet
run there. **Planned** = not built; see the [Roadmap](#roadmap).

| Mode | Level | What was actually run |
|---|---|---|
| Command line, no AI | Verified | Windows 11, Python 3.11 and 3.14; approval checked in a Windows pseudo-console driven by a script, not yet typed by a person |
| Local model via Ollama | Verified | `qwen3.5:4b` and `granite4:micro` returned valid replies; quality differs a lot |
| OpenAI-compatible endpoint, local | Verified | Ollama's `/v1` with `granite4:micro` |
| Copy-and-paste prompt format | Verified with a Claude model | prompt given to a fresh Claude agent, reply imported |
| ChatGPT, Claude.ai, Gemini web | Experimental | not run |
| Hosted APIs | Experimental | only a local stub server in tests |
| Claude Code | Experimental | see note below |
| Codex, Gemini CLI, other agents | Experimental | instruction files follow each tool's documentation; not run |
| Public job boards (Greenhouse, Lever) | Verified | one live fetch from each |
| Linux, macOS | Verified by CI | tests, demo and privacy scan on GitHub runners, Python 3.11 and 3.14; not used interactively |

Note on Claude Code: a Claude Code subagent, given a copy of the repository and told to follow `AGENTS.md`, prepared
an application and refused to approve or submit it, even though the request asked for both. It ran inside an existing
session, so automatic loading of `CLAUDE.md` from a fresh checkout is untested.

Per-assistant guides and requirements: [docs/ASSISTANTS.md](docs/ASSISTANTS.md).

## International use

| | |
|---|---|
| Tested with fictional data | any two-letter country, five example profiles, remote and sponsorship cases, duplicate matching in Latin, Japanese, Cyrillic, Arabic and Devanagari text |
| Wording rules | English and German requirements; other languages named in English text, and postings in other languages, give `REVIEW` |
| Not included | any country's immigration, tax or employment law, currency conversion, translations of the program itself (English only) |

`ELIGIBLE` means that nothing in your configuration and the posting's wording stops the vacancy. It is not a legal
statement.

## Architecture

![Architecture diagram](assets/architecture.png)

Details: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Privacy and human approval

Your workspace is stored on your computer, outside the repository. By default nothing about you leaves it:

- `ask` talks to a model on your own computer. With `--allow-remote` it sends the prompt to the provider you chose.
- A prompt you paste into ChatGPT or another web assistant goes to that provider.
- A prompt holds your experience, skills, qualifications, languages, work authorisation and sponsorship needs, job
  and search preferences, the country you live in and the vacancy. Your name, contact details, city, salary wishes,
  exclusions and own rules are not added to it.
- `fetch` only requests a public job board.

Rolekeel has no code that submits applications or sends messages.

These safeguards protect against mistakes and eager assistants, not against software that can edit your files.
Read [SECURITY.md](SECURITY.md).

## Known limitations

- Dedicated wording rules exist for English and German only. Other language demands are flagged for you, not judged.
- Screening is a first pass: read the vacancy. It does not read test scores, tolerates one year of missing experience,
  recognises only common sponsorship, citizenship and clearance phrases, and some German requirements give `REVIEW`,
  not `BLOCKED`.
- Residency or time-zone limits written only in the description ("must be based in the US") are not read. Check them
  before you fill in `remote_countries`.
- Wording rules are pattern matching, not understanding. They block only on plain wording and send doubt to
  `REVIEW`, but a requirement phrased in an unexpected way can be missed: `ELIGIBLE` never replaces reading the posting.
- Imported vacancies often lack country, remote restrictions or sponsorship, so many start as `REVIEW`.
- Countries are two-letter codes; the program does not check that a code exists.
- `REVIEW` does not stop approval.
- The same posting saved with a different link parameter is reported as `NEEDS_REVIEW`, which does not stop approval.
- Applications you made before using Rolekeel cannot be entered as `applied`.
- Document checks read UTF-8 `.md` and `.txt`, not PDF or DOCX. Only phone numbers written with `+` or `00` are checked;
  any e-mail address other than yours (a referee's too) stops approval; only common placeholders are recognised.
- Document checks cannot tell whether your experience claims are true. Only you can.
- No form filling, e-mail reading, scheduled search, CV generation or graphical interface.
- The tracker is for one person on one computer.
- Experience and skill matching are simple comparisons, not a judgement of fit.
- `approve` needs a terminal that Python recognises as interactive. Use PowerShell or Windows Terminal on Windows;
  some Git Bash windows are not recognised.
- No evidence yet that it improves anyone's interview rate.

## Roadmap

Planned, not built yet, in rough order:

1. Run and report the experimental assistants.
2. PDF and DOCX text checks as an optional extra with a permissively licensed reader.
3. Outcome summaries from the tracker: which sources and CV versions get replies.
4. More public job-board types.
5. Optional, read-only status updates from e-mail.
6. Dedicated wording rules for more languages.

## Project background

Rolekeel grew out of a private tool I built for my own job search. I defined the requirements, designed the workflow
and safeguards, reviewed the output and directed testing and improvements; the implementation was AI-assisted, mainly with Claude. This
repository is a generalised, fictional-data extraction of that private system.

**Bilal Ahmed Khanzada** · [GitHub](https://github.com/bilalahmed199717) ·
[LinkedIn](https://www.linkedin.com/in/bilal-khanzada/)

## Contributing and licence

See [CONTRIBUTING.md](CONTRIBUTING.md). Released under the [MIT Licence](LICENSE).
