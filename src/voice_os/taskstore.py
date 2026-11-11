"""Tasks of several steps, kept on disk so a crash or a restart does not lose them.

One SQLite file (state/tasks.sqlite3, mode 600) holds each task's goal, its
ordered steps as you said them (or as a checked plan gave them), each step's
ActionSpec as it was planned (voice_os.contracts; what a resumed task runs),
where it is in the state machine, and for each step whether it was verified.
Spoken replies, page text and dictated words are not stored. On start, tasks
that were running or waiting are marked interrupted; nothing is re-run on its
own. A file SQLite cannot read is set aside as tasks.sqlite3.corrupt-<UTC time>
(voice_os.paths.set_aside) and an empty one started; ``problem`` says so.

Schema 2 (PRAGMA user_version) added the ``specs`` column; a schema 1 file is
migrated in place when it opens, and its tasks keep every row (their steps
have no spec and are planned again, once, if they are resumed).

Schema 3 (Phase 8 M8.2, REQ-P8-004.1) added ``results``: each step's
checkpoint after it ran (StepCheckpoint: its outcome, whether it was
verified, its evidence and what it produced, each kept short). Together with
the step marked running with its spec before it starts, every step is
checkpointed twice. Older files gain the column with no checkpoints.
"""

from __future__ import annotations

import json
import os
import sqlite3
import time
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from types import MappingProxyType
from typing import Any

from voice_os.contracts import ActionSpec, Outcome
from voice_os.paths import open_private, private_dir, set_aside
from voice_os.snapshot import KEEP_CHARS, ContextSnapshot

SCHEMA = 3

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


@dataclass(frozen=True)
class StepCheckpoint:
    """A step after it ran: its outcome (voice_os.contracts.Outcome, from its audit records), whether it was
    verified, its evidence (the records' evidence codes, as the audit log keeps them: a private capability's are
    lengths only) and what it produced (voice_os.snapshot.ContextSnapshot.produced: the window kind, plain title, id
    and address it left). Never the spoken reply, page text or dictated words."""

    outcome: str
    verified: bool
    evidence: str = ""
    produced: Mapping[str, str] = field(default_factory=dict)
    at: float = 0.0

    def __post_init__(self) -> None:
        object.__setattr__(self, "produced", MappingProxyType(dict(self.produced)))

    @staticmethod
    def of(outcome: Outcome, verified: bool, evidence: Iterable[str], after: ContextSnapshot | None,
           at: float | None = None) -> StepCheckpoint:
        said = "; ".join(item for item in evidence if item)
        return StepCheckpoint(outcome.value, verified, said[:KEEP_CHARS], after.produced() if after else {},
                              time.time() if at is None else at)

    def to_json(self) -> dict[str, Any]:
        return {"outcome": self.outcome, "verified": self.verified, "evidence": self.evidence,
                "produced": dict(self.produced), "at": self.at}

    @staticmethod
    def from_json(raw: Any) -> StepCheckpoint | None:
        """A stored checkpoint, or None for one that is not a record of the right shape (it is only shown)."""
        if not isinstance(raw, Mapping):
            return None
        produced = raw.get("produced")
        if (not isinstance(raw.get("outcome"), str) or not isinstance(raw.get("verified"), bool)
                or not isinstance(raw.get("evidence"), str) or not isinstance(produced, Mapping)
                or not all(isinstance(key, str) and isinstance(value, str) for key, value in produced.items())
                or not isinstance(raw.get("at"), (int, float))):
            return None
        return StepCheckpoint(raw["outcome"], raw["verified"], raw["evidence"][:KEEP_CHARS],
                              {key: value[:KEEP_CHARS] for key, value in produced.items()}, float(raw["at"]))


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
    # Each step's ActionSpec as planned; None for a step with none (the actor's own phrase, or a task stored before
    # specs were). Never a model's or a page's: made by the planner and checked against the registry.
    specs: list[ActionSpec | None] = field(default_factory=list)
    # Why a stored spec could not be read back (a damaged or changed row): such a task is not run again.
    unreadable: str = ""
    # Each step's checkpoint after it ran (StepCheckpoint); None for a step that has not run.
    results: list[StepCheckpoint | None] = field(default_factory=list)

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
                    "steps TEXT, step_states TEXT, tiers TEXT, created REAL, updated REAL, screen TEXT, "
                    "specs TEXT NOT NULL DEFAULT '[]', results TEXT NOT NULL DEFAULT '[]')"
                )
                columns = {row[1] for row in db.execute("PRAGMA table_info(tasks)")}
                # Schema 1 had no specs, schema 2 no results: their rows stay, each with empty lists.
                if "specs" not in columns:
                    db.execute("ALTER TABLE tasks ADD COLUMN specs TEXT NOT NULL DEFAULT '[]'")
                if "results" not in columns:
                    db.execute("ALTER TABLE tasks ADD COLUMN results TEXT NOT NULL DEFAULT '[]'")
                # Raised, never lowered: a file a newer Voice OS wrote keeps its own number.
                if int(db.execute("PRAGMA user_version").fetchone()[0]) < SCHEMA:
                    db.execute(f"PRAGMA user_version = {SCHEMA}")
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
                "INSERT OR REPLACE INTO tasks (id, goal, source, status, steps, step_states, tiers, created, updated, "
                "screen, specs, results) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (task.task_id, task.goal, task.source, task.status, json.dumps(task.steps), json.dumps(task.step_states),
                 json.dumps(task.tiers), task.created, task.updated, task.screen,
                 json.dumps([None if spec is None else spec.to_json() for spec in task.specs]),
                 json.dumps([None if result is None else result.to_json() for result in task.results])),
            )
        if self.path is not None:
            db.close()

    def create(self, task_id: str, goal: str, steps: list[str], tiers: list[int], source: str,
               specs: list[ActionSpec | None] | None = None) -> StoredTask:
        now = time.time()
        task = StoredTask(task_id, goal, source, "created", list(steps), ["pending"] * len(steps), list(tiers), now, now,
                          specs=list(specs) if specs is not None else [None] * len(steps),
                          results=[None] * len(steps))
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

    def checkpoint(self, task: StoredTask, index: int, result: StepCheckpoint) -> None:
        """Step ``index``'s checkpoint after it ran, written at once."""
        if len(task.results) < len(task.steps):
            task.results.extend([None] * (len(task.steps) - len(task.results)))
        task.results[index] = result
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
                "SELECT id, goal, source, status, steps, step_states, tiers, created, updated, screen, specs, results "
                "FROM tasks "
                + clause,
                values,
            ).fetchall()
        finally:
            if self.path is not None:
                db.close()
        tasks = []
        for row in rows:
            task = StoredTask(row[0], row[1], row[2], row[3], json.loads(row[4]), json.loads(row[5]),
                              json.loads(row[6]), row[7], row[8], row[9] or "")
            task.specs, task.unreadable = _specs(row[10], len(task.steps))
            task.results = _results(row[11], len(task.steps))
            tasks.append(task)
        return tasks


def _specs(raw: str | None, count: int) -> tuple[list[ActionSpec | None], str]:
    """A row's stored specs, one a step (None for a step without one), and why any could not be read ("")."""
    try:
        stored = json.loads(raw or "[]")
    except ValueError:
        return [None] * count, "its stored steps could not be read"
    if not isinstance(stored, list) or (stored and len(stored) != count):
        return [None] * count, "its stored steps do not match its steps"
    specs: list[ActionSpec | None] = []
    for number, item in enumerate(stored, 1):
        spec = None if item is None else ActionSpec.from_json(item)
        if isinstance(spec, str):
            return [None] * count, f"step {number}'s stored action could not be used: {spec}"
        specs.append(spec)
    return specs or [None] * count, ""


def _results(raw: str | None, count: int) -> list[StepCheckpoint | None]:
    """A row's checkpoints, one a step; a damaged list or entry reads as no checkpoint (they are only shown)."""
    try:
        stored = json.loads(raw or "[]")
    except ValueError:
        stored = []
    if not isinstance(stored, list) or len(stored) != count:
        return [None] * count
    return [StepCheckpoint.from_json(item) for item in stored]
