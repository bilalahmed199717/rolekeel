# Status

## Licence status

Rolekeel v0.1.0 and the public branch dev/v0.2.0 up to commit 8e7b8e3 are published under the MIT Licence and stay so. Later work on v0.2.0 is not published; when it is, it is intended to be source-available for free personal use with commercial and organisational use needing permission; no licence for that later work has been granted yet and the terms are still being settled.

## What v0.1.0 is

The first public version: a command-line script package (Python 3.11 or newer) released under the MIT Licence. It screens vacancies against facts you have verified, detects duplicates, checks text documents, records a human approval bound to the exact package, and keeps a local tracker. It never submits an application or sends a message. See the [README](../README.md) and [CHANGELOG](../CHANGELOG.md).

## What v0.2.0 is becoming

v0.2.0 is not released. It is being built as a standalone Windows desktop app. The goals, as they stand in the local work:

- a window and an installer, so Python is not needed;
- a choice of where your data folder lives, with backup and restore;
- an upgrade from v0.1 that makes a checked copy of your data first and asks before changing anything, and a way back: the installer keeps one checked copy of the program it replaces, and a rollback restores your pre-upgrade data into a new folder and the old program into another new folder, deleting nothing;
- it works without any AI service; a model's advice stays optional;
- a setup for any country and profession, not only the examples in v0.1;
- job sources with their terms shown, public pages to open by hand where no program may read a source;
- a shortlist that gives reasons, and requirements read from a posting and compared with your own facts;
- CV and cover-letter drafting from your recorded facts, always with your approval before anything is used;
- a record of your applications and outcomes.

The safeguards of v0.1 are meant to stay: the program sends nothing, and an approval counts only for exactly the package you reviewed.

The screenshots in [docs/screenshots](screenshots/README.md) show this unreleased build on fictional data. They do not show v0.1.0.

## How it has been tested

Tested by the author, with fictional data, in sandboxed folders on Windows 11: the automated test suite, installing over a v0.1 data folder and upgrading in place, the packaged app's demo workflow, several display scalings, keyboard-only use, starting offline, damaged backups, rolling back to the previous version, leaving the app open for a while, forced low-memory runs (the data files stayed byte for byte unchanged), and checking that closing or killing the app leaves no background process behind. All of this was done on fictional replicas, never on anyone's real data. Test counts are not quoted here because they change with every commit.

## What has not been tested

- a clean Windows 10 machine;
- a machine without the Microsoft WebView2 runtime (a broken runtime was only simulated; the app then opens the page in the default browser);
- how Windows SmartScreen and Defender treat the installer (it is unsigned);
- slow disks, and the very lowest memory limits, where the window engine cannot start and the browser is used instead;
- the Windows scheduled task the app can create;
- native file dialogs at high display scaling (page scaling of 125% and 150% was checked);
- the rollback confirmation in a live window (it is covered by automated tests).

Results the program gives are indicative. See [KNOWN_LIMITATIONS.md](KNOWN_LIMITATIONS.md), [ROADMAP.md](ROADMAP.md) and [FEEDBACK.md](FEEDBACK.md).