"""Shared test setup: import the package from src/ (or the installed one) and build fictional workspaces."""
import os
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
FIXTURES = REPO / "tests" / "fixtures"
if (REPO / "src").is_dir():
    sys.path.insert(0, str(REPO / "src"))

from rolekeel.workspace import Workspace, demo_resource  # noqa: E402

# tests never read or write the real settings of whoever runs them
_SETTINGS = tempfile.TemporaryDirectory()
os.environ["ROLEKEEL_CONFIG_DIR"] = _SETTINGS.name


class WorkspaceCase(unittest.TestCase):
    """A fresh fictional workspace per test; nothing outside a temporary folder is touched."""

    DEMO = True
    CHOSEN = "data-analyst-lumen"

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.tmp = Path(folder.name)
        self.ws = Workspace.create(self.tmp / "ws", demo=self.DEMO)
        if not self.DEMO:  # a real user replaces the fictional person before anything can be approved
            text = demo_resource("profile.toml").read_text(encoding="utf-8").replace("Mira Solberg", "Jonas Testfall")
            self.ws.profile_path.write_text(text, encoding="utf-8")
