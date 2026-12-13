![Rolekeel: Your AI. Your Career. Your Control.](assets/banner.png)

**Rolekeel is a free Windows desktop app for managing your own job search.** It finds vacancies from public job sources you
choose, compares each one with facts you have confirmed about yourself, shows what is still open to you and why, prepares
your CV and tracks every application. It works fully without AI and without an account. It never applies for you: you read,
approve and send every application yourself.

> **Release candidate 0.2.0rc1, available now on the [Releases](https://github.com/bilalahmed199717/rolekeel/releases) page.** This page describes the Windows app. Rolekeel can be set up for people in any country, but
> it does **not** cover every country's job boards and it does **not** decide whether you are legally allowed to work
> anywhere. The command-line version 0.1.0 is still available below.

<p align="center"><img src="docs/screenshots/01-today-shortlist.png" alt="Rolekeel's Today screen with a shortlist of vacancies, on fictional data" width="860"></p>

## Download and install (Windows 10 or 11, 64-bit)

1. Open the **[Releases](https://github.com/bilalahmed199717/rolekeel/releases)** page and download `Rolekeel-Setup-0.2.0rc1.exe`
   and its `.sha256` file.
2. Check the download: in PowerShell run `Get-FileHash .\Rolekeel-Setup-0.2.0rc1.exe -Algorithm SHA256` and compare the result
   with the `.sha256` file.
3. Run the installer. **It is not code signed**, so Windows may show an "unknown publisher" warning, and on some computers
   (Smart App Control switched on, or a work or school PC) Windows may refuse to run it. Rolekeel does not ask you to switch off
   any Windows protection: if Windows or your antivirus blocks the installer, do not use it. You choose two folders: one for
   the program and a separate one for your data. No administrator rights are needed and Python is included.
4. Updating or removing the program never touches your data folder. Inside the app, **Your data** backs up, moves and restores it.

The window uses Microsoft Edge WebView2, which Windows 11 includes. Without it Rolekeel opens in your browser instead.
Linux and macOS are not supported by the installer; the command-line version runs there (see below).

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

## Known limitations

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
[issues](https://github.com/bilalahmed199717/rolekeel/issues); see [docs/FEEDBACK.md](docs/FEEDBACK.md). Questions, ideas and
show-and-tell go to [Discussions](https://github.com/bilalahmed199717/rolekeel/discussions). Security problems: use the private
vulnerability reporting under the Security tab ([SECURITY.md](SECURITY.md)). Rolekeel does **not**
accept outside code, documentation or data yet ([CONTRIBUTING.md](CONTRIBUTING.md)).

## Command line and Python

The original 0.1.0 command-line version is still here. It needs Python 3.11 or newer and nothing else.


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
# put your CV (.md, .txt or .docx; .pdf with the optional reader) in ~/.rolekeel/documents/acme-analyst/
rolekeel review acme-analyst
rolekeel approve acme-analyst      # you, in your own terminal
# ... you submit the application ...
rolekeel submitted acme-analyst
```

Day to day, after listing your sources in `sources.toml`:

```bash
rolekeel daily                     # new vacancies, checked open, shortlisted with reasons
rolekeel import-history past.csv --dry-run
rolekeel stats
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
| Document checks | Contact details, unfinished placeholders, things you must not claim; Word and (optionally) PDF |
| Human approval | In the window (review, answers, a typed word, a Windows confirmation) or a line typed at a terminal; digest-bound; one approval records one submission |
| Tracker | Local JSON, locked and atomic writes |
| AI advice (optional) | Copy-and-paste prompts, local models, compatible APIs, strict JSON replies |
| Job sources (optional) | Greenhouse, Lever, Ashby, Personio, Recruitee, Workable, Arbeitnow, Jobicy, Himalayas, Remotive, Remote OK, JobTech, Teaching Vacancies, RSS/Atom; a catalogue of public pages for work no source covers; import of single postings or your own list, with lanes ([what each allows](docs/SOURCES.md)). Distance filtering uses [GeoNames](https://www.geonames.org) data (CC BY 4.0) |
| Still open? | Verified open, closed, inaccessible or unverified; unreadable is never treated as closed |
| Daily shortlist | What to look at first, why, what is unsettled and the next step |
| History and statistics | Import past applications (preview, undo); counts of responses and follow-ups |
| Search area | Postings clearly outside your search countries are not imported, and are counted |
| Tailored CV draft | A Word file built only from your recorded facts, ordered for the posting |
| Skill gaps | Which skills your candidate postings name that your records do not |
| E-mail suggestions (optional) | Reads saved mail, or a mailbox read-only, and suggests outcomes; you record them |
| Scheduled run (optional) | One Task Scheduler entry on Windows, or a crontab line, writing a daily report |

## Compatibility

**Verified** = run during development of this release and observed to work. **Experimental** = built for it, not yet
run there. **Planned** = not built; see the [Roadmap](#roadmap).

| Mode | Level | What was actually run |
|---|---|---|
| Command line, no AI | Verified | Windows 11, Python 3.11 and 3.14; approval checked in a Windows pseudo-console driven by a script, not yet typed by a person (0.1.0; the new open-question prompts are tested without a console) |
| Local model via Ollama | Verified | `qwen3.5:4b` and `granite4:micro` returned valid replies; quality differs a lot |
| OpenAI-compatible endpoint, local | Verified | Ollama's `/v1` with `granite4:micro` |
| Copy-and-paste prompt format | Verified with a Claude model | prompt given to a fresh Claude agent, reply imported |
| ChatGPT, Claude.ai, Gemini web | Experimental | not run |
| Hosted APIs | Experimental | only a local stub server in tests |
| Claude Code | Experimental | see note below |
| Codex, Gemini CLI, other agents | Experimental | instruction files follow each tool's documentation; not run |
| Public sources (Greenhouse, Lever, Ashby, Personio, Jobicy) | Verified | live fetch and re-check; RSS in tests only |
| Arbeitnow | Verified | one live read (0.2.0 development) |
| Workable | Verified | live fetch and re-check on 10 December 2026 |\n| Recruitee | Ending | live fetch on 10 December 2026; its documents require the employer's token from 10 February 2027 |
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
- `fetch`, `verify` and `daily` only request the public sources you listed.

- The app listens on your computer only, on a local address protected by a secret created at each start.
- `mail --imap` signs in to the mailbox you name with a password you type for that run; it is not stored.

Rolekeel has no code that submits applications or sends messages.

These safeguards protect against mistakes and eager assistants, not against software that can edit your files.
Read [SECURITY.md](SECURITY.md).

## Known limitations

- **Screening misses requirements.** On 58 real postings kept unread while the rules were written, 44 should have been
  excluded for the fictional person concerned: 17 were, 26 went to review and 1 showed as eligible (23 excluded if you
  choose to exclude large experience gaps). One posting was excluded wrongly. Read every posting. Method:
  [docs/LIMITATIONS.md](docs/LIMITATIONS.md).
- Many results are `REVIEW`: the rules leave what they cannot decide to you.
- Dedicated wording rules exist for English and German only.
- CV and cover letter drafts repeat your own recorded sentences; they do not translate or polish text.
- Not yet tried by a person: the app window itself (screens were checked in an embedded browser), double-clicking the
  one-file build, a real scheduled task and a real mailbox.
- PDF and national phone-number checks need the optional libraries; scans are not read (no OCR).
- Document checks cannot tell whether your experience claims are true. Only you can.
- No form filling or submitting.
- The tracker is for one person on one computer.
- `approve` needs a terminal that Python recognises as interactive. Use PowerShell or Windows Terminal on Windows;
  some Git Bash windows are not recognised.
- No evidence yet that it improves anyone's interview rate.

## Roadmap

Next, in rough order (details in [docs/ROADMAP.md](docs/ROADMAP.md)): a code-signed installer, more permitted job sources
for professions without one, regional CV and letter formats, more wording-rule languages, and an agreed contribution process.

## Project background

Rolekeel grew out of a private tool I built for my own job search. I defined the requirements, designed the workflow
and safeguards, reviewed the output and directed testing and improvements; the implementation was AI-assisted, mainly with Claude. This
repository is a generalised, fictional-data extraction of that private system.

**Bilal Ahmed Khanzada** · [GitHub](https://github.com/bilalahmed199717) ·
[LinkedIn](https://www.linkedin.com/in/bilal-khanzada/)

## Contributing and licence

See [CONTRIBUTING.md](CONTRIBUTING.md) and [LICENSING.md](LICENSING.md).

- **Up to commit `8e7b8e3` and release `v0.1.0`:** published under the [MIT Licence](LICENSE). That stands.
- **Everything added later (from `v0.2.0-rc1`):** **not MIT.** It is under the
  [Rolekeel Community Licence 0.4 (provisional)](src/rolekeel/legal/COMMUNITY-LICENCE-0.4.txt), one text. **A lawyer has not
  reviewed it and how far it can be enforced is uncertain.** In short: free worldwide for an individual's own job search and
  career (earning a salary from the job you find is fine) and for unpaid help to other individuals; free to study, change and
  share non-commercially, with changed versions marked as unofficial; **organisations need written permission, also for
  internal use** (an employee or student searching for their own next job on their own device and account is an
  individual and is fine; a careers office running Rolekeel for its students is not, without permission); recruitment,
  placement and career services, resale, paid hosting and other commercial exploitation need written permission. It is
  source-available, not open source. The text decides, not this summary. Where it comes from and what was changed:
  [LICENSING](LICENSING.md) and [LICENCE-EVALUATION](docs/legal/LICENCE-EVALUATION.md).
- **Contributions:** Rolekeel does **not accept outside code, documentation or data contributions yet**. Issues (bug
  reports, feature requests, source reports, licence questions) are welcome; pull requests from outside contributors
  will be closed politely. The contributor agreement ([CLA.md](CLA.md)) is a draft and not in use.
- Third-party components: [THIRD_PARTY_NOTICES](src/rolekeel/legal/THIRD_PARTY_NOTICES.txt).
