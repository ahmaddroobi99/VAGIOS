"""Tasks of several steps, kept on disk so a crash or a restart does not lose them.

One SQLite file (state/tasks.sqlite3, mode 600) holds each task's goal, its
ordered steps as you said them (or as a checked plan gave them), where it is
in the state machine, and for each step whether it was verified. Spoken
replies, page text and dictated words are not stored. On start, tasks that
were running or waiting are marked interrupted; nothing is re-run on its own.
A file SQLite cannot read is set aside as tasks.sqlite3.corrupt-<UTC time>
(voice_os.paths.set_aside) and an empty one started; ``problem`` says so.
"""

from __future__ import annotations

import json
import os
import sqlite3
import time
from dataclasses import dataclass
from pathlib import Path

from voice_os.paths import open_private, private_dir, set_aside

# The task state machine. "interrupted" is set at start for tasks a crash or exit left open.
STATUSES = (
    "created", "planned", "awaiting_approval", "running", "verifying",
    "completed", "failed", "cancelled", "interrupted",
)
OPEN = frozenset({"created", "planned", "awaiting_approval", "running", "verifying"})
# Kept on disk; older finished tasks are deleted when a new one starts.
KEEP_TASKS = 200
# A step's own states: not started, started (may have happened), verified, failed, skipped.
STEP_STATES = ("pending", "running", "verified", "failed", "skipped")


@dataclass
class StoredTask:
    task_id: str
    goal: str
    source: str
    status: str
    steps: list[str]
    step_states: list[str]
    tiers: list[int]
    created: float
    updated: float
    # What was in front when the task last moved: the window's kind and title.
    screen: str = ""

    def next_index(self) -> int:
        """The first step that is not verified or skipped; len(steps) when all are."""
        for index, state in enumerate(self.step_states):
            if state not in {"verified", "skipped"}:
                return index
        return len(self.steps)


class TaskStore:
    def __init__(self, path: Path | None) -> None:
        self.path = path
        self._memory: sqlite3.Connection | None = None
        # Said once by the actor: the file could not be read, so it was set aside and an empty one started.
        self.problem = ""
        if path is not None:
            # Made 600 before SQLite opens it (SQLite would make it 644); its journal takes the same mode.
            os.close(open_private(path, os.O_WRONLY))
        try:
            self._create()
        except sqlite3.OperationalError:
            # Locked or not openable is not damage: the error stands, as before.
            raise
        except sqlite3.DatabaseError:
            if path is None:
                raise
            # A file SQLite cannot read (not a database, or damaged pages): kept as <name>.corrupt-<UTC time>.
            aside = set_aside(path)
            self.problem = (f"I could not read my task history in {path.name}, so I set the file aside as {aside.name} "
                            "and started an empty one.")
            os.close(open_private(path, os.O_WRONLY))
            self._create()
        if path is not None:
            try:
                os.chmod(path, 0o600)
            except OSError:
                pass

    def _create(self) -> None:
        """The table, after SQLite's own check of the file (PRAGMA quick_check) finds it whole."""
        db = self._connect()
        try:
            checked = db.execute("PRAGMA quick_check").fetchone()
            if not checked or checked[0] != "ok":
                raise sqlite3.DatabaseError(f"quick_check: {checked}")
            with db:
                db.execute(
                    "CREATE TABLE IF NOT EXISTS tasks (id TEXT PRIMARY KEY, goal TEXT, source TEXT, status TEXT, "
                    "steps TEXT, step_states TEXT, tiers TEXT, created REAL, updated REAL, screen TEXT)"
                )
        finally:
            if self.path is not None:
                db.close()

    def _connect(self) -> sqlite3.Connection:
        if self.path is None:
            if self._memory is None:
                self._memory = sqlite3.connect(":memory:", check_same_thread=False)
            return self._memory
        private_dir(self.path.parent)
        return sqlite3.connect(self.path, timeout=5)

    def _save(self, task: StoredTask) -> None:
        task.updated = time.time()
        db = self._connect()
        with db:
            db.execute(
                "INSERT OR REPLACE INTO tasks VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (task.task_id, task.goal, task.source, task.status, json.dumps(task.steps), json.dumps(task.step_states),
                 json.dumps(task.tiers), task.created, task.updated, task.screen),
            )
        if self.path is not None:
            db.close()

    def create(self, task_id: str, goal: str, steps: list[str], tiers: list[int], source: str) -> StoredTask:
        now = time.time()
        task = StoredTask(task_id, goal, source, "created", list(steps), ["pending"] * len(steps), list(tiers), now, now)
        self._save(task)
        self._trim()
        return task

    def move(self, task: StoredTask, status: str, screen: str | None = None) -> None:
        if status not in STATUSES:
            raise ValueError(status)
        task.status = status
        if screen is not None:
            task.screen = screen
        self._save(task)

    def mark_step(self, task: StoredTask, index: int, state: str) -> None:
        if state not in STEP_STATES:
            raise ValueError(state)
        task.step_states[index] = state
        self._save(task)

    def get(self, task_id: str) -> StoredTask | None:
        return next((task for task in self._rows("WHERE id = ?", (task_id,))), None)

    def recent(self, limit: int = 5) -> list[StoredTask]:
        return self._rows("ORDER BY updated DESC LIMIT ?", (limit,))

    def resumable(self) -> StoredTask | None:
        """The newest task that stopped part way: interrupted, failed or waiting, with steps left.

        A round of an autopilot plan (id "<plan>-<n>") that a later round of the same plan came after is not one: the
        plan went on past it, tried it again or replanned it, so resuming it would run again what the plan ran since.
        """
        for task in self._rows("WHERE status IN ('interrupted', 'failed', 'awaiting_approval') ORDER BY updated DESC LIMIT 10", ()):
            if task.next_index() < len(task.steps) and not self._passed(task):
                return task
        return None

    def _passed(self, task: StoredTask) -> bool:
        """True for an autopilot round that a later round of its plan came after."""
        plan, _dash, number = task.task_id.rpartition("-")
        if task.source != "autopilot" or not plan or not number.isdigit():
            return False
        prefix = f"{plan}-"
        later = self._rows("WHERE source = 'autopilot' AND substr(id, 1, ?) = ?", (len(prefix), prefix))
        return any(other.task_id[len(prefix):].isdigit() and int(other.task_id[len(prefix):]) > int(number)
                   for other in later)

    def interrupt_open(self) -> int:
        """At start: tasks left running or waiting by an exit or crash become interrupted. Returns how many."""
        db = self._connect()
        with db:
            cursor = db.execute(
                f"UPDATE tasks SET status = 'interrupted', updated = ? WHERE status IN ({', '.join('?' * len(OPEN))})",
                (time.time(), *sorted(OPEN)),
            )
            count = cursor.rowcount
        if self.path is not None:
            db.close()
        return int(count)

    def forget(self) -> int:
        """Delete every stored task. The audit log is separate and kept."""
        db = self._connect()
        with db:
            count = db.execute("DELETE FROM tasks").rowcount
        if self.path is not None:
            db.close()
        return int(count)

    def count(self) -> int:
        db = self._connect()
        number = int(db.execute("SELECT COUNT(*) FROM tasks").fetchone()[0])
        if self.path is not None:
            db.close()
        return number

    def _trim(self) -> None:
        db = self._connect()
        with db:
            db.execute(
                "DELETE FROM tasks WHERE id NOT IN (SELECT id FROM tasks ORDER BY updated DESC LIMIT ?)",
                (KEEP_TASKS,),
            )
        if self.path is not None:
            db.close()

    def _rows(self, clause: str, values: tuple[object, ...]) -> list[StoredTask]:
        db = self._connect()
        try:
            rows = db.execute(
                "SELECT id, goal, source, status, steps, step_states, tiers, created, updated, screen FROM tasks " + clause,
                values,
            ).fetchall()
        finally:
            if self.path is not None:
                db.close()
        return [
            StoredTask(row[0], row[1], row[2], row[3], json.loads(row[4]), json.loads(row[5]), json.loads(row[6]),
                       row[7], row[8], row[9] or "")
            for row in rows
        ]
