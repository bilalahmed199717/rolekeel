"""The workspace: the one folder that holds your personal data. It lives OUTSIDE the source repository.

Resolution order: --workspace, then the ROLEKEEL_HOME environment variable, then the folder chosen in the settings
(settings.py), then ~/.rolekeel.
"""
import json
import os
import re
import tomllib
from importlib import resources
from pathlib import Path

from . import authorisation, facts, sandbox, settings, storage, upgrade
from .schema import WorkspaceError, check_profile, check_vacancy

ID_PATTERN = re.compile(r"^[a-z0-9][a-z0-9-]{0,63}$")
DEMO_NAME = "Mira Solberg"  # the fictional person of the demo
PLACEHOLDER_NAME = "Your Name"  # as in a new profile.toml
# People in the demo and in examples/profiles: nobody may apply as one of them.
FICTIONAL_NAMES = (DEMO_NAME, "Hamza Example", "Jordan Sample", "Priya Placeholder", "Lucia Ejemplo")


def default_path(explicit=None):
    chosen = explicit or os.environ.get("ROLEKEEL_HOME") or settings.load().get("workspace")
    if not chosen:
        chosen = sandbox.root() / "workspace" if sandbox.active() else Path.home() / ".rolekeel"
    return sandbox.check(chosen, "The data folder")


def source_checkout_above(path):
    """The Rolekeel source checkout that contains `path`, if any."""
    for folder in (path, *path.parents):
        if (folder / "src" / "rolekeel" / "__init__.py").is_file():
            return folder
        project = folder / "pyproject.toml"
        if project.is_file() and re.search(r'^name\s*=\s*"rolekeel"', project.read_text(encoding="utf-8", errors="replace"), re.M):
            return folder
    return None


def refuse_inside_source(root):
    """Demo workspaces too: nothing stops real data being added to one later."""
    if source_checkout_above(root):
        raise WorkspaceError("Refusing to use a workspace inside the Rolekeel source folder: your data could be "
                             "committed. Choose a folder outside the repository.")


def demo_resource(*parts):
    return resources.files("rolekeel").joinpath("demo_data", *parts)


def _copy_resources(source, target):
    """Copy packaged example files; works whether the package is a folder or one archive file."""
    target.mkdir(parents=True, exist_ok=True)
    for item in source.iterdir():
        if item.is_dir():
            _copy_resources(item, target / item.name)
        else:
            (target / item.name).write_bytes(item.read_bytes())


class Workspace:
    def __init__(self, root):
        sandbox.check(root, "The data folder")
        self.root = Path(root)
        self.profile_path = self.root / "profile.toml"
        self.vacancies = self.root / "vacancies"
        self.documents = self.root / "documents"
        self.assessments = self.root / "assessments"
        self.prompts = self.root / "prompts"
        self.tracker_path = self.root / "tracker.json"
        self.approvals_path = self.root / "approvals.jsonl"
        self.marker_path = self.root / "workspace.json"
        self.facts_path = self.root / "facts.toml"

    # ------------------------------------------------------------------------------------------------ lifecycle
    @classmethod
    def open(cls, explicit=None, upgrade_old=None):
        """`upgrade_old`: None (every start that asks nothing: command line, daily run, browser start) stops at a folder
        written by an earlier version, before anything is written; True takes it over (copied and checked first, then
        stamped), which only the window's question and `--upgrade-data` do; False leaves it alone (the installer's
        commands, which only name the folder)."""
        ws = cls(default_path(explicit))
        refuse_inside_source(ws.root)
        if not ws.marker_path.is_file():
            raise WorkspaceError("No workspace found. Create one with: rolekeel init  (or try: rolekeel demo)")
        if upgrade_old:
            upgrade.take_over(ws.root)
        elif upgrade_old is None and upgrade.gate(ws.root):
            upgrade.take_over(ws.root)
        return ws

    @classmethod
    def create(cls, explicit=None, demo=False):
        root = default_path(explicit)
        refuse_inside_source(root)
        ws = cls(root)
        if ws.marker_path.is_file():
            raise WorkspaceError("A workspace already exists there; nothing was changed.")
        if root.exists() and any(root.iterdir()):
            raise WorkspaceError("That folder is not empty; choose a new folder.")
        for folder in (ws.vacancies, ws.documents, ws.assessments, ws.prompts):
            folder.mkdir(parents=True, exist_ok=True)
        template = "profile.toml" if demo else "template.toml"
        storage.write_text(ws.profile_path, demo_resource(template).read_text(encoding="utf-8"))
        records = []
        if demo:
            storage.write_text(ws.facts_path, demo_resource("facts.toml").read_text(encoding="utf-8"))
            records = json.loads(demo_resource("tracker.json").read_text(encoding="utf-8"))
            _copy_resources(demo_resource("vacancies"), ws.vacancies)
            _copy_resources(demo_resource("documents"), ws.documents)
        storage.write_json(ws.tracker_path, records)
        storage.write_json(ws.marker_path, {"schema": 1, "demo": bool(demo), "format": upgrade.FORMAT})
        return ws

    # ------------------------------------------------------------------------------------------------ reading
    @property
    def is_demo(self):
        return bool(storage.read_json(self.marker_path).get("demo"))

    def profile(self):
        # the file is read and checked once until it (or facts.toml) changes; today's date is applied each time
        data = storage.parsed(self.profile_path, self._read_profile, extra=(storage.stamp_of(self.facts_path),))
        return authorisation.normalise(data)

    def _read_profile(self, path):
        try:
            data = tomllib.loads(path.read_text(encoding="utf-8-sig"))
        except FileNotFoundError:
            raise WorkspaceError("profile.toml is missing")
        except tomllib.TOMLDecodeError as error:
            raise WorkspaceError(f"profile.toml is not valid TOML: {error}")
        except UnicodeDecodeError:
            raise WorkspaceError("profile.toml is not UTF-8 text. Save it as UTF-8 and try again.")
        check_profile(data)
        try:  # papers you recorded as facts ("Führungszeugnis vorhanden") answer the check a posting asks for
            held = [f["name"] for f in facts.load(self) if f["status"] in facts.CLAIMABLE
                    and f["kind"] in ("qualification", "other")]
        except (WorkspaceError, OSError):
            held = []  # a damaged facts.toml is reported where it is read
        if held:
            data["shown_facts"] = held
        return data

    @staticmethod
    def check_id(vacancy_id):
        if not ID_PATTERN.match(vacancy_id or ""):
            raise WorkspaceError("A vacancy id uses only a-z, 0-9 and '-' (at most 64 characters).")
        return vacancy_id

    def vacancy(self, vacancy_id):
        path = self.vacancies / f"{self.check_id(vacancy_id)}.json"
        if not path.is_file():
            raise WorkspaceError(f"No vacancy '{vacancy_id}'. See: rolekeel list")
        data = storage.read_json(path)
        check_vacancy(data, path.name)
        for field in ("company", "title", "description"):
            if not str(data.get(field) or "").strip():
                raise WorkspaceError(f"{path.name}: a vacancy needs a non-empty '{field}'.")
        data["id"] = vacancy_id
        from .places import with_source_country  # places reads rules that read this module

        return with_source_country(data)  # read, never written back: an approval covers the file's bytes

    def vacancy_ids(self):
        return sorted(p.stem for p in self.vacancies.glob("*.json") if ID_PATTERN.match(p.stem))

    def add_vacancy(self, vacancy_id, data):
        path = self.vacancies / f"{self.check_id(vacancy_id)}.json"
        if path.exists():
            raise WorkspaceError(f"Vacancy '{vacancy_id}' already exists; nothing was changed.")
        check_vacancy(data, f"vacancy {vacancy_id}")
        for field in ("company", "title", "description"):
            if not str(data.get(field) or "").strip():
                raise WorkspaceError(f"A vacancy needs a non-empty '{field}'.")
        storage.write_json(path, {k: v for k, v in data.items() if k != "id"})
        (self.documents / vacancy_id).mkdir(parents=True, exist_ok=True)
        return path

    def relative(self, path):
        """Paths are always shown relative to the workspace, so output never exposes your folder names."""
        return Path(path).relative_to(self.root).as_posix()
