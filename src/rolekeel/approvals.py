"""Human approval, bound to the exact package that was reviewed.

A package is the vacancy, your profile and every document for it. Its SHA-256 digest is part of the approval line,
so an approval counts only while every file is exactly as approved: changed content needs a new approval.
One approval records one submission, once.

Rolekeel contains no code that submits an application or sends a message. You submit yourself, then record it.

Limit: this is a guard rail against mistakes and over-eager assistants, not a security boundary. A program with
write access to your workspace could edit the ledger.
"""
import hashlib
from datetime import datetime, timezone

from . import documents, duplicates, screening, storage, tracker
from .workspace import FICTIONAL_NAMES, PLACEHOLDER_NAME, WorkspaceError


def digest(ws, vacancy_id):
    sha = hashlib.sha256()
    files = [ws.vacancies / f"{ws.check_id(vacancy_id)}.json", ws.profile_path, *documents.folder_files(ws, vacancy_id)]
    for path in files:
        content = path.read_bytes()
        sha.update(f"{ws.relative(path)}\0{len(content)}\0".encode())
        sha.update(content)
    return sha.hexdigest()


def approval_line(vacancy_id, package_digest):
    return f"APPROVE {vacancy_id} {package_digest[:12]}"


def review(ws, vacancy_id):
    """Everything a person needs to see before approving. `blockers` non-empty means approval is refused."""
    vacancy, profile = ws.vacancy(vacancy_id), ws.profile()
    eligibility = screening.assess(vacancy, profile)
    duplicate = duplicates.check(vacancy, tracker.records(ws))
    docs = documents.check(ws, vacancy_id, profile)
    blockers = list(docs["problems"])
    if not ws.is_demo and profile.get("name") in FICTIONAL_NAMES:
        blockers.append("profile.toml still describes the fictional demo person. Replace it with your own facts.")
    if str(profile.get("name") or "").strip() in ("", PLACEHOLDER_NAME):
        blockers.append("profile.toml has not been filled in yet.")
    if eligibility["decision"] == screening.BLOCKED:
        blockers += [text for severity, text in eligibility["reasons"] if severity == "block"]
    if duplicate["decision"] in duplicates.BLOCKING:
        blockers.append(f"Duplicate check: {duplicate['decision']}.")
    if tracker.records(ws) is None:
        blockers.append("tracker.json is unreadable, so duplicates cannot be ruled out.")
    package_digest = digest(ws, vacancy_id)
    return {"vacancy": vacancy, "eligibility": eligibility, "duplicate": duplicate, "documents": docs,
            "files": [ws.relative(p) for p in documents.folder_files(ws, vacancy_id)], "blockers": blockers,
            "digest": package_digest, "line": approval_line(vacancy_id, package_digest)}


def approve(ws, vacancy_id, typed_line, *, simulated=False):
    """Record an approval. `simulated` exists only for the fictional demo workspace."""
    if simulated and not ws.is_demo:
        raise WorkspaceError("Simulated approval is only possible in a demo workspace.")
    package = review(ws, vacancy_id)
    if package["blockers"]:
        raise WorkspaceError("Not approvable: " + " ".join(package["blockers"]))
    if typed_line.strip() != package["line"]:
        raise WorkspaceError("The approval line does not match this package. Nothing was approved.")
    record = {"kind": "approval", "vacancy": vacancy_id, "digest": package["digest"], "simulated": simulated,
              "at": datetime.now(timezone.utc).isoformat(timespec="seconds")}
    with storage.locked(ws.approvals_path):
        storage.append_jsonl(ws.approvals_path, record)
    return record


def record_submitted(ws, vacancy_id, note=""):
    """After YOU submitted the application: consume the approval and update the tracker."""
    vacancy = ws.vacancy(vacancy_id)
    current = digest(ws, vacancy_id)
    with storage.locked(ws.approvals_path):
        ledger = storage.read_jsonl(ws.approvals_path)
        mine = [r for r in ledger if r.get("vacancy") == vacancy_id]
        if any(r.get("kind") == "submitted" for r in mine):
            raise WorkspaceError("A submission is already recorded for this vacancy.")
        valid = [r for r in mine if r.get("kind") == "approval" and r.get("digest") == current
                 and (ws.is_demo or not r.get("simulated"))]
        if not valid:
            reason = "the package changed after approval" if mine else "there is no approval"
            raise WorkspaceError(f"Refused: {reason}. Review and approve again.")
        tracker.save(ws, vacancy, "applied", note)
        storage.append_jsonl(ws.approvals_path, {"kind": "submitted", "vacancy": vacancy_id, "digest": current,
                             "at": datetime.now(timezone.utc).isoformat(timespec="seconds")})
