"""Discovery and verification, history and statistics, shortlist, open questions, documents and stated requirements.

All people and employers are fictional; no test uses the network."""
import io
import json
import tomllib
import unittest
import zipfile
from contextlib import redirect_stderr, redirect_stdout
from datetime import date, timedelta
from unittest import mock

from helpers import REPO, WorkspaceCase

from rolekeel import (analytics, approvals, boards, cli, discovery, documents, duplicates, facts, history, location,
                      requirements, screening, shortlist, storage, tracker)
from rolekeel.rules import compare, geography, stated
from rolekeel.schema import WorkspaceError, check_profile

DAY = date(2030, 3, 4)


def run_cli(*argv):
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = cli.main(list(argv))
    return code, out.getvalue(), err.getvalue()


def listing(*numbers, title="Data Analyst"):
    return [{"company": "Harbor Test", "title": f"{title} {n}", "description": "English. Python.", "country": "DE",
             "requisition_id": str(n), "url": f"https://jobs.example.com/{n}",
             "published": (date(2030, 1, 1) + timedelta(days=n)).isoformat()} for n in numbers]


def serving(jobs):
    return lambda kind, board, company="": [dict(j) for j in jobs]


def failing(kind, board, company=""):
    raise boards.SourceError("The source answered 503.")


class Real(WorkspaceCase):
    DEMO = False

    def add(self, vacancy_id="v1", **fields):
        data = {"company": "Acme", "title": "Analyst", "country": "DE", "description": "English.", **fields}
        self.ws.add_vacancy(vacancy_id, data)
        return self.ws.vacancy(vacancy_id)

    def cv(self, vacancy_id="v1", text="Skills and experience\n", name="cv.md"):
        path = self.ws.documents / vacancy_id / name
        storage.write_text(path, text)
        return path


class Discovery(Real):
    SOURCE = {"kind": "greenhouse", "board": "harbor"}

    def run_once(self, fetch, day=DAY, source=None, lanes=(), **options):
        (summary,) = discovery.run(self.ws, [source or self.SOURCE], list(lanes), today=day, fetch=fetch, **options)
        return summary

    def entry(self, number):
        state = discovery.load(self.ws)
        return next(e for e in state["vacancies"].values() if e["requisition_id"] == str(number))

    def test_a_limit_counts_only_new_vacancies_and_takes_the_newest_first(self):
        source = {**self.SOURCE, "limit": 2}
        first = self.run_once(serving(listing(1, 2, 3, 4, 5)), source=source)
        self.assertEqual([i.rsplit("-", 1)[-1] for i in first["added"]], ["5", "4"])
        self.assertEqual(first["waiting"], 3)
        second = self.run_once(serving(listing(1, 2, 3, 4, 5)), source=source, everything=True)
        self.assertEqual([i.rsplit("-", 1)[-1] for i in second["added"]], ["3", "2"])

    def test_gone_from_a_complete_board_is_closed_but_an_unreadable_board_closes_nothing(self):
        self.run_once(serving(listing(1, 2)))
        self.run_once(failing, day=DAY + timedelta(1))
        self.assertEqual(self.entry(1)["status"], discovery.INACCESSIBLE)
        self.run_once(serving(listing(2)), day=DAY + timedelta(2))
        self.assertEqual((self.entry(1)["status"], self.entry(2)["status"]), (discovery.CLOSED, discovery.OPEN))
        self.run_once(failing, day=DAY + timedelta(3))
        self.assertEqual(self.entry(1)["status"], discovery.CLOSED)

    def test_a_partial_feed_or_a_suddenly_short_list_proves_no_closure(self):
        feed = {"kind": "rss", "board": "https://jobs.example.com/feed.rss"}
        self.run_once(serving(listing(1, 2)), source=feed)
        self.run_once(serving(listing(2)), day=DAY + timedelta(1), source=feed)
        self.assertEqual(self.entry(1)["status"], discovery.OPEN)
        self.run_once(serving(listing(*range(20, 32))))
        summary = self.run_once(serving(listing(20)), day=DAY + timedelta(1))
        self.assertEqual(summary["closed"], 0)
        self.assertEqual(self.entry(25)["status"], discovery.UNVERIFIED)

    def test_unproductive_sources_rest_and_a_changed_filter_wakes_them(self):
        calls = []

        def count(kind, board, company=""):
            calls.append(board)
            return []

        for offset in range(3):
            self.run_once(count, day=DAY + timedelta(offset))
        resting = self.run_once(count, day=DAY + timedelta(3))
        self.assertIn("resting_until", resting)
        self.assertEqual(len(calls), 3)
        self.run_once(count, day=DAY + timedelta(3), source={**self.SOURCE, "match": "analyst"})
        self.assertEqual(len(calls), 4)

    def test_lanes_follow_titles_and_exclusions(self):
        lanes = [{"name": "data", "titles": ["data analyst"], "exclude_titles": ["senior"]},
                 {"name": "support", "titles": ["support"]}]
        jobs = listing(1) + listing(2, title="Senior Data Analyst") + listing(3, title="IT Support") \
            + listing(4, title="Chef")
        summary = self.run_once(serving(jobs), lanes=lanes)
        self.assertEqual(summary["matching"], 2)
        self.assertEqual(sorted(e["lane"] for e in discovery.load(self.ws)["vacancies"].values()), ["data", "support"])

    def test_verification_goes_stale_and_never_turns_a_closure_back_on_silence(self):
        self.run_once(serving(listing(1)))
        entry = self.entry(1)
        self.assertEqual(discovery.verification(entry, DAY + timedelta(1)), discovery.OPEN_NOW)
        self.assertEqual(discovery.verification(entry, DAY + timedelta(5)), discovery.OPEN_STALE)
        vacancy_id = self.ws.vacancy_ids()[0]
        discovery.record_observation(self.ws, vacancy_id, discovery.CLOSED, today=DAY)
        (result,) = discovery.verify(self.ws, [vacancy_id], today=DAY,
                                     check=lambda *a: (discovery.INACCESSIBLE, "timeout"))
        self.assertEqual(result[1], discovery.CLOSED)


class Boards(unittest.TestCase):
    def test_new_source_formats(self):
        ashby = {"jobs": [{"id": "a1", "title": "Analyst", "descriptionPlain": "Work.", "isRemote": True,
                           "jobUrl": "https://jobs.example.com/a1", "publishedAt": "2030-01-02T10:00:00Z",
                           "address": {"postalAddress": {"addressCountry": "Germany"}}},
                          {"id": "a2", "title": "Hidden", "descriptionPlain": "x", "isListed": False}]}
        (job,) = boards.parse("ashby", "acme", ashby)
        self.assertEqual((job["country"], job["arrangement"], job["published"]), ("DE", "remote", "2030-01-02"))
        xml = (b"<workzag-jobs><position><id>7</id><name>Analyst</name><office>Berlin</office><jobDescriptions>"
               b"<jobDescription><name>Tasks</name><value>&lt;p&gt;Reports&lt;/p&gt;</value></jobDescription>"
               b"</jobDescriptions></position></workzag-jobs>")
        (job,) = boards.fetch("personio", "acme", get=lambda url, timeout: xml)
        self.assertEqual((job["requisition_id"], job["url"]), ("7", "https://acme.jobs.personio.de/job/7"))
        self.assertIn("Reports", job["description"])
        (job,) = boards.parse("jobicy", "data", {"jobs": [{"id": 5, "jobTitle": "A &amp; B", "companyName": "C",
                                                           "jobDescription": "<p>Work</p>", "url": "https://x.example/5"}]})
        self.assertEqual((job["title"], job["arrangement"]), ("A & B", "remote"))

    def test_feeds_respect_robots_and_refuse_entities(self):
        feed = (b"<rss><channel><item><title>Analyst</title><link>https://jobs.example.com/9</link>"
                b"<description>Work</description><guid>9</guid></item></channel></rss>")

        def site(robots, body=feed):
            return lambda url, timeout: robots if url.endswith("/robots.txt") else body

        allowed = boards.fetch("rss", "https://jobs.example.com/feed", get=site(b""))
        self.assertEqual(allowed[0]["title"], "Analyst")
        with self.assertRaises(boards.SourceError):
            boards.fetch("rss", "https://jobs.example.com/feed", get=site(b"User-agent: *\nDisallow: /"))
        bomb = b'<!DOCTYPE x [<!ENTITY a "aaaa">]><rss></rss>'
        with self.assertRaises(boards.SourceError):
            boards.fetch("rss", "https://jobs.example.com/feed", get=site(b"", bomb))

    def test_one_vacancy_is_closed_only_when_the_board_itself_answers(self):
        def answering(single, board_answers=True):
            def get(url, timeout):
                if url.endswith("/jobs/9"):
                    raise boards.SourceError("x", single)
                if not board_answers:
                    raise boards.SourceError("x", "gone")
                return json.dumps({"jobs": []}).encode()
            return get

        check = lambda get: boards.check_one("greenhouse", "acme", "9", get=get)[0]
        self.assertEqual(check(answering("gone")), "closed")
        self.assertEqual(check(answering("gone", board_answers=False)), "inaccessible")
        self.assertEqual(check(answering("refused")), "inaccessible")
        self.assertEqual(check(answering("unreachable")), "inaccessible")


class History(Real):
    HEADER = "company;title;status;applied_on;category\n"

    def write(self, text, name="past.csv"):
        path = self.tmp / name
        storage.write_text(path, text)
        return path

    def test_preview_writes_nothing_and_one_bad_row_stops_everything(self):
        before = tracker.records(self.ws)
        good = self.write(self.HEADER + "Acme;Analyst;rejected;2030-01-02;data\n")
        self.assertEqual(len(history.run(self.ws, good, dry_run=True, today=DAY)["added"]), 1)
        bad = self.write(self.HEADER + "Acme;Analyst;rejected;2030-01-02;data\nB;C;applied;02/01/2030;x\n", "bad.csv")
        result = history.run(self.ws, bad, today=DAY)
        self.assertEqual(result["errors"][0][0], 2)
        self.assertEqual(tracker.records(self.ws), before)

    def test_import_is_history_not_a_submission_and_can_be_taken_back(self):
        path = self.write(self.HEADER + "Acme;Analyst;rejected;2030-01-02;data\nBeta;Engineer;applied;;\n")
        history.run(self.ws, path, today=DAY)
        self.assertEqual(storage.read_jsonl(self.ws.approvals_path), [])
        self.assertEqual({r["origin"] for r in tracker.records(self.ws)}, {"imported"})
        self.assertEqual(len(history.run(self.ws, path, today=DAY)["skipped"]), 2)
        engineer = next(r for r in tracker.records(self.ws) if r["company"] == "Beta")
        tracker.save(self.ws, engineer, "interview")
        removed, kept, backup = history.undo(self.ws)
        self.assertEqual((removed, kept), (1, 1))
        self.assertTrue((self.ws.root / backup).is_file())
        self.assertEqual([r["company"] for r in tracker.records(self.ws)], ["Beta"])
        with self.assertRaises(WorkspaceError):
            history.undo(self.ws)

    def test_statistics_give_no_percentage_for_a_handful_and_no_causes(self):
        rows = [{"id": str(i), "company": "A", "title": "B", "status": "applied", "applied_on": "2030-01-01"}
                for i in range(4)]
        rows.append({"id": "r", "company": "A", "title": "B", "status": "rejected", "applied_on": "2030-01-01"})
        rows.append({"id": "s", "company": "A", "title": "B", "status": "seen"})
        data = analytics.summary(rows, today=DAY)
        self.assertEqual((data["overall"]["applications"], data["overall"]["responses"]), (5, 1))
        self.assertEqual(len(data["follow_up"]), 4)
        text = "\n".join(analytics.report(data))
        self.assertNotIn("%", text)
        self.assertIn("do not show why", text)


    def test_one_source_has_one_name_and_lanes_fill_a_missing_category(self):
        rows = [{"id": str(i), "company": "A", "title": "Data Analyst", "status": "applied", "source": source}
                for i, source in enumerate(("Jobs.de", "jobs.de", "Jobs.de: https://x.example/1", "Jobs.de Germany"))]
        data = analytics.summary(rows, today=DAY, category_of=lambda title: "data")
        self.assertEqual(list(data["by_source"]), ["Jobs.de"])
        self.assertEqual(list(data["by_category"]), ["data"])


class Shortlist(Real):
    def test_only_open_possible_new_vacancies_in_an_explained_order(self):
        self.add("unchecked", company="One", description="English. Python.")
        self.add("confirmed", company="Two", description="English.")
        self.add("closed", company="Three")
        self.add("blocked", company="Four", description="Fluent German is required.")
        self.add("done", company="Five")
        storage.write_text(self.ws.vacancies / "broken.json", "{")
        discovery.record_observation(self.ws, "confirmed", discovery.OPEN, today=DAY)
        discovery.record_observation(self.ws, "closed", discovery.CLOSED, today=DAY)
        tracker.save(self.ws, self.ws.vacancy("done"), "rejected")
        items, left_out = shortlist.build(self.ws, today=DAY)
        self.assertEqual([i["id"] for i in items], ["confirmed", "unchecked"])
        self.assertEqual(left_out, {"already handled": 1, "closed": 1, "blocked": 1, "unreadable": 1})
        self.assertIn("Nobody has checked", " ".join(items[1]["uncertain"]))
        self.assertIn("rolekeel verify unchecked --seen", items[1]["next"])


    def test_a_location_naming_only_other_countries_ranks_lower_but_is_kept(self):
        for vacancy_id, location_line in (("abroad", "Remote, Australia"), ("here", "Remote, Germany or Poland")):
            self.add(vacancy_id, company=vacancy_id, country="AU" if vacancy_id == "abroad" else "",
                     location=location_line, arrangement="remote")
        items, left_out = shortlist.build(self.ws, today=DAY)
        self.assertEqual([i["id"] for i in items], ["here", "abroad"])
        self.assertIn("names AU", items[1]["uncertain"][0])
        self.assertEqual(left_out, {})


class OpenQuestions(Real):
    def test_each_question_needs_a_real_answer_and_a_new_question_voids_the_approval(self):
        self.add()
        self.cv()
        self.assertEqual(approvals.review(self.ws, "v1")["conditions"], [])
        discovery.record_observation(self.ws, "v1", discovery.CLOSED)
        package = approvals.review(self.ws, "v1")
        ((key, text),) = package["conditions"]
        self.assertIn("closed", text)
        for answers in (None, {key: "ok"}):
            with self.assertRaises(WorkspaceError):
                approvals.approve(self.ws, "v1", package["line"], answers=answers)
        record = approvals.approve(self.ws, "v1", package["line"], answers={key: "the employer reopened it"})
        self.assertEqual(record["answers"][0]["answer"], "the employer reopened it")
        discovery.record_observation(self.ws, "v1", discovery.OPEN)
        with self.assertRaises(WorkspaceError):
            approvals.record_submitted(self.ws, "v1")


class Documents(Real):
    NAMESPACE = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"

    def docx(self, text, name="cv.docx"):
        path = self.ws.documents / "v1" / name
        with zipfile.ZipFile(path, "w") as archive:
            archive.writestr("word/document.xml", f'<w:document xmlns:w="{self.NAMESPACE}"><w:body><w:p><w:r>'
                             f"<w:t>{text}</w:t></w:r></w:p></w:body></w:document>")
        return path

    def check(self):
        return documents.check(self.ws, "v1", self.ws.profile())

    def test_word_files_are_read(self):
        self.add()
        self.docx("other@elsewhere.example")
        self.assertIn("does not match", " ".join(self.check()["problems"]))

    def test_nothing_unreadable_passes_silently(self):
        self.add()
        self.cv(text="not a zip archive", name="broken.docx")
        self.cv(text="x", name="portfolio.odt")
        result = self.check()
        self.assertIn("broken.docx", " ".join(result["problems"]))
        self.assertIn("portfolio.odt", " ".join(result["unchecked"]))

    def test_a_pdf_without_the_reader_has_to_be_acknowledged(self):
        self.add()
        self.cv(text="%PDF-1.4", name="cv.pdf")
        with mock.patch.dict("sys.modules", {"pypdf": None}):
            self.assertIn("optional reader", " ".join(self.check()["unchecked"]))
            self.assertTrue(approvals.review(self.ws, "v1")["conditions"])

    def test_how_a_pdf_reader_s_answers_are_treated(self):
        """A stand-in for pypdf, so this runs without it; test_optional_readers uses the real library."""
        self.add()
        self.cv(text="%PDF-1.4", name="cv.pdf")

        def reader(pages, encrypted=False):
            page = lambda text: mock.Mock(extract_text=lambda: text)
            found = mock.Mock(is_encrypted=encrypted, pages=[page(t) for t in pages], decrypt=lambda password: 0)
            errors = mock.Mock(DependencyError=type("DependencyError", (Exception,), {}))
            return mock.patch.dict("sys.modules", {"pypdf": mock.Mock(PdfReader=lambda path: found, errors=errors)})

        long = "Experience and education of the applicant. "
        with reader([long + "other@elsewhere.example"]):
            self.assertIn("does not match", " ".join(self.check()["problems"]))
        with reader([long], encrypted=True):
            self.assertIn("password-protected", " ".join(self.check()["problems"]))
        with reader(["", ""]):
            self.assertIn("a scan?", " ".join(self.check()["unchecked"]))
        with reader([long, ""]):
            self.assertIn("page(s) 2", " ".join(self.check()["unchecked"]))

    def test_unsupported_facts_cannot_be_claimed_and_verified_needs_a_file(self):
        self.add()
        self.cv(text="Built with Kubernetes.\n")
        storage.write_text(self.ws.facts_path, '[[fact]]\nkind = "skill"\nname = "Kubernetes"\nstatus = "inferred"\n')
        self.assertIn("inferred", " ".join(self.check()["problems"]))
        storage.write_text(self.ws.facts_path, '[[fact]]\nkind = "education"\nname = "BSc"\nstatus = "verified"\n'
                                               'evidence = "../outside.pdf"\n')
        with self.assertRaises(WorkspaceError):
            facts.load(self.ws)


class QuotedRequirements(Real):
    TEXT = "You will build reports. A security clearance is required for this role."

    def reply(self, quote, mandatory=True):
        return json.dumps({"vacancy_id": "v1", "requirements": [
            {"type": "other", "mandatory": mandatory, "summary": "clearance", "quote": quote}]})

    def test_only_quoted_text_counts_and_it_changes_no_decision(self):
        vacancy = self.add(description=self.TEXT)
        accepted, rejected = requirements.parse(self.reply("Applicants need a PhD"), vacancy)
        self.assertEqual((accepted, len(rejected)), ([], 1))
        accepted, _ = requirements.parse(self.reply("A security clearance is required"), vacancy)
        requirements.save(self.ws, vacancy, accepted, "test")
        found = requirements.stored(self.ws, "v1", vacancy)
        self.assertEqual([s for s, _ in found], ["note"])
        profile = self.ws.profile()
        self.assertEqual(screening.assess(vacancy, profile, found)["decision"],
                         screening.assess(vacancy, profile)["decision"])
        self.assertEqual(screening.assess(vacancy, profile, [("block", "x")])["decision"], screening.REVIEW)
        self.assertEqual(requirements.stored(self.ws, "v1", {**vacancy, "description": "Changed."}), [])


class StatedRequirements(unittest.TestCase):
    PROFILE = {"location": {"country": "PK", "relocate": "no"}, "qualifications": ["BSc Computer Science"],
               "test_scores": {"ielts": 6.0}, "needs_sponsorship": ["US"], "citizenships": ["PK"]}

    def severities(self, text, profile=None):
        # degrees are typed requirements now, so the whole decision is read; notes and unrelated questions are left out
        vacancy = {"title": "Analyst", "description": text}
        found = stated.reasons(vacancy, profile or self.PROFILE) + geography.findings(vacancy, profile or self.PROFILE)[0]
        typed = compare.requirements(vacancy, profile or self.PROFILE)
        degrees = [r for r in typed if r["type"] == "degree_level"]
        found += compare.findings(degrees, profile or self.PROFILE)
        return sorted({severity for severity, _ in found})

    def test_plain_requirements_block_and_softer_wording_does_not(self):
        for text in ("Applicants must be based in Germany.", "IELTS 7.0 is required.", "A PhD is required.",
                     "You must have the right to work in the US.", "You must be a US citizen."):
            self.assertEqual(self.severities(text), ["block"], text)
        for text in ("Ideally you are based in Germany.", "A PhD or equivalent experience is required.",
                     "A Master's degree is required."):
            self.assertNotIn("block", self.severities(text), text)

    def test_words_that_only_look_like_degrees_are_ignored(self):
        for text in ("A driving licence is required.", "A certified Scrum Master is required.",
                     "Experience with master data is a must.", "You must have a passion for product promotion.",
                     "Knowledge of MS Office is required."):
            self.assertEqual(self.severities(text), [], text)

    def test_degree_abbreviations_are_recognised(self):
        for text in ("A B.S. in Computer Science is required.", "A BA is required.", "B.Tech degree is mandatory."):
            self.assertEqual(self.severities(text, {"qualifications": ["A-levels"]}), ["review"], text)
            self.assertEqual(self.severities(text), [], text)


class Policies(unittest.TestCase):
    def test_the_experience_policy_is_yours(self):
        vacancy = {"title": "Analyst", "description": "At least 4 years of experience required."}
        decide = lambda **policy: screening.experience(vacancy, {"years_experience": 1, "screening": policy})[0][0]
        self.assertEqual(decide(), "review")
        self.assertEqual(decide(experience_shortfall="block"), "block")
        self.assertEqual(decide(experience_tolerance_years=3), "note")

    def test_a_weekly_hour_limit_answers_the_question_only_when_hours_are_stated(self):
        profile = {"location": {"country": "DE"}, "work_authorisation": ["DE"],
                   "authorisation_conditions": {"DE": "student permit"}, "authorisation_hours": {"DE": 20}}
        decide = lambda text: [s for s, _ in location.reasons({"country": "DE", "description": text}, profile)]
        self.assertNotIn("review", decide("16-20 hours per week."))
        self.assertIn("review", decide("40 hours per week."))
        self.assertIn("review", decide("Part-time position."))


class FoundByReview(Real):
    """Defects an independent review reproduced before release."""

    def decide(self, text, **profile):
        base = {"location": {"country": "DE", "relocate": "no"}, "years_experience": 2}
        return screening.assess({"title": "Analyst", "country": "DE", "description": text}, {**base, **profile})

    def severities(self, text, profile, **vacancy):
        return {s for s, _ in stated.reasons({"title": "Analyst", "description": text, **vacancy}, profile)}

    def test_decimal_scores_and_years_that_are_not_scores(self):
        self.assertEqual(self.severities("IELTS 6.5 is required.", {"test_scores": {"ielts": 6.0}}), {"block"})
        self.assertEqual(self.severities("Attach an IELTS certificate issued after 2024.",
                                         {"test_scores": {"ielts": 7}}), set())

    def test_decimal_weekly_hours(self):
        for text in ("37,5 Stunden pro Woche.", "37.5 hours per week."):
            self.assertEqual(location.weekly_hours({"description": text}), 37.5, text)

    def test_the_largest_experience_demand_counts(self):
        text = "3 years of experience with Excel. Minimum 10 years of experience in management required."
        found = screening.experience({"title": "A", "description": text},
                                     {"years_experience": 2, "screening": {"experience_shortfall": "block"}})
        self.assertEqual(found[0][0], "block")

    def test_blocks_survive_truncation_and_do_not_come_from_loose_wording(self):
        me = {"location": {"country": "AT", "relocate": "no"}, "citizenships": ["AT"], "needs_sponsorship": ["GB"],
              "qualifications": ["BSc"]}
        many = " ".join(f"Meeting {n} is in CET time zone." for n in range(9))
        self.assertIn("block", self.severities(many + " You must be a US citizen.", me))
        for text in ("Working with researchers holding a PhD, strong Python is required.",
                     "You must be based in Germany, Austria and Switzerland.",
                     "You must be a US citizen/green card holder."):
            self.assertNotIn("block", self.severities(text, me), text)
        self.assertNotIn("block", self.severities("You must have the right to work in the UK.", me, sponsorship="offered"))

    def test_an_application_is_not_dropped_for_a_vacancy_only_seen(self):
        vacancy = self.add("acme", url="https://jobs.example.com/a1")
        tracker.save(self.ws, vacancy, "seen")
        path = self.tmp / "past.json"
        row = {"company": "Acme", "title": "Analyst", "url": "https://jobs.example.com/a1"}
        storage.write_json(path, [{**row, "status": "applied"},
                                  {**row, "company": "B", "url": "", "status": "applied", "country": "DE"},
                                  {**row, "company": "B", "url": "", "status": "applied", "country": "GB"}])
        self.assertEqual(len(history.run(self.ws, path)["added"]), 3)
        self.assertEqual(duplicates.check(vacancy, tracker.records(self.ws))["decision"], duplicates.ALREADY_APPLIED)

    def run_board(self, jobs, day, source=None):
        source = source or {"kind": "personio", "board": "harbor", "limit": 50}
        return discovery.run(self.ws, [source], [], today=day, everything=True, fetch=serving(jobs))[0]

    def test_a_shrunken_board_stays_in_doubt_for_several_days(self):
        self.run_board(listing(*range(1, 13)), DAY)
        for offset in (1, 2):
            self.assertEqual(self.run_board(listing(1, 2, 3), DAY + timedelta(offset))["closed"], 0)
        missing = next(i for i in self.ws.vacancy_ids() if i.endswith("-9"))
        (result,) = discovery.verify(self.ws, [missing], today=DAY + timedelta(2),
                                     check=lambda *a: (discovery.CLOSED, "gone"))
        self.assertEqual(result[1], discovery.UNVERIFIED)
        self.assertEqual(self.run_board(listing(1, 2, 3), DAY + timedelta(3))["closed"], 9)

    def test_a_listed_entry_without_a_description_is_not_closed(self):
        xml = (b"<workzag-jobs><position><id>7</id><name>Analyst</name><jobDescriptions></jobDescriptions>"
               b"</position></workzag-jobs>")
        state = boards.check_one("personio", "acme", "7", get=lambda url, timeout: xml)[0]
        self.assertEqual(state, discovery.OPEN)

    def test_a_recorded_closure_stays_until_something_shows_it_open(self):
        self.add()
        discovery.record_observation(self.ws, "v1", discovery.CLOSED)
        state = discovery.load(self.ws)
        state["vacancies"]["v1"].update(source="rss:https://x.example/f", requisition_id="1")
        storage.write_json(self.ws.root / "discovery.json", state)
        discovery.verify(self.ws, ["v1"], check=lambda *a: (discovery.UNVERIFIED, "not listed"))
        self.assertEqual(discovery.load(self.ws)["vacancies"]["v1"]["status"], discovery.CLOSED)
        reply = b'{"jobs": [{"id": 5, "status": "unknown"}], "active": [], "closed": [5]}'
        self.assertEqual(boards.check_one("jobicy", "data", "5", get=lambda u, t: reply)[0], discovery.UNVERIFIED)

    def test_unexpected_source_data_and_settings_are_errors_not_crashes(self):
        for kind, payload in (("greenhouse", []), ("greenhouse", {"jobs": None}), ("lever", {"ok": False}),
                              ("lever", [{"text": "A", "lists": None}])):
            with self.subTest(kind=kind, payload=payload), self.assertRaises(boards.SourceError):
                boards.parse(kind, "acme", payload)
        self.assertEqual(boards.parse("jobicy", "x", {"jobs": [{"id": 1, "jobTitle": "A", "jobDescription": "B"}]}), [])
        for text in ('source = [1]\n', "[[source]]\nkind='lever'\nboard='x'\nlimit='5'\n",
                     "[[source]]\nkind='lever'\nboard='x'\nmatch=5\n"):
            storage.write_text(self.ws.root / "sources.toml", text)
            with self.subTest(text=text), self.assertRaises(WorkspaceError):
                discovery.configuration(self.ws)
        storage.write_text(self.ws.facts_path, '[[fact]]\nkind="skill"\nname=5\nstatus="confirmed"\n')
        with self.assertRaises(WorkspaceError):
            facts.load(self.ws)

    def test_feed_entries_with_similar_links_are_all_imported(self):
        jobs = [{"company": "A", "title": "Data Analyst", "description": "x",
                 "requisition_id": f"https://x.example/jobs/{n}/data-analyst"} for n in (101, 102, 103)]
        summary = self.run_board(jobs, DAY, {"kind": "rss", "board": "https://x.example/f"})
        self.assertEqual(len(summary["added"]), 3)

    def test_outside_text_cannot_hide_anything_or_declare_entities(self):
        screen = io.StringIO()
        with redirect_stdout(screen):
            cli.out("Analyst\x1b[8m hidden \u202etxt")
        self.assertEqual(screen.getvalue(), "Analyst[8m hidden txt\n")
        bomb = '<!DOCTYPE x [<!ENTITY a "aaaa">]><rss>&a;</rss>'.encode("utf-16")
        with self.assertRaises(ValueError):
            storage.parse_xml(bomb)

    def test_the_documented_profile_is_accepted(self):
        text = (REPO / "docs" / "CONFIGURATION.md").read_text(encoding="utf-8")
        check_profile(tomllib.loads(text.split("```toml\n", 1)[1].split("```", 1)[0]))


class Commands(WorkspaceCase):
    def test_the_daily_workflow_runs_offline_on_the_demo(self):
        root = str(self.ws.root)
        with mock.patch("socket.socket.connect", side_effect=AssertionError("network used")):
            code, out, _ = run_cli("daily", "--offline", "-w", root)
            self.assertEqual(code, 0)
            self.assertIn("Junior Data Analyst", out)
            self.assertNotIn(str(self.tmp), out)
            for argv in (("shortlist",), ("stats",), ("facts",), ("dismiss", self.CHOSEN, "--reason", "no")):
                self.assertEqual(run_cli(*argv, "-w", root)[0], 0, argv)
        self.assertNotIn("Junior Data Analyst", run_cli("shortlist", "-w", root)[1])

    def test_approve_asks_each_open_question_at_the_terminal(self):
        root = str(self.ws.root)
        discovery.record_observation(self.ws, self.CHOSEN, discovery.CLOSED)
        package = approvals.review(self.ws, self.CHOSEN)

        class Terminal(io.StringIO):
            def isatty(self):
                return True

        for typed, code in ((["ok"], 2), (["the employer reopened it", package["line"]], 0)):
            screen = Terminal()
            with mock.patch("sys.stdin", Terminal()), mock.patch("sys.stdout", screen),                     mock.patch("sys.stderr", io.StringIO()), mock.patch("builtins.input", side_effect=typed):
                self.assertEqual(cli.main(["approve", self.CHOSEN, "-w", root]), code)
            self.assertIn("Question 1 of 1", screen.getvalue())
        self.assertEqual(len(storage.read_jsonl(self.ws.approvals_path)), 1)

    def test_an_imported_application_can_get_a_later_outcome(self):
        path = self.tmp / "past.json"
        storage.write_json(path, [{"company": "Gamma", "title": "Analyst", "status": "applied",
                                   "applied_on": "2020-05-01", "url": "https://jobs.example.com/g1"}])
        code, out, _ = run_cli("import-history", str(path), "-w", str(self.ws.root))
        self.assertEqual(code, 0, out)
        record = next(r for r in tracker.records(self.ws) if r["company"] == "Gamma")
        self.assertEqual(run_cli("status", record["id"], "interview", "--date", "2020-05-09",
                                 "-w", str(self.ws.root))[0], 0)
        again = {"company": "Gamma", "title": "Analyst", "url": "https://jobs.example.com/g1"}
        self.assertEqual(duplicates.check(again, tracker.records(self.ws))["decision"], duplicates.ALREADY_APPLIED)


if __name__ == "__main__":
    unittest.main()
