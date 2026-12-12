"""The guide of where to look by hand, the search's progress and stop, the last search's note, and the open points of an
approval that are a requirement of the posting."""
import json
import unittest

import helpers
from rolekeel import approvals, boards, catalogue, discovery, server, service
from rolekeel.schema import WorkspaceError


class Guide(helpers.WorkspaceCase):
    def test_every_country_asked_for_is_shown_in_the_order_asked(self):
        guide = catalogue.guide(self.ws, "Singapore, Saudi Arabia, United Arab Emirates, Philippines, Brazil, Nigeria", "teacher")
        named = [s["country"] for s in guide["sections"] if s["kind"] == "country"]
        self.assertEqual(named, ["SG", "SA", "AE", "PH", "BR", "NG"])
        for section in guide["sections"]:
            if section["kind"] == "country":
                self.assertTrue(section["links"], section["country"])

    def test_a_nurses_own_register_comes_before_the_registers_of_others(self):
        ids = [e["id"] for e in catalogue.links("GB", "nurse", ["nurse"])]
        self.assertEqual(ids[0], "nmc")
        # the registers of other professions are not offered to a nurse at all (the doctors' and therapists' ones)
        self.assertNotIn("gmc", ids)
        self.assertNotIn("hcpc", ids)
        self.assertIn("gmc", [e["id"] for e in catalogue.links("GB", "health", ["physician"])])

    def test_what_is_not_tied_to_a_country_is_one_block_not_one_per_country(self):
        guide = catalogue.guide(self.ws, "Singapore, Philippines, Nigeria", "teacher")
        worldwide = [s for s in guide["sections"] if s["kind"] == "worldwide"]
        self.assertEqual(len(worldwide), 1)
        self.assertTrue(any(e["id"] == "euraxess" for e in worldwide[0]["links"]))
        for section in guide["sections"]:
            if section["kind"] == "country":
                self.assertFalse(any("*" in e["countries"] for e in section["links"]))

    def test_a_region_is_one_block_with_the_national_services_as_a_list(self):
        members = ",".join(sorted(catalogue.countries.REGIONS["eu"][1]))  # how the setup window stores "EU"
        guide = catalogue.guide(self.ws, members, "")
        regions = [s for s in guide["sections"] if s["kind"] == "region"]
        self.assertEqual(len(regions), 1)
        self.assertEqual(len([s for s in guide["sections"] if s["kind"] == "country"]), 0)
        self.assertTrue(regions[0]["nationals"])
        self.assertFalse(any(row["name"].startswith("EURES") for row in regions[0]["nationals"]))  # that is the region's own

    def test_new_entries_say_what_is_not_confirmed(self):
        found = {e["id"]: e for e in catalogue.load()}
        for key in ("br-cofen", "sa-scfhs", "ph-prc", "sg-snb", "ng-nmcn", "int-tes", "int-teacherhorizons"):
            self.assertIn(key, found)
        self.assertTrue(found["ph-prc"]["unconfirmed"])
        self.assertIn("robots.txt", found["int-teacherhorizons"]["note"])
        self.assertTrue(all(e["note"].startswith("Link only") for e in catalogue.load() if e["id"].startswith("int-")))


class Search(helpers.WorkspaceCase):
    def test_a_search_can_be_stopped_between_sources(self):
        sources = [{"kind": "file", "board": str(self.tmp / "a.json")}, {"kind": "file", "board": str(self.tmp / "b.json")}]
        for source in sources:
            with open(source["board"], "w", encoding="utf-8") as f:
                json.dump([], f)
        seen = []
        found = discovery.run(self.ws, sources, [], progress=lambda done, total, key: seen.append(key),
                              cancelled=lambda: len(seen) >= 1)
        self.assertEqual(len(seen), 1)
        self.assertEqual(len(found), 1)

    def test_what_a_search_read_is_noted_and_makes_the_last_reading_known(self):
        path = self.tmp / "jobs.json"
        path.write_text(json.dumps([{"company": "Fictional Co", "title": "Plumber", "description": "Pipes."}]), encoding="utf-8")
        discovery.run(self.ws, [{"kind": "file", "board": str(path)}], [])
        note = discovery.load(self.ws)["last_search"]
        self.assertEqual((note["read"], note["failed"]), (1, 0))
        self.assertLessEqual(note["new"], note["matched"])
        self.assertEqual(service.overview(self.ws)["last_search"]["read"], 1)
        self.assertTrue(service.overview(self.ws)["last_discovery"])

    def test_the_job_reports_where_it_has_got_to_and_can_be_asked_to_stop(self):
        job = server.Job()
        self.assertFalse(job.snapshot()["cancelling"])
        job.cancel()  # nothing runs: nothing to stop
        self.assertFalse(boards.WATCH["stop"].is_set())
        job.update(running=True)
        job.cancel()
        self.assertTrue(job.snapshot()["cancelling"])
        self.assertTrue(boards.WATCH["stop"].is_set())
        boards.WATCH["stop"].clear()


class OpenPoints(helpers.WorkspaceCase):
    DEMO = False
    DESCRIPTION = ("Support agent in Toronto.\nYou must have the legal right to work in Canada.\n"
                   "Bachelor's degree required. 2 years of experience in customer support required.\n")

    def setUp(self):
        super().setUp()
        self.id = service.add_vacancy(self.ws, {"company": "Maple (fictional)", "title": "Support Agent",
                                                "description": self.DESCRIPTION, "country": "CA"})["id"]
        folder = service.documents_folder(self.ws, self.id)
        (folder / "cv.md").write_text("# Jonas Testfall\n\nSupport work.\n", encoding="utf-8")

    def test_a_requirement_of_the_posting_is_answered_by_choice_and_a_legal_one_says_so(self):
        review = service.approval_review(self.ws, self.id)
        legal = [q for q in review["questions"] if "right to work" in q["text"]]
        self.assertEqual(len(legal), 1)
        self.assertTrue(legal[0]["legal"])
        self.assertEqual([c[0] for c in legal[0]["choices"]], ["yes", "no"])  # nothing is "related" about a right to work
        degree = next(q for q in review["questions"] if "bachelor" in q["text"].lower())
        self.assertFalse(degree["legal"])
        self.assertTrue(degree["choices"])

    def test_no_to_a_legal_requirement_needs_the_understood_sentence(self):
        review = service.approval_review(self.ws, self.id)
        answers = {q["key"]: "Yes, I meet this." for q in review["questions"]}
        legal = next(q for q in review["questions"] if q["legal"])
        answers[legal["key"]] = "No, I do not meet this."
        body = {"digest": review["digest"], "answers": answers, "word": service.CONFIRM_WORD}
        with self.assertRaises(WorkspaceError) as refused:
            service.check_approval(self.ws, self.id, body)
        self.assertIn("legal requirement", str(refused.exception))
        answers[legal["key"]] = "No, I do not meet this. " + service.UNDERSTOOD
        service.check_approval(self.ws, self.id, body)  # now it is the person's informed answer


if __name__ == "__main__":
    unittest.main()
