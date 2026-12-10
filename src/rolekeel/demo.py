"""A guided run of the real functions on fictional data. No network, no AI model, no account."""
from . import approvals, duplicates, screening, tracker
from .workspace import WorkspaceError

CHOSEN = "data-analyst-lumen"


def run(ws, out):
    profile = ws.profile()
    out("Rolekeel demo | all people, companies and vacancies are fictional")
    spoken = ", ".join(f"{name.title()} {level.upper()}" for name, level in profile["languages"].items())
    out(f"Candidate: {profile['name']} | lives in {profile['location']['country']} | {spoken}")

    out("\n[1] Screen every vacancy (fixed rules, no AI)")
    records = tracker.records(ws)
    for vacancy_id in ws.vacancy_ids():
        vacancy = ws.vacancy(vacancy_id)
        result = screening.assess(vacancy, profile)
        history = duplicates.check(vacancy, records)["decision"]
        out(f"  {result['decision']:<9} {history:<19} {vacancy['company']} | {vacancy['title']}")
        first = next((t for s, t in result["reasons"] if s in ("block", "review")), None)
        if first:
            out(f"            why: {first[:96]}")

    out("\n[2] Review one application package")
    package = approvals.review(ws, CHOSEN)
    out(f"  documents: {', '.join(package['files'])}")
    out(f"  blockers : {len(package['blockers'])}   digest: {package['digest'][:12]}")

    out("\n[3] Try to record it without approval")
    try:
        approvals.record_submitted(ws, CHOSEN)
    except WorkspaceError as error:
        out(f"  {error}")

    out("\n[4] A model tries to approve itself")
    reply = ('{"vacancy_id": "data-analyst-lumen", "fit": "strong", "matches": [], "gaps": [], "questions": [], '
             '"summary": "Looks good.", "approved": true}')
    try:
        from .ai import assessment
        assessment.parse(reply, CHOSEN)
    except WorkspaceError as error:
        out(f"  reply rejected: {error}")

    out("\n[5] Approve (SIMULATED here; in real use you type this line yourself)")
    out(f"  {package['line']}")
    approvals.approve(ws, CHOSEN, package["line"], simulated=True)

    out("\n[6] A document changes after approval")
    cv = ws.documents / CHOSEN / "cv.md"
    cv.write_bytes(cv.read_bytes() + b"\n- Late edit\n")
    try:
        approvals.record_submitted(ws, CHOSEN)
    except WorkspaceError as error:
        out(f"  {error}")

    out("\n[7] Review and approve the changed package (SIMULATED), submit, record once")
    renewed = approvals.review(ws, CHOSEN)
    out(f"  {renewed['line']}")
    approvals.approve(ws, CHOSEN, renewed["line"], simulated=True)
    approvals.record_submitted(ws, CHOSEN, "demo")
    out("  recorded as applied")
    out(f"  duplicate check now says: {duplicates.check(ws.vacancy(CHOSEN), tracker.records(ws))['decision']}")
    out("\nNothing was sent anywhere. Rolekeel has no code that submits applications or sends messages.")
