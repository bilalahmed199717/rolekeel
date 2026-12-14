![Rolekeel: Your Career. Your Control.](assets/banner.png)

**Rolekeel is a Windows desktop app for running your own job search.** It reads vacancies from job sources you choose, screens
each one against facts you have confirmed about yourself, shows the reason for every decision, drafts your CV from those facts
and keeps track of your applications. It works without AI and without an account, and it never applies for you.

### [Download Rolekeel 0.2.0 for Windows](https://github.com/bilalahmed199717/rolekeel/releases/tag/v0.2.0)

Free for individuals worldwide. **Source-available, not open source** ([licence](#licence)). The installer is not code signed.

<p align="center"><img src="docs/screenshots/01-today-shortlist.png" alt="The Rolekeel desktop window on Today: three shortlisted vacancies with the reasons for each, on fictional data" width="860"></p>

*All people, employers and vacancies in the pictures are fictional.*

## What it does

1. **Set up once:** where you live, where you may work, languages, skills and exclusions, for any country and profession.
2. **Collect postings:** employer career pages, public job boards and feeds, or text you paste yourself.
3. **Screen them:** each is `BLOCKED`, `REVIEW` or `ELIGIBLE`, with the line of the posting behind the finding.
4. **Prepare:** a CV and cover letter draft built only from your recorded facts.
5. **Approve:** you review exactly one package. If a document changes, the approval is void.
6. **Send it yourself,** then record the application and its outcome.

| | |
|---|---|
| ![What a posting asks, beside what your facts cover](docs/screenshots/02-vacancy-requirements.png) | ![A blocked vacancy with the sentence that blocks it](docs/screenshots/08-vacancy-decision.png) |
| ![You answer each open point and type APPROVE](docs/screenshots/06-approval-confirm.png) | ![Applications and their outcomes](docs/screenshots/07-records.png) |

More pictures: [docs/screenshots](docs/screenshots/README.md).

## Technical highlights

- **Architecture.** One Python core behind a desktop window (Microsoft Edge WebView2) and a command line. The window talks to a
  server on `127.0.0.1` only, with a secret made at each start. The command line needs no third-party packages; the Windows
  installer ships Python and the window libraries. [Architecture](docs/ARCHITECTURE.md)
- **Deterministic screening.** Fixed rules decide, not a model: screening, duplicate detection, document checks, approval and
  tracking never call AI. English and German rules, plus rule packs for seven more languages. The same input and settings give
  the same result, and unclear requirements are never treated as met.
- **Local data.** Plain TOML and JSON files in a folder you choose, written atomically under a lock. No database, account,
  telemetry or update check.
- **Human approval.** An approval is bound to a digest of the package you saw, needs your answer to every open point and the
  typed word, and on Windows a native yes/no box. There is no code that submits or sends. These are guard rails against
  mistakes, not protection from other software on your account ([SECURITY](SECURITY.md)).
- **Responsible source access.** Sites known to forbid automated reading (LinkedIn, Indeed, StepStone and others) are never
  requested; pages you name are read only where `robots.txt` allows; requests to a site are paced. What each provider says is
  recorded in [SOURCES](docs/SOURCES.md).
- **Installer, backup and recovery.** A per-user installer that needs no administrator rights and keeps program and data
  apart. It saves a checked copy of the program it replaces. A data backup is one zip, read back after it is written; the
  copies taken before an upgrade or before going back also list a SHA-256 for every file. Going back to the previous version
  writes new folders without overwriting anything. [Upgrading](docs/UPGRADE.md)

![Architecture diagram](assets/architecture.png)

## Testing and reliability

For the release tag `v0.2.0`:

- **1,269 automated tests**, run by continuous integration in **six jobs**, all passing: Windows, Linux and macOS, each with
  Python 3.11 and 3.14. Some tests are specific to one system and are skipped elsewhere.
- **Installer checks on Windows 11:** fresh install, upgrade from release candidate 2 and from 0.1.0, backup and restore,
  going back, and removal, with data compared file by file. These ran on a test-identity build of the same program files. The
  published installer then upgraded an existing installation with its data unchanged.

**Limits of that testing:** the window and installer were checked on Windows 11 only. A clean Windows 10 machine, a machine
without WebView2, real SmartScreen behaviour, slow disks and file dialogs at 150% scaling have not been tested.

## Install

Windows 10 or 11, 64-bit. Python is included.

1. Download [`Rolekeel-Setup-0.2.0.exe`](https://github.com/bilalahmed199717/rolekeel/releases/download/v0.2.0/Rolekeel-Setup-0.2.0.exe)
   and its [`.sha256` file](https://github.com/bilalahmed199717/rolekeel/releases/download/v0.2.0/Rolekeel-Setup-0.2.0.exe.sha256).
2. Check the download and compare the result with the `.sha256` file:
   ```powershell
   Get-FileHash .\Rolekeel-Setup-0.2.0.exe -Algorithm SHA256
   ```
3. Run it. Because it is unsigned, Windows may warn about an unknown publisher, and Smart App Control or a managed computer may
   refuse it. **If Windows or your antivirus blocks the installer, do not use it,** and do not switch off any protection.
4. Choose a folder for the program and a separate one for your data. Updating or removing the program leaves your data alone.

The window uses Microsoft Edge WebView2, which Windows 11 includes. Without it, Rolekeel opens in your browser instead.

## Privacy

Your profile, vacancies, documents and records stay in your data folder; settings are kept in `%APPDATA%\Rolekeel`, the log
and window profile in `%LOCALAPPDATA%\Rolekeel`. The network is used for what you ask: reading your job sources (your search
words go to them), finding an employer's job page, reading a posting address you give, reading your mailbox if you set that
up, and your AI endpoint if you use one. A daily run exists only if you switch it on. Details: [SECURITY](SECURITY.md).

## Limitations

- **Read every posting.** Screening misses requirements. On 58 real English and German postings kept unread while the rules
  were written, 44 should have been excluded for the fictional person concerned: 17 were, 26 went to review and 1 showed as
  eligible ([method](docs/LIMITATIONS.md)). The other language packs have not been measured this way.
- **Coverage is uneven.** Many professions and countries have few or no permitted sources. Paste or import those postings.
- `ELIGIBLE` means nothing in your settings and the posting's wording stops you. It is not legal advice.
- There is no evidence yet that Rolekeel improves anyone's interview rate.

All of them: [KNOWN_LIMITATIONS](docs/KNOWN_LIMITATIONS.md).

## My role and AI assistance

Rolekeel grew out of a private tool I built for my own job search. I defined the requirements, designed the workflows and
safeguards, directed the implementation, reviewed the results and directed testing. **The implementation was AI-assisted,
mainly with Claude;** I do not claim to have written all of the code myself. This repository is a generalised extraction of the
private system and contains only fictional data.

**Bilal Ahmed Khanzada** · [GitHub](https://github.com/bilalahmed199717) ·
[LinkedIn](https://www.linkedin.com/in/bilal-khanzada/)

## Project status

Rolekeel 0.2.0 is stable and in **maintenance mode**: no feature releases are scheduled. Improvements may be published
occasionally when they are useful; there is no promise of further development or of a response time.
[STATUS](docs/STATUS.md)

- **Questions and ideas:** [Discussions](https://github.com/bilalahmed199717/rolekeel/discussions).
  **Bugs, source problems and licence questions:** [Issues](https://github.com/bilalahmed199717/rolekeel/issues/new/choose)
  ([what to include](docs/FEEDBACK.md)). **Security:** privately, through the Security tab.
- **Outside code is not accepted yet,** because the contributor agreement is a draft ([CONTRIBUTING](CONTRIBUTING.md)).
- **Command line** (also Linux and macOS): [COMMAND_LINE](docs/COMMAND_LINE.md). Optional AI advice is off unless you use it
  and cannot change a decision or approve anything ([ASSISTANTS](docs/ASSISTANTS.md)).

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
