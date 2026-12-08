"""The desktop interface's local server: this computer only, one random secret per launch.

Rules that keep other programs and web pages out:
  - listens on 127.0.0.1 only, on a free port
  - every data request needs the secret, which travels in the address's fragment (never sent by the browser itself) and
    then in a header that another web site cannot set
  - the Host and Origin must be this server's own address (stops DNS rebinding and cross-site requests)
  - changes are JSON POSTs only; no cross-origin access is ever granted
  - pages are served with a strict content security policy: no inline or external scripts

There is no route that approves, submits or sends.
"""
import json
import os
import secrets
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib import resources
from urllib.parse import parse_qs, urlsplit

from . import approvals, discovery, service
from .schema import WorkspaceError

STATIC = {"/": ("index.html", "text/html"), "/index.html": ("index.html", "text/html"),
          "/app.css": ("app.css", "text/css"), "/app.js": ("app.js", "text/javascript")}
CSP = ("default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; "
       "base-uri 'none'; form-action 'none'; frame-ancestors 'none'")
_LARGEST_REQUEST = 12_000_000


def _int(value, default):
    try:
        return max(1, min(int(value), 500))
    except (TypeError, ValueError):
        return default


GET = {
    "/api/ping": lambda ws, q: {},
    "/api/overview": lambda ws, q: service.overview(ws),
    "/api/shortlist": lambda ws, q: service.daily_list(ws, q.get("lane"), _int(q.get("limit"), 25)),
    "/api/vacancies": lambda ws, q: service.vacancies(ws),
    "/api/vacancy": lambda ws, q: service.vacancy_detail(ws, q.get("id", "")),
    "/api/applications": lambda ws, q: service.applications(ws),
    "/api/stats": lambda ws, q: service.statistics(ws),
    "/api/profile": lambda ws, q: service.profile_text(ws),
    "/api/setup": lambda ws, q: service.setup_values(ws),
    "/api/sources": lambda ws, q: service.sources_text(ws),
    "/api/skills": lambda ws, q: service.skill_gaps(ws, q.get("lane")),
    "/api/facts": lambda ws, q: service.facts_text(ws),
    "/api/schedule": lambda ws, q: service.schedule_info(ws),
}


def _run_discovery(ws, body):
    return {"sources": discovery.run(ws, *discovery.configuration(ws), everything=bool(body.get("all")))}


def _verify(ws, body):
    ((_, status, detail),) = discovery.verify(ws, [str(body.get("id", ""))])
    return {"status": status, "detail": detail}


def _seen(ws, body):
    if body.get("seen") not in (discovery.OPEN, discovery.CLOSED):
        raise WorkspaceError("'seen' is 'open' or 'closed'.")
    discovery.record_observation(ws, str(body.get("id", "")), body["seen"])
    return {}


def _dismiss(ws, body):
    discovery.dismiss(ws, str(body.get("id", "")), str(body.get("reason", ""))[:500])
    return {}


def _submitted(ws, body):
    approvals.record_submitted(ws, str(body.get("id", "")), str(body.get("note", ""))[:2000],
                               str(body.get("cv", ""))[:200])
    return {}


POST = {
    "/api/discovery/run": _run_discovery,
    "/api/vacancy/add": service.add_vacancy,
    "/api/vacancy/verify": _verify,
    "/api/vacancy/seen": _seen,
    "/api/vacancy/dismiss": _dismiss,
    "/api/vacancy/status": lambda ws, b: service.set_status(ws, str(b.get("id", "")), b.get("status"),
                                                            b.get("note", ""), b.get("date", "")),
    "/api/vacancy/document": lambda ws, b: service.add_document(ws, str(b.get("id", "")), b.get("name"),
                                                                b.get("content")),
    "/api/vacancy/submitted": _submitted,
    "/api/profile": lambda ws, b: service.save_profile_text(ws, b.get("text")),
    "/api/setup": service.save_setup,
    "/api/sources": lambda ws, b: service.save_sources_text(ws, b.get("text")),
    "/api/history/preview": lambda ws, b: service.import_history(ws, b.get("name"), b.get("content"), True),
    "/api/history/import": lambda ws, b: service.import_history(ws, b.get("name"), b.get("content"), False),
    "/api/history/undo": lambda ws, b: service.undo_import(ws),
    "/api/vacancy/cv": lambda ws, b: service.draft_cv(ws, str(b.get("id", "")), b.get("replace")),
    "/api/facts": lambda ws, b: service.save_facts_text(ws, b.get("text")),
    "/api/facts/start": lambda ws, b: service.start_facts(ws),
    "/api/mail/suggest": lambda ws, b: service.mail_suggestions(ws, b.get("name"), b.get("content")),
}


class Handler(BaseHTTPRequestHandler):
    server_version = "rolekeel"
    sys_version = ""

    def log_message(self, *args):  # no request log: addresses could name vacancies
        pass

    def _send(self, status, body, content_type="application/json"):
        data = body if isinstance(body, bytes) else json.dumps(body, ensure_ascii=False, default=str).encode()
        self.send_response(status)
        self.send_header("Content-Type", content_type + "; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Content-Security-Policy", CSP)
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def _own_address(self):
        port = self.server.server_address[1]
        hosts = (f"127.0.0.1:{port}", f"localhost:{port}")
        origin = self.headers.get("Origin")
        return self.headers.get("Host") in hosts and (origin is None or origin in [f"http://{h}" for h in hosts])

    def _allowed(self):
        given = self.headers.get("X-Rolekeel-Token", "")
        return secrets.compare_digest(given.encode(), self.server.token.encode())

    def _run(self, action):
        try:
            result = action()
        except PermissionError as error:  # another run holds the workspace
            return self._send(409, {"error": str(error)})
        except (WorkspaceError, ValueError) as error:
            return self._send(400, {"error": str(error)})
        except FileNotFoundError:
            return self._send(404, {"error": "That file does not exist."})
        except Exception as error:  # the window must say something; the detail goes to the terminal
            self.server.report(f"{type(error).__name__}: {error}")
            return self._send(500, {"error": "Something went wrong. The terminal shows the detail."})
        self._send(200, result)

    def do_GET(self):
        if not self._own_address():
            return self._send(403, {"error": "refused"})
        parts = urlsplit(self.path)
        if parts.path in STATIC:
            name, kind = STATIC[parts.path]
            return self._send(200, resources.files("rolekeel").joinpath("webui", name).read_bytes(), kind)
        if parts.path not in GET:
            return self._send(404, {"error": "not found"})
        if not self._allowed():
            return self._send(401, {"error": "Open Rolekeel from the address it printed."})
        self.server.last_seen = time.monotonic()
        query = {k: v[0] for k, v in parse_qs(parts.query).items()}
        self._run(lambda: GET[parts.path](self.server.workspace, query))

    def do_POST(self):
        if not self._own_address():
            return self._send(403, {"error": "refused"})
        path = urlsplit(self.path).path
        if path not in POST:
            return self._send(404, {"error": "not found"})
        if not self._allowed():
            return self._send(401, {"error": "Open Rolekeel from the address it printed."})
        if self.headers.get("Content-Type", "").split(";")[0].strip() != "application/json":
            return self._send(415, {"error": "JSON only"})
        try:
            length = int(self.headers.get("Content-Length", ""))
        except ValueError:
            return self._send(411, {"error": "length required"})
        if not 0 <= length <= _LARGEST_REQUEST:
            return self._send(413, {"error": "too large"})

        self.server.last_seen = time.monotonic()

        def action():
            body = json.loads(self.rfile.read(length).decode("utf-8") or "{}")
            if not isinstance(body, dict):
                raise WorkspaceError("Expected an object.")
            with self.server.writing:  # one change at a time
                return POST[path](self.server.workspace, body)

        self._run(action)


class _Server(ThreadingHTTPServer):
    allow_reuse_address = os.name != "nt"  # on Windows it would let a second program share the port


PREFERRED_PORT = 47321  # a stable address, so that the window remembers its theme


def create(workspace, port=None, token=None, report=print):
    """`port` None: the preferred port, or any free one when it is taken. 0: any free port."""
    try:
        server = _Server(("127.0.0.1", PREFERRED_PORT if port is None else port), Handler)
    except OSError:
        if port is not None:
            raise WorkspaceError(f"Port {port} is in use; leave --port out.")
        server = _Server(("127.0.0.1", 0), Handler)
    server.daemon_threads = True
    server.workspace, server.token, server.report = workspace, token or secrets.token_urlsafe(32), report
    server.writing = threading.Lock()
    server.last_seen = time.monotonic()
    return server


def stop_when_unused(server, minutes=5, pause=10):
    """For the windowed start, which has no terminal to close: end the server once the window stops calling.
    A change that is being written is allowed to finish."""
    def watch():
        while time.monotonic() - server.last_seen < minutes * 60:
            before = time.monotonic()
            time.sleep(pause)
            if time.monotonic() - before > pause * 3:  # the computer slept: give the window time to call again
                server.last_seen = time.monotonic()
        with server.writing:
            server.shutdown()

    thread = threading.Thread(target=watch, daemon=True)
    thread.start()
    return thread


def address(server):
    return f"http://127.0.0.1:{server.server_address[1]}/#{server.token}"
