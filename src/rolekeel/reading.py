"""Reading the stored postings in the background, so that a list does not wait for all of them.

Every posting is read once (`screening.assess`, about 20 ms each) and the answer is kept on disk (`cache`). On the first
start, or after a change of profile or rules, a large workspace has nothing kept: reading 1,000 postings takes some
twenty seconds. Instead of making a list wait for that, a `Reader` reads them in small chunks beside the window, and the
lists (Today, Vacancies, Skills) show what is read, say how far the reading is, and mark every posting not read yet as
such. A posting that has not been read is never shown as fitting and never left out silently.

A reader exists only while the window runs (`enable`, called by the window's warmer). Without one, every list reads what
it needs itself, as before, so scripts and tests behave unchanged.
"""
import contextlib
import threading
import time

from . import cache, discovery, lifecycle, screening, shortlist
from .workspace import WorkspaceError

THRESHOLD = 60    # fewer unread postings than this are read by the list itself (about a second)
CHUNK = 4         # postings read between two breaks
PAUSE = 0.0       # seconds of break after a chunk (0: only let go of the processor; a request in progress is waited for)
SAVE_EVERY = 250  # postings between two writes of the stored answers

_READERS, _LOCK = {}, threading.Lock()


def enable(ws, on_done=None, warm=None):
    """Lets the lists of this workspace be read in the background (the window's warmer calls this). `warm()` builds the
    finished lists while the reading still counts as going on (the lists keep being shown), and `on_done()` runs after it.
    -> the reader."""
    key = str(ws.root)
    with _LOCK:
        reader = _READERS.get(key)
        if reader is None:
            reader = _READERS[key] = Reader(ws, on_done=on_done, warm=warm)
        reader.ws, reader.on_done, reader.warm = ws, on_done, warm
        return reader


def disable(ws=None):
    with _LOCK:
        keys = [str(ws.root)] if ws is not None else list(_READERS)
        readers = [_READERS.pop(key) for key in keys if key in _READERS]
    for reader in readers:
        reader.stop()


def reader_for(ws):
    """The reader of this workspace, or None when no window reads it in the background."""
    return _READERS.get(str(ws.root))


_SERVING, _SERVING_LOCK = [0], threading.Lock()


@contextlib.contextmanager
def serving():
    """A request of the window is being answered: the reader waits (a little) before its next chunk."""
    with _SERVING_LOCK:
        _SERVING[0] += 1
    try:
        yield
    finally:
        with _SERVING_LOCK:
            _SERVING[0] -= 1


class Reader:
    def __init__(self, ws, on_done=None, revision=None, threshold=THRESHOLD, chunk=CHUNK, pause=PAUSE, warm=None):
        self.ws, self.on_done, self.warm = ws, on_done, warm
        self.threshold, self.chunk, self.pause = threshold, chunk, pause
        self.short_of_memory = False  # reading waits until memory is free again; the lists say so
        if lifecycle.reduced:
            self.chunk, self.pause = 1, max(pause, 0.02)
        self.revision = revision or _revision
        self.store = cache.Store(ws.root / cache.FOLDER / cache.NAME)
        self.lock, self.scanning = threading.Lock(), threading.Lock()
        self.thread, self.signature, self.running = None, None, False
        self.total = self.done = 0
        self.generation = 0   # grows with every posting read: a list built before is stale
        self._stop = threading.Event()
        self.before_chunk = None  # a test may hold the reader here

    # ------------------------------------------------------------------------------------------------------ state
    def busy(self):
        return self.running

    def progress(self):
        """-> {"active", "done", "total", "line"}: what a list says about the reading."""
        with self.lock:
            done, total, active = self.done, self.total, self.running
        line = f"Reading {done:,} of {total:,} postings..." if active else ""
        if active and self.short_of_memory:
            line = (f"Reading paused at {done:,} of {total:,} postings: not enough free memory. Close other programs; "
                    "it continues by itself and nothing is lost.")
        return {"active": active, "done": done, "total": total, "line": line}

    def stop(self):
        self._stop.set()
        thread = self.thread
        if thread is not None and thread is not threading.current_thread():
            thread.join(5)

    # ------------------------------------------------------------------------------------------------------- start
    def sync(self):
        """Starts the reading when stored postings are unread and nothing is reading them. -> whether it is going on.

        Cheap when nothing changed since the last call."""
        signature = self.revision(self.ws)
        if signature == self.signature:
            return self.busy()
        with self.scanning:
            if signature == self.signature:
                return self.busy()
            if self.busy():  # something changed while reading: what is unread is worked out again
                self.stop()
            unread, total = self._unread()
            self.signature = signature
            if len(unread) >= self.threshold:
                self._start(unread, total)
        return self.busy()

    def _unread(self):
        """-> ([id of every stored posting that no answer is kept for, those you may still act on first], how many)."""
        profile, titles = self.ws.profile(), shortlist.target_titles(self.ws)
        prepared = screening.Prepared(profile, titles)
        state = discovery.load(self.ws)["vacancies"]
        found, total = [], 0
        for vacancy_id in self.ws.vacancy_ids():
            try:
                vacancy = self.ws.vacancy(vacancy_id)
            except (WorkspaceError, ValueError):
                continue
            total += 1
            if screening.peek(vacancy, profile, titles=titles, store=self.store, prepared=prepared) is None:
                found.append((bool(state.get(vacancy_id, {}).get("dismissed")), vacancy_id))
        found.sort()
        return [vacancy_id for _, vacancy_id in found], total

    def _start(self, unread, total):
        self._stop = stop = threading.Event()
        with self.lock:
            self.total, self.done, self.running = total, total - len(unread), True
        self.thread = threading.Thread(target=self._work, args=(unread, stop), daemon=True)
        self.thread.start()

    # --------------------------------------------------------------------------------------------------- the work
    def _read(self, vacancy_id, profile, titles, stop):
        """One posting. When memory runs out: smaller steps and empty caches, then wait (visibly) and try again."""
        waited = 0
        while True:
            try:
                if self.short_of_memory:
                    room = lifecycle.room_mb()
                    if room is not None and room < 60 and waited < 120 and not stop.is_set():
                        time.sleep(1.0)
                        waited += 1
                        continue
                    self.short_of_memory = False
                screening.assess(self.ws.vacancy(vacancy_id), profile, titles=titles, store=self.store)
                return
            except MemoryError:
                lifecycle.trim_caches()
                self.chunk, self.pause = 1, max(self.pause, 0.05)
                self.short_of_memory = True
                if stop.is_set() or waited >= 120:
                    self.short_of_memory = False
                    return  # given up on this posting: the list reads it itself later
                time.sleep(1.0)
                waited += 1
            except Exception:  # a posting that cannot be read is reported where it is listed
                return

    def _work(self, unread, stop):
        finished = False
        try:
            profile, titles = self.ws.profile(), shortlist.target_titles(self.ws)
            since = 0
            for index, vacancy_id in enumerate(unread):
                if stop.is_set():
                    break
                if index % self.chunk == 0:
                    if self.before_chunk is not None:
                        self.before_chunk(index)
                    time.sleep(self.pause)  # the window's requests are served between two chunks
                    waited = 0.0
                    while _SERVING[0] and waited < 0.3 and not stop.is_set():  # ...and never slowed by the reading
                        time.sleep(0.02)
                        waited += 0.02
                if lifecycle.reduced and index % 25 == 0:
                    lifecycle.trim_caches()  # the in-memory shortcuts stay small
                self._read(vacancy_id, profile, titles, stop)
                since += 1
                with self.lock:
                    self.done += 1
                    self.generation += 1
                if since >= SAVE_EVERY:
                    since = 0
                    self.store.save()
            else:
                finished = True
                with contextlib.suppress(Exception):
                    self.store.save()
                if self.warm is not None:  # the lists are built from what is read, then shown as they are
                    with contextlib.suppress(Exception):
                        self.warm()
        except Exception:
            pass  # the lists read whatever is missing themselves
        finally:
            with contextlib.suppress(Exception):
                self.store.save()
            with self.lock:
                self.running = False
        if finished and not stop.is_set() and self.on_done is not None:
            with contextlib.suppress(Exception):
                self.on_done()


_LOCAL = threading.local()


@contextlib.contextmanager
def deferring(reader):
    """Inside the block `assess` only looks up what is read already (for a list built while the reader works)."""
    before = getattr(_LOCAL, "reader", None)
    _LOCAL.reader = reader
    try:
        yield
    finally:
        _LOCAL.reader, _LOCAL.prepared = before, None


def assess(vacancy, profile, titles, store):
    """`screening.assess`, or None for a posting not read yet when called inside `deferring`."""
    reader = getattr(_LOCAL, "reader", None)
    if reader is None:
        return screening.assess(vacancy, profile, titles=titles, store=store)
    prepared = getattr(_LOCAL, "prepared", None)
    if prepared is None or prepared[0] is not profile or prepared[1] != titles:
        prepared = _LOCAL.prepared = (profile, titles, screening.Prepared(profile, titles))
    return screening.peek(vacancy, profile, titles=titles, store=reader.store, prepared=prepared[2])


def _revision(ws):
    from . import service
    return service.revision(ws)
