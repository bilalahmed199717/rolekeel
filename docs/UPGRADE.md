# Upgrading from Rolekeel 0.1 (script package) to 0.2 (installer)

**What the installer does.** It replaces only the program: the old `runtime` folder, `setup_rolekeel.py`, `Uninstall Rolekeel.cmd`, the readme and
the two old shortcuts (made again: one Start menu entry, one desktop entry if you tick it). Rolekeel then appears once under Installed apps.
Your data folder (`%USERPROFILE%\.rolekeel`) is not touched, moved or copied by the installer, not even by a test file.

**First start.** Rolekeel sees data from 0.1 and asks in a box (OK, or Cancel to close with nothing changed). It then saves a checked copy of the
whole folder: one `.zip` with a SHA-256 for every file, each read back and compared, empty folders included, as
`%APPDATA%\Rolekeel\backups\rolekeel-backup-before-0.2-<date-time>.zip` (or, if that fails, `Rolekeel backups` beside your data folder).
If no verified copy can be made (no space, a file that cannot be read) your data is not opened and nothing is changed. Only then is the small
file `workspace.json` stamped (`format`, `upgraded_at`, `upgrade_backup`) in one step; no record is rewritten, renamed or moved, and everything
is read again and compared (a difference puts the old mark back). Nothing is deleted and the data stays where it is. A folder that refuses the
stamp (read only) is left unchanged, with its copy. A damaged `workspace.json` is copied first and not stamped. Starts without a window
(command line, daily run, browser start) do the same without asking and show the notice in the page.

**Approvals not yet sent.** An application you approved in 0.1 but had not recorded as sent keeps its approval in your history, but 0.2 checks
packages more strictly, so it may need to be approved again before you send it. Sent applications are unchanged.

**Interrupted?** If Rolekeel is closed or killed at any moment, the folder is either exactly as it was or fully stamped. The next start
continues and reuses the earlier copy if it still matches the data exactly.

**Going back to 0.1.0.** 0.1.0 reads the stamped folder until you save something new with 0.2 (for example profile settings 0.1.0 does not know,
which it refuses; approvals made in 0.2 may not count there). To go back safely: uninstall Rolekeel 0.2 (the old installer refuses a folder it did
not make), restore the copy into a new folder (Your data, Restore a backup, or `rolekeel-cli data --restore <copy.zip> --to <new empty folder>`;
restoring also makes that folder the one 0.2 uses, and stamps it), and give that folder to 0.1.0 (it reads `%USERPROFILE%\.rolekeel`, or
`ROLEKEEL_HOME`, or `--workspace`). The copy is an ordinary zip file and can be unpacked by hand.
