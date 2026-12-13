# Contributing to Rolekeel

**Rolekeel does not accept outside code, documentation or data contributions yet.** The contributor agreement
([CLA.md](CLA.md)) is a draft, not reviewed by a lawyer and not in use, and until it is resolved the project stays closed
to outside contributions. A pull request from an outside contributor will be closed politely, without a review of its
merits; that is no judgement of your work. Forking and publishing your own clearly marked unofficial version is allowed
under the current licence ([LICENSING.md](LICENSING.md)). Nothing is merged automatically and there is no promise about
speed ([docs/MAINTAINING.md](docs/MAINTAINING.md)).

## How to take part

- **Issues are welcome:** bug reports, feature requests, job-source reports and licence questions, using the templates.
- **Questions, installation help and ideas:** [GitHub Discussions](https://github.com/bilalahmed199717/rolekeel/discussions).
- **Security problems and leaked personal data:** never a public issue. Use the private route in [SECURITY.md](SECURITY.md).
- **Licence questions, a suspected licence violation, a request for permission (organisations) or a commercial-licence
  enquiry:** the "Licence" issue template, or the private route for violations in
  [docs/LICENCE-VIOLATIONS.md](docs/LICENCE-VIOLATIONS.md). Give no confidential details in a public issue; the maintainer
  will say how to continue. No postal address or e-mail is published.

## Licence

What applies is in [LICENSE](LICENSE) and [LICENSING.md](LICENSING.md) and can differ between versions. The CLA is a draft
and is not in force.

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

## The pull request (owner only, for now)

The rest of this file describes how the owner's own changes are made and how outside contributions could work once the agreement is resolved. Do not send one yet.


Branch from `main` into a short-lived branch and open the pull request against `main` (see
[docs/MAINTAINING.md](docs/MAINTAINING.md)). Complete the template, including the
contributor statement lines (the check `Contributor statement present` fails without them). Tests, privacy scan, dependency
and file gate and secret scan should pass; a red check without an explanation is not reviewed. Expect questions: the owner may
ask for changes, rewrite part of it or decline it (fit with the project's aims, a licence problem, a rule above, limited time).
Only the owner merges, and merging promises nothing.

## Adding a language, a rule or a source

- **Your own market, no code:** `[regions]` and `[[rules]]` in `profile.toml` ([docs/CONFIGURATION.md](docs/CONFIGURATION.md)).
- **A language:** a rule pack as described in [docs/ADDING_A_LANGUAGE.md](docs/ADDING_A_LANGUAGE.md), with a corpus of rewritten requirement wordings (no employer text) like
  `tests/fixtures/german_requirements.json`. Unclear wording gives `review`, never `block`.
- **A job source:** a function returning vacancy dicts, registered in `boards.KINDS`, with the evidence from rule 6.

## Conduct

Be courteous and assume good faith. Do not post personal information about anyone. Harassment and public accusations of
people or companies (licence matters too) are not tolerated; use the private routes. The owner may close issues, lock threads
and block accounts without notice.
