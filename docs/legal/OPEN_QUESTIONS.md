# What a lawyer must decide before anything new is published

> **Status note, 2026-12-13:** this is the record as written before adoption. The owner has since adopted the Community
> Licence 0.4 as provisional (still not legally reviewed). What applies today is in [LICENSING](../../LICENSING.md).

**DRAFT - NOT LEGALLY REVIEWED.** Sources were read on 2026-12-11 through a page reader that summarises; check wording
against the official text. "Not read" means the point rests on general knowledge only.

**What is drafted.** Rolekeel stays public and source-available. Code up to commit `8e7b8e3` and `v0.1.0` stays MIT. Later
work is proposed under the Rolekeel Community Licence 0.4-draft (`src/rolekeel/legal/COMMUNITY-LICENCE-0.4-DRAFT.txt`), one text
derived from a standard noncommercial licence with 22 marked modifications, with a Contributor Licence Agreement draft
(`CLA.md`). None of it is legally reviewed or in force. No private repository is planned. This file is the long list; the
one-page list to hand to a lawyer is `QUESTIONS_FOR_A_LAWYER.md`. Clause names below mean sections of the licence text.

## A. Blocking

1. **Product liability.** The new [ProdHaftG](https://www.gesetze-im-internet.de/prodhaftg_2026/) (BGBl. 2026 I
   Nr. 321, implementing [Directive (EU) 2024/2853](https://eur-lex.europa.eu/eli/dir/2024/2853/oj), which applies to
   products placed on the market after 9 December 2026) treats software as a product
   ([section 2](https://www.gesetze-im-internet.de/prodhaftg_2026/__2.html)). It excepts only **free and open-source**
   software developed or supplied outside a business activity. A noncommercial, source-available licence is **not** open source, so that
   exception is gone, and a public repository makes the supply more visible. Liability still needs supply "in the course of a business activity", paid or free
   ([section 6](https://www.gesetze-im-internet.de/prodhaftg_2026/__6.html)); it cannot be limited by contract
   ([section 18](https://www.gesetze-im-internet.de/prodhaftg_2026/__18.html)). *Decide:* is free distribution by a
   private person who reserves commercial licensing a business activity? Is loss of job-seeker data "not used for
   professional purposes" (covered under section 1)? Insurance? Transitional rule (section 23, not read).
2. **Cyber Resilience Act** ([Regulation (EU) 2024/2847](https://eur-lex.europa.eu/eli/reg/2024/2847/oj)). It applies
   to products supplied in a commercial activity, free of charge included (Article 3(22)); recital 15 names an
   "intention to monetise" among the signs. Vulnerability and incident reporting (Article 14) **has applied since
   11 September 2026**, the rest applies from 11 December 2027. Its open-source provisions need a licence granting all
   rights (Article 3(48)), which this draft does not. *Decide:* is Rolekeel in scope now, or once anything is sold?
3. **Anthropic consumer terms, section 11, "Non-commercial use only"** (see [OWNERSHIP.md](OWNERSHIP.md)). *Decide:*
   may software built under a consumer plan be commercially licensed or sold? Which plan was used?
4. **Protectability and what is being licensed** (OWNERSHIP.md). *Decide:* wording of section Boundary and Earlier Versions; what may be promised
   to a buyer or exclusive licensee (warranty of title is risky); whether an exclusive deal is realistic.
5. **MIT boundary.** Code up to `8e7b8e3` stays MIT, and later files contain much of it. *Decide:* the section Boundary and Earlier Versions; how to
   mark the boundary (file headers, `LICENSING.md`); that anyone may continue the MIT version commercially.

## B. The licence text (German standard business terms)

6. The licence is a pre-formulated term: sections [305](https://www.gesetze-im-internet.de/bgb/__305.html) to 310 BGB.
   Inclusion needs notice and a reasonable chance to read; surprising or ambiguous clauses count against the drafter
   ([305c](https://www.gesetze-im-internet.de/bgb/__305c.html)); unfair or unclear ones are void
   ([307](https://www.gesetze-im-internet.de/bgb/__307.html)). A void clause is replaced by statute, not narrowed.
7. **Liability (sections No Liability, M13 and M14).** [309 no. 7](https://www.gesetze-im-internet.de/bgb/__309.html) forbids excluding liability
   for injury and gross negligence; intent cannot be waived ([276 (3)](https://www.gesetze-im-internet.de/bgb/__276.html)).
   The draft copies the donor's standard ([521](https://www.gesetze-im-internet.de/bgb/__521.html),
   [524](https://www.gesetze-im-internet.de/bgb/__524.html); 523 not read). *Decide:* gift, loan or licence of its own
   kind, and whether the limit holds in standard terms. Consumer digital-product rules
   ([327 ff.](https://www.gesetze-im-internet.de/bgb/__327.html)) need a price or personal data; Rolekeel takes neither.
8. **Statutory exceptions (section Statutory Rights).** [69d](https://www.gesetze-im-internet.de/urhg/__69d.html),
   [69e](https://www.gesetze-im-internet.de/urhg/__69e.html), [69g (2)](https://www.gesetze-im-internet.de/urhg/__69g.html).
9. **German version.** Needed in practice for German consumers: the whole licence, and the installer page. Decide which
   language prevails; an English-only term may be held not transparent. No rule requiring German was read.
10. **Choice of law** (section This Version, Law and Contact): Rome I Article 6 for consumers abroad (not read). The draft has no court clause.
11. **Grant and scope** ([31 UrhG](https://www.gesetze-im-internet.de/urhg/__31.html): unnamed uses are read narrowly).
    Section 33 UrhG, protection of earlier licensees on a sale (not read).
12. **Microsoft code** (section Third-Party Components and Microsoft Code). The Python distribution's licence text requires end users to agree to protective
    terms. Check that section against Microsoft's Visual C++ and Windows SDK terms (not read).
13. **Third-party notices.** Check completeness, in particular liblzma, libffi and the pywebview parts
    (`WebBrowserInterop*.dll`, `pywebview-android.jar`), and the CC BY 4.0 link in place of its full text (GeoNames). The Unicode CLDR notice (Unicode License v3) is included in full.
14. **Contributions.** `CLA.md` is a draft (`0.1-draft`), not reviewed and not adopted; how acceptance is recorded is
    open. German copyright cannot be assigned, only licensed ([29 UrhG](https://www.gesetze-im-internet.de/urhg/__29.html)).
15. **Provider duties for a public page or download:** imprint
    ([5 DDG](https://www.gesetze-im-internet.de/ddg/__5.html): business-like services), privacy notice, postal address.
16. **Other:** tax and trade registration once money or donations are taken; student residence permit conditions on
    self-employment before any commercial licensing; trade mark search for "Rolekeel"; GitHub's terms on what others may
    do with a public repository (D.6 read for the CLA, the rest not read); job source terms, see `docs/SOURCES.md` (Arbeitnow is still open).

## C. Owner decisions (final, 2026-12-12; licence 0.4-draft)

- Individual personal use stays free worldwide. Unpaid help to other individuals, outside any organisation: allowed (Helping Other Individuals, M9).
- **Organisational use needs separate written permission, also for an organisation's own internal use** (Excluded Uses 1, M11; the standard "Noncommercial Organizations" grant is replaced, M10). An employee or student using it only for their own job search, on their own device and account, outside any task for the organisation, is an individual and is free (M8, M11).
- Non-commercial community improvements and sharing of changed versions: allowed, marked as unofficial versions without the official name, logo or branding (M2, M3, M5).
- Placement and career services, resale, paid hosting and other commercial exploitation: written permission (Excluded Uses, M11).
- Outside contributions are closed until the contribution agreement is resolved; CLA.md stays a draft not in use (M20, CONTRIBUTING.md).
- Searching for one's own freelance work is included (Own Career Use, M8).
- Postal address: not published. The draft names the project's GitHub pages as the contact for notices. Section 5 DDG
  (read 2026-12-12 at gesetze-im-internet.de) requires name, address and e-mail for "geschaeftsmaessige, in der Regel
  gegen Entgelt angebotene digitale Dienste". Interpretation, not advice: a free, non-commercial project page is
  probably outside it, but a landing page, downloads site or any offer of commercial licences probably is inside it,
  and then a postal address and e-mail are required. Decide before such a page goes up.

## Existing models compared

| Model | Position |
|---|---|
| [PolyForm Noncommercial 1.0.0](https://polyformproject.org/licenses/noncommercial/1.0.0) | **Used as the base, modified and renamed** (the standard text requires removing its name from a changed text; see `LICENCE-EVALUATION.md` section 2). It leaves a salaried job search unclear and lets institutions use it freely, so those clauses are edited |
| [PolyForm Strict](https://polyformproject.org/licenses) | no distribution or changes; same gap; not used |
| PolyForm Internal Use, Small Business, Shield, Perimeter | allow business use the owner does not want to allow |
| MIT (earlier versions) | allows resale; stays for the code up to `8e7b8e3` |
| Earlier custom personal-use text | kept for comparison in `docs/legal/alternatives/`; superseded, not in force |

A lawyer may prefer a different reviewed model; `LICENCE-EVALUATION.md` gives the reasoning and the other options.
