"""The dashboard's numbers (voice_os.console.dashboard) on fixture files: an audit log, a task store, a memory log and
a model-use log under tmp_path. The task store is only read: no journal, WAL or other file appears beside it, and a
locked store is read from a private copy. Also the capability catalogue (voice_os.console.catalog)."""

from __future__ import annotations

import json
import os
import sqlite3
from datetime import UTC, datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

from tests.console_helpers import append, record
from voice_os.console import catalog
from voice_os.console.dashboard import (audit_summary, memory_summary, models_summary, parse_time, read_records,
                                        summary, tasks_summary)
from voice_os.console.sources import Sources

NOW = datetime(2026, 11, 17, 12, 30, tzinfo=UTC)
# The task store's table as voice_os.taskstore makes it (schema 4).
TASKS = ("CREATE TABLE tasks (id TEXT PRIMARY KEY, goal TEXT, source TEXT, status TEXT, steps TEXT, step_states TEXT, "
         "tiers TEXT, created REAL, updated REAL, screen TEXT, specs TEXT NOT NULL DEFAULT '[]', "
         "results TEXT NOT NULL DEFAULT '[]')")


def _at(hours_ago: float) -> str:
    return (NOW - timedelta(hours=hours_ago)).strftime("%Y-%m-%dT%H:%M:%SZ")


def _fixture() -> list[dict[str, object]]:
    return [
        record(ts=_at(0.2), capability="open_site", verified=True),
        record(ts=_at(0.4), capability="open_site", verified=True, source="command line"),
        record(ts=_at(1.5), capability="open_site", verified=False, evidence="title did not match",
               outcome="The page did not open."),
        record(ts=_at(2.5), capability="search_web", tier=0, verified=True, effects=["network", "spawn"],
               category="web", reversible="yes"),
        record(ts=_at(3.5), capability="save_summary_file", tier=2, approval="pending", verified=False,
               evidence="waiting", outcome="Say approve."),
        record(ts=_at(3.4), capability="save_summary_file", tier=2, approval="spoken", verified=True,
               effects=["file_write"], reversible="yes"),
        record(ts=_at(5), capability="press_enter", tier=3, approval="rejected", verified=False, evidence="rejected",
               outcome="Rejected."),
        record(ts=_at(6), capability="type_text", tier=1, verified=False, evidence="timeout", outcome="That timed out."),
        record(ts=_at(30), capability="open_site", verified=False, dry_run=True, evidence="dry run"),
        record(ts=_at(50), capability="read_editor", tier=0, verified=True, outcome="Read 12 characters aloud.",
               evidence="Private evidence: 12 characters."),
        record(ts=_at(24 * 40), capability="open_site", verified=True),
        record(ts="not a time", capability="launch_application", approval="expired", verified=False, evidence="15s"),
    ]


def test_the_audit_counts_on_a_fixture() -> None:
    data = audit_summary(_fixture(), NOW, hours=24, days=30, zone=UTC)
    assert data["total"] == 12
    # Dry run and the step waiting for approval did not run.
    assert data["ran"] == 10
    assert data["verified"] == 6
    assert data["verified_rate"] == 0.6
    assert data["dry_runs"] == 1
    assert data["private"] == 1
    assert data["statuses"] == {"succeeded": 6, "failed": 1, "waiting_approval": 1, "blocked": 3, "unknown": 1}
    assert data["tiers"] == {"0": 2, "1": 7, "2": 2, "3": 1}
    assert data["approvals"] == {"asked": 1, "granted": 1, "rejected": 1, "expired": 1, "cancelled": 0}
    assert data["sources"] == {"voice": 11, "command line": 1}
    assert data["effects"] == {"network": 1, "spawn": 1, "file_write": 1}
    assert data["categories"] == {"web": 1}
    assert data["reversible"] == {"yes": 2}
    assert data["capabilities"] == 7
    assert data["top_capabilities"][0] == {"name": "open_site", "count": 5, "verified": 3, "failed": 1}
    assert [failure["capability"] for failure in data["failures"]] == ["type_text", "open_site"]
    assert data["failures"][0]["status"] == "unknown"
    assert data["first"] == (NOW - timedelta(hours=24 * 40)).isoformat()
    assert data["last"] == (NOW - timedelta(hours=0.2)).isoformat()


def test_steps_per_hour_and_per_day_land_in_their_buckets() -> None:
    data = audit_summary(_fixture(), NOW, hours=24, days=30, zone=UTC)
    hours = data["per_hour"]
    assert len(hours) == 24
    assert hours[-1] == {"start": "2026-11-17T12:00:00+00:00", "verified": 2, "unverified": 0}
    assert hours[-2] == {"start": "2026-11-17T11:00:00+00:00", "verified": 0, "unverified": 1}
    assert sum(slot["verified"] + slot["unverified"] for slot in hours) == 8
    days = data["per_day"]
    assert len(days) == 30
    assert days[-1]["start"] == "2026-11-17"
    assert days[-1]["verified"] + days[-1]["unverified"] == 8
    assert days[-2] == {"start": "2026-11-16", "verified": 0, "unverified": 1}
    assert days[-3] == {"start": "2026-11-15", "verified": 1, "unverified": 0}
    # Forty days ago is outside the thirty.
    assert sum(day["verified"] + day["unverified"] for day in days) == 10


def test_days_follow_the_local_zone() -> None:
    late = [record(ts="2026-11-17T02:22:24Z")]
    mountain = audit_summary(late, NOW, days=3, zone=timezone(timedelta(hours=-7)))
    assert [day["start"] for day in mountain["per_day"] if day["verified"]] == ["2026-11-16"]
    utc = audit_summary(late, NOW, days=3, zone=UTC)
    assert [day["start"] for day in utc["per_day"] if day["verified"]] == ["2026-11-17"]


def test_an_empty_log_has_no_rate() -> None:
    data = audit_summary([], NOW)
    assert (data["total"], data["verified_rate"], data["first"], data["top_capabilities"]) == (0, None, None, [])


def test_read_records_counts_lines_that_are_not_records(tmp_path: Path) -> None:
    audit = tmp_path / "audit.jsonl"
    append(audit, record())
    with audit.open("a", encoding="utf-8") as handle:
        handle.write("\x00" * 40 + "\n{broken\n\n[1]\n")
    append(audit, record(capability="later"))
    records, bad = read_records(audit)
    assert [item["capability"] for item in records] == ["launch_application", "later"]
    assert bad == 2
    assert read_records(tmp_path / "missing.jsonl") == ([], 0)


def test_parse_time() -> None:
    assert parse_time("2026-11-16T05:42:48Z") == datetime(2026, 11, 16, 5, 42, 48, tzinfo=UTC)
    assert parse_time("2026-11-16T05:42:48") == datetime(2026, 11, 16, 5, 42, 48, tzinfo=UTC)
    assert parse_time("yesterday") is None and parse_time(5) is None


def _store(path: Path, journal: str = "delete") -> sqlite3.Connection:
    db = sqlite3.connect(path)
    db.execute(f"PRAGMA journal_mode = {journal}")
    db.execute(TASKS)
    db.execute("CREATE TABLE budgets (task_id TEXT PRIMARY KEY, steps INTEGER, seconds REAL, "
               "used_steps INTEGER NOT NULL DEFAULT 0, used_seconds REAL NOT NULL DEFAULT 0, stopped TEXT NOT NULL DEFAULT '')")
    db.execute("CREATE TABLE confirmations (task_id TEXT, idx INTEGER, capability TEXT, digest TEXT, how TEXT, at REAL, "
               "PRIMARY KEY (task_id, idx))")
    rows = [
        ("a1", "open firefox then search owls", "sentence", "completed", '["open firefox", "search owls"]',
         '["verified", "verified"]', "[1, 1]", 100.0, 110.0),
        ("a2", "save the page", "plan", "interrupted", '["save the page"]', '["running"]', "[2]", 200.0, 210.0),
        ("a3", "send the message", "plan", "failed", '["send"]', '["failed"]', "[3]", 300.0, 320.0),
        ("a4", "broken row", "plan", "completed", "not json", None, "[]", 50.0, 60.0),
    ]
    db.executemany("INSERT INTO tasks (id, goal, source, status, steps, step_states, tiers, created, updated) "
                   "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)", rows)
    db.execute("INSERT INTO budgets (task_id, steps, seconds) VALUES ('a2', 10, 60)")
    db.commit()
    return db


def test_the_task_store_counts_on_a_fixture_and_nothing_is_written(tmp_path: Path) -> None:
    path = tmp_path / "tasks.sqlite3"
    _store(path).close()
    before = (sorted(os.listdir(tmp_path)), path.stat().st_mtime_ns, path.read_bytes())
    data = tasks_summary(path)
    assert data["available"] is True
    assert data["total"] == 4
    assert data["statuses"] == {"completed": 2, "interrupted": 1, "failed": 1}
    assert [task["id"] for task in data["recent"]] == ["a3", "a2", "a1", "a4"]
    assert data["recent"][2] == {"id": "a1", "goal": "open firefox then search owls", "source": "sentence",
                                 "status": "completed", "steps": 2, "verified_steps": 2, "tier": 1,
                                 "created": 100.0, "updated": 110.0}
    assert data["recent"][0]["tier"] == 3
    assert data["recent"][3]["steps"] == 0 and data["recent"][3]["tier"] is None
    assert (data["budgets"], data["confirmations"]) == (1, 0)
    assert (sorted(os.listdir(tmp_path)), path.stat().st_mtime_ns, path.read_bytes()) == before


def test_a_locked_task_store_is_read_from_a_private_copy(tmp_path: Path) -> None:
    path = tmp_path / "tasks.sqlite3"
    _store(path).close()
    holder = sqlite3.connect(path)
    holder.execute("BEGIN EXCLUSIVE")
    try:
        data = tasks_summary(path)
    finally:
        holder.rollback()
        holder.close()
    assert data["available"] is True and data["total"] == 4


def test_a_wal_task_store_shows_what_was_committed(tmp_path: Path) -> None:
    path = tmp_path / "tasks.sqlite3"
    writer = _store(path, journal="wal")
    try:
        writer.execute("INSERT INTO tasks (id, goal, status, created, updated) VALUES ('w1', 'in the wal', 'running', 1, 999)")
        writer.commit()
        data = tasks_summary(path)
    finally:
        writer.close()
    assert data["total"] == 5
    assert data["recent"][0]["goal"] == "in the wal"


def test_a_missing_or_foreign_task_store_says_why(tmp_path: Path) -> None:
    assert tasks_summary(tmp_path / "none.sqlite3") == {"available": False, "error": "no task store yet"}
    other = tmp_path / "other.sqlite3"
    sqlite3.connect(other).execute("CREATE TABLE x (y)").connection.commit()
    assert tasks_summary(other)["error"] == "the task store has no tasks table"
    junk = tmp_path / "junk.sqlite3"
    junk.write_bytes(b"this is not a database" * 50)
    result = tasks_summary(junk)
    assert result["available"] is False and "could not be read" in result["error"]


def test_the_memory_log_summary(tmp_path: Path) -> None:
    log = tmp_path / "memory.log"
    lines = [f"2026-11-17T10:{minute:02d}:26 rss_kib={200_000 + minute * 1024} helpers_kib=0 "
             f"available_kib={6_000_000 - minute * 10_240} swap_free_kib=12284408" for minute in range(50)]
    log.write_text("\n".join(["garbage line", *lines]) + "\n", encoding="utf-8")
    data = memory_summary(log, samples=1440, points=10)
    assert data["available"] is True
    assert data["count"] == 50
    assert data["rss_now"] == round((200_000 + 49 * 1024) / 1024, 1)
    assert data["rss_idle"] == round(200_000 / 1024, 1)
    assert data["rss_peak"] == data["rss_now"]
    assert data["available_min"] == round((6_000_000 - 49 * 10_240) / 1024, 1)
    assert len(data["series"]) <= 11
    assert data["series"][-1]["ts"] == "2026-11-17T10:49:26"
    assert memory_summary(tmp_path / "none.log") == {"available": False, "count": 0, "series": []}


def test_the_model_use_summary(tmp_path: Path) -> None:
    log = tmp_path / "model-usage.jsonl"
    rows = [
        {"ts": "2026-11-17T09:00:00", "provider": "groq", "model": "m1", "ok": True, "cost_usd": 0.002},
        {"ts": "2026-11-16T09:00:00", "provider": "groq", "model": "m1", "ok": False, "cost_usd": 0.0},
        {"ts": "2026-11-10T09:00:00", "provider": "openrouter", "model": "m2", "ok": True, "cost_usd": 0.01},
        {"ts": "2026-09-01T09:00:00", "provider": "old", "model": "m3", "ok": True, "cost_usd": 5},
    ]
    log.write_text("\n".join(json.dumps(row) for row in rows) + "\nnot json\n", encoding="utf-8")
    data = models_summary(log, NOW, days=30)
    assert (data["calls"], data["failed"], data["cost_usd"]) == (3, 1, 0.012)
    assert data["models"] == [{"name": "groq · m1", "calls": 2}, {"name": "openrouter · m2", "calls": 1}]
    assert models_summary(tmp_path / "none", NOW) == {"available": False, "calls": 0}


def test_summary_reads_a_whole_state_folder(tmp_path: Path) -> None:
    sources = Sources(tmp_path)
    append(sources.audit, *_fixture())
    _store(sources.tasks).close()
    data = summary(sources, NOW, days=7)
    assert data["generated"] == NOW.isoformat()
    assert data["audit"]["total"] == 12 and data["audit"]["bad_lines"] == 0
    assert len(data["audit"]["per_day"]) == 7
    assert data["tasks"]["total"] == 4
    assert data["memory"]["available"] is False and data["models"]["available"] is False
    json.dumps(data)


def test_a_catalogue_entry_carries_the_c1_fields_when_a_capability_has_them() -> None:
    kind = SimpleNamespace(value="spawn")
    capability = SimpleNamespace(name="open_console", arguments=frozenset(), tier=1, timeout_s=5.0, retry_limit=0,
                                 idempotent=True, verify_level="effect", method="subprocess", target_kind="none",
                                 expects="The console is open.", private=False, effects=(kind, "keys"),
                                 category=SimpleNamespace(value="apps"), reversible="yes", rollback="", stores=False)
    item = catalog.entry(capability, "console")
    assert item["effects"] == ["keys", "spawn"]
    assert (item["category"], item["reversible"], item["rollback"], item["pack"]) == ("apps", "yes", "", "console")
    plain = catalog.entry(SimpleNamespace(name="x", arguments=frozenset({"b", "a"}), tier=0), "")
    assert plain["arguments"] == ["a", "b"] and "effects" not in plain


def test_the_catalogue_lists_the_registry_with_tiers() -> None:
    data = catalog.build()
    assert data["error"] == ""
    assert data["count"] > 100
    names = {item["name"] for item in data["capabilities"]}
    assert {"launch_application", "install_extension", "open_site"} <= names
    assert all(isinstance(item["tier"], int) and 0 <= item["tier"] <= 3 for item in data["capabilities"])
    tiers = [item["tier"] for item in data["capabilities"]]
    assert tiers == sorted(tiers)
