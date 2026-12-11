# Contributing

Issues are welcome.

## Rights in contributions (draft, not legally reviewed)

Rolekeel is no longer offered under the MIT Licence for new work (see [LICENSING.md](LICENSING.md)). **A pull request
is not merged until its author has agreed to a written rights grant.** The intended terms, still to be reviewed by a
lawyer:

- you keep your copyright;
- you grant Bilal Ahmed Khanzada a worldwide, perpetual, irrevocable, royalty-free, transferable and sublicensable
  right to use, change and distribute your contribution for every purpose and under any terms, including commercial and
  exclusive ones;
- you confirm that you wrote it, or may grant these rights (including your employer's permission where needed), and
  you say which AI tools produced parts of it.

Opening a pull request does not by itself agree to this. Please open an issue before writing code.

## Setup

```bash
git clone https://github.com/bilalahmed199717/rolekeel
cd rolekeel
python -m venv .venv
. .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -e .
python -m unittest discover -s tests
python scripts/privacy_scan.py
```

## Rules

1. **No real data.** Fictional people, companies and contact details only, in code, tests, docs and screenshots.
2. **No new runtime dependency** without an issue first. The core is standard library only.
3. **A test with every change.** A failing test is fixed in the code, not removed.
4. **Safeguards stay deterministic.** No model call in screening, duplicate detection, validation, tracking or
   approval, and no feature that submits or sends on the user's behalf.
5. **Claim only what you ran.** A new assistant or integration is listed as experimental until someone has run it
   and said how (see [docs/ASSISTANTS.md](docs/ASSISTANTS.md)).

## Adding a language, a rule or a source

- **Your own market, no code:** `[regions]` and `[[rules]]` in `profile.toml` (docs/CONFIGURATION.md).
- **A language:** a module in `src/rolekeel/rules/` with `LANGUAGE`, `STOPWORDS` and `reasons(text, level)`, registered
  in `rules/__init__.py`, with a corpus of real requirement wordings (rewritten, no employer text) like
  `tests/fixtures/german_requirements.json`. Unclear wording must give `review`, never `block`.
- **A job source:** a function returning vacancy dicts, registered in `boards.KINDS`. Only sources whose terms allow
  it; no logins, scraping around blocks or paid services.
- **Never** encode immigration or employment law you have not verified; leave it to the user's configuration.

Good first contributions: running the guides with Codex, Gemini CLI or a hosted API and reporting the result; a
wording module for another language; more requirement wordings.
