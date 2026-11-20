"""The console's live log (voice_os.console.follow, live): a file read from its end and followed through appends,
partial lines, truncation, rotation and removal; audit records as voice → action → effect traces, with the C1 fields
when present and a private record's lengths kept as they are. Files under tmp_path only."""

from __future__ import annotations

import json
import os
from pathlib import Path

from tests.console_helpers import append, record
from voice_os.console.follow import MAX_LINE, Cursor, Follower, tail
from voice_os.console.live import LiveFeed, panel_line, recent, trace
from voice_os.console.sources import Sources


def _lines(path: Path, *lines: str) -> None:
    with path.open("a", encoding="utf-8") as handle:
        handle.write("".join(f"{line}\n" for line in lines))


def test_tail_gives_the_last_complete_lines_and_the_cursor_after_them(tmp_path: Path) -> None:
    log = tmp_path / "log"
    assert tail(log, 5) == ([], Cursor(0, 0))
    _lines(log, *(f"line {number}" for number in range(1, 2001)))
    lines, cursor = tail(log, 3)
    assert lines == ["line 1998", "line 1999", "line 2000"]
    assert cursor == Cursor(log.stat().st_ino, log.stat().st_size)
    assert tail(log, 5000)[0][0] == "line 1"
    # A line still being written is not given, and the cursor stays before it.
    with log.open("a", encoding="utf-8") as handle:
        handle.write("half a li")
    lines, cursor = tail(log, 2)
    assert lines == ["line 1999", "line 2000"]
    assert cursor.offset == log.stat().st_size - len("half a li")


def test_tail_skips_nul_lines_and_reads_long_files_from_the_end(tmp_path: Path) -> None:
    log = tmp_path / "log"
    _lines(log, "first", "\x00" * 64, "second")
    assert tail(log, 10)[0] == ["first", "second"]
    big = tmp_path / "big"
    with big.open("w", encoding="utf-8") as handle:
        for number in range(30000):
            handle.write(f"{number:08d} " + "x" * 40 + "\n")
    lines, _cursor = tail(big, 2)
    assert [line[:8] for line in lines] == ["00029998", "00029999"]


def test_cursor_text_round_trips_and_rejects_anything_else() -> None:
    assert Cursor.parse(Cursor(12, 345).text()) == Cursor(12, 345)
    for text in ("", "1", "a:b", "-1:2", "1:2:3", "1:" + "9" * 60):
        assert Cursor.parse(text) is None


def test_a_follower_gives_appended_lines_once_they_are_complete(tmp_path: Path) -> None:
    log = tmp_path / "log"
    _lines(log, "old")
    follower = Follower(log)
    assert follower.poll().lines == []
    with log.open("a", encoding="utf-8") as handle:
        handle.write("new one\nnew t")
    assert follower.poll().lines == ["new one"]
    with log.open("a", encoding="utf-8") as handle:
        handle.write("wo\n\n   \nthird\n")
    batch = follower.poll()
    assert batch.lines == ["new two", "third"]
    assert batch.cursor == Cursor(log.stat().st_ino, log.stat().st_size)
    assert batch.reset == ""


def test_a_follower_reads_a_truncated_file_from_its_start(tmp_path: Path) -> None:
    log = tmp_path / "log"
    _lines(log, "one", "two", "three")
    follower = Follower(log)
    log.write_text("fresh\n", encoding="utf-8")
    batch = follower.poll()
    assert (batch.reset, batch.lines) == ("truncated", ["fresh"])
    _lines(log, "more")
    assert follower.poll().lines == ["more"]


def test_a_follower_follows_a_rotated_file_by_name(tmp_path: Path) -> None:
    log = tmp_path / "log"
    _lines(log, "before rotation")
    follower = Follower(log)
    os.rename(log, tmp_path / "log.1")
    _lines(log, "after rotation one", "after rotation two")
    batch = follower.poll()
    assert batch.reset == "rotated"
    assert batch.lines == ["after rotation one", "after rotation two"]


def test_a_follower_waits_for_a_missing_file_and_says_when_one_goes(tmp_path: Path) -> None:
    log = tmp_path / "log"
    follower = Follower(log)
    assert follower.poll().lines == []
    _lines(log, "created")
    batch = follower.poll()
    assert (batch.reset, batch.lines) == ("", ["created"])
    log.unlink()
    assert follower.poll().reset == "missing"
    assert follower.poll().reset == ""
    _lines(log, "again")
    assert follower.poll().lines == ["again"]


def test_a_follower_skips_a_line_too_long_to_keep(tmp_path: Path) -> None:
    log = tmp_path / "log"
    log.write_text("", encoding="utf-8")
    follower = Follower(log)
    with log.open("a", encoding="utf-8") as handle:
        handle.write("y" * (MAX_LINE + 10))
    assert follower.poll().lines == []
    with log.open("a", encoding="utf-8") as handle:
        handle.write("yyy\nnext\n")
    assert follower.poll().lines == ["next"]


def test_a_follower_from_a_cursor_misses_nothing_written_after_it(tmp_path: Path) -> None:
    log = tmp_path / "log"
    _lines(log, "a", "b")
    _lines_seen, cursor = tail(log, 10)
    _lines(log, "c")
    assert Follower(log, cursor).poll().lines == ["c"]
    # A cursor of another file (rotated since) starts the current file from its beginning.
    stale = Cursor(cursor.inode + 999, 2)
    assert Follower(log, stale).poll().lines == ["a", "b", "c"]


def test_a_trace_is_the_record_as_the_page_shows_it() -> None:
    item = trace(record(target_identity="895a73c0f6f0ba49", source="command line"))
    assert item == {
        "ts": "2026-11-17T10:00:00Z", "task_id": "t1", "step_id": "launch-1", "goal": "Open Firefox.",
        "capability": "launch_application", "target_identity": "895a73c0f6f0ba49", "approval": "not_required",
        "outcome": "Firefox is open.", "evidence": "Mozilla Firefox", "source": "command line", "verified": True,
        "dry_run": False, "read_only": False, "tier": 1, "arguments": {"app": "firefox"}, "status": "succeeded",
        "private": False,
    }


def test_a_trace_shows_the_c1_fields_when_a_record_has_them() -> None:
    item = trace(record(effects=["spawn", "keys", "spawn"], contract_schema=2, category="apps", reversible="partial",
                        rollback="close_window", step_tier=2, late=True, action_id="a-1", new_key={"x": 1}))
    assert item["effects"] == ["keys", "spawn"]
    assert (item["contract_schema"], item["category"], item["reversible"], item["rollback"], item["step_tier"]) == (
        2, "apps", "partial", "close_window", 2)
    assert item["late"] is True and item["action_id"] == "a-1"
    assert item["extra"] == {"new_key": '{"x": 1}'}
    assert "effects" not in trace(record())


def test_a_trace_classifies_as_the_runtime_does() -> None:
    assert trace(record(approval="pending", verified=False, evidence="waiting"))["status"] == "waiting_approval"
    assert trace(record(approval="rejected", verified=False, evidence="blocked"))["status"] == "blocked"
    assert trace(record(verified=False, evidence="timeout"))["status"] == "unknown"
    assert trace(record(verified=False, evidence="title did not match"))["status"] == "failed"
    assert trace(record(approval="cancelled", verified=False, evidence="cancelled"))["status"] == "cancelled"


def test_a_private_record_is_shown_as_it_is_and_never_expanded() -> None:
    private = record(capability="read_editor", outcome="Read 214 characters aloud.",
                     evidence="Private evidence: 214 characters.", arguments={})
    item = trace(private)
    assert item["private"] is True
    assert item["outcome"] == "Read 214 characters aloud."
    assert item["evidence"] == "Private evidence: 214 characters."
    assert set(item) == {"ts", "task_id", "step_id", "goal", "capability", "approval", "outcome", "evidence",
                         "verified", "dry_run", "read_only", "tier", "arguments", "status", "private"}
    assert trace(record(outcome="Said 42 characters; the words are not kept.", evidence="timeout"))["private"] is True
    assert trace(record())["private"] is False


def test_a_trace_clips_what_is_too_long_and_keeps_untrusted_text_as_text() -> None:
    hostile = "<img src=x onerror=alert(1)>"
    item = trace(record(goal=hostile * 200, arguments={"query": "q" * 2000, **{f"k{n}": "v" for n in range(60)}}))
    assert item["goal"].startswith(hostile) and len(item["goal"]) == 2000 and item["goal"].endswith("…")
    assert len(item["arguments"]["query"]) == 500
    assert len(item["arguments"]) == 40


def test_panel_lines_keep_their_time_and_mark_warnings() -> None:
    assert panel_line("2026-11-17T21:08:26 Voice OS started, pid 3092") == {
        "ts": "2026-11-17T21:08:26", "text": "Voice OS started, pid 3092", "level": "info"}
    warning = panel_line("WARNING (VoskAPI:UpdateGrammarFst():recognizer.cc:308) Ignoring word missing in vocabulary")
    assert warning["ts"] == "" and warning["level"] == "warning"


def test_recent_gives_traces_runtime_lines_and_the_cursors(tmp_path: Path) -> None:
    sources = Sources(tmp_path)
    assert recent(sources, 10) == {"traces": [], "skipped": 0, "cursor": "0:0", "panel": [], "panel_cursor": "0:0"}
    append(sources.audit, record(capability="one"), record(capability="two"))
    with sources.audit.open("a", encoding="utf-8") as handle:
        handle.write("not json\n[1, 2]\n")
    append(sources.audit, record(capability="three"))
    (tmp_path / "logs").mkdir()
    sources.panel_log.write_text("2026-11-17T21:08:26 Voice OS started, pid 1\n", encoding="utf-8")
    data = recent(sources, 4)
    assert [item["capability"] for item in data["traces"]] == ["two", "three"]
    assert data["skipped"] == 2
    assert data["cursor"] == f"{sources.audit.stat().st_ino}:{sources.audit.stat().st_size}"
    assert data["panel"][0]["text"] == "Voice OS started, pid 1"
    assert recent(sources, 0)["traces"][-1]["capability"] == "three"


def test_the_live_feed_gives_traces_runtime_lines_and_resets(tmp_path: Path) -> None:
    sources = Sources(tmp_path)
    (tmp_path / "logs").mkdir()
    append(sources.audit, record(capability="before"))
    feed = LiveFeed(sources)
    assert feed.poll() == []
    append(sources.audit, record(capability="after"))
    sources.panel_log.write_text("2026-11-17T21:09:00 Voice OS stopped: signal SIGTERM\n", encoding="utf-8")
    events = feed.poll()
    assert [kind for kind, _data in events] == ["trace", "panel"]
    assert events[0][1]["capability"] == "after"
    sources.audit.write_text(json.dumps(record(capability="rewritten")) + "\n", encoding="utf-8")
    events = feed.poll()
    assert events[0] == ("reset", {"file": "audit", "why": "truncated"})
    assert events[1][1]["capability"] == "rewritten"
    assert set(feed.cursors()) == {"cursor", "panel_cursor"}
