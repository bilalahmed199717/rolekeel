"""What your own records show: volumes, outcomes, progression, pending applications and gaps in the data.

Counts and proportions only. No causes are inferred: a rejection or silence does not say why.
"""
from collections import Counter
from datetime import date

from . import tracker

RANK = {"applied": 1, "assessment": 2, "interview": 3, "offer": 4}
SMALL = 10  # below this many applications a percentage says little


def _statuses(record):
    found = {str(step.get("status")) for step in record.get("history", []) if isinstance(step, dict)}
    found |= {str(record.get("status")), str(record.get("furthest_stage") or "")}
    return found


def applications(records):
    return [r for r in records if _statuses(r) - {"seen", "", "None"}]


def furthest(record):
    return max((RANK.get(s, 0) for s in _statuses(record)), default=0)


def responded(record):
    """The employer reacted: an assessment, interview, offer or rejection is recorded."""
    return furthest(record) >= 2 or "rejected" in _statuses(record)


def _age(record, today):
    applied = tracker.applied_date(record)
    try:
        return (today - date.fromisoformat(applied)).days
    except ValueError:
        return None


def _group(rows):
    return {"applications": len(rows), "responses": sum(map(responded, rows)),
            "assessments_or_beyond": sum(furthest(r) >= 2 for r in rows),
            "interviews_or_beyond": sum(furthest(r) >= 3 for r in rows),
            "offers": sum(furthest(r) >= 4 for r in rows), "rejections": sum("rejected" in _statuses(r) for r in rows)}


def _breakdown(rows, field):
    groups = {}
    for record in rows:
        groups.setdefault(str(record.get(field) or "").strip() or "(not recorded)", []).append(record)
    return {name: _group(members) for name, members in sorted(groups.items(), key=lambda g: (-len(g[1]), g[0]))}


def summary(records, today=None, follow_up_days=14, mature_days=30):
    today = today or date.today()
    rows = applications(records)
    old = [r for r in rows if (_age(r, today) or -1) >= mature_days]
    waiting = [r for r in rows if r.get("status") == "applied" and not responded(r)]
    pending = sorted(({"id": r.get("id"), "company": r.get("company"), "title": r.get("title"), "days": _age(r, today)}
                      for r in waiting), key=lambda p: -(p["days"] if p["days"] is not None else -1))
    missing = {name: sum(not str(r.get(name) or "").strip() for r in rows)
               for name in ("source", "category", "cv_variant", "url")}
    missing["applied_on"] = sum(not tracker.applied_date(r) for r in rows)
    return {
        "as_of": today.isoformat(),
        "overall": _group(rows),
        "mature": {"days": mature_days, **_group(old)},
        "status_now": dict(Counter(str(r.get("status")) for r in rows)),
        "imported": sum(r.get("origin") == "imported" for r in rows),
        "by_category": _breakdown(rows, "category"),
        "by_source": _breakdown(rows, "source"),
        "by_cv_variant": _breakdown(rows, "cv_variant"),
        "pending": pending,
        "follow_up_days": follow_up_days,
        "follow_up": [p for p in pending if p["days"] is not None and p["days"] >= follow_up_days],
        "missing": missing,
    }


def _share(part, whole):
    return f"{part}/{whole}" + (f" ({100 * part / whole:.0f}%)" if whole >= SMALL else "")


def report(data, limit=10):
    """The summary as lines of text."""
    overall, mature = data["overall"], data["mature"]
    n = overall["applications"]
    lines = [f"Applications: {n} ({data['imported']} imported), as of {data['as_of']}"]
    if not n:
        return lines + ["Nothing to analyse yet. Import your past applications with: rolekeel import-history <file>"]
    lines.append("Status now  : " + ", ".join(f"{k} {v}" for k, v in sorted(data["status_now"].items())))
    for label, group in (("All", overall), (f"Sent {mature['days']}+ days ago", mature)):
        size = group["applications"]
        lines.append(f"{label}: any response {_share(group['responses'], size)}, assessment or beyond "
                     f"{_share(group['assessments_or_beyond'], size)}, interview or beyond "
                     f"{_share(group['interviews_or_beyond'], size)}, offers {_share(group['offers'], size)}")
    for title, key in (("By role category", "by_category"), ("By source", "by_source"), ("By CV variant", "by_cv_variant")):
        lines.append(title + ":")
        for name, group in list(data[key].items())[:limit]:
            size = group["applications"]
            note = "  (too few to compare)" if size < SMALL else ""
            lines.append(f"  {name[:30]:<30} responses {_share(group['responses'], size)}, interviews "
                         f"{_share(group['interviews_or_beyond'], size)}{note}")
    lines.append(f"Waiting for a first response: {len(data['pending'])}; {len(data['follow_up'])} of them for "
                 f"{data['follow_up_days']}+ days. A reminder to look, not a reason to contact anyone by itself.")
    for item in data["follow_up"][:limit]:
        lines.append(f"  {item['days']:>4} days  {item['company']} | {item['title']}  [{item['id']}]")
    gaps = ", ".join(f"{name} {count}" for name, count in data["missing"].items() if count)
    lines.append("Not recorded (of " + str(n) + "): " + (gaps or "nothing"))
    lines.append("These are counts from your records. They do not show why anything happened.")
    return lines
