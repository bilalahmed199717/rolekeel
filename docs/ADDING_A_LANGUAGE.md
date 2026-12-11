# Adding a language to Rolekeel's requirement reader

A language is one data file. No code is needed.

1. Copy `src/rolekeel/rules/lang/packs/fr.py` to `<code>.py` (the ISO 639-1 code, for example `tr.py`).
2. Replace every value with the words of your language. The file holds one dictionary, `DATA`.
3. Run `python -m unittest discover -s tests -p "test_language_packs.py"`. The test loads every pack, checks that
   it is complete, and runs the `examples` you wrote. Nothing in the test file has to change.
4. Add your code to `BUILT_IN` in `rules/lang/__init__.py` (a fallback for the packaged app; packs are also found automatically).

All values are regular-expression fragments or word lists and are matched without regard to case. A fragment
must not use capture groups. Words are matched as whole words. Where your language inflects, end a stem with `\w*`.

## Keys

| Key | Holds |
|---|---|
| `code`, `name` | the code and the English name |
| `stopwords` | at least 15 very common words; they decide which language a sentence is in |
| `languages` | the name of each language as your language writes it (`english`, `german`, `french`, ...) |
| `level_words` | words for a level: `native`, `c1`, `b2`, `b1`, `a2` (for example "fluent" is `c1`) |
| `years` | `unit` (year words), `experience` (the word), `numbers` (number words to digits), `to` (range word) |
| `minimum`, `several`, `no_experience`, `age` | "at least", "several years of", "no experience needed", age statements to ignore |
| `required`, `wished` | wording that makes a line mandatory or only preferred |
| `candidate`, `about_us` | "you have ...", and the openers of a company description (ignored) |
| `or_words`, `similar`, `other_route`, `any_field` | "or", "or equivalent", "equivalent experience", "any field" |
| `headings` | section headings per section: `requirements`, `preferred`, `tasks`, `benefits`, `about` |
| `degrees` | list of `(pattern, ISCED level)`; add `"weak"` as a third item for a generic phrase such as "degree in" |
| `study_words`, `completed`, `enrolment`, `or_graduate` | words around study and current students |
| `fields` | field of study to words; the keys are fixed: computing, business, engineering, mathematics and science, psychology, marketing and communication, law, social sciences, languages and humanities, design, health |
| `hours`, `internship`, `shifts`, `not_a_duty` | hours per week pattern (groups `low`, `high`), shift and weekend words, and wording that is not a duty |
| `driving`, `not_asked`, `forklift` | the driving licence word, "no ... needed", forklift licence |
| `registers`, `checks` | professional registration `(pattern, field)`; checks such as a criminal-record certificate |
| `register_words`, `attestation` (optional) | words that make a regulator's name a registration in your language, and words for attesting or legalising a degree (`homologación`); acronyms such as NMC, DHA, OSCE, NR-10 and driving licence names of every country are shared and live in `rules/regulators.py` |
| `authorisation` | right to work, work permit, residence permit wording |
| `lives`, `area` | "living in", and the words that introduce a field of work (`intro`, `filler`) |
| `guard` | plain words (not patterns): `function`, `verbs`, `generic`. An experience area made of these is never shown |
| `examples` | at least 6 `{"text": ..., "expect": [...]}` entries; each is run by the test |

ISCED levels: 8 doctorate, 7 master, 6 bachelor, 5 short-cycle, 4 vocational, 3 school. A qualification that
no pattern knows is read as unknown, never as missing.

## A test template

Each example states what the reader must find. `expect` entries use `type` (`experience_years`, `degree_level`,
`study_field`, `licence`, `hours`, `enrolment`, `experience_area`), plus any of `mandatory`, `years`, `level`
(`bachelor`, `master`, `doctorate`), `fields`, `name`, `class`, `low`, `high`, `duty`:

    {"text": "Requirements\n- At least 3 years of experience in accounting",
     "expect": [{"type": "experience_years", "mandatory": True, "years": 3}]}

Write examples that mix mandatory and preferred wording, one negative case (something that is not a duty),
and one inflected form. When you add a posting to `tests/fixtures/requirements/dev.json`, label it by hand
first, then run `python scripts/eval_requirements.py tests/fixtures/requirements/dev.json --verbose`.
Never tune a pack against `heldout.json`.
