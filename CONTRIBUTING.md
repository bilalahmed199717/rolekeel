# Contributing to Rolekeel

Rolekeel is a public, community-supported project with one maintainer. Every contribution is read by a person; nothing is
merged automatically and there is no promise about speed ([docs/MAINTAINING.md](docs/MAINTAINING.md)).

## How to take part

- **Feedback, bugs, ideas, job-source reports, questions:** GitHub **issues**, using the templates. This is the only
  feedback channel; GitHub Discussions are off. Open an issue before anything bigger than a typo or a one-function fix.
- **Code or documents:** a pull request from your fork, one change per request, a test with it. Fill in the template.
- **Security problems and leaked personal data:** never a public issue. Use the private route in [SECURITY.md](SECURITY.md).
- **Licence questions, a suspected licence violation, or a commercial-licence enquiry:** the "Licence" issue template, or the
  private route for violations in [docs/LICENCE-VIOLATIONS.md](docs/LICENCE-VIOLATIONS.md). Give no confidential details
  in a public issue; the maintainer will say how to continue. No postal address or e-mail is published.

## Licence and agreement

What applies is in [LICENSE](LICENSE) and [LICENSING.md](LICENSING.md) and can differ between versions: read them on the
branch you change. By submitting a pull request you accept the [Contributor Licence Agreement](CLA.md) (a **draft**, not
reviewed by a lawyer): you keep your copyright and give the owner a right of use that allows publishing your work under the
project's licence and also licensing or transferring it on other terms later. Read it before you write code.

## Set up and test

```bash
git clone https://github.com/bilalahmed199717/rolekeel
cd rolekeel
python -m venv .venv && . .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -e .
python -m unittest discover -s tests
python -I scripts/privacy_scan.py
```

Python 3.11 or newer; the core uses only the standard library. Pull requests are checked on Python 3.11 and 3.14 on Linux
and Windows ([checks](.github/workflows/pull-request-checks.yml)).

## Rules

1. **Fictional data only.** No real people, companies, e-mail addresses, phone numbers, CV or vacancy text, screenshots of a
   real workspace or machine paths, anywhere (code, tests, docs, commits, pull requests). The privacy scan is not a proof.
2. **No new runtime dependency, lock file, font, binary, archive or copied third-party code** without an issue first and the
   owner's decision; name the project, its licence and why it is needed.
3. **A test with every change.** A failing test is fixed in the code, not removed.
4. **Safeguards stay deterministic.** No model call in screening, duplicate detection, validation, tracking or approval; no
   feature that submits an application, sends a message, ticks a consent or contacts anyone on the user's behalf.
5. **Claim only what you ran.** A new assistant or integration is "experimental" until someone has run it and said how
   ([docs/ASSISTANTS.md](docs/ASSISTANTS.md)).
6. **Job sources:** only sources whose own pages allow reading by third-party programs; no logins, no way around blocks or
   robots.txt, no paid services. Add the page and the date you read it to the pull request and to
   [docs/SOURCES.md](docs/SOURCES.md). A source's data is never copied into the repository.
7. **No law you have not verified.** Never encode immigration or employment law as fact.
8. **No accounts, keys, telemetry, licence keys, activation or copy protection.** None of these will be merged.

## What you may not include

Anything you may not share (employer or client code, course or interview tasks, code under a licence that forbids this use,
text copied from a site, a book or an AI tool's output that reproduces someone else's work); personal data of any real
person, yourself included; secrets (keys, tokens, passwords, certificates, `.env` files); datasets, fonts, icons or images
copied from elsewhere unless the owner agrees first and the licence allows redistribution with attribution (bundled data is
recorded in `docs/legal/ASSESSMENT.md`); weakened safeguards, hidden network calls or anything that changes where user data goes.

## AI-assisted contributions

Allowed. Say in the pull request which tool and for what, read and understand everything you submit, and make sure it
contains no copied third-party text (CLA.md section 8). A large pull request you cannot explain may be closed.

## The pull request

Branch from the branch named in the issue (usually the development branch, not `main`). Complete the template, including the
contributor statement lines (the check `Contributor statement present` fails without them). Tests, privacy scan, dependency
and file gate and secret scan should pass; a red check without an explanation is not reviewed. Expect questions: the owner may
ask for changes, rewrite part of it or decline it (fit with the project's aims, a licence problem, a rule above, limited time).
Only the owner merges, and merging promises nothing.

## Adding a language, a rule or a source

- **Your own market, no code:** `[regions]` and `[[rules]]` in `profile.toml` ([docs/CONFIGURATION.md](docs/CONFIGURATION.md)).
- **A language:** a module in `src/rolekeel/rules/` with `LANGUAGE`, `STOPWORDS` and `reasons(text, level)`, registered in
  `rules/__init__.py`, with a corpus of rewritten requirement wordings (no employer text) like
  `tests/fixtures/german_requirements.json`. Unclear wording gives `review`, never `block`.
- **A job source:** a function returning vacancy dicts, registered in `boards.KINDS`, with the evidence from rule 6.

## Conduct

Be courteous and assume good faith. Do not post personal information about anyone. Harassment and public accusations of
people or companies (licence matters too) are not tolerated; use the private routes. The owner may close issues, lock threads
and block accounts without notice.
