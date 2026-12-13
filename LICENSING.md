# Licensing status (provisional, not legally reviewed)

Rolekeel stays public and source-available. It is free for individual job seekers worldwide; organisations need the owner's written permission, and the owner reserves commercial rights.
This is **source-available, not open source**: the post-boundary terms limit who may use it and for what.

## What applies to what

| Part | Licence |
|---|---|
| Everything up to and including commit `8e7b8e3` and release `v0.1.0` | **MIT** (`LICENSE`, `src/rolekeel/legal/MIT-earlier-versions.txt`). Those permissions stand and are not withdrawn. |
| Work added after `8e7b8e3` (from release candidate `v0.2.0-rc1`) | The **Rolekeel Community Licence 0.4 (provisional)**, one text (`src/rolekeel/legal/COMMUNITY-LICENCE-0.4.txt`, also shown on the installer's licence page). It is **not MIT**. The owner adopted it on 2026-12-13. **A lawyer has not reviewed it and how far it can be enforced is uncertain.** |
| Third-party components and data | Their own licences (`src/rolekeel/legal/THIRD_PARTY_NOTICES.txt`). |

## The licence in short

- Free, worldwide, for an individual's own job search and career (a salary from the job you find is fine), and for unpaid help to other individuals (friends, relatives and others) outside any organisation.
- **Organisations need written permission, also for their own internal use**: a company, agency, school, university, public body, charity or any other institution. The boundary, in plain words: an employee or student who searches for their own next job at home, on their own device and account, outside any task for the organisation, is an individual using Rolekeel personally and is free; a careers office or employer that runs Rolekeel for its students or staff is not, without permission.
- Free to study, change and share for non-commercial purposes; a changed version must say it is an unofficial, changed version, not use the name or logo of the project and not pose as the official one.
- Written permission also needed for recruitment, staffing, placement or career services, resale, paid or commercial hosting and any other commercial exploitation.
- Commercial licences stay possible as a separate agreement. No account, key, activation, DRM or telemetry.
- Outside code, documentation and data contributions are **not accepted yet** (see CONTRIBUTING.md). Issues are welcome.

## What "provisional" means

The owner has adopted the text for this release candidate and for the work that follows it, and accepts that it has not been professionally reviewed and that its enforceability is uncertain (open questions: `docs/legal/QUESTIONS_FOR_A_LAWYER.md`). A later version may come with other terms; the terms of a version you have already received stay as they are. Anything beyond the licence, for example use by an organisation, is a separate written agreement. The statement of intent about personal use that stood here before the licence was adopted is replaced by the licence itself.

## Where the text comes from

The licence is **one self-contained text**. It is derived from a published standard noncommercial licence text (PolyForm
Noncommercial License 1.0.0) with 22 marked modifications (what changed since 0.3: `docs/legal/LICENCE-EVALUATION.md`). That standard text requires anyone who changes it to remove its
name and web address, so the licence text does not carry them and does not describe itself as that licence. Provenance is
kept outside the licence: the unmodified copy in `docs/legal/reference/`, the generated diff
`docs/legal/diff-from-polyform.txt` (made by `scripts/make_licence_diff.py`; every change is also marked inline in the licence
text and listed in its table), and the reasoning in `docs/legal/LICENCE-EVALUATION.md`. Questions for a lawyer:
`docs/legal/QUESTIONS_FOR_A_LAWYER.md`. Ownership: `docs/legal/OWNERSHIP.md`. Components: `docs/legal/sbom/SBOM.md`. The
earlier custom draft is kept for comparison in `docs/legal/alternatives/`.

Nothing in the product checks, activates or reports any licence: no key, account, DRM or telemetry.

## Headers for new source files (policy)

Old files are not edited to add headers. A file **added after `8e7b8e3`** starts with these two lines (comment syntax of the language):

```
Rolekeel - Copyright (c) 2026 Bilal Ahmed Khanzada. Licence: Rolekeel Community Licence 0.4 (provisional, not legally reviewed), not MIT. See LICENSING.md.
SPDX-License-Identifier: LicenseRef-Rolekeel-Community-0.4
```

If the owner adopts a different licence later, the identifier and the text change in one step. Third-party files keep their own header.

Copyright (c) 2026 Bilal Ahmed Khanzada, for the parts of the work in which copyright exists and is held by him.
