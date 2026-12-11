"""Regulated professions, licences, exams, vetting and attestations read from fictional postings, and matched against
fictional people. The principles under test:

* a licence is a licence under any country's name, on both sides, and a phrase that cannot be identified is asked, never a bar;
* a registration is shown only by a registration with the SAME regulator, and a missing one is a question, never a block;
* exams, vetting, attestations and named credentials are required rows of their own that the person answers;
* a document that is only attested (or a PGCE) is not read as a degree;
* a school-leaving certificate asked in French is read; right to work and residence rows can be answered.
"""
import contextlib
import io
import json
import sys
import unittest
from pathlib import Path

import helpers  # noqa: F401  (every test module runs in the sandbox)
from rolekeel import screening
from rolekeel.rules import compare, regulators

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "scripts"))
import eval_regulated  # noqa: E402

BASE = {"years_experience": 3, "skills": ["care"], "work_authorisation": ["NG"],
        "location": {"country": "NG", "city": "Lagos", "relocate": "yes"}}


def person(qualifications=(), licences=None, **extra):
    background = {"student": "no", "degree_level": "bachelor"}
    if licences is not None:
        background["licences"] = list(licences)
    return {**BASE, "qualifications": list(qualifications), "background": {**background, **extra.pop("background", {})}, **extra}


def posting(*lines, heading="Requirements", country="GB", title="Role", company="Example"):
    return {"company": company, "title": title, "country": country, "arrangement": "onsite",
            "description": heading + "\n" + "\n".join("- " + line for line in lines)}


def rows(vacancy, profile, kind=None):
    found = [r for r in screening.assess(vacancy, profile)["requirements"] if r["quote"] and (kind is None or r["type"] == kind)]
    return found


def one(vacancy, profile, kind, word):
    found = [r for r in rows(vacancy, profile, kind) if word.casefold() in (r["quote"] + r.get("ask", "")).casefold()]
    assert found, (kind, word, rows(vacancy, profile))
    return found[0]


class DrivingLicences(unittest.TestCase):
    def test_a_national_name_is_a_driving_licence_on_both_sides(self):
        names = ("CNH categoria B", "carteira de habilitação B", "permis de conduire B", "Führerschein Klasse B",
                 "licencia de conducir B", "patente B", "rijbewijs B", "prawo jazdy kat. B", "körkort B",
                 "driver's licence class B", "driver's license, class B")
        for asked in names:
            for held in (*names, "Category B", "B"):
                with self.subTest(asked=asked, held=held):
                    row = one(posting(f"{asked} (required)"), person(licences=[held]), "licence", asked.split()[0])
                    self.assertEqual(row["status"], "met", row)

    def test_the_reported_defect_a_cnh_is_not_reported_as_missing(self):
        vacancy = posting("CNH categoria B (obrigatório)", "NR-10 válida", "3 anos de experiência", heading="Requisitos", country="BR")
        mine = person(["Técnico em Eletrotécnica", "Curso NR-10"], ["CNH categoria B"], work_authorisation=["BR"],
                      years_experience=5)
        result = screening.assess(vacancy, mine)
        self.assertNotEqual(result["decision"], screening.BLOCKED, result["reasons"])
        self.assertEqual(one(vacancy, mine, "licence", "CNH")["status"], "met")
        self.assertEqual(one(vacancy, mine, "certification", "NR-10")["status"], "met")
        self.assertEqual(one(vacancy, mine, "experience_years", "anos")["status"], "met")

    def test_nr_numbers_are_not_interchangeable(self):
        vacancy = posting("NR-35 válida", heading="Requisitos", country="BR")
        self.assertEqual(one(vacancy, person(["NR-10"], []), "certification", "NR-35")["status"], "unknown")
        self.assertEqual(one(vacancy, person(["NR-35 em dia"], []), "certification", "NR-35")["status"], "met")

    def test_a_stated_empty_list_still_means_none_and_a_class_is_judged(self):
        self.assertEqual(one(posting("A driving licence is required."), person(licences=[]), "licence", "driving")["status"], "unmet")
        self.assertEqual(one(posting("Driving licence class C1"), person(licences=["CNH categoria B"]), "licence", "C1")["status"], "unmet")

    def test_an_entry_that_cannot_be_recognised_is_asked_not_blocked(self):
        mine = person(licences=["Licença especial 77"])
        row = one(posting("Full driving licence"), mine, "licence", "driving")
        self.assertEqual(row["status"], "unknown")
        self.assertTrue(row["answerable"])
        self.assertNotEqual(screening.assess(posting("Full driving licence"), mine)["decision"], screening.BLOCKED)

    def test_a_licence_the_posting_names_in_unknown_words_is_asked(self):
        row = one(posting("Hold a valid PHV licence"), person(licences=[]), "licence", "PHV")
        self.assertEqual((row["status"], row["answerable"]), ("unknown", True))

    def test_licences_that_are_not_licences(self):
        for line in ("Experience with software licence management", "Knowledge of GPL licence terms", "Open-source licence compliance"):
            with self.subTest(line=line):
                self.assertEqual(rows(posting(line), person(licences=[]), "licence"), [])


class Registrations(unittest.TestCase):
    NURSE_NG = person(["BSc Nursing", "Registered Nurse, NMCN (Nigeria)"], ["Nigerian driver's licence"])

    def test_nmc_is_not_shown_by_nmcn(self):
        row = one(posting("You must be registered with the NMC with a valid PIN"), self.NURSE_NG, "licence", "NMC")
        self.assertEqual((row["status"], row["mandatory"], row["answerable"]), ("unknown", True, True))
        self.assertEqual(row["answers"], list(compare.ANSWERS))

    def test_the_same_regulator_shows_it(self):
        mine = person(["BSc Adult Nursing", "NMC registered nurse, PIN 99A9999E"], [])
        self.assertEqual(one(posting("Registered with the Nursing and Midwifery Council (NMC)"), mine, "licence", "NMC")["status"], "met")
        # a part of the register is its own question
        self.assertEqual(one(posting("NMC registered midwife with a valid PIN"), mine, "licence", "NMC")["status"], "unknown")

    def test_every_regulator_asks_and_never_blocks(self):
        lines = ("Registration with NMBI or eligibility to register with NMBI", "Valid DHA licence or eligibility to obtain a DHA licence",
                 "DOH licence (formerly HAAD) required", "Registered with SANC", "Active registration with the College of Nurses of Ontario (CNO)",
                 "AHPRA registration as a nurse", "Valid PRC licence as a registered nurse", "Teaching licence or eligibility for a KHDA teacher licence",
                 "Full GMC registration with a licence to practise", "HCPC registration as a physiotherapist", "GPhC registration",
                 "Admitted as a solicitor with a current SRA practising certificate", "Registered with Social Work England",
                 "Qualified Teacher Status (QTS)", "Registered with the Teaching Council of Ireland", "SCFHS license is required",
                 "Registered with the Medical Council of Ireland", "Registered with the Real Estate Council of Alberta")
        for line in lines:
            with self.subTest(line=line):
                vacancy = posting(line)
                found = [r for r in rows(vacancy, self.NURSE_NG, "licence") if r["type"] == "licence"
                         and r.get("why", "").find("driving") < 0]
                self.assertTrue(found, rows(vacancy, self.NURSE_NG))
                self.assertEqual({r["status"] for r in found}, {"unknown"}, found)
                self.assertNotEqual(screening.assess(vacancy, self.NURSE_NG)["decision"], screening.BLOCKED)

    def test_a_choice_of_regulators_is_one_row(self):
        vacancy = posting("Registration with the NMC or NMBI")
        self.assertEqual(len([r for r in rows(vacancy, self.NURSE_NG, "licence")]), 1)
        mine = person(["Registered nurse, NMBI"], [])
        self.assertEqual(rows(vacancy, mine, "licence")[0]["status"], "met")

    def test_an_acronym_beside_no_registration_word_is_not_a_regulator(self):
        for line in ("Report to the CNO (Chief Nursing Officer)", "Experience servicing GMC pickup trucks",
                     "Sourcing experience in the PRC", "Support the PE department", "Training in CBT and counselling skills"):
            with self.subTest(line=line):
                self.assertEqual(rows(posting(line), self.NURSE_NG, "licence") + rows(posting(line), self.NURSE_NG, "certification"), [], line)

    def test_your_answer_settles_the_line_and_a_no_is_yours_to_give(self):
        vacancy = posting("Registered with the NMC")
        key = {"employer": "Example", "type": "licence", "sentence": "- Registered with the NMC"}
        for answer, status in (("yes", "met"), ("partly", "transferable"), ("no", "unmet")):
            mine = {**self.NURSE_NG, "confirmed": [{**key, "answer": answer}]}
            found = one(vacancy, mine, "licence", "NMC")
            self.assertEqual(found["status"], status, found)

    def test_profession_licence_without_a_named_body(self):
        found = one(posting("Valid teaching licence from your home country"), self.NURSE_NG, "licence", "teaching licence")
        self.assertEqual(found["status"], "unknown")


class ExamsVettingAttestation(unittest.TestCase):
    def test_exams_are_rows_of_their_own(self):
        vacancy = posting("Successful completion of the NMC CBT and OSCE", "NCLEX-RN passed", "PLAB or UKMLA passed")
        mine = person(["BSN", "NCLEX-RN passed 2022"], [])
        self.assertEqual(one(vacancy, mine, "certification", "CBT")["status"], "unknown")
        self.assertEqual(one(vacancy, mine, "certification", "OSCE")["status"], "unknown")
        self.assertEqual(one(vacancy, mine, "certification", "NCLEX")["status"], "met")
        self.assertEqual(one(vacancy, mine, "certification", "PLAB")["status"], "unknown")
        self.assertTrue(all(r["answerable"] for r in rows(vacancy, person(["BSN"], []), "certification")))

    def test_cbt_as_therapy_is_not_an_exam(self):
        self.assertEqual(rows(posting("Training in CBT and counselling skills"), person([], [])), [])

    def test_vetting_rows(self):
        for line, word in (("Garda vetting", "Garda"), ("Enhanced DBS check", "DBS"), ("National Police Check", "Police"),
                           ("Working with Children Check", "Children"), ("Police clearance certificate from your home country", "Police"),
                           ("Vulnerable sector check", "Vulnerable"), ("Verklaring omtrent gedrag (VOG)", "VOG")):
            with self.subTest(line=line):
                found = rows(posting(line), person([], []), "certification")
                self.assertEqual(len(found), 1, found)
                self.assertEqual(found[0]["status"], "unknown")
                self.assertTrue(found[0]["answerable"])

    def test_attestation_is_a_row_and_never_a_degree(self):
        for line in ("Degree attestation by the Ministry of Foreign Affairs", "Attested university degree",
                     "Attestation of your degree and certificates", "Degree and certificate legalisation"):
            with self.subTest(line=line):
                vacancy = posting(line)
                self.assertEqual(rows(vacancy, person(["BSc Nursing"], []), "degree_level"), [])
                self.assertEqual(rows(vacancy, person(["BSc Nursing"], []), "study_field"), [])
                self.assertEqual(one(vacancy, person(["BSc Nursing"], []), "certification", "")["status"], "unknown")

    def test_a_licence_line_is_never_matched_to_a_degree(self):
        vacancy = posting("Teaching licence or eligibility for a KHDA teacher licence and degree attestation")
        found = rows(vacancy, person(["BSEd Mathematics"], []))
        self.assertEqual({r["type"] for r in found} - {"authorisation"}, {"licence", "certification"}, found)
        self.assertEqual(one(vacancy, person(["BSEd Mathematics"], []), "licence", "KHDA")["status"], "unknown")

    def test_pgce_is_a_teaching_qualification_not_a_master(self):
        vacancy = posting("PGCE or equivalent teaching qualification")
        self.assertEqual(rows(vacancy, person(["BSEd Mathematics"], []), "degree_level"), [])
        self.assertEqual(one(vacancy, person(["BSEd Mathematics"], []), "certification", "PGCE")["status"], "unknown")
        self.assertEqual(one(vacancy, person(["PGCE Secondary Maths"], []), "certification", "PGCE")["status"], "met")


class SchoolAndPlaces(unittest.TestCase):
    def test_a_baccalaureat_is_read(self):
        vacancy = posting("Baccalauréat exigé", "Permis B", heading="Profil recherché", country="FR")
        row = one(vacancy, person(["Licence en comptabilité (Bac+3)"], ["Permis B"], work_authorisation=["FR"]), "degree_level", "Baccalauréat")
        self.assertEqual((row["status"], row["mandatory"]), ("met", True))
        nobody = person([], [], background={"degree_level": "none"})
        self.assertEqual(one(vacancy, nobody, "degree_level", "Baccalauréat")["status"], "unknown")  # never a bar

    def test_a_baccalauréat_en_is_a_bachelor_and_bac_plus_is_unchanged(self):
        from rolekeel.rules import qualifications
        self.assertEqual(qualifications.isced("Baccalauréat en administration (Québec)"), 6)
        self.assertEqual(qualifications.levels_named("Bac+5 ou Master"), ["master"])
        self.assertEqual(qualifications.levels_named("Baccalauréat"), ["school"])

    def test_right_to_work_and_residence_are_answerable_rows(self):
        vacancy = posting("Right to work in the UK", "Must live in UK or EU", "South African work permit or permanent residence", country="ZA")
        mine = person([], [])
        for word, kind in (("Right to work", "authorisation"), ("live in", "residence"), ("work permit", "authorisation")):
            row = one(vacancy, mine, kind, word)
            self.assertEqual((row["status"], row["answerable"], row["answers"]), ("unknown", True, list(compare.ANSWERS)), row)

    def test_an_answer_to_right_to_work_is_kept(self):
        vacancy = posting("Right to work in the UK")
        key = {"employer": "Example", "type": "authorisation", "sentence": "- Right to work in the UK"}
        for answer, status in (("yes", "met"), ("no", "unmet")):
            found = one(vacancy, {**person([], []), "confirmed": [{**key, "answer": answer}]}, "authorisation", "Right to work")
            self.assertEqual(found["status"], status, found)
        self.assertEqual(one(vacancy, {**person([], []), "work_authorisation": ["GB"]}, "authorisation", "Right to work")["status"], "met")


class Regulators(unittest.TestCase):
    def test_the_table_is_one_body_one_entry(self):
        codes = [entry[0] for entry in regulators.REGULATORS]
        self.assertEqual(len(codes), len(set(codes)))

    def test_held_needs_the_same_regulator(self):
        self.assertFalse(regulators.held("NMC", "NMCN registered nurse"))
        self.assertTrue(regulators.held("NMC", "nmc registered, PIN 1"))
        self.assertTrue(regulators.held("GMC", "General Medical Council full registration"))
        self.assertFalse(regulators.held("PE", "Professional Engineer (Pr Eng), ECSA"))


class Measured(unittest.TestCase):
    """The labelled sets in tests/fixtures/regulated (written by hand; see scripts/eval_regulated.py)."""

    def test_the_sets_stay_read_as_labelled(self):
        for name in ("dev", "heldout", "heldout2"):
            with contextlib.redirect_stdout(io.StringIO()):
                total, failures = eval_regulated.evaluate(REPO / "tests" / "fixtures" / "regulated" / f"{name}.json")
            with self.subTest(set=name):
                self.assertEqual(total["false_met"], 0, failures)
                self.assertEqual(total["false_unmet"], 0, failures)
                self.assertEqual(total["unexpected_block"], 0, failures)
                self.assertEqual(total["unanswerable"], 0, failures)
                self.assertGreaterEqual(total["found"] / total["labels"], 0.95, failures)
                self.assertGreaterEqual(total["rows_asked"] / total["rows"], 0.97, failures)

    def test_the_sets_are_what_they_say(self):
        for name, postings, languages in (("dev", 30, 6), ("heldout", 25, 6)):
            data = json.loads((REPO / "tests" / "fixtures" / "regulated" / f"{name}.json").read_text(encoding="utf-8"))
            self.assertGreaterEqual(len(data["postings"]), postings)
            self.assertGreaterEqual(len({p["lang"] for p in data["postings"]}), languages)


if __name__ == "__main__":
    unittest.main()
