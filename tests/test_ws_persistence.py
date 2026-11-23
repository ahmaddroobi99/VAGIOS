"""WS06 persistence (the Master Engineering Directive, 2026-11-21): forgetting for real, secrets kept out, damaged and
torn files at start, retention, and a transaction that fails part way.

The actor tests use tests/test_e2e_scenarios.py's ``ScenarioCase`` (sandboxed state, home and config, no process, no
connection, writes outside the sandbox failed, the RFC-01 T6 sentinel); "a restart" is a new actor over the same state
folder. The store tests use the real ``TaskStore`` over a file in a temporary folder. Checked: the raw bytes on disk,
not only what the store says.
"""

from __future__ import annotations

import contextlib
import shutil
import sqlite3
import stat
import tempfile
import time
import unittest
from pathlib import Path
from typing import Any
from unittest import mock

from voice_os import filejournal, taskstore
from voice_os.taskstore import TaskStore

from tests.test_e2e_scenarios import Desk, FileDesk, ScenarioCase, _robotics

GOAL = "open mousepad then open firefox"
# A token-shaped value, built at run time so no key-shaped literal is in the source (scripts/gate.py's secrets check).
TOKEN = "ghp_" + "Zq7" * 12


def _raw(path: Path) -> bytes:
    """The file and SQLite's journal beside it, as bytes."""
    found = b""
    for each in (path, path.with_name(path.name + "-journal"), path.with_name(path.name + "-wal")):
        if each.exists():
            found += each.read_bytes()
    return found


class ForgetTests(ScenarioCase):
    """WS06 forget/deletion: "forget my task history", approved, leaves none of the tasks' words in the file."""

    def test_forgotten_task_history_is_gone_from_the_raw_file(self) -> None:
        actor = self.actor(Desk())
        self.assertTrue(self.say(actor, "open mousepad then open firefox").startswith("Done, 2 steps."))
        store = self.box.state / "tasks.sqlite3"
        self.assertIn(b"open firefox", _raw(store))
        self.assertIn("approve submit", self.say(actor, "forget my task history"))
        self.say(actor, "approve submit")
        self.assertEqual(actor.tasks.count(), 0)
        self.assertNotIn(b"open firefox", _raw(store))
        self.assertNotIn(b"mousepad", _raw(store))
        self.assertEqual(stat.S_IMODE(store.stat().st_mode), 0o600)
        later = self.actor(Desk())  # a restart reads nothing back
        self.assertEqual((later.tasks.count(), later.resume_hint()), (0, ""))


class SecretTests(ScenarioCase):
    """WS06 secrets excluded: a token-shaped value said inside a task of several steps reaches no state file."""

    def test_a_token_said_in_a_task_reaches_no_state_file(self) -> None:
        actor = self.actor(Desk())
        self.say(actor, f"open mousepad then search the web for {TOKEN}")
        for path in sorted(self.box.state.rglob("*")):
            if path.is_file():
                with self.subTest(file=path.name):
                    self.assertNotIn(TOKEN.encode(), path.read_bytes())


class DamagedStoreTests(ScenarioCase):
    """WS06 corruption handling: a task store cut short (a good header, pages missing, as a full disk or a crash in a
    copy leaves it) is set aside privately at the next start and an empty one begun; Voice OS says so once and runs."""

    def test_a_truncated_task_store_is_set_aside_and_said_once(self) -> None:
        actor = self.actor(Desk())
        for _ in range(30):  # enough rows for several pages
            self.say(actor, "open mousepad then open firefox")
        store = self.box.state / "tasks.sqlite3"
        size = store.stat().st_size
        self.assertGreater(size, 8192)
        with open(store, "r+b") as handle:
            handle.truncate(size // 2 // 4096 * 4096 + 100)  # cut part way through a page
        later = self.actor(Desk())
        self.assertIn("I could not read my task history in tasks.sqlite3, so I set the file aside", later.notice)
        aside = [path for path in self.box.state.iterdir() if path.name.startswith("tasks.sqlite3.corrupt-")]
        self.assertEqual(len(aside), 1)
        self.assertEqual(stat.S_IMODE(aside[0].stat().st_mode), 0o600)
        self.assertEqual(later.tasks.count(), 0)
        first = self.say(later, "open mousepad then open firefox")
        self.assertIn("set the file aside", first)  # said with the first reply
        self.assertIn("Done, 2 steps.", first)  # and Voice OS goes on working
        self.assertNotIn("set the file aside", self.say(later, "open mousepad then open firefox"))  # said once
        self.assertEqual(later.tasks.count(), 2)


class TornJournalTests(ScenarioCase):
    """WS06 crash consistency of the file journal: a last line cut in half (a crash or a full disk while it was
    written) never stops "put everything back" from putting every moved file back exactly."""

    def test_a_torn_last_journal_line_still_lets_every_file_be_put_back(self) -> None:
        made = _robotics(self.box.home)
        identity = {path: (path.stat().st_ino, path.read_bytes()) for path in made.values()}
        desk = FileDesk()
        desk.add("voice-os voice-os", "Voice OS")
        first = self.actor(desk)
        self.say(first, "organize my robotics notes")
        self.assertTrue(self.say(first, "approve").startswith("Moved 3 files"))
        [journal] = filejournal.batches(self.box.state / "fileops")
        lines = journal.read_bytes().splitlines(keepends=True)
        journal.write_bytes(b"".join(lines[:-1]) + lines[-1][: len(lines[-1]) // 2])  # the last line torn
        later = self.actor(desk)  # Voice OS started again
        asked = self.say(later, "put everything back")
        self.assertTrue(asked.startswith("Say approve to put 3 files back"), asked)
        self.assertTrue(self.say(later, "approve").startswith("Put 3 files back"))
        self.assertEqual({path: (path.stat().st_ino, path.read_bytes()) for path in made.values()}, identity)


class RetentionTests(unittest.TestCase):
    """WS06 retention: the task store keeps the newest KEEP_TASKS tasks, with their budgets and confirmations, and
    deletes the rest as a new one is made."""

    def test_only_the_newest_tasks_are_kept_with_their_budgets(self) -> None:
        folder = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, folder, True)
        store = TaskStore(folder / "tasks.sqlite3")
        clock = [1000.0]
        with mock.patch.object(taskstore.time, "time", lambda: clock[0]):
            for number in range(taskstore.KEEP_TASKS + 5):
                clock[0] += 1
                store.create(f"task-{number:03d}", f"goal {number}", ["open mousepad"], [1], "sentence")
                store.set_budget(f"task-{number:03d}", taskstore.Budget(3, 60.0))
        ids = store.ids()
        self.assertEqual(len(ids), taskstore.KEEP_TASKS)
        self.assertEqual(ids[0], "task-005")
        self.assertEqual(ids[-1], f"task-{taskstore.KEEP_TASKS + 4:03d}")
        self.assertIsNone(store.budget("task-000"))
        raw = _raw(folder / "tasks.sqlite3")
        self.assertNotIn(b"goal 0\"", raw)
        self.assertNotIn(b"task-000", raw)


class SecureDeleteTests(unittest.TestCase):
    """WS06 O-4 (docs/verification/2026-11-21/WS_GAP_MAP.md): the task store relied on the SQLite build for scrubbing
    deleted rows. Here every connection starts as on a build compiled without SQLITE_SECURE_DELETE (the pragma reads
    0), as this machine's 3.46.1 (compiled with it) would not show; the store turns it on for its own connections, as
    the context store does, so a forgotten goal leaves no bytes in the file."""

    def setUp(self) -> None:
        folder = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, folder, True)
        self.path = folder / "tasks.sqlite3"
        real = sqlite3.connect

        def connect(*args: Any, **kwargs: Any) -> sqlite3.Connection:
            db = real(*args, **kwargs)
            db.execute("PRAGMA secure_delete=OFF")  # as a build without SQLITE_SECURE_DELETE starts
            return db

        patcher = mock.patch.object(sqlite3, "connect", connect)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_the_store_turns_secure_delete_on_for_its_connections(self) -> None:
        on_file = TaskStore(self.path)._connect()
        self.addCleanup(on_file.close)
        self.assertEqual(on_file.execute("PRAGMA secure_delete").fetchone()[0], 1)
        in_memory = TaskStore(None)._connect()
        self.assertEqual(in_memory.execute("PRAGMA secure_delete").fetchone()[0], 1)

    def test_a_forgotten_goal_leaves_no_bytes_where_the_build_would_keep_them(self) -> None:
        store = TaskStore(self.path)
        store.create("t0", "goal kalman filter notes", ["open the kalman notes"], [1], "sentence")
        store.create("t1", "goal other", ["open mousepad"], [1], "sentence")
        self.assertIn(b"kalman filter notes", _raw(self.path))
        self.assertEqual(store.forget(["t0"]), 1)
        self.assertEqual(store.ids(), ["t1"])
        self.assertNotIn(b"kalman", _raw(self.path))


class _Failing:
    """A connection whose ``executemany`` fails on one statement, after the transaction's earlier ones succeeded."""

    def __init__(self, real: sqlite3.Connection, fail_on: str) -> None:
        self._real = real
        self._fail_on = fail_on

    def executemany(self, sql: str, rows: Any) -> Any:
        if self._fail_on in sql:
            raise sqlite3.OperationalError("disk I/O error")
        return self._real.executemany(sql, rows)

    def __getattr__(self, name: str) -> Any:
        return getattr(self._real, name)


class TransactionTests(unittest.TestCase):
    """WS06 transactional updates: a forget whose third statement fails leaves every row it had deleted in its first
    (one transaction, rolled back), and the store is usable after."""

    def test_a_forget_that_fails_part_way_deletes_nothing(self) -> None:
        folder = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, folder, True)
        path = folder / "tasks.sqlite3"
        store = TaskStore(path)
        for number in range(3):
            store.create(f"t{number}", f"goal {number}", ["open mousepad"], [1], "sentence")
            store.set_budget(f"t{number}", taskstore.Budget(3, 60.0))
        real = store._connect

        def failing() -> Any:
            return _Failing(real(), "DELETE FROM budgets")

        with mock.patch.object(store, "_connect", failing), self.assertRaises(sqlite3.OperationalError):
            store.forget(["t0", "t1"])
        self.assertEqual(store.ids(), ["t0", "t1", "t2"])
        self.assertIsNotNone(store.budget("t0"))
        self.assertEqual(TaskStore(path).ids(), ["t0", "t1", "t2"])  # as a restart reads it
        self.assertEqual(store.forget(["t0"]), 1)
        self.assertEqual(store.ids(), ["t1", "t2"])


class MigrationTests(unittest.TestCase):
    """WS06 SQLite migrations: a schema-1 memory file whose migration is cut short by a disk error part way (after the
    table was renamed and the new one made) is left exactly at schema 1 with its rows (one transaction, rolled back),
    the session goes on without it, and the next start migrates it whole."""

    def test_a_migration_cut_short_leaves_the_old_file_and_the_next_start_migrates_it(self) -> None:
        from voice_os import contextstore
        from voice_os.contextstore import ContextStore

        folder = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, folder, True)
        state = folder / "state"
        state.mkdir(mode=0o700)
        path = state / "context.sqlite3"
        now = time.time()
        with contextlib.closing(sqlite3.connect(path)) as db, db:
            db.execute("CREATE TABLE items (item TEXT PRIMARY KEY, task TEXT NOT NULL, value TEXT NOT NULL, "
                       "created REAL NOT NULL, updated REAL NOT NULL, expires REAL NOT NULL)")
            db.execute("INSERT INTO items VALUES ('page', '', '{\"opened_page\": {\"title\": \"Legacy page\", "
                       "\"url\": \"https://example.org/legacy\"}}', 1, ?, ?)", (now, now + 600))
            db.execute("PRAGMA user_version = 1")

        def cut_short(*_arguments: object) -> str:
            raise sqlite3.OperationalError("disk I/O error")

        with mock.patch.object(contextstore, "_legacy_scope", cut_short):
            broken = ContextStore(path, roots=lambda: ())
        self.assertEqual(broken.restore({}), 0)  # nothing half-migrated is used
        with contextlib.closing(sqlite3.connect(path)) as db:
            self.assertEqual(db.execute("PRAGMA user_version").fetchone()[0], 1)
            self.assertEqual({row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type = 'table'")},
                             {"items"})
            self.assertEqual([row[0] for row in db.execute("SELECT item FROM items")], ["page"])
        self.assertEqual([path.name for path in state.iterdir() if ".corrupt-" in path.name], [])  # not set aside

        later = ContextStore(path, roots=lambda: ())  # the next start, with the disk well again
        self.assertEqual(later.restore({}), 1)
        self.assertEqual(later.entries["page"].scope, "session:legacy")
        with contextlib.closing(sqlite3.connect(path)) as db:
            self.assertEqual(db.execute("PRAGMA user_version").fetchone()[0], contextstore.SCHEMA)
