"""Optional, read-only: suggest outcomes for your applications from e-mail.

Reads saved messages (.eml files, a folder of them, or an .mbox export) or, if you choose, a mailbox over IMAP opened
read-only. It never sends, deletes, moves or marks a message, never follows a link, stores no message and no password,
and never changes your tracker: it prints suggestions, and you record what you agree with.

Mail is untrusted text: it is only matched against fixed phrases.
"""
import email
import email.policy
import imaplib
import mailbox
import re
from datetime import date, timedelta
from email.utils import parseaddr, parsedate_to_datetime
from pathlib import Path

from . import duplicates, sandbox, tracker
from .rules.common import sentences
from .schema import WorkspaceError

_LARGEST = 2_000_000
_OPEN = ("applied", "assessment", "interview")
_CONDITIONAL = re.compile(r"\b(if|should|once|whether|wenn|falls|sofern|sollten?)\b", re.I)
# checked in this order: a rejection often mentions the interview that did not happen
KINDS = (
    ("rejected", re.compile(
        r"unfortunately[^.]{0,120}\b(not|unable|other)\b|\bwe (have )?decided (not to|to (move|proceed|continue) with other)|"
        r"\bregret to inform|\bwill not be (moving|taking|progressing|proceeding)|\bnot (be )?(selected|shortlisted|successful)\b|"
        r"\bleider\b[^.]{0,120}\b(nicht|absage|andere)\b|\bein(e)? absage\b|\bfür (einen )?andere[n]? (Bewerber|Kandidat)", re.I)),
    ("offer", re.compile(r"\bpleased to offer you\b|\bwe would like to offer you the (position|role|job)\b|"
                         r"\bVertragsangebot\b|\bwir (möchten|freuen uns) Ihnen die (Stelle|Position) anzubieten", re.I)),
    ("interview", re.compile(
        r"\binvit\w+ you[^.]{0,60}\b(interview|conversation|call|chat)\b|\bschedule (an?|your) (interview|call)\b|"
        r"\bEinladung zu(m| einem) (Vorstellungs|Kennenlern)?(gespräch|interview)|"
        r"\bladen (wir )?Sie[^.]{0,60}\b(Gespräch|Interview|Kennenlernen)", re.I)),
    ("assessment", re.compile(
        r"\b(complete|take|invit\w+)\b[^.]{0,60}\b(assessment|coding (challenge|test)|online test|case study)\b|"
        r"\b(Online-?Test|Testaufgabe|Arbeitsprobe)\b[^.]{0,60}\b(bearbeiten|absolvieren|einladen)\b", re.I)),
    ("received", re.compile(r"\breceived your application\b|\bthank you for (your application|applying)\b|"
                            r"\bEingang Ihrer Bewerbung\b|\bBewerbung ist (bei uns )?eingegangen\b|"
                            r"\bvielen Dank für (Ihre|deine) Bewerbung\b", re.I)),
)


def classify(text):
    """-> the kind of news a message carries, or "". Conditional sentences ("if you are selected...") do not count."""
    plain = ". ".join(s for s in sentences(text) if not _CONDITIONAL.search(s))
    return next((kind for kind, pattern in KINDS if pattern.search(plain)), "")


def _body(message):
    part = message.get_body(preferencelist=("plain", "html"))
    if part is None:
        return ""
    try:
        text = part.get_content()
    except (LookupError, ValueError, KeyError):
        return ""
    if part.get_content_type() == "text/html":
        text = re.sub(r"(?s)<(script|style).*?</\1>|<[^>]+>", " ", text)
    return re.sub(r"[ \t\r\xa0]+", " ", text)[:6000]


def _message(raw):
    return email.message_from_bytes(raw, policy=email.policy.default)


def read_saved(path):
    path = sandbox.check(path, "That mail file")
    if path.is_dir():
        files = sorted(path.glob("*.eml"))
    elif path.suffix.lower() == ".eml" and path.is_file():
        files = [path]
    elif path.suffix.lower() == ".mbox" and path.is_file():
        for item in mailbox.mbox(path, create=False):
            yield _message(item.as_bytes())
        return
    else:
        raise WorkspaceError("Give an .eml file, a folder of .eml files, or an .mbox export.")
    for file in files:
        if file.stat().st_size <= _LARGEST:
            yield _message(file.read_bytes())


def read_imap(host, user, password, days=30, connect=imaplib.IMAP4_SSL, today=None):
    """Recent messages from the inbox, opened read-only and fetched without marking them as read."""
    since = (today or date.today()) - timedelta(days=days)
    month = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()[since.month - 1]
    try:
        client = connect(host)
        try:
            client.login(user, password)
            if client.select("INBOX", readonly=True)[0] != "OK":
                raise WorkspaceError("The inbox could not be opened.")
            _, found = client.search(None, "SINCE", f"{since.day:02d}-{month}-{since.year}")
            for number in found[0].split()[-500:]:
                _, size = client.fetch(number, "(RFC822.SIZE)")
                declared = re.search(rb"RFC822\.SIZE (\d+)", size[0] if isinstance(size[0], bytes) else size[0][0])
                if declared and int(declared.group(1)) > _LARGEST:
                    continue
                _, data = client.fetch(number, "(BODY.PEEK[])")
                if data and isinstance(data[0], tuple):
                    yield _message(data[0][1])
        finally:
            client.logout()
    except (imaplib.IMAP4.error, OSError) as error:
        raise WorkspaceError(f"The mail server did not cooperate: {str(error)[:120]}")


def _match(records, sender, text):
    """The one application a message is about, or None."""
    haystack = set(duplicates.canonical_company(f"{sender} {text}").split())
    hits = []
    for record in records:
        words = duplicates.canonical_company(record.get("company")).split()
        distinctive = [w for w in words if len(w) > 2 and w not in duplicates._GENERIC_EMPLOYER]
        if distinctive and all(w in haystack for w in distinctive):
            hits.append(record)
    if len(hits) > 1:
        flat = " ".join(text.casefold().split())
        titled = [r for r in hits if re.sub(r"\s*\(.*?\)", "", str(r.get("title", ""))).casefold().strip() in flat]
        hits = titled
    return hits[0] if len(hits) == 1 else None


def suggestions(ws, messages):
    """-> (suggestions, counts). One suggestion per application: the latest message that carries news."""
    records = [r for r in tracker.records(ws) or [] if r.get("status") in _OPEN]
    found, counts = {}, {"read": 0, "with news": 0, "matched": 0, "ambiguous": 0}
    for message in messages:
        counts["read"] += 1
        subject = str(message.get("subject", ""))
        text = f"{subject}. {_body(message)}"
        kind = classify(text)
        if not kind:
            continue
        counts["with news"] += 1
        name, address = parseaddr(str(message.get("from", "")))
        record = _match(records, f"{name} {address.split('@')[-1].replace('.', ' ')}", text)
        if record is None:
            counts["ambiguous"] += 1
            continue
        try:
            received = parsedate_to_datetime(str(message.get("date"))).date().isoformat()
        except (TypeError, ValueError, IndexError):
            received = ""
        applied = tracker.applied_date(record)
        if kind == "received" or kind == record.get("status") or received and applied and received < applied:
            continue
        counts["matched"] += 1
        previous = found.get(record.get("id"))
        if previous is None or received >= previous["date"]:
            found[record.get("id")] = {"id": record.get("id"), "company": record.get("company"),
                                       "title": record.get("title"), "now": record.get("status"), "suggested": kind,
                                       "date": received, "subject": subject[:90]}
    return sorted(found.values(), key=lambda s: s["date"], reverse=True), counts
