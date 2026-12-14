![Rolekeel: Your Career. Your Control.](assets/banner.png)

**Rolekeel is a Windows desktop app for managing your own job search.** It reads vacancies from public job sources you choose,
compares each one with facts you have confirmed about yourself, shows what is still open to you and why, drafts your CV
from those facts and keeps track of every application. It works without AI and without an account, and it never applies
for you.

It is free for your own career, anywhere in the world. It is **source-available, not open source** ([licence](#licence)).

### [Download Rolekeel 0.2.0 for Windows](https://github.com/bilalahmed199717/rolekeel/releases/tag/v0.2.0)

The installer is **not code signed**. Read [Install](#install) before you run it.

**Maintenance only:** 0.2.0 is the final planned release. No further features are planned; see [Project status](#project-status).

<p align="center"><img src="docs/screenshots/01-today-shortlist.png" alt="The Rolekeel desktop window showing the Today screen with one shortlisted vacancy, on fictional data" width="860"></p>

*All people, employers and vacancies in the pictures on this page are fictional.*

## Install

Windows 10 or 11, 64-bit. Python is included and no administrator rights are needed.

1. Download [`Rolekeel-Setup-0.2.0.exe`](https://github.com/bilalahmed199717/rolekeel/releases/download/v0.2.0/Rolekeel-Setup-0.2.0.exe)
   and its [`.sha256` file](https://github.com/bilalahmed199717/rolekeel/releases/download/v0.2.0/Rolekeel-Setup-0.2.0.exe.sha256).
2. Check the download in PowerShell and compare the result with the `.sha256` file:
   ```powershell
   Get-FileHash .\Rolekeel-Setup-0.2.0.exe -Algorithm SHA256
   ```
3. Run the installer. Because it is unsigned, Windows may warn about an unknown publisher, and Smart App Control or a work
   or school computer may refuse to run it. Rolekeel does not ask you to switch off any protection: **if Windows or your
   antivirus blocks the installer, do not use it.**
4. Choose a folder for the program and a separate one for your data. Updating or removing the program leaves your data
   folder alone, and **Your data** inside the app backs it up, moves it and restores it.

The window uses Microsoft Edge WebView2, which Windows 11 includes. Without it, Rolekeel opens in your browser instead.

## What it does

| | |
|---|---|
| **Guided setup** | Where you live, where you may work, languages, permits, salary and exclusions are your settings |
| **Job sources you choose** | Employer career pages, public job boards and feeds; or paste postings you found yourself |
| **Screening with reasons** | `BLOCKED`, `REVIEW` or `ELIGIBLE`, with the line of the posting behind each finding |
| **Shortlist** | Ordered by closeness to your field and your career stage, with what only you can settle |
| **Duplicates and history** | What you applied to before; the same vacancy told apart from the same employer |
| **Documents** | CV and cover letter drafts from your recorded facts, document checks and skill gaps |
| **Approval** | You approve exactly one package; if a document changes, the approval is void |
| **Tracking** | Applications, outcomes, follow-ups and simple counts, stored on your computer |
| **Your data** | Backup, restore, move, and a checked backup with rollback before a data upgrade |

## How an application goes

1. Record your facts, by hand or from a CV you already have (you confirm each one).
2. Add job sources, or paste postings.
3. Read the shortlist, open a vacancy and read the posting itself.
4. Draft and check the documents.
5. Review the package, answer the open points and approve it.
6. **Send the application yourself** on the employer's site, then record it and, later, what happened.

| | |
|---|---|
| ![What a posting asks, beside what your facts cover](docs/screenshots/02-vacancy-requirements.png) | ![Review and approve: Rolekeel sends nothing](docs/screenshots/05-approval-top.png) |
| ![You answer each open point and type APPROVE](docs/screenshots/06-approval-confirm.png) | ![Applications and their outcomes](docs/screenshots/07-records.png) |

More pictures: [docs/screenshots](docs/screenshots/README.md).

## Set up for you, not for one country

| | |
|---|---|
| Your circumstances | Any country of residence; work authorisation, sponsorship, remote limits and languages are settings |
| Reading requirements | English and German rules, plus rule packs for French, Spanish, Portuguese, Italian, Dutch, Polish and Swedish. Other languages are flagged for you to read |
| CV and cover letter drafts | English, German, French, Spanish, Portuguese, Italian or Dutch. Your own sentences are not translated |
| The program itself | English only |
| Job coverage | Whatever permitted sources exist for you. Many professions and countries have none: use manual import there |

It does **not** cover every job board and it does **not** decide whether you are legally allowed to work anywhere.
`ELIGIBLE` means that nothing in your settings and the posting's wording stops the vacancy. It is not a legal statement.

**AI is not needed.** Screening, duplicates, documents, approval and tracking are fixed rules. Optional advice from a local
model, your own provider or a chat assistant is available from the [command line](docs/COMMAND_LINE.md) and
[docs/ASSISTANTS.md](docs/ASSISTANTS.md); it is off unless you use it and it cannot change a decision or approve anything.

## Privacy and your data

- Your profile, vacancies, documents and records are in the data folder you chose. Settings are kept in
  `%APPDATA%\Rolekeel`; the log and the window's browser profile in `%LOCALAPPDATA%\Rolekeel`.
- There is no account, telemetry, licence key or update check. The app's own server listens on your computer only.
- The network is used for what you ask: reading your job sources (your search words go to them), finding an employer's job
  page, reading a posting address you give, reading your mailbox if you set that up, and your AI endpoint if you use one.
  A scheduled daily run exists only if you switch it on.
- Sites known to forbid automated reading (LinkedIn, Indeed, StepStone and others) are never requested, whether the
  address is pasted in a list, imported by address or reached through a redirect. Paste their postings' text instead.
  Every other page you name is read only where its site's `robots.txt` allows.
- Rolekeel has no code that sends an application or a message.

These are safeguards against mistakes, not against other software running under your account, which can read and edit your
files. Details: [SECURITY.md](SECURITY.md).

## Known limitations

- **Read every posting.** Screening misses requirements. On 58 real English and German postings kept unread while the rules
  were written, 44 should have been excluded for the fictional person concerned: 17 were, 26 went to review and 1 showed as
  eligible ([method](docs/LIMITATIONS.md)). The other language packs have not been measured this way.
- The installer is unsigned. A clean Windows 10 machine, real SmartScreen behaviour, file dialogs at
  150% scaling and slow disks have not been tested.
- No form filling or submitting. One person, one computer.
- Sources change their addresses and terms. Recruitee's documents require the employer's token from 10 February 2027.
- There is no evidence yet that Rolekeel improves anyone's interview rate.

All of it: [docs/KNOWN_LIMITATIONS.md](docs/KNOWN_LIMITATIONS.md).

## Project status

Rolekeel is **maintenance only** from 0.2.0. The maintainer works on it when they choose to, mainly for serious security
problems, risks of losing data and essential compatibility fixes. Reports and suggestions are welcome, but there is no
promise that any of them will be implemented or answered by a certain time. You may study, change and share your own
unofficial version under the [licence](#licence). Details: [docs/STATUS.md](docs/STATUS.md), [docs/ROADMAP.md](docs/ROADMAP.md).

## Help, feedback and contributing

- **Installation help, questions and ideas:** [Discussions](https://github.com/bilalahmed199717/rolekeel/discussions).
- **Bugs, feature requests, source problems and licence questions:** [Issues](https://github.com/bilalahmed199717/rolekeel/issues/new/choose).
  What to include, and what never to paste: [docs/FEEDBACK.md](docs/FEEDBACK.md).
- **Security problems:** privately, through the Security tab ([SECURITY.md](SECURITY.md)).
- **Outside code, documentation or data is not accepted yet**, because the contributor agreement is still a draft
  ([CONTRIBUTING.md](CONTRIBUTING.md)).

## For developers and the command line

The same core runs from the command line with Python 3.11 or newer, also on Linux and macOS:
[docs/COMMAND_LINE.md](docs/COMMAND_LINE.md). Design: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md). Testing:
[docs/TESTING.md](docs/TESTING.md). Every setting: [docs/CONFIGURATION.md](docs/CONFIGURATION.md).

![Architecture diagram](assets/architecture.png)

## Project background

Rolekeel grew out of a private tool I built for my own job search. I defined the requirements, designed the workflow and
safeguards, reviewed the output and directed testing and improvements; the implementation was AI-assisted, mainly with
Claude. This repository is a generalised extraction of that private system and contains only fictional data.

**Bilal Ahmed Khanzada** · [GitHub](https://github.com/bilalahmed199717) ·
[LinkedIn](https://www.linkedin.com/in/bilal-khanzada/)

## Licence

- **Up to commit `8e7b8e3` and release `v0.1.0`:** published under the [MIT Licence](LICENSE). That stands.
- **Everything added later (from `v0.2.0-rc1`):** **not MIT.** It is under the
  [Rolekeel Community Licence 0.4 (provisional)](src/rolekeel/legal/COMMUNITY-LICENCE-0.4.txt). **A lawyer has not
  reviewed it and how far it can be enforced is uncertain.** In short: free worldwide for an individual's own job search and
  career (earning a salary from the job you find is fine) and for unpaid help to other individuals; free to study, change and
  share non-commercially, with changed versions marked as unofficial; **organisations need written permission, also for
  internal use** (an employee or student searching for their own next job on their own device and account is an
  individual and is fine; a careers office running Rolekeel for its students is not, without permission); recruitment,
  placement and career services, resale, paid hosting and other commercial exploitation need written permission. The text
  decides, not this summary. Background: [LICENSING](LICENSING.md) and
  [LICENCE-EVALUATION](docs/legal/LICENCE-EVALUATION.md).
- Some documents and screenshots carry their own [CC BY-NC 4.0 grant](docs/DOCUMENTATION-LICENCE.md).
- Third-party components: [THIRD_PARTY_NOTICES](src/rolekeel/legal/THIRD_PARTY_NOTICES.txt). Distance filtering uses
  [GeoNames](https://www.geonames.org) data (CC BY 4.0).
