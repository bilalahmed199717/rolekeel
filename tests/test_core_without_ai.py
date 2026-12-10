"""The core workflow must work without the AI package or any model library. It runs in a fresh interpreter that refuses
to import them, so nothing another test has already imported can hide a dependency."""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from helpers import REPO

import rolekeel

SCRIPT = r'''
import http.client, json, sys, threading
from importlib.abc import MetaPathFinder
from pathlib import Path

BLOCKED = ("rolekeel.ai", "anthropic", "openai", "ollama", "transformers", "torch", "sentence_transformers",
           "llama_cpp")


class Block(MetaPathFinder):
    def find_spec(self, name, path=None, target=None):
        if any(name == b or name.startswith(b + ".") for b in BLOCKED):
            raise ImportError("blocked by the test: " + name)


sys.meta_path.insert(0, Block())
sys.path.insert(0, sys.argv[1])
root = Path(sys.argv[2])
try:
    import rolekeel.ai
except ImportError:
    pass
else:
    raise SystemExit("the block does not work")

from rolekeel import server, service, storage
from rolekeel.workspace import Workspace

ws = Workspace.create(root / "data")
service.save_setup(ws, {"name": "Jonas Testfall", "country": "DE", "city": "Berlin", "email": "jonas@example.org",
                        "skills": ["SQL", "Excel"], "work_authorisation": ["DE"], "languages": {"english": "c1"},
                        "years_experience": 1})
service.start_facts(ws)

posting = root / "vacancy.json"
storage.write_json(posting, {"company": "Alder Analytics", "title": "Data Analyst", "country": "DE",
                             "location": "Berlin", "description": "We need SQL and English."})
ws.add_vacancy("alder", storage.read_json(posting))

app = server.create(ws, port=0, token="t", report=print, confirm=lambda text: True)
threading.Thread(target=app.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True).start()
port = app.server_address[1]


def call(path, body=None):
    connection = http.client.HTTPConnection("127.0.0.1", port, timeout=30)
    headers = {"X-Rolekeel-Token": "t", "Origin": f"http://127.0.0.1:{port}", "Content-Type": "application/json"}
    connection.request("GET" if body is None else "POST", path, None if body is None else json.dumps(body), headers)
    response = connection.getresponse()
    data = json.loads(response.read())
    connection.close()
    assert response.status == 200, (path, response.status, data)
    return data


assert call("/api/vacancy?id=alder")["decision"] in ("ELIGIBLE", "REVIEW")
assert [i["id"] for i in call("/api/shortlist")["items"]] == ["alder"]
call("/api/vacancy/cv", {"id": "alder"})
review = call("/api/vacancy/review?id=alder")
assert not review["blockers"], review["blockers"]
answers = {q["key"]: "checked on the posting" for q in review["questions"]}
call("/api/vacancy/approve", {"id": "alder", "digest": review["digest"], "word": "APPROVE", "answers": answers})
call("/api/vacancy/submitted", {"id": "alder", "note": "", "cv": ""})
assert call("/api/stats")["overall"]["applications"] == 1
app.shutdown()
app.server_close()
assert not [m for m in sys.modules if m.startswith("rolekeel.ai")]
print("core workflow done")
'''


class CoreWorkflowWithoutAI(unittest.TestCase):
    @unittest.expectedFailure  # cli.py and demo.py import rolekeel.ai at the top: the command cannot start without it
    def test_the_command_line_starts(self):
        self.run_blocked(SCRIPT.split("from rolekeel import server")[0] + "import rolekeel.cli\nprint('core workflow done')")

    def test_setup_to_statistics(self):
        self.run_blocked(SCRIPT)

    def run_blocked(self, script):
        package = str(Path(rolekeel.__file__).resolve().parents[1])  # the same copy the other tests use
        with tempfile.TemporaryDirectory() as folder:
            env = {**os.environ, "ROLEKEEL_CONFIG_DIR": str(Path(folder) / "config")}
            env.pop("ROLEKEEL_HOME", None)
            done = subprocess.run([sys.executable, "-c", script, package, folder], capture_output=True, text=True,
                                  env=env, cwd=REPO / "tests", timeout=120)
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        self.assertIn("core workflow done", done.stdout)


if __name__ == "__main__":
    unittest.main()
