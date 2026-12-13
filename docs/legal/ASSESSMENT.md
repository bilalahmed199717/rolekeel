# Legal assessment for Rolekeel's public, source-available direction

> **Status note, 2026-12-13:** this is the record as written before adoption. The owner has since adopted the Community
> Licence 0.4 as provisional (still not legally reviewed). What applies today is in [LICENSING](../../LICENSING.md).

**Prepared 2026-12-11. Not legal advice. Not reviewed by a lawyer.** It is a research record for the owner, who decides
what to do with it. Sources are the primary texts, fetched on the date above; where a text could not be read in full that
is said. Law and terms change: nothing here is a guarantee, and **nothing here says a future sale, commercial licence or
change of licence is permitted**. Whether any of it is allowed depends on facts that are listed in section 8.

**Labels.** Every statement carries one:

- **VERIFIED PROVISION**: the wording or fact was read in the primary source named, on the date above.
- **INTERPRETATION**: my reading of verified provisions. A court or authority might read them differently.
- **UNRESOLVED**: not found, not read, or genuinely open. The owner must check, or a lawyer must answer.

**Sources and how they were read.**

| Source | How read |
|---|---|
| Anthropic Consumer Terms (effective Oct 8, 2025), Commercial Terms (effective Jun 17, 2025), Usage Policy (effective Dec 8, 2026), as served at anthropic.com/legal on 2026-12-11 | page HTML downloaded and the text read |
| Claude Code "Legal and compliance" page, code.claude.com/docs/en/legal-and-compliance | page read |
| UrhG, BGB | gesetze-im-internet.de, current text on 2026-12-11 |
| ProdHaftG (new) | Bundesgesetzblatt 2026 I Nr. 321, issued 27 Oct 2026, PDF from recht.bund.de, read in full for the sections cited |
| Directive (EU) 2024/2853, Regulation (EU) 2024/2847, Directive 2009/24/EC, CJEU judgments Cofemel C-683/17 and Mio/konektra C-580/23 and C-795/23 | Official Journal and Court text via publications.europa.eu |
| U.S. Copyright Office, *Copyright and Artificial Intelligence, Part 2: Copyrightability* (January 2025) | PDF downloaded and read |
| AG Munich, 13 Feb 2026, 142 C 9786/25 | gesetze-bayern.de page downloaded and read (Leitsätze and reasons) |
| GitHub Terms of Service (effective April 27, 2026), CC BY 4.0 legal code, Developer Certificate of Origin, Apache ICLA | pages or PDFs downloaded and read |
| GeoNames page geonames.org/export | page downloaded and read |
| Repository state | read locally; the public remote was queried read-only without logging in |

Not read at all, and therefore not relied on: the old ProdHaftG of 1989, BGB sections other than 126, 126b, 305, 307, 314,
CRA Annexes III and IV, German implementing law for the CRA, the *Infopaq* and *Painer* judgments in full (cited only as
quoted in *Cofemel*), any German case on open-source licences, and the version histories of Anthropic's terms.

---

## 1. Anthropic's terms, outputs, and what follows (priority a)

### 1.1 What the texts say

1. **VERIFIED PROVISION.** The Consumer Terms apply "if you are a consumer who is resident in the European Economic Area
   or Switzerland. You are a consumer if you are acting wholly or mainly outside your trade, business, craft or profession
   in using our Services." The counterparty is Anthropic Ireland, Limited. The page is "Audience: Individual".
2. **VERIFIED PROVISION.** Section 4, "Rights and Responsibilities": "you retain any right, title, and interest that you have
   in such Inputs. Subject to your compliance with our Terms, we assign to you all our right, title, and interest (if any)
   in Outputs."
3. **VERIFIED PROVISION.** Section 11, inside "Disclaimer of warranties, limitations of liability, and indemnity", the
   paragraph "Non-commercial use only": "You agree that you will not use our Services for any commercial or business
   purposes and we and our Providers have no liability to you for any loss of profit, loss of business, business
   interruption, or loss of business opportunity." Section 2 adds that evaluation use is "for your personal,
   non-commercial use only."
4. **VERIFIED PROVISION.** Section 3 prohibits, among other things, using the Services "To develop any products or services
   that compete with our Services, including to develop or train any artificial intelligence or machine learning algorithms
   or models or resell the Services", and "to access the Services through automated or non-human means, whether through a
   bot, script, or otherwise" except through an Anthropic API key or where explicitly permitted.
5. **VERIFIED PROVISION.** Commercial Terms, section B: "Customer (a) retains all rights to its Inputs, and (b) owns its
   Outputs ... Subject to Customer's compliance with these Terms, Anthropic hereby assigns to Customer its right, title and
   interest (if any) in and to Outputs." Section D.4 forbids using the Services "to build a competing product or service".
   Section K.1 gives an IP indemnity for third-party claims against the Customer; its conditions and exclusions were **not
   read in detail** (UNRESOLVED as to what it covers).
6. **VERIFIED PROVISION.** Claude Code is governed by the Commercial Terms "for Team, Enterprise, and Claude API users" and
   by the Consumer Terms "for Free, Pro, Max, and Ultra users", and by the Usage Policy. The same page says developers
   may not "route requests through Free, Pro, Max, or Ultra plan credentials on behalf of their users" or "collect, store,
   or intermediate Claude.ai credentials or session tokens."
7. **VERIFIED PROVISION.** Usage Policy: users must not "Infringe, misappropriate, or violate the intellectual property
   rights of a third party" and must not "Use outputs to train an AI model ... without prior authorization from Anthropic".
8. **VERIFIED PROVISION.** Consumer Terms, section 2: if an account uses an employer's e-mail address it "may be linked to
   the organization's enterprise account" and the administrator may have access to Materials.

### 1.2 What follows

- **INTERPRETATION.** The assignment is of Anthropic's rights "(if any)". It does not say that copyright exists in an output
  and does not make one. It is also made "subject to your compliance with our Terms". Ownership of output as between the
  owner and Anthropic is therefore plausibly his, but whether any copyright exists is a separate question (section 2).
- **Personal development.** **INTERPRETATION.** Using a consumer plan to write a personal job-search tool for oneself is
  not an obvious "commercial or business purpose".
- **Public non-commercial distribution.** **INTERPRETATION.** Publishing free code is not obviously "commercial or business".
  **UNRESOLVED:** whether the stated aim to keep commercial rights, to negotiate commercial licences or to sell the
  project turns the whole development into business use under the plain wording of section 11. A cautious reading says
  that from the moment the work is done *in order to* commercialise it, the Consumer Terms no longer fit: the person may
  no longer be "acting wholly or mainly outside" a business, and the paragraph prohibits business purposes.
- **Future commercialisation.** **INTERPRETATION.** If the code was written under a plan governed by the Consumer Terms and
  is then commercialised, there are two exposures: a breach of section 11 (Anthropic could act against the account) and
  an argument that the assignment of whatever rights Anthropic has in outputs was conditional on compliance. Both are
  plausible risks, **UNRESOLVED** in size. Anthropic's terms say nothing that would let Anthropic claim ownership of a
  program, and no statement was found that it does.
- **Commercial Terms plans.** **INTERPRETATION.** Work done under the Commercial Terms (API key, Team, Enterprise) comes
  with an express "owns its Outputs" and an assignment, and no non-commercial restriction was found. The use restriction
  against building a competing product does not obviously touch a job-application toolkit.
- **A product that talks to a model.** **VERIFIED PROVISION** (item 6 above) and **INTERPRETATION:** Rolekeel must not offer
  any feature that takes a user's Claude subscription login or token on the user's behalf. Rolekeel's `ask` command uses
  a model server address the user supplies (SECURITY.md); that is consistent with the page, but the owner should keep it
  that way and keep documentation (docs/ASSISTANTS.md) to "the user runs their own assistant".
- **Rolekeel generating text for users.** **UNRESOLVED:** the terms of each model provider that a user chooses apply to the
  user's own use. They are not Rolekeel's terms and are not examined here.
- **UNRESOLVED:** the Anthropic terms for people outside the EEA are a different text and were not read.

### 1.3 What the owner must check himself (do not guess)

1. Which Claude plan or account **each** development session used (free, Pro, Max, Ultra, Team, Enterprise, API key), and
   the dates. Claude Code's sign-in method tells it. An employer, university or client account would change the analysis.
2. Whether the **terms version** in force on each date differs from the Oct 8, 2025 text read here (the pages offer a
   version history).
3. Whether he regards himself as a consumer for this project, and whether commercialisation was already intended when the
   code was written. This is his fact to state to a lawyer, not mine to assume.
4. Whether any agent or tool in the build chain ran under a different provider's terms.

---

## 2. Copyright in human-directed, AI-assisted work (priority b)

1. **VERIFIED PROVISION.** § 2(2) UrhG: "Werke im Sinne dieses Gesetzes sind nur persönliche geistige Schöpfungen." § 2(1)
   no. 1 names "Computerprogramme" as language works. § 69a(3) UrhG: programs are protected "wenn sie individuelle Werke
   in dem Sinne darstellen, daß sie das Ergebnis der eigenen geistigen Schöpfung ihres Urhebers sind. Zur Bestimmung ihrer
   Schutzfähigkeit sind keine anderen Kriterien, insbesondere nicht qualitative oder ästhetische, anzuwenden." Directive
   2009/24/EC, Art. 1(3), has the same sentence in English ("author's own intellectual creation").
2. **VERIFIED PROVISION.** CJEU, Mio/konektra (First Chamber, 4 December 2025), operative part 2: subject matter "which
   reflects the personality of its author as an expression of his or her free and creative choices constitutes a work";
   "Choices dictated by various constraints, particularly technical, ... are not free and creative, and nor are choices
   which, while free, do not bear the imprint of the author's personality by giving that subject matter a unique appearance."
   *Cofemel* (C-683/17), paragraphs 29 to 30: the concept of "work" is an autonomous concept of EU law with two conditions,
   an original subject matter "in the sense of being the author's own intellectual creation", and expression of that
   creation. *Infopaq* and *Painer* are the cases the Court cites for it there.
3. **VERIFIED PROVISION** (Leitsätze and reasons read). AG Munich, 13 Feb 2026, 142 C 9786/25 (AI-generated logos,
   claim dismissed), Leitsatz 3: "Der menschliche Einfluss muss den resultierenden Output jedoch hinreichend objektiv und
   eindeutig identifizierbar prägen"; Leitsatz 2: protection is "denkbar infolge menschlichen Eingriffs in KI-Ergebnisse";
   the mere choice of one AI output among several "Vorschläge" is "für sich genommen nicht ausreichend"; leaving the
   design "decision" to the AI through general, open-ended instructions is not enough even if they are numerous; a
   1,700-character prompt that the claimant "formuliert und getestet" did not suffice because time spent is no criterion
   for an own intellectual creation. It is a first-instance court (Amtsgericht). I found no higher-court decision on the point. **UNRESOLVED:** the full
   reasoning, whether it was appealed, and other German or EU decisions that point the other way (a secondary source
   reported that some 2023 and 2025 cases treated prompts as sufficient; **not verified by me**).
4. **VERIFIED PROVISION.** U.S. Copyright Office, Part 2 (January 2025), conclusions: "The use of AI tools to assist rather than stand in for human creativity does not affect the availability of
   copyright protection for the output"; copyright "protects the
   original expression in a work created by a human author, even if the work also includes AI-generated material"; it "does
   not extend to purely AI-generated material, or material where there is insufficient human control over the expressive
   elements"; and "prompts alone do not provide sufficient human control to make users of an AI system the authors of the
   output". Sufficiency "must be analyzed on a case-by-case basis". It states how US law is applied by the US Copyright Office; it is not binding on German or EU courts, though it matters
   for protection in the United States, which is relevant to a worldwide licence or a sale to a US buyer (US law was not
   otherwise examined).
5. **INTERPRETATION.** For a program written by directing an AI agent, the parts most likely to be protected are those where
   the owner made the creative choices himself: the architecture and rules he specified in detail, the selection and
   arrangement of what was kept, code he edited or wrote, and the documentation, wording corpora and data he wrote. Code
   that an agent produced from a general instruction, and which he accepted without creative choice, may have no author
   and so no copyright. This is a spectrum, not a line, and no court has drawn it for a project like this.
6. **UNRESOLVED.** How much of Rolekeel's code and text falls on which side. The repository's history shows 88 commits under
   one author name and no co-author trailers (**VERIFIED**, git log), so the history does not record which parts an AI
   wrote. The owner can reconstruct this only from his own notes and the sessions' records.
7. **INTERPRETATION, what follows.**
   - A licence can only license rights that exist. Where there is no copyright, anyone may copy that part whatever the
     licence says, and a restriction on commercial use cannot bind them through copyright law (a contract with a person who
     accepts it is another matter).
   - "Commercial rights reserved where legally possible" is therefore strongest for what the owner can show he authored,
     for the selection and structure of the whole, for the name and branding (trademark law, not examined), and for
     anything that is his by contract. It is weaker for plainly machine-written code.
   - A contributor's own AI-assisted work has the same problem. CLA.md section 8 asks for disclosure and grants rights
     "if any".
8. **Recommendation (not a legal finding).** Keep a short record of what he specified and decided at each major step (design notes, issue text, review
   comments), with dates. It is cheap and is the evidence a court would ask for.

---

## 3. The existing MIT grant and future contributions (priority c)

**Repository facts (VERIFIED, read 2026-12-11):**
- `LICENSE` at commit `8e7b8e3` is the MIT Licence, "Copyright (c) 2026 Bilal Ahmed Khanzada"; `pyproject.toml` there says
  `license = "MIT"`. The text contains no termination or revocation clause and grants the right to "use, copy, modify,
  merge, publish, distribute, sublicense, and/or sell".
- Anonymously querying the public remote shows `refs/heads/main` and tag `v0.1.0` at `1465a03`, and
  **`refs/heads/dev/v0.2.0` at `8e7b8e3`**. So 72 commits after `v0.1.0`, up to `8e7b8e3`, are publicly readable and sit
  under an MIT `LICENSE`. This agrees with `LICENSING.md`, which says everything up to `8e7b8e3` was published under MIT.
- The 15 commits after `8e7b8e3` are not on the public remote (the local `origin` push URL is set to a disabled value).
  When this was first read, `LICENSE`, `pyproject.toml`, `scripts/build_desktop.py` and `README.md` still said MIT for
  everything. **Updated on the working branch (2026-12-11):** `LICENSE` now states that MIT covers only the code up to
  `8e7b8e3`; `pyproject.toml`, `README.md`, `LICENSING.md` and the installer's licence page (the draft Rolekeel
  Community Licence 0.4-draft, one text, marked draft and not in force) say that later work is not MIT. **UNRESOLVED:** the
  built installer was not inspected; check its licence page and the About window after the build, and before anything
  is pushed.
- At the time read, the repository showed no public pull requests or issues, and its contributor list began with the owner
  (I did not count further). **UNRESOLVED:** forks and copies that third parties already hold.
- GitHub Terms of Service D.6, "Contributions Under Repository License" (**VERIFIED PROVISION**): "Whenever you add Content
  to a repository containing notice of a license, you license that Content under the same terms ... If you have a separate
  agreement to license that Content under different terms, such as a contributor license agreement, that agreement will
  supersede."

**Analysis:**
1. **INTERPRETATION.** Whoever received the MIT-licensed code (clone, fork, download) holds a right of use on MIT terms for
   the copies and versions they received. The owner, as the sole author, cannot take that back, and § 33 UrhG ("Ausschließliche
   und einfache Nutzungsrechte bleiben gegenüber später eingeräumten Nutzungsrechten wirksam. Gleiches gilt, wenn der Inhaber
   des Rechts, der das Nutzungsrecht eingeräumt hat, wechselt oder wenn er auf sein Recht verzichtet") means a later buyer of the project takes subject to it (**VERIFIED PROVISION**
   for the wording; the consequence is **INTERPRETATION**).
2. **INTERPRETATION.** The owner can stop offering the MIT licence for new versions, and can release new code under other
   terms. Because MIT lets anyone sublicense and sell, a third party could today already take everything up to
   `8e7b8e3`, improve it and commercialise it, and neither a later licence nor the CLA can prevent that for that code.
   The new licence protects only what is added after the boundary, and only if the new code is separable (a derivative
   work built on the MIT code is a combination: the MIT parts stay MIT).
3. **UNRESOLVED.** Whether German law gives the owner any way to end the MIT grant for the future (termination for good
   cause, § 314 BGB, VERIFIED text: either party may terminate a continuing obligation "aus wichtigem Grund"; recall for
   changed conviction, § 42 UrhG, VERIFIED text, which needs payment of the licensee's expenses and cannot be waived in
   advance). Neither is a practical route, and no German decision on them for public licences was read. Do not plan on
   either.
4. **INTERPRETATION.** Pull requests merged into a branch that shows an MIT `LICENSE` are MIT-licensed inbound (GitHub D.6).
   The owner would then hold no right to relicense them: only the contributor could. **Therefore the CLA (or a
   refusal of outside contributions) must be in place before the first outside contribution is merged.**
   Contributions that reach a branch already under another licence follow that licence unless a CLA supersedes it.
5. **INTERPRETATION.** There is no way to make existing MIT permissions narrower. The only protection against commercial use
   of the old code is its age: it stops at `8e7b8e3`.
6. **UNRESOLVED.** Whether anyone relied on a statement in the README or elsewhere that more than MIT was coming.

---

## 4. Product liability and the Cyber Resilience Act (priority d)

### 4.1 Product liability

1. **VERIFIED PROVISION.** Directive (EU) 2024/2853 applies "to products placed on the market or put into service after 9
   December 2026" (Art. 2(1)); "does not apply to free and open-source software that is developed or supplied outside the
   course of a commercial activity" (Art. 2(2)); defines "product" to include "software" (Art. 4(1)) and the "manufacturer"
   as a "natural or legal person" who develops, manufactures or produces a product, has one designed or manufactured, or puts their name or trademark on it (Art. 4(10)(a) to (c));
   "making available on the market" means supply "in the course of a commercial activity, whether in return for payment or
   free of charge" (Art. 4(7)); liability "is not, in relation to the injured person, limited or excluded by a contractual
   provision" (Art. 15). Damage covered (Art. 6(1)) is death or personal injury, damage to property other than
   exclusively professional property, and "destruction or corruption of data that are not used for professional purposes";
   recital 20 gives "digital files deleted from a hard drive" as the example. Recital 14 describes free and open-source software as software where "users can freely access, use, modify and
   redistribute the software", lists repositories as not by themselves making available, says that software "supplied in
   exchange for a price, or for personal data used other than exclusively for improving the security, compatibility or
   interoperability" is supplied in a commercial activity, and recital 15 puts liability for such components on the
   commercial manufacturer who integrates them.
2. **VERIFIED PROVISION.** Germany: *Gesetz zur Modernisierung des Produkthaftungsrechts und zur Änderung weiterer
   Vorschriften*, BGBl. 2026 I Nr. 321, issued 27 Oct 2026, in force 9 Dec 2026 (Article 17(1) of that law). New
   ProdHaftG § 2(1) no. 3: products include "Software mit Ausnahme von freier und Open-Source-Software, die außerhalb einer
   Geschäftstätigkeit entwickelt oder bereitgestellt wird"; § 1(1): liability to a natural person for death or injury,
   for damage to things (not exclusively professional ones) and for destroyed or damaged data "die nicht für berufliche
   Zwecke verwendet werden"; § 3: manufacturer is who develops or produces a product or has it designed or produced;
   § 6(2): "Bereitstellen auf dem Markt" is supply "im Rahmen einer Geschäftstätigkeit"; § 4(1): for a component that is
   free and open-source software developed or provided outside a business activity, the joint liability of the component
   manufacturer does not apply; § 23: for products placed on the market up to and including 8 Dec 2026 the old law continues
   to apply.
3. **INTERPRETATION.** Free supply outside any business activity is outside both regimes. That is the position of the MIT
   code and of any later code the owner gives away without any commercial activity around it.
4. **INTERPRETATION.** The wording of the exemption is "free and open-source software", and the recital's description
   presupposes that users can freely run, change **and redistribute**. A source-available licence that reserves commercial
   rights or forbids commercial redistribution may not meet that description. **UNRESOLVED.** If it does not, the exemption
   rests on the broader condition (no commercial activity) only, and the answer to "is there a commercial activity" decides
   everything.
5. **UNRESOLVED.** What counts as "commercial activity" or "Geschäftstätigkeit". Neither text defines it beyond examples (a
   price, personal data used for other purposes). Whether free distribution **plus** an announced option to license
   commercially or to sell is, from that point on, a commercial activity for the same product is open. The conservative
   assumption: once he offers commercial licences or runs a service around it, he is a manufacturer of a product made
   available in the course of a commercial activity, and each user's damage claim may be directed at him.
6. **INTERPRETATION, what changes with commercial activity.** Strict liability without fault for defective software that
   damages the data or property of natural persons (including a bug that deletes or corrupts a user's personal files, or
   security gaps, which the new rules treat as relevant to defectiveness), no contractual exclusion (Art. 15), time limits
   of three years from knowledge and a 10-year long stop (Art. 16 and 17 of the Directive; new ProdHaftG § 16 "Verjährung ... drei Jahren" and § 17 "erlischt zehn Jahre"), and
   that software updates stay the manufacturer's responsibility while he controls them. A "no warranty" paragraph in the
   licence does not cut this off. Liability insurance and product design (backups, confirmations) become relevant. The
   existing safeguards (nothing is sent or submitted without the user) help in design but are not a defence.
7. **UNRESOLVED.** Whether the new law's definition of defect or the presumptions are a practical risk for a free job-search
   tool. No claim of this kind was found; none was searched for.

### 4.2 Cyber Resilience Act

1. **VERIFIED PROVISION.** Regulation (EU) 2024/2847, Art. 2(1): applies to "products with digital elements made available
   on the market, the intended purpose or reasonably foreseeable use of which includes a direct or indirect logical or
   physical data connection to a device or network". Art. 3(22): "making available on the market" means supply "in the
   course of a commercial activity, whether in return for payment or free of charge". Art. 3(13): "manufacturer" is a "natural
   or legal person". Art. 3(14): "open-source software steward" is "a legal person, other than a manufacturer, that has
   the purpose or objective of systematically providing support on a sustained basis for the development of specific products
   with digital elements, qualifying as free and open-source software and intended for commercial activities".
2. **VERIFIED PROVISION.** Recital 15: supply in a commercial activity is characterised by a price, by a price for support
   that is more than cost recovery, "by an intention to monetise", by requiring personal data processing for other reasons, or
   by donations "exceeding the costs"; "Accepting donations without the intention of making a profit should not be
   considered to be a commercial activity." Recital 18: free and open-source software "that are not monetised by their
   manufacturers should not be considered to be a commercial activity"; "the mere presence of regular releases" does not
   make it commercial; "This Regulation does not apply to natural or legal persons who contribute with source code to
   products ... that are not under their responsibility." Recital 19: stewards get "a light-touch and tailor-made
   regulatory regime". Recital 20: hosting on open repositories "does not in itself constitute the making available on the
   market".
3. **VERIFIED PROVISION.** Art. 24: stewards must have a documented cybersecurity policy that fosters secure development
   and vulnerability handling, cooperate with market surveillance authorities, and (to the extent they are involved in
   development) report actively exploited vulnerabilities and severe incidents under Art. 14. They may not affix the CE
   marking (recital 19), and the fining provisions (Art. 64, the paragraph that lists what is excluded) exclude "any infringement of this
   Regulation by open-source software stewards". Manufacturers' fines for the core obligations reach "up to EUR 15 000 000 or ... 2,5 %" of worldwide turnover
   (Art. 64(2)).
4. **VERIFIED PROVISION.** Dates: Art. 71(2): applies from 11 December 2027, with Art. 14 (vulnerability and incident
   reporting) from 11 September 2026 (**already in force today**) and Chapter IV from 11 June 2026. Art. 69(2): products placed
   before 11 December 2027 are subject only if substantially modified; Art. 69(3): Art. 14 applies to all in-scope
   products placed before that date.
5. **INTERPRETATION.** Rolekeel connects to job sources and to a mail server and talks to a model, so it has a "data
   connection to a network" and falls in the product definition. Whether the CRA applies **to him** depends on whether it
   is "made available on the market" (a commercial activity):
   - Free, unmonetised, non-commercial supply: outside the CRA (recital 18).
   - Free supply by a natural person with an intention to monetise (commercial licences, a sale, paid support, a service
     around it): likely "made available on the market" (recital 15), and he is a **manufacturer** (natural persons
     included). Obligations: security requirements in Annex I, vulnerability handling, technical documentation, a software
     bill of materials, conformity assessment, a declaration of conformity and CE marking, reporting under Art. 14, and
     support for at least five years or the expected use period (the recitals say so; Art. 13 and Arts. 28 to 32 were
     identified by title and recitals but **not read in full**). Which class (default or important or critical, Annexes III
     and IV) is **UNRESOLVED**: those annexes were not read. If the product is in the default class, self-assessment applies.
   - He would be a **steward** only if he were a *legal person* (an association, a foundation, a company) supporting
     community-developed open-source software intended for others' commercial products. As a natural person who also
     monetises, steward status is not available to him.
   - A **buyer** of the project that is a company would be the manufacturer.
6. **UNRESOLVED.** Whether a "source-available, commercial rights reserved" licence is "free and open-source software" at all
   in recital 18's sense ("licensing ... provides for all rights to make it freely accessible, usable, modifiable and
   redistributable"). If not, the favourable treatment of non-monetised open-source software may not apply and only the
   plain "commercial activity" condition counts. Also **UNRESOLVED:** how Germany assigns market surveillance and whether it
   has adopted implementing rules (not searched).
7. **INTERPRETATION, for the steward question in the project's present form:** a one-person project is not a steward. If the
   project is later moved into an association, foundation or company, that body should check Art. 24 before it takes the
   role, and `SECURITY.md` and `docs/MAINTAINING.md` are written so that a documented vulnerability policy exists already.

---

## 5. Contributor agreements and later relicensing under German law (priority e)

**VERIFIED PROVISION, UrhG (text read):**
- § 29(1): "Das Urheberrecht ist nicht übertragbar" (except on death). § 29(2): grants of rights of use (§ 31) and agreements
  on moral rights as in § 39 are allowed. **So an "assignment" of copyright to the owner is not possible**; a right of use is.
- § 31(1), (3): a right of use can be simple or exclusive, limited by place, time or content; an exclusive right "berechtigt
  den Inhaber ... Nutzungsrechte einzuräumen". § 31(5): where types of use are not named, the purpose of the contract
  decides (*Zweckübertragung*), so the CLA lists the uses.
- § 31a(1): an agreement on **types of use not yet known** needs written form; "Der Schriftform bedarf es nicht, wenn der
  Urheber unentgeltlich ein einfaches Nutzungsrecht für jedermann einräumt." Revocable for three months after notice (§ 31a(1)).
- § 32(1), (3): the author is owed fair remuneration; a deviating agreement to the author's disadvantage cannot be invoked,
  but "Der Urheber kann aber unentgeltlich ein einfaches Nutzungsrecht für jedermann einräumen." § 32a: further
  participation; the same exception.
- § 34(1): a right of use can be transferred only with the author's consent (not to be withheld contrary to good faith);
  § 34(3): without consent in the sale of a whole business, but the author may recall if the exercise by the buyer is
  unreasonable; § 35(1): the holder of an exclusive right may grant further rights only with the author's consent.
- § 39: the licensee may not change the work unless agreed; changes the author cannot refuse in good faith are allowed.
  §§ 13 and 14: attribution and protection against distortion remain with the author.
- § 40(1): a contract to grant rights in future works that are not specified needs written form and can be terminated after
  five years (§ 40(1), (2): right to terminate cannot be waived).
- § 41 (recall for non-exercise) and § 42 (recall for changed conviction, not waivable in advance).
- § 69a(5): **§§ 32 to 32g, 36 to 36d, 40a and 41 do not apply to computer programs.** § 69b(1): where an employee writes a
  program in carrying out duties or following instructions, "so ist ausschließlich der Arbeitgeber zur Ausübung aller
  vermögensrechtlichen Befugnisse ... berechtigt, sofern nichts anderes vereinbart ist." § 43 applies the right-of-use
  rules to employees' works generally.
- § 33: see section 3.

**VERIFIED PROVISION, BGB:** § 126(1): written form needs a handwritten signature (or notarised mark). § 126b: Textform is a
legible declaration "in der die Person des Erklärenden genannt ist" on a durable medium. § 305(1): standard terms are terms
"vorformulierten ... die eine Vertragspartei (Verwender) der anderen ... stellt"; § 305(2): they become part of a contract
only if the user, at the conclusion of the contract, points them out expressly (or by a clearly visible notice where that is possible only with disproportionate difficulty) and gives the other party the chance to take note of their content in a reasonable way; § 307(1): terms are invalid if
they disadvantage the other party unreasonably, "entgegen den Geboten von Treu und Glauben", also if not clear.

**INTERPRETATION, how CLA.md follows from this:**
1. A licence of use, not an assignment (§ 29). Non-exclusive by default, with sublicensing and transfer consented to in advance
   (§§ 34, 35). **UNRESOLVED, and the most important gap:** the provisions read give the power to grant further rights of use
   to the holder of an *exclusive* right (§ 31(3); § 35(1) makes it subject to the author's consent). The text read does not
   say whether the holder of a *simple* right can sublicense on the strength of the author's advance consent alone, which
   is what the owner's aim needs. CLA.md section 3 point 9 therefore adds a direct grant from the contributor to each
   downstream recipient (ICLA-style) as a fallback, and the alternative is an exclusive right with the contributor's own
   use reserved (§ 31(3) sentence 2), which brings back recall and remuneration questions for non-code (§§ 41, 32). Which
   route is sound is the first question for a lawyer. Exclusive rights would add little for the owner's aim, and invite § 41 and fair-remuneration rules for
   non-code.
2. Per-contribution grant (not "present and future") to stay out of § 40 and its written form.
3. Known uses only, enumerated (§ 31(5)); unknown uses left out so that no written form is needed (§ 31a). Written form is
   not met by a ticked box (§ 126 requires a signature).
4. A grant given by a pull-request statement that includes the contributor's name is arguably Textform (§ 126b). Whether
   Textform or any form is *required* for the grant of ordinary known rights is, as I read § 31, no (UrhG imposes none), but
   evidence is then the question. **UNRESOLVED** for a court.
5. Moral rights: attribution through history; consent to adaptation (§ 39); distortion (§ 14) untouched. A blanket waiver of
   § 13 is not offered, because it would be doubtful.
6. For **code**, §§ 32 to 32g, 40a and 41 do not apply (§ 69a(5)). For **documents, images, wording lists and data**, they do:
   a free grant to the owner alone, with a right to commercialise, is exactly what § 32(3) does *not* allow as an exception
   (the exception covers a free simple right "für jedermann"). **UNRESOLVED:** whether a contributor of such material could
   later claim remuneration or further participation under §§ 32 and 32a, and what that would cost. CLA.md section 3 point 8
   states the uncertainty; the cautious path is to accept non-code contributions only under the public licence, or not at
   all, until a lawyer has looked.
7. Employer rights (§ 69b) are the reason CLA.md section 7 asks about employers; for students, university rules vary.
8. The CLA is a form that the owner presents to many people: **INTERPRETATION** that §§ 305 ff. BGB apply. Section 4 (what the
   public keeps, attribution) is there to keep the one-sided parts reasonable under § 307. **UNRESOLVED** whether clauses
   3.4 to 3.6 (any licence terms, sublicensing, transfer) survive that review for each type of contributor. This is the first
   question to put to a lawyer.
9. **Compared with the Apache ICLA and the DCO.** **VERIFIED PROVISION:** the ICLA grants the foundation a "perpetual,
   worldwide, non-exclusive, no-charge, royalty-free, irrevocable copyright license", for contributions "(present and
   future)", with the contributor reserving "all right, title, and interest" and the foundation promising not to use
   contributions "in a way that is contrary to the public benefit". The DCO is a sign-off that the contributor may submit under
   *the project's licence*. **INTERPRETATION:** the DCO cannot support later commercial relicensing or a sale. The ICLA's
   mechanism is close to this draft, adapted to German law (per-contribution, enumerated uses, consent to chains of
   sublicences and transfer).
10. **Relicensing consequence:** the owner can offer later versions under other terms **only for what he alone authored or
    for contributions covered by an accepted CLA**. Contributions merged earlier under inbound = outbound (section 3) remain
    only under the licence of the branch they entered.
11. **Acceptance without a service.** A ticked box and a version line in the pull request, stored by GitHub with the date and
    the account, plus a free check that the statement exists (not that it is true). **UNRESOLVED:** evidential strength
    (identity, age, editing of a description afterwards: GitHub keeps an edit history, which I did not examine).

---

## 6. Third-party components, datasets and job-source terms (priority f)

1. **GeoNames place list.** `src/rolekeel/demo_data/places.txt` states in its header: "Data: GeoNames (https://www.geonames.org),
   licensed CC BY 4.0", "Reduced to name, country, position and some spellings." (**VERIFIED**, file). geonames.org/export
   says the data is under the "cc-by licence" and asks for credit with a link (**VERIFIED PROVISION**, read through a
   summarising tool). CC BY 4.0, Section 3(a)(1): retain notices, "indicate if You modified the Licensed Material", and
   indicate the licence with its text or link; Section 2(a)(5)(B): "You may not offer or impose any additional or different
   terms or conditions on ... the Licensed Material if doing so restricts exercise of the Licensed Rights by any recipient";
   Section 4: the licence also covers sui generis database rights (all **VERIFIED PROVISION**, legal code read).
   **INTERPRETATION:** a licence for the repository, including a non-commercial or personal-use one, **cannot restrict
   the GeoNames data or the reduced list derived from it**; the repository's licence text must say that third-party data
   keeps its own licence (`LICENSING.md` says "Third-party components keep their own licences", **VERIFIED**). Commercial
   use and redistribution of the data are allowed under CC BY 4.0 with attribution, so a later sale is not blocked by it.
   Observations: the header carries the attribution and the link, which meets what I read; the installer's licence folder
   `scripts/windows/licences/` has **no** GeoNames notice (only runtime libraries), and the wheel and installer ship the list.
   **UNRESOLVED:** whether the header alone satisfies attribution where only the program is distributed (add a line to the
   licence page of the installer).
2. **Fonts and icons.** **VERIFIED:** no font file is bundled. The window's CSS names system fonts only (`system-ui`,
   `Segoe UI`, `Roboto`, `Consolas` and similar as fallbacks) and the page icon is an empty data URL. The program icon
   `rolekeel.ico` is drawn at build time by `make_icon` in `scripts/build_desktop.py` from the mark in `scripts/make_assets.py`.
   The logos and banner images in `assets/` are rendered by `scripts/make_assets.py` with Pillow using whatever of
   `segoeui.ttf`, `DejaVuSans.ttf`, `Arial.ttf`, `consola.ttf` is on the machine (**VERIFIED**, code). **UNRESOLVED:** the
   terms under which text rendered in those system fonts may be used in published images (Microsoft and Arial fonts); the
   DejaVu fonts have their own free licence. Replace the text in the images with a freely licensed font if in doubt.
3. **Windows installer.** `scripts/build_desktop.py` copies `LICENSE`, the licence of the Python interpreter, and a licence
   text for each named package (pywebview, pythonnet, clr-loader, bottle, proxy-tools, typing-extensions, cffi, and others)
   and refuses to build "without it" (**VERIFIED**, code lines 73 to 91). `scripts/windows/licences/` holds Expat, libffi,
   liblzma, libmpdec, the WebView2 SDK, OpenSSL (Apache-2.0) and proxy_tools (MIT). **UNRESOLVED:** the build output was not
   inspected; the bundled-library list was not checked against what PyInstaller actually includes on the next build; the
   Microsoft WebView2 *runtime* is not bundled (the installer only checks for it) but the SDK loader is, and its licence
   file is present. The installer licence page and the file-version resource must change when the licence changes.
4. **Python dependencies.** `dependencies = []`; optional `pypdf` and `phonenumbers` (`pyproject.toml`, **VERIFIED**). Their
   licences were not re-checked in this session. The gate check in CI makes any new dependency a conscious decision.
5. **Job-source terms** are recorded in `docs/SOURCES.md` as read on 2026-12-10 and 2026-12-11 (**VERIFIED** that this is
   what that file says; **I did not re-fetch any provider page**). The file itself says that these are not legal advice and
   that Rolekeel's own licence "grants nothing over the data of any source". What follows for commercialisation:
   - Tier A sources (open licences: JobTech CC0, Teaching Vacancies OGL v3.0) allow commercial use with the stated credit.
   - Tier B: Jobicy and Himalayas say commercial use is allowed with credit and links (Himalayas: not to pass jobs to other
     boards); **Arbeitnow requires an agreed fee for commercial use** and a link back, and its website licence is
     "personal and non-commercial".
   - Tier C (Greenhouse, Lever, Ashby, Personio, Recruitee, Workable, Teamtailor feed): the pages read say **nothing**
     on third-party or commercial use ("not said" is not permission).
   - **INTERPRETATION:** the user, not Rolekeel, makes these requests from their own computer, which is how the file frames
     it. A commercial Rolekeel (a company shipping it, or a service that fetches on behalf of users) may be a different
     case. Before any sale or commercial licence, each source's terms must be re-read and Arbeitnow stays off.
6. **Data of users and models.** Rolekeel stores a person's CV data locally and may send selected fields to a model server
   the user names (SECURITY.md). **UNRESOLVED:** data-protection (GDPR) roles if Rolekeel is ever offered as a service or
   hosted by the owner or a buyer; none arise while it only runs on the user's computer, which I treat as **INTERPRETATION**.

---

## 7. What nobody can promise

- **Never claimed:** that a future sale is permissible, that a commercial licence can be added to already-published MIT
  code, that AI-assisted code is protected, or that a free licence avoids product liability.
- Two plausible outcomes: (a) the owner remains non-commercial, nothing is sold, no CRA or product-liability duties arise,
  and the MIT code stays MIT; (b) he commercialises, becomes a manufacturer, needs Commercial-Terms provenance for the AI
  work, a clean contributor record, a security process and insurance. Everything in the repository (CLA, SECURITY, CI
  checks, this file) is built so that (b) remains possible.

---

## 8. What the owner must check himself

1. Which Anthropic plans and accounts were used for each stretch of development, on which dates (section 1.3). Keep proof.
2. Whether any part was written for or under an employer, university, client or scholarship that has rights in it.
3. Whether any code or text in the repository was copied or closely adapted from elsewhere (an AI tool may have reproduced
   it). A licence-scanning tool such as `pip-licenses` or a code-similarity search could be run by him; I have not done it.
4. Whether anyone other than he has contributed anything to `8e7b8e3` and earlier, including by e-mail or in chat. The git
   history shows one author name.
5. Which licence files and notices will change (`LICENSE`, `LICENSING.md`, README, `pyproject.toml`, the installer's
   "LegalCopyright" string and licence page), and that **no push** happens until they agree.
6. Whether to accept contributions before a lawyer has read `CLA.md`; the safe default is to accept none, or only trivial
   fixes, until then.
7. The `docs/SOURCES.md` pages, if he commercialises.
8. The GitHub settings in `docs/MAINTAINING.md`.
9. Insurance and a business form (self-employment registration, small-business rules, taxes) **if** he starts any commercial
   activity. Not examined here.
10. Whether he is subject to any rule of his residence permit, university or employer on commercial activity. Not examined
    here.

## 9. Questions that would justify paid legal advice

1. **Before any commercial step or any outside contribution:** can the holder of a simple right of use sublicense and transfer it
   on advance consent (§§ 31, 34, 35 UrhG), or is an exclusive right or a direct grant needed; are the CLA's grants (3.4 to 3.6) valid as standard terms
   under §§ 305 ff. BGB, for German and for foreign contributors; is a pull-request statement enough; do §§ 32 and 32a UrhG
   undermine it for documents, images and data?
2. Can later code be licensed under a source-available non-commercial licence while MIT code remains public, and how should
   the boundary (`8e7b8e3`) be documented to avoid confusion or claims of misleading licensing?
3. Does a source-available, commercial-rights-reserved licence count as "free and open-source software" for the exemptions in
   the new product liability regime and the CRA, and when does free distribution with a sale option become a "commercial
   activity"?
4. Whether and when he would be a CRA manufacturer, which product class applies, and what a sale would require (the buyer
   as manufacturer; transfer of vulnerability handling).
5. Whether his use of the Anthropic consumer plan (if that is what was used) for a project meant to be commercialised
   conflicts with section 11 and the "subject to your compliance" condition, and whether a retroactive fix exists (for
   example, re-implementing key parts, or documenting independent human authorship).
6. How much of the code is protected given the AI-assisted process, and how to document it.
7. Trademark protection for the name and logo (no search was made).
8. Any step toward an actual sale: due diligence, warranties about authorship and about contributors.
