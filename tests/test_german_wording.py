# Rolekeel - Copyright (c) 2026 Bilal Ahmed Khanzada. Licence: Rolekeel Community Licence 0.4 (provisional, not legally reviewed), not MIT. See LICENSING.md.
# SPDX-License-Identifier: LicenseRef-Rolekeel-Community-0.4
"""Sentences from real postings that the German rule read wrongly (reworded), and their nearest opposites."""
import unittest

import helpers  # noqa: F401  (the sandbox)
from rolekeel.rules.german import classify_german

REQUIRED = ("Fluent in English and at least C1-level German",
            "Deutsch: C2",
            "Sie verfügen über fließende Deutschkenntnisse und idealerweise gute Englischkenntnisse",
            "Fließende Deutschkenntnisse in Sprache und Schrift, Englisch wünschenswert",
            "Business fluency in both written and spoken German and English",
            "Excellent communication skills in English and German",
            "Deutsch auf Top-Niveau ist für diese Rolle entscheidend",
            "Kommunikationsstark auf Deutsch und Englisch")
WISHED = ("You are fluent in English, German is a valuable +",
          "Fluent English; ideally good German",
          "Fließendes Englisch und idealerweise gute Deutschkenntnisse",
          # the wish follows both languages
          "Gute Deutsch- und Englischkenntnisse sind von Vorteil",
          "Sehr gute Deutsch- und gute Englischkenntnisse sind wünschenswert",
          "Good German and English skills are a plus",
          "Excellent German and English language skills would be a bonus")
NOT_A_LANGUAGE = ("We combine German engineering heritage with iconic design",
                  "Handle packages in line with German health and safety standards",
                  "Some benefits apply only to the German entity and to Junior-level roles",
                  "Enrolled at a German university for two more semesters")


TAUGHT = ("Willingness to learn German to B1 level", "We support you in learning German up to B2",
          "German courses up to C1 are offered", "Wir bieten Deutschkurse bis C1", "Du möchtest Deutsch lernen?",
          "Would be great if you also spoke fluent German")
STILL_REQUIRED = ("Fluent German is required and we offer English classes",
                  "Very good German skills; we support you in learning Dutch",
                  "You will teach German courses, native German required")


class GermanWording(unittest.TestCase):
    def test_german_you_will_be_taught_or_merely_hoped_for_excludes_nobody(self):
        for sentence in TAUGHT:
            self.assertNotEqual(classify_german(sentence)[0], "mandatory", sentence)

    def test_offering_courses_elsewhere_does_not_lift_a_requirement(self):
        for sentence in STILL_REQUIRED:
            self.assertEqual(classify_german(sentence)[0], "mandatory", sentence)

    def test_plain_requirements(self):
        for sentence in REQUIRED:
            self.assertEqual(classify_german(sentence)[0], "mandatory", sentence)

    def test_wishes_stay_wishes(self):
        for sentence in WISHED:
            self.assertNotEqual(classify_german(sentence)[0], "mandatory", sentence)

    def test_the_country_is_not_the_language(self):
        for sentence in NOT_A_LANGUAGE:
            self.assertEqual(classify_german(sentence)[0], "not_mentioned", sentence)


if __name__ == "__main__":
    unittest.main()
