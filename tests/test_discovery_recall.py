"""Wanted titles written another way, what the filters leave out and how to get it back, and suggestions. No network."""
import unittest

import helpers  # noqa: F401  (puts src on the path)
from helpers import WorkspaceCase
from rolekeel import discovery, shortlist, titles
from test_targeting import DAY, job


class Matching(unittest.TestCase):
    def test_the_same_job_written_another_way_is_found(self):
        for phrase, title in (("Software Developer", "Werkstudent Software Development Frontend (m/w/d)"),
                              ("Software Developer", "Software Engineering Intern"),
                              ("Data Engineer", "AI / Data Engineering Intern"),
                              ("Social Media Manager", "Social Media & Content Manager*in"),
                              ("Lagermitarbeiter", "Mitarbeiter*in im Lager (w/m/d)"),
                              ("Junior Data Analyst", "Data Analyst"),
                              ("Working Student IT", "Werkstudent:in IT-Administration"),
                              ("IT Administrator", "Werkstudent IT-Administration"),
                              ("BI Developer", "Business Intelligence Developer"),
                              ("Mechaniker", "Anlagenmechaniker SHK")):
            self.assertEqual(discovery.off_target({"title": title}, {"titles": [phrase]}), "", (phrase, title))

    def test_other_jobs_stay_out(self):
        for phrase, title in (("Data Analyst", "Financial Analyst"), ("Software Developer", "Sales Development Representative"),
                              ("Junior Data Analyst", "Senior Data Analyst"), ("Sales Manager", "Salesforce Manager"),
                              ("Werkstudent Software", "Software Developer"), ("Lagermitarbeiter", "Lagerleiter")):
            self.assertEqual(discovery.off_target({"title": title}, {"titles": [phrase]}), "title", (phrase, title))

    def test_exclusions_are_not_widened(self):
        target = {"exclude_titles": ["sales manager"]}
        self.assertEqual(discovery.off_target({"title": "Manager Marketing and Sales"}, target), "")

    def test_a_lane_that_names_the_title_goes_first(self):
        lanes = [{"name": "a", "titles": ["data manager"]}, {"name": "b", "titles": ["manager master data"]}]
        self.assertEqual(discovery.lane_of("Manager Master Data", {}, lanes), "b")


class Suggestions(unittest.TestCase):
    def test_from_chosen_titles_and_the_profile(self):
        found = titles.suggest({"skills": ["forklift"], "background": {"experience": {"sales": 0}}},
                               ["Data Analyst"], 30)
        named = {s["title"]: s["because"] for s in found}
        self.assertEqual(named["BI Developer"], "close to Data Analyst")
        self.assertEqual(named["Lagermitarbeiter"], "your profile names forklift")
        self.assertNotIn("Data Analyst", named)
        self.assertNotIn("Sales Manager", named)  # no experience of it
        self.assertEqual(titles.suggest({}, []), [])


class LeftOut(WorkspaceCase):
    def read(self, jobs, skip=(), **source):
        (self.ws.root / "sources.toml").write_text(
            f'[target]\ntitles = ["data analyst"]\nexclude_titles = {list(skip)}\n\n[[source]]\nkind = "greenhouse"\nboard = "q"\n', encoding="utf-8")
        sources, lanes = discovery.configuration(self.ws)
        (summary,) = discovery.run(self.ws, [{**sources[0], **source}], lanes, DAY,
                                   fetch=lambda *a, **k: [dict(j) for j in jobs])
        return summary

    def test_reported_and_recoverable(self):
        summary = self.read([job(1, "Data Analyst"), job(2, "BI Developer"), job(3, "Baker"), job(4, "Baker"),
                             job(5, "Reporting Analyst", country="US", location="Austin")], skip=("developer", "reporting"))
        self.assertEqual((len(summary["added"]), summary["left_out"]), (1, 4))
        self.assertEqual([(t["title"], t["count"], t["close"], t["why"]) for t in summary["left_out_titles"]][:1],
                         [("BI Developer", 1, True, "title")])
        report = discovery.left_out(self.ws)
        (wanted,) = report["titles"][0]["ids"]
        self.assertEqual(discovery.keep(self.ws, [wanted, "nothing"], DAY),
                         {"added": [wanted], "duplicate": [], "missing": ["nothing"]})
        self.assertEqual(self.ws.vacancy(wanted)["title"], "BI Developer")
        self.assertEqual(discovery.load(self.ws)["vacancies"][wanted]["source"], "greenhouse:q")
        self.assertEqual(discovery.left_out(self.ws)["total"], report["total"] - 1)
        self.assertEqual(discovery.keep(self.ws, [wanted], DAY)["duplicate"], [wanted])

    def test_a_title_of_your_field_is_taken_and_marked(self):
        summary = self.read([job(1, "BI Developer"), job(2, "Baker"), job(3, "Data Analyst")])
        self.assertEqual((len(summary["added"]), summary["by_field"], summary["off_target"]), (2, 1, 1))
        found = discovery.load(self.ws)["vacancies"]
        marked = [self.ws.vacancy(i)["title"] for i, e in found.items() if e.get("found_by")]
        self.assertEqual(marked, ["BI Developer"])
        why = {i["title"]: i["why"] for i in shortlist.build(self.ws, today=DAY)[0]}
        self.assertTrue(why["BI Developer"][0].startswith("not one of your job titles"), why)
        self.assertFalse(any("not one of your job titles" in x for x in why["Data Analyst"]))

    def test_your_titles_come_before_the_limit(self):
        summary = self.read([job(1, "BI Developer", published="2030-01-09"),
                             job(2, "Data Analyst", published="2030-01-01")], limit=1)
        self.assertEqual([self.ws.vacancy(i)["title"] for i in summary["added"]], ["Data Analyst"])

    def test_skipped_titles_are_never_widened(self):
        lanes = [{"name": "data", "titles": ["data analyst"], "exclude_titles": ["developer"]}]
        posting = {"title": "BI Developer"}
        self.assertEqual(discovery.by_field(posting, {}, {}, {}, lanes), ("", None))
        self.assertEqual(discovery.by_field(posting, {}, {"titles": ["data analyst"], "exclude_titles": ["developer"]}, {}, []),
                         ("", None))
        self.assertTrue(discovery.by_field(posting, {}, {"titles": ["data analyst"]}, {}, [])[0])
        self.assertEqual(discovery.by_field(posting, None, {"titles": ["data analyst"]}, {}, []), ("", None))

    def test_an_employer_you_excluded_is_not_widened(self):
        posting = {"title": "BI Developer", "company": "Quillfeather"}
        profile = {"exclude": {"employers": ["Quillfeather"]}}
        self.assertEqual(discovery.by_field(posting, profile, {"titles": ["data analyst"]}, {}, []), ("", None))

    def test_a_source_bound_to_a_lane_is_widened_from_that_lane_only(self):
        (self.ws.root / "sources.toml").write_text(
            '[[lane]]\nname = "data"\ntitles = ["data analyst"]\n\n[[lane]]\nname = "hr"\ntitles = ["recruiter"]\n\n'
            '[[source]]\nkind = "greenhouse"\nboard = "q"\nlane = "hr"\n', encoding="utf-8")
        sources, lanes = discovery.configuration(self.ws)
        jobs = [job(1, "BI Developer"), job(2, "Talent Acquisition Partner")]
        (summary,) = discovery.run(self.ws, sources, lanes, DAY, fetch=lambda *a, **k: [dict(j) for j in jobs])
        self.assertEqual([(self.ws.vacancy(i)["title"], discovery.load(self.ws)["vacancies"][i]["lane"])
                          for i in summary["added"]], [("Talent Acquisition Partner", "hr")])

    def test_what_a_limit_holds_back_is_kept_too(self):
        summary = self.read([job(1, "Data Analyst"), job(2, "Data Analyst II")], limit=1)
        self.assertEqual((summary["waiting"], [t["why"] for t in summary["left_out_titles"]]), (1, ["limit"]))


class MoreSources(WorkspaceCase):
    def test_suggested_by_country_and_not_repeated(self):
        (self.ws.root / "sources.toml").write_text(
            '[target]\ntitles = ["data analyst"]\ncountries = ["DE", "SE"]\n\n[[source]]\nkind = "arbeitnow"\n'
            'board = "germany"\n', encoding="utf-8")
        self.assertEqual([(s["kind"], s["board"]) for s in discovery.suggest_sources(self.ws)],
                         [("jobtech", "data analyst"), ("himalayas", "data analyst"), ("jobicy", "data analyst"),
                          ("weworkremotely", "all"), ("remotive", "all"), ("remoteok", "all")])


if __name__ == "__main__":
    unittest.main()
