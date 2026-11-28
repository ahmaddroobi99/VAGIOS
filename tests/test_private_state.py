"""MEM-001: what Voice OS writes under state/ is private, and a file it replaces is never left half written.

Files it creates there are mode 600 and folders it creates are 700; files and folders that were already there keep
their mode. Every test works in its own temporary folder; nothing touches the repository's state/.
"""

from __future__ import annotations

import os
import sqlite3
import stat
import tempfile
import unittest
from tests.gateways import memory_gateway, memory_log  # noqa: F401
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from voice_os.paths import (
    SET_ASIDE_KEEP, SET_ASIDE_SECONDS, append_private, open_private, private_dir, prune_set_aside, set_aside,
    write_private,
)
from voice_os.taskstore import TaskStore
from tests.grants import with_grant


def _mode(path: Path) -> int:
    return stat.S_IMODE(path.stat().st_mode)


class HelperTests(unittest.TestCase):
    def setUp(self) -> None:
        self.base = Path(tempfile.mkdtemp())
        os.chmod(self.base, 0o755)
        self.state = self.base / "state"

    def test_every_missing_folder_is_made_700_and_an_existing_one_keeps_its_mode(self):
        logs = private_dir(self.state / "logs")
        self.assertEqual(logs, self.state / "logs")
        self.assertEqual((_mode(self.state), _mode(logs)), (0o700, 0o700))
        self.assertEqual(_mode(self.base), 0o755)
        shared = self.base / "shared"
        shared.mkdir(mode=0o755)
        os.chmod(shared, 0o755)
        private_dir(shared / "inner")
        self.assertEqual((_mode(shared), _mode(shared / "inner")), (0o755, 0o700))

    def test_a_new_file_is_600_and_an_existing_file_keeps_its_mode_and_its_lines(self):
        log = self.state / "audit.jsonl"
        append_private(log, "one\n")
        append_private(log, "two\n")
        self.assertEqual(_mode(log), 0o600)
        self.assertEqual(log.read_text(encoding="utf-8"), "one\ntwo\n")
        old = self.base / "old.log"
        old.write_text("kept\n", encoding="utf-8")
        os.chmod(old, 0o644)
        append_private(old, "more\n")
        os.close(open_private(old, os.O_WRONLY))
        self.assertEqual(_mode(old), 0o644)
        self.assertEqual(old.read_text(encoding="utf-8"), "kept\nmore\n")

    def test_a_replaced_file_is_whole_and_600_with_no_temporary_file_left(self):
        target = self.state / "autopilot.json"
        write_private(target, '{"first": 1}')
        write_private(target, '{"second": 2}')
        self.assertEqual(target.read_text(encoding="utf-8"), '{"second": 2}')
        self.assertEqual((_mode(target), _mode(self.state)), (0o600, 0o700))
        self.assertEqual(sorted(item.name for item in self.state.iterdir()), ["autopilot.json"])

    def test_a_failed_replace_or_write_leaves_the_old_file_whole(self):
        target = self.state / "autopilot.json"
        write_private(target, '{"plan": "old"}')
        for broken in ("os.replace", "os.fsync"):
            with self.subTest(broken=broken):
                with mock.patch(f"voice_os.paths.{broken}", side_effect=OSError(28, "No space left on device")):
                    with self.assertRaises(OSError):
                        write_private(target, '{"plan": "new and much longer than the old one"}')
                self.assertEqual(target.read_text(encoding="utf-8"), '{"plan": "old"}')
                self.assertEqual(sorted(item.name for item in self.state.iterdir()), ["autopilot.json"])


class WriterTests(unittest.TestCase):
    """Each writer that creates a file under state/ creates it 600, in folders it creates 700."""

    def setUp(self) -> None:
        self.state = Path(tempfile.mkdtemp()) / "state"

    def assertPrivate(self, path: Path) -> None:
        self.assertEqual(_mode(path), 0o600, path)
        self.assertEqual(_mode(self.state), 0o700)

    def test_audit_log_session_and_form_drafts(self):
        from voice_os.audit import AuditLog
        from voice_os.forms import FormSession
        from voice_os.session import Session

        audit = AuditLog(self.state / "audit.jsonl")
        audit.append({"capability": "list_windows", "verified": True})
        self.assertPrivate(self.state / "audit.jsonl")
        session = Session(path=self.state / "session.json")
        session.begin_writing(7, "notes.txt - Mousepad", "mousepad")
        self.assertPrivate(self.state / "session.json")
        self.assertEqual(Session.load(self.state / "session.json").mode, "writing")
        forms = FormSession(AuditLog(None), drafts=self.state / "form-drafts.jsonl", gateway=memory_gateway())
        forms._save("fill", "Contact", {"name": "Ahmad"}, [])
        self.assertPrivate(self.state / "form-drafts.jsonl")
        self.assertNotIn("Ahmad", (self.state / "form-drafts.jsonl").read_text(encoding="utf-8"))

    def test_memory_log_model_usage_and_approvals_trail(self):
        from voice_os import llm
        from voice_os.approvals import Broker
        from voice_os.memwatch import Sample, record

        record(self.state / "logs" / "memory.log", Sample("12:00:00", 1, 2, 3, 4))
        self.assertPrivate(self.state / "logs" / "memory.log")
        self.assertEqual(_mode(self.state / "logs"), 0o700)
        llm.record_usage(self.state / "logs" / "model-usage.jsonl", {"provider": "groq", "ok": True})
        self.assertPrivate(self.state / "logs" / "model-usage.jsonl")
        Broker(trail=self.state / "approvals.jsonl")._write({"event": "asked"})
        self.assertPrivate(self.state / "approvals.jsonl")

    def test_task_store_is_600_from_the_moment_it_exists(self):
        from voice_os.taskstore import TaskStore

        made: list[int] = []
        connect = sqlite3.connect

        def watch(path, *args, **kwargs):
            made.append(_mode(Path(path)))
            return connect(path, *args, **kwargs)

        with mock.patch("voice_os.taskstore.sqlite3.connect", side_effect=watch):
            store = TaskStore(self.state / "tasks.sqlite3")
            store.create("t1", "demo", ["open firefox"], [1], "sentence")
        # Already 600 when SQLite first opened it, not only after a chmod.
        self.assertEqual(made[0], 0o600)
        self.assertPrivate(self.state / "tasks.sqlite3")

    @with_grant("file_write")
    def test_settings_lock_token_reports_and_summaries(self):
        from voice_os import report
        from voice_os.bridge import ensure_token
        from voice_os.lifecycle import SingleInstance, load_settings, save_settings
        from voice_os.projectreport import save_new

        save_settings(self.state / "settings.json", {"hands_free": False})
        self.assertPrivate(self.state / "settings.json")
        self.assertEqual(load_settings(self.state / "settings.json"), {"hands_free": False})
        self.assertEqual(sorted(item.name for item in self.state.iterdir()), ["settings.json"])
        lock = SingleInstance(self.state / "run" / "panel.lock")
        self.assertTrue(lock.acquire())
        lock.release()
        self.assertEqual(_mode(self.state / "run"), 0o700)
        self.assertPrivate(self.state / "run" / "panel.lock")
        ensure_token(self.state / "browser-bridge.token")
        self.assertPrivate(self.state / "browser-bridge.token")
        with mock.patch.object(report, "REPORTS", self.state / "reports"):
            said = report.run_save_report({}, SimpleNamespace(notes={"reports": [("A page", "A summary.")]}))
        self.assertTrue(said.startswith("Saved the report of 1 pages"), said)
        (saved,) = (self.state / "reports").iterdir()
        self.assertEqual((_mode(self.state / "reports"), _mode(saved)), (0o700, 0o600))
        summary = save_new(self.state / "summaries" / "projects", "demo-summary", "Text.")
        self.assertEqual((_mode(self.state / "summaries"), _mode(summary.parent), _mode(summary)),
                         (0o700, 0o700, 0o600))

    @with_grant("file_write")
    def test_two_reports_saved_in_the_same_second_are_two_files(self):
        from voice_os import report

        with mock.patch.object(report, "REPORTS", self.state / "reports"), \
                mock.patch.object(report.time, "strftime", return_value="20261111-054100"):
            first = report.run_save_report({}, SimpleNamespace(notes={"reports": [("A page", "First.")]}))
            second = report.run_save_report({}, SimpleNamespace(notes={"reports": [("B page", "Second.")]}))
        self.assertEqual((first, second), ("Saved the report of 1 pages in report-20261111-054100.md.",
                                           "Saved the report of 1 pages in report-20261111-054100-2.md."))
        files = sorted((self.state / "reports").iterdir())
        self.assertEqual([path.name for path in files], ["report-20261111-054100-2.md", "report-20261111-054100.md"])
        self.assertIn("First.", files[1].read_text())
        self.assertIn("Second.", files[0].read_text())
        self.assertEqual({_mode(path) for path in files}, {0o600})

    @with_grant("file_write")
    def test_a_link_at_the_report_name_is_never_followed(self):
        from voice_os import report

        (self.state / "reports").mkdir(parents=True)
        outside = self.state.parent / "outside.md"
        outside.write_text("mine", encoding="utf-8")
        (self.state / "reports" / "report-20261111-054100.md").symlink_to(outside)
        with mock.patch.object(report, "REPORTS", self.state / "reports"), \
                mock.patch.object(report.time, "strftime", return_value="20261111-054100"):
            said = report.run_save_report({}, SimpleNamespace(notes={"reports": [("A page", "First.")]}))
        self.assertTrue(said.endswith("report-20261111-054100-2.md."), said)
        self.assertEqual(outside.read_text(encoding="utf-8"), "mine")

    @with_grant("spawn")
    def test_a_command_log_is_600_from_the_moment_it_exists(self):
        from voice_os import commands
        from voice_os.cancel import CancelToken
        from voice_os.files import FileLibrary

        ctx = SimpleNamespace(files=FileLibrary(()), notes={}, cancel=CancelToken(), desktop=None,
                              home=str(self.state.parent))
        mask = os.umask(0o002)
        self.addCleanup(os.umask, mask)
        # Voice OS killed right after the log was written and before any chmod: what is on disk then.
        with mock.patch.object(commands, "LOGS", self.state / "commands"), \
                mock.patch.object(Path, "chmod", lambda _path, _mode: None):
            said = commands.run_command({"project": "this", "line": "uname -r"}, ctx)
        self.assertTrue(said.startswith("Ran uname -r"), said)
        log = Path(ctx.notes["command"].log)
        # Before this fix the log was made by write_text (664 under this laptop's umask 002) and chmod 600 after.
        self.assertPrivate(log)
        self.assertEqual(_mode(log.parent), 0o700)
        self.assertTrue(log.read_text(encoding="utf-8").startswith("$ uname -r"))

    def test_a_second_launch_leaves_its_request_in_a_private_folder(self):
        from voice_os.lifecycle import ask_running_window

        mask = os.umask(0o002)
        self.addCleanup(os.umask, mask)
        made: list[tuple[int, int]] = []
        exists = Path.exists

        def watch(path: Path) -> bool:
            if path.name == "show-details.request" and exists(path):
                made.append((_mode(path.parent), _mode(path)))
            return exists(path)

        with mock.patch.object(Path, "exists", watch):
            # No window takes the request here, so it is removed again after the wait.
            self.assertFalse(ask_running_window(self.state / "show-details.request", wait=0.05, poll=0.01))
        # Before this fix state/ was made by mkdir(parents=True): 775 under this laptop's umask 002.
        self.assertEqual(made[0], (0o700, 0o600))
        self.assertEqual(sorted(self.state.iterdir()), [])

    def test_the_site_check_records_its_results_in_a_private_folder(self):
        import importlib.util
        import io
        import json
        from contextlib import redirect_stdout

        script = Path(__file__).resolve().parents[1] / "scripts" / "check_sites.py"
        spec = importlib.util.spec_from_file_location("check_sites", script)
        assert spec is not None and spec.loader is not None
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        mask = os.umask(0o002)
        self.addCleanup(os.umask, mask)
        # No desktop: no window is in front, nothing opens, and no key is pressed.
        desk = SimpleNamespace(active_window=lambda: None, key=lambda _combo: self.fail("a key was pressed"))
        with mock.patch.object(module, "ROOT", self.state.parent), mock.patch.object(module, "Desktop", lambda: desk), \
                mock.patch.object(module, "open_https", lambda _url, label, *_args, **_kwargs: f"{label} is open."), \
                mock.patch.object(module.sys, "argv", ["check_sites.py", "github"]), redirect_stdout(io.StringIO()):
            self.assertEqual(module.main(), 0)
        (written,) = (self.state / "acceptance").iterdir()
        # Before this fix the folders were made by mkdir(parents=True) and the file by write_text: 775 and 664 under
        # this laptop's umask 002.
        self.assertEqual((_mode(self.state), _mode(self.state / "acceptance"), _mode(written)), (0o700, 0o700, 0o600))
        self.assertEqual(json.loads(written.read_text(encoding="utf-8"))[0]["key"], "github")

    def test_a_screenshot_is_taken_with_a_private_mask_in_a_private_folder(self):
        from voice_os.screen import Screen

        shot = self.state / "debug" / "latest.png"
        with mock.patch("voice_os.screen.subprocess.run") as run:
            Screen.capture(SimpleNamespace(), 5, shot)
        self.assertEqual(run.call_args.kwargs["umask"], 0o077)
        self.assertEqual((_mode(self.state), _mode(self.state / "debug")), (0o700, 0o700))

    def test_an_existing_log_is_never_made_private_by_a_writer_that_did_not_create_it(self):
        from voice_os.audit import AuditLog

        self.state.mkdir(mode=0o755)
        os.chmod(self.state, 0o755)
        log = self.state / "audit.jsonl"
        log.write_text("", encoding="utf-8")
        os.chmod(log, 0o664)
        AuditLog(log).append({"capability": "list_windows", "verified": True})
        self.assertEqual((_mode(self.state), _mode(log)), (0o755, 0o664))
        self.assertIn("list_windows", log.read_text(encoding="utf-8"))


class SetAsideTests(unittest.TestCase):
    """A state file SQLite cannot read is kept for a look later, privately, and an empty one is started."""

    def setUp(self) -> None:
        self.state = Path(tempfile.mkdtemp()) / "state"
        self.state.mkdir(mode=0o700)

    def test_set_aside_moves_the_journal_too_keeps_it_private_and_never_overwrites(self):
        (self.state / "x.sqlite3").write_bytes(b"one")
        (self.state / "x.sqlite3-journal").write_bytes(b"journal")
        os.chmod(self.state / "x.sqlite3", 0o644)
        moment = datetime(2026, 11, 6, 21, 0, tzinfo=timezone.utc)
        first = set_aside(self.state / "x.sqlite3", moment)
        (self.state / "x.sqlite3").write_bytes(b"two")
        second = set_aside(self.state / "x.sqlite3", moment)
        self.assertEqual((first.name, second.name), ("x.sqlite3.corrupt-20261106T210000Z",
                                                     "x.sqlite3.corrupt-20261106T210000Z-2"))
        self.assertEqual((first.read_bytes(), second.read_bytes()), (b"one", b"two"))
        journal = self.state / "x.sqlite3.corrupt-20261106T210000Z-journal"
        self.assertEqual(journal.read_bytes(), b"journal")
        self.assertEqual((_mode(first), _mode(second), _mode(journal)), (0o600, 0o600, 0o600))
        self.assertFalse((self.state / "x.sqlite3-journal").exists())

    def test_a_garbage_task_store_is_set_aside_and_an_empty_one_started(self):
        tasks = self.state / "tasks.sqlite3"
        tasks.write_bytes(b"\x00garbage" * 512)
        store = TaskStore(tasks)
        self.assertIn("set the file aside as tasks.sqlite3.corrupt-", store.problem)
        self.assertEqual(store.count(), 0)
        store.create("t1", "goal", ["open firefox"], [1], "sentence")
        self.assertEqual(TaskStore(tasks).count(), 1)


class SetAsideRetentionTests(unittest.TestCase):
    """S3 2026-11-11 memory/corrupt-copies-kept-forever, critic/C5: copies set aside were only renamed, never deleted,
    so private context, task history and schedules in them stayed on disk without end."""

    DAY = 24 * 3600.0

    def setUp(self) -> None:
        self.state = Path(tempfile.mkdtemp()) / "state"
        self.state.mkdir(mode=0o700)

    def copies(self, name: str) -> list[str]:
        return sorted(path.name for path in self.state.iterdir() if path.name.startswith(f"{name}.corrupt-"))

    def test_a_file_set_aside_day_after_day_keeps_only_the_newest_copies(self):
        base = self.state / "context.sqlite3"
        start = datetime(2026, 1, 1, tzinfo=timezone.utc)
        for day in range(40):
            base.write_bytes(b"private context")
            (self.state / "context.sqlite3-journal").write_bytes(b"journal")
            set_aside(base, start + timedelta(days=day))
        kept = self.copies("context.sqlite3")
        self.assertEqual(kept, ["context.sqlite3.corrupt-20260207T000000Z",
                                "context.sqlite3.corrupt-20260207T000000Z-journal",
                                "context.sqlite3.corrupt-20260208T000000Z",
                                "context.sqlite3.corrupt-20260208T000000Z-journal",
                                "context.sqlite3.corrupt-20260209T000000Z",
                                "context.sqlite3.corrupt-20260209T000000Z-journal"])
        self.assertEqual(SET_ASIDE_KEEP, 3)

    def test_a_copy_older_than_the_retention_is_deleted_with_its_journal_and_others_are_left(self):
        moment = datetime(2026, 11, 1, tzinfo=timezone.utc)
        (self.state / "x.sqlite3").write_bytes(b"one")
        (self.state / "x.sqlite3-wal").write_bytes(b"wal")
        old = set_aside(self.state / "x.sqlite3", moment)
        (self.state / "x.sqlite3").write_bytes(b"live")
        (self.state / "y.sqlite3.corrupt-20200101T000000Z").write_bytes(b"other file's copy")
        self.assertEqual(prune_set_aside(self.state / "x.sqlite3", now=old.stat().st_mtime + SET_ASIDE_SECONDS - 1,
                                         max_age=SET_ASIDE_SECONDS),
                         0)
        self.assertEqual(prune_set_aside(self.state / "x.sqlite3", now=old.stat().st_mtime + SET_ASIDE_SECONDS,
                                         max_age=SET_ASIDE_SECONDS), 2)
        self.assertEqual(self.copies("x.sqlite3"), [])
        self.assertEqual((self.state / "x.sqlite3").read_bytes(), b"live")
        self.assertEqual(self.copies("y.sqlite3"), ["y.sqlite3.corrupt-20200101T000000Z"])

    def test_task_and_schedule_copies_are_never_deleted_by_age_only_beyond_the_newest_three(self):
        """Review 2026-11-11: a damaged task history or schedule file is the only copy of what it held (those stores
        have no time limit), so its copies are kept whatever their age; only the newest SET_ASIDE_KEEP stay."""
        from voice_os.schedules import Clock, ScheduleBook

        for name in ("tasks.sqlite3", "schedules.json"):
            for number in range(4):
                copy = self.state / f"{name}.corrupt-2026010{number + 1}T000000Z"
                copy.write_bytes(b"the only copy")
                stamp = datetime.now(timezone.utc).timestamp() - (90 - number) * self.DAY
                os.utime(copy, (stamp, stamp))
        TaskStore(self.state / "tasks.sqlite3")
        ScheduleBook(self.state / "schedules.json", Clock())
        for name in ("tasks.sqlite3", "schedules.json"):
            self.assertEqual(self.copies(name), [f"{name}.corrupt-2026010{number}T000000Z" for number in (2, 3, 4)])

    def test_the_notices_of_a_set_aside_task_or_schedule_file_say_how_many_copies_are_kept(self):
        from voice_os.schedules import Clock, ScheduleBook

        (self.state / "tasks.sqlite3").write_bytes(b"\x00garbage" * 512)
        (self.state / "schedules.json").write_text("{not json", encoding="utf-8")
        tasks = TaskStore(self.state / "tasks.sqlite3")
        book = ScheduleBook(self.state / "schedules.json", Clock())
        for problem in (tasks.problem, book.problem):
            self.assertTrue(problem.endswith(" I keep the last 3 such copies."), problem)

if __name__ == "__main__":
    unittest.main()
