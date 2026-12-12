"""Process hygiene and low memory: nothing of a test or a tester is left running, and a computer that is short of memory
gets a plain message instead of a silent crash.

Two kinds of start are watched. A start in test mode (ROLEKEEL_SANDBOX is set) or with `--exit-with-parent PID` ends
within a few seconds after the process that started it is gone, and in test mode also after 30 minutes without a request
(ROLEKEEL_SANDBOX_IDLE_MINUTES changes that). A start by a person, with neither, is never watched or stopped by this
module. In test mode nothing opens a browser, a folder or a dialog on your screen unless ROLEKEEL_ALLOW_BROWSER=1.
"""
import contextlib
import functools
import gc
import os
import sys
import threading
import time

from . import sandbox

ALLOW_VARIABLE = "ROLEKEEL_ALLOW_BROWSER"
IDLE_VARIABLE = "ROLEKEEL_SANDBOX_IDLE_MINUTES"
PARENT_VARIABLE = "ROLEKEEL_EXIT_WITH_PARENT"
DEFAULT_IDLE_MINUTES = 30
EXIT_WITHIN = 3.0           # seconds from "the parent is gone" until the process is gone, whatever else is stuck
WINDOW_MIN_MB = 300         # the window's own engine is not started with less free memory than this
LOW_FREE_MB = 300           # below this much free memory the start says so and runs in reduced mode
NOT_ENOUGH_MEMORY = "Not enough memory. Close other programs and try again; your data was not changed."

reduced = False             # set by `check_memory`: smaller chunks, smaller caches, nothing in parallel
low_memory_notice = ""      # what the window shows at the top when memory is short


# ----------------------------------------------------------------------------------------------- test mode, windows
def blocked(what):
    """True when `what` (a browser window, a folder, a dialog) must not open on this screen: test mode without
    ROLEKEEL_ALLOW_BROWSER=1. The reason is written to the log, one line."""
    if not sandbox.active() or os.environ.get(ALLOW_VARIABLE) == "1":
        return False
    note(f"test mode: {what} was not opened (set {ALLOW_VARIABLE}=1 to allow it)")
    return True


def note(text):
    try:
        from . import desktop
        desktop.log(text)
    except Exception:
        pass


# ------------------------------------------------------------------------------------------------- the parent process
class Parent:
    """A handle on another process that stays valid when its number is reused. -> `.alive()`."""

    def __init__(self, pid):
        self.pid, self.handle = int(pid), None
        if os.name == "nt":
            import ctypes
            kernel = ctypes.WinDLL("kernel32", use_last_error=True)
            kernel.OpenProcess.restype = ctypes.c_void_p
            kernel.OpenProcess.argtypes = [ctypes.c_uint32, ctypes.c_int, ctypes.c_uint32]
            kernel.WaitForSingleObject.argtypes = [ctypes.c_void_p, ctypes.c_uint32]
            kernel.GetExitCodeProcess.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
            self._kernel = kernel
            self.handle = kernel.OpenProcess(0x00100000 | 0x1000, False, self.pid)  # SYNCHRONIZE | QUERY_LIMITED
            self._missing = not self.handle and ctypes.get_last_error() == 87  # ERROR_INVALID_PARAMETER: no such process

    def alive(self):
        if os.name == "nt":
            if not self.handle:
                return not self._missing  # access denied or unknown: assume it is there rather than stop by mistake
            import ctypes
            if self._kernel.WaitForSingleObject(self.handle, 0) != 0x102:  # WAIT_TIMEOUT: still running
                return False
            code = ctypes.c_uint32()
            self._kernel.GetExitCodeProcess(self.handle, ctypes.byref(code))
            return code.value == 259  # STILL_ACTIVE
        try:
            os.kill(self.pid, 0)
        except ProcessLookupError:
            return False
        except OSError:
            return True
        return True

    def close(self):
        if self.handle:
            self._kernel.CloseHandle(self.handle)
            self.handle = None


def parent_to_watch(explicit=None):
    """-> the process number to follow: the one named (--exit-with-parent, or the variable), else in test mode the one
    that started this process, else None (an ordinary start)."""
    given = explicit if explicit is not None else os.environ.get(PARENT_VARIABLE, "").strip() or None
    if given is not None:
        try:
            return int(given)
        except ValueError:
            return None
    if sandbox.active():
        parent = os.getppid()
        return parent if parent > 1 else None
    return None


def idle_minutes():
    """-> minutes without a request after which a test-mode start ends itself, or None (an ordinary start)."""
    if not sandbox.active():
        return None
    try:
        return max(0.05, float(os.environ.get(IDLE_VARIABLE, DEFAULT_IDLE_MINUTES)))
    except ValueError:
        return float(DEFAULT_IDLE_MINUTES)


def guard(server, stop, parent=None, idle=None, interval=0.5, hard_exit=True, clock=time.monotonic):
    """Watch from a background thread. `stop()` is called once when the parent is gone or the idle limit is passed;
    if the process is still there EXIT_WITHIN seconds later it ends itself. -> the thread, or None when there is
    nothing to watch."""
    if parent is None and idle is None:
        return None
    follow = Parent(parent) if parent is not None else None

    def watch():
        reason = ""
        while not reason:
            time.sleep(interval)
            if follow is not None and not follow.alive():
                reason = f"the process that started Rolekeel ({follow.pid}) is gone"
            elif idle is not None and clock() - getattr(server, "last_seen", clock()) > idle * 60 and not _busy(server):
                reason = f"no request for {idle:g} minutes in test mode"
        note(f"closing: {reason}")
        if hard_exit:
            threading.Timer(EXIT_WITHIN - 1, lambda: os._exit(3)).start()
        with contextlib.suppress(Exception):
            stop()

    thread = threading.Thread(target=watch, name="rolekeel-guard", daemon=True)
    thread.start()
    return thread


def _busy(server):
    try:
        return bool(server.job.snapshot()["running"])
    except Exception:
        return False


def contain():
    """Windows: put this process in a job that ends every process it started (the window's engine included) when it
    ends, however it ends. Used only for test-mode and watched starts. -> True when done."""
    if os.name != "nt":
        return False
    try:
        import ctypes
        from ctypes import wintypes
        kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel.CreateJobObjectW.restype = wintypes.HANDLE
        kernel.GetCurrentProcess.restype = wintypes.HANDLE

        class Basic(ctypes.Structure):
            _fields_ = [("a", ctypes.c_int64), ("b", ctypes.c_int64), ("flags", wintypes.DWORD),
                        ("c", ctypes.c_size_t), ("d", ctypes.c_size_t), ("e", wintypes.DWORD), ("f", ctypes.c_size_t),
                        ("g", wintypes.DWORD), ("h", wintypes.DWORD)]

        class Extended(ctypes.Structure):
            _fields_ = [("basic", Basic), ("io", ctypes.c_uint64 * 6), ("i", ctypes.c_size_t), ("j", ctypes.c_size_t),
                        ("k", ctypes.c_size_t), ("l", ctypes.c_size_t)]

        job = kernel.CreateJobObjectW(None, None)
        info = Extended()
        info.basic.flags = 0x2000  # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
        if not job or not kernel.SetInformationJobObject(job, 9, ctypes.byref(info), ctypes.sizeof(info)):
            return False
        if not kernel.AssignProcessToJobObject(job, kernel.GetCurrentProcess()):
            return False
        contain.handle = job  # kept open until the process ends
        return True
    except Exception:
        return False


def watched_start(server, stop, explicit=None):
    """Called by every way of starting the app once the server exists. Test mode and --exit-with-parent are watched;
    an ordinary start is not touched. -> the guard thread or None."""
    parent = parent_to_watch(explicit)
    idle = idle_minutes()
    if parent is None and idle is None:
        return None
    contain()
    if parent is not None and not Parent(parent).alive():
        note(f"closing: the process that started Rolekeel ({parent}) was already gone")
        threading.Timer(EXIT_WITHIN - 1, lambda: os._exit(3)).start()
        with contextlib.suppress(Exception):
            threading.Thread(target=stop, daemon=True).start()
        return None
    return guard(server, stop, parent=parent, idle=idle)


# --------------------------------------------------------------------------------------------------------- memory
def memory():
    """-> {"free_mb", "total_mb", "commit_free_mb", "limit_free_mb"} for this computer and, when this process runs in a
    job with a memory limit, for that limit (None otherwise). {} where it cannot be read."""
    if os.name != "nt":
        return {}
    try:
        import ctypes
        from ctypes import wintypes

        class Status(ctypes.Structure):
            _fields_ = [("length", wintypes.DWORD), ("load", wintypes.DWORD)] + [
                (name, ctypes.c_uint64) for name in ("total", "free", "page_total", "page_free", "v_total", "v_free", "x")]

        status = Status()
        status.length = ctypes.sizeof(status)
        kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        if not kernel.GlobalMemoryStatusEx(ctypes.byref(status)):
            return {}
        mb = 1024 * 1024
        found = {"free_mb": status.free // mb, "total_mb": status.total // mb,
                 "commit_free_mb": status.page_free // mb, "limit_free_mb": _job_free_mb(kernel)}
        return found
    except Exception:
        return {}


def _job_free_mb(kernel):
    """Room left under a job's memory limit (what is left of the limit after the highest use so far), or None."""
    import ctypes
    from ctypes import wintypes

    class Basic(ctypes.Structure):
        _fields_ = [("a", ctypes.c_int64), ("b", ctypes.c_int64), ("flags", wintypes.DWORD), ("c", ctypes.c_size_t),
                    ("d", ctypes.c_size_t), ("e", wintypes.DWORD), ("f", ctypes.c_size_t), ("g", wintypes.DWORD),
                    ("h", wintypes.DWORD)]

    class Extended(ctypes.Structure):
        _fields_ = [("basic", Basic), ("io", ctypes.c_uint64 * 6), ("process_limit", ctypes.c_size_t),
                    ("job_limit", ctypes.c_size_t), ("peak_process", ctypes.c_size_t), ("peak_job", ctypes.c_size_t)]

    info = Extended()
    if not kernel.QueryInformationJobObject(None, 9, ctypes.byref(info), ctypes.sizeof(info), None):
        return None
    mb, room = 1024 * 1024, []
    if info.basic.flags & 0x200 and info.job_limit:
        room.append((info.job_limit - info.peak_job) // mb)
    if info.basic.flags & 0x100 and info.process_limit:
        room.append((info.process_limit - own_commit()) // mb)
    return max(0, min(room)) if room else None


def own_commit():
    """Bytes of memory this process has committed (private bytes)."""
    import ctypes
    from ctypes import wintypes

    class Counters(ctypes.Structure):
        _fields_ = [("cb", wintypes.DWORD), ("faults", wintypes.DWORD)] + [
            (name, ctypes.c_size_t) for name in ("peak_ws", "ws", "pp_pool", "p_pool", "np_pool", "nn_pool", "pagefile",
                                                 "peak_pagefile")]

    counters = Counters()
    counters.cb = ctypes.sizeof(counters)
    ctypes.windll.psapi.GetProcessMemoryInfo(ctypes.windll.kernel32.GetCurrentProcess(), ctypes.byref(counters),
                                             counters.cb)
    return counters.pagefile


def room_mb(found=None):
    """-> the smallest amount of free memory that applies to this process, in MB, or None when unknown."""
    found = memory() if found is None else found
    values = [found[k] for k in ("free_mb", "commit_free_mb", "limit_free_mb") if found.get(k) is not None]
    return min(values) if values else None


def check_memory(report=note, reading=None):
    """The start-up check. Below LOW_FREE_MB free: say so (log and the window's notice) and run in reduced mode.
    -> the notice, or ""."""
    global reduced, low_memory_notice
    room = room_mb()
    if room is None or room >= LOW_FREE_MB:
        reduced, low_memory_notice = False, ""
        return ""
    if reduced and low_memory_notice:
        return low_memory_notice  # said once
    reduced = True
    low_memory_notice = (f"This computer has only about {room} MB of free memory. Rolekeel runs in a reduced mode "
                         "(smaller steps, nothing in parallel). Close other programs for full speed; your data is not "
                         "affected.")
    report(f"low memory: about {room} MB free; reduced mode")
    with contextlib.suppress(Exception):
        from . import upgrade
        if low_memory_notice not in upgrade.NOTICES:
            upgrade.NOTICES.append(low_memory_notice)  # shown at the top of the window
    return low_memory_notice


def trim_caches():
    """Empty the in-memory caches of Rolekeel's own modules (they are only shortcuts)."""
    for module in list(sys.modules.values()):
        if getattr(module, "__name__", "").startswith("rolekeel"):
            for value in list(vars(module).values()):
                if isinstance(value, functools._lru_cache_wrapper):
                    value.cache_clear()
    gc.collect()


def is_memory_error(error):
    return isinstance(error, MemoryError) or (isinstance(error, OSError) and getattr(error, "winerror", 0) in (8, 14, 1455))
    # 8 not enough memory, 14 out of memory, 1455 the paging file is too small
