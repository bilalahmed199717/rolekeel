# Licence evaluation for work after the MIT boundary

> **Status note, 2026-12-13:** this is the record as written before adoption. The owner has since adopted the Community
> Licence 0.4 as provisional (still not legally reviewed). What applies today is in [LICENSING](../../LICENSING.md).

**DRAFT - NOT LEGALLY REVIEWED. Not legal advice.** Prepared 2026-12-11, revised 2026-12-12 for the Rolekeel Community
Licence 0.4-draft. Nothing here is in force.

## What changed since 0.3 (owner's final policy decisions, 2026-12-12)

- **Organisations need separate written permission, also for internal use** (reverses reading (a) of 0.3 and the standard
  "Noncommercial Organizations" grant). M10 now says so; M11 no. 1 defines organisational use; M22 defines "individual" and
  "organization". The boundary: an employee or student using it only for their own job search or career, on their own device
  and account, outside any task for the organisation, is an individual and free (M8, M11).
- M6, M7: only an individual's noncommercial purposes; organisational use is carved out. M8: the clause "on time for which your
  employer pays you" is removed and replaced by the own-device, own-account boundary.
- M9: help for "friends and relatives" widened to other individuals, without payment or advantage, outside any organisation.
- M5 tightened: a shared changed version is marked unofficial and must not use the name Rolekeel, its logo or branding.
- M20: outside contributions are not accepted yet; CLA.md is a draft not in use.
- Reading (b) (help to strangers outside an organisation is no service) is kept as policy; white-labelling is not a separate
  rule (a renamed free fork is allowed, a commercial one is an Excluded Use). Both are now the owner's decisions, not open points.
- M numbers are unchanged; no modification was added or removed (still 22). The identifier is
  `LicenseRef-Rolekeel-Community-0.4-draft AND MIT`.

How to read the marks: **[V]** verified against a primary text (URL given); **[I]** my interpretation, for a lawyer to
confirm; **[Q]** open question or owner decision; **[N]** not read, general knowledge only.

## 1. The owner's intent (as given, decisions of 2026-12-12 included)

1. Rolekeel stays public, source-available, community-supported, free for individual job seekers worldwide.
2. Free for an individual's own job search, **including earning a salary** from the job found, and for unpaid help to
   other individuals (friends, relatives and others) outside any organisation.
3. Non-commercial community improvements and sharing of changed versions are allowed under the licence conditions.
4. **Any organisation's use** (company, agency, school, university, public body, charity, any institution, also internal),
   recruitment, placement and career services, resale, paid hosting and other commercial exploitation need separate written
   permission. An individual's personal use inside such a setting (own job search, own device and account) stays free.
5. Commercial licensing (or acquisition) stays possible for the owner.
6. Code up to commit `8e7b8e3` and `v0.1.0` stays MIT; the boundary must never be misrepresented. Third-party licences are kept.
7. No licence keys, activation, DRM, accounts or telemetry; no paid services.
8. **One coherent licence** without a second document that overrides the first, and every change to the standard text identified.

## 2. Sources, and what the standard text says about changing it

- PolyForm Noncommercial License 1.0.0, primary text from the project's repository, tag 1.0.0:
  <https://raw.githubusercontent.com/polyformproject/polyform-licenses/1.0.0/PolyForm-Noncommercial-1.0.0.md>
  (canonical page <https://polyformproject.org/licenses/noncommercial/1.0.0>, which returned "not found" to an automated
  fetch on 2026-12-12; the repository file was used). **[V]** Kept unchanged, byte for byte, in
  `docs/legal/reference/POLYFORM-NONCOMMERCIAL-1.0.0.md` (sha-256 `c0ea4a89...fabbe5`, checked against the upstream file on 2026-12-12).
- **Reuse and modification of the licence text, and the name.** **[V, read 2026-12-12]** The repository's `LICENSE.md`
  (<https://github.com/polyformproject/polyform-licenses/blob/1.0.0/LICENSE.md>, same wording at the default branch) is the licence of the
  licence texts. It says each contributor licenses everyone "to do everything with PolyForm licenses that would otherwise
  infringe that contributor's copyright in it" and: "If you make changes to a PolyForm license, you must remove all mention
  of "PolyForm" and polyformproject.org, as well." The README adds that the terms in `LICENSE.md` apply to the published
  texts and that the project applied (2019-04-24, US serial 88400646) to register the trade mark `POLYFORM`.
  **Consequence:** the modified text is **renamed** "Rolekeel Community Licence" and its text contains neither "PolyForm"
  nor the web address. The name appears only in this folder (this file, the reference copy, the diff, LICENSING.md), as
  provenance; whether that is enough is question 10 in `QUESTIONS_FOR_A_LAWYER.md`. **[I]** The text also still says
  nothing that suggests the PolyForm project endorses it.
- SPDX lists the identifier `PolyForm-Noncommercial-1.0.0` <https://spdx.org/licenses/PolyForm-Noncommercial-1.0.0.html>
  **[V]**. It does not apply to the modified text, which has its own identifier `LicenseRef-Rolekeel-Community-0.4-draft`.
- The earlier custom draft (`docs/legal/alternatives/CUSTOM-PERSONAL-USE-DRAFT-v0.1.txt`).
- GitHub Terms of Service, section D <https://docs.github.com/en/site-policy/github-terms/github-terms-of-service> **[V]**.

## 3. Why the standard text could not simply be kept and overridden

The first draft (0.2) kept the standard text verbatim and put "Additional Terms" on top that "prevail on conflict". That
left contradictions inside one licence: the standard text permitted every noncommercial purpose and every use by a
charity, school or public body, while the additional terms excluded placement services for the same users. The standard
text has no purpose limit on distribution, says "without any anticipated commercial application" in Personal Uses, and
leaves "noncommercial" undefined. Versions 0.3 and 0.4 remove the override and edit each affected clause in place. The 22
modifications (M1 to M22) are listed in the table at the top of the licence file, marked inline, and diffed by
`scripts/make_licence_diff.py` into `docs/legal/diff-from-polyform.txt`. The clauses in short:

| Standard clause | Treatment in 0.4 |
|---|---|
| Acceptance, Copyright License, Patent License, Fair Use, Patent Defense, Violations | **Unchanged**, word for word. Violations: 32 days to come into compliance after written notice. |
| Distribution License | **M2, M3.** Only for a permitted purpose and free of charge; each recipient gets a licence directly from the licensor (licensees cannot sublicense). |
| Notices | **M4.** The example notice of another party is deleted; the Required Notice line is at the top of the text. |
| Changes and New Works License | **M5.** Changed versions must be marked as changed and must not pose as official. |
| Noncommercial Purposes | **M6.** "Any noncommercial purpose" of an individual, but not an Excluded Use. |
| Personal Uses | **M7.** Same carve-out (organisational use included). Unchanged otherwise, including "without any anticipated commercial application", which no longer matters for a job search because Own Career Use is a separate permission (M8). |
| (new) Own Career Use, Helping Other Individuals | **M8, M9.** Own job search is permitted although a salary may follow, also for an employee or student on their own device and account; unpaid help for other individuals outside any organisation. |
| Noncommercial Organizations | **M10.** Reversed (0.4): the standard grant is replaced; every organisation needs written permission, also for its own internal use. An edit of the clause itself, not an override. |
| (new) Excluded Uses | **M11.** (1) organisational use, with the individual-in-an-organisation boundary; (2) recruitment, staffing, placement, career-advice, coaching or similar service for or on behalf of an organisation or business, or as a business; (3) selling, renting, leasing, sublicensing, or distributing for payment; (4) hosted or managed service for payment or as part of a commercial offer; other commercial exploitation. Written permission lifts them. |
| No Other Rights | **M12.** Keeps the standard sentences; adds commercial licences, transfer, a written-permission route, and protection of earlier grants. |
| No Liability | **M13, M14.** The standard sentence is kept and made subject to the liability that German law does not let a contract exclude, and the rest as for a gift. |
| Definitions | **M22.** Licensor named; "permitted purpose" is a closed list, so anything not named is not permitted. |
| (new) Statutory Rights, Your Data, What Rolekeel Does Not Do, Boundary, Third-Party and Microsoft, Contributions, Version/Law/Contact | **M15 to M21.** |

**Readings of 0.3, now decided by the owner (2026-12-12):** (a) *reversed*: an organisation may NOT use the software for its
own internal affairs without written permission; (b) *kept as policy*: an individual who helps strangers without payment and
outside any organisation or business is not in Excluded Use 2; (c) the separate white-label ban is *dropped as its own rule*
(a changed version must not pose as official or use the name, logo or branding, and commercial rebranding is an Excluded Use,
but a free, unofficial, renamed fork is allowed); (d) *kept*: any commercial use not named as permitted needs written permission.
Nothing more is asked of the owner on these.

## 4. Options

| Option | For | Against |
|---|---|---|
| **(a) One text derived from the standard noncommercial text, 22 marked modifications, renamed** (version 0.4, recommended) | Built on an established, widely read text; every difference is marked inline, tabulated and diffed by a script; no clause overrides another; lawyers review one document plus a diff. | Needs a lawyer's confirmation that renamed derivation with provenance kept outside the text meets the standard text's own condition; a modified text is no longer the familiar standard licence; not OSI open source. |
| (b) the earlier custom draft (`alternatives/`) | Exactly the owner's wording; private-change-only. | A custom text is harder to trust, to translate and to review; every ambiguity is held against the drafter under standard-terms law (section 305c BGB, see `OPEN_QUESTIONS.md` B6). Also reads as an unusual licence to contributors. |
| (c1) PolyForm Strict / Internal Use / Small Business | Established. | Strict forbids distribution and changes (no community); the others allow business use the owner excludes. **[V by `OPEN_QUESTIONS.md`, list not re-read]** |
| (c2) Prosperity Public License 3.0 or similar "noncommercial with trial" licences | Established. | Not read **[N]**; same undefined-noncommercial issue; adds a commercial trial period the owner did not ask for. |
| (c3) Functional Source / Business Source licences (delayed open source) | Established, with a clear "no competing use" clause. | They convert to an open-source licence after a period, which gives the commercial rights away later; they allow free commercial use that does not compete. Conflicts with intent 3 and 4. **[N]** |
| (c4) AGPL-3.0 plus a commercial licence | Truly open source; dual licensing is the standard way to sell exceptions. May fit the EU product rules' open-source exceptions better (see `OPEN_QUESTIONS.md` A1, A2). | Allows agencies, hosting and commercial use if the source is shared; conflicts with intent 3. |
| (c5) CC BY-NC 4.0 | Familiar. | Creative Commons advises against its licences for software **[N]**. |

**Recommendation: (a), version 0.4.** It expresses the intent in one text without a contradicting second document. The
earlier form (the standard text verbatim plus overriding additional terms, 0.2) is rejected because it contradicted
itself. Reasons for not (b): reviewability and trust. Reasons for not (c3)/(c4): they do not forbid agency or commercial
use, or they give the commercial rights up later.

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

**Interpretation:** whether a salaried job search is "noncommercial" (unclear in the standard text, so clarified in
Own Career Use); that the edited organisations clause is valid and enforceable; effect of GitHub D.5 outside GitHub;
that existing MIT forks stay MIT; that standard-terms law makes the liability clause the weak spot.

**Owner decisions 2026-12-12 (final):** individual use free worldwide; unpaid help to other individuals allowed; organisations
need written permission, also internally; changed versions may be shared non-commercially, marked unofficial; commercial use
needs written permission; outside contributions closed for now; one coherent licence with every change identified; no postal
address published.

**Open for the owner or a lawyer:** see `QUESTIONS_FOR_A_LAWYER.md`. For the owner alone: approval of the final text.

## 7. Decisions list for the owner

1. Approve option (a) version 0.4, or choose another.
2. (The four readings of section 3 are decided.)
3. Commission legal review (German software and standard-terms law) before the text is made effective.
4. Decide on a postal address only if a lawyer says an imprint is required (question 7).

Until then: no change to the MIT history, no claim that the new licence is approved, no pushes.
