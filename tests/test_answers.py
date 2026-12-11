import json
import tempfile
import tomllib
import unittest
from pathlib import Path

import helpers  # noqa: F401  (every test module runs in the sandbox)
from rolekeel import screening, service, storage
from rolekeel.rules import compare
from rolekeel.schema import WorkspaceError, check_profile

SENTENCE = "You have experience in underwater basket weaving."
PROFILE = {"years_experience": 3, "work_authorisation": ["DE"], "background": {"experience_complete": True, "experience": {"accounting": 3}}}
VACANCY = {"company": "Example Ltd", "title": "Accountant", "country": "DE", "description": "Requirements:\n- " + SENTENCE}


def answered(answer, company="Example Ltd", sentence=SENTENCE):
    return {**PROFILE, "confirmed": [{"employer": company, "type": "experience_area", "sentence": sentence,
                                      "answer": answer}]}


def line(result):
    return next(r for r in result["requirements"] if r["type"] == "experience_area")


class Answers(unittest.TestCase):
    def test_open_line_can_be_answered(self):
        item = line(screening.assess(VACANCY, PROFILE))
        self.assertEqual((item["status"], item["answerable"]), ("unknown", True))

    def test_no_counts_as_not_met(self):
        result = screening.assess(VACANCY, answered("no"))
        self.assertEqual(line(result)["status"], "unmet")
        self.assertEqual(result["decision"], "BLOCKED")

    def test_yes_settles_the_line_but_never_makes_the_job_eligible(self):
        result = screening.assess(VACANCY, answered("yes"))
        self.assertEqual(line(result)["status"], "met")
        self.assertEqual(result["decision"], "REVIEW")
        self.assertIn("anything else", " ".join(text for _, text in result["reasons"]))

    def test_only_related_stays_a_question(self):
        result = screening.assess(VACANCY, answered("partly"))
        self.assertEqual((line(result)["status"], result["decision"]), ("transferable", "REVIEW"))

    def test_guided_setup_keeps_answers(self):
        data = tomllib.loads(service._toml_document(answered("no")))
        self.assertEqual(data["confirmed"], answered("no")["confirmed"])

    def test_your_comments_survive_answers(self):
        text = '# my note\nyears_experience = 3\n\n[[confirmed]]\nemployer = "A"\ntype = "skill"\nsentence = "B"\nanswer = "no"\n\n# about places\n[location]\ncountry = "DE"  # home\n'
        first = service._with_answers(text, answered("yes")["confirmed"])
        second = service._with_answers(first, [])
        for kept in ("# my note", "# about places", "# home"):
            self.assertIn(kept, second)
        self.assertNotIn("[[confirmed]]", second)

    def test_an_answer_belongs_to_one_employer_and_one_sentence(self):
        for profile in (answered("no", company="Other GmbH"), answered("no", sentence="Something else.")):
            self.assertEqual(line(screening.assess(VACANCY, profile))["status"], "unknown")

    def test_an_answer_never_overrides_the_facts(self):
        vacancy = {**VACANCY, "description": "Requirements:\n- Several years of experience in accounting."}
        before = screening.assess(vacancy, PROFILE)["requirements"]
        met = [r for r in before if r["status"] == "met"]
        self.assertTrue(met)
        profile = {**PROFILE, "confirmed": [{"employer": "Example Ltd", "type": r["type"], "sentence": r["quote"],
                                             "answer": "no"} for r in met]}
        self.assertEqual([r["status"] for r in screening.assess(vacancy, profile)["requirements"]],
                         [r["status"] for r in before])

    def test_a_misspelt_answer_is_refused(self):
        with self.assertRaises(WorkspaceError):
            check_profile(answered("maybe"))

    def test_kept_in_the_profile_and_taken_back(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "profile.toml"

            class Space:
                profile_path = path

                def vacancy(self, _):
                    return json.loads(json.dumps(VACANCY))

                def profile(self):
                    return tomllib.loads(storage.read_user_text(path))

            storage.write_text(path, service._toml_document(PROFILE))
            ws = Space()
            key = compare.sentence_key(SENTENCE)
            service.answer_requirement(ws, "v", "experience_area", SENTENCE, "no")
            self.assertEqual([compare.sentence_key(a["sentence"]) for a in ws.profile()["confirmed"]], [key])
            self.assertEqual(ws.profile()["background"], PROFILE["background"])
            service.answer_requirement(ws, "v", "experience_area", SENTENCE, "")
            self.assertNotIn("confirmed", ws.profile())
            with self.assertRaises(WorkspaceError):
                service.answer_requirement(ws, "v", "experience_area", "Not in the posting.", "yes")


if __name__ == "__main__":
    unittest.main()
