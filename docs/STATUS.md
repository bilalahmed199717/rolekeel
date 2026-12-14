# Status

## Licence status

Rolekeel v0.1.0 and the public branch dev/v0.2.0 up to commit 8e7b8e3 are published under the MIT Licence and stay so. From release candidate v0.2.0-rc1 on, the source and the Windows installer are public under the Rolekeel Community Licence 0.4 (provisional): free worldwide for individuals, organisations and commercial use need written permission. A lawyer has not reviewed the licence and its enforceability is uncertain; see [LICENSING](../LICENSING.md).

## What v0.1.0 is

The first public version: a command-line script package (Python 3.11 or newer) released under the MIT Licence. It screens vacancies against facts you have verified, detects duplicates, checks text documents, records a human approval bound to the exact package, and keeps a local tracker. It never submits an application or sends a message. See the [README of v0.1.0](https://github.com/bilalahmed199717/rolekeel/blob/v0.1.0/README.md) and the [CHANGELOG](../CHANGELOG.md).

## What v0.2.0 is

0.2.0 is the stable release of the standalone Windows desktop app and the final planned release: from here the project is
**maintenance only**. It has a window and an installer (Python is included), a choice of where your data lives with backup
and restore, a checked upgrade from earlier versions with a way back, a setup for any country and profession, job sources
shown with their terms, a shortlist with reasons, CV and cover-letter drafting from your recorded facts, a record of
applications and outcomes, and optional AI advice that is off by default. It sends nothing and an approval counts only for
exactly the package you reviewed. Changes since the second release candidate are in the [CHANGELOG](../CHANGELOG.md).

**Maintenance only** means: no features are planned. Fixes, when the maintainer makes them, are mainly for serious security
problems, risks of losing data and essential compatibility. Nobody is obliged to act on a suggestion.

**Supported platform:** Windows 10 and 11, 64-bit. Linux and macOS: the command-line version only, tested by continuous
integration but not used interactively.

**Continuous integration** ([runs](https://github.com/bilalahmed199717/rolekeel/actions/workflows/ci.yml)): the test suite runs on Windows, Linux and macOS with
Python 3.11 and 3.14. On hosted macOS the app starts slowly; why has not been measured.

**Where to get it:** the [v0.2.0 release](https://github.com/bilalahmed199717/rolekeel/releases/tag/v0.2.0) has the Windows installer and its SHA-256 checksum, and
its source is in this repository at the tag `v0.2.0`. The release candidates and v0.1.0 stay available unchanged; v0.1.0
stays MIT.

The screenshots in [docs/screenshots](screenshots/README.md) show release candidate 0.2.0rc1 on fictional data. 0.2.0 keeps
those screens and adds job-source offers to the guided setup and in-place answers to some questions.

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