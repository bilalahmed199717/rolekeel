"""Command line interface. The same commands serve people and coding agents."""
import argparse
import getpass
import json
import os
import re
import sys
from datetime import date, datetime
from pathlib import Path

from . import (__version__, analytics, approvals, boardfinder, boards, cvgen, cvimport, datafolder, demo, desktop, discovery, duplicates, facts, forms, history, mail,
               requirements, schedule, screening, server, service, shortlist, skills, storage, tracker, window)
from . import appstate, careers, catalogue, followups, lifecycle, notify, recovery, rollback as rollback_, sandbox, sourcehealth, storage, upgrade
from .workspace import FICTIONAL_NAMES, PLACEHOLDER_NAME, Workspace, WorkspaceError, default_path


# Control and text-direction characters from a posting or a feed could hide or reorder what you are about to approve.
_CONTROL = re.compile("[\x00-\x08\x0b-\x1f\x7f-\x9f\u200b-\u200f\u2028-\u202e\u2066-\u2069]")


def out(text=""):
    print(_CONTROL.sub("", str(text)))


def show_screen(ws, vacancy_id):
    vacancy = ws.vacancy(vacancy_id)
    result = screening.assess(vacancy, ws.profile(), requirements.stored(ws, vacancy_id, vacancy))
    duplicate = duplicates.check(vacancy, tracker.records(ws))
    out(f"{vacancy_id}: {vacancy['company']} | {vacancy['title']}")
    out(f"  eligibility : {result['decision']}")
    for severity, text in result["reasons"]:
        out(f"    - [{severity}] {text}")
    out(f"  history     : {duplicate['decision']}")
    for record_id, strength, basis in duplicate["evidence"]:
        out(f"    - {record_id}: {strength}, {basis}")
    entry = discovery.load(ws)["vacancies"].get(vacancy_id, {})
    checked = f" (checked {entry['checked_on']})" if entry.get("checked_on") else ""
    out(f"  still open  : {discovery.verification(entry, date.today())}{checked}")


def again(args, command):
    """The command to show a person, keeping the workspace they chose."""
    chosen = args.workspace or os.environ.get("ROLEKEEL_HOME")
    flag = f' --workspace "{chosen}"' if chosen else ""
    return f"rolekeel {command}{flag}"


def show_assessment(ws, vacancy_id):
    path = ws.assessments / f"{vacancy_id}.json"
    if path.is_file():
        data = storage.read_json(path)
        out(f"  AI advice   : {data.get('fit')} (from {data.get('source')}; advice only): {data.get('summary')}")


def show_review(package):
    vacancy = package["vacancy"]
    out(f"PACKAGE FOR REVIEW: {vacancy['company']} | {vacancy['title']}")
    out(f"  eligibility : {package['eligibility']['decision']}")
    for severity, text in package["eligibility"]["reasons"]:
        out(f"    - [{severity}] {text}")
    out(f"  history     : {package['duplicate']['decision']}")
    out(f"  documents   : {', '.join(package['files']) or 'none'}")
    for text in package["documents"]["warnings"]:
        out(f"    - [warning] {text}")
    if package["blockers"]:
        out("  NOT APPROVABLE:")
        for text in package["blockers"]:
            out(f"    - {text}")
        return
    if package["conditions"]:
        out(f"  OPEN QUESTIONS to answer at approval ({len(package['conditions'])}):")
        for number, (_, text) in enumerate(package["conditions"], start=1):
            out(f"    {number}. {text}")
    out(f"  digest      : {package['digest'][:12]}")


def command_init(args):
    ws = Workspace.create(args.workspace)
    out("Workspace created. Next: fill in profile.toml with your own facts (docs/CONFIGURATION.md).")
    out(f"Folder: {ws.root}")


def command_demo(args):
    if args.workspace:
        demo.run(Workspace.create(args.workspace, demo=True), out)
    else:
        with sandbox.temporary() as folder:
            demo.run(Workspace.create(Path(folder) / "workspace", demo=True), out)


def command_add(args):
    ws = Workspace.open(args.workspace)
    ws.add_vacancy(args.id, storage.read_json(sandbox.check(args.file, "That file")))
    out(f"Added vacancies/{args.id}.json. Put your CV for it in documents/{args.id}/")


def _source_name(key):
    kind, _, board = key.partition(":")
    if kind == "rss":
        board = board.split("//", 1)[-1].split("/", 1)[0]
    elif kind == "file":
        board = Path(board).name
    return f"{kind} {board}"


def show_run(summaries, out=None):
    """-> how many sources could not be read."""
    out = out or globals()["out"]
    failed = 0
    for item in summaries:
        name = _source_name(item["source"])
        if item.get("resting_until"):
            why = item.get("why") or "nothing new or unreadable lately; --all reads it now"
            out(f"{name}: not read, resting until {item['resting_until']} ({why})")
            if item.get("added") or item.get("waiting"):
                out(f"    Without a new download: {len(item['added'])} waiting added, {item['waiting']} still waiting.")
            continue
        if item["error"]:
            failed += 1
            out(f"{name}: NOT READ - {item['error']}")
            if item.get("added"):
                out(f"    Without a new download: {len(item['added'])} that were waiting added.")
            continue
        for text in item["skipped"]:
            out(f"skipped: {text}")
        parts = [f"{item['listed']} listed", f"{item['matching']} matching", f"{len(item['added'])} added"]
        if item.get("elsewhere"):
            parts.append(f"{item['elsewhere']} outside your search countries")
        if item.get("off_target"):
            parts.append(f"{item['off_target']} not the kind of job you asked for")
        if item.get("out_of_area"):
            parts.append(f"{item['out_of_area']} too far from your places")
        if item.get("expired"):
            parts.append(f"{item['expired']} past their closing date")
        if item["waiting"]:
            parts.append(f"{item['waiting']} more waiting for the next run (limit)")
        if item["duplicate"]:
            parts.append(f"{item['duplicate']} already stored under another id")
        if item["closed"]:
            parts.append(f"{item['closed']} now closed")
        if item.get("unchanged"):
            parts.append(f"unchanged ({item['unchanged']}), nothing to process")
        out(f"{name}: " + ", ".join(parts) + ".")
        if item.get("cut"):
            total = f" of {item['cut']['total']}" if item["cut"].get("total") else ""
            onward = "; the next search goes on from where it stopped" if item["cut"].get("continues") else ""
            out(f"    Not all read: {item['cut']['read']}{total} entries, newest first{onward}.")
        if item.get("shrunk"):
            out("    The board lists far fewer openings than before, so nothing was marked closed.")
    for kind in dict.fromkeys(item["source"].split(":", 1)[0] for item in summaries if not item.get("error")):
        if boards.notice(kind):
            out(f"Note on {kind}: {boards.notice(kind)}")
    return failed


NO_SOURCES = ("No job sources yet: sources.toml holds only your filter. Add a"
              " [[source]], or use Sources in the window.")


def command_fetch(args):
    ws = Workspace.open(args.workspace)
    if bool(args.kind) != bool(args.board):
        raise WorkspaceError("Give both a source kind and a board, or neither to read sources.toml.")
    if args.kind:
        sources, lanes = [{"kind": args.kind, "board": args.board}], []
        if not args.accept_terms:
            forms.require_terms(ws, sources, [])
    else:
        sources, lanes = discovery.configuration(ws)
        if not sources:
            out(NO_SOURCES)
    sandbox.check_sources(sources)
    summaries = discovery.run(ws, sources, lanes, everything=args.all or bool(args.kind), limit=args.limit,
                              match=args.match, force=args.force)
    if args.kind and summaries[0].get("error"):
        raise WorkspaceError(summaries[0]["error"])
    failed = show_run(summaries)
    out("Sources rarely say who may apply: complete country, remote_countries or sponsorship from each posting.")
    return 1 if failed else 0


def command_source_health(args):
    ws = Workspace.open(args.workspace)
    if args.measure:  # writes source_health.json, so only when asked; looking at the shortlist elsewhere changes nothing
        sourcehealth.record_productivity(ws, shortlist.build(ws)[0])
    found = sourcehealth.report(ws)
    if args.json:
        out(json.dumps(found, indent=2, ensure_ascii=False))
        return 0
    if found["problem"]:
        out(found["problem"])
    if found["notice"]:
        out(found["notice"])
    if not found["sources"]:
        out(NO_SOURCES)
    for row in found["sources"]:
        new = f", new job on {row['last_new_on']}" if row["last_new_on"] else ""
        out(f"{_source_name(row['source'])}: {row['status']} (read {row['last_ok'] or 'never'}, "
            f"{row['listings']} listed, {row['matching']} matching{new})")
        if row["advice"]:
            out(f"    {row['advice']}")
        if row["last_error"] and row["consecutive_failures"]:
            out(f"    last problem: {row['last_error']}")
    return 0


def command_sources(args):
    ws = Workspace.open(args.workspace)
    sources, lanes = discovery.configuration(ws)
    if not sources:
        out(NO_SOURCES)
    state = discovery.load(ws)
    if lanes:
        out("Lanes, in priority order: " + ", ".join(lane["name"] for lane in lanes))
    for source in sources:
        key = discovery.source_key(source)
        health = state["sources"].get(key, {})
        stored = sum(e.get("source") == key for e in state["vacancies"].values())
        out(f"{_source_name(key)}")
        out(f"    last read   : {health.get('last_success') or 'never'}   listed then: {health.get('listed', 0)}   "
            f"stored from it: {stored}")
        if health.get("failures"):
            out(f"    failing     : {health['failures']} day(s) in a row - {health.get('last_error', '')}")
        if health.get("empty_runs"):
            out(f"    nothing new : {health['empty_runs']} day(s) in a row")


def command_guide(args):
    """Where to look for work in your country and profession, including what no program may read for you."""
    ws = Workspace.open(args.workspace)
    guide = catalogue.guide(ws, args.country or "", args.profession or "")
    where = ", ".join(guide["countries"]) or "no country chosen yet (set one in your profile, or use --country)"
    out(f"Countries: {where}.  Professions: {', '.join(catalogue.GROUPS[g][0] if g in catalogue.GROUPS else g for g in guide['groups']) or 'any'}.")
    if guide["automatic"]:
        out("\nRolekeel can read for you (add under Sources):")
        for item in guide["automatic"]:
            out(f"  {item['kind']} {item['board']}: {item['because']}")
    else:
        out("\nNo automatic source fits your country and profession. The pages below are opened by you.")
    catalogue.render(guide["sections"], out)
    out("\nWhat to do:")
    for number, step in enumerate(guide["steps"], 1):
        out(f"  {number}. {step}")
    out("\nDates show when each address was last checked; 'answered' means a plain request to that page worked, not that "
        "the site suits you. Nothing here is requested while you use Rolekeel.")


def command_links(args):
    found = catalogue.links(args.country or "", args.profession or "")
    for entry in found:
        out(f"{entry['name']} ({entry['kind']}; {', '.join(entry['countries'])}; {' '.join(entry['professions'])})")
        out(f"  {entry['url']}\n  {entry['note']} [checked {entry.get('checked', '?')}: {entry['status_text']}]")
    out(f"\n{len(found)} link(s).")


def command_posting(args):
    """Read a vacancy from pasted text, a saved page or a page address, and optionally add it."""
    ws = Workspace.open(args.workspace)
    text = ""
    if args.file == "-":
        text = sys.stdin.read()
    elif args.file:
        text = storage.read_user_text(sandbox.check(args.file, "That file"))
    found = service.read_posting(ws, {"text": text, "url": args.url or ""})
    fields = found["fields"]
    out(f"Read as {'schema.org JobPosting data' if found['source'] == 'json-ld' else 'plain text'} ({found['how']}).")
    for key in ("company", "title", "location", "country", "arrangement", "employment_type", "salary", "url"):
        if fields.get(key):
            out(f"  {key:<16}: {fields[key]}")
    out(f"  description     : {len(fields.get('description', ''))} characters")
    if found["several"]:
        out(f"  the page holds {len(found['several'])} more posting(s): {'; '.join(found['several'][:5])}")
    for key in ("company", "title"):
        if getattr(args, key):
            fields[key] = getattr(args, key)
    missing = [k for k in ("company", "title", "description") if not fields.get(k)]
    if found["duplicate"]:
        d = found["duplicate"]
        out(f"  looks like       : {d['id']} ({d['company']} | {d['title']}) is already stored")
    if not args.add:
        out("Nothing was added. Add --add (and --company/--title when missing) to add it.")
        return 1 if missing else 0
    if missing:
        raise WorkspaceError("Still missing: " + ", ".join(missing) + ". Give --company and --title.")
    if found["duplicate"] and not args.yes:
        raise WorkspaceError("That looks like a vacancy you already have. Add --yes to add a second entry.")
    result = service.add_vacancy(ws, {**fields, "confirm": True})
    out(f"Added vacancies/{result['id']}.json")


def command_add_pasted(args):
    """Several postings you copied yourself from a job site -> a preview, and (without --dry-run) the complete ones added."""
    ws = Workspace.open(args.workspace)
    text = sys.stdin.read() if args.file == "-" else storage.read_user_text(sandbox.check(args.file, "That file"))
    found = service.import_preview(ws, {"text": text, "address": args.address or ""})
    rows, links = found["rows"], found["links"]
    if not rows and not links:
        raise WorkspaceError("Nothing to read in that text. Put a line of --- between postings.")
    out(f"Found {len(rows)} vacancy(ies) and {len(links)} web address(es) in the pasted text. Nothing is requested from any site.")
    for row in rows:
        f = row["fields"]
        out(f"{row['number']}. {f.get('title', '(no title)')} | {f.get('company', '(no company)')} | "
            f"{f.get('location', '-')} | {f.get('employment_type', '-')} | source: {row['source']['name'] or 'not given'}")
        if row["missing"]:
            out(f"     not found: {', '.join(row['missing'])}")
        for note in row["notes"]:
            out(f"     note: {note['text']}")
    for item in links:
        out(f"  address to open yourself: {item['source']}: {item['title'] or item['url']}")
    todo = [r for r in rows if r["suggest"] == "add"]
    unfit = [r for r in rows if r["suggest"] == "fix"]
    if args.dry_run:
        out(f"Dry run: {len(todo)} would be added, {len(rows) - len(todo) - len(unfit)} skipped as already known, "
            f"{len(unfit)} cannot be added until a company, title or text is given. Nothing was changed.")
        return 1 if unfit else 0
    result = service.import_add(ws, {"rows": [r["fields"] for r in todo], "links": [i["url"] for i in links]}) if todo or links else {"added": [], "problems": [], "links_saved": 0}
    for one in result["added"]:
        out(f"Added vacancies/{one['id']}.json")
    for problem in result["problems"]:
        out(f"Not added (number {problem['number']}): {problem['error']}")
    if links:
        out(f"{result['links_saved']} address(es) kept as 'open it, copy it, paste it' reminders.")
    skipped = len(rows) - len(todo)
    if skipped:
        out(f"{skipped} not added (already saved or applied, or incomplete). Add one by hand with 'posting --add --yes' if you want it.")
    return 1 if unfit or result["problems"] else 0


def command_verify(args):
    ws = Workspace.open(args.workspace)
    if args.seen:
        if len(args.ids) != 1:
            raise WorkspaceError("--seen records what you saw for exactly one vacancy.")
        discovery.record_observation(ws, args.ids[0], args.seen)
        out(f"{args.ids[0]}: {args.seen} (seen by you)")
        return 0
    ids = args.ids or [item["id"] for item in shortlist.build(ws)[0][:args.limit]]
    unread = 0
    for vacancy_id, status, detail in discovery.verify(ws, ids):
        unread += status == discovery.INACCESSIBLE
        out(f"{vacancy_id}: {status} - {detail}")
    return 1 if unread else 0


def command_dismiss(args):
    discovery.dismiss(Workspace.open(args.workspace), args.id, args.reason)
    out(f"{args.id}: no longer shortlisted. The vacancy file is kept.")


def command_shortlist(args):
    ws = Workspace.open(args.workspace)
    warn_demo_profile(ws)
    for line in shortlist.report(*shortlist.build(ws, lane=args.lane), limit=args.limit):
        out(line)


def command_daily(args):
    ws = Workspace.open(args.workspace)
    if not args.save:
        return _daily(args, ws, out)
    lines = [f"Rolekeel daily run, {datetime.now():%Y-%m-%d %H:%M}"]
    found = []
    try:
        return _daily(args, ws, lines.append, found)
    except Exception as error:  # an unattended run must leave a trace of why it stopped
        lines.append(f"STOPPED: {type(error).__name__}: {error}")
        raise
    finally:
        folder = ws.root / "reports"
        storage.write_text(folder / f"daily-{date.today().isoformat()}.txt",
                           "\n".join(_CONTROL.sub("", line) for line in lines) + "\n")
        if getattr(sys, "frozen", False) and appstate.load(ws)["notify"]:  # the installed app has a name to show
            notify.send(notify.summary(found))


def _daily(args, ws, out, found=None):
    warn_demo_profile(ws)
    failed = 0
    if not args.offline:
        if (ws.root / "sources.toml").is_file():
            out("== Sources ==")
            configured = discovery.configuration(ws)
            if not configured[0]:
                out(NO_SOURCES)
            sandbox.check_sources(configured[0])
            results = discovery.run(ws, *configured)
            if found is not None:
                found.extend(results)
            failed = show_run(results, out)
        # confirm what is about to be recommended, and only that
        due = [item["id"] for item in shortlist.build(ws, lane=args.lane)[0][:args.limit]
               if item["verification"] != discovery.OPEN_NOW]
        if due:
            discovery.verify(ws, due)
    out("== Shortlist ==")
    for line in shortlist.report(*shortlist.build(ws, lane=args.lane), limit=args.limit):
        out(line)
    data = tracker.records(ws)
    if data is not None:
        try:
            waiting = analytics.summary(data, follow_ups=followups.load(ws, data))["follow_up"]
        except WorkspaceError as error:
            waiting = []
            out(str(error))
        if waiting:
            out(f"{len(waiting)} application(s) are old enough to look at again: rolekeel stats")
    return 1 if failed else 0


def command_import_history(args):
    ws = Workspace.open(args.workspace)
    if args.undo:
        removed, kept, backup = history.undo(ws)
        out(f"Removed {removed} imported record(s). Previous tracker saved as {backup}.")
        if kept:
            out(f"Kept {kept} record(s) from that import because you changed them afterwards.")
        return 0
    if not args.file:
        raise WorkspaceError("Give a .csv or .json file, or --undo.")
    result = history.run(ws, args.file, dry_run=args.dry_run, assume_applied=args.assume_applied)
    if result["assumed"]:
        out(f"{len(result['assumed'])} row(s) have a date applied and no status: taken as applied "
            f"(rows {', '.join(map(str, result['assumed'][:20]))}{', ...' if len(result['assumed']) > 20 else ''}). "
            "Notes are not read for a status.")
    for number, reason in result["errors"]:
        out(f"row {number}: ERROR {reason}")
    for number, reason in result["skipped"]:
        out(f"row {number}: skipped, {reason}")
    if result["errors"]:
        out(f"Nothing was imported: {len(result['errors'])} row(s) need correcting.")
        return 1
    if args.dry_run:
        for entry in result["added"][:10]:
            out(f"  {entry['status']:<10} {entry['applied_on'] or 'no date':<10} {entry['company']} | {entry['title']}")
        out(f"PREVIEW: {len(result['added'])} would be imported, {len(result['skipped'])} skipped. Nothing was written.")
        return 0
    out(f"Imported {len(result['added'])} record(s) as past history (not as new submissions or approvals).")
    if result["backup"]:
        out(f"Previous tracker saved as {result['backup']}. Take this import back with: "
            + again(args, "import-history --undo"))


def command_follow_up(args):
    ws = Workspace.open(args.workspace)
    action = "stop" if args.stop else "resume" if args.resume else "done" if args.done else ""
    if action:
        if not args.id:
            raise WorkspaceError("Give the id of the application.")
        followups.mark(ws, args.id, action, on=args.date)
        out({"stop": f"{args.id}: no more reminders.", "resume": f"{args.id}: reminders are on again.",
             "done": f"{args.id}: your follow-up is recorded."}[action])
        return 0
    found = service.statistics(ws, args.follow_up_days)
    out(f"To look at again (nothing is sent; {args.follow_up_days}+ days):")
    for item in found["follow_up"]:
        again_text = f", followed up {item['followed_up']}x" if item["followed_up"] else ""
        out(f"  {item['days']:>4} days since {item['since']}{again_text}  {item['company']} | {item['title']}  [{item['id']}]")
    if not found["follow_up"]:
        out("  nothing is due")
    for item in found["stalled"]:
        out(f"  {item['days']:>4} days  {item['status']} with nothing new: {item['company']} | {item['title']}  "
            f"[{item['id']}]")
    for item in found["follow_up_held"]:
        out(f"  not listed: {item['company']} | {item['title']}: {item['why']}  [{item['id']}]")


def command_stats(args):
    found = service.statistics(Workspace.open(args.workspace), args.follow_up_days)
    if args.json:
        out(json.dumps(found, indent=2, ensure_ascii=False))
        return
    for line in analytics.report(found):
        out(line)


def command_app(args):
    sandbox.verify_locations()  # test mode: refuse to start when any place is outside the sandbox or is private data
    if not args.workspace and desktop.unusable_data_folder() is not None:
        raise WorkspaceError(f"Your data folder {desktop.unusable_data_folder()} cannot be used. Reconnect its drive, "
                             "or choose a folder with: rolekeel data --use <folder>")
    try:
        ws = Workspace.open(args.workspace)
    except WorkspaceError:
        if default_path(args.workspace).joinpath("workspace.json").exists():
            raise
        ws = Workspace.create(args.workspace)  # first start: the window then guides the setup
    storage.clean_stale_temporary(ws.root)  # leftovers of a write that was interrupted
    app = server.create(ws, port=args.port, report=lambda text: print(text, file=sys.stderr))
    lifecycle.watched_start(app, app.shutdown, args.exit_with_parent)  # test mode and --exit-with-parent only
    app.warmer.start()
    url = server.address(app)
    out("Rolekeel is running on this computer only. Close it with Ctrl+C.")
    if args.no_window:
        out(url)  # holds this session's secret, so it is printed only when you ask for no window
        sys.stdout.flush()  # a script that started this reads the address from a pipe or file
    else:
        window.open_window(url)
    if args.quit_when_closed:
        server.stop_when_unused(app)
    try:
        app.serve_forever()
    except KeyboardInterrupt:
        out("Closed.")
    finally:
        server.release(app)


def command_data(args):
    """Show or set where the data is kept (the installer uses --use)."""
    if args.restore:
        if not args.to:
            raise WorkspaceError("Give the new, empty folder to restore into with --to.")
        ws = datafolder.restore(args.restore, args.to, default_path(args.workspace) if datafolder.is_workspace(
            default_path(args.workspace)) else None)
        out(f"Restored. Rolekeel now keeps its data in: {ws.root}\nThe folder you used before was not changed.")
    elif args.use:
        ws = datafolder.start_at(args.use)
        out(f"Rolekeel keeps its data in: {ws.root}")
    else:
        out(str(default_path(args.workspace)))


def command_rollback(args):
    """Go back to the previous version (program and data). --check only reads; --apply needs the typed words ROLL BACK."""
    root = default_path(args.workspace)
    if args.apply == args.check:
        raise WorkspaceError("Say what to do: --check (read only) or --apply.")
    result = rollback_.check(root, args.install_dir)
    for line in rollback_.report(result):
        out(line)
    if args.check:
        return 0 if result["ok"] else 1
    if not result["ok"]:
        return 1
    typed = args.confirm
    if typed is None:
        if not sys.stdin or not sys.stdin.isatty():
            raise WorkspaceError(f'Not confirmed. Run again with --confirm "{rollback_.CONFIRM}" to go back; nothing was changed.')
        try:
            typed = input(f"Type {rollback_.CONFIRM} to go back (anything else cancels): ")
        except EOFError:
            typed = ""
    done = rollback_.apply(root, args.install_dir, typed, shortcut=args.start_menu_entry)
    out("")
    out("Done. The current version is still installed and your current data was not changed.")
    out(f"- A fresh checked copy of your current data: {done['safety']}")
    out(f"- Your data as it was before the upgrade, in a new folder: {done['data']}")
    out(f"- The previous program, in a new folder: {done['program']}")
    if done["launcher"]:
        out(f"- Start it with: {done['launcher']}")
    out(f"- What I did and how to undo it: {done['readme']}")
    return 0


def command_cv(args):
    ws = Workspace.open(args.workspace)
    write = cvgen.write_letter if args.letter else cvgen.write
    more = {} if args.letter else {"profession": args.profession}
    result = write(ws, args.id, replace=args.replace, template=args.template, paper=args.paper,
                   language=args.language, region=args.region, **more)
    out(f"Draft saved: {result['file']}  (built only from your facts; open it, check it, edit it)")
    for line in result.get("report", []):
        out(line)
    for line in result.get("to_complete", []):
        out(f"  [to complete] {line}")
    if result.get("missing"):
        out("The posting names these, your records do not (not added): " + ", ".join(result["missing"]))
    if result.get("excluded"):
        out("Left out as not claimable: " + ", ".join(result["excluded"]))
    for text in result["check"]["problems"]:
        out(f"  [problem] {text}")


def command_careers(args):
    for line in careers.report(careers.recommend(Workspace.open(args.workspace))):
        out(line)


def command_skills(args):
    for line in skills.report(skills.gaps(Workspace.open(args.workspace), lane=args.lane)):
        out(line)


def command_mail(args):
    ws = Workspace.open(args.workspace)
    if args.imap:
        if not args.user:
            raise WorkspaceError("Give --user with --imap.")
        password = getpass.getpass("Mailbox (app) password - used for this run only, never saved: ")
        messages = mail.read_imap(args.imap, args.user, password, days=args.days)
    elif args.path:
        messages = mail.read_saved(args.path)
    else:
        raise WorkspaceError("Give saved mail (.eml, a folder, .mbox) or --imap HOST --user ADDRESS.")
    found, counts = mail.suggestions(ws, messages)
    out(f"Read {counts['read']} message(s); {counts['with news']} carry news, "
        f"{counts['ambiguous']} could not be tied to one application.")
    for item in found:
        out(f"\n{item['company']} | {item['title']}: {item['now']} -> {item['suggested']}?  ({item['date']})")
        out(f"  message: {item['subject']}")
        date_flag = f" --date {item['date']}" if item["date"] else ""
        out(f"  if you agree: {again(args, 'status ' + item['id'] + ' ' + item['suggested'] + date_flag)}")
    out("\nNothing was changed, in your mailbox or in your tracker.")


def command_schedule(args):
    ws = Workspace.open(args.workspace, upgrade_old=False)  # the installer and uninstaller call this: no data is taken over
    if args.action == "refresh":  # after an update: an existing task is pointed at the program as it is now
        at = schedule.time_of(ws)
        if at:
            schedule.install(ws, at)
            out(f"The daily run at {at} was updated.")
    elif args.action == "install":
        schedule.install(ws, args.time)
        out(f"Scheduled every day at {args.time}. Reports appear in the workspace folder 'reports'.")
    elif args.action == "remove":
        schedule.remove(ws)
        out("The scheduled run was removed.")
    else:
        for line in schedule.describe(ws, args.time):
            out(line)


def command_facts(args):
    ws = Workspace.open(args.workspace)
    if args.start:
        count = facts.starter(ws)
        out(f"facts.toml created with {count} item(s) from your profile. Add your jobs, studies and projects.")
        return
    if args.import_cv:
        return import_cv(ws, args.import_cv)
    items = facts.load(ws)
    if not items:
        out("No facts.toml. It is optional; see docs/CONFIGURATION.md.")
        return
    if args.id:
        vacancy = ws.vacancy(args.id)
        items = facts.relevant(ws, f"{vacancy['title']}\n{vacancy['description']}")
        out(f"Facts you may claim that this posting mentions ({len(items)}):")
    for item in items:
        evidence = f"  [{item['evidence']}]" if item.get("evidence") else ""
        out(f"  {item['status']:<11} {item['kind']:<13} {item['name']}{evidence}")


def import_cv(ws, name):
    """Propose facts from a CV file and add those you accept, one at a time."""
    path = sandbox.check(name, "That CV")
    result = cvimport.from_file(ws, path.name, path.read_bytes())
    asking, added = sys.stdin.isatty(), 0
    for proposal in result["proposals"]:
        fact = proposal["fact"]
        period = " - ".join(x for x in (fact.get("start", ""), fact.get("end", "")) if x)
        out(f"\n{fact['kind']}: " + ", ".join(x for x in (fact["name"], fact.get("organisation", ""), period) if x))
        for line in fact.get("details", []):
            out(f"    - {line}")
        out("  read from: " + " / ".join(proposal["source"]))
        for doubt in proposal["doubts"]:
            out(f"  check: {doubt}")
        if proposal["known"]:
            out("  already in your facts")
        elif asking:
            try:
                reply = input("  Is this correct? Add it to your facts? [y/N] ")
            except EOFError:  # no one is there to answer
                asking = False
                continue
            if reply.strip().lower() in ("y", "yes", "j", "ja"):
                cvimport.add(ws, fact)
                added += 1
    if result["unplaced"]:
        out("\nNot used (add by hand if it matters): " + " | ".join(result["unplaced"]))
    out(f"\n{added} fact(s) added." if asking or added else
        "\nNothing was added: confirming needs you at a terminal, or use the window (CV).")


def command_list(args):
    ws = Workspace.open(args.workspace)
    warn_demo_profile(ws)
    status = {r.get("id"): r.get("status") for r in tracker.records(ws) or []}
    profile = ws.profile()
    records = tracker.records(ws)
    out(f"{'id':<28} {'screening':<9} {'history':<19} {'status':<10} vacancy")
    failed = 0
    state = discovery.load(ws)["vacancies"]
    for vacancy_id in ws.vacancy_ids():
        if (discovery.removed(state.get(vacancy_id, {})) and vacancy_id not in status
                and not (ws.documents / vacancy_id).exists()):
            continue  # the source asks that closed jobs are no longer listed
        try:
            vacancy = ws.vacancy(vacancy_id)
        except (WorkspaceError, ValueError) as error:
            failed += 1
            out(f"{vacancy_id:<28} UNREADABLE {error}")
            continue
        decision = screening.assess(vacancy, profile, requirements.stored(ws, vacancy_id, vacancy))["decision"]
        seen = duplicates.check(vacancy, records)["decision"]
        out(f"{vacancy_id:<28} {decision:<9} {seen:<19} {status.get(vacancy_id) or '-':<10} "
            f"{vacancy['company']} | {vacancy['title']}")
    return 1 if failed else 0


def warn_demo_profile(ws):
    name = str(ws.profile().get("name") or "").strip()
    if not ws.is_demo and name in FICTIONAL_NAMES:
        print("warning: profile.toml still describes the fictional demo person, so these results are not about you.",
              file=sys.stderr)
    elif name in ("", PLACEHOLDER_NAME):
        print("warning: profile.toml is not filled in yet, so most results will be REVIEW.", file=sys.stderr)


def command_screen(args):
    ws = Workspace.open(args.workspace)
    warn_demo_profile(ws)
    if args.id:
        show_screen(ws, args.id)
        return 0
    failed = 0
    for vacancy_id in ws.vacancy_ids():
        try:
            show_screen(ws, vacancy_id)
        except (WorkspaceError, ValueError) as error:
            failed += 1
            out(f"{vacancy_id}: UNREADABLE {error}")
    return 1 if failed else 0


def command_prompt(args):
    from .ai import assessment
    ws = Workspace.open(args.workspace)
    vacancy = ws.vacancy(args.id)
    if args.requirements:
        text, name = requirements.build_prompt(vacancy), f"{args.id}.requirements.md"
        then = f"rolekeel import {args.id} reply.json --requirements"
    else:
        text, name = assessment.build_prompt(vacancy, ws.profile()), f"{args.id}.md"
        then = f"rolekeel import {args.id} reply.json"
    path = ws.prompts / name
    storage.write_text(path, text)
    out(text)
    print(f"(saved to {ws.relative(path)}; paste it into any chat assistant, save the reply, then: {then})",
          file=sys.stderr)


def _store_assessment(ws, vacancy_id, reply, source):
    from .ai import assessment
    data = assessment.parse(reply, vacancy_id)
    storage.write_json(ws.assessments / f"{vacancy_id}.json", {"source": source, **data})
    out(f"AI assessment from {source} (advice only, it changes no decision):")
    out(f"  fit      : {data['fit']}")
    for name in assessment.LIST_FIELDS:
        out(f"  {name:<9}: {'; '.join(data[name]) or '-'}")
    out(f"  summary  : {data['summary']}")


def _store_requirements(ws, vacancy, reply, source):
    accepted, rejected = requirements.parse(reply, vacancy)
    requirements.save(ws, vacancy, accepted, source)
    out(f"Requirements from {source}: {len(accepted)} with a quote found in the posting, {len(rejected)} rejected.")
    for item in accepted:
        kind = "required" if item["mandatory"] else "preferred"
        out(f'  [{kind}] {item["type"]}: {item["summary"]} - "{item["quote"][:100]}"')
    for summary, why in rejected:
        out(f"  rejected: {summary} ({why})")
    out("These are shown with the vacancy as a checklist. They change no decision.")


def command_import(args):
    ws = Workspace.open(args.workspace)
    vacancy = ws.vacancy(args.id)
    reply = storage.read_user_text(sandbox.check(args.file, "That file"))
    if args.requirements:
        _store_requirements(ws, vacancy, reply, "manual import")
    else:
        _store_assessment(ws, args.id, reply, "manual import")


def command_ask(args):
    from .ai import assessment, providers
    ws = Workspace.open(args.workspace)
    vacancy = ws.vacancy(args.id)
    prompt = (requirements.build_prompt(vacancy) if args.requirements
              else assessment.build_prompt(vacancy, ws.profile()))
    shape = {"schema": requirements.SCHEMA} if args.requirements else {}
    reply = providers.complete(args.provider, args.model, prompt, base_url=args.base_url, allow_remote=args.allow_remote,
                               **shape)
    source = f"{args.provider}:{args.model}"
    if args.requirements:
        _store_requirements(ws, vacancy, reply, source)
    else:
        _store_assessment(ws, args.id, reply, source)


def command_review(args):
    ws = Workspace.open(args.workspace)
    package = approvals.review(ws, args.id)
    show_review(package)
    show_assessment(ws, args.id)
    if ws.is_demo:
        out("  note        : this is a DEMO workspace; never put real data in it.")
    if not package["blockers"]:
        out(f"To approve, the applicant runs this in their own terminal:\n  {again(args, 'approve ' + args.id)}")
    return 1 if package["blockers"] else 0


def command_approve(args):
    ws = Workspace.open(args.workspace)
    package = approvals.review(ws, args.id)
    show_review(package)
    if package["blockers"]:
        return 1
    if not (sys.stdin.isatty() and sys.stdout.isatty()):
        raise WorkspaceError("Approval needs an interactive terminal. Run this yourself, for example in PowerShell or "
                             "Windows Terminal. Do not let a script or agent run it for you.")
    answers = {}
    for number, (key, text) in enumerate(package["conditions"], start=1):
        out(f"\nQuestion {number} of {len(package['conditions'])}: {text}")
        out("What did you check or decide? (empty = stop without approving)")
        answers[key] = input("> ").strip()
        if len(answers[key]) < approvals.MINIMUM_ANSWER:
            raise WorkspaceError(f"An answer needs at least {approvals.MINIMUM_ANSWER} characters. Nothing was approved.")
    out(f"\nRead the documents. To approve this exact package, type:\n  {package['line']}")
    approvals.approve(ws, args.id, input("> "), answers=answers)
    out("Approved. Submit the application yourself, then run: " + again(args, "submitted " + args.id))


def command_submitted(args):
    approvals.record_submitted(Workspace.open(args.workspace), args.id, args.note, args.cv, on=args.date)
    out("Recorded as applied.")


def command_recover(args):
    ws = Workspace.open(args.workspace)
    broken = recovery.problems(ws)
    if not args.file:
        for item in broken:
            out(item["message"])
        out(f"To recover one: {again(args, 'recover <file name>')}" if broken else "No damaged records.")
        return 0
    out(recovery.recover(ws, args.file)["message"])


def command_status(args):
    ws = Workspace.open(args.workspace)
    if args.status == "applied":
        raise WorkspaceError("'applied' is recorded with: rolekeel submitted <id> (it needs your approval).")
    record = next((r for r in tracker.records(ws) or [] if r.get("id") == args.id), None)
    tracker.save(ws, record or ws.vacancy(args.id), args.status, args.note, on=args.date, reopened=args.reopened)
    out(f"{args.id}: {args.status}")


def show_finds(result):
    """What a name search found, said plainly. Not finding something is not evidence about the employer."""
    for entry in result["employers"]:
        out(entry["name"] + (f"   (tried: {', '.join(entry['slugs'])})" if entry["slugs"] else ""))
        for item in entry["found"]:
            lanes = "" if item["matching"] is None else f", {item['matching']} match your titles"
            state = f"{item['open']} open job(s){lanes}" if item["open"] else "found, no open jobs"
            also = " (already one of your sources)" if item.get("already") else ""
            name = f" as {item['company']}" if item["company"] else ""
            out(f"  FOUND {item['provider']} board '{item['board']}'{name}: {state}{also}")
            for title in item["titles"]:
                out(f"      - {title}")
        if not entry["found"]:
            if entry["unchecked"]:
                out("  not checked: the run stopped before this employer")
            else:
                reasons = sorted({f"{t['provider']}: {t['detail'] or t['result']}" for t in entry["tried"] if t["provider"]})
                out("  nothing found" + (" (" + "; ".join(reasons[:4]) + ")" if reasons else "")
                    + ". That says nothing about the employer: its jobs may be under another name or on another system.")
    for line in (*result["refused_text"], result["stopped_text"]):
        if line:
            out(line)
    out(f"{result['requests']} request(s) made of {result['budget']} allowed, at least {result['pause']:g} s apart.")
    out(f"Note: {result['notice']}")


def command_find_boards(args):
    ws = Workspace.open(args.workspace)
    names, skipped = list(args.names), []
    if args.from_history:
        more, skipped = boardfinder.history_employers(ws)
        names += more
    if not names:
        raise WorkspaceError("Give employer names, or --from-history to take them from your applications.")
    if skipped:
        out(f"Left out, they already have a source: {', '.join(skipped[:10])}" + (" ..." if len(skipped) > 10 else ""))
    result = service.find_boards(ws, names, args.budget)
    show_finds(result)
    found = boardfinder.addable(result)
    out("")
    if not found:
        out("Nothing to add.")
        return 0
    if args.add:
        done = boardfinder.append_sources(ws, found)
        out("Added to sources.toml:")
        out(done["text"].rstrip() or "(nothing new)")
        for kind, board, why in done["skipped"] + done["invalid"]:
            out(f"  not added: {kind} {board}: {why}")
    else:
        out("To add these, run the same command with --add, or copy the blocks into sources.toml:")
        out("\n".join(boardfinder.block(kind, board, note) for kind, board, note in found).rstrip())
    return 0


def command_add_boards(args):
    ws = Workspace.open(args.workspace)
    path = Path(args.file).expanduser()
    entries, bad = boardfinder.parse_list(storage.read_user_text(sandbox.check(path, "That list")))
    done = boardfinder.append_sources(ws, entries)
    if done["text"]:
        out("Added to sources.toml:")
        out(done["text"].rstrip())
    invalid = [(f"line {n}", text, why) for n, text, why in bad] + [
        ("", f"{k} {b}", why) for k, b, why in done["invalid"]]
    for where, text, why in invalid:
        out(f"  invalid {where}: {text}: {why}")
    for kind, board, why in done["skipped"]:
        out(f"  skipped: {kind} {board}: {why}")
    out(f"{len(done['added'])} added, {len(done['skipped'])} skipped, {len(invalid)} invalid.")
    return 0


def command_tracker(args):
    data = tracker.records(Workspace.open(args.workspace))
    if data is None:
        raise WorkspaceError("tracker.json is unreadable.")
    for record in data:
        origin = " (imported)" if record.get("origin") == "imported" else ""
        out(f"{record.get('id', '?'):<28} {record.get('status', '-'):<10} {record.get('company')} | "
            f"{record.get('title')}{origin}")
    out(f"{len(data)} records")


def parser():
    root = argparse.ArgumentParser(prog="rolekeel", description="Your AI. Your Career. Your Control.")
    root.add_argument("--version", action="version", version=__version__)
    root.add_argument("--workspace", "-w", dest="workspace", help="data folder (may also follow the command)")
    root.add_argument("--upgrade-data", action="store_true",
                      help="allow this command to take over data from an older version (a checked copy is saved first)")
    sub = root.add_subparsers(dest="command", required=True, metavar="command")

    def add(name, function, summary, *arguments):
        p = sub.add_parser(name, help=summary, description=summary)
        p.add_argument("--workspace", "-w", default=argparse.SUPPRESS,
                       help="data folder (default: $ROLEKEEL_HOME or ~/.rolekeel)")
        p.add_argument("--upgrade-data", action="store_true", default=argparse.SUPPRESS, help=argparse.SUPPRESS)
        for flags, options in arguments:
            p.add_argument(*flags, **options)
        p.set_defaults(function=function)

    vid = (("id",), {"help": "vacancy id"})
    note = (("--note",), {"default": ""})
    lane = (("--lane",), {"help": "only this lane"})
    top = (("--limit",), {"type": int, "default": 5, "help": "default 5"})
    reqs = (("--requirements",), {"action": "store_true", "help": "extract the posting's requirements, with quotes"})
    add("app", command_app, "open the desktop window (runs on this computer only)",
        (("--no-window",), {"action": "store_true", "help": "only print the address"}),
        (("--port",), {"type": int, "help": "default: a fixed local port, else any free one"}),
        (("--quit-when-closed",), {"action": "store_true", "help": "stop a few minutes after the window is closed"}),
        (("--exit-with-parent",), {"type": int, "metavar": "PID", "help": "stop within seconds after this process is "
                                   "gone (for tests and scripts that start the app)"}))
    add("data", command_data, "show or set the folder that holds your data",
        (("--use",), {"help": "use this folder: existing Rolekeel data, or a new empty folder"}),
        (("--restore",), {"help": "a backup .zip (for example the safety copy made when 0.1 data was taken over)"}),
        (("--to",), {"help": "with --restore: the new, empty folder to unpack it into"}))
    add("rollback", command_rollback, "go back to the previous version, program and data (--check only reads)",
        (("--check",), {"action": "store_true", "help": "read only: is going back possible, and what would be missing"}),
        (("--apply",), {"action": "store_true", "help": "go back: makes new folders, changes and deletes nothing"}),
        (("--confirm",), {"help": "the words ROLL BACK (otherwise they are asked for at a terminal)"}),
        (("--install-dir",), {"help": "the folder Rolekeel is installed in (default: where this program runs)"}),
        (("--start-menu-entry",), {"action": "store_true", "help": "also make a Start menu entry for the previous version"}))
    add("cv", command_cv, "draft a tailored CV or cover letter from your fact registry", vid,
        (("--replace",), {"action": "store_true"}), (("--letter",), {"action": "store_true"}),
        (("--template",), {"choices": cvgen.TEMPLATES}), (("--paper",), {"choices": cvgen.PAPERS}),
        (("--language",), {"choices": tuple(cvgen.HEADINGS), "help": "language of the draft; from the posting if left out"}),
        (("--region",), {"help": "country or region whose conventions to follow (US, GB, DE, ...); from the vacancy if left out"}),
        (("--profession",), {"choices": [k for k in cvgen.conventions.PROFESSIONS if k],
                             "help": "section set for a profession (health, trades, education, ...)"}))
    add("guide", command_guide, "where to look for work in your country and profession, with public pages to open yourself",
        (("--country",), {"help": "two-letter code or name; default: from your profile"}),
        (("--profession",), {"help": "for example nurse, electrician, teacher; default: from your job titles"}))
    add("links", command_links, "list the maintained discovery links (public pages you open yourself)",
        (("--country",), {}), (("--profession",), {}))
    add("posting", command_posting, "read a vacancy from pasted text, a saved page or a page address",
        (("file",), {"nargs": "?", "help": "a text or saved page file, or - for standard input"}),
        (("--url",), {"help": "https address of the page; read once, only if robots.txt allows"}),
        (("--add",), {"action": "store_true"}), (("--yes",), {"action": "store_true", "help": "add although it looks stored"}),
        (("--company",), {}), (("--title",), {}))
    add("add-pasted", command_add_pasted, "add several postings you copied from a job site (LinkedIn, Indeed ...) and pasted into a file",
        (("file",), {"help": "a text file, or - for standard input; postings divided by a line of ---"}),
        (("--address",), {"help": "web address of the page, when the file holds one posting"}),
        (("--dry-run",), {"action": "store_true", "help": "show what was found; change nothing"}))
    add("careers", command_careers, "which directions fit your facts, and what would open more postings")
    add("skills", command_skills, "which skills postings ask for that you do not list", lane)
    add("mail", command_mail, "suggest outcomes from e-mail (read-only, changes nothing)",
        (("path",), {"nargs": "?", "help": ".eml, a folder of them, or .mbox"}), (("--imap",), {"help": "mail server"}),
        (("--user",), {}), (("--days",), {"type": int, "default": 30}))
    add("schedule", command_schedule, "run 'daily' automatically (nothing is scheduled unless you install it)",
        (("action",), {"nargs": "?", "choices": ["show", "install", "remove", "refresh"], "default": "show"}),
        (("--time",), {"default": "08:17"}))
    add("demo", command_demo, "run the full workflow on fictional data (no accounts, no AI, no network)")
    add("init", command_init, "create your private workspace outside the repository")
    add("daily", command_daily, "read due sources, check the best vacancies are open, show the shortlist",
        (("--offline",), {"action": "store_true", "help": "no network; use what is stored"}), lane, top,
        (("--save",), {"action": "store_true", "help": "write the result to the workspace's reports folder"}))
    add("shortlist", command_shortlist, "the vacancies worth your time first, with reasons", lane, top)
    add("fetch", command_fetch, "import new vacancies from your sources, one board, or a file",
        (("kind",), {"nargs": "?", "choices": sorted(boards.KINDS)}), (("board",), {"nargs": "?"}),
        (("--match",), {"help": "title contains"}), (("--limit",), {"type": int, "help": "new per source; default: the [budget] in sources.toml, 100 per search"}),
        (("--all",), {"action": "store_true", "help": "also read resting sources (and ones read lately)"}),
        (("--force",), {"action": "store_true", "help": "read sources again even if they were read well within the last [budget] min_hours (default 6)"}),
        (("--accept-terms",), {"action": "store_true", "help": "you have read the terms of a source that asks for it"}))
    add("sources", command_sources, "show what each source last delivered")
    add("source-health", command_source_health, "how each source is doing over time (active, quiet, unreachable ...); advice only",
        (("--json",), {"action": "store_true"}),
        (("--measure",), {"action": "store_true", "help": "first count how many of each source's jobs are on your shortlist (takes a while)"}))
    add("find-boards", command_find_boards,
        "look for an employer's own public job list by name (Greenhouse, Lever, Ashby, Personio); only when you run it",
        (("names",), {"nargs": "*", "metavar": "NAME", "help": "employer names"}),
        (("--from-history",), {"action": "store_true", "help": "also use the employers of your applications that have no source yet"}),
        (("--budget",), {"type": int, "default": None, "help": f"most requests in this run (default {boardfinder.DEFAULT_BUDGET}, at most {boardfinder.MOST_BUDGET})"}),
        (("--add",), {"action": "store_true", "help": "append what was found to sources.toml (otherwise only shown)"}))
    add("add-boards", command_add_boards, "add job lists from a plain list (kind and board per line, CSV or simple YAML)",
        (("file",), {"help": "for example lines like: greenhouse acme-corp"}))
    add("verify", command_verify, "check whether vacancies are still open",
        (("ids",), {"nargs": "*", "help": "vacancy ids (default: the top of the shortlist)"}),
        (("--seen",), {"choices": [discovery.OPEN, discovery.CLOSED], "help": "record what you saw yourself"}), top)
    add("dismiss", command_dismiss, "stop shortlisting a vacancy", vid, (("--reason",), {"default": ""}))
    add("add", command_add, "add a vacancy from a JSON file", vid, (("file",), {}))
    add("list", command_list, "list vacancies with their eligibility")
    add("screen", command_screen, "check eligibility and history", (("id",), {"nargs": "?"}))
    add("prompt", command_prompt, "print a prompt for any chat assistant", vid, reqs)
    add("import", command_import, "import an assistant's JSON reply", vid, (("file",), {}), reqs)
    add("ask", command_ask, "ask a local or API model (optional)", vid,
        (("--provider",), {"choices": ["ollama", "openai"], "default": "ollama"}), (("--model",), {"required": True}),
        (("--base-url",), {}), (("--allow-remote",), {"action": "store_true"}), reqs)
    add("facts", command_facts, "show your fact registry, or what of it a vacancy mentions", (("id",), {"nargs": "?"}),
        (("--start",), {"action": "store_true", "help": "create facts.toml from your profile"}),
        (("--import",), {"dest": "import_cv", "metavar": "CV", "help": "propose facts from a .docx, .pdf or .txt CV"}))
    add("review", command_review, "show the application package and its checks", vid)
    add("approve", command_approve, "approve a reviewed package (a person, at a terminal)", vid)
    add("submitted", command_submitted, "record that YOU submitted an approved application", vid, note,
        (("--cv",), {"default": "", "help": "name of the CV variant, for stats"}),
        (("--date",), {"default": "", "help": "the day you sent it, if earlier than today (YYYY-MM-DD)"}))
    add("recover", command_recover, "list damaged records, or recover one from its last good copy",
        (("file",), {"nargs": "?", "default": ""}))
    add("status", command_status, "record a later outcome", vid,
        (("status",), {"choices": [s for s in tracker.STATUSES if s != "applied"]}), note,
        (("--date",), {"default": "", "help": "YYYY-MM-DD when it happened (default today)"}),
        (("--reopened",), {"action": "store_true", "help": "a recorded rejection or withdrawal no longer holds"}))
    add("tracker", command_tracker, "show the application tracker")
    add("import-history", command_import_history, "import past applications from CSV or JSON",
        (("file",), {"nargs": "?"}), (("--dry-run",), {"action": "store_true", "help": "preview only"}),
        (("--undo",), {"action": "store_true", "help": "take back the latest import"}),
        (("--assume-applied",), {"action": "store_true", "help": "record rows with a date and no status as applied"}))
    add("follow-up", command_follow_up, "which applications to look at again (nothing is sent)", (("id",), {"nargs": "?"}),
        (("--stop",), {"action": "store_true", "help": "never remind about this one"}),
        (("--resume",), {"action": "store_true", "help": "remind again"}),
        (("--done",), {"action": "store_true", "help": "you followed up yourself"}),
        (("--date",), {"default": "", "help": "YYYY-MM-DD for --done (default today)"}),
        (("--follow-up-days",), {"type": int, "default": 14}))
    add("stats", command_stats, "what your own history shows", (("--json",), {"action": "store_true"}),
        (("--follow-up-days",), {"type": int, "default": 14}))
    return root


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    args = parser().parse_args(argv)
    try:
        if getattr(args, "upgrade_data", False) and args.function not in (command_data, command_rollback, command_schedule):
            path = default_path(args.workspace)
            if upgrade.needs_upgrade(path):  # explicit: the copy is made and checked first, as the window does after its question
                upgrade.take_over(path)
        return args.function(args) or 0
    except (WorkspaceError, PermissionError) as error:
        print(_CONTROL.sub("", f"error: {error}"), file=sys.stderr)
        return 2
    except FileNotFoundError as error:
        print(f"error: file not found: {error.filename}", file=sys.stderr)
        return 2
    except ValueError as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    except MemoryError:
        lifecycle.trim_caches()
        print(f"error: {lifecycle.NOT_ENOUGH_MEMORY}", file=sys.stderr)
        return 2
    except (KeyboardInterrupt, EOFError):
        print("\ncancelled; nothing was approved", file=sys.stderr)
        return 130
