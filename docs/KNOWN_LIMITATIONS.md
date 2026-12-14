# Known limitations

These apply to 0.2.0 (Windows 10 and 11, 64-bit) unless a line says v0.1.0. v0.1.0 is described in its own [README](https://github.com/bilalahmed199717/rolekeel/blob/v0.1.0/README.md).

- **Maintenance mode.** No feature releases are scheduled, and limitations listed here may stay.
- **Job coverage is uneven.** For many countries, professions and junior roles the permitted sources hold few relevant jobs
  or none. UK nursing and health posts have no automatic source. Employer career pages have to be added by you.
- **US seasonal jobs** cover temporary non-farm work only. They are recorded by their weekly hours (for example full-time);
  that the work is seasonal, and its dates, are in the text.
- **Unsigned installer.** Windows may warn about an unknown publisher, and Smart App Control or a managed PC may refuse to run it. Do not switch off a Windows protection to install Rolekeel; if it is blocked, do not use the installer. Antivirus programs sometimes flag programs built this way: compare the SHA-256 first.
- **Not legal advice.** Rolekeel knows no country's immigration, tax or employment law. `ELIGIBLE` means that nothing in your settings and the posting's wording stops the vacancy; it is not a statement that you may work there. Questions about your right to work, sponsorship or visa are yours to answer.
- **Results are indicative.** Reading rules are fixed patterns, not understanding. They can miss or misread a line. Read the posting.
- **Nine reading languages.** English and German rules, and rule packs for French, Spanish, Portuguese, Italian, Dutch,
  Polish and Swedish. Postings in other languages are left for you to read.
- **No permitted automated source for many regulated professions** (for example nursing, teaching and the trades in most countries). For those, the program offers public pages to open yourself, import and paste.
- **Reading a very large data set takes a while.** With about 1,000 stored postings the first screen appeared after a few seconds and filled in while the postings were read; reading all of them took about half a minute once, and later starts were faster. Unread postings are shown as not yet read and never count as suitable. Small test, indicative.
- **Going back can leave later changes behind.** If an upgrade converted your data (from 0.1.0), going back restores the copy
  taken before that; what you recorded since stays in your current data and a safety backup, not in the restored folder, and
  the old version cannot read profile keys that only the new version saves. If nothing was converted, it gets a copy of your
  data as it is now.
- **Small tests of usefulness.** In a small test with four fresh users, one still received few useful postings out of ten. There is no evidence yet that it improves anyone's interview rate.
- **Cover letters.** The "why this position" text must be written or confirmed by you. Salutations for some languages are customary, not sourced.
- **Rough edges.** Some wording is still technical, a few requirement types need a manual answer, and some everyday tasks take more clicks than they should. Open an issue if one costs you time.
- **Not tested** on a clean Windows 10 machine, on a machine without WebView2, with real SmartScreen or Defender behaviour, on slow disks, or with file dialogs at 150% scaling. With very little free memory the window engine is skipped and the browser is used, with a notice.
- **One person, one computer.** The tracker is not for teams.
- **No code that submits or sends.** You send every application yourself.
- **Sources change and are shared politely.** A board name can stop existing (the Source health table says so). Sources are read
  a few at a time but never more than one request at once to the same site; a source read recently is skipped for a few hours,
  and Arbeitnow, which you must opt in to, is read at most every 15 minutes.
- **"Best matches" is deliberately short.** It needs a title you look for, or for a beginner a posting worded for their stage. A
  job that merely touches your field is under "worth a look", so check that list too.
- **Job titles decide the immediate-income lane.** A student-job posting that does not say so in its title stays on the career track.
- **Sites that are never requested** are a fixed list matched on the site's name (for example `reed`, `seek` or
  `monster`), so an unrelated site with such a name is refused too: paste its text. Other sites are judged by
  `robots.txt`, which does not say what their terms allow.
- **The pause between requests** is shared by the window and a scheduled search of the same user. It does not cover other programs, other users of the computer or another computer, and a "too many
  requests" answer is remembered only by the search that received it.
