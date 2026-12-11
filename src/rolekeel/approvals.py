"""Human approval, bound to the exact package that was reviewed.

A package is the vacancy, your profile and facts, every document for it, and the open questions of the review. Its
SHA-256 digest is part of the approval line, so an approval counts only while all of that is exactly as approved.
One approval records one submission, once.

Open questions (a REVIEW condition, doubt about an earlier application, a document that could not be read) have to be
answered one by one, in your words, before the approval line is accepted. Blockers cannot be answered away.

Rolekeel contains no code that submits an application or sends a message. You submit yourself, then record it.

Limit: this is a guard rail against mistakes and over-eager assistants, not a security boundary. A program with
write access to your workspace could edit the ledger.
"""
import hashlib
import itertools
from datetime import datetime, timezone

from . import discovery, documents, duplicates, requirements, screening, storage, tracker
from .workspace import FICTIONAL_NAMES, PLACEHOLDER_NAME, WorkspaceError

_MOST_TRIED = 10  # documents: up to about a thousand combinations
MINIMUM_ANSWER = 8  # characters: "ok" or "yes" is not an account of what was checked


UNDERSTOOD = "I understand this may exclude me."
# a "No" to one of these is allowed, once you have said that you understand what it means
LEGAL_BARS = ("authorisation", "residence")


def acknowledged_bars(eligibility):
    """-> [(the blocking line, the open point that replaces it)] for your own "No" to a legal requirement (right to work,
    residence). They stop nothing once you say that you understand them; until then the package is not approvable."""
    found = []
    for item in eligibility.get("requirements", []):
        if item.get("answered") == "no" and item.get("type") in LEGAL_BARS and item.get("quote"):
            point = f'You answered No to a legal requirement (right to work or residence): "{item["quote"][:150]}"'
            found += [(text, point) for severity, text in eligibility["reasons"]
                      if severity == "block" and text.endswith(f'"{item["quote"][:150]}"')]
    return found


def condition_key(text):
    return hashlib.sha256(text.encode()).hexdigest()[:8]


def digest(ws, vacancy_id, conditions=(), docs=None):
    """`docs`: only these of the vacancy's documents, to ask what an earlier package held."""
    sha = hashlib.sha256()
    files = [ws.vacancies / f"{ws.check_id(vacancy_id)}.json", ws.profile_path,
             *(documents.folder_files(ws, vacancy_id) if docs is None else docs)]
    if ws.facts_path.exists():
        files.insert(2, ws.facts_path)
    for path in files:
        content = path.read_bytes()
        sha.update(f"{ws.relative(path)}\0{len(content)}\0".encode())
        sha.update(content)
    for text in sorted(conditions):
        sha.update(f"condition\0{text}\0".encode())
    return sha.hexdigest()


def document_digests(ws, vacancy_id):
    """{path in the data folder: sha256} of the vacancy's documents as they are now."""
    return {ws.relative(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in documents.folder_files(ws, vacancy_id)}


def _approved_then(ws, vacancy_id, approval, wanted):
    """For an approval that recorded only the package: the documents stored now that, taken together, still give its
    digest -> their paths, or None. Nothing matches once the vacancy, profile, facts or one of those documents changed."""
    files = documents.folder_files(ws, vacancy_id)
    questions = [str(a.get("question")) for a in approval.get("answers", [])]
    sizes = range(len(files), 0, -1) if len(files) <= _MOST_TRIED else (len(files),)
    for size in sizes:
        for some in itertools.combinations(files, size):
            if digest(ws, vacancy_id, questions, some) == wanted:
                return [ws.relative(p) for p in some]
    return None


def sent(ws, vacancy_id):
    """What you sent, against the documents stored now -> None while no submission is recorded, else
    {"known": bool, "marks": {path: "approved" | "changed" | "added"}, "missing": [path]}. Not known (and no marks) for
    an approval that recorded only the whole package, once that no longer matches."""
    mine = [r for r in ledger(ws) if r.get("vacancy") == vacancy_id]
    done = next((r for r in mine if r.get("kind") == "submitted"), None)
    if done is None:
        return None
    approval = next((r for r in reversed(mine) if r.get("kind") == "approval" and r.get("digest") == done.get("digest")), {})
    now = document_digests(ws, vacancy_id)
    approved = done.get("files") or approval.get("files")
    if not isinstance(approved, dict):
        approved = _approved_then(ws, vacancy_id, approval, done.get("digest"))
        if approved is None:
            return {"known": False, "marks": {}, "missing": []}
        approved = {path: now[path] for path in approved}
    return {"known": True,
            "marks": {path: "added" if path not in approved else "approved" if approved[path] == sha else "changed"
                      for path, sha in now.items()},
            "missing": sorted(set(approved) - set(now))}


def approval_line(vacancy_id, package_digest):
    return f"APPROVE {vacancy_id} {package_digest[:12]}"


def ledger(ws):
    """The approval ledger. While it cannot be trusted this raises, so nothing counts as approved."""
    records = storage.read_jsonl(ws.approvals_path)
    wrong = storage.damaged(ws.approvals_path)
    if wrong:
        raise WorkspaceError(f"approvals.jsonl {wrong}, so nothing counts as approved. Open Rolekeel and choose Recover.")
    return records


def review(ws, vacancy_id):
    """Everything a person needs to see before approving. `blockers` non-empty means approval is refused;
    `conditions` must each be answered."""
    vacancy, profile = ws.vacancy(vacancy_id), ws.profile()
    eligibility = screening.assess(vacancy, profile, requirements.stored(ws, vacancy_id, vacancy))
    duplicate = duplicates.check(vacancy, tracker.records(ws))
    docs = documents.check(ws, vacancy_id, profile)
    blockers = list(docs["problems"])
    if not ws.is_demo and profile.get("name") in FICTIONAL_NAMES:
        blockers.append("profile.toml still describes the fictional demo person. Replace it with your own facts.")
    if str(profile.get("name") or "").strip() in ("", PLACEHOLDER_NAME):
        blockers.append("profile.toml has not been filled in yet.")
    bars = acknowledged_bars(eligibility)
    if eligibility["decision"] == screening.BLOCKED:
        blockers += [text for severity, text in eligibility["reasons"] if severity == "block" and text not in dict(bars)]
    if duplicate["decision"] in duplicates.BLOCKING:
        blockers.append(f"Duplicate check: {duplicate['decision']}.")
    if tracker.records(ws) is None:
        blockers.append("tracker.json is unreadable, so duplicates cannot be ruled out.")
    try:
        ledger(ws)
    except (WorkspaceError, OSError, ValueError) as error:
        blockers.append(str(error))
    if storage.damaged(ws.root / "discovery.json"):
        blockers.append("discovery.json is damaged, so it cannot be known whether this vacancy is recorded as closed. "
                        "Recover it first.")
    conditions = [text for severity, text in eligibility["reasons"] if severity == "review"] + [point for _, point in bars]
    if duplicate["decision"] == duplicates.NEEDS_REVIEW:
        seen = ", ".join(f"{e[0]} ({e[2]})" for e in duplicate["evidence"]) or duplicate.get("note", "")
        conditions.append(f"You may have applied to this before: {seen}.")
    conditions += docs["unchecked"]
    if discovery.load(ws)["vacancies"].get(vacancy_id, {}).get("status") == discovery.CLOSED:
        conditions.append("This vacancy is recorded as closed.")
    package_digest = digest(ws, vacancy_id, conditions)
    return {"vacancy": vacancy, "eligibility": eligibility, "duplicate": duplicate, "documents": docs,
            "files": [ws.relative(p) for p in documents.folder_files(ws, vacancy_id)], "blockers": blockers,
            "conditions": [(condition_key(text), text) for text in conditions],
            "legal_bars": [condition_key(point) for _, point in bars],
            "digest": package_digest, "line": approval_line(vacancy_id, package_digest)}


def approve(ws, vacancy_id, typed_line, *, answers=None, simulated=False, via="terminal"):
    """Record an approval. `answers` maps a condition key to what you checked. `simulated` exists only for the
    fictional demo workspace."""
    if simulated and not ws.is_demo:
        raise WorkspaceError("Simulated approval is only possible in a demo workspace.")
    package = review(ws, vacancy_id)
    if package["blockers"]:
        raise WorkspaceError("Not approvable: " + " ".join(package["blockers"]))
    answers = answers or {}
    unanswered = [text for key, text in package["conditions"] if len(str(answers.get(key, "")).strip()) < MINIMUM_ANSWER]
    if unanswered:
        raise WorkspaceError(f"{len(unanswered)} open question(s) are not answered, starting with: {unanswered[0]} "
                             "Nothing was approved.")
    for key in package["legal_bars"]:
        if UNDERSTOOD not in str(answers.get(key, "")):
            raise WorkspaceError("You answered No to a legal requirement (right to work or residence). Say that you "
                                 f"understand it may exclude you ({UNDERSTOOD}), or change the answer. "
                                 "Nothing was approved.")
    if typed_line.strip() != package["line"]:
        raise WorkspaceError("The approval line does not match this package. Nothing was approved.")
    files = document_digests(ws, vacancy_id)
    if digest(ws, vacancy_id, [text for _, text in package["conditions"]]) != package["digest"]:
        raise WorkspaceError("The package changed while it was being approved. Nothing was approved.")
    record = {"kind": "approval", "vacancy": vacancy_id, "digest": package["digest"], "simulated": simulated, "via": via,
              "files": files,
              "at": datetime.now(timezone.utc).isoformat(timespec="seconds")}
    if package["conditions"]:
        record["answers"] = [{"question": text, "answer": str(answers[key]).strip()}
                             for key, text in package["conditions"]]
    with storage.locked(ws.approvals_path):
        ledger(ws)
        storage.append_jsonl(ws.approvals_path, record)
    return record


def record_submitted(ws, vacancy_id, note="", cv_variant="", on=""):
    """After YOU submitted the application: consume the approval and update the tracker. `on` is the day you sent it,
    when that was earlier than today; the ledger keeps the moment of recording."""
    package = review(ws, vacancy_id)
    vacancy, current = package["vacancy"], package["digest"]
    found = discovery.load(ws, strict=True)["vacancies"].get(vacancy_id, {})
    with storage.locked(ws.approvals_path):
        mine = [r for r in ledger(ws) if r.get("vacancy") == vacancy_id]
        if any(r.get("kind") == "submitted" for r in mine):
            raise WorkspaceError("A submission is already recorded for this vacancy.")
        valid = [r for r in mine if r.get("kind") == "approval" and r.get("digest") == current
                 and (ws.is_demo or not r.get("simulated"))]
        if not valid:
            reason = "the package changed after approval" if mine else "there is no approval"
            raise WorkspaceError(f"Refused: {reason}. Review and approve again.")
        tracker.save(ws, vacancy, "applied", note, on=on,
                     extra={"source": found.get("source", ""), "category": found.get("lane", ""), "cv_variant": cv_variant})
        storage.append_jsonl(ws.approvals_path, {"kind": "submitted", "vacancy": vacancy_id, "digest": current,
                             **({"files": valid[-1]["files"]} if "files" in valid[-1] else {}),
                             "at": datetime.now(timezone.utc).isoformat(timespec="seconds")})
