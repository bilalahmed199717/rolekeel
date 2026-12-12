"""Runs last (its name sorts after every other module): nothing started by the test run may still be there."""
import gc
import os
import threading
import time
import unittest

import helpers


def children():
    """Process numbers of the programs this process started that are still running."""
    me = os.getpid()
    if os.name == "nt":
        import ctypes
        from ctypes import wintypes

        class Entry(ctypes.Structure):
            _fields_ = [("size", wintypes.DWORD), ("usage", wintypes.DWORD), ("pid", wintypes.DWORD),
                        ("heap", ctypes.c_size_t), ("module", wintypes.DWORD), ("threads", wintypes.DWORD),
                        ("parent", wintypes.DWORD), ("priority", ctypes.c_long), ("flags", wintypes.DWORD),
                        ("name", ctypes.c_wchar * 260)]

        kernel = ctypes.WinDLL("kernel32")
        kernel.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
        snapshot = kernel.CreateToolhelp32Snapshot(2, 0)
        found, entry = [], Entry()
        entry.size = ctypes.sizeof(entry)
        more = kernel.Process32FirstW(snapshot, ctypes.byref(entry))
        while more:
            if entry.parent == me and entry.pid != me:
                found.append((entry.pid, entry.name))
            more = kernel.Process32NextW(snapshot, ctypes.byref(entry))
        kernel.CloseHandle(snapshot)
        return found
    found = []
    for name in os.listdir("/proc") if os.path.isdir("/proc") else []:
        if name.isdigit():
            try:
                fields = open(f"/proc/{name}/stat").read().rsplit(")", 1)[1].split()
            except OSError:
                continue
            if int(fields[1]) == me:
                found.append((int(name), name))
    return found


class NothingIsLeft(unittest.TestCase):
    def test_no_child_process_no_server_thread_is_left(self):
        gc.collect()
        for _ in range(50):  # a stopped thread needs a moment to end
            leftover = [t for t in threading.enumerate()
                        if t is not threading.main_thread() and t.is_alive()
                        and (not t.daemon or "serve_forever" in t.name or t.name in ("test-server", "rolekeel-guard"))]
            if not leftover and not children():
                break
            time.sleep(0.1)
        self.assertEqual([(t.name, t.daemon) for t in leftover], [], "threads of the test run are still alive")
        self.assertEqual(children(), [], "programs started by the test run are still running")


if __name__ == "__main__":
    unittest.main()
