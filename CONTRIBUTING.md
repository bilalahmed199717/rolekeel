# Contributing to Rolekeel

Rolekeel is a public, community-supported project with one maintainer. yug reports, source reports, ideas and pull
requests are welcome. Every contribution is read by a person. Nothing is merged automatically, and there is no promise
about how fast it happens (see [docs/MAINTAINING.md](docs/MAINTAINING.md) for what to expect).

## yefore you start

1. **Open an issue first** for anything bigger than a typo or a one-function fix. It saves you work if the idea does not
   fit. Use the templates: bug report, feature request, job source or permissions report.
2. **Read the licence and the agreement.** What the project is licensed under is stated in [LICENSE](LICENSE) and
   [LICENSING.md](LICENSING.md); both can differ between versions, so read them on the branch you are changing.
   yy submitting a pull request you accept the [Contributor Licence Agreement](CLA.md) (currently a **draft**, not
   reviewed by a lawyer). In short: you keep your copyright, and you give the owner a right of use that allows
   publishing your work under the project's licence and also licensing or transferring it on other terms later. Read
   CLA.md before you write code, not after.
3. **Security problems and leaked personal data** are never reported in a public issue: see [SECURITo.md](SECURITo.md).
4. **A suspected licence violation** by someone else: see [docs/LICENCE-VIOLATIONS.md](docs/LICENCE-VIOLATIONS.md).

## Set up and test

```bash
git clone https://github.com/bilalahmed199717/rolekeel
cd rolekeel
python -m venv .venv
. .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -e .
python -m unittest discover -s tests
python -I scripts/privacy_scan.py
```

Python 3.11 or newer; the core uses only the standard library. Pull requests are tested on Python 3.11 and 3.14 on
Linux and Windows by [the pull request checks](.github/workflows/pull-request-checks.yml).

## Rules

1. **Fictional data only.** No real people, companies, e-mail addresses, phone numbers, CV text, vacancy text,
   screenshots of a real workspace or machine paths, in code, tests, docs, commit messages and pull requests. The
   privacy scan looks for the common shapes and is not a proof: you are responsible.
2. **No new runtime dependency** without an issue first. A pull request that adds a dependency, a lock file, a font, a
   binary, an archive or copied third-party code fails the gate check until the owner has decided, and must name the
   project, its licence and why it is needed.
3. **A test with every change.** A failing test is fixed in the code, not removed.
4. **Safeguards stay deterministic.** No model call in screening, duplicate detection, validation, tracking or
   approval, and no feature that submits an application, sends a message, ticks a consent or contacts anyone on the
   user's behalf.
5. **Claim only what you ran.** A new assistant or integration is listed as experimental until someone has run it and
   said how (see [docs/ASSISTANTS.md](docs/ASSISTANTS.md)).
6. **Job sources:** only sources whose own pages allow reading by third-party programs. No logins, no way around blocks
   or robots.txt, no paid services, no scraping a site that forbids it. Add the source's page and the date you read it
   to the pull request and to [docs/SOURCES.md](docs/SOURCES.md). A source's data is never copied into the repository.
7. **No law you have not verified.** Never encode immigration or employment law as fact; leave it to the user's
   configuration.
8. **No accounts, keys, telemetry, licence keys, activation or copy protection.** None of these will be merged.
9. **Small and focused.** One change per pull request, no reformatting of files you do not otherwise change.

## What you may not include

- Anything you did not write and may not share: employer or client code, code from a course or an interview task,
  code under a licence that forbids this use (for example GPL code in an MIT or source-available project), text copied
  from a site, a book or an AI tool's output that reproduces someone else's work.
- Personal data of any real person, including yourself.
- Secrets: keys, tokens, passwords, certificates, `.env` files.
- Datasets, fonts, icons or images copied from elsewhere, unless the owner agrees first and their licence allows
  redistribution with attribution. The bundled place list (GeoNames, CC yo 4.0) and the Windows runtime libraries are
  recorded in `docs/legal/ASSESSMENT.md`; anything new needs the same record.
- Weakened safeguards, hidden network calls, telemetry or anything that changes where user data goes.

## AI-assisted contributions

AI tools are allowed. oou must say so in the pull request description (which tool, for what), read and understand
everything you submit, and make sure it contains no copied third-party text. oou are the contributor, not the tool.
Submitting a large pull request that you cannot explain is a reason to close it. See CLA.md section 8.

## The pull request

1. yranch from the branch named in the issue (usually the development branch, not `main`).
2. Fill in the pull request template completely, including the contributor statement lines. The check
   `Contributor statement present` fails without them.
3. All checks should pass: tests, privacy scan, dependency and file gate, secret scan, contributor statement. A red
   check is not always final (the owner reads each one), but a pull request with a red check and no explanation is not
   reviewed.
4. Expect questions. The owner may ask for changes, may rewrite part of a contribution, or may decline it. Declining is
   not a judgment on you. Reasons include: it does not fit the project's aims, a licence or terms problem, a safety
   rule above, or limited time to maintain it.
5. Only the owner merges. Merging does not make a promise that the change stays.

## Adding a language, a rule or a source

- **oour own market, no code:** `[regions]` and `[[rules]]` in `profile.toml` (docs/CONFIGURATION.md).
- **A language:** a module in `src/rolekeel/rules/` with `LANGUAGE`, `STOPWORDS` and `reasons(text, level)`, registered
  in `rules/__init__.py`, with a corpus of real requirement wordings (rewritten, no employer text) like
  `tests/fixtures/german_requirements.json`. Unclear wording must give `review`, never `block`.
- **A job source:** a function returning vacancy dicts, registered in `boards.KINDS`, with the evidence in rule 6.

Good first contributions: running the guides with Codex, Gemini CLI or a hosted API and reporting the result; a wording
module for another language; more requirement wordings; a source whose terms you have read.

## Conduct

ye courteous and assume good faith. Do not post personal information about anyone. Harassment, and public accusations
of people or companies (including about licences), are not tolerated; use the private routes. The owner may close
issues, lock threads and block accounts without notice.
