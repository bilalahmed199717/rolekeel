"""Does the installed package (or the one-file build) work without the source tree?

    python -I scripts/smoke_installed.py                      # after: pip install .
    python -I scripts/smoke_installed.py dist/Rolekeel.pyzw

-I keeps the repository's folders off the import path. Everything happens in a temporary folder.
"""
import json
import os
import sys
import tempfile
import threading
import urllib.request
from pathlib import Path

if len(sys.argv) > 1:
    sys.path.insert(0, str(Path(sys.argv[1]).resolve()))

import rolekeel  # noqa: E402
from rolekeel import server, service  # noqa: E402
from rolekeel.workspace import Workspace  # noqa: E402

SOURCE = Path(__file__).resolve().parents[1] / "src"
if SOURCE in Path(rolekeel.__file__).resolve().parents:
    sys.exit("This imported the source tree, not an installed package; the check would prove nothing.")

with tempfile.TemporaryDirectory() as folder:
    os.environ["ROLEKEEL_SANDBOX"] = folder  # never your own data, whatever goes wrong
    os.environ.pop("ROLEKEEL_CONFIG_DIR", None)
    ws = Workspace.create(Path(folder) / "ws", demo=True)
    app = server.create(ws, port=0, token="smoke", report=print)
    threading.Thread(target=app.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{app.server_address[1]}"
    try:
        for path in ("/", "/app.css", "/app.js", "/api/overview", "/api/skills"):
            request = urllib.request.Request(base + path, headers={"X-Rolekeel-Token": "smoke"})
            with urllib.request.urlopen(request, timeout=20) as response:
                body = response.read()
            assert len(body) > 100 or path.startswith("/api/"), f"{path} is empty"
            if path.startswith("/api/"):
                json.loads(body)
        assert (ws.root / service.draft_cv(ws, "data-analyst-lumen")["file"]).is_file()
    finally:
        app.shutdown()
        app.server_close()
print("ok:", rolekeel.__file__)
