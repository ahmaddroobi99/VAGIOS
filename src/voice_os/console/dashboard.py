"""The dashboard's numbers: counts over the audit log, the task store, the memory log and the model-use log.

Every number is a count of what the files hold; nothing is estimated. The definitions the page states:

- ``ran``: records that are not a dry run and not waiting for an approval (``status`` waiting_approval).
- ``verified_rate``: of those, the share with ``verified`` true.
- approvals ``asked``: records written when an approval was asked (approval ``pending``); ``granted``: records of a
  step that ran after its approval (any approval other than not_required, pending, rejected, expired, cancelled);
  ``refused``: approval ``rejected`` (said no, or blocked by policy), ``expired``, ``cancelled``.
- ``per_hour`` and ``per_day``: records by the hour (the last ``hours``) and by the local day (the last ``days``),
  verified and not.

The task store is opened read-only (SQLite URI ``mode=ro``); when it cannot be read that way (busy, or a WAL file whose
shared memory cannot be made read-only), a private copy in a temporary folder is read instead, so the console never
writes in the state folder. A line of the audit log that is not a JSON object is counted (``bad_lines``) and skipped.
"""

from __future__ import annotations

import json
import re
import shutil
import sqlite3
import tempfile
from collections import Counter
from collections.abc import Iterable, Iterator, Mapping
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta, tzinfo
from pathlib import Path
from typing import Any

from voice_os.console.follow import tail
from voice_os.console.live import clip, is_private, parse_record
from voice_os.console.sources import Sources
from voice_os.contracts import classify

TOP = 10
FAILURES = 12
RECENT_TASKS = 12
MEMORY_SAMPLES = 1440
MEMORY_POINTS = 240
_NOT_GRANTED = frozenset({"", "not_required", "pending", "rejected", "expired", "cancelled"})
_REFUSED = ("rejected", "expired", "cancelled")
_MEMORY_LINE = re.compile(r"^(\S+)\s+(.*)$")


def parse_time(value: Any) -> datetime | None:
    """An audit time ("2026-11-16T05:42:48Z", or with an offset) as an aware datetime; None when it is not one."""
    if not isinstance(value, str) or not value:
        return None
    try:
        moment = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    return moment if moment.tzinfo is not None else moment.replace(tzinfo=UTC)


def read_records(path: Path) -> tuple[list[dict[str, Any]], int]:
    """Every record of the audit log at ``path`` and how many lines were not one. Read line by line."""
    records: list[dict[str, Any]] = []
    bad = 0
    try:
        handle = open(path, "rb")
    except OSError:
        return records, 0
    with handle:
        for raw in handle:
            text = raw.decode("utf-8", errors="replace").strip("\r\n\t \x00")
            if not text:
                continue
            record = parse_record(text)
            if record is None:
                bad += 1
            else:
                records.append(record)
    return records, bad


def audit_summary(records: Iterable[Mapping[str, Any]], now: datetime, *, hours: int = 24, days: int = 30,
                  zone: tzinfo | None = None) -> dict[str, Any]:
    """The audit log's counts as of ``now`` (aware); days start at midnight in ``zone`` (the computer's zone when
    None)."""
    local = zone or now.astimezone().tzinfo or UTC
    hour_end = now.astimezone(UTC).replace(minute=0, second=0, microsecond=0) + timedelta(hours=1)
    hour_start = hour_end - timedelta(hours=hours)
    day_end = now.astimezone(local).replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(days=1)
    day_start = day_end - timedelta(days=days)
    per_hour = [[0, 0] for _ in range(hours)]
    per_day = [[0, 0] for _ in range(days)]
    statuses: Counter[str] = Counter()
    tiers: Counter[str] = Counter()
    sources: Counter[str] = Counter()
    effects: Counter[str] = Counter()
    categories: Counter[str] = Counter()
    reversible: Counter[str] = Counter()
    capabilities: dict[str, Counter[str]] = {}
    approvals: Counter[str] = Counter()
    failures: list[dict[str, Any]] = []
    total = ran = verified = dry = private = 0
    first: datetime | None = None
    last: datetime | None = None
    for record in records:
        total += 1
        status = classify(record).value
        statuses[status] += 1
        tier = record.get("tier")
        tiers[str(tier) if isinstance(tier, int) and not isinstance(tier, bool) else "?"] += 1
        sources[str(record.get("source") or "voice")] += 1
        approval = str(record.get("approval") or "")
        if approval == "pending":
            approvals["asked"] += 1
        elif approval in _REFUSED:
            approvals[approval] += 1
        elif approval not in _NOT_GRANTED:
            approvals["granted"] += 1
        is_verified = record.get("verified") is True
        is_dry = record.get("dry_run") is True
        dry += is_dry
        private += is_private(record)
        if not is_dry and status != "waiting_approval":
            ran += 1
            verified += is_verified
        name = str(record.get("capability") or "") or "(no step)"
        counts = capabilities.setdefault(name, Counter())
        counts["count"] += 1
        counts["verified"] += is_verified
        counts["failed"] += status in {"failed", "unknown"}
        kinds = record.get("effects")
        if isinstance(kinds, (list, tuple)):
            effects.update(str(kind) for kind in kinds)
        if record.get("category"):
            categories[str(record["category"])] += 1
        if record.get("reversible"):
            reversible[str(record["reversible"])] += 1
        if status in {"failed", "unknown"} and not is_dry:
            failures.append({key: clip(record[key], 300) for key in ("ts", "goal", "capability", "outcome", "evidence")
                             if record.get(key) not in (None, "")} | {"status": status})
        moment = parse_time(record.get("ts"))
        if moment is None:
            continue
        first = moment if first is None or moment < first else first
        last = moment if last is None or moment > last else last
        if hour_start <= moment < hour_end:
            slot = int((moment - hour_start).total_seconds() // 3600)
            per_hour[slot][0 if is_verified else 1] += 1
        local_moment = moment.astimezone(local)
        if day_start <= local_moment < day_end:
            day = (local_moment.date() - day_start.date()).days
            if 0 <= day < days:
                per_day[day][0 if is_verified else 1] += 1
    top = sorted(capabilities.items(), key=lambda item: (-item[1]["count"], item[0]))[:TOP]
    return {
        "total": total,
        "ran": ran,
        "verified": verified,
        "verified_rate": round(verified / ran, 4) if ran else None,
        "dry_runs": dry,
        "private": private,
        "statuses": dict(statuses),
        "tiers": dict(sorted(tiers.items())),
        "approvals": {key: approvals[key] for key in ("asked", "granted", *_REFUSED)},
        "sources": dict(sources.most_common()),
        "effects": dict(effects.most_common()),
        "categories": dict(categories.most_common()),
        "reversible": dict(reversible.most_common()),
        "capabilities": len(capabilities),
        "top_capabilities": [{"name": name, "count": counts["count"], "verified": counts["verified"],
                              "failed": counts["failed"]} for name, counts in top],
        "failures": failures[-FAILURES:][::-1],
        "per_hour": [{"start": (hour_start + timedelta(hours=index)).isoformat(), "verified": slot[0],
                      "unverified": slot[1]} for index, slot in enumerate(per_hour)],
        "per_day": [{"start": (day_start + timedelta(days=index)).date().isoformat(), "verified": slot[0],
                     "unverified": slot[1]} for index, slot in enumerate(per_day)],
        "first": first.isoformat() if first else None,
        "last": last.isoformat() if last else None,
    }


@contextmanager
def readonly_connection(path: Path) -> Iterator[sqlite3.Connection]:
    """A read-only connection to the database at ``path``: the file itself (URI mode=ro), else a private copy of it
    (and of its WAL file) in a temporary folder that is removed afterwards."""
    db: sqlite3.Connection | None = None
    try:
        db = sqlite3.connect(f"{path.resolve().as_uri()}?mode=ro", uri=True, timeout=1.0)
        db.execute("SELECT count(*) FROM sqlite_master").fetchone()
    except sqlite3.Error:
        if db is not None:
            db.close()
        db = None
    if db is not None:
        try:
            yield db
        finally:
            db.close()
        return
    with tempfile.TemporaryDirectory(prefix="voice-os-console-") as folder:
        copy = Path(folder) / path.name
        shutil.copyfile(path, copy)
        wal = path.with_name(path.name + "-wal")
        if wal.is_file():
            shutil.copyfile(wal, copy.with_name(copy.name + "-wal"))
        db = sqlite3.connect(copy, timeout=1.0)
        try:
            yield db
        finally:
            db.close()


def _json_list(text: Any) -> list[Any]:
    try:
        value = json.loads(text) if isinstance(text, str) else []
    except ValueError:
        return []
    return value if isinstance(value, list) else []


def tasks_summary(path: Path) -> dict[str, Any]:
    """The task store's counts: tasks by status, the newest tasks (goal, status, steps verified of steps, highest
    tier), and the rows of the long-task tables. ``available`` false, with the reason, when there is no store."""
    if not path.is_file():
        return {"available": False, "error": "no task store yet"}
    try:
        with readonly_connection(path) as db:
            names = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
            if "tasks" not in names:
                return {"available": False, "error": "the task store has no tasks table"}
            statuses = {str(status): int(count) for status, count in
                        db.execute("SELECT status, count(*) FROM tasks GROUP BY status ORDER BY count(*) DESC")}
            rows = db.execute("SELECT id, goal, source, status, step_states, tiers, created, updated FROM tasks "
                              "ORDER BY updated DESC LIMIT ?", (RECENT_TASKS,)).fetchall()
            extra = {name: int(db.execute(f"SELECT count(*) FROM {name}").fetchone()[0])
                     for name in ("budgets", "confirmations") if name in names}
    except (OSError, sqlite3.Error) as exc:
        return {"available": False, "error": f"the task store could not be read: {exc}"}
    recent = []
    for task_id, goal, source, status, states, tiers, created, updated in rows:
        steps = _json_list(states)
        levels = [tier for tier in _json_list(tiers) if isinstance(tier, int)]
        recent.append({"id": clip(task_id or "", 40), "goal": clip(goal or "", 300), "source": clip(source or "", 40),
                       "status": clip(status or "", 40), "steps": len(steps),
                       "verified_steps": sum(1 for state in steps if state == "verified"),
                       "tier": max(levels) if levels else None, "created": created, "updated": updated})
    return {"available": True, "total": sum(statuses.values()), "statuses": statuses, "recent": recent, **extra}


def memory_summary(path: Path, samples: int = MEMORY_SAMPLES, points: int = MEMORY_POINTS) -> dict[str, Any]:
    """The last ``samples`` lines of the memory log (one a minute: about a day) as at most ``points`` points, with
    the resident memory now, its least (idle) and its most (peak), and the least memory available, in MiB."""
    lines, _cursor = tail(path, samples)
    series: list[dict[str, Any]] = []
    for line in lines:
        found = _MEMORY_LINE.match(line)
        if found is None or parse_time(found.group(1)) is None:
            continue
        fields: dict[str, int] = {}
        for pair in found.group(2).split():
            key, _, value = pair.partition("=")
            if value.isdigit():
                fields[key] = int(value)
        if "rss_kib" not in fields:
            continue
        series.append({"ts": found.group(1), "rss_mib": round(fields["rss_kib"] / 1024, 1),
                       "helpers_mib": round(fields.get("helpers_kib", 0) / 1024, 1),
                       "available_mib": round(fields.get("available_kib", 0) / 1024, 1)})
    if not series:
        return {"available": False, "count": 0, "series": []}
    rss = [point["rss_mib"] for point in series]
    available = [point["available_mib"] for point in series if point["available_mib"]]
    step = max(1, -(-len(series) // points))
    picked = series[::step]
    if picked[-1] is not series[-1]:
        picked.append(series[-1])
    return {"available": True, "count": len(series), "from": series[0]["ts"], "to": series[-1]["ts"],
            "rss_now": rss[-1], "rss_idle": min(rss), "rss_peak": max(rss),
            "available_min": min(available) if available else None, "series": picked}


def models_summary(path: Path, now: datetime, days: int = 30) -> dict[str, Any]:
    """Model calls in the last ``days`` days: how many, how many failed, their cost, and the most used models.
    Calls carry no prompt or reply in this log, only the provider, model, tokens and cost."""
    try:
        handle = open(path, "rb")
    except OSError:
        return {"available": False, "calls": 0}
    since = now - timedelta(days=days)
    calls = failed = 0
    cost = 0.0
    models: Counter[str] = Counter()
    with handle:
        for raw in handle:
            record = parse_record(raw.decode("utf-8", errors="replace").strip("\r\n\t \x00"))
            if record is None:
                continue
            moment = parse_time(record.get("ts"))
            if moment is None or moment < since:
                continue
            calls += 1
            failed += record.get("ok") is False
            spent = record.get("cost_usd")
            if isinstance(spent, (int, float)) and not isinstance(spent, bool):
                cost += float(spent)
            models[f"{record.get('provider') or '?'} · {record.get('model') or '?'}"] += 1
    return {"available": True, "days": days, "calls": calls, "failed": failed, "cost_usd": round(cost, 4),
            "models": [{"name": clip(name, 120), "calls": count} for name, count in models.most_common(5)]}


def summary(sources: Sources, now: datetime | None = None, *, days: int = 30) -> dict[str, Any]:
    """Everything the dashboard page shows."""
    moment = now or datetime.now(UTC)
    records, bad = read_records(sources.audit)
    audit = audit_summary(records, moment, days=days)
    audit["bad_lines"] = bad
    return {"generated": moment.isoformat(), "audit": audit, "tasks": tasks_summary(sources.tasks),
            "memory": memory_summary(sources.memory_log), "models": models_summary(sources.model_usage, moment, days)}
