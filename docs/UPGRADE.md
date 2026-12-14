# Upgrading from Rolekeel 0.1 (script package) to 0.2 (installer)

**What the installer does.** Before it replaces anything it saves ONE checked copy of the program it is about to replace (the `.zip` with a
SHA-256 for every file) in `%LOCALAPPDATA%\Rolekeel\previous-program`, outside your data and your documents. The next upgrade replaces that copy; removing
Rolekeel removes it too unless you keep it (the removal asks). If the copy cannot be made and checked, nothing is replaced unless you say so. It then replaces only
the program: the old `runtime` folder, `setup_rolekeel.py`, `Uninstall Rolekeel.cmd`, the readme and
the two old shortcuts (made again: one Start menu entry, one desktop entry if you tick it). Rolekeel then appears once under Installed apps.
Your data folder (`%USERPROFILE%\.rolekeel`) is not touched, moved or copied by the installer, not even by a test file.

**First start.** Rolekeel sees data from 0.1 and asks in a box (OK, or Cancel to close with nothing changed). It then saves a checked copy of the
whole folder: one `.zip` with a SHA-256 for every file, each read back and compared, empty folders included, as
`%APPDATA%\Rolekeel\backups\rolekeel-backup-before-0.2-<date-time>.zip` (or, if that fails, `Rolekeel backups` beside your data folder).
If no verified copy can be made (no space, a file that cannot be read) your data is not opened and nothing is changed. Only then is the small
file `workspace.json` stamped (`format`, `upgraded_at`, `upgrade_backup`) in one step; no record is rewritten, renamed or moved, and everything
is read again and compared (a difference puts the old mark back). Nothing is deleted and the data stays where it is. A folder that refuses the
stamp (read only) is left unchanged, with its copy. A damaged `workspace.json` is copied first and not stamped. Starts that ask nothing
(command line, daily run, browser start) never take over old data: they stop with "This data folder is from an older version; open Rolekeel once to upgrade
it (your data is untouched)" and write nothing. Only the window's question, or `--upgrade-data` on a command (`rolekeel-cli --upgrade-data list`), does it, with
the same checked copy first.

**Approvals not yet sent.** An approval is bound to the exact package it was given for. After the take-over, the notice says for each approved but not yet
recorded application whether its approval still matches the package as this version builds it (then nothing is to be done) or no longer counts (recording it as
sent is refused; open it, review it and approve it again before you send it). It is computed with the same test the recording uses, never carried over silently.
Sent applications are unchanged.

**Interrupted?** If Rolekeel is closed or killed at any moment, the folder is either exactly as it was or fully stamped. The next start
continues and reuses the earlier copy if it still matches the data exactly.

**Going back to the previous version (program and data).** Read only first: `rolekeel-cli rollback --check` (or Your data, Go back to the previous version) checks
that the data copy from before the upgrade and the kept program copy are present and match their hashes, lists in plain words what you made since (it stays in your
current data) and answers YES or NO. If no upgrade converted your data, there is no earlier copy to restore; going back then
uses a copy of your data as it is now. Then `rolekeel-cli rollback --apply --confirm "ROLL BACK"` (the window asks once instead) saves a fresh checked copy of the
CURRENT data, unpacks the data as it was before the upgrade into a NEW folder next to the current one (`<data folder>-before-upgrade-<date>`; without a
conversion, `<data folder>-for-previous-version-<date>`), unpacks the previous
program into a NEW folder next to the installation (`Rolekeel previous version`, with a start file that points it at that data folder), and writes `WHAT I DID AND
HOW TO UNDO IT.txt` there. Add `--start-menu-entry` for a Start menu entry (made only on request). The current version, its data and its settings are not changed;
nothing is overwritten or deleted; a run that is killed leaves no half-made folder in place. Close Rolekeel before starting the previous version (they cannot run
together). To go forward again, choose the restored folder under Your data (or `rolekeel-cli data --use <folder>`); Rolekeel asks and saves a checked copy first.
Without a program copy, or with a damaged copy, going back refuses with a plain message. A backup can also be restored by hand: `rolekeel-cli data --restore <copy.zip>
--to <new empty folder>`; the copy is an ordinary zip file.

**From a 0.2.0 release candidate.** Run the new installer over it. Your data is in the same format and is not converted; a
checked copy of the candidate program is kept. To return to the candidate and keep working with your current records, run the
candidate's installer again. "Go back" instead unpacks the candidate with a separate folder of data: a copy of your data as it
is now (`<data folder>-for-previous-version-<date>`), or, if a candidate had converted 0.1.0 data, the data from before that
conversion (`<data folder>-before-upgrade-<date>`); the check lists what you made since.
