"""Wanted titles written another way, what the filters leave out and how to get it back, and suggestions. No network."""
import unittest

import helpers  # noqa: F401  (puts src on the path)
from helpers import WorkspaceCase
from rolekeel import discovery, titles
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
    def read(self, jobs, **source):
        (self.ws.root / "sources.toml").write_text(
            '[target]\ntitles = ["data analyst"]\n\n[[source]]\nkind = "greenhouse"\nboard = "q"\n', encoding="utf-8")
        sources, lanes = discovery.configuration(self.ws)
        (summary,) = discovery.run(self.ws, [{**sources[0], **source}], lanes, DAY,
                                   fetch=lambda *a, **k: [dict(j) for j in jobs])
        return summary

    def test_reported_and_recoverable(self):
        summary = self.read([job(1, "Data Analyst"), job(2, "BI Developer"), job(3, "Baker"), job(4, "Baker"),
                             job(5, "Reporting Analyst", country="US", location="Austin")])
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

    def test_what_a_limit_holds_back_is_kept_too(self):
        summary = self.read([job(1, "Data Analyst"), job(2, "Data Analyst II")], limit=1)
        self.assertEqual((summary["waiting"], [t["why"] for t in summary["left_out_titles"]]), (1, ["limit"]))


class MoreSources(WorkspaceCase):
    def test_suggested_by_country_and_not_repeated(self):
        (self.ws.root / "sources.toml").write_text(
            '[target]\ntitles = ["data analyst"]\ncountries = ["DE", "SE"]\n\n[[source]]\nkind = "arbeitnow"\n'
            'board = "germany"\n', encoding="utf-8")
        self.assertEqual([(s["kind"], s["board"]) for s in discovery.suggest_sources(self.ws)],
                         [("jobtech", "data analyst"), ("himalayas", "data analyst")])


if __name__ == "__main__":
    unittest.main()
