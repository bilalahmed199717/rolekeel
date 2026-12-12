# Changelog

## Unreleased

Documentation only; no change to the software.

- README: the release candidate 0.2.0rc1 of the Windows app is announced (not yet downloadable); the published command-line version 0.1.0 is described below it. `docs/STATUS.md`, `ROADMAP.md`, `KNOWN_LIMITATIONS.md` and the first screenshot updated to the release candidate.
- Added `docs/STATUS.md`, `docs/ROADMAP.md`, `docs/KNOWN_LIMITATIONS.md` and `docs/FEEDBACK.md`, and a status note in the README that separates the published MIT-licensed versions from later, unpublished work on v0.2.0.
- Added screenshots of the upcoming, unreleased Windows app, on fictional data, in `docs/screenshots/`.
- Added `docs/DOCUMENTATION-LICENCE.md`: the new documentation and screenshots are offered under CC BY-NC 4.0; the software stays under MIT.
- `CONTRIBUTING.md`: issues are welcome; pull requests are not being accepted for now.
- Refreshed `docs/STATUS.md`, `docs/ROADMAP.md` and `docs/KNOWN_LIMITATIONS.md` to match the current local build; added issue forms for bug reports and feature requests under `.github/ISSUE_TEMPLATE/`.

## 0.1.0 (2026-12-07)

First public version: a small core extracted and generalised from a private personal system.

### What it does

- Configurable for different countries: residence, work authorisation, sponsorship, relocation, remote restrictions,
  arrangements, employment and contract types, hours, salary, exclusions, own regions and own rules
- Screens vacancies against those facts: English and German requirement wording, other languages as `REVIEW`,
  experience, qualifications and skills
- Detects duplicates against everything recorded in its tracker
- Checks text documents for contact details, unfinished placeholders and terms you must not claim
- Records a human approval bound to the exact package; one approval records one submission
- Keeps a local JSON tracker with locked, atomic writes
- Optionally takes advice from a model through a copy-and-paste prompt, Ollama or an OpenAI-compatible endpoint
- Optionally imports vacancies from public Greenhouse and Lever boards or your own JSON list
- Runs a demo on fictional data with no account, AI service or network

### Know before you use it

- It never submits an application or sends a message.
- It knows no country's law. `ELIGIBLE` is not a legal statement.
- Data is stored locally by default. A remote AI model you enable, or a web assistant you paste into, receives
  selected profile facts and the vacancy.
- Tested on Windows 11 with Python 3.11 and 3.14. On Linux and macOS only the automated checks have run (CI).
- ChatGPT, Gemini, hosted APIs, Codex, Gemini CLI and Claude Code support is experimental.
- See "Known limitations" in the README.
