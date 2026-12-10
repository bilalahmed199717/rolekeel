"""What your own records show: volumes, outcomes, progression, pending applications and gaps in the data.

Counts and proportions only. No causes are inferred: a rejection or silence does not say why. A group's share is
given only for SMALL or more applications, with the range it could plausibly lie in (95% Wilson interval).
"""
import re
from collections import Counter
from datetime import date
from statistics import median

from . import followups, tracker

RANK = {"applied": 1, "assessment": 2, "interview": 3, "offer": 4}
SMALL = 10  # below this many applications a percentage says little


def _statuses(record):
    found = {str(step.get("status")) for step in record.get("history", []) if isinstance(step, dict)}
    found |= {str(record.get("status")), str(record.get("furthest_stage") or "")}
    return found


def applications(records):
    """Records that show an application was sent. A vacancy only withdrawn from, never applied to, is not one."""
    return [r for r in records if _statuses(r) - {"seen", "withdrawn", "", "None"}
            or "withdrawn" in _statuses(r) and tracker.applied_date(r)]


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


def _step_date(step):
    try:
        return date.fromisoformat(str(step.get("date") or ""))
    except ValueError:
        return None


def response_days(record):
    """Days from applying until the first employer response was recorded, or None when the dates do not say."""
    try:
        applied = date.fromisoformat(tracker.applied_date(record))
    except ValueError:
        return None
    for step in record.get("history", []):
        if isinstance(step, dict) and step.get("status") in ("assessment", "interview", "offer", "rejected"):
            # an imported rejection after an interview carries only the rejection's date, not the first response
            if (record.get("origin") == "imported" and step["status"] == "rejected"
                    and RANK.get(str(record.get("furthest_stage")), 0) >= 2):
                return None
            on = _step_date(step)
            return (on - applied).days if on and on >= applied else None
    return None


def _times(rows):
    found = [d for d in map(response_days, rows) if d is not None]
    return {"counted": len(found), "median_days": median(found) if len(found) >= SMALL else None,
            "shortest": min(found, default=None), "longest": max(found, default=None)}


def _stalled(rows, today, after):
    """In assessment or interview, with nothing recorded for `after` days."""
    found = []
    for r in rows:
        if r.get("status") not in ("assessment", "interview"):
            continue
        last = max(filter(None, (_step_date(s) for s in r.get("history", []) if isinstance(s, dict))), default=None)
        if last and (today - last).days >= after:
            found.append({"id": r.get("id"), "company": r.get("company"), "title": r.get("title"),
                          "status": r.get("status"), "days": (today - last).days})
    return sorted(found, key=lambda p: -p["days"])


def interval(part, whole):
    """-> [lowest, highest] share consistent with `part` of `whole` (Wilson, 95%), or None without data."""
    if not whole:
        return None
    z, share = 1.96, part / whole
    bottom = 1 + z * z / whole
    middle = share + z * z / (2 * whole)
    spread = z * ((share * (1 - share) + z * z / (4 * whole)) / whole) ** 0.5
    return [round(max(0.0, (middle - spread) / bottom), 2), round(min(1.0, (middle + spread) / bottom), 2)]


def _comparisons(rows, fields):
    """Best and weakest group per field, over applications old enough to have had an answer.

    -> [{"by", "best", "worst", "clear"}]; "clear" is False while the two ranges overlap, so chance may explain it."""
    found = []
    for label, field, fallback in fields:
        groups = [(name, g["responses"], g["applications"]) for name, g in _breakdown(rows, field, fallback).items()
                  if name != "(not recorded)" and g["applications"] >= SMALL]
        if len(groups) < 2:
            continue
        groups.sort(key=lambda g: (-g[1] / g[2], g[0]))
        best, worst = groups[0], groups[-1]
        if best[1] / best[2] - worst[1] / worst[2] < 0.15:
            continue
        side = [{"name": n, "responses": r, "applications": a, "range": interval(r, a)} for n, r, a in (best, worst)]
        found.append({"by": label, "best": side[0], "worst": side[1],
                      "clear": side[0]["range"][0] > side[1]["range"][1]})
    return found


def _recommendations(data):
    """Plain next steps, from counts only. Nothing here says why anything happened."""
    n = data["overall"]["applications"]
    if not n:
        return []
    out = []
    if data["follow_up"]:
        out.append(f"{len(data['follow_up'])} application(s) have been waiting {data['follow_up_days']}+ days since "
                   "you applied or last followed up: look at them and decide about each. Nothing is sent for you.")
    if data["stalled"]:
        out.append(f"{len(data['stalled'])} application(s) in assessment or interview have nothing new for "
                   f"{data['follow_up_days']}+ days: check whether something is waiting for you.")
    for field, label in (("source", "source"), ("applied_on", "application date")):
        if data["missing"][field] * 2 > n:
            out.append(f"Record the {label}: it is missing for {data['missing'][field]} of {n} applications.")
    if n < SMALL:
        out.append(f"Only {n} application(s) recorded: too few to compare sources, search directions or CVs. "
                   f"Comparisons start at {SMALL} per group.")
        return out
    for row in data["comparisons"]:
        best, worst = row["best"], row["worst"]
        meaning = "A difference in counts, not a proven cause." if row["clear"] else \
            "The ranges overlap, so this may well be chance: keep recording before you change anything."
        out.append(f"By {row['by']}: {best['name']} has {best['responses']} responses in {best['applications']} "
                   f"applications, {worst['name']} has {worst['responses']} in {worst['applications']}. {meaning}")
    times = data["response_times"]
    if times["counted"] >= SMALL:
        out.append(f"Of {times['counted']} dated responses, {times['within']['14']} arrived within 14 days.")
    return out


def _group(rows):
    size, answers = len(rows), sum(map(responded, rows))
    return {"applications": size, "responses": answers, "enough": size >= SMALL,
            "response_rate": round(answers / size, 2) if size >= SMALL else None,
            "response_range": interval(answers, size) if size >= SMALL else None,
            "assessments_or_beyond": sum(furthest(r) >= 2 for r in rows),
            "interviews_or_beyond": sum(furthest(r) >= 3 for r in rows),
            "offers": sum(furthest(r) >= 4 for r in rows), "rejections": sum("rejected" in _statuses(r) for r in rows)}


def _label(value):
    """One spelling per source: "WorkingStudentJobs.de", "LinkedIn: https://..." and "Indeed Germany" are not four
    different places. -> (key to group by, how it was written)."""
    text = re.sub(r"https?://\S+", "", str(value or "")).strip(" :,-")
    text = re.sub(r"\s+(?:germany|deutschland)$", "", text, flags=re.I)
    return (text.casefold() or "(not recorded)"), (text or "(not recorded)")


def _grouped(rows, field, fallback=None):
    """-> {name as written: records}, the largest group first."""
    groups, names = {}, {}
    for record in rows:
        value = record.get(field) or (fallback(record) if fallback else "")
        key, written = _label(value)
        names.setdefault(key, written)
        groups.setdefault(key, []).append(record)
    return {names[key]: members for key, members in sorted(groups.items(), key=lambda g: (-len(g[1]), g[0]))}


def _breakdown(rows, field, fallback=None):
    return {name: _group(members) for name, members in _grouped(rows, field, fallback).items()}


def _funnel(overall):
    """-> [{"stage", "count", "of_previous" (0-1, or None when the stage before is too small to say)}]."""
    steps, before = [], None
    for stage, key in (("applied", "applications"), ("any response", "responses"),
                       ("assessment or beyond", "assessments_or_beyond"),
                       ("interview or beyond", "interviews_or_beyond"), ("offer", "offers")):
        count = overall[key]
        steps.append({"stage": stage, "count": count,
                      "of_previous": round(count / before, 2) if before is not None and before >= SMALL else None})
        before = count
    return steps


def _caveats(data, rows, records, today, mature_days):
    """What the figures cannot say, so that nobody reads more into them."""
    n, found = len(rows), []
    if not n:
        return found
    undated = data["missing"]["applied_on"]
    if undated:
        found.append(f"{undated} of {n} application(s) have no application date: they are in the totals, but not in "
                     "anything that depends on age (month, older applications, follow-ups).")
    recent = sum(0 <= _age(r, today) < mature_days and not responded(r) for r in rows if _age(r, today) is not None)
    if recent:
        found.append(f"{recent} were sent less than {mature_days} days ago and have no response yet; the overall "
                     "figures count them as unanswered.")
    blind = sum(responded(r) and response_days(r) is None for r in rows)
    if blind:
        found.append(f"{blind} response(s) have no usable date, so they are not in the response times.")
    ahead = sum(_age(r, today) is not None and _age(r, today) < 0 for r in rows)
    if ahead:
        found.append(f"{ahead} application date(s) lie after {today.isoformat()}: check them.")
    if data["imported"]:
        found.append(f"{data['imported']} come from your own import. Rolekeel did not see them sent and takes them as "
                     "your file says.")
    left = len([r for r in records if _statuses(r) - {"seen", "", "None"}]) - n
    if left:
        found.append(f"{left} record(s) marked withdrawn show no application being sent and are not counted.")
    if n < SMALL:
        found.append(f"With {n} application(s) every figure here is a count, not a pattern.")
    return found


def summary(records, today=None, follow_up_days=14, mature_days=30, category_of=None, follow_ups=None):
    today = today or date.today()
    rows = applications(records)
    old = [r for r in rows if _age(r, today) is not None and _age(r, today) >= mature_days]
    waiting = [r for r in rows if r.get("status") == "applied" and not responded(r)]
    pending = sorted(({"id": r.get("id"), "company": r.get("company"), "title": r.get("title"), "days": _age(r, today)}
                      for r in waiting), key=lambda p: -(p["days"] if p["days"] is not None else -1))
    missing = {name: sum(not str(r.get(name) or "").strip() for r in rows)
               for name in ("source", "category", "cv_variant", "url")}
    missing["applied_on"] = sum(not tracker.applied_date(r) for r in rows)
    sources = _grouped(rows, "source")
    category = category_of and (lambda r: category_of(str(r.get("title") or "")))
    if category:  # a category read from the title is not missing: the groups below show it
        missing["category"] = sum(not str(r.get("category") or category(r) or "").strip() for r in rows)
    fields = (("source", "source", None), ("lane", "category", category), ("CV", "cv_variant", None))
    dated = [d for d in map(response_days, rows) if d is not None]
    months = {}
    for record in rows:
        if tracker.applied_date(record):
            months.setdefault(tracker.applied_date(record)[:7], []).append(record)
    plan = followups.plan([r for r in rows if r.get("status") != "applied" or not responded(r)], today,
                          follow_up_days, follow_ups)
    data = {
        "as_of": today.isoformat(),
        "overall": _group(rows),
        "mature": {"days": mature_days, **_group(old)},
        "status_now": dict(Counter(str(r.get("status")) for r in rows)),
        "imported": sum(r.get("origin") == "imported" for r in rows),
        "by_category": _breakdown(rows, "category", category),
        "by_source": {name: _group(members) for name, members in sources.items()},
        "by_cv_variant": _breakdown(rows, "cv_variant"),
        "pending": pending,
        "follow_up_days": follow_up_days,
        "follow_up": [p for p in plan["due"] if p["status"] == "applied"],
        "follow_up_held": plan["held"],
        "stalled": [p for p in _stalled(rows, today, follow_up_days)
                    if p["id"] not in {h["id"] for h in plan["held"]}],
        "response_times": {**_times(rows),
                           "within": {str(days): sum(d <= days for d in dated) for days in (7, 14, 30)},
                           **{key: {name: _times(members) for name, members in _grouped(rows, field, back).items()}
                              for key, field, back in (("by_source", "source", None),
                                                       ("by_category", "category", category),
                                                       ("by_cv_variant", "cv_variant", None))}},
        "by_month": {month: _group(months[month]) for month in sorted(months)},
        "comparisons": _comparisons(old, fields),
        "missing": missing,
    }
    data["funnel"] = _funnel(data["overall"])
    data["recommendations"] = _recommendations(data)
    data["caveats"] = _caveats(data, rows, records, today, mature_days)
    return data


def _share(part, whole, ranged=False):
    if whole < SMALL:
        return f"{part}/{whole}"
    low, high = interval(part, whole)
    plausible = f", plausibly {100 * low:.0f}-{100 * high:.0f}%" if ranged else ""
    return f"{part}/{whole} ({100 * part / whole:.0f}%{plausible})"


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
        lines.append(f"{label}: any response {_share(group['responses'], size, True)}, assessment or beyond "
                     f"{_share(group['assessments_or_beyond'], size)}, interview or beyond "
                     f"{_share(group['interviews_or_beyond'], size)}, offers {_share(group['offers'], size)}")
    lines.append("Funnel      : " + " > ".join(f"{step['stage']} {step['count']}" for step in data["funnel"]))
    for title, key in (("By role category", "by_category"), ("By source", "by_source"), ("By CV variant", "by_cv_variant")):
        lines.append(title + ":")
        shown = [(name, group) for name, group in data[key].items() if group["applications"] > 1 or key != "by_cv_variant"]
        single = len(data[key]) - len(shown)
        if single:
            lines.append(f"  {single} variant(s) were used once each, which compares nothing")
        for name, group in shown[:limit]:
            size = group["applications"]
            note = "  (too few to compare)" if size < SMALL else ""
            lines.append(f"  {name[:30]:<30} responses {_share(group['responses'], size)}, interviews "
                         f"{_share(group['interviews_or_beyond'], size)}{note}")
    lines.append(f"Waiting for a first response: {len(data['pending'])}; {len(data['follow_up'])} of them to look at "
                 f"again ({data['follow_up_days']}+ days). A reminder, not a reason to contact anyone by itself.")
    for item in data["follow_up"][:limit]:
        lines.append(f"  {item['days']:>4} days  {item['company']} | {item['title']}  [{item['id']}]")
    if data["follow_up_held"]:
        lines.append(f"  {len(data['follow_up_held'])} open application(s) are left off this list:")
        lines += [f"        {item['company']} | {item['title']}: {item['why']}  [{item['id']}]"
                  for item in data["follow_up_held"][:limit]]
    for item in data["stalled"][:limit]:
        lines.append(f"  {item['days']:>4} days  {item['status']} with nothing new: {item['company']} | "
                     f"{item['title']}  [{item['id']}]")
    times = data["response_times"]
    if times["counted"]:
        middle = f", median {times['median_days']:g}" if times["median_days"] is not None else ""
        lines.append(f"Days until a response was recorded ({times['counted']} dated): "
                     f"{times['shortest']} to {times['longest']}{middle}")
    gaps = ", ".join(f"{name} {count}" for name, count in data["missing"].items() if count)
    lines.append("Not recorded (of " + str(n) + "): " + (gaps or "nothing"))
    lines += data["recommendations"]
    if data["caveats"]:
        lines.append("Read these figures with care:")
        lines += [f"  {text}" for text in data["caveats"]]
    lines.append("These are counts from your records. They do not show why anything happened.")
    return lines
