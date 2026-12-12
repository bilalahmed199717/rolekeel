![Rolekeel: Your AI. Your Career. Your Control.](assets/banner.png)

**Rolekeel is a configurable, privacy-first, provider-independent employment toolkit.** You set up your own country
and situation, and it helps you apply carefully: it screens vacancies against facts you have verified, remembers what you
already applied to through it, checks your documents and keeps the record. It works without AI; a model's advice is
optional (see [Compatibility](#compatibility) for what has been tested). It never applies for you.

> Rolekeel can be configured for candidates in different countries. It does **not** cover every country's job
> boards, and it does **not** decide whether you are legally eligible to work anywhere.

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

## The app (development branch, not released yet)

A window with light and dark themes for the daily work: setup, job sources, shortlist, vacancies, application review
and approval, tracking, statistics, skill gaps, CV drafts and the daily schedule. No terminal or file editing is needed.
It runs on your computer only, and it has no way to send an application.

**Windows desktop app.** An installer (`Rolekeel-Setup-<version>.exe`) puts Rolekeel in its own window with its own
icon. Python is included, no administrator rights are needed, and you choose two folders: one for the program and a
separate one for your data. Updating or removing the program leaves your data alone. Inside the app, **Your data** moves
that folder (copy, check, switch; the old one is kept), backs it up, restores it and exports your application history.
No ready-made download is published yet and nothing is code signed, so Windows warns before first use.

```bash
python -m pip install pywebview pyinstaller pillow pypdf phonenumbers   # build tools, in a virtual environment
python scripts/build_desktop.py                                         # the installer needs Inno Setup 6 or newer
```

The window uses Microsoft Edge WebView2, which Windows 11 includes; without it Rolekeel opens in a browser window.

**With Python already installed:**

```bash
python scripts/build_app.py        # writes dist/Rolekeel.pyzw: one file, needs only Python 3.11 or newer
python dist/Rolekeel.pyzw          # or double-click it; or, after pip install: rolekeel app
```

Run this way, the window is drawn by the Edge or Chrome you already have (any browser works as a fallback).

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

Planned, not built yet, in rough order:

1. Better requirement reading: experience in a named field, other required languages, local-only restrictions.
2. More permitted job sources (Recruitee, Workable, d.vinci, Teamtailor).
3. An installer that does not need Python.
4. Run and report the experimental assistants.

## Project background

Rolekeel grew out of a private tool I built for my own job search. I defined the requirements, designed the workflow
and safeguards, reviewed the output and directed testing and improvements; the implementation was AI-assisted, mainly with Claude. This
repository is a generalised, fictional-data extraction of that private system.

**Bilal Ahmed Khanzada** · [GitHub](https://github.com/bilalahmed199717) ·
[LinkedIn](https://www.linkedin.com/in/bilal-khanzada/)

## Contributing and licence

See [CONTRIBUTING.md](CONTRIBUTING.md) and [LICENSING.md](LICENSING.md).

- **Up to commit `8e7b8e3` and release `v0.1.0`:** published under the [MIT Licence](LICENSE). That stands.
- **Everything added later:** **not MIT**, and no licence is in force yet. The proposed licence is the
  [Rolekeel Community Licence 0.4-draft](src/rolekeel/legal/COMMUNITY-LICENCE-0.4-DRAFT.txt), one text, a **draft, not
  legally reviewed, not approved**. The aim: free worldwide for an individual's own job search and career (earning a
  salary from the job you find is fine) and for unpaid help to other individuals; free to study, change and share
  non-commercially, with changed versions marked as unofficial; **organisations need written permission, also for
  internal use** (an employee or student searching for their own next job on their own device and account is an
  individual and is fine; a careers office running Rolekeel for its students is not, without permission); recruitment,
  placement and career services, resale, paid hosting and other commercial exploitation need written permission;
  commercial licensing reserved. It is source-available, not open source. Where the text comes from and what was
  changed: [LICENSING](LICENSING.md) and [LICENCE-EVALUATION](docs/legal/LICENCE-EVALUATION.md).
- **Contributions:** Rolekeel does **not accept outside code, documentation or data contributions yet**. Issues (bug
  reports, feature requests, source reports, licence questions) are welcome; pull requests from outside contributors
  will be closed politely. The contributor agreement ([CLA.md](CLA.md)) is a draft and not in use.
- Third-party components: [THIRD_PARTY_NOTICES](src/rolekeel/legal/THIRD_PARTY_NOTICES.txt).
