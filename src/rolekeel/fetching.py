"""Reading several sources at once, without asking any one host for more than one thing at a time.

`Prefetch` runs the downloads of a search ahead of the judging of what they returned, on a few threads. Only sources on
different hosts run at the same time: a host is never asked by two threads at once, the pause between two requests to
one host (boards._wait_turn) and every other rule of a reading stay with the reading itself, and a host that refused
the search (429) is not asked again by it. Results are handed over in the order of the sources, so what a search shows
and writes does not depend on which download finished first.
"""
import threading

SKIPPED = None  # the result of a task that was not run (the search stopped or ran out of time): read it where it is needed
STOPPED = object()  # the host refused this search earlier; nothing was requested


class _Failed:
    def __init__(self, error):
        self.error = error


class Prefetch:
    """tasks: [(key, host, function)] in the order of the sources; a host of "" is never shared."""

    def __init__(self, tasks, workers, lookahead=None):
        self.tasks = list(tasks)
        self.cond = threading.Condition()
        self.pending = list(range(len(self.tasks)))
        self.busy, self.stopped, self.done = set(), set(), {}
        self.next_needed = 0
        self.closed = False
        self.most_at_once = 0  # for tests and for the curious: the most requests that were ever under way together
        self.running = 0
        self.lookahead = lookahead or max(8, workers * 12)  # what is read ahead of the judging is held in memory
        self.threads = [threading.Thread(target=self._loop, name=f"rolekeel-read-{n}", daemon=True)
                        for n in range(max(0, min(workers, len(self.tasks))))]

    def start(self):
        for thread in self.threads:
            thread.start()
        return self

    def index(self, key):
        for number, task in enumerate(self.tasks):
            if task[0] == key:
                return number
        return None

    def ready(self, key):
        """Whether the source was already read by a task, so that its result is there to be used."""
        number = self.index(key)
        with self.cond:
            value = self.done.get(number)
        return value is not None and value is not STOPPED

    def stop_host(self, host):
        """No further task on this host is run by this search."""
        if host:
            with self.cond:
                self.stopped.add(host)
                self.cond.notify_all()

    def _next(self):
        """-> the number of the task to run, or None when there is none to be run any more. Holds `cond`."""
        while True:
            if self.closed or not self.pending:
                return None
            waiting = False
            for position, number in enumerate(self.pending):
                host = self.tasks[number][1]
                if host and host in self.stopped:
                    del self.pending[position]
                    self.done[number] = STOPPED
                    self.cond.notify_all()
                    waiting = None  # the list changed: look again
                    break
                if number >= self.next_needed + self.lookahead:
                    waiting = True
                    break  # the later ones are further ahead still
                if host and host in self.busy:
                    continue
                del self.pending[position]
                if host:
                    self.busy.add(host)
                return number
            if waiting is None:
                continue
            self.cond.wait()

    def _loop(self):
        while True:
            with self.cond:
                number = self._next()
                if number is None:
                    return
                self.running += 1
                self.most_at_once = max(self.most_at_once, self.running)
            _, host, function = self.tasks[number]
            try:
                value = function()
            except BaseException as error:  # handed to the thread that asks for it
                value = _Failed(error)
            with self.cond:
                self.running -= 1
                self.busy.discard(host)
                self.done[number] = value
                self.cond.notify_all()

    def result(self, key):
        """The value of a task (waiting for it), SKIPPED, or STOPPED. An error the task raised is raised here."""
        number = self.index(key)
        if number is None:
            return SKIPPED
        with self.cond:
            self.next_needed = max(self.next_needed, number)  # the search is at this source: what lies before is past
            self.cond.notify_all()
            while number not in self.done:
                if self.closed:
                    return SKIPPED
                self.cond.wait()
            value = self.done.pop(number)
            self.next_needed = max(self.next_needed, number + 1)
            self.cond.notify_all()
        if isinstance(value, _Failed):
            raise value.error
        return value

    def close(self):
        """Run nothing more; wait for what is under way."""
        with self.cond:
            self.closed = True
            self.cond.notify_all()
        for thread in self.threads:
            if thread is not threading.current_thread():
                thread.join()
