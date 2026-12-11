"""Any country, language and person: names, towns shared by several countries, remote scope, work permission.

The fixtures (geo_world_dev.json) are invented: people from every continent and postings in English, German, French,
Spanish, Portuguese, Dutch and Italian. No country is a default anywhere.
"""
import unittest
from datetime import date

import geo_harness
import helpers
from helpers import WorkspaceCase

from rolekeel import authorisation, countries, location, picker, places, service
from rolekeel.rules import geography
from rolekeel.schema import WorkspaceError


class Fixtures(unittest.TestCase):
    def test_every_development_case(self):
        rows = geo_harness.run("geo_world_dev.json")
        wrong = [r for r in rows if r[2] != r[3]]
        self.assertEqual(wrong, [])
        self.assertGreaterEqual(len(rows), 100)


class Measured(unittest.TestCase):
    """The two sets written after the rules were frozen. Their first runs (before any fix) are kept in the files under
    "first_run"; what is pinned here is the state after the fixes, so the cases are no longer independent. A case that
    changes in either direction fails, so an improvement is noticed as well as a regression."""

    HELDOUT = {("h17", "liam"), ("h24", "olga"), ("h24", "pieter"), ("h25", "ana")}  # arguable, by design, my wrong label
    THIRD = {("t14", "yuki"), ("t14", "mei"), ("t18", "ana"), ("t18", "kofi"), ("t24", "olga")}

    def failures(self, name):
        return {(r[0], r[1]) for r in geo_harness.run(name) if r[2] != r[3]}

    def test_the_second_set_after_the_fixes(self):
        self.assertEqual(self.failures("geo_world_heldout.json"), self.HELDOUT)

    def test_the_third_set_after_the_fixes(self):
        self.assertEqual(self.failures("geo_world_third.json"), self.THIRD)

    def test_a_miss_is_never_a_wrong_exclusion_or_a_wrong_clearance(self):
        for name in ("geo_world_heldout.json", "geo_world_third.json"):
            for pid, person, expected, got in geo_harness.run(name):
                if (pid, person) in (self.HELDOUT | self.THIRD) and (pid, person) != ("h25", "ana"):
                    self.assertEqual(got, geo_harness.QUESTION, (pid, person, expected, got))


class CountryNames(unittest.TestCase):
    def test_a_country_in_any_language_or_as_a_code(self):
        for text in ("Germany", "Deutschland", "Allemagne", "Alemania", "Alemanha", "Duitsland", "Germania", "DE", "de", "德国"):
            self.assertEqual(countries.lookup(text), {"DE"}, text)
        self.assertEqual(countries.lookup("UK"), {"GB"})
        self.assertEqual(countries.lookup("Türkiye"), countries.lookup("Turkey"))
        self.assertEqual(countries.lookup("Côte d'Ivoire"), {"CI"})
        self.assertEqual(places.country_code("Pays-Bas"), "NL")

    def test_an_unknown_name_gets_a_question_with_a_suggestion(self):
        self.assertIn("Germany", places.country_problem("Germny"))
        self.assertEqual(places.country_problem("Brasil"), "")
        found = picker.find_country("Narnia")
        self.assertEqual((found["status"], found["code"]), ("unknown", ""))

    def test_every_country_has_a_name_in_the_main_languages(self):
        for code in countries.all_codes():
            for language in ("en", "de", "fr", "es", "pt", "nl", "it"):
                self.assertTrue(countries.name(code, language), (code, language))
        self.assertGreaterEqual(len(countries.all_codes()), 245)


class Towns(unittest.TestCase):
    def test_state_or_country_evidence_settles_a_shared_name(self):
        for line, expected in (("Berlin, Connecticut", {"US"}), ("Berlin, CT", {"US"}), ("Berlin, Germany", {"DE"}),
                               ("Birmingham, AL", {"US"}), ("Birmingham, UK", {"GB"}), ("Cambridge, MA", {"US"}),
                               ("Cambridge, England", {"GB"}), ("Santiago, Chile", {"CL"}), ("Valencia, Spain", {"ES"}),
                               ("Valencia, Venezuela", {"VE"}), ("Atlanta, Georgia", {"US"}), ("Tbilisi, Georgia", {"GE"})):
            self.assertEqual({c for one in places.resolve(line) for c in one["countries"][:1]}, expected, line)

    def test_a_bare_shared_name_is_a_question_that_names_the_countries(self):
        for name in ("Cambridge", "Birmingham", "Santiago", "Valencia", "Manchester"):
            self.assertEqual(places.resolve(name)[0]["status"], "ambiguous", name)
        profile = {"location": {"country": "DE"}, "work_authorisation": ["GB"]}
        severity, text = places.assess("Cambridge", "", profile)
        self.assertEqual(severity, "review")
        self.assertIn("Which \"Cambridge\"", text)
        self.assertIn("United Kingdom", text)
        self.assertIn("You may work in United Kingdom", text)
        other = places.assess("Valencia", "", {"location": {"country": "DE"}, "work_authorisation": ["DE"]})[1]
        self.assertIn("Spain", other)
        self.assertIn("confirms work in none", other)

    def test_a_town_far_ahead_of_its_namesakes_is_a_guess_that_may_confirm_but_not_exclude(self):
        self.assertEqual(places.resolve("London")[0]["status"], "likely")
        self.assertIsNone(places.assess("London", "", {"location": {"country": "GB"}, "work_authorisation": ["GB"]}))
        # excluding needs every reading to be outside what you search
        self.assertFalse(places.outside({"location": "London"}, {"GB"}))
        self.assertFalse(places.outside({"location": "London"}, {"CA"}))
        self.assertTrue(places.outside({"location": "London"}, {"DE"}))

    def test_the_recorded_country_settles_or_contradicts(self):
        self.assertEqual(places.resolve("Cambridge", "US")[0]["countries"], ["US"])
        self.assertEqual(places.resolve("Berlin, Connecticut", "DE")[0]["status"], "conflict")

    def test_the_screen_asks_which_town(self):
        self.assertEqual(picker.check_place("Cambridge")["status"], "ambiguous")
        self.assertIn("Cambridge, MA", picker.check_place("Cambridge")["message"])
        self.assertEqual(picker.check_place("Cambridge, MA")["status"], "ok")
        self.assertEqual(picker.check_place("Cambridge", "Deutschland")["status"], "check")
        self.assertTrue(any(p["name"] == "Cambridge" and p["shared"] for p in picker.find_places("Cambri")))


class RemoteScope(unittest.TestCase):
    PERSON = {"location": {"country": "DE", "relocate": "no"}, "work_authorisation": ["DE"], "search": {"countries": ["DE"]}}

    def kind(self, text, location="Remote", profile=None):
        vacancy = geo_harness.posting({"location": location, "arrangement": "remote", "description": text})
        return geo_harness.verdict(vacancy, profile or self.PERSON)

    def test_regions_of_the_world_job_markets(self):
        for place, text in (("GCC", "Residents of GCC states only."), ("ASEAN", "Open to candidates based in ASEAN only."),
                            ("LATAM", "Remote, LATAM only."), ("APAC", "Remote role."), ("MENA", "Remote role."),
                            ("Africa", "Remote role.")):
            self.assertEqual(self.kind(text, f"Remote - {place}"), "excluded", place)
        self.assertEqual(self.kind("Remote role.", "Remote - Europe"), "open")
        self.assertEqual(self.kind("Remote role.", "Remote - EMEA"), "open")

    def test_regions_name_their_certain_members_and_the_arguable_ones_apart(self):
        core, edge = countries.region_members("asean")
        self.assertIn("TL", core)  # Timor-Leste joined in October 2025
        core, edge = countries.region_members("europe")
        self.assertIn("DE", core)
        self.assertIn("TR", edge)
        self.assertNotIn("TR", core)

    def test_an_arguable_member_is_a_question_never_a_block(self):
        profile = {"location": {"country": "TR", "relocate": "no"}, "work_authorisation": ["TR"]}
        vacancy = geo_harness.posting({"location": "Remote", "arrangement": "remote", "description": "Open to candidates based in Europe."})
        found = geography.findings(vacancy, profile)[0]
        self.assertEqual([s for s, _ in found], ["review"])

    def test_each_language_reads_the_same_four_things(self):
        cases = {
            "fr": ("Télétravail possible uniquement depuis la France.", "Vous devez résider en Allemagne.", "Télétravail partout dans le monde.", "Autorisation de travail en France requise."),
            "es": ("Trabajo remoto solo desde España.", "Debes residir en Alemania.", "Trabajo remoto desde cualquier lugar del mundo.", "Se requiere permiso de trabajo en España."),
            "pt": ("Trabalho remoto apenas em Portugal.", "Deve residir na Alemanha.", "Trabalho remoto de qualquer lugar do mundo.", "Autorização de trabalho em Portugal."),
            "nl": ("Remote werken kan alleen vanuit Nederland.", "Je moet in Duitsland wonen.", "Remote werken overal ter wereld.", "Werkvergunning voor Nederland vereist."),
            "it": ("Lavoro da remoto possibile solo dall'Italia.", "Devi risiedere in Germania.", "Lavoro da remoto da qualsiasi parte del mondo.", "Permesso di lavoro per l'Italia."),
        }
        for language, (scope, residence, world, right) in cases.items():
            kinds = lambda text: [(k, w) for k, w, _, _ in geography.read({"description": text})]
            self.assertEqual(kinds(scope)[0][0], "scope", language)
            self.assertEqual(kinds(residence)[0][0], "residency", language)
            self.assertEqual(kinds(world)[0][1], geography.WORLD, language)
            self.assertEqual(kinds(right)[0][0], "right", language)

    def test_a_wish_or_a_choice_in_another_language_blocks_nobody(self):
        for text in ("Télétravail idéalement depuis la France.", "Trabajo remoto preferiblemente desde España.",
                     "Trabalho remoto de preferência em Portugal.", "Remote werken bij voorkeur vanuit Nederland.",
                     "Lavoro da remoto preferibilmente dall'Italia."):
            self.assertNotEqual(self.kind(text), "excluded", text)

    def test_a_negation_asks_nothing(self):
        for text in ("Vous n'avez pas besoin de résider en France.", "No es necesario residir en España.",
                     "Não é necessário residir em Portugal.", "Je hoeft niet in Nederland te wonen.",
                     "Non è necessario risiedere in Italia."):
            self.assertEqual(geography.scope({"description": text}), None, text)

    def test_an_employer_that_hires_only_where_it_has_an_entity_is_a_question(self):
        vacancy = geo_harness.posting({"location": "Remote", "arrangement": "remote",
                                       "description": "We can only hire in countries where we have a legal entity."})
        self.assertTrue([s for s, _ in geography.findings(vacancy, self.PERSON)[0] if s == "review"])

    def test_germany_only_search_still_catches_regional_restrictions_and_ambiguous_towns(self):
        wanted = places.searched(self.PERSON)
        self.assertTrue(geography.elsewhere(geo_harness.posting(
            {"location": "Remote", "arrangement": "remote", "description": "Remoto en toda Latinoamérica."}), wanted))
        self.assertTrue(places.outside({"location": "Berlin, Connecticut"}, wanted))
        self.assertTrue(places.outside({"location": "Birmingham"}, wanted))
        self.assertFalse(places.outside({"location": "Berlin, DE"}, wanted))  # Delaware or Germany: kept
        self.assertFalse(places.outside({"location": "Berlin"}, wanted))


class WorkPermission(WorkspaceCase):
    def vacancy(self, **fields):
        return {"company": "Example Ltd", "title": "Analyst", "country": "PT", "description": "Requirements:\n- SQL\n", **fields}

    def test_citizen_permanent_visa_and_sponsorship_without_any_country_default(self):
        profile = {"location": {"country": "PT", "relocate": "no"}, "citizenships": ["KE"],
                   "authorisation": {"PT": {"status": "permanent"}, "NZ": {"status": "visa", "hours_per_week": 20},
                                     "CA": {"status": "sponsorship"}}}
        state = authorisation.normalise(profile)
        self.assertEqual(state["work_authorisation"], ["KE", "NZ", "PT"])  # citizenship of KE, permanent in PT
        self.assertEqual(state["needs_sponsorship"], ["CA"])
        self.assertEqual(state["authorisation_hours"], {"NZ": 20})
        self.assertEqual([s for s, _ in location.reasons(self.vacancy(country="PT"), profile) if s != "note"], [])

    def test_limits_are_questions_never_blocks(self):
        profile = {"location": {"country": "PT", "relocate": "no"},
                   "authorisation": {"PT": {"status": "visa", "employer": "Other Ltd", "sector": "education",
                                            "hours_per_week": 20, "expires": "2027-03-31"}}}
        found = location.reasons(self.vacancy(hours_per_week=30), profile)
        self.assertFalse([1 for s, _ in found if s == "block"])
        text = " ".join(t for _, t in found)
        self.assertIn("tied to Other Ltd", text)
        self.assertIn("sector education", text)
        self.assertIn("above your 20-hour limit", text)

    def test_an_expired_permission_is_not_counted(self):
        profile = {"location": {"country": "PT", "relocate": "no"}, "authorisation": {"PT": {"status": "visa", "expires": "2020-01-31"}}}
        self.assertEqual(authorisation.normalise(profile, today=date(2026, 12, 11))["work_authorisation"], [])
        found = location.reasons(self.vacancy(), profile)
        self.assertIn("ended on 2020-01-31", " ".join(t for _, t in found))

    def test_profile_checks(self):
        for bad in ({"authorisation": {"Portugal": {"status": "visa"}}}, {"authorisation": {"PT": {"status": "tourist"}}},
                    {"authorisation": {"PT": {"expires": "soon"}}}, {"authorisation": {"PT": {"visa": 1}}},
                    {"authorisation": {"PT": {"status": "visa"}}, "needs_sponsorship": ["PT"]}):
            with self.assertRaises(WorkspaceError, msg=bad):
                from rolekeel.schema import check_profile
                check_profile(bad)

    def test_the_screen_rows_round_trip_through_the_profile(self):
        rows = [{"country": "Deutschland", "status": "visa", "hours_per_week": "20", "employer": "Example Ltd", "expires": "2027-03-31"},
                {"country": "Pakistán", "status": "citizen"}, {"country": "United States", "status": "sponsorship"}]
        service.save_setup(self.ws, dict(service.setup_values(self.ws), country="Allemagne", authorisations=rows))
        profile = self.ws.profile()
        self.assertEqual(profile["location"]["country"], "DE")
        self.assertEqual(profile["authorisation"]["DE"], {"status": "visa", "hours_per_week": 20, "employer": "Example Ltd", "expires": "2027-03-31"})
        self.assertEqual((profile["work_authorisation"], profile["needs_sponsorship"], profile["citizenships"]), (["DE", "PK"], ["US"], ["PK"]))
        again = service.setup_values(self.ws)["authorisations"]
        self.assertEqual([(r["country"], r["status"]) for r in again], [("DE", "visa"), ("PK", "citizen"), ("US", "sponsorship")])
        with self.assertRaises(WorkspaceError):
            service.save_setup(self.ws, dict(service.setup_values(self.ws), authorisations=[{"country": "Narnia"}]))
        with self.assertRaises(WorkspaceError):
            service.save_setup(self.ws, dict(service.setup_values(self.ws), country="Atlantis"))

    def test_search_countries_accept_names_in_any_language(self):
        service.save_setup(self.ws, dict(service.setup_values(self.ws), search_countries=["Brasil", "Japan", "AE"]))
        self.assertEqual(self.ws.profile()["search"]["countries"], ["BR", "JP", "AE"])


if __name__ == "__main__":
    unittest.main()
