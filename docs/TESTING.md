# Testing Rolekeel safely

Start the app for a test only in a sandbox, so that it cannot touch your own data or your screen:

- `ROLEKEEL_SANDBOX=<full path of an empty test folder>` (not a drive, not your user folder). Settings, data, backups, the
  log and the browser engine's folder all have to be inside it. If any is not, or one is your own Rolekeel data or a
  folder holding `.rolekeel-private`, Rolekeel refuses to start with one line and exit code 2 (3 for the window).
  Paths are compared by the system's final path, so `subst` drives, junctions, links, short names and case do not matter.
- `ROLEKEEL_CONFIG_DIR=<folder inside the sandbox>` and `ROLEKEEL_HOME=<workspace folder inside the sandbox>`.
- Never set `USERPROFILE` to the sandbox itself. A fictional fake home elsewhere is fine.

Nothing is left running: in test mode the app (window or `rolekeel app --no-window`) follows the process that started it
and ends within about 3 seconds after it is gone; `--exit-with-parent PID` follows another process instead (use it when a
launcher script ends at once) and works outside test mode too. In test mode it also ends after 30 minutes without a
request (`ROLEKEEL_SANDBOX_IDLE_MINUTES` changes that). On Windows the app runs in a job that ends everything it started,
the browser engine included. A start by a person, without sandbox or flag, is never watched.

In test mode no browser window, folder window or message box opens (confirmation boxes answer No, file dialogs answer
"cancelled"); a line in the log says what was skipped. `ROLEKEEL_ALLOW_BROWSER=1` allows them.

In unit tests start servers, threads and programs with `helpers.start_server`, `start_thread` and `spawn`, which stop them
with `addCleanup`. `tests/test_zz_nothing_left.py` runs last and fails if a child process or a server thread is left.
