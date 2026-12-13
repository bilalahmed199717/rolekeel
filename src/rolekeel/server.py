"""The desktop interface's local server: this computer only, one random secret per launch.

Rules that keep other programs and web pages out:
  - listens on 127.0.0.1 only, on a free port
  - every data request needs the secret, which travels in the address's fragment (never sent by the browser itself) and
    then in a header that another web site cannot set
  - the Host and Origin must be this server's own address (stops DNS rebinding and cross-site requests)
  - changes are JSON POSTs only; no cross-origin access is ever granted
  - pages are served with a strict content security policy: no inline or external scripts

No route submits or sends anything. Approving is the one sensitive action: it needs the same review as the terminal,
the digest of exactly what was shown, an answer to every open question, a typed word, this window's own Origin and, on
Windows, a confirmation in a system dialog that a web request cannot click.
"""
import contextlib
import imaplib
import json
import os
import secrets
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib import resources
from urllib.parse import parse_qs, urlsplit

from . import appstate, approvals, boards, letterplaces, letters, lifecycle, reading, storage, discovery, forms, legal, notify, picker, sandbox, schedule, service, sourcehealth, storage_routes, window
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
    "/api/about": lambda ws, q: legal.about(),
    "/api/overview": lambda ws, q: service.overview(ws),
    "/api/shortlist": lambda ws, q: service.daily_list(ws, q.get("lane"), _int(q.get("limit"), 25)),
    "/api/vacancies": lambda ws, q: service.vacancies(ws),
    "/api/import/links": lambda ws, q: service.import_links(ws),
    "/api/vacancy": lambda ws, q: service.vacancy_detail(ws, q.get("id", "")),
    "/api/vacancy/review": lambda ws, q: service.approval_review(ws, q.get("id", "")),
    "/api/vacancy/letter-places": lambda ws, q: letterplaces.places(ws, q.get("id", "")),
    "/api/documents/options": lambda ws, q: service.document_options(ws, q.get("id", "")),
    "/api/applications": lambda ws, q: service.applications(ws),
    "/api/stats": lambda ws, q: service.statistics(ws),
    "/api/profile": lambda ws, q: service.profile_text(ws),
    "/api/setup": lambda ws, q: service.setup_values(ws),
    "/api/places/countries": lambda ws, q: picker.countries_list(q.get("lang", "en")[:5]),
    "/api/places/country": lambda ws, q: picker.find_country(q.get("q", "")[:80], q.get("lang", "en")[:5]),
    "/api/places/search": lambda ws, q: {"places": picker.find_places(q.get("q", "")[:60], q.get("country", "")[:40])},
    "/api/places/check": lambda ws, q: picker.check_place(q.get("city", "")[:80], q.get("country", "")[:40]),
    "/api/sources": lambda ws, q: service.sources_text(ws),
    "/api/sources/form": lambda ws, q: forms.sources(ws),
    "/api/facts/form": lambda ws, q: forms.fact_list(ws),
    "/api/skills": lambda ws, q: service.skill_gaps(ws, q.get("lane")),
    "/api/facts": lambda ws, q: service.facts_text(ws),
    "/api/careers": lambda ws, q: service.career_advice(ws),
    "/api/sources/overview": lambda ws, q: service.source_overview(ws),
    "/api/sources/health": lambda ws, q: sourcehealth.report(ws),
    "/api/sources/guide": lambda ws, q: service.discovery_guide(ws, q.get("country", ""), q.get("profession", ""), q.get("titles", "")),
    "/api/sources/suggested": lambda ws, q: {"suggested": discovery.suggest_sources(ws, titles_text=q.get("titles", ""))},
    "/api/discovery/left-out": lambda ws, q: {**discovery.left_out(ws), "suggested": discovery.suggest_titles(ws)},
}


class Job:
    """The one discovery run of this window, in the background so that the window stays usable and can show progress."""

    def __init__(self):
        self.lock = threading.Lock()
        self.thread = None
        self.state = {"running": False, "done": 0, "total": 0, "current": "", "sources": [], "error": "", "count": 0,
                      "cancelling": False, "phase": "", "folder": "", "stopped": False, "kept": 0}

    def snapshot(self):
        with self.lock:
            return dict(self.state)

    def update(self, **values):
        with self.lock:
            self.state.update(values)

    def cancel(self):
        """Stop after the page being read: what was read is kept, and the next search goes on from there."""
        with self.lock:
            if not self.state["running"]:
                return
            self.state["cancelling"] = True
        boards.WATCH["stop"].set()

    def start(self, ws, everything, report):
        configuration = discovery.configuration(ws)  # a mistake in the sources is reported at once
        sandbox.check_sources(configuration[0])
        with self.lock:
            if self.state["running"]:
                return
            self.state.update(running=True, done=0, total=len(configuration[0]), current="", sources=[], error="",
                              count=0, cancelling=False, phase="reading", folder="", stopped=False, kept=0)
        service.SEARCHING.set()
        boards.WATCH["stop"].clear()
        boards.WATCH["count"] = lambda n: self.update(count=n)

        def work():
            try:
                found = discovery.run(ws, *configuration, everything=everything, force=everything,
                                      progress=lambda done, total, key: self.update(done=done, current=key, count=0, phase="reading"),
                                      phase=lambda what, n: self.update(phase=what, count=n),
                                      cancelled=boards.WATCH["stop"].is_set)
                with contextlib.suppress(Exception):  # names for the new jobs; without them their ids are shown
                    for summary in found:
                        summary["titles"] = {i: f"{v['title']}, {v['company']}"
                                             for i in summary.get("added", []) for v in [ws.vacancy(i)]}
                asked = boards.WATCH["stop"].is_set() and (len(found) < len(configuration[0])
                                                           or any(s.get("stopped") for s in found))
                self.update(sources=found, done=len(configuration[0]), stopped=asked,
                            kept=sum(s.get("listed", 0) for s in found if "resting_until" not in s))
                self.update(current="reading the new postings")
                service.SEARCHING.clear()  # the lists are built now, not shown as they were
                with contextlib.suppress(Exception):  # only a head start: the lists read whatever is missing
                    service.daily_list(ws)
            except (WorkspaceError, OSError, ValueError) as error:
                self.update(error=storage.describe(ws.root, error),
                            folder=str(ws.root) if storage.is_folder_error(error) else "")
            except MemoryError:
                lifecycle.trim_caches()
                report("MemoryError in the search")
                self.update(error=lifecycle.NOT_ENOUGH_MEMORY)
            except Exception as error:  # the window must not spin for ever
                report(f"{type(error).__name__}: {error}")
                self.update(error="The run stopped unexpectedly. Nothing already saved is lost.")
            finally:
                boards.WATCH["count"] = None
                service.SEARCHING.clear()
                self.update(running=False, current="", cancelling=False)

        self.thread = threading.Thread(target=work, daemon=True)
        self.thread.start()



class Warmer:
    """Reads stored postings in the background, so that the lists are ready when they are opened.

    Off until `start` is called. One thread at a time; a change that arrives while it reads makes it read once more."""

    def __init__(self, server):
        self.server, self.lock = server, threading.Lock()
        self.enabled = self.busy = self.again = False

    def start(self):
        self.enabled = True
        lifecycle.check_memory(self.server.report)  # short of memory: reduced mode (one reading thread, no head start)
        # a large workspace is read beside the window, in small chunks, and the lists show what is read (reading.py)
        self.enable_reading()
        self.poke()

    def enable_reading(self):
        with contextlib.suppress(Exception):  # only for a real workspace
            ws = self.server.workspace
            reading.enable(ws, on_done=self.poke, warm=None if lifecycle.reduced else (lambda: service.prewarm(ws)))

    def poke(self):
        with self.lock:
            if not self.enabled:
                return
            self.again = True
            if self.busy:
                return
            self.busy = True
        threading.Thread(target=self._work, daemon=True).start()

    def _work(self):
        while True:
            with self.lock:
                if not self.again:
                    self.busy = False
                    return
                self.again = False
            self.enable_reading()  # the data folder may have been switched
            if lifecycle.reduced:  # nothing in parallel with the reading when memory is short
                continue
            with contextlib.suppress(Exception):  # only a head start: a list reads whatever is missing itself
                service.daily_list(self.server.workspace)
                service.vacancies(self.server.workspace)
                service.skill_gaps(self.server.workspace)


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
                               str(body.get("cv", ""))[:200], on=str(body.get("date") or "")[:10])
    return {}


def _keep(ws, body):
    ids = body.get("ids")
    if not (isinstance(ids, list) and ids and all(isinstance(i, str) for i in ids)):
        raise WorkspaceError("ids must be a list of postings.")
    return discovery.keep(ws, ids)


POST = {
    "/api/discovery/keep": _keep,
    "/api/vacancy/add": service.add_vacancy,
    "/api/vacancy/answer": lambda ws, b: service.answer_requirement(
        ws, str(b.get("id", "")), str(b.get("type", "")), str(b.get("sentence", "")), str(b.get("answer", ""))),
    "/api/shortlist/answer": lambda ws, b: service.answer_group(ws, str(b.get("group", "")), str(b.get("answer", ""))),
    "/api/vacancy/verify": _verify,
    "/api/vacancy/seen": _seen,
    "/api/vacancy/dismiss": _dismiss,
    "/api/vacancy/status": lambda ws, b: service.set_status(ws, str(b.get("id", "")), b.get("status"),
                                                            b.get("note", ""), b.get("date", ""),
                                                            b.get("reopened")),
    "/api/vacancy/applied-date": lambda ws, b: service.correct_applied_date(ws, str(b.get("id", "")), b.get("date")),
    "/api/vacancy/document": lambda ws, b: service.add_document(ws, str(b.get("id", "")), b.get("name"),
                                                                b.get("content")),
    "/api/vacancy/submitted": _submitted,
    "/api/vacancy/document/remove": lambda ws, b: service.remove_document(ws, str(b.get("id", "")), b.get("name")),
    "/api/profile": lambda ws, b: service.save_profile_text(ws, b.get("text")),
    "/api/setup": service.save_setup,
    "/api/profile/fact": lambda ws, b: service.answer_fact(ws, b.get("fact"), b.get("value")),
    "/api/sources": lambda ws, b: service.save_sources_text(ws, b.get("text"), b.get("accept_terms")),
    "/api/history/preview": lambda ws, b: service.import_history(ws, b.get("name"), b.get("content"), True),
    "/api/history/import": lambda ws, b: service.import_history(
        ws, b.get("name"), b.get("content"), False, b.get("skip_invalid") is True,
        b.get("expected") if isinstance(b.get("expected"), dict) else None),
    "/api/history/undo": lambda ws, b: service.undo_import(ws),
    "/api/vacancy/cv": lambda ws, b: service.draft_cv(ws, str(b.get("id", "")), b.get("replace"), b.get("template"),
                                                      b.get("paper"), b.get("language"), b.get("region"),
                                                      b.get("profession")),
    "/api/vacancy/letter": lambda ws, b: service.draft_letter(ws, str(b.get("id", "")), b.get("replace"),
                                                              b.get("template"), b.get("paper"), b.get("language"),
                                                              b.get("region")),
    "/api/facts": lambda ws, b: service.save_facts_text(ws, b.get("text")),
    "/api/motivation": letters.motivation_route,
    "/api/searches/save": appstate.save_search,
    "/api/searches/remove": appstate.remove_search,
    "/api/notify": appstate.set_notify,
    "/api/area": service.save_area,
    "/api/facts/start": lambda ws, b: service.start_facts(ws),
    "/api/follow-up": lambda ws, b: service.follow_up(ws, b.get("id"), b.get("action"), b.get("date")),
    "/api/mail/suggest": lambda ws, b: service.mail_suggestions(ws, b.get("name"), b.get("content")),
    "/api/sources/form": forms.save_sources,
    "/api/sources/detect": lambda ws, b: service.find_careers(ws, b.get("address"), b.get("look") is True),
    "/api/boards/find": lambda ws, b: service.find_boards(ws, b.get("names"), b.get("budget")),
    "/api/vacancy/read": service.read_posting,
    "/api/import/preview": service.import_preview,
    "/api/import/add": service.import_add,
    "/api/import/links": service.import_links_add,
    "/api/import/links/remove": service.import_links_remove,
    "/api/facts/form": forms.save_facts,
    "/api/facts/import": lambda ws, b: service.import_cv(ws, b.get("name"), b.get("content")),
    "/api/facts/import/add": lambda ws, b: service.add_imported_fact(ws, b.get("fact")),
    "/api/facts/evidence": lambda ws, b: forms.add_evidence(ws, b.get("name"), b.get("content")),
    "/api/vacancy/edit": lambda ws, b: forms.edit_vacancy(ws, str(b.get("id", "")), b),
    "/api/vacancy/restore": lambda ws, b: discovery.restore(ws, str(b.get("id", ""))) or {},
    "/api/vacancy/letter-place": lambda ws, b: letterplaces.fill(ws, str(b.get("id", "")), b.get("index"), b.get("text")),
}


def _approve(server, body):
    ws, vacancy_id = server.workspace, str(body.get("id", ""))
    package, answers = service.check_approval(ws, vacancy_id, body)
    if not server.asking.acquire(blocking=False):
        raise PermissionError("A confirmation is already waiting on your screen.")
    try:
        vacancy = package["vacancy"]
        question = (f"Approve your application package for\n\n{vacancy['title']}\n{vacancy['company']}\n\n"
                    "Rolekeel does not submit it. You send it yourself.")
        if server.confirm is not None and not server.confirm(question):
            raise WorkspaceError("You did not confirm. Nothing was approved.")
        with server.writing:
            if server.workspace is not ws:
                raise WorkspaceError("The data folder changed meanwhile. Open the review again.")
            return service.record_approval(ws, vacancy_id, body.get("digest"), answers)
    finally:
        server.asking.release()


def _confirmed(server, question):
    if not server.asking.acquire(blocking=False):
        raise PermissionError("A confirmation is already waiting on your screen.")
    try:
        if server.confirm is not None and not server.confirm(question):
            raise WorkspaceError("You did not confirm. Nothing was changed.")
    finally:
        server.asking.release()


def _schedule_install(server, body):
    at = str(body.get("time", "08:17"))
    schedule.describe(server.workspace, at)  # checks the time before asking
    _confirmed(server, f"Let Windows run Rolekeel every day at {at}?\n\nIt reads your job sources and writes a report. "
                       "It cannot apply or send anything.")
    schedule.install(server.workspace, at, run=server.run_command)
    return {}


def _schedule_remove(server, body):
    schedule.remove(server.workspace, run=server.run_command)
    return {}


def _notify_test(server, body):
    if not notify.send("This is a test. Rolekeel can notify you after the daily search."):
        raise WorkspaceError("Windows did not accept the notification. Check Settings, System, Notifications.")
    return {}


def _mail_check(server, body):
    return service.mail_check(server.workspace, body, server.imap)


def _quit(server, body):
    if server.close_window:
        server.close_window()  # the desktop window; closing it ends the server
    else:
        threading.Thread(target=server.shutdown, daemon=True).start()
    return {}


def _open_documents(server, body):
    server.opener(service.documents_folder(server.workspace, str(body.get("id", ""))))
    return {}


# actions that act on this computer or commit you: the request must carry this window's Origin
OWN_WINDOW = {"/api/vacancy/approve": _approve, "/api/vacancy/open": _open_documents,
              "/api/schedule/install": _schedule_install, "/api/schedule/remove": _schedule_remove,
              "/api/mail/check": _mail_check, "/api/notify/test": _notify_test, "/api/quit": _quit, **storage_routes.ROUTES}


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

    def handle_one_request(self):
        try:
            super().handle_one_request()
        except MemoryError:  # even building an answer may fail: say so plainly, never a stack trace
            lifecycle.trim_caches()
            self.server.report("MemoryError while answering a request")
            with contextlib.suppress(Exception):
                self._send(503, {"error": lifecycle.NOT_ENOUGH_MEMORY, "memory": True})

    def _run(self, action):
        try:
            with reading.serving():
                result = action()
                body = json.dumps(result, ensure_ascii=False, default=str).encode() if not isinstance(result, bytes) else result
        except MemoryError:
            lifecycle.trim_caches()
            self.server.report("MemoryError while answering a request")
            return self._send(503, {"error": lifecycle.NOT_ENOUGH_MEMORY, "memory": True})
        except OSError as error:
            if lifecycle.is_memory_error(error):
                lifecycle.trim_caches()
                self.server.report(f"{type(error).__name__}: {error}")
                return self._send(503, {"error": lifecycle.NOT_ENOUGH_MEMORY, "memory": True})
            if storage.is_folder_error(error):  # the data folder refuses: one clear message, with the real folder
                root = self.server.workspace.root
                return self._send(403, {"error": storage.describe(root, error), "folder": str(root)})
            if isinstance(error, PermissionError):  # another run holds the workspace
                return self._send(409, {"error": str(error)})
            if isinstance(error, WorkspaceError):
                return self._send(400, {"error": str(error)})
            if isinstance(error, FileNotFoundError):
                return self._send(404, {"error": "That file does not exist."})
            self.server.report(f"{type(error).__name__}: {error}")
            return self._send(500, {"error": "Something went wrong. If this repeats, close Rolekeel and start it again."})
        except (WorkspaceError, ValueError) as error:
            return self._send(400, {"error": str(error)})
        except Exception as error:  # the window must say something
            self.server.report(f"{type(error).__name__}: {error}")
            return self._send(500, {"error": "Something went wrong. If this repeats, close Rolekeel and start it again."})
        self._send(200, body)

    def do_GET(self):
        if not self._own_address():
            return self._send(403, {"error": "refused"})
        parts = urlsplit(self.path)
        if parts.path in STATIC:
            name, kind = STATIC[parts.path]
            return self._send(200, resources.files("rolekeel").joinpath("webui", name).read_bytes(), kind)
        if parts.path not in GET and parts.path not in ("/api/discovery/status", "/api/schedule", "/api/storage", "/api/stamp"):
            return self._send(404, {"error": "not found"})
        if not self._allowed():
            return self._send(401, {"error": "Open Rolekeel from the address it printed."})
        self.server.last_seen = time.monotonic()
        query = {k: v[0] for k, v in parse_qs(parts.query).items()}
        if parts.path == "/api/discovery/status":
            return self._run(self.server.job.snapshot)
        if parts.path == "/api/stamp":
            return self._run(lambda: {"stamp": service.stamp(self.server.workspace, query.get("id", ""),
                                                             self.server.stamps)})
        if parts.path == "/api/storage":
            return self._run(lambda: storage_routes.state(self.server))
        if parts.path == "/api/schedule":
            return self._run(lambda: service.schedule_info(self.server.workspace, run=self.server.run_command))
        self._run(lambda: GET[parts.path](self.server.workspace, query))

    def do_POST(self):
        # Take in what was sent before answering: closing on unread data makes Windows drop the connection, and the
        # refusal never arrives.
        sent = self.headers.get("Content-Length", "")
        raw = self.rfile.read(int(sent)) if sent.isdigit() and int(sent) <= _LARGEST_REQUEST else b""
        if not self._own_address():
            return self._send(403, {"error": "refused"})
        path = urlsplit(self.path).path
        if path not in POST and path not in OWN_WINDOW and path not in ("/api/discovery/start", "/api/discovery/cancel"):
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
        if path in OWN_WINDOW and not self.headers.get("Origin"):
            return self._send(403, {"error": "refused"})

        def action():
            body = json.loads(raw.decode("utf-8") or "{}")
            if not isinstance(body, dict):
                raise WorkspaceError("Expected an object.")
            if path in OWN_WINDOW:
                return OWN_WINDOW[path](self.server, body)
            if path == "/api/discovery/cancel":
                self.server.job.cancel()
                return self.server.job.snapshot()
            if path == "/api/discovery/start":
                with self.server.writing:  # never while the data folder is being switched
                    self.server.job.start(self.server.workspace, bool(body.get("all")), self.server.report)
                return self.server.job.snapshot()
            if path == "/api/boards/find":  # changes nothing and takes a while: not under the write lock
                return POST[path](self.server.workspace, body)
            with self.server.writing:  # one change at a time
                result = POST[path](self.server.workspace, body)
            service.changed()
            self.server.warmer.poke()
            return result

        self._run(action)


class _Server(ThreadingHTTPServer):
    allow_reuse_address = os.name != "nt"  # on Windows it would let a second program share the port


PREFERRED_PORT = 47321  # a stable address, so that the window remembers its theme


def create(workspace, port=None, token=None, report=print, confirm=window.confirm, opener=window.open_folder,
           run_command=subprocess.run, imap=imaplib.IMAP4_SSL, pick=None, close_window=None):
    """`port` None: the preferred port, or any free one when it is taken. 0: any free port."""
    try:
        server = _Server(("127.0.0.1", PREFERRED_PORT if port is None else port), Handler)
    except OSError:
        if port is not None:
            raise WorkspaceError(f"Port {port} is in use; leave --port out.")
        server = _Server(("127.0.0.1", 0), Handler)
    server.daemon_threads = True
    server.workspace, server.token, server.report = workspace, token or secrets.token_urlsafe(32), report
    server.writing, server.asking = threading.Lock(), threading.Lock()
    server.confirm, server.opener = confirm, opener
    server.pick, server.close_window, server.picked, server.stamps = pick, close_window, {}, {}
    server.run_command, server.imap, server.job = run_command, imap, Job()
    server.last_seen = time.monotonic()
    server.warmer = Warmer(server)
    sys.setswitchinterval(0.001)  # a screen that opens many files must not wait 5 ms for each one behind a long search
    discovery.PACE["on"] = True
    return server


def stop_when_unused(server, minutes=5, pause=10):
    """For the windowed start, which has no terminal to close: end the server once the window stops calling.
    A change that is being written is allowed to finish."""
    def watch():
        while time.monotonic() - server.last_seen < minutes * 60 or server.job.snapshot()["running"]:
            before = time.monotonic()
            time.sleep(pause)
            if time.monotonic() - before > pause * 3:  # the computer slept: give the window time to call again
                server.last_seen = time.monotonic()
        got = server.writing.acquire(timeout=5)  # a write that is stuck must not keep the program alive
        try:
            server.shutdown()
        finally:
            if got:
                server.writing.release()

    thread = threading.Thread(target=watch, daemon=True)
    thread.start()
    return thread


def release(server, wait=3.0):
    """Stop everything this server started: a running search, the background reading, the socket. A part that does not
    stop within `wait` seconds is left to the daemon threads, which end with the process."""
    with contextlib.suppress(Exception):
        server.job.cancel()
        thread = server.job.thread
        if thread is not None and thread.is_alive():
            thread.join(wait)
        boards.WATCH["stop"].clear()  # a later start in this process begins clean
    with contextlib.suppress(Exception):
        reading.disable()
    with contextlib.suppress(Exception):
        server.server_close()


def address(server):
    return f"http://127.0.0.1:{server.server_address[1]}/#{server.token}"
