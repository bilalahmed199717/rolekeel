# Licence evaluation for work after the MIT boundary

**DRAFT - NOT LEGALLY REVIEWED. Not legal advice.** Prepared 2026-12-11. Nothing here is in force.

How to read the marks: **[V]** verified against a primary text read on 2026-12-11 (URL given); **[I]** my interpretation,
for a lawyer to confirm; **[Q]** open question or owner decision; **[N]** not read, general knowledge only.

## 1. The owner's intent (as given)

1. Rolekeel stays public, source-available, community-supported, free for individual job seekers worldwide.
2. Free for an individual's personal job search, **including earning a salary** from the job found.
3. No recruitment-agency or other commercial use; no resale, no paid hosting, no white-labelling.
4. Commercial licensing (or acquisition) stays possible for the owner.
5. Code up to commit `8e7b8e3` and `v0.1.0` stays MIT; the boundary must never be misrepresented.
6. No licence keys, activation, DRM, accounts or telemetry.

## 2. Sources

- PolyForm Noncommercial License 1.0.0, primary text read from the project's repository, tag 1.0.0:
  <https://raw.githubusercontent.com/polyformproject/polyform-licenses/1.0.0/PolyForm-Noncommercial-1.0.0.md>
  (canonical page <https://polyformproject.org/licenses/noncommercial/1.0.0>). **[V]** The text is stored unchanged in
  `src/rolekeel/legal/POLYFORM-NONCOMMERCIAL-1.0.0.txt` (sha-256 `c0ea4a89...fabbe5`).
- SPDX lists the identifier `PolyForm-Noncommercial-1.0.0` <https://spdx.org/licenses/PolyForm-Noncommercial-1.0.0.html>
  **[V]**. That page did not state OSI or FSF status; that it is not OSI-approved is **[I/N]**.
- The earlier custom draft (now `docs/legal/alternatives/CUSTOM-PERSONAL-USE-DRAFT-v0.1.txt`).
- GitHub Terms of Service, section D <https://docs.github.com/en/site-policy/github-terms/github-terms-of-service> **[V]**
  (read through a page reader that summarises; check the wording).

## 3. PolyForm Noncommercial 1.0.0, clause by clause against the intent

| PolyForm clause (wording summarised from the text) | Against the intent | Mark |
|---|---|---|
| **Acceptance**: you must agree to the terms as obligations and conditions to all licences. | Fine. Matches "no accounts": acceptance is by use, nothing is enforced technically. | V / I |
| **Copyright License**: do everything that would infringe copyright "for any permitted purpose"; distribute and change only as the next two clauses say. | Fine. Everything turns on what a "permitted purpose" is. | V |
| **Distribution License**: licence to distribute copies, including with permitted changes. | Allows free redistribution by anyone for permitted purposes. Acceptable for a community project; it also lets a forker give copies away. Owner may want to narrow (decision 4 in section 7). | V / Q |
| **Notices**: pass on the terms or their URL and every plain-text line beginning `Required Notice:`. | Fine. A `Required Notice:` line was added to the draft. | V |
| **Changes and New Works License**: licence to change and make new works for any permitted purpose. | Allows free forks and derived free tools. Not a conflict with "community supported"; it conflicts with a wish to forbid all derived distribution (the custom draft forbade it). | V / Q |
| **Patent License**: licensor grants a patent licence for claims he can license. | Harmless (no patents known); note it exists. | V / I |
| **Noncommercial Purposes**: "Any noncommercial purpose is a permitted purpose." The term is **not defined**. | The key gap. Whether an individual's search for a paid job is "noncommercial" is not answered by the text. | V (text) / I (effect) |
| **Personal Uses**: personal use for research, experiment, testing for the benefit of public knowledge, personal study, private entertainment, hobby projects, amateur pursuits or religious observance, "without any anticipated commercial application", is a permitted purpose. | A job search is not on that list and is done in the hope of income, so this clause does not clearly cover it, and the words "anticipated commercial application" point the other way. It is helpful only as a floor. | V (text) / I |
| **Noncommercial Organizations**: use by any charitable organisation, educational institution, public research organisation, public safety or health organisation, environmental protection organisation or government institution is a permitted purpose "regardless of the source of funding or obligations resulting from the funding". | **Conflicts with the intent** as far as it lets such bodies run Rolekeel for third parties (a university career service, a charity placement scheme, a state-funded employment programme paid per placement). The owner's text says "no recruitment-agency use" without a charity exception. It does not conflict if the organisation only uses it for its own affairs. | V (text) / I |
| **Fair Use**: statutory fair-use rights are not limited. | Fine. | V |
| **No Other Rights**: no sublicensing or transfer by you; does not stop the licensor "from granting licenses to anyone else". | Matches "commercial licensing reserved" and "no resale by licensees". | V |
| **Patent Defense**: a written patent claim ends your patent licence. | Fine. | V |
| **Violations**: after written notice you have 32 days to come into compliance; otherwise all licences end immediately. | Fine and understandable. The custom draft had 30 days. | V |
| **No Liability**: "as far as the law allows", as is, no warranty, no liability "under any kind of legal claim". | Works as a base. Under German standard-terms law, liability for intent, gross negligence and injury cannot be excluded (see `OPEN_QUESTIONS.md` B7); the "as far as the law allows" wording helps but a German court may not rewrite a too-wide clause. An additional liability section was added. | V (text) / I (German law) / Q |
| **Definitions**: "your company" is used **only** in Patent Defense. | There is no company-use ban. An employee who uses Rolekeel for their own career is not caught by "your company" at all. | V |
| *(absent)* governing law, court, statutory-rights clause (69d/69e UrhG), language, version binding, third-party/Microsoft notice, MIT boundary, contributions. | Must be supplied by the additional terms. | V (absence) / I |

### Which clauses conflict, exactly

1. **Noncommercial Organizations** against "no recruitment-agency or other commercial use" (see table).
2. **Noncommercial Purposes** being undefined: a **free** service for others (a volunteer coach, a friend, a non-profit
   clinic, free hosting for neighbours) is "noncommercial" in ordinary speech, so PolyForm allows it. Whether the owner wants
   that are decisions 2 and 3 in section 7. Payment is not the test in PolyForm; the owner's list is about *kind of use*.
3. **Salary from the found job.** PolyForm neither allows nor forbids it explicitly. **[I]** A neutral reader may call a
   personal job search noncommercial (no sale, no business), but "anticipated commercial application" in Personal Uses
   and the undefined word leave real doubt, and doubt hurts the people the licence is for. A clarification is needed.
4. **Distribution / changes** are broader than the custom draft (which allowed only private changes). Not a conflict with
   intent 1 and 3, only with the earlier draft; the owner decides.
5. **German law gaps** (liability, statutory rights, consumer law, language): not PolyForm conflicts, additions.

### Minimal additional terms (implemented in `src/rolekeel/legal/LICENCE-DRAFT.txt`)

- **Own career use is a permitted purpose** and is not commercial because it leads to a salary or fees (section 3 of the draft).
- **Excluded uses** even for organisations named in PolyForm: use for others (placement, recruitment, staffing, paid
  coaching, advising people), sale/rental/paid distribution, hosting for others, white-labelling (section 4).
  Written permission from the owner lifts them.
- **Required Notice** line; changed versions marked and not presented as official (section 5).
- **Commercial licensing and transfer reserved**, earlier licensees protected (section 6).
- **Statutory rights**, liability carve-outs for German law, governing law, version binding, Microsoft and third-party
  notice, the MIT boundary, "source-available, not open source", no enforcement technology (sections 1, 7, 10-14).
- The additional terms **take precedence** on conflict (section 2.2) and PolyForm's own text is left unchanged.

## 4. Options

| Option | For | Against |
|---|---|---|
| **(a) PolyForm Noncommercial 1.0.0 verbatim + short additional terms** (recommended) | Established, widely read text, kept unchanged; the extra page says in plain words the three things the owner cares about; lawyers can review a diff of one page; Violations and "No Other Rights" already fit; no "custom legal complexity" beyond what German law needs. | Two documents; the additional terms override part of the base, which some find untidy. Not OSI open source. Needs the **organisations** point decided. A lawyer may still prefer one merged text. |
| (b) the earlier custom draft (`alternatives/`) | Exactly the owner's wording; private-change-only. | A custom text is harder to trust, to translate and to review; every ambiguity is held against the drafter under standard-terms law (section 305c BGB, see `OPEN_QUESTIONS.md` B6). Also reads as an unusual licence to contributors. |
| (c1) PolyForm Strict / Internal Use / Small Business | Established. | Strict forbids distribution and changes (no community); the others allow business use the owner excludes. **[V by `OPEN_QUESTIONS.md`, list not re-read]** |
| (c2) Prosperity Public License 3.0 or similar "noncommercial with trial" licences | Established. | Not read **[N]**; same undefined-noncommercial issue; adds a commercial trial period the owner did not ask for. |
| (c3) Functional Source / Business Source licences (delayed open source) | Established, with a clear "no competing use" clause. | They convert to an open-source licence after a period, which gives the commercial rights away later; they allow free commercial use that does not compete. Conflicts with intent 3 and 4. **[N]** |
| (c4) AGPL-3.0 plus a commercial licence | Truly open source; dual licensing is the standard way to sell exceptions. May fit the EU product rules' open-source exceptions better (see `OPEN_QUESTIONS.md` A1, A2). | Allows agencies, hosting and commercial use if the source is shared; conflicts with intent 3. |
| (c5) CC BY-NC 4.0 | Familiar. | Creative Commons advises against its licences for software **[N]**. |

**Recommendation: (a).** It is the least invented text that can express the intent; the only parts that are the owner's own
are one page of additional terms, each tied to a stated intention. Reasons for not (b): reviewability and trust. Reasons
for not (c3)/(c4): they do not forbid agency or commercial use, or they give the commercial rights up later.

## 5. What "source-available" means, and GitHub

- **Source-available is not open source.** The Open Source Definition requires, among other things, no discrimination
  against fields of endeavour and free commercial use. A noncommercial licence fails that **[N: definition not
  re-read today]**, and so does a restriction on agency use. The README, LICENSING.md and About screen therefore say
  "source-available, not open source" and the project must not use the words "open source" for work after the boundary.
  The MIT part is open source and stays so.
- **GitHub does not require an open-source licence.** Public repositories need no particular licence **[V in part]**:
  - **D.3**: the owner owns his content and must have the right to post anything he did not create and comply with its licences
    (this is why third-party notices ship). Licences given end when content is removed *unless others have forked it*.
  - **D.5**: setting a repository public gives other GitHub users a nonexclusive, worldwide licence to use, display, perform
    and reproduce it through the service (viewing and forking); broader rights can be given by adding a licence.
    **[I]** That is a platform-internal grant; it does not allow others to use the code outside GitHub beyond the repository's licence.
  - **D.6**: content someone adds to a repository that has a licence notice is licensed under the same terms
    ("inbound=outbound") unless a separate agreement (such as a contributor agreement) applies. So pull requests are
    under the repository licence by default; a CLA overrides it. (CLA and `CONTRIBUTING.md` belong to another worker.)
  - Forks made while the code was MIT stay MIT **[I]**; nothing can recall them.
- **Not verified:** how GitHub's licence detection labels this repository (it may show "Other"); whether GitHub offers a
  PolyForm template **[N]**.

## 6. Verified vs interpretation vs open (summary)

**Verified:** PolyForm text and its clause list; `Noncommercial Purposes` is undefined; `Noncommercial Organizations`
covers charities, educational institutions, public research, public safety or health, environmental protection and
government institutions "regardless of the source of funding"; "your company" appears only in Patent Defense; SPDX id
exists; GitHub D.3-D.6 as paraphrased.

**Interpretation:** whether a salaried job search is "noncommercial" (unclear, so clarified); that the additional
terms can validly narrow the organisations clause and override PolyForm on conflict; effect of GitHub D.5 outside GitHub;
that existing MIT forks stay MIT; that standard-terms law makes the liability clause the weak spot.

**Owner decisions 2026-12-12:** items 1 and 3 yes (friends and relatives; changed versions may be shared), item 2 no (institutional services need permission), address not published (see `OPEN_QUESTIONS.md` C). Remaining open for a lawyer: whether this holds against the PolyForm organisations clause.

**Open for the owner or a lawyer:**
1. May a person help a friend or relative free of charge? (draft: no, written permission; section 4.1 alternative marked.)
2. May universities or non-profit career services use it for their clients free of charge? (draft: no.)
3. Allow free sharing of **changed** versions (PolyForm default, draft follows it) or only private changes?
4. Include or exclude the "Noncommercial Organizations" permission for the organisations' own internal affairs.
5. Does a licence with an excluded-use list count as "open source" for the EU product rules? (no; see `OPEN_QUESTIONS.md` A1, A2).
6. German translation and which language prevails; court clause; address and contact for the licensor.
7. Whether a lawyer wants the base and the additional terms merged into one document.
8. Whether this fits the Anthropic consumer-terms question in `OWNERSHIP.md` (not assessed here).

## 7. Decisions list for the owner

1. Approve option (a), or choose another.
2. Free help for individuals (friends, relatives): allow or not.
3. Non-profit and educational career services: allow free use or keep excluded.
4. Changed versions: shareable free (current draft) or private only.
5. Provide postal address and contact for the licence notice.
6. Commission legal review (German software and AGB law) before the text is made effective.

Until then: no change to the MIT history, no claim that the new licence is approved, no pushes.
