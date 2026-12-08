"""Build Rolekeel as one file: dist/Rolekeel.pyzw. Standard library only; nothing is downloaded.

    python scripts/build_app.py [output folder]

With Python 3.11 or newer installed, double-clicking the file on Windows opens the app. With arguments it is the same
command line as `rolekeel`:   python Rolekeel.pyzw shortlist
"""
import shutil
import sys
import tempfile
import zipapp
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
START = '''import sys

if sys.version_info < (3, 11):
    sys.exit("Rolekeel needs Python 3.11 or newer.")

from rolekeel import cli, window

sys.exit(window.main() if len(sys.argv) == 1 else cli.main())
'''


def build(folder):
    folder = Path(folder).resolve()
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / "Rolekeel.pyzw"
    with tempfile.TemporaryDirectory() as work:
        content = Path(work)
        shutil.copytree(REPO / "src" / "rolekeel", content / "rolekeel",
                        ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        shutil.copy(REPO / "LICENSE", content / "LICENSE")
        (content / "__main__.py").write_text(START, encoding="utf-8")
        zipapp.create_archive(content, target, compressed=True)
    return target


if __name__ == "__main__":
    print(build(sys.argv[1] if len(sys.argv) > 1 else REPO / "dist"))
