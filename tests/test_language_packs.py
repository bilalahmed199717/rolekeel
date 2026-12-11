"""Every language pack is checked the same way: it is valid, and each of its own examples reads as it says.

This file is also the test template for a new language: add `rules/lang/packs/<code>.py` with at least six
"examples" and nothing here has to change (see docs/ADDING_A_LANGUAGE.md)."""
import unittest

import helpers  # noqa: F401  (every test module runs in the sandbox)
from rolekeel.rules import guard, lang, qualifications


def matches(item, want):
    for key, value in want.items():
        if key == "type":
            if item[0] != value:
                return False
        elif key == "mandatory":
            if item[2] is not value:
                return False
        elif key == "fields":
            if not set(value) <= set(item[3].get("fields", ())):
                return False
        elif key == "name":
            if item[3].get("name") != value:
                return False
        elif key == "class":
            if item[3].get("class") != value:
                return False
        elif item[3].get(key) != value:
            return False
    return True


class Packs(unittest.TestCase):
    def test_every_pack_loads_without_problems(self):
        self.assertEqual(lang.PROBLEMS, {})
        self.assertGreaterEqual(set(lang.PACKS), {"fr", "es", "pt", "it", "nl", "pl", "sv"})

    def test_every_example_reads_as_written(self):
        for code, pack in lang.PACKS.items():
            for example in pack.data["examples"]:
                items = lang.engine.read(pack, "", example["text"])
                for want in example["expect"]:
                    with self.subTest(pack=code, text=example["text"], want=want):
                        self.assertTrue(any(matches(item, want) for item in items), items)

    def test_a_language_is_found_from_its_own_words(self):
        for code, pack in lang.PACKS.items():
            text = "\n".join(example["text"] for example in pack.data["examples"])
            with self.subTest(pack=code):
                self.assertEqual(getattr(lang.detect(text), "code", None), code)


class Garbles(unittest.TestCase):
    def test_no_area_is_a_stop_word_or_a_verb(self):
        for bad in ("way", "way teams translate customer needs into features", "translate", "e.g. Python, Java",
                    "working at Canonical", "career-defining", "consumption of", "in", "the", "is", "expected"):
            with self.subTest(area=bad):
                self.assertIsNone(guard.clean_area(bad))

    def test_real_areas_survive(self):
        for good, shown in (("sales", "sales"), ("the automotive industry", "automotive industry"),
                            ("customer support", "customer support"), ("Production planning", "Production planning")):
            with self.subTest(area=good):
                self.assertEqual(guard.clean_area(good), shown)

    def test_garbled_postings_give_no_broken_sentence(self):
        from rolekeel.rules import needs
        text = ("Requirements:\n- Experience in way teams translate customer needs into features\n"
                "- Experience in translate domain\n- Experience working at Canonical\n"
                "- Experience in e.g. Python, Java\n- 3 years of experience in logistics")
        areas = [a for need in needs.read({"title": "Analyst", "description": text}) for a in need.get("areas", ())]
        self.assertEqual({a.lower() for a in areas}, {"logistics"})


class Qualifications(unittest.TestCase):
    def test_degrees_of_many_systems_share_one_scale(self):
        for text, level in (("Bachelor's degree", 6), ("BSc Computer Science", 6), ("Licence en droit", 6), ("Laurea in Ingegneria", 6),
                            ("B.Tech in Electronics", 6), ("Grado en Economía", 6), ("Licenciatura em Gestão", 6),
                            ("Master's degree", 7), ("Laurea magistrale", 7), ("M.Sc.", 7), ("PGDM", 7), ("MBA", 7),
                            ("PhD", 8), ("Doktorat", 8), ("Diploma in Engineering (Polytechnic)", 5)):
            with self.subTest(text=text):
                self.assertEqual(qualifications.isced(text), level)

    def test_an_unfamiliar_qualification_is_unknown_never_unmet(self):
        for text in ("Specialist diploma", "Scrum Master", "CIPD Level 7", "Some Institute Certificate"):
            with self.subTest(text=text):
                self.assertIsNone(qualifications.isced(text))
        from rolekeel.rules import compare
        self.assertFalse(compare.Facts({"qualifications": ["Specialist diploma"]}).all_recognised)
        self.assertTrue(compare.Facts({"qualifications": ["BSc Physics"]}).all_recognised)

    def test_comparison_across_systems(self):
        from rolekeel.rules import compare
        want = {"title": "Researcher", "description": "Requirements:\n- PhD required"}
        for held, expected in ((["Candidate of Sciences"], {"met"}), (["Specialist diploma"], {"unknown"}),
                               (["BSc Physics"], {"unmet"})):
            found = compare.requirements(want, {"qualifications": held})
            with self.subTest(held=held):
                self.assertEqual({f["status"] for f in found if f["type"] == "degree_level"}, expected)
        # a bachelor's degree in any country's words meets "a bachelor's degree"
        ask = {"title": "Analyst", "description": "Requirements:\n- Bachelor's degree required"}
        for held in (["Licence en gestion"], ["Laurea in Economia"], ["B.Tech Electronics"], ["BSc Mathematics"]):
            found = compare.requirements(ask, {"qualifications": held})
            with self.subTest(held=held):
                self.assertEqual({f["status"] for f in found if f["type"] == "degree_level"}, {"met"})


if __name__ == "__main__":
    unittest.main()
