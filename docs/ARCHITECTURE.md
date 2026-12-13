# Architecture

![Architecture](../assets/architecture.png)

## Layout

```text
src/rolekeel/
  desktop.py      the Windows app: its own window (WebView2 through pywebview)
  lifecycle.py    nothing left running; low-memory notices
  upgrade.py      takes over data from 0.1, after a checked copy
  rollback.py     back to the previous version, program and data
  sandbox.py      which folders tests may touch
  cli.py          commands (for people and agents)
  service.py      what the window can read and change
  server.py       the window's local server (this computer only; no approve, submit or send route)
  webui/          the window's pages
  window.py       opens the window with an installed browser
  places.py       places a location line names; towns several countries share; regions
  countries.py    country names in many languages, world regions with certain and arguable members
  subdivisions.py states and provinces, as evidence for a shared town name
  authorisation.py where you may work and on what terms (citizen, permanent, visa, sponsorship, limits)
  picker.py       what the window's country, town and permission pickers ask the program
  cvgen.py        CV draft from recorded facts
  letters.py      cover letter from recorded facts
  cvimport.py     facts proposed from a CV you already have
  postings.py     a posting from pasted text, a saved page or an address
  access.py       which addresses may be requested, redirects included
  manualimport.py pasted lists from sites that forbid automated reading
  boardfinder.py  an employer's public job list, when you ask
  skills.py       skill gaps across your postings
  mail.py         read-only outcome suggestions
  schedule.py     the operating system's scheduler
  workspace.py    where your data lives; profile and vacancy loading
  schema.py       the profile and vacancy format and their checks
  location.py     residence, authorisation, sponsorship, remote restrictions
  preferences.py  wishes, exclusions and your own rules
  rules/          wording rules per language; sponsorship and restriction phrases
  screening.py    eligibility rules
  duplicates.py   history matching
  documents.py    pre-submission checks
  approvals.py    package digest, approval ledger
  tracker.py      application records
  storage.py      file lock, atomic writes
  boards.py       optional public sources
  discovery.py    lanes, source health, verification states
  shortlist.py    what to look at first, and why
  history.py      import of past applications
  analytics.py    counts from your own records
  facts.py        what you may claim
  requirements.py optional quoted checklist from a model's reply
  ai/             optional: exchange format and model connections
  demo.py         the guided demonstration
  demo_data/      fictional profile, vacancies, history, documents
tests/            standard-library unittest, fictional fixtures
```

## Principles

1. **The model is outside the decision path.** Only `ai/` knows about models. Screening, duplicates, documents,
   approvals and the tracker never import it; only the command line and the demo do.
2. **Fail closed.** Unreadable history is never "new"; unclear requirements are never "met".
3. **Plain files.** TOML and JSON you can read, diff and back up. No database, no service.
4. **No outward actions.** There is nothing to submit or send with, so there is nothing to trigger by mistake.
5. **No required runtime dependencies for the command line.** Two optional readers. The Windows installer also ships
   Python and the window libraries ([notices](../src/rolekeel/legal/THIRD_PARTY_NOTICES.txt)).

## From private system to public toolkit

Rolekeel began as a private, personal system run with Claude Code. This repository is a smaller, generalised extraction,
not a copy. What tied the original to one assistant, and what replaced it:

| Private system relied on | Here |
|---|---|
| `CLAUDE.md` rule files as the workflow | [WORKFLOW.md](WORKFLOW.md), with `AGENTS.md` for any agent |
| Claude Code skills (slash commands) | ordinary CLI commands |
| Claude Code `PreToolUse` hooks guarding browser clicks | no submission capability; approval only by review in the window or at a terminal |
| Claude browser tools filling application forms | not included: you fill and submit forms |
| Scheduled Claude Code sessions preparing applications | not included |
| Assistant connectors for e-mail and spreadsheets | not included: local JSON tracker |

The language-requirement patterns, the duplicate matching, the locked atomic writes and the package-bound approval
idea come from the original. Its Gmail sync, Google Sheet tracker and form automation are not part of Rolekeel. It has
its own scheduled daily run, CV and cover-letter drafting and read-only outcome suggestions from e-mail.
