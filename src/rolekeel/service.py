"""What the application shows and does, as plain data. The desktop interface is a thin layer over this.

Nothing here submits or sends. An approval is recorded only through approvals.py, with its checks.
"""
import base64
import binascii
import copy
import hashlib
import json
import os
import re
import shutil
import sys
import threading
import time
import tomllib
from datetime import date, datetime
from pathlib import Path

from . import (__version__, upgrade, boardfinder, countries, analytics, appstate, approvals, area, boards, cache, careers, catalogue, cvgen, cvimport, discovery, documents, duplicates, employers, facts, followups, forms, history, picker,
               mail, manualimport, notify, places, postings, reading, recovery, requirements, sandbox, schedule, screening, shortlist, skills, sourcehealth, storage, tracker, wording)
from .rules import compare
from .schema import WorkspaceError, check_profile
from .workspace import FICTIONAL_NAMES, PLACEHOLDER_NAME

_LARGEST_UPLOAD = 8_000_000


def _text(value, what, limit=200_000):
    if not isinstance(value, str) or len(value) > limit:
        raise WorkspaceError(f"{what} must be text (at most {limit} characters).")
    return value


def _filled(profile):
    return str(profile.get("name") or "").strip() not in ("", PLACEHOLDER_NAME)


def lanes_of(ws):
    """The search directions; none while sources.toml cannot be read (the overview says so)."""
    try:
        return discovery.configuration(ws)[1]
    except (WorkspaceError, OSError):
        return []


def statistics(ws, follow_up_days=14):
    data = tracker.records(ws)
    if data is None:
        raise WorkspaceError("tracker.json is unreadable.")
    lanes = lanes_of(ws)
    return analytics.summary(data, follow_up_days=follow_up_days, follow_ups=followups.load(ws, data),
                             category_of=(lambda title: discovery.lane_of(title, {}, lanes)) if lanes else None)


def overview(ws):
    storage.require_readable(ws.root)  # a folder that cannot be read is one clear message, not many raw ones
    problems = []
    try:
        profile = ws.profile()
    except WorkspaceError as error:
        profile, problems = {}, [str(error)]
    records = tracker.records(ws)
    if records is None:
        problems.append("tracker.json is unreadable, so nothing can be called new.")
    try:
        state = discovery.load(ws)
    except (WorkspaceError, ValueError, OSError) as error:  # the window still has to open, for the backups too
        state, problems = {"sources": {}}, [*problems, str(error)]
    if (ws.root / "sources.toml").is_file():
        try:
            discovery.configuration(ws)
        except (WorkspaceError, OSError) as error:
            problems.append(str(error))
    try:
        facts.load(ws)
    except (WorkspaceError, ValueError, OSError) as error:
        problems.append(str(error))
    try:
        approvals.ledger(ws)
    except (WorkspaceError, ValueError, OSError) as error:
        problems.append(str(error))
    broken = recovery.problems(ws)
    names = tuple(item["name"] for item in broken)
    problems = [p for p in problems if not p.startswith(names)] + [item["message"] for item in broken]
    try:
        demo = ws.is_demo
    except (OSError, ValueError, AttributeError):
        demo = False
    last = max((h.get("last_success", "") for h in state["sources"].values()), default="")
    note = state.get("last_search") if isinstance(state.get("last_search"), dict) else None
    if not last:  # a reading that found nothing still counts as a reading
        stamps = [time.strftime("%Y-%m-%d", time.localtime(h["read_at"])) for h in state["sources"].values()
                  if isinstance(h.get("read_at"), (int, float))]
        # a search that read nothing at all, because every source failed, is no reading
        read_ok = note and note.get("failed", 0) < note.get("sources", 0) - note.get("resting", 0)
        last = max([*stamps, (note or {}).get("at", "")[:10] if read_ok else ""], default="")
    try:
        choices = followups.load(ws, records or [])
    except WorkspaceError as error:
        choices, problems = {}, [*problems, str(error)]
    stats = analytics.summary(records or [], follow_ups=choices)
    if any("followups.json" in p for p in problems):  # your choices cannot be read, so nothing is called due
        stats["follow_up"] = []
    return {
        "version": __version__, "demo": demo, "notices": list(upgrade.NOTICES), "name": str(profile.get("name") or ""), "damaged": broken,
        "profile_filled": _filled(profile), "fictional": not demo and profile.get("name") in FICTIONAL_NAMES,
        "has_sources": discovery.has_sources(ws), "last_discovery": last, "last_search": note,
        "folder_problem": storage.folder_problem(ws.root),
        "vacancies": len(ws.vacancy_ids()), "applications": stats["overall"]["applications"],
        "waiting": len(stats["pending"]), "follow_up": len(stats["follow_up"]), "problems": problems,
    }


def _apply_standing(ws, items):
    """A question you answered once for every posting is answered for a posting that asks it later. -> True if any."""
    done = False
    for group in shortlist.confirmations(items, ws.profile()):
        if group["kind"] == "requirement" and group["answered"] in compare.ANSWERS:
            for member in group["members"]:
                try:
                    answer_requirement(ws, member["id"], member["type"], member["ask"], group["answered"])
                    done = True
                except WorkspaceError:
                    pass
    return done


_ANSWERS, _ANSWERS_LOCK, _FLIGHTS = {}, threading.Lock(), {}


def revision(ws):
    """Changes whenever anything a list reads changes: the files of the workspace, the vacancies, the assessments, the
    folders of documents, and the day. (Nothing a list reads lives outside the workspace.)"""
    stamps = [str(date.today()), cache.rules_version()]
    for folder in (ws.root, ws.vacancies, ws.assessments, ws.documents):
        try:
            with os.scandir(folder) as found:
                for entry in found:
                    if entry.name.endswith((".lock", ".tmp")) or storage.is_temporary(entry.name):
                        continue
                    if folder == ws.root and entry.is_dir():  # backups and the shortcut cache change on their own
                        continue
                    info = entry.stat()
                    stamps.append((str(folder), entry.name, info.st_mtime_ns, info.st_size if entry.is_file() else 0))
        except OSError:
            stamps.append((str(folder), None))
    return hash(tuple(sorted(map(str, stamps))))


# While a search runs, the postings it takes in change the lists again and again. A list that is slow to build then keeps
# showing its last answer while the new one is built in the background: but never after you changed something yourself.
SEARCHING = threading.Event()
_CHANGES = [0]


def changed():
    """Something was changed by you (not by a search): every list is built again before it is shown."""
    _CHANGES[0] += 1


def remembered(ws, name, make):
    """`make()` once per revision of the workspace, for a list that costs seconds to build. A copy is returned. One
    build at a time per list: a second request for it waits for the first one and then reads its answer."""
    key = (str(ws.root), name)
    with _ANSWERS_LOCK:
        gate = _FLIGHTS.setdefault(key, threading.Lock())
        found = _ANSWERS.get(key)
    if found and SEARCHING.is_set() and found[2] == _CHANGES[0] and found[0] != revision(ws):
        if gate.acquire(blocking=False):  # nobody builds it yet: build it beside the search, show the last answer
            def refresh():
                try:
                    _build(ws, key, make)
                except Exception:
                    pass
                finally:
                    gate.release()
            threading.Thread(target=refresh, daemon=True).start()
        return copy.deepcopy(found[1])
    with gate:
        return _build(ws, key, make)


def _build(ws, key, make):
    before, changes = revision(ws), _CHANGES[0]
    with _ANSWERS_LOCK:
        found = _ANSWERS.get(key)
    if found and found[0] == before:
        return copy.deepcopy(found[1])
    value = make()
    after = revision(ws)
    with _ANSWERS_LOCK:
        if after == before:  # something changed while it was built (even by itself): not kept
            _ANSWERS[key] = (before, copy.deepcopy(value), changes)
        else:
            if SEARCHING.is_set():  # only ever shown as the last answer, until a build that holds
                _ANSWERS[key] = (None, copy.deepcopy(value), changes)
            else:
                _ANSWERS.pop(key, None)
    return value


def daily_list(ws, lane=None, limit=25):
    reader = reading.reader_for(ws)
    if reader is not None and reader.sync():  # first start: what is read is shown now, the rest is read beside it
        return _while_reading(ws, reader, f"shortlist:{lane or ''}:{limit}", lambda: _reading_list(ws, reader, lane, limit))
    return remembered(ws, f"shortlist:{lane or ''}:{limit}", lambda: _daily_list(ws, lane, limit))


def prewarm(ws):
    """The lists the window opens with, built from what is read (the reader calls this when it has read everything)."""
    remembered(ws, "shortlist::25", lambda: _daily_list(ws, None, 25))
    remembered(ws, "vacancies", lambda: _vacancies(ws))
    remembered(ws, "skills:", lambda: skills.gaps(ws, lane=None))


_PARTIAL, _PARTIAL_EVERY = {}, 1.5  # seconds a list built while reading is shown again before it is built anew


def _while_reading(ws, reader, name, make, slow=False):
    """`make()` for a list asked for while the stored postings are still being read: not kept as an answer (the reading
    changes it), but built at most every `_PARTIAL_EVERY` seconds. A list that is slow to build is not waited for twice: the
    one built a moment ago is shown (for the same profile and rules) while the next is built beside it (`slow`)."""
    key = (str(ws.root), name)
    with _ANSWERS_LOCK:
        gate = _FLIGHTS.setdefault(("while reading",) + key, threading.Lock())
    with gate:
        found = _PARTIAL.get(key)
        same = found is not None and found[0] == reader.signature
        stale = not same or (found[1] != reader.generation and time.monotonic() - found[2] > _PARTIAL_EVERY)
        if stale and same and slow:
            if key not in _REBUILDING:
                _REBUILDING.add(key)
                threading.Thread(target=_rebuild, args=(reader, gate, key, make), daemon=True).start()
        elif stale:
            found = _PARTIAL[key] = _built(reader, make)
    value = copy.deepcopy(found[3])
    value["reading"] = reader.progress()
    return value


_REBUILDING = set()


def _built(reader, make):
    signature, generation = reader.signature, reader.generation
    value = make()
    return signature, generation, time.monotonic(), value


def _rebuild(reader, gate, key, make):
    try:
        built = _built(reader, make)
        with gate:
            _PARTIAL[key] = built
    except Exception:
        pass  # the next request builds it itself
    finally:
        _REBUILDING.discard(key)


def _reading_list(ws, reader, lane, limit):
    unread = []
    items, left_out = shortlist.build(ws, lane=lane or None, unread=unread, store=reader.store)
    value = _compose(ws, items, left_out, limit)
    value["unread"], value["unread_total"] = unread[:100], len(unread)
    return value


def _daily_list(ws, lane=None, limit=25):
    items, left_out = shortlist.build(ws, lane=lane or None)
    if _apply_standing(ws, items):
        items, left_out = shortlist.build(ws, lane=lane or None)
    return _compose(ws, items, left_out, limit)


def _compose(ws, items, left_out, limit):
    state = discovery.load(ws)["vacancies"]
    names = _record_names(ws)
    for item in items:
        item.pop("order", None)
        entry = state.get(item["id"], {})
        item["credit"] = _credit(entry.get("source", ""))
        item["checkable"] = discovery.checkable(entry)
        item["uncertain"] = [_named(text, names) for text in item["uncertain"]]
    profile = ws.profile()
    shown = [i for i in items if i["grade"] < shortlist.ASIDE]
    career = [i for i in items if i.get("track") != "income"]
    income = [i for i in items if i.get("track") == "income"]  # their own section: never pushed out by a long career list
    return {"items": career[:limit] + income[:25], "total": len(items), "left_out": left_out,
            "buckets": {name: sum(i["bucket"] == name for i in items) for name in shortlist.BUCKETS},
            "confirmations": shortlist.confirmations(items, profile)[:12],
            "noisy_sources": sorted({i["source"] for i in items if i["noisy"]}),
            "worth_reading": len(shown),
            "to_paste": manualimport.waiting_items(ws)[:100],
            "lanes": [lane_["name"] for lane_ in lanes_of(ws)]}


def answer_group(ws, group_id, answer):
    """One answer to a question that several postings ask: kept for each of them, and for the postings that ask it later
    (as a [[confirmed]] entry for "(all employers)"). "employment:KIND" says whether you would take that kind of work."""
    if answer not in ("yes", "no", "partly"):
        raise WorkspaceError("Answer yes, partly or no.")
    items, _ = shortlist.build(ws)
    found = next((g for g in shortlist.confirmations(items, ws.profile()) if g["id"] == group_id), None)
    if not found:
        raise WorkspaceError("That question is not open any more.")
    if group_id.startswith("employment:"):
        if answer == "partly":
            raise WorkspaceError("Answer yes or no.")
        kind = group_id.split(":", 1)[1]
        values = setup_values(ws)
        wanted = [t for t in values["employment_types"] if t != kind]
        if answer == "yes":
            wanted.append(kind)
            save_setup(ws, {"employment_types": wanted})
        else:
            for vacancy_id in found["ids"]:
                discovery.dismiss(ws, vacancy_id, f"{shortlist.GROUP_DISMISSAL} {kind} work")
        return {"settled": len(found["ids"])}
    if group_id.startswith("note:") and answer == "no":  # the postings that ask it are ones you would not take
        for vacancy_id in found["ids"]:
            discovery.dismiss(ws, vacancy_id, f"{shortlist.GROUP_DISMISSAL}: {found['question'][:80]}")
    for member in found["members"]:
        answer_requirement(ws, member["id"], member["type"], member["ask"], answer)
    profile = ws.profile()
    kept = [a for a in profile.get("confirmed", []) if not (a.get("employer") == shortlist.STANDING
                                                           and a.get("sentence") == group_id)]
    kept.append({"employer": shortlist.STANDING, "type": "standing", "sentence": group_id, "answer": answer})
    save_profile_text(ws, _with_answers(storage.read_user_text(ws.profile_path), kept))
    return {"settled": len(found["ids"])}


def _credit(source):
    """Some sources ask to be named and linked wherever their vacancies are shown."""
    name, url = boards.CREDIT.get(str(source).split(":", 1)[0], ("", ""))
    return {"name": name, "url": url} if name else None


def _record_names(ws):
    """Record id -> what a person calls that application."""
    names = {}
    for record in tracker.records(ws) or []:
        status, sent = str(record.get("status") or "seen"), tracker.applied_date(record)
        if sent:
            status = f"applied {sent}" if status == "applied" else f"{status}, applied {sent}"
        names[str(record.get("id"))] = f"{record.get('company')}, {record.get('title')} ({status})"
    return names


def _named(text, names):
    """A message with record ids in it, said with company and title. For display only: approvals hash the original."""
    if not text.startswith("You may have applied"):  # only that message holds record ids
        return text
    for key, name in names.items():
        if key in text:
            text = re.sub(rf"(?<![\w-]){re.escape(key)}(?![\w-])", lambda _: name, text)
    return text


def _ledger(ws, vacancy_id):
    """This vacancy's approval records; none while the ledger cannot be trusted (the review names that as a blocker)."""
    try:
        return [r for r in approvals.ledger(ws) if r.get("vacancy") == vacancy_id]
    except (WorkspaceError, OSError, ValueError):
        return []


def _sent(ws, vacancy_id):
    """`approvals.sent` with names within the vacancy's own folder; None while there is nothing to compare."""
    try:
        found = approvals.sent(ws, vacancy_id)
    except (WorkspaceError, OSError, ValueError):
        return None
    if found is None:
        return None
    short = lambda path: path.removeprefix(f"documents/{vacancy_id}/")
    return {"known": found["known"], "marks": {short(p): m for p, m in found["marks"].items()},
            "missing": [short(p) for p in found["missing"]]}


def stamp(ws, vacancy_id="", memo=None):
    """A short value that changes when what the window shows may be out of date: after its own actions, a refused one
    included, and after changes made by another window, a terminal or an editor.

    Without a vacancy it follows the files of the data folder. With one it follows what that vacancy's screens show,
    and is worked out again only when a file has changed. `memo` is a dict that keeps the last answer."""
    seen = hashlib.sha256(str(ws.root).encode())
    for folder, folders, files in os.walk(ws.root):
        folders[:] = sorted(f for f in folders if f != cache.FOLDER)
        for name in sorted(files):
            if name.endswith((".lock", ".tmp")) or name == "app.json":
                continue
            path = os.path.join(folder, name)
            try:
                found = os.stat(path)
            except OSError:
                continue
            seen.update(f"{path}\0{found.st_size}\0{found.st_mtime_ns}\0".encode())
    files_now = seen.hexdigest()
    if not vacancy_id:
        return files_now
    memo = {} if memo is None else memo
    last = memo.get(vacancy_id)
    if last and last[0] == files_now:
        return last[1]
    try:
        shown = json.dumps(vacancy_detail(ws, vacancy_id), sort_keys=True, default=str)
    except Exception as error:  # a screen that can no longer be built has changed too
        shown = f"{type(error).__name__}: {error}"
    result = hashlib.sha256(f"{ws.root}\0{shown}".encode()).hexdigest()
    memo.clear()  # one vacancy is on screen at a time
    memo[vacancy_id] = (files_now, result)
    return result


def _against_others(ws, vacancy, vacancy_id, package):
    """The duplicate check of the screen: against every record except this vacancy's own, so that recording your
    application does not make the vacancy look like a second one. (Approval itself still reads the whole history.)"""
    records = tracker.records(ws)
    if records is None or not any(r.get("id") == vacancy_id for r in records):
        return {**package["duplicate"], "blockers": package["blockers"]}
    found = duplicates.check(vacancy, [r for r in records if r.get("id") != vacancy_id])
    blockers = [b for b in package["blockers"] if not b.startswith("Duplicate check:")]
    if found["decision"] in duplicates.BLOCKING:
        blockers.append(f"Duplicate check: {found['decision']}.")
    return {**found, "blockers": blockers}


def vacancy_detail(ws, vacancy_id):
    vacancy = ws.vacancy(vacancy_id)
    package = approvals.review(ws, vacancy_id)
    state = discovery.load(ws)["vacancies"].get(vacancy_id, {})
    record = next((r for r in tracker.records(ws) or [] if r.get("id") == vacancy_id), None)
    ledger = _ledger(ws, vacancy_id)
    assessment = ws.assessments / f"{vacancy_id}.json"
    result = screening.assess(vacancy, ws.profile(), titles=shortlist.target_titles(ws))
    names = _record_names(ws)
    others = _against_others(ws, vacancy, vacancy_id, package)
    return {
        "vacancy": vacancy, "checkable": discovery.checkable(state),
        "relevance": result["relevance"], "requirements": result["requirements"],
        "competitiveness": result["competitiveness"], "waiting_on": result["waiting_on"],
        "freshness": discovery.freshness(state, date.today()),
        "decision": package["eligibility"]["decision"],
        "reasons": package["eligibility"]["reasons"],
        "meets": shortlist.satisfied(vacancy, ws.profile()),
        "skills_mentioned": shortlist.skills_mentioned(vacancy, ws.profile()),
        "duplicate": others["decision"],
        "duplicate_evidence": [(names.get(str(key), key), strength, basis)
                               for key, strength, basis in others["evidence"]],
        "verification": discovery.verification(state, date.today()),
        "checked_on": state.get("checked_on", ""),
        "dismissed": state.get("dismissed", ""),
        "source": state.get("source", ""), "credit": _credit(state.get("source", "")),
        "files": package["files"], "documents": package["documents"], "blockers": others["blockers"],
        "digest": package["digest"],
        "questions": [_named(text, names) for _, text in package["conditions"]],
        "approved": any(r.get("kind") == "approval" and r.get("digest") == package["digest"]
                        and (ws.is_demo or not r.get("simulated")) for r in ledger),
        "submitted": any(r.get("kind") == "submitted" for r in ledger), "sent": _sent(ws, vacancy_id),
        "status": (record or {}).get("status", ""), "history": (record or {}).get("history", []),
        "applied_on": tracker.applied_date(record or {}), "corrections": (record or {}).get("corrections", []),
        "advice": storage.read_json(assessment) if assessment.is_file() else None,
        "model_notes": [text for _, text in requirements.stored(ws, vacancy_id, vacancy)],
    }


def answer_requirement(ws, vacancy_id, kind, sentence, answer):
    """Keep your "yes", "partly" or "no" to one open requirement as [[confirmed]] in profile.toml; "" takes it back. Only a line
    the program read from this posting, and left open, can be answered."""
    vacancy = ws.vacancy(vacancy_id)
    profile = ws.profile()
    key = compare.answer_key(kind, sentence, vacancy.get("company"))
    if answer not in ("", *compare.ANSWERS):
        raise WorkspaceError("Answer yes, partly or no.")
    if answer and not any(item.get("answerable") and (item["type"], compare.sentence_key(item.get("ask") or item["quote"])) == key[:2]
                          for item in screening.assess(vacancy, profile)["requirements"]):
        raise WorkspaceError("That is not an open requirement of this vacancy.")
    kept = [a for a in profile.get("confirmed", [])
            if compare.answer_key(a["type"], a["sentence"], a["employer"]) != key]
    if answer:
        kept.append({"employer": str(vacancy.get("company", "")), "type": str(kind), "sentence": str(sentence),
                     "answer": answer})
    save_profile_text(ws, _with_answers(storage.read_user_text(ws.profile_path), kept))
    return {}


def _with_answers(text, answers):
    """profile.toml with these [[confirmed]] entries and everything else, comments included, as you wrote it."""
    lines, inside = [], False
    for line in text.splitlines():
        bare = line.strip()
        if bare.startswith("["):
            inside = bare.split("#")[0].strip() == "[[confirmed]]"
        if not (inside and bare and not bare.startswith("#")):
            lines.append(line)
    for entry in answers:
        lines += ["", "[[confirmed]]", *(f"{k} = {forms.toml_value(v)}" for k, v in entry.items())]
    result = re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).rstrip() + "\n"
    old, new = tomllib.loads(text), tomllib.loads(result)
    old.pop("confirmed", None)
    if new.pop("confirmed", []) != answers or new != old:
        raise WorkspaceError("The answer could not be added to profile.toml; write it there as [[confirmed]] yourself.")
    return result


CONFIRM_WORD = "APPROVE"
_PREVIEW = 20_000


# The open points that are a requirement of the posting get a Yes / Only related / No answer, like the rows of the vacancy
# page; a "No" to a legal bar (right to work, residence) must say that you understand that it may exclude you.
UNDERSTOOD = approvals.UNDERSTOOD
_QUOTE = re.compile(r'"(.*)"', re.S)
_LEGAL = {"authorisation", "residence"}
_LEGAL_WORDS = re.compile(r"authori[sz]ation|right to work|sponsor|visa|work permit|resident|must live|reside", re.I)


def question_kinds(package):
    """-> {condition key: {"type", "legal", "choices"}} for the open points that are a requirement of the posting."""
    open_items = [r for r in package["eligibility"].get("requirements", [])
                  if (r.get("status") in (compare.UNKNOWN, compare.TRANSFERABLE) and r.get("mandatory"))
                  or (r.get("answered") == "no" and r.get("type") in approvals.LEGAL_BARS)]
    found = {}
    for key, text in package["conditions"]:
        quoted = _QUOTE.search(text)
        item = next((r for r in open_items if quoted and r.get("quote") and r["quote"][:150] == quoted.group(1)), None)
        kind = item["type"] if item else ("authorisation" if not quoted and _LEGAL_WORDS.search(text) else "")
        if not kind:
            continue
        can = kind == "hours" or bool(item and item.get("routine"))
        if key in package.get("legal_bars", ()):  # you already said No: all that is left is to say you understand it
            found[key] = {"type": kind, "legal": True, "can": False, "choices": [["no", "No, I do not meet this."]]}
            continue
        found[key] = {"type": kind, "legal": kind in _LEGAL, "can": can,
                      "choices": [["yes", "Yes, I can." if can else "Yes, I meet this."],
                                  *([] if can or kind in _LEGAL else [["partly", "Only related."]]),
                                  ["no", "No, I cannot." if can else "No, I do not meet this."]]}
    return found


def approval_review(ws, vacancy_id):
    """Everything the window shows before an approval: the same review the command line uses, plus readable documents."""
    package = approvals.review(ws, vacancy_id)
    previews = []
    for path in documents.folder_files(ws, vacancy_id):
        try:
            text, gaps = documents.read(path)
            note = "; ".join(gaps)
        except (documents.Unreadable, documents.NotChecked) as error:
            text, note = "", str(error) or "This file cannot be shown here. Open it to read it."
        previews.append({"name": path.relative_to(ws.documents / vacancy_id).as_posix(), "text": text[:_PREVIEW], "cut": len(text) > _PREVIEW, "note": note})
    ledger = _ledger(ws, vacancy_id)
    vacancy = package["vacancy"]
    kinds = question_kinds(package)
    return {"id": vacancy_id, "company": vacancy["company"], "title": vacancy["title"], "url": vacancy.get("url", ""),
            "decision": package["eligibility"]["decision"], "blockers": package["blockers"],
            "questions": [{"key": key, "text": _named(text, _record_names(ws)), **({"choices": kinds[key]["choices"], "legal": kinds[key]["legal"],
                                                                         "understood": UNDERSTOOD} if key in kinds else {})}
                          for key, text in package["conditions"]],
            "documents": previews, "digest": package["digest"], "confirm_word": CONFIRM_WORD,
            "minimum_answer": approvals.MINIMUM_ANSWER,
            "approved": any(r.get("kind") == "approval" and r.get("digest") == package["digest"]
                            and (ws.is_demo or not r.get("simulated")) for r in ledger),
            "submitted": any(r.get("kind") == "submitted" for r in ledger), "sent": _sent(ws, vacancy_id)}


def check_approval(ws, vacancy_id, body):
    """Refuse early what the approval engine would refuse, before the person is asked to confirm.
    -> (review, answers)"""
    package = approvals.review(ws, vacancy_id)
    if body.get("digest") != package["digest"]:
        raise WorkspaceError("The package changed since you reviewed it. Read it again; nothing was approved.")
    if package["blockers"]:
        raise WorkspaceError("Not approvable: " + " ".join(package["blockers"]))
    answers = body.get("answers") or {}
    if not (isinstance(answers, dict) and all(isinstance(v, str) for v in answers.values())):
        raise WorkspaceError("Answers must be text.")
    if any(len(answers.get(key, "").strip()) < approvals.MINIMUM_ANSWER for key, _ in package["conditions"]):
        raise WorkspaceError(f"Answer every open question (at least {approvals.MINIMUM_ANSWER} characters each).")
    for key, kind in question_kinds(package).items():
        # saying that you have no right to work or residence is allowed, but only knowing what it means
        if kind["legal"] and answers.get(key, "").strip().lower().startswith("no") and UNDERSTOOD not in answers[key]:
            raise WorkspaceError("You answered No to a legal requirement (right to work or residence). Tick that you understand "
                                 "it may exclude you, or change the answer. Nothing was approved.")
    if str(body.get("word", "")).strip() != CONFIRM_WORD:
        raise WorkspaceError(f"Type {CONFIRM_WORD} to confirm. Nothing was approved.")
    return package, answers


def record_approval(ws, vacancy_id, digest, answers):
    """The engine checks everything again, and compares the line made from the digest that was reviewed."""
    approvals.approve(ws, vacancy_id, approvals.approval_line(vacancy_id, str(digest)), answers=answers, via="window")
    return {}


def documents_folder(ws, vacancy_id):
    ws.vacancy(vacancy_id)
    folder = ws.documents / ws.check_id(vacancy_id)
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def vacancies(ws):
    reader = reading.reader_for(ws)
    waiting = {"to_paste": manualimport.waiting_items(ws)[:100]}
    if reader is not None and reader.sync():
        return {**_while_reading(ws, reader, "vacancies", lambda: _vacancies(ws, reader)),
                "searches": appstate.load(ws)["searches"], **waiting}
    return {**remembered(ws, "vacancies", lambda: _vacancies(ws)), "searches": appstate.load(ws)["searches"], **waiting}


NOT_READ = "NOT_READ"


def _vacancies(ws, reader=None):
    profile, records = ws.profile(), tracker.records(ws)
    index = None if records is None else duplicates.Index(records)
    state, today = discovery.load(ws)["vacancies"], date.today()
    status = {r.get("id"): r.get("status") for r in records or []}
    titles = shortlist.target_titles(ws)
    prepared = screening.Prepared(profile, titles) if reader is not None else None
    rows, waiting = [], {}
    applied = {r.get("id") for r in records or []}
    with cache.opened(ws) as store:
        for vacancy_id in ws.vacancy_ids():
            try:
                vacancy = ws.vacancy(vacancy_id)
            except (WorkspaceError, ValueError) as error:
                rows.append({"id": vacancy_id, "error": str(error)})
                continue
            entry = state.get(vacancy_id, {})
            if (discovery.removed(entry, today) and vacancy_id not in applied
                    and not (ws.documents / vacancy_id).exists()):
                continue  # the source asks that closed jobs are no longer listed; what you worked on stays
            age = discovery.freshness(entry, today)
            if reader is not None:  # while the postings are still being read: only what is known
                result = screening.peek(vacancy, profile, titles=titles, store=reader.store, prepared=prepared)
                if result is None:
                    result = {"decision": NOT_READ, "relevance": {"level": "unknown", "score": 0}, "waiting_on": []}
            else:
                result = screening.assess(vacancy, profile, titles=titles, store=store)
            if result["decision"] == screening.REVIEW and not entry.get("dismissed") and not status.get(vacancy_id):
                for fact in result["waiting_on"]:  # only jobs still to be decided
                    waiting[fact] = waiting.get(fact, 0) + 1
            rows.append({"id": vacancy_id, "company": vacancy["company"], "title": vacancy["title"],
                         "country": vacancy.get("country", ""), "arrangement": vacancy.get("arrangement", ""),
                         "age_days": age["age_days"], "age_label": age["label"],
                         "location": vacancy.get("location", ""), "decision": result["decision"],
                         "relevance": result["relevance"]["level"], "score": result["relevance"]["score"],
                         "history": duplicates.check(vacancy, index)["decision"],
                         "verification": discovery.verification(entry, today), "status": status.get(vacancy_id, ""),
                         "dismissed": bool(entry.get("dismissed")), "lane": entry.get("lane", ""),
                         "found_by": entry.get("found_by", ""), "credit": _credit(entry.get("source", "")),
                         **({"unread": True} if result["decision"] == NOT_READ else {})})
    return {"items": rows, "searches": appstate.load(ws)["searches"],
            "waiting": sorted(waiting.items(), key=lambda item: (-item[1], item[0]))}


def applications(ws):
    data = tracker.records(ws)
    if data is None:
        raise WorkspaceError("tracker.json is unreadable.")
    return {"items": [{"id": r.get("id"), "company": r.get("company"), "title": r.get("title"),
                       "status": r.get("status"), "applied_on": tracker.applied_date(r),
                       "source": r.get("source", ""), "imported": r.get("origin") == "imported",
                       "url": r.get("url", "")} for r in data]}


def follow_up(ws, vacancy_id, action, on=""):
    """Your own choice about one application. Nothing is sent."""
    followups.mark(ws, _text(vacancy_id, "id", 200), _text(action, "action", 20), on=_text(on or "", "date", 10))
    return {}


def skill_gaps(ws, lane=None):
    reader = reading.reader_for(ws)
    if reader is not None and reader.sync():  # counted over the postings read so far, and said so
        return _while_reading(ws, reader, f"skills:{lane or ''}", lambda: _read_so_far(reader, skills.gaps, ws, lane=lane or None),
                              slow=True)
    return remembered(ws, f"skills:{lane or ''}", lambda: skills.gaps(ws, lane=lane or None))


def _read_so_far(reader, make, *args, **options):
    with reading.deferring(reader):
        return make(*args, **options)


def draft_cv(ws, vacancy_id, replace=False, template=None, paper=None, language=None, region=None, profession=None):
    return cvgen.write(ws, vacancy_id, replace=bool(replace), template=template or None, paper=paper or None,
                       language=language or None, region=region or None, profession=profession or None)


def draft_letter(ws, vacancy_id, replace=False, template=None, paper=None, language=None, region=None):
    return cvgen.write_letter(ws, vacancy_id, replace=bool(replace), template=template or None, paper=paper or None,
                              language=language or None, region=region or None)


def document_options(ws, vacancy_id=""):
    """What the document screen offers: regions, professions, languages, and which region this application defaults to."""
    from . import conventions, money, wording
    vacancy = ws.vacancy(vacancy_id) if vacancy_id else {}
    region, why = conventions.choose("", vacancy, ws.profile())
    region_data = conventions.get(region)
    return {"regions": [[key, r["label"]] for key, r in conventions.REGIONS.items() if key != "INT"],
            "professions": _professions(ws, vacancy, conventions),
            "inferred_profession": _inferred_profession(ws, vacancy, conventions),
            "languages": [[code, name] for code, name in wording.LANGUAGES.items()],
            "default_region": region, "default_region_from": why, "default_paper": region_data["paper"],
            "currency": conventions.CURRENCY.get(conventions.country_code(vacancy.get("country")
                                                 or ws.profile().get("location", {}).get("country")), ""),
            "salary": _salary_line(ws, region, vacancy, money, conventions)}


def _inferred_profession(ws, vacancy, conventions):
    try:
        mine = [f for f in facts.load(ws) if f["status"] in facts.CLAIMABLE]
    except (WorkspaceError, OSError):
        return ""
    return conventions.infer_profession(mine, (vacancy or {}).get("title", ""))


def _professions(ws, vacancy, conventions):
    """The choices for the Profession control. The first is "automatic": what your recorded job titles and licences say."""
    found = _inferred_profession(ws, vacancy, conventions)
    label = conventions.PROFESSIONS[found]["label"] if found else "General"
    return [["", f"Automatic: {label}" + (" (from your facts)" if found else "")],
            *[[key, p["label"]] for key, p in conventions.PROFESSIONS.items() if key]]


def _salary_line(ws, region, vacancy, money, conventions):
    """Your own [salary] minimum as it is written where this job is. Only what you entered; nothing is estimated."""
    mine = ws.profile().get("salary", {})
    if not (mine.get("minimum") and mine.get("currency")):
        return ""
    locale = conventions.money_locale(region, vacancy.get("country") or "")
    try:
        return money.salary(mine["minimum"], mine["currency"], mine.get("period", ""), locale)
    except (ValueError, KeyError, TypeError):
        return ""


def source_overview(ws):
    """How each source is doing, the places searched around, and employers worth following."""
    return {**discovery.source_health(ws), "guide": catalogue.guide(ws), "area": {**area.load(ws), "credit": list(area.CREDIT)},
            "employers": employers.suggest(ws), "suggested": discovery.suggest_sources(ws)}


def save_area(ws, body):
    places = body.get("places")
    if not (isinstance(places, list) and all(isinstance(p, str) for p in places)):
        raise WorkspaceError("places must be a list.")
    try:
        radius = int(body.get("radius_km") or 50)
    except (TypeError, ValueError, OverflowError):
        raise WorkspaceError("The distance must be a whole number of kilometres.")
    return area.save(ws, places, radius)


def career_advice(ws):
    reader = reading.reader_for(ws)
    if reader is not None and reader.sync():
        return _while_reading(ws, reader, "careers", lambda: _read_so_far(reader, careers.recommend, ws), slow=True)
    return remembered(ws, "careers", lambda: careers.recommend(ws))


def start_facts(ws):
    return {"items": facts.starter(ws)}


def import_cv(ws, name, content_base64):
    """Facts proposed from an existing CV. Nothing is stored."""
    return cvimport.from_upload(ws, _text(name, "file name", 300), content_base64)


def add_imported_fact(ws, fact):
    return cvimport.add(ws, fact)


def facts_text(ws):
    return {"text": storage.read_user_text(ws.facts_path) if ws.facts_path.is_file() else ""}


def save_facts_text(ws, text):
    _save_validated(ws.facts_path, _text(text, "facts"), lambda _: facts.parse(ws, text))
    return {}


def schedule_info(ws, at="08:17", run=None):
    """How to run discovery automatically, and whether the task exists."""
    reports = sorted((ws.root / "reports").glob("daily-*.txt"), reverse=True) if (ws.root / "reports").is_dir() else []
    lines = [line for line in schedule.describe(ws, at) if not line.startswith("Add it with:")]  # a command-line hint
    return {"lines": lines, "supported": os.name == "nt" and schedule.installed_package(),
            "installed": schedule.installed(ws, run) if run else False,
            "time": schedule.time_of(ws, run) if run else "", "notify": appstate.load(ws)["notify"],
            "can_notify": bool(getattr(sys, "frozen", False)) and notify.available(),
            "last_report": storage.read_user_text(reports[0]) if reports else ""}


def mail_suggestions(ws, name, content_base64):
    """Suggestions from saved mail you picked; nothing is stored or changed."""
    suffix = Path(_text(name, "file name", 200)).suffix.lower()
    if suffix not in (".eml", ".mbox"):
        raise WorkspaceError("Choose an .eml message or an .mbox export.")
    try:
        data = base64.b64decode(_text(content_base64, "file", _LARGEST_UPLOAD * 2), validate=True)
    except (binascii.Error, ValueError):
        raise WorkspaceError("The file did not arrive correctly; try again.")
    with sandbox.temporary() as folder:
        path = Path(folder) / f"mail{suffix}"
        path.write_bytes(data)
        found, counts = mail.suggestions(ws, mail.read_saved(path))
    return {"suggestions": found, "counts": counts}


def mail_check(ws, values, connect):
    """Suggestions from your inbox, opened read-only. The password is used for this request and kept nowhere."""
    host = _text(values.get("host", ""), "mail server", 200).strip()
    user = _text(values.get("user", ""), "e-mail address", 200).strip()
    password = _text(values.get("password", ""), "password", 500)
    if not (re.fullmatch(r"[A-Za-z0-9.-]{3,}", host) and user and password):
        raise WorkspaceError("Give the mail server, your address and the (app) password.")
    try:
        days = max(1, min(int(values.get("days") or 30), 180))
    except (TypeError, ValueError):
        days = 30
    found, counts = mail.suggestions(ws, mail.read_imap(host, user, password, days=days, connect=connect))
    return {"suggestions": found, "counts": counts}


# ------------------------------------------------------------------------------------------------------------ vacancies
def add_vacancy(ws, data):
    fields = ("company", "title", "description", "country", "location", "url", "arrangement")
    vacancy = {k: _text(data.get(k, ""), k).strip() for k in fields}
    vacancy = {k: v for k, v in vacancy.items() if v}
    for key in ("requisition_id", "employment_type"):  # carried over from an imported posting
        if str(data.get(key) or "").strip():
            vacancy[key] = _text(data[key], key).strip()
    if isinstance(data.get("salary"), dict) and data["salary"]:
        vacancy["salary"] = data["salary"]
    if vacancy.get("country"):
        vacancy["country"] = places.country_code(vacancy["country"])
    if data.get("confirm") is not True:
        same = _same_stored(ws, vacancy)
        if same:
            return {"duplicate": {k: same[k] for k in ("id", "company", "title")}}
    # letters of any alphabet keep their sound ("condomínios" is "condominios", not "condom-nios")
    base = re.sub(r"[^a-z0-9]+", "-", wording.fold(f"{vacancy.get('company', '')} {vacancy.get('title', '')}").lower()).strip("-")[:50]
    base = base.strip("-") or f"job-{datetime.now():%Y%m%d%H%M%S}"
    vacancy_id, number = base, 1
    while (ws.vacancies / f"{vacancy_id}.json").exists():
        number += 1
        vacancy_id = f"{base}-{number}"
    ws.add_vacancy(vacancy_id, vacancy)
    return {"id": vacancy_id}


def read_posting(ws, body):
    """Pasted text, a saved page's text or one page address -> the fields found, what is missing, a duplicate if any.
    Nothing is saved; the person completes the form and adds it with add_vacancy."""
    text = body.get("text") or ""
    url = _text(body.get("url") or "", "address", 2000).strip()
    found = postings.read(_text(text, "text", 5_000_000), url)
    fields = {k: v for k, v in found["fields"].items() if k not in ("published", "expires")}
    same = _same_stored(ws, fields) if fields.get("title") and fields.get("company") else None
    return {**found, "fields": fields,
            "duplicate": {k: same[k] for k in ("id", "company", "title")} if same else None}


# ------------------------------------------------------------------------------------- vacancies copied from other sites
def import_preview(ws, body):
    """Pasted postings -> one row per vacancy found, with what is missing and what you already have. Nothing is stored
    and nothing is requested."""
    return manualimport.preview(ws, _text(body.get("text") or "", "text", 5_000_000),
                                _text(body.get("address") or "", "address", 2000).strip(),
                                lambda vacancy: _same_stored(ws, vacancy))


def import_add(ws, body):
    """Add the rows you confirmed. A row that cannot be added is reported; the others are still added."""
    rows = manualimport.check_rows(body.get("rows"))
    added, problems = [], []
    for number, row in enumerate(rows, 1):
        try:
            added.append({"number": number, "id": add_vacancy(ws, {**row, "confirm": True})["id"], "url": row.get("url", "")})
        except WorkspaceError as error:
            problems.append({"number": number, "error": str(error)})
    if added:  # an address that was waiting for this posting is done
        manualimport.drop_links(ws, [a["url"] for a in added if a["url"]])
    saved = 0
    if isinstance(body.get("links"), list):
        items, _ = manualimport.classify_addresses("\n".join(str(u) for u in body["links"][:manualimport.MOST_LINKS]))
        before = len(manualimport.stored_links(ws))
        saved = len(manualimport.save_links(ws, items)) - before
    return {"added": added, "problems": problems, "links_saved": saved}


def import_links(ws, body=None):
    """The addresses waiting to be opened and pasted."""
    return {"links": manualimport.waiting_items(ws)}


def import_links_add(ws, body):
    """Save a list of web addresses as "open it, copy it, paste it" reminders. No address is requested, whatever site."""
    items, ignored = manualimport.classify_addresses(_text(body.get("text") or "", "addresses", 500_000))
    have = set()
    for vacancy_id in ws.vacancy_ids():
        try:
            have.add(duplicates.canonical_url(ws.vacancy(vacancy_id).get("url"), loose=True))
        except (WorkspaceError, ValueError):
            continue
    fresh = [i for i in items if duplicates.canonical_url(i["url"], loose=True) not in have]
    before = len(manualimport.stored_links(ws))
    manualimport.save_links(ws, fresh)
    return {"links": manualimport.waiting_items(ws), "saved": len(manualimport.stored_links(ws)) - before,
            "already_saved": len(items) - len(fresh), "ignored": ignored}


def import_links_remove(ws, body):
    manualimport.drop_links(ws, [str(body.get("url") or "")])
    return {"links": manualimport.waiting_items(ws)}


def discovery_guide(ws, country="", profession="", titles=""):
    return catalogue.guide(ws, str(country or "")[:300], str(profession or "")[:100], str(titles or "")[:1000])


def find_careers(ws, address, look=False):
    """A careers page address -> the source it is. With `look`, one page of the employer's own site may be read."""
    try:
        found = forms.detect_source(address)
    except WorkspaceError:
        if not look:
            raise
        return employers.detect_in_page(address)
    return {**found, "notice": employers.careers_notice(found["kind"])}


_FINDING = threading.Lock()


def find_boards(ws, names, budget=None, get=None, **options):
    """Look for the employers' own public job lists, one request at a time, when the person pressed the button.
    Nothing is added to the sources; one run at a time."""
    if budget in ("", None):
        budget = None
    elif isinstance(budget, str) and budget.strip().isdigit():
        budget = int(budget)
    if not _FINDING.acquire(blocking=False):
        raise WorkspaceError("A search for job pages is already running. Wait for it to finish.")
    try:
        return boardfinder.run(ws, names, budget=budget, get=get, **options)
    finally:
        _FINDING.release()


def add_boards(ws, entries):
    """Entries the person chose -> sources.toml. [{"kind", "board"}] -> {"added", "skipped", "invalid"}."""
    if not isinstance(entries, list) or not all(isinstance(e, dict) for e in entries):
        raise WorkspaceError("Expected a list of boards.")
    return boardfinder.append_sources(ws, [(e.get("kind"), e.get("board")) for e in entries])


def _same_stored(ws, vacancy):
    """A stored vacancy that looks like this one, or None."""
    for vacancy_id in ws.vacancy_ids():
        try:
            other = ws.vacancy(vacancy_id)
        except (WorkspaceError, ValueError):
            continue
        if duplicates.compare(vacancy, other)[0]:
            return other
    return None


def set_status(ws, vacancy_id, status, note="", on="", reopened=False):
    if status == "applied":
        raise WorkspaceError("'applied' is recorded after your approval, with 'I submitted it'.")
    record = next((r for r in tracker.records(ws) or [] if r.get("id") == vacancy_id), None)
    tracker.save(ws, record or ws.vacancy(vacancy_id), status, _text(note, "note", 2000), on=_text(on, "date", 10),
                 reopened=reopened is True)
    return {}


def correct_applied_date(ws, vacancy_id, on):
    tracker.correct_applied_date(ws, vacancy_id, _text(on, "date", 10))
    return {}


def add_document(ws, vacancy_id, name, content_base64):
    ws.vacancy(vacancy_id)
    name = Path(_text(name, "file name", 200).replace("\\", "/")).name
    if not re.fullmatch(r"[\w][\w .()&+,-]{0,150}\.(?:md|txt|docx|pdf)", name, re.I):
        raise WorkspaceError("Add a .md, .txt, .docx or .pdf file with an ordinary name.")
    try:
        data = base64.b64decode(_text(content_base64, "file", _LARGEST_UPLOAD * 2), validate=True)
    except (binascii.Error, ValueError):
        raise WorkspaceError("The file did not arrive correctly; try again.")
    if len(data) > _LARGEST_UPLOAD:
        raise WorkspaceError("That file is larger than 8 MB.")
    folder = ws.documents / vacancy_id
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / name
    if target.exists():
        raise WorkspaceError(f"{name} is already there; remove it under Documents or rename the new one.")
    target.write_bytes(data)
    return {"saved": ws.relative(target), "check": documents.check(ws, vacancy_id, ws.profile())}


def remove_document(ws, vacancy_id, name):
    """Take a file out of the application package. It is moved to removed/<id>/ in the data folder, never deleted."""
    ws.vacancy(vacancy_id)
    name = _text(name, "file name", 500)
    found = next((p for p in documents.folder_files(ws, vacancy_id)
                  if p.relative_to(ws.documents / vacancy_id).as_posix() == name), None)
    if found is None:
        raise WorkspaceError("That document is not there.")
    sent = approvals.sent(ws, vacancy_id)
    if sent and sent["marks"].get(ws.relative(found)) != "added":  # one added since is no part of what you sent
        raise WorkspaceError("A submission is recorded for this vacancy: its documents are the record of what you sent.")
    folder = ws.root / "removed" / vacancy_id
    folder.mkdir(parents=True, exist_ok=True)
    target, number = folder / found.name, 1
    while target.exists():
        number += 1
        target = folder / f"{found.stem} ({number}){found.suffix}"
    try:
        found.rename(target)
    except OSError:  # on Windows a file that is open in Word cannot be moved
        raise WorkspaceError(f"{found.name} could not be moved. Close it in any program that has it open and try again. "
                             "Nothing was changed.")
    return {"moved_to": ws.relative(target)}


# --------------------------------------------------------------------------------------------------- settings and setup
def _save_validated(path, text, validate):
    """Write a settings file only if it is valid, keeping the previous one beside it."""
    try:
        data = tomllib.loads(text)
    except tomllib.TOMLDecodeError as error:
        raise WorkspaceError(f"{path.name} is not valid TOML: {error}")
    validate(data)
    if path.is_file():
        shutil.copyfile(path, path.with_name(path.name + ".bak"))
    storage.write_text(path, text)


def profile_text(ws):
    return {"text": storage.read_user_text(ws.profile_path)}


def save_profile_text(ws, text):
    _save_validated(ws.profile_path, _text(text, "profile"), check_profile)
    return {}


def _toml_document(data):
    key, _toml = forms.toml_key, forms.toml_value
    lines = [f"{key(k)} = {_toml(v)}" for k, v in data.items() if not isinstance(v, dict) and k not in ("rules", "confirmed")]
    for name, table in data.items():
        if isinstance(table, dict):
            lines += ["", f"[{key(name)}]", *(f"{key(k)} = {_toml(v)}" for k, v in table.items() if not isinstance(v, dict))]
            for inner, nested in table.items():
                if isinstance(nested, dict):
                    lines += ["", f"[{key(name)}.{key(inner)}]", *(f"{key(k)} = {_toml(v)}" for k, v in nested.items())]
    for name in ("rules", "confirmed"):
        for entry in data.get(name, []):
            lines += ["", f"[[{name}]]", *(f"{key(k)} = {_toml(v)}" for k, v in entry.items())]
    return "\n".join(lines) + "\n"


SETUP_LISTS = ("work_authorisation", "needs_sponsorship", "skills", "qualifications")


def _policy(screening_):
    """The chosen policy; the older experience_shortfall = "block" meant what strict means now."""
    return screening_.get("policy") or ("strict" if screening_.get("experience_shortfall") == "block" else "balanced")


def setup_values(ws):
    """The fields the guided setup edits, as they are now."""
    try:
        profile = ws.profile()
    except WorkspaceError:
        profile = {}
    home, contact = profile.get("location", {}), profile.get("contact", {})
    search, exclude = profile.get("search", {}), profile.get("exclude", {})
    return {"search_countries": search.get("countries", []), "arrangements": search.get("arrangements", []),
            "exclude_employers": exclude.get("employers", []), "exclude_titles": exclude.get("titles", []),
            "screening_policy": _policy(profile.get("screening", {})),
            "employment_types": profile.get("employment_types", []),
            "background": profile.get("background", {}),
            "name": profile.get("name", "") if _filled(profile) else "",
            "years_experience": profile.get("years_experience", ""),
            **{k: profile.get(k, []) for k in SETUP_LISTS},
            "country": home.get("country", ""), "city": home.get("city", ""), "relocate": home.get("relocate", ""),
            "authorisations": picker.authorisation_rows(profile),
            "languages": profile.get("languages", {}), "test_scores": profile.get("test_scores", {}),
            "email": contact.get("email", ""),
            "phone": contact.get("phone", "")}


def _country_list(items):
    """Names and codes, also several codes in one entry ("DE PK") -> two-letter codes."""
    found = []
    for item in items:
        whole = places.country_code(item)
        parts = [whole] if len(whole) == 2 else [places.country_code(part) for part in item.split()]
        found += [part for part in parts if part not in found]
    return found


def save_setup(ws, values):
    """Merge the guided fields into the profile; every other setting you have stays. Comments are not kept (the previous
    file is saved as profile.toml.bak)."""
    try:
        profile = tomllib.loads(storage.read_user_text(ws.profile_path))
    except (tomllib.TOMLDecodeError, OSError, ValueError):
        raise WorkspaceError("profile.toml cannot be read; correct it in the text editor first.")
    profile["name"] = _text(values.get("name", ""), "name", 200).strip()
    values = dict(values)
    if str(values.get("country") or "").strip():
        found = picker.find_country(values["country"])
        if found["status"] != "ok":
            raise WorkspaceError(f"Country you live in: {found['message']}")
        values["country"] = found["code"]
    if values.get("years_experience") in (None, ""):
        profile.pop("years_experience", None)  # not said is not the same as none
    else:
        try:
            profile["years_experience"] = float(values["years_experience"])
        except (TypeError, ValueError):
            raise WorkspaceError("Years of experience must be a number.")
        if not 0 <= profile["years_experience"] < 100:
            raise WorkspaceError("Years of experience must be between 0 and 99.")
    email = str(values.get("email") or "").strip()
    if email and not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        raise WorkspaceError(f"'{email}' is not an e-mail address. Correct it, or leave it empty.")
    rows = values.get("authorisations")
    try:
        current = ws.profile()
    except WorkspaceError:
        current = {}
    if any(k in values and sorted(values[k]) != sorted(current.get(k, [])) for k in ("work_authorisation", "needs_sponsorship")):
        rows = None  # the older lists were edited by the caller: they win over rows that came along unchanged
    if rows is not None:  # the rows replace every older way of saying where you may work
        if not isinstance(rows, list):
            raise WorkspaceError("authorisations must be a list of rows.")
        table, citizen = picker.authorisation_table(rows)
        for key in ("work_authorisation", "needs_sponsorship", "authorisation_hours", "authorisation_conditions"):
            profile.pop(key, None)
        profile["citizenships"] = citizen
        if table:
            profile["authorisation"] = table
        else:
            profile.pop("authorisation", None)
        values.pop("work_authorisation", None)
        values.pop("needs_sponsorship", None)
        profile.setdefault("work_authorisation", [])
        profile.setdefault("needs_sponsorship", [])
    for field in SETUP_LISTS:
        items = values.get(field, [])
        if rows is not None and field in ("work_authorisation", "needs_sponsorship"):
            continue
        if not (isinstance(items, list) and all(isinstance(i, str) for i in items)):
            raise WorkspaceError(f"{field} must be a list.")
        profile[field] = [i.strip() for i in items if i.strip()]
        if field in ("work_authorisation", "needs_sponsorship"):
            profile[field] = _country_list(profile[field])
    for table, fields in (("location", ("country", "city", "relocate")), ("contact", ("email", "phone"))):
        profile.setdefault(table, {}).update({f: _text(values.get(f, ""), f, 200).strip() for f in fields})
    languages = values.get("languages", {})
    if not isinstance(languages, dict):
        raise WorkspaceError("languages must be names with levels.")
    profile["languages"] = {str(k).strip().lower(): str(v).lower() for k, v in languages.items() if str(k).strip()}
    if "test_scores" in values:  # language test results as numbers: {"ielts": 6.5}
        scores = values["test_scores"]
        if not isinstance(scores, dict):
            raise WorkspaceError("test_scores must be test names with numbers.")
        kept = {}
        for name, number in scores.items():
            try:
                kept[str(name).strip().lower()] = float(number)
            except (TypeError, ValueError):
                raise WorkspaceError(f"{name}: the result must be a number, for example 6.5.")
        profile["test_scores"] = kept
    # fields a caller leaves out stay as they are
    for field, table, entry in (("search_countries", "search", "countries"), ("arrangements", "search", "arrangements"),
                                ("exclude_employers", "exclude", "employers"), ("exclude_titles", "exclude", "titles"),
                                ("employment_types", None, "employment_types")):
        if field not in values:
            continue
        items = values[field]
        if not (isinstance(items, list) and all(isinstance(i, str) for i in items)):
            raise WorkspaceError(f"{field} must be a list.")
        target = profile if table is None else profile.setdefault(table, {})
        target[entry] = [i.strip() for i in items if i.strip()]
        if field == "search_countries":  # names become codes; a region you defined stays as written
            regions = {name.lower() for name in profile.get("regions", {})}
            for i in target[entry]:
                if i.lower() not in regions and not countries.lookup(i) and not countries.is_worldwide(i):
                    raise WorkspaceError(f"Countries you want to work in: {places.country_problem(i)}")
            target[entry] = [i if i.lower() in regions or len(places.country_code(i)) != 2 else places.country_code(i)
                             for i in target[entry]]
    if "background" in values:
        given = values["background"]
        if not isinstance(given, dict):
            raise WorkspaceError("background must be a table of facts.")
        if given:
            profile["background"] = given
        else:
            profile.pop("background", None)
    if "screening_policy" in values:
        table = profile.setdefault("screening", {})
        table.pop("experience_shortfall", None)
        table["policy"] = str(values["screening_policy"])
    save_profile_text(ws, _toml_document(profile))
    return {}


# the facts that can be answered where they are asked: one value each, written into the profile and nothing else
ANSWERABLE = ("background.student", "background.degree_level", "background.licences", "years_experience",
              "work_authorisation")


def answer_fact(ws, fact, value):
    """Record one fact you answered on the spot. "none" and 0 are answers too; an empty one changes nothing."""
    if fact not in ANSWERABLE:
        raise WorkspaceError("That is answered on the Profile screen.")
    value = _text(value, "answer", 300).strip()
    if not value:
        raise WorkspaceError("Give an answer first.")
    try:
        profile = tomllib.loads(storage.read_user_text(ws.profile_path))
    except (tomllib.TOMLDecodeError, OSError, ValueError):
        raise WorkspaceError("profile.toml cannot be read; correct it in the text editor first.")
    if fact == "work_authorisation":  # only ever added to what you wrote; never filled in from where you live
        if profile.get("authorisation"):
            raise WorkspaceError("You keep your permits country by country: add this one on the Profile screen.")
        named = [x.strip() for x in value.split(",") if x.strip()]
        for item in named:
            if len(places.country_code(item)) != 2:
                raise WorkspaceError(places.country_problem(item))
        profile[fact] = list(dict.fromkeys([*profile.get(fact, []), *_country_list(named)]))
    elif fact == "years_experience":
        try:
            profile[fact] = float(value.replace(",", "."))
        except ValueError:
            raise WorkspaceError("Years of experience must be a number.")
    else:
        key = fact.split(".", 1)[1]
        if key == "licences":
            value = [] if value.lower() == "none" else [x.strip() for x in value.split(",") if x.strip()]
        profile.setdefault("background", {})[key] = value
    save_profile_text(ws, _toml_document(profile))
    return {}


def sources_text(ws):
    path = ws.root / "sources.toml"
    state = discovery.load(ws)
    return {"text": storage.read_user_text(path) if path.is_file() else "",
            "health": [{"source": key, **{k: v for k, v in value.items() if k != "signature"}}
                       for key, value in state["sources"].items()]}


def save_sources_text(ws, text, accept_terms=None):
    path = ws.root / "sources.toml"

    def validate(_):
        with sandbox.temporary() as folder:
            storage.write_text(Path(folder) / "sources.toml", text)
            sources = discovery.configuration(type(ws)(folder))[0]
        forms.require_terms(ws, sources, accept_terms)

    _save_validated(path, _text(text, "sources"), validate)
    return {}


# --------------------------------------------------------------------------------------------------------------- history
def import_history(ws, name, content, dry_run, skip_invalid=False, expected=None):
    suffix = Path(_text(name, "file name", 200)).suffix.lower()
    if suffix not in (".csv", ".json"):
        raise WorkspaceError("Choose a .csv or .json file.")
    with sandbox.temporary() as folder:
        path = Path(folder) / f"import{suffix}"
        storage.write_text(path, _text(content, "file", 5_000_000).lstrip("﻿"))
        try:
            result = history.run(ws, path, dry_run=dry_run, skip_invalid=skip_invalid, expected=expected)
        except (WorkspaceError, ValueError) as error:  # name what you chose, not the temporary copy
            raise WorkspaceError(str(error).replace(path.name, Path(name.replace("\\", "/")).name))
    return {"added": [{k: e.get(k, "") for k in ("company", "title", "status", "applied_on")} for e in result["added"]],
            "skipped": result["skipped"], "errors": result["errors"], "assumed": len(result["assumed"]),
            "backup": result["backup"]}


def undo_import(ws):
    removed, kept, backup = history.undo(ws)
    return {"removed": removed, "kept": kept, "backup": backup}
