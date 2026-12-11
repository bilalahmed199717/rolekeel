"""Five fictional people in different markets. Every case runs the same code: only profile and vacancy differ."""
import json
import tomllib
import unittest

from helpers import REPO, WorkspaceCase

from rolekeel import approvals, boards, discovery, duplicates, screening, storage, tracker
from rolekeel.ai import assessment
from rolekeel.schema import check_profile, check_vacancy
from rolekeel.workspace import FICTIONAL_NAMES, Workspace, WorkspaceError

PROFILES = REPO / "examples" / "profiles"


def persona(name):
    data = tomllib.loads((PROFILES / f"{name}.toml").read_text(encoding="utf-8"))
    check_profile(data)
    return data


def job(**fields):
    base = {"company": "Example Co", "title": "Specialist",
            "description": "You will work with our team and you are good with people."}
    return {**base, **fields}


WORLD = {"arrangement": "remote", "remote_countries": ["worldwide"]}

# persona -> [(expected decision, a few words of the deciding reason, vacancy)]
CASES = {
    "student-in-germany": [
        ("ELIGIBLE", "", job(country="NL", **WORLD, contract_type="employee", employment_type="part-time")
         | {"remote_countries": ["DE", "NL"]}),
        ("ELIGIBLE", "", job(country="DE", arrangement="onsite", employment_type="working-student", hours_per_week=18)),
        ("REVIEW", "outside your range", job(country="DE", arrangement="onsite", hours_per_week=40)),
        ("BLOCKED", "not offered", job(country="US", arrangement="onsite", sponsorship="not_offered")),
        ("REVIEW", "check your A2", job(country="DE", description="German is required for this role.")),
    ],
    "remote-from-pakistan": [
        ("ELIGIBLE", "", job(country="US", contract_type="contractor", **WORLD)),
        ("ELIGIBLE", "", job(country="PK", arrangement="hybrid", employment_type="full-time")),
        ("ELIGIBLE", "", job(country="AE", arrangement="remote", remote_countries=["south-asia"])),
        ("BLOCKED", "will not relocate", job(country="US", arrangement="remote", remote_countries=["US", "CA"])),
        ("REVIEW", "from which countries", job(country="US", arrangement="remote")),
        ("REVIEW", "EMEA", job(country="GB", arrangement="remote", remote_countries=["EMEA"])),
        ("BLOCKED", "will not relocate", job(country="DE", arrangement="onsite")),
        ("REVIEW", "does not confirm work authorisation for DE", job(country="DE")),
        ("REVIEW", "below your minimum",
         job(country="PK", salary={"max": 150000, "currency": "PKR", "period": "month"})),
        ("ELIGIBLE", "", job(country="PK", salary={"max": 900, "currency": "USD", "period": "month"})),
    ],
    "professional-in-united-states": [
        ("ELIGIBLE", "", job(country="US", arrangement="hybrid", hours_per_week=[38, 40],
                             required_qualifications=["PMP"])),
        ("BLOCKED", "excluded this employer", job(company="Redstone Debt Recovery LLC", country="US")),
        ("BLOCKED", "excluded the industry", job(country="US", industry="Online gambling")),
        ("BLOCKED", "title", job(country="US", title="Regional Sales Manager")),
        ("BLOCKED", "do not hold a clearance",
         job(country="US", description="An active security clearance is required for this position.")),
        ("REVIEW", "restricts who may apply",
         job(country="CA", description="Open to Canadian citizens only, and you will work with our team.")),
        ("REVIEW", "qualifications", job(country="US", required_qualifications=["CPA"])),
        ("BLOCKED", "will not relocate", job(country="MX", arrangement="onsite")),
        ("REVIEW", "target countries", job(country="MX")),
    ],
    "relocation-with-sponsorship": [
        ("REVIEW", "offers it", job(country="CA", description="Visa sponsorship is available for this role.")),
        ("REVIEW", "does not clearly say", job(country="AU", arrangement="onsite")),
        ("BLOCKED", "not offered",
         job(country="NL", description="We are unable to offer visa sponsorship for this position.")),
        ("BLOCKED", "not offered",
         job(country="AE", description="Applicants must be authorised to work without sponsorship.")),
        ("ELIGIBLE", "", job(country="US", **WORLD)),
        ("REVIEW", "does not confirm work authorisation for US",
         job(country="US", description="We do not sponsor work visas.")),
        ("REVIEW", "have to move",
         job(country="CA", arrangement="remote", remote_countries=["CA"])),
    ],
    "multilingual-several-countries": [
        ("ELIGIBLE", "", job(country="PT", arrangement="onsite", required_languages={"portuguese": "b2"})),
        ("ELIGIBLE", "", job(country="IE", arrangement="remote", remote_countries=["EU"])),
        ("REVIEW", "French appears to be required",
         job(country="FR", description="You are fluent in French and you will work with our customers.")),
        ("BLOCKED", "A2", job(country="JP", sponsorship="offered", required_languages={"japanese": "b2"})),
        ("BLOCKED", "German C1 is required", job(country="DE", required_languages={"german": "c1"})),
        # French has a language pack now (rules/lang): the posting is read, so this checks a language that has none
        ("REVIEW", "appears to be in Turkish",
         job(country="TR", description="Müşterilere yardımcı olmak için ekibimize katılacak bir kişi arıyoruz. "
                                       "Modern araçlarla çalışma deneyimi ve ekip ile çalışma bu iş için olarak gerekli.")),
        ("REVIEW", "Cjk script", job(country="JP", sponsorship="offered",
                                     description="カスタマーサポート担当者を募集しています。日本語での対応が必要です。経験者歓迎。")),
    ],
}


class Personas(unittest.TestCase):
    def test_every_example_profile_is_valid_and_fictional(self):
        paths = sorted(PROFILES.glob("*.toml"))
        self.assertEqual(sorted(p.stem for p in paths), sorted(CASES))
        for path in paths:
            data = persona(path.stem)
            self.assertIn(data["name"], FICTIONAL_NAMES)
            self.assertTrue(data["contact"]["email"].endswith("@example.com"))

    def test_decisions_across_markets(self):
        for name, cases in CASES.items():
            profile = persona(name)
            for expected, words, vacancy in cases:
                check_vacancy(vacancy)
                result = screening.assess(vacancy, profile)
                shown = "; ".join(f"[{s}] {t}" for s, t in result["reasons"])
                with self.subTest(person=name, words=words, country=vacancy.get("country")):
                    self.assertEqual(result["decision"], expected, shown)
                    self.assertIn(words.lower(), shown.lower())

    def test_each_person_can_get_every_decision_somewhere(self):
        for name, cases in CASES.items():
            with self.subTest(person=name):
                self.assertEqual({c[0] for c in cases}, {"ELIGIBLE", "REVIEW", "BLOCKED"})


class UnknownFacts(unittest.TestCase):
    BLANK = {"name": "Your Name", "languages": {}, "location": {}}

    def test_a_blank_profile_blocks_nothing_and_clears_nothing(self):
        for vacancy in (job(country="BR"), job(country="DE", description="Fluent German is required."),
                        job(**WORLD), job(required_languages={"thai": "b1"})):
            self.assertEqual(screening.assess(vacancy, self.BLANK)["decision"], "REVIEW")

    def test_residence_never_implies_permission_to_work(self):
        profile = {"location": {"country": "KE"}, "languages": {"english": "c1"}}
        for vacancy in (job(country="KE"), job(country="KE", **WORLD)):
            self.assertEqual(screening.assess(vacancy, profile)["decision"], "REVIEW")

    def test_group_codes_are_never_expanded_by_the_program(self):
        profile = {"location": {"country": "FR"}, "work_authorisation": ["FR"], "languages": {"english": "c1"}}
        vacancy = job(arrangement="remote", remote_countries=["EU"])
        self.assertEqual(screening.assess(vacancy, profile)["decision"], "REVIEW")
        profile["regions"] = {"eu": ["FR"]}
        self.assertEqual(screening.assess(vacancy, profile)["decision"], "ELIGIBLE")

    def test_a_permit_with_conditions_is_always_checked_by_a_person(self):
        profile = {**persona("student-in-germany"), "authorisation_conditions": {"DE": "limited hours"}}
        for vacancy in (job(country="DE"), job(country="NL", arrangement="remote", remote_countries=["DE"])):
            result = screening.assess(vacancy, profile)
            self.assertEqual(result["decision"], "REVIEW")
            self.assertIn("limited hours", str(result["reasons"]))

    def test_uk_and_gb_are_the_same_place(self):
        profile = {"work_authorisation": ["UK"], "languages": {"english": "native"}}
        self.assertEqual(screening.assess(job(country="GB"), profile)["decision"], "ELIGIBLE")

    def test_a_country_must_be_a_code(self):
        for wrong in ("Nigeria", "UAE", "EU"):
            with self.assertRaises(WorkspaceError):
                check_vacancy(job(country=wrong))

    def test_sponsoring_an_event_is_not_visa_wording(self):
        profile = {"needs_sponsorship": ["US"], "languages": {"english": "c1"}}
        result = screening.assess(job(country="US", description="We do not sponsor sports events."), profile)
        self.assertEqual(result["decision"], "REVIEW")


class Mistakes(unittest.TestCase):
    def test_profile_mistakes_are_errors(self):
        for wrong in ({"work_authorisation": ["Germany"]}, {"work_authorisation": ["EU"]},
                      {"work_authorisation": ["US"], "needs_sponsorship": ["US"]},
                      {"location": {"countri": "PK"}}, {"location": {"relocate": "never"}},
                      {"search": {"arrangements": ["wfh"]}}, {"search": {"countries": ["nordics"]}},
                      {"contact": {"skills": ["SQL"]}}, {"salary": {"minimum": 10}},
                      {"languages": {"englsh": "c1"}}, {"exclude": {"employer": ["X"]}},
                      {"rules": [{"decision": "block"}]}, {"need_sponsorship": ["US"]}):
            with self.subTest(wrong=wrong), self.assertRaises(WorkspaceError):
                check_profile(wrong)

    def test_vacancy_mistakes_are_errors(self):
        for wrong in ({"remote_country": ["US"]}, {"sponsorhip": "offered"}, {"sponsorship": "no"},
                      {"arrangement": "wfh"}, {"salary": "50k"}, {"hours_per_week": "full"},
                      {"required_languages": ["french"]}):
            with self.subTest(wrong=wrong), self.assertRaises(WorkspaceError):
                check_vacancy(wrong)


class FoundByReview(unittest.TestCase):
    """Each wording or setting here once gave the wrong result."""

    ME = {"work_authorisation": ["AE"], "years_experience": 0, "languages": {"english": "b1"}}

    def decide(self, text, profile=None):
        text = "You will work with our team and help our customers. " + text
        return screening.assess(job(country="AE", description=text), profile or self.ME)["decision"]

    def test_a_requirement_is_not_cancelled_by_a_plus_or_a_no_elsewhere(self):
        self.assertEqual(self.decide("Native English speaker required, no exceptions."), "BLOCKED")
        self.assertEqual(self.decide("Fluent English is required and Spanish is a plus."), "REVIEW")
        self.assertEqual(self.decide("French is required, and experience with Excel is a plus."), "REVIEW")

    def test_nationality_limits(self):
        for text in ("This role is open to UAE Nationals only.", "Applicants must hold UAE citizenship.",
                     "Only Nigerian citizens may apply.", "Japanese nationality is required.",
                     "You must be a United States citizen."):
            with self.subTest(text=text):
                self.assertEqual(self.decide(text), "REVIEW")

    def test_other_language_demands(self):
        for text in ("You must be fluent in both English and Arabic.", "You are bilingual in English and French.",
                     "Spanish speakers only.", "Fluent Igbo is required.", "Le bilinguisme français-anglais est exigé.",
                     "日本語ネイティブレベル必須。"):
            with self.subTest(text=text):
                self.assertEqual(self.decide(text, {**self.ME, "languages": {"english": "c2"}}), "REVIEW")
        short = job(country="AE", description="Procuramos analista de dados. Inglês fluente obrigatório.")
        self.assertEqual(screening.assess(short, self.ME)["decision"], "REVIEW")

    def test_a_country_adjective_is_not_a_language(self):
        for text in ("Occasional travel to our German office is required.", "Our customers include German banks."):
            with self.subTest(text=text):
                self.assertEqual(self.decide(text), "ELIGIBLE")
        # it is still experience your profile does not show: a question about that, none about the language
        self.assertEqual(self.decide("Experience with the German market is essential."), "REVIEW")

    def test_offered_sponsorship_is_not_read_as_refused(self):
        profile = {"needs_sponsorship": ["JP"], "languages": {"english": "c1"}}
        for text in ("If you are not yet authorised to work in Japan, we will sponsor your work permit.",
                     "We can sponsor visas for candidates who are not currently in Japan."):
            with self.subTest(text=text):
                self.assertEqual(screening.assess(job(country="JP", description=text), profile)["decision"], "REVIEW")
        refused = job(country="JP", description="Visa sponsorship is not available for this role.")
        self.assertEqual(screening.assess(refused, profile)["decision"], "BLOCKED")

    def test_native_or_fluent_and_missing_english(self):
        self.assertEqual(self.decide("English: native or fluent.", {**self.ME, "languages": {"english": "c2"}}),
                         "ELIGIBLE")
        self.assertEqual(self.decide("Fluent English is required.", {**self.ME, "languages": {"arabic": "native"}}),
                         "BLOCKED")

    def test_language_names_have_aliases(self):
        self.assertNotEqual(self.decide("Fluent German is required.", {**self.ME, "languages": {"deutsch": "c1"}}),
                            "BLOCKED")
        vacancy = job(country="AE", required_languages={"filipino": "c1"})
        result = screening.assess(vacancy, {**self.ME, "languages": {"tagalog": "native", "english": "c1"}})
        self.assertEqual(result["decision"], "ELIGIBLE")

    def test_experience_wording(self):
        for text, expected in (("5+ years in data analytics required.", "REVIEW"),
                               ("Experience required: 8 years.", "REVIEW"),
                               ("You must be at least 18 years old.", "ELIGIBLE"),
                               ("Must be 18+ years old.", "ELIGIBLE"),
                               ("Our firm has 25 years of experience.", "ELIGIBLE")):
            with self.subTest(text=text):
                self.assertEqual(self.decide(text), expected)

    def test_excluding_one_word_does_not_block_a_longer_name(self):
        profile = {**self.ME, "exclude": {"employers": ["Emirates"]}}
        result = screening.assess(job(company="Emirates NBD", country="AE"), profile)
        self.assertEqual(result["decision"], "REVIEW")

    def test_invented_entries_are_errors(self):
        for check, wrong in ((check_vacancy, {"languages": {"french": "c1"}}), (check_vacancy, {"skills_required": []}),
                             (check_profile, {"exclusions": {"employers": ["Acme"]}}),
                             (check_profile, {"contact": {"phone": 2348010000000}})):
            with self.subTest(wrong=wrong), self.assertRaises(WorkspaceError):
                check(wrong)


class FoundBySecondReview(unittest.TestCase):
    def decide(self, text, languages, **profile):
        me = {"work_authorisation": ["AE"], "years_experience": 5, "languages": languages, **profile}
        text = "You will work with our team and help our customers. " + text
        return screening.assess(job(country="AE", description=text), me)["decision"]

    def test_either_or_and_not_required_never_block(self):
        for text in ("Fluent English or Portuguese.", "You must be fluent in English or Portuguese.",
                     "Fluent English is not a requirement.", "Fluent English is not mandatory.",
                     "You don't need to be fluent in English.", "Fluent English, while helpful, is not required."):
            with self.subTest(text=text):
                self.assertNotEqual(self.decide(text, {"portuguese": "native"}), "BLOCKED")

    def test_emphatic_demands_are_not_cleared(self):
        for text in ("Fluent English is not optional.", "No exceptions: fluent English is required.",
                     "Without fluent English you will not be considered.",
                     "Native or bilingual English proficiency is required."):
            with self.subTest(text=text):
                self.assertNotEqual(self.decide(text, {"english": "b1"}), "ELIGIBLE")

    def test_more_language_and_nationality_wording(self):
        for text in ("Applicants must be Filipino citizens.", "Candidates must be Japanese nationals.",
                     "This position is reserved for Saudi nationals.", "Open to Nigerian citizens.",
                     "You have to be a Brazilian citizen.", "An active TS/SCI clearance is required.",
                     "We require bilingualism in French and English.", "Japanese: native level.",
                     "Languages: French (fluent), English.", "Arabic is a prerequisite.", "French is compulsory.",
                     "Fluent French is not just a plus, it is required.",
                     "Fluent communication with German customers in their native language is required."):
            with self.subTest(text=text):
                self.assertEqual(self.decide(text, {"english": "c2"}), "REVIEW")

    def test_country_words_neither_block_nor_flag(self):
        for text in ("A good German work ethic is expected.", "Good German engineering standards guide our work.",
                     "You do not need to be a citizen."):
            with self.subTest(text=text):
                self.assertEqual(self.decide(text, {"english": "c2"}), "ELIGIBLE")
        # knowledge your profile does not list is a question about the knowledge, never about a citizenship
        result = screening.assess({"title": "Analyst", "description": "Must have knowledge of Nigerian national tax "
                                   "rules.", "arrangement": "remote", "remote_countries": ["worldwide"]},
                                  {"location": {"country": "NG"}, "work_authorisation": ["NG"],
                                   "languages": {"english": "c2"}})
        self.assertEqual([r["type"] for r in result["requirements"]], ["skill"])
        # required experience your profile does not show is a question about the experience, never about a language
        for text in ("Experience with German GAAP is required.", "Strong German automotive experience is required.",
                     "You must have experience working with national banks."):
            with self.subTest(text=text):
                self.assertEqual(self.decide(text, {"english": "c2"}), "REVIEW")

    def test_sponsorship_direction(self):
        profile = {"needs_sponsorship": ["CA"], "languages": {"english": "c1"}}
        for text, expected in (("No visa? No problem: we sponsor work permits.", "REVIEW"),
                               ("Not only do we sponsor visas, we also pay relocation.", "REVIEW"),
                               ("Visa sponsorship will not be provided for this role.", "BLOCKED")):
            with self.subTest(text=text):
                self.assertEqual(screening.assess(job(country="CA", description=text), profile)["decision"], expected)

    def test_a_language_named_with_a_country(self):
        vacancy = job(country="AE", required_languages={"Brazilian Portuguese": "c1"})
        profile = {"work_authorisation": ["AE"], "languages": {"portuguese": "native", "english": "c1"}}
        self.assertEqual(screening.assess(vacancy, profile)["decision"], "ELIGIBLE")

    def test_links_and_company_forms(self):
        for a, b in (("apply?ref=12", "apply?ref=47"), ("apply?ref=AB", "apply?ref=CD"),
                     ("careers#job-12", "careers#job-47"), ("careers#chef", "careers#analyst")):
            old = {"company": "Acme", "title": "Data Analyst", "status": "applied", "id": "old",
                   "url": "https://jobs.example.com/" + a}
            new = {"company": "Acme", "title": "Chef", "url": "https://jobs.example.com/" + b}
            with self.subTest(a=a):
                self.assertEqual(duplicates.check(new, [old])["decision"], duplicates.NEW)
        for long, short in (("Acme S. A.", "Acme"), ("Acme Sp. z o.o.", "Acme"), ("Acme S.A. de C.V.", "Acme"),
                            ("㈜카카오", "카카오")):
            with self.subTest(name=long):
                self.assertTrue(duplicates.employer_match(long, short))


class Duplicates(unittest.TestCase):
    def decide(self, new, old):
        return duplicates.check(new, [{**old, "id": "old", "status": "applied"}])["decision"]

    def test_names_in_other_writing_systems(self):
        for company, title, place in (("株式会社サンプル", "データアナリスト", "東京"),
                                      ("ООО Пример", "Аналитик данных", "Москва"),
                                      ("شركة المثال", "محلل بيانات", "دبي"),
                                      ("नमूना कंपनी", "डेटा विश्लेषक", "पुणे")):
            with self.subTest(company=company):
                record = {"company": company, "title": title, "location": place}
                self.assertEqual(self.decide(record, record), duplicates.NEEDS_REVIEW)
                other = {**record, "company": company + " 二"}
                self.assertEqual(self.decide(record, {**other, "title": "x"}), duplicates.NEW)

    def test_company_forms_and_accents(self):
        for a, b in (("Sample Pvt. Ltd.", "Sample"), ("Exemplo Ltda", "Exemplo"), ("Muestra S.A.S.", "Muestra SAS"),
                     ("Société Exemple SARL", "Societe Exemple"), ("Voorbeeld B.V.", "Voorbeeld BV")):
            with self.subTest(a=a):
                self.assertTrue(duplicates.employer_match(a, b))

    def test_short_city_names_and_accented_spellings(self):
        record = {"company": "Acme Pty Ltd", "title": "Analyst", "location": "Goa"}
        self.assertEqual(self.decide({**record, "location": "Rio"}, record), duplicates.NEW)
        old = {**record, "location": "Göteborg"}
        self.assertEqual(self.decide({**record, "location": "Goteborg"}, old), duplicates.NEEDS_REVIEW)

    def test_routes_and_numbered_ref_parameters_tell_jobs_apart(self):
        for a, b in (("careers#/job/123", "careers#/job/456"), ("apply?ref=JR-1001", "apply?ref=JR-2002")):
            old = {"company": "Acme", "title": "Analyst", "url": "https://jobs.example.com/" + a}
            new = {"company": "Acme", "title": "Cook", "url": "https://jobs.example.com/" + b}
            self.assertEqual(self.decide(new, old), duplicates.NEW)

    def test_the_same_job_seen_elsewhere_is_not_new(self):
        base = {"company": "Banco do Brasil", "title": "Analyst", "location": "Lodz", "country": "GB"}
        pairs = (({"url": "https://careers.example.com/jobs/48213"}, {"url": "https://linkedin.com/jobs/view/3990001111"}),
                 ({"company": "Banco do Brasil S.A."}, {}), ({"country": "UK"}, {}), ({"location": "Łódź"}, {}),
                 ({"company": "株式会社サンプル"}, {"company": "サンプル"}),
                 ({"company": "サンプル株式会社"}, {"company": "サンプル"}),
                 ({"company": "الشركة العربية ذ.م.م"}, {"company": "الشركة العربية"}),
                 ({"location": "東京"}, {"location": "Tokyo"}))
        for new, old in pairs:
            with self.subTest(new=new):
                self.assertEqual(self.decide({**base, **new}, {**base, **old}), duplicates.NEEDS_REVIEW)

    def test_same_title_in_another_country_is_another_job(self):
        old = {"company": "Acme", "title": "Analyst", "country": "PK"}
        self.assertEqual(self.decide({**old, "country": "US"}, old), duplicates.NEW)
        self.assertEqual(self.decide({**old, "country": ""}, old), duplicates.NEEDS_REVIEW)


class Sources(WorkspaceCase):
    def test_a_list_from_any_country_can_be_imported_through_sources_toml(self):
        jobs = [{"company": "株式会社サンプル", "title": "アナリスト", "country": "JP", "description": "説明"},
                {"company": "株式会社サンプル", "title": "エンジニア", "country": "JP", "description": "説明"},
                {"company": "Exemplo Ltda", "title": "Analista", "country": "BR", "description": "Descrição"},
                {"company": "No description", "title": "x"}]
        listing = self.tmp / "list.json"
        storage.write_json(listing, jobs)
        storage.write_text(self.ws.root / "sources.toml", f"[[source]]\nkind = 'file'\nboard = '{listing.as_posix()}'\n")
        found = boards.fetch(**discovery.configuration(self.ws)[0][0])
        self.assertEqual(len(found), 3)
        ids = [boards.slug(j) for j in found]
        self.assertEqual(len(set(ids)), 3)
        for vacancy_id, data in zip(ids, found):
            self.ws.add_vacancy(vacancy_id, data)

    def test_wrong_sources_file_is_an_error(self):
        path = self.ws.root / "sources.toml"
        for text in ("", "[[source]]\nkind = 'linkedin'\nboard = 'x'\n", "[[source]]\nkind = 'lever'\n",
                     "[[source]]\nkind = 'lever'\nboard = 'x'\npassword = 'y'\n"):
            storage.write_text(path, text)
            with self.subTest(text=text), self.assertRaises(WorkspaceError):
                discovery.configuration(self.ws)

    def test_lever_workplace_and_salary_are_kept_and_nothing_is_guessed(self):
        item = {"id": "a1", "text": "Analyst", "country": "CA", "descriptionPlain": "Work.", "workplaceType": "remote",
                "salaryRange": {"min": 1, "max": 2, "currency": "CAD", "interval": "per-year-salary"}}
        (found,) = boards.parse("lever", "acme", [item])
        check_vacancy(found)
        self.assertEqual((found["arrangement"], found["salary"]["period"]), ("remote", "year"))
        self.assertNotIn("remote_countries", found)
        (plain,) = boards.parse("lever", "acme", [{**item, "workplaceType": "unspecified", "salaryRange": None}])
        self.assertNotIn("arrangement", plain)
        self.assertNotIn("salary", plain)


class SafeguardsForEveryPerson(WorkspaceCase):
    DEMO = False

    def test_approval_and_tracking_work_for_each_market(self):
        for number, name in enumerate(CASES):
            with self.subTest(person=name):
                ws = Workspace.create(self.tmp / name)
                self.assertIn("not been filled in", " ".join(self._blockers(ws)))
                text = (PROFILES / f"{name}.toml").read_text(encoding="utf-8")
                storage.write_text(ws.profile_path, text)
                self.assertIn("fictional", " ".join(approvals.review(ws, "v1")["blockers"]))
                storage.write_text(ws.profile_path, text.replace(FICTIONAL_NAMES[number], "Test Person"))
                package = approvals.review(ws, "v1")
                self.assertEqual(package["blockers"], [])
                with self.assertRaises(WorkspaceError):
                    approvals.record_submitted(ws, "v1")
                if package["conditions"]:  # open questions are never approved in passing
                    with self.assertRaises(WorkspaceError):
                        approvals.approve(ws, "v1", package["line"])
                answers = {key: "checked it myself" for key, _ in package["conditions"]}
                approvals.approve(ws, "v1", package["line"], answers=answers)
                approvals.record_submitted(ws, "v1")
                self.assertEqual(tracker.records(ws)[0]["status"], "applied")
                self.assertEqual(duplicates.check(ws.vacancy("v1"), tracker.records(ws))["decision"],
                                 duplicates.ALREADY_APPLIED)

    def _blockers(self, ws):
        ws.add_vacancy("v1", job(country="IN", url="https://jobs.example.com/roles/90001"))
        storage.write_text(ws.documents / "v1" / "cv.md", "Skills and experience\n")
        return approvals.review(ws, "v1")["blockers"]

    def test_prompts_keep_city_salary_exclusions_and_own_rules_private(self):
        for name in CASES:
            with self.subTest(person=name):
                profile = persona(name)
                profile["authorisation_conditions"] = {"DE": "PRIVATE-CONDITION"}
                profile["exclude"] = {"employers": ["PRIVATE-EMPLOYER"]}
                profile["rules"] = [{"phrases": ["PRIVATE-PHRASE"]}]
                profile["salary"] = {"minimum": 424242, "currency": "EUR", "period": "year"}
                profile["location"]["city"] = "PRIVATE-CITY"
                sent = assessment.build_prompt({**job(), "id": "v1"}, profile).split("<VACANCY>")[0]
                for private in ("PRIVATE-", "424242", profile["name"], profile["contact"]["email"]):
                    self.assertNotIn(private, sent)
                self.assertIn(json.dumps(profile["location"]["country"]), sent)

    def test_a_new_workspace_names_no_country(self):
        ws = Workspace.create(self.tmp / "fresh")
        profile = ws.profile()
        self.assertEqual((profile["work_authorisation"], profile["location"]["country"], profile["languages"]),
                         ([], "", {}))


if __name__ == "__main__":
    unittest.main()
