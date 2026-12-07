import unittest

import helpers  # noqa: F401

from rolekeel import boards
from rolekeel.workspace import WorkspaceError


class Parsing(unittest.TestCase):
    def test_greenhouse(self):
        payload = {"jobs": [{"id": 4012345, "title": "Data Analyst", "location": {"name": "Berlin"},
                             "absolute_url": "https://boards.example.com/acme/jobs/4012345",
                             "content": "&lt;p&gt;Work with SQL.&lt;/p&gt;&lt;ul&gt;&lt;li&gt;German is a plus&lt;/li&gt;&lt;/ul&gt;"}]}
        job = boards.parse("greenhouse", "acme", payload)[0]
        self.assertEqual(job["description"], "Work with SQL.\n German is a plus")
        self.assertEqual(boards.slug(job), "acme-data-analyst-4012345")

    def test_lever(self):
        payload = [{"id": "ab12-cd34", "text": "Analyst", "categories": {"location": "Hamburg"}, "country": "DE",
                    "hostedUrl": "https://jobs.example.com/acme/ab12", "descriptionPlain": "Intro",
                    "lists": [{"text": "You bring", "content": "<li>Python</li>"}]}]
        job = boards.parse("lever", "acme", payload)[0]
        self.assertEqual((job["country"], job["title"]), ("DE", "Analyst"))
        self.assertIn("Python", job["description"])

    def test_board_name_cannot_change_the_address(self):
        for bad in ("../x", "a/b", "a?b=1", "", "x" * 100):
            with self.assertRaises(WorkspaceError):
                boards.fetch("greenhouse", bad)


if __name__ == "__main__":
    unittest.main()
