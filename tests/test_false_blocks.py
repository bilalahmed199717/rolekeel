"""Three false readings of a requirement (fictional postings): a current student meets "in the process of earning a
degree"; a teaching degree or licence in the person's own facts shows "qualified teacher"; "invaluable experience" rates
an experience, it names no field. Real requirements are still blocked or asked."""
import copy
import tomllib
import unittest

import helpers
from rolekeel import screening

DEMO = tomllib.loads((helpers.REPO / "src/rolekeel/demo_data/profile.toml").read_text(encoding="utf-8"))


def person(**changes):
    profile = copy.deepcopy(DEMO)
    profile.update(changes)
    return profile


def assess(lines, profile, title="Data Analyst"):
    description = "About the role.\n\nRequirements:\n" + lines + "\n\nWe offer a good team."
    return screening.assess({"title": title, "description": description, "location": "Berlin", "country": "DE"},
                            profile, (), [title])


STUDENT = person(qualifications=["B.Sc. Computer Science (ongoing)"], background={"student": "yes"})
GRADUATE = person(qualifications=["B.Sc. Computer Science"], background={"student": "no", "degree_level": "bachelor",
                                                                        "study_fields": ["Computer Science"]})


class Studies(unittest.TestCase):
    def test_a_student_meets_the_process_of_earning_a_degree(self):
        for line in ("In the process of earning a degree in a relevant field, or a recent graduate",
                     "In the process of completing a bachelor's degree",
                     "Working towards a degree in a relevant field"):
            self.assertEqual(assess(f"- {line}\n- SQL", STUDENT)["decision"], "ELIGIBLE", line)

    def test_it_is_still_asked_of_someone_who_does_not_study(self):
        found = assess("- In the process of earning a degree in a relevant field\n- SQL", GRADUATE)
        self.assertNotEqual(found["decision"], "ELIGIBLE")


class Teaching(unittest.TestCase):
    ASKED = "- Qualified teacher\n- SQL"

    def test_a_teaching_degree_or_licence_in_the_facts_shows_it(self):
        degree = person(qualifications=["Bachelor of Secondary Education major in English (BSEd)"],
                        background={"study_fields": ["Secondary Education"], "degree_level": "bachelor"})
        licence = person(qualifications=["Bachelor of Secondary Education (BSEd)"],
                         background={"study_fields": ["Secondary Education"], "degree_level": "bachelor",
                                     "licences": ["LET - Licensure Examination for Teachers (PRC)"]})
        for one in (degree, licence):
            self.assertEqual(assess(self.ASKED, one, "Teacher")["decision"], "ELIGIBLE")

    def test_nothing_is_assumed_when_the_facts_state_no_teaching(self):
        self.assertEqual(assess(self.ASKED, GRADUATE, "Teacher")["decision"], "BLOCKED")  # another field: still not met
        self.assertEqual(assess(self.ASKED, person(), "Teacher")["decision"], "REVIEW")   # nothing stated: a question
        assistant = person(qualifications=["Teaching assistant certificate"])
        self.assertNotEqual(assess(self.ASKED, assistant, "Teacher")["decision"], "ELIGIBLE")


class RatingWords(unittest.TestCase):
    def test_invaluable_experience_is_not_a_field(self):
        found = assess("- Invaluable experience\n- SQL", person())
        self.assertEqual(found["decision"], "ELIGIBLE")
        self.assertNotIn("Invaluable", " ".join(str(r) for r in found["reasons"]))

    def test_experience_in_a_named_field_is_still_asked(self):
        found = assess("- Invaluable experience in forensic accounting\n- SQL", person())
        self.assertNotEqual(found["decision"], "ELIGIBLE")
        found = assess("- Experience in forensic accounting\n- SQL", person())
        self.assertNotEqual(found["decision"], "ELIGIBLE")


if __name__ == "__main__":
    unittest.main()


class FieldWords(unittest.TestCase):
    def test_reading_by_line_gives_the_same_counts_as_reading_the_whole_text(self):
        from rolekeel import occupations, relevance

        def whole(text):
            found = {n: [m.group(0).casefold() for m in p.finditer(text)] for n, p in occupations.FAMILIES.items()}
            return {n: (len(w), len(set(w))) for n, w in found.items()}

        texts = ["Chef de partie\nchef\nChef\r\n  chef de rang", "\n\nchef", "Head chef\nchef\n", ""]
        for path in sorted((helpers.REPO / "src/rolekeel/demo_data/vacancies").glob("*.json")):
            import json
            one = json.loads(path.read_text(encoding="utf-8"))
            texts.append(f"{one.get('title', '')}\n{one.get('description', '')}")
        for name in ("requirements/dev.json", "requirements/heldout.json"):
            import json
            texts += [p.get("title", "") + "\n" + p.get("description", "")
                      for p in json.loads((helpers.FIXTURES / name).read_text(encoding="utf-8"))["postings"]]
        for text in texts:
            self.assertEqual(relevance._field_words.__wrapped__(text), whole(text))
