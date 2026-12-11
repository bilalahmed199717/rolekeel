# Who owns Rolekeel: assessment (2026-12-11)

**DRAFT - NOT LEGALLY REVIEWED.** Written with an AI model from the sources below. It is not legal advice.

## Facts from the repository

- All 74 commits up to `d340ea8` have one author and committer: Bilal Ahmed Khanzada (GitHub no-reply address).
- No commit carries a co-author trailer. Git therefore shows **who committed**, not who or what wrote each line.
- `README.md` states that he defined requirements, designed workflow and safeguards, reviewed and directed testing,
  and that **the implementation was AI-assisted, mainly with Claude**. Rolekeel was extracted from a private tool built
  the same way.
- No outside contribution is visible. If anyone else wrote or supplied text, code or images, it is not recorded.

## Is AI-assisted code protected? Uncertain, and partly probably not

- German copyright protects only "personal intellectual creations" ([section 2 (2) UrhG](https://www.gesetze-im-internet.de/urhg/__2.html)).
  For programs the test is the author's own intellectual creation, with no quality threshold
  ([section 69a (3) UrhG](https://www.gesetze-im-internet.de/urhg/__69a.html)). Ideas and principles, including those
  behind interfaces, are not protected (section 69a (2)).
- A machine is not an author. In [AG Muenchen, 13 February 2026, 142 C 9786/25](https://www.gesetze-bayern.de/Content/Document/Y-300-Z-BECKRS-B-2026-N-1513)
  AI-generated **logos** were held not protected: human creative influence must still shape the output identifiably;
  general prompts were not enough. It is a local court, about images, read here through summaries only. Whether it is
  final was not checked.
- Likely position, with low to medium confidence: code produced from requirements and acceptance testing alone may
  have **no copyright owner**. Parts he wrote or rewrote himself, and possibly the selection and arrangement of the
  whole, may be protected. Nobody has measured which parts are which.
- Consequence: a licence can bind the people who accept it as a contract, but copyright may not stop others from using
  unprotected parts. The draft therefore licenses only what he holds and claims nothing more.
- Evidence worth keeping from now on: design notes, prompts and session records that show concrete creative choices,
  and manual edits. The git history of this public repository and the records of the earlier private tool it grew from are part of that
  evidence.
- Not covered: whether AI output reproduces third-party protected code. No code-similarity scan was run.

## The AI tool's terms (Anthropic)

Which Anthropic plan was used for which part is **not recorded in the repository**. The owner has to say.

- **Consumer terms** ([anthropic.com/legal/consumer-terms](https://www.anthropic.com/legal/consumer-terms), dated
  8 October 2025 as read on 2026-12-11; Anthropic Ireland, Irish law, for consumers in the EEA and Switzerland):
  - section 4: Anthropic assigns to the user whatever right, title and interest it has, "if any", in outputs, subject
    to compliance with the terms. It does not say that any copyright exists.
  - **section 11, "Non-commercial use only":** "You agree that you will not use our Services for any commercial or
    business purposes". It stands among the liability clauses. Whether developing software that is later licensed
    commercially or sold breaches it, and what that would do to the assignment, **needs a lawyer before any commercial
    or exclusive licensing**.
- **Commercial terms** ([anthropic.com/legal/commercial-terms](https://www.anthropic.com/legal/commercial-terms), API
  and business use): customer owns outputs; Anthropic assigns its rights, "if any"; an IP indemnity exists for paid
  use, with exclusions. It does not apply to work done under the consumer terms.
- Terms change. Save the version in force during development; only the current pages were read.

## Bundled material that is not the owner's

| Material | Origin (git log and files) | Right to use |
|---|---|---|
| `demo_data/places.txt` | built 2026-12-10 by `scripts/build_places.py` from GeoNames dumps | CC BY 4.0, attribution shipped |
| `occupations.py`, `titles.py` | word lists in code, headed "hand-written", added 2026-12-10 | written in the AI-assisted process; no external dataset found |
| `demo_data/countries.txt` | built by `scripts/build_countries.py` from Unicode CLDR via Babel | Unicode License v3, notice shipped |
| `data/links.json` | addresses and short notes of public job and register pages, checked by `scripts/check_links.py` | addresses are facts; the notes are written for this project; no third-party database copied |
| `demo_data/skills.txt` | added 2026-12-08, headed "Compiled for this project" | same |
| `assets/*`, `rolekeel.ico` | drawn by `scripts/make_assets.py` | own drawing code; images with text were rendered with fonts installed on the build computer (Segoe UI, Consolas, or fallbacks). No font file is distributed |
| App fonts | `webui/app.css` names system fonts only | nothing bundled |
| `scripts/windows/licences/*.txt` | copied licence texts | their authors' |

The name "Rolekeel" and the logo were not checked against trade mark registers.
