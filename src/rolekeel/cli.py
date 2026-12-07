"""Command line interface. The same commands serve people and coding agents."""
import argparse
import os
import sys
import tempfile
from pathlib import Path

from . import __version__, approvals, boards, demo, duplicates, screening, storage, tracker
from .ai import assessment, providers
from .workspace import FICTIONAL_NAMES, PLACEHOLDER_NAME, Workspace, WorkspaceError


def out(text=""):
    print(text)


def show_screen(ws, vacancy_id):
    vacancy = ws.vacancy(vacancy_id)
    result = screening.assess(vacancy, ws.profile())
    duplicate = duplicates.check(vacancy, tracker.records(ws))
    out(f"{vacancy_id}: {vacancy['company']} | {vacancy['title']}")
    out(f"  eligibility : {result['decision']}")
    for severity, text in result["reasons"]:
        out(f"    - [{severity}] {text}")
    out(f"  history     : {duplicate['decision']}")
    for record_id, strength, basis in duplicate["evidence"]:
        out(f"    - {record_id}: {strength}, {basis}")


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
    else:
        out(f"  digest      : {package['digest'][:12]}")


def command_init(args):
    ws = Workspace.create(args.workspace)
    out("Workspace created. Next: fill in profile.toml with your own facts (docs/CONFIGURATION.md).")
    out(f"Folder: {ws.root}")


def command_demo(args):
    if args.workspace:
        demo.run(Workspace.create(args.workspace, demo=True), out)
    else:
        with tempfile.TemporaryDirectory(prefix="rolekeel-demo-") as folder:
            demo.run(Workspace.create(Path(folder) / "workspace", demo=True), out)


def command_add(args):
    ws = Workspace.open(args.workspace)
    ws.add_vacancy(args.id, storage.read_json(Path(args.file).expanduser()))
    out(f"Added vacancies/{args.id}.json. Put your CV for it in documents/{args.id}/")


def command_fetch(args):
    ws = Workspace.open(args.workspace)
    if bool(args.kind) != bool(args.board):
        raise WorkspaceError("Give both a source kind and a board, or neither to read sources.toml.")
    sources = ([{"kind": args.kind, "board": args.board}] if args.kind else boards.configured(ws.root / "sources.toml"))
    failed = 0
    for source in sources:
        try:
            jobs = boards.fetch(source["kind"], source["board"])
        except WorkspaceError as error:
            if args.kind:
                raise
            failed += 1
            out(f"{source['kind']} {source['board']}: {error}")
            continue
        match = (args.match or source.get("match") or "").lower()
        jobs = [j for j in jobs if match in str(j["title"]).lower()]
        added = 0
        for job in jobs[: args.limit or source.get("limit") or 10]:
            try:
                ws.add_vacancy(boards.slug(job), job)
                added += 1
            except WorkspaceError as error:
                out(f"skipped: {error}")
        out(f"{source['kind']} {Path(source['board']).name}: {len(jobs)} matching, {added} added.")
    out("Sources rarely say who may apply: complete country, remote_countries or sponsorship from each posting.")
    return 1 if failed else 0


def command_list(args):
    ws = Workspace.open(args.workspace)
    warn_demo_profile(ws)
    status = {r.get("id"): r.get("status") for r in tracker.records(ws) or []}
    profile = ws.profile()
    history = tracker.records(ws)
    out(f"{'id':<28} {'screening':<9} {'history':<19} {'status':<10} vacancy")
    failed = 0
    for vacancy_id in ws.vacancy_ids():
        try:
            vacancy = ws.vacancy(vacancy_id)
        except (WorkspaceError, ValueError) as error:
            failed += 1
            out(f"{vacancy_id:<28} UNREADABLE {error}")
            continue
        decision = screening.assess(vacancy, profile)["decision"]
        seen = duplicates.check(vacancy, history)["decision"]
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
    ws = Workspace.open(args.workspace)
    text = assessment.build_prompt(ws.vacancy(args.id), ws.profile())
    path = ws.prompts / f"{args.id}.md"
    storage.write_text(path, text)
    out(text)
    print(f"(saved to {ws.relative(path)}; paste it into any chat assistant, save the reply, "
          f"then: rolekeel import {args.id} reply.json)", file=sys.stderr)


def _store_assessment(ws, vacancy_id, reply, source):
    data = assessment.parse(reply, vacancy_id)
    storage.write_json(ws.assessments / f"{vacancy_id}.json", {"source": source, **data})
    out(f"AI assessment from {source} (advice only, it changes no decision):")
    out(f"  fit      : {data['fit']}")
    for name in assessment.LIST_FIELDS:
        out(f"  {name:<9}: {'; '.join(data[name]) or '-'}")
    out(f"  summary  : {data['summary']}")


def command_import(args):
    ws = Workspace.open(args.workspace)
    ws.vacancy(args.id)
    _store_assessment(ws, args.id, storage.read_user_text(Path(args.file).expanduser()), "manual import")


def command_ask(args):
    ws = Workspace.open(args.workspace)
    prompt = assessment.build_prompt(ws.vacancy(args.id), ws.profile())
    reply = providers.complete(args.provider, args.model, prompt, base_url=args.base_url, allow_remote=args.allow_remote)
    _store_assessment(ws, args.id, reply, f"{args.provider}:{args.model}")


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
    out(f"\nRead the documents. To approve this exact package, type:\n  {package['line']}")
    approvals.approve(ws, args.id, input("> "))
    out("Approved. Submit the application yourself, then run: " + again(args, "submitted " + args.id))


def command_submitted(args):
    approvals.record_submitted(Workspace.open(args.workspace), args.id, args.note)
    out("Recorded as applied.")


def command_status(args):
    ws = Workspace.open(args.workspace)
    if args.status == "applied":
        raise WorkspaceError("'applied' is recorded with: rolekeel submitted <id> (it needs your approval).")
    tracker.save(ws, ws.vacancy(args.id), args.status, args.note)
    out(f"{args.id}: {args.status}")


def command_tracker(args):
    data = tracker.records(Workspace.open(args.workspace))
    if data is None:
        raise WorkspaceError("tracker.json is unreadable.")
    for record in data:
        out(f"{record.get('id', '?'):<28} {record.get('status', '-'):<10} {record.get('company')} | {record.get('title')}")
    out(f"{len(data)} records")


def parser():
    root = argparse.ArgumentParser(prog="rolekeel", description="Your AI. Your Career. Your Control.")
    root.add_argument("--version", action="version", version=__version__)
    root.add_argument("--workspace", "-w", dest="workspace", help="data folder (may also follow the command)")
    sub = root.add_subparsers(dest="command", required=True, metavar="command")

    def add(name, function, summary, *arguments):
        p = sub.add_parser(name, help=summary, description=summary)
        p.add_argument("--workspace", "-w", default=argparse.SUPPRESS,
                       help="data folder (default: $ROLEKEEL_HOME or ~/.rolekeel)")
        for flags, options in arguments:
            p.add_argument(*flags, **options)
        p.set_defaults(function=function)

    vid = (("id",), {"help": "vacancy id"})
    note = (("--note",), {"default": ""})
    add("demo", command_demo, "run the full workflow on fictional data (no accounts, no AI, no network)")
    add("init", command_init, "create your private workspace outside the repository")
    add("add", command_add, "add a vacancy from a JSON file", vid, (("file",), {}))
    add("fetch", command_fetch, "import vacancies from your sources, a Greenhouse or Lever board, or a file",
        (("kind",), {"nargs": "?", "choices": sorted(boards.KINDS)}), (("board",), {"nargs": "?"}),
        (("--match",), {"help": "title contains"}), (("--limit",), {"type": int, "help": "default 10 per source"}))
    add("list", command_list, "list vacancies with their eligibility")
    add("screen", command_screen, "check eligibility and history", (("id",), {"nargs": "?"}))
    add("prompt", command_prompt, "print a prompt for any chat assistant", vid)
    add("import", command_import, "import an assistant's JSON reply", vid, (("file",), {}))
    add("ask", command_ask, "ask a local or API model (optional)", vid,
        (("--provider",), {"choices": ["ollama", "openai"], "default": "ollama"}), (("--model",), {"required": True}),
        (("--base-url",), {}), (("--allow-remote",), {"action": "store_true"}))
    add("review", command_review, "show the application package and its checks", vid)
    add("approve", command_approve, "approve a reviewed package (a person, at a terminal)", vid)
    add("submitted", command_submitted, "record that YOU submitted an approved application", vid, note)
    add("status", command_status, "record a later outcome", vid,
        (("status",), {"choices": [s for s in tracker.STATUSES if s != "applied"]}), note)
    add("tracker", command_tracker, "show the application tracker")
    return root


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    args = parser().parse_args(argv)
    try:
        return args.function(args) or 0
    except (WorkspaceError, PermissionError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    except FileNotFoundError as error:
        print(f"error: file not found: {error.filename}", file=sys.stderr)
        return 2
    except ValueError as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    except (KeyboardInterrupt, EOFError):
        print("\ncancelled; nothing was approved", file=sys.stderr)
        return 130
