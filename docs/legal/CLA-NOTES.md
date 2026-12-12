# Notes on CLA.md (not part of the agreement)

Moved out of `CLA.md` on 2026-12-12 so that the agreement itself stays short. DRAFT, not legally reviewed, not in force; not legal advice.

### How this compares with the usual alternatives

| | Apache ICLA | Developer Certificate of Origin (DCO) | This draft |
|---|---|---|---|
| What it is | A signed licence of copyright and patents to a foundation, per contributor (ICLA text read 2026-12-11) | A short statement, "Signed-off-by" on each commit, that you have the right to submit under the project's licence ([developercertificate.org](https://developercertificate.org/)) | A licence of use to one owner, per contribution |
| Rights received | Perpetual, worldwide, non-exclusive, irrevocable copyright and patent licence with the right to sublicense; you keep your rights | Only the right to distribute under the licence **the project has**; no right to relicense | Like the ICLA, plus consent in advance to transfer and chains of sublicences (sections 34, 35 UrhG), and an enumerated list of uses (section 31(5) UrhG) |
| Relicensing | Yes, under the foundation's rules; the ICLA says the foundation will not use contributions "contrary to the public benefit" | No | Yes, under any terms, balanced by section 4 |
| Signature | Signed form, sent to a secretary | A line in each commit | A ticked box and a version line in the pull request |
| Fit with the owner's aim | Built for a non-profit foundation | Cannot support later commercial licensing or sale | Aimed at it, subject to the open questions in the assessment |

The ICLA is a licence, not an assignment, and so is this draft: under section 29(1) UrhG the copyright itself cannot be
transferred during a lifetime, so a US-style "assignment" would be at best re-read as a right of use and at worst invalid
in parts. The ICLA's per-contribution reach is also narrower than "present and future" (section 40 UrhG).

### How acceptance works without a paid service or a CLA bot

1. `.github/PULL_REQUEST_TEMPLATE.md` carries the statement, the version line and the name line.
2. A free check in `.github/workflows/pull-request-checks.yml` (the script `.github/scripts/check_cla.py`) fails the pull
   request when the box is not ticked, the version is not the current one or the name is empty. It runs the check from the
   base branch, so the pull request cannot change it.
3. The owner reads every pull request before merging, so the checks are a reminder, not the control.
4. The pull request description is stored by GitHub with a date and the account that wrote it. That is the evidence.

**What this does not prove.** It proves that an account ticked a box on a date. It does not prove who sat at the keyboard,
that the person is of age, or that the employer has agreed. Whether a ticked box in a pull request is enough to make this
agreement binding under German law, and whether the standard-terms rules of the BGB (section 305 ff.: the owner is the
one who "presents" the terms, section 305(1) BGB) limit clauses such as 3.4 to 3.6, are **open questions for a lawyer**.
The owner should also decide whether to refuse contributions above a small size until a signed version exists.

### Choices made in the draft that the owner may change

- **Non-exclusive** is the default because an exclusive right needs more (and invites recall rights and remuneration
  claims). Whether sublicensable, transferable non-exclusive rights reach the owner's aim in full is **not settled**:
  the statute text read speaks of sublicensing by the holder of an exclusive right (sections 31(3), 35 UrhG). Section 3
  point 9 is a fallback, and this is the first question for a lawyer.
- Unknown types of use are **left out** so that no written form is needed (section 31a UrhG).
- **Section 4** is a deliberate counterweight: a one-sided licence that lets the owner do anything is more exposed under
  the standard-terms rules, and contributors are more willing to join when they know what stays public.
