# What a lawyer must decide before anything new is published

**DRAFT - NOT LEGALLY REVIEWED.** Sources were read on 2026-12-11 through a page reader that summarises; check wording
against the official text. "Not read" means the point rests on general knowledge only.

## A. Blocking

1. **Product liability.** The new [ProdHaftG](https://www.gesetze-im-internet.de/prodhaftg_2026/) (BGBl. 2026 I
   Nr. 321, implementing [Directive (EU) 2024/2853](https://eur-lex.europa.eu/eli/dir/2024/2853/oj), which applies to
   products placed on the market after 9 December 2026) treats software as a product
   ([section 2](https://www.gesetze-im-internet.de/prodhaftg_2026/__2.html)). It excepts only **free and open-source**
   software developed or supplied outside a business activity. A personal-use licence is **not** open source, so that
   exception is gone. Liability still needs supply "in the course of a business activity", paid or free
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
4. **Protectability and what is being licensed** (OWNERSHIP.md). *Decide:* wording of clause 1.3; what may be promised
   to a buyer or exclusive licensee (warranty of title is risky); whether an exclusive deal is realistic.
5. **MIT boundary.** Code up to `8e7b8e3` stays MIT, and later files contain much of it. *Decide:* clause 2.1; how to
   mark the boundary; that anyone may continue the MIT version commercially.

## B. The licence text (German standard business terms)

6. The licence is a pre-formulated term: sections [305](https://www.gesetze-im-internet.de/bgb/__305.html) to 310 BGB.
   Inclusion needs notice and a reasonable chance to read; surprising or ambiguous clauses count against the drafter
   ([305c](https://www.gesetze-im-internet.de/bgb/__305c.html)); unfair or unclear ones are void
   ([307](https://www.gesetze-im-internet.de/bgb/__307.html)). A void clause is replaced by statute, not narrowed.
7. **Liability (clause 8).** [309 no. 7](https://www.gesetze-im-internet.de/bgb/__309.html) forbids excluding liability
   for injury and gross negligence; intent cannot be waived ([276 (3)](https://www.gesetze-im-internet.de/bgb/__276.html)).
   The draft copies the donor's standard ([521](https://www.gesetze-im-internet.de/bgb/__521.html),
   [524](https://www.gesetze-im-internet.de/bgb/__524.html); 523 not read). *Decide:* gift, loan or licence of its own
   kind, and whether the limit holds in standard terms. Consumer digital-product rules
   ([327 ff.](https://www.gesetze-im-internet.de/bgb/__327.html)) need a price or personal data; Rolekeel takes neither.
8. **Statutory exceptions (clause 5).** [69d](https://www.gesetze-im-internet.de/urhg/__69d.html),
   [69e](https://www.gesetze-im-internet.de/urhg/__69e.html), [69g (2)](https://www.gesetze-im-internet.de/urhg/__69g.html).
9. **German version.** Needed in practice for German consumers: the whole licence, and the installer page. Decide which
   language prevails; an English-only term may be held not transparent. No rule requiring German was read.
10. **Choice of law** (clause 11.2): Rome I Article 6 for consumers abroad (not read). The draft has no court clause.
11. **Grant and scope** ([31 UrhG](https://www.gesetze-im-internet.de/urhg/__31.html): unnamed uses are read narrowly).
    Section 33 UrhG, protection of earlier licensees on a sale (not read).
12. **Microsoft code** (clause 9). The Python distribution's licence text requires end users to agree to protective
    terms. Check clause 9 against Microsoft's Visual C++ and Windows SDK terms (not read).
13. **Third-party notices.** Check completeness, in particular liblzma, libffi and the pywebview parts
    (`WebBrowserInterop*.dll`, `pywebview-android.jar`), and the CC BY 4.0 link in place of its full text.
14. **Contributions.** The grant in `CONTRIBUTING.md` needs a signed form. German copyright cannot be assigned, only
    licensed ([29 UrhG](https://www.gesetze-im-internet.de/urhg/__29.html)).
15. **Provider duties for a public page or download:** imprint
    ([5 DDG](https://www.gesetze-im-internet.de/ddg/__5.html): business-like services), privacy notice, postal address.
16. **Other:** tax and trade registration once money or donations are taken; student residence permit conditions on
    self-employment before any commercial licensing; trade mark search for "Rolekeel"; GitHub's terms on what others may
    do with a public repository (not read); job source terms, see `docs/SOURCES.md` (Arbeitnow is still open).

## C. Owner decisions (not legal questions first)

- Keep clause 3.4 (free sharing of unchanged copies)?
- May a person help a friend or relative without payment? May universities or non-profit career services use it?
- Modified versions: private only (draft), or may they be shared without charge?
- Is searching for one's own freelance work included (draft: yes)?

## Existing models compared

| Model | Why not used as it is |
|---|---|
| [PolyForm Noncommercial 1.0.0](https://polyformproject.org/licenses/noncommercial/1.0.0) | allows organisations such as charities and public bodies, and redistribution and changes; "noncommercial" leaves a salaried job search unclear |
| [PolyForm Strict](https://polyformproject.org/licenses) | noncommercial use only, no distribution or changes; same gap |
| PolyForm Internal Use, Small Business, Shield, Perimeter | allow business use the owner does not want to allow |
| MIT (earlier versions) | allows resale |

PolyForm's list shows no "personal use" licence. The draft is its own text and does not use the PolyForm name. A lawyer
may prefer adapting a reviewed model.
