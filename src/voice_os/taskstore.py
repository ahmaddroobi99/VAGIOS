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

Schema 4 (Phase 11, voice_os.longtask) added two tables: ``budgets``, a
long task's step and time budget and what it used, and ``confirmations``,
one row a confirmed step (its capability, its spec's digest, how it was
confirmed and when: by its own check, or found done by a check after a
restart). They are made with CREATE TABLE IF NOT EXISTS whatever number the
file has (a file of schema 2 or 3 gains them empty), hold no spoken replies,
page text or dictated words, and go with their task when it is trimmed or
forgotten; rows whose task is gone are deleted when the file opens.

Every write of a stored task is checked against the lifecycle tables (voice_os.lifecycle_states: TASK_TRANSITIONS for
its status, STEP_TRANSITIONS for each step's state, picked with level_of) in the transaction that writes it: BEGIN
IMMEDIATE, the stored row read, the move checked from the row's own state (never the caller's copy), then UPDATE ...
WHERE id = ? AND status = ? AND step_states = ? with its row count verified. A move out of interrupted or failed, other
than to cancelled, is a resume and is allowed only inside ``resuming`` (voice_os.longtask.LongTasks.go_on). Writing
the state a row already has is no move: allowed from every state, and the row's other fields are written as given. A
refused write writes nothing, leaves the caller's object as it was, is logged on stderr ("taskstore: refused ...") and
kept in ``refusals``, and raises TransitionRefused (a ValueError, as a status that is no status always raised); no
caller catches it, so nothing more of that task runs (docs/gios/phase-b/EXECUTION_STATE_MACHINE.md section 7).
"""

from __future__ import annotations

import json
import os
import sqlite3
import sys
import threading
import time
from collections import Counter
from collections.abc import Iterable, Iterator, Mapping
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path
from types import MappingProxyType
from typing import Any

from voice_os import lifecycle_states
from voice_os.contracts import ActionSpec, Outcome
from voice_os.paths import SET_ASIDE_KEEP, open_private, private_dir, prune_set_aside, set_aside
from voice_os.sessiononly import session_copy
from voice_os.recovery import FAILURES
from voice_os.snapshot import KEEP_CHARS, ContextSnapshot

SCHEMA = 4

# The task state machine: the stored words of voice_os.lifecycle_states.STORED_TASK, unchanged on disk. "interrupted"
# is set at start for tasks a crash or exit left open (the live ones, OPEN); RESUMABLE are those "resume the task" offers.
STATUSES = tuple(lifecycle_states.STORED_TASK)
OPEN = frozenset(lifecycle_states.names(lifecycle_states.STORED_TASK, lifecycle_states.LIVE))
RESUMABLE = lifecycle_states.names(lifecycle_states.STORED_TASK, lifecycle_states.RESUMABLE)
# Kept on disk; older finished tasks are deleted when a new one starts.
KEEP_TASKS = 200
# A step's own states: not started, started (may have happened), verified, failed, skipped.
STEP_STATES = tuple(lifecycle_states.STORED_STEP)
# How a confirmation's step was confirmed: its own check passed when it ran, or, after a restart cut it off, a check of
# its effect found it had happened (voice_os.longtask), so it was not run again.
CONFIRMED = ("verified", "found")
# The levels the task store's writes are checked at: its own vocabularies' (lifecycle_states.level_of).
TASK_LEVEL = lifecycle_states.level_of(lifecycle_states.STORED_TASK)
STEP_LEVEL = lifecycle_states.level_of(lifecycle_states.STORED_STEP)
# What interrupt_open moves at start: the open statuses the task table lets become interrupted (all of OPEN today).
INTERRUPTIBLE = frozenset(name for name in OPEN if lifecycle_states.can_move(
    TASK_LEVEL, lifecycle_states.STORED_TASK[name], lifecycle_states.State.INTERRUPTED))
# Why a write was refused (Refusal.reason): a fixed set, never words a task or a step said.
NOT_ALLOWED = "the lifecycle table does not allow this move"
NOT_A_RESUME = "only an approved resume moves a task or step out of interrupted or failed"
UNKNOWN = "the stored state is not one this Voice OS knows"
CHANGED = "the stored row changed while it was written"
STORED = "a task with this id is already stored"
STEPS_CHANGED = "a settled task's steps cannot change"
# The stored statuses no move leaves but a resume out of failed (lifecycle_states.SETTLED): their steps are kept as
# they are, one state a step.
SETTLED = frozenset(lifecycle_states.names(lifecycle_states.STORED_TASK, lifecycle_states.SETTLED))
# Refusals kept in memory (TaskStore.refusals), newest last.
KEEP_REFUSALS = 20


@dataclass(frozen=True)
class Refusal:
    """A write the task store refused: the task, the level (TASK_LEVEL or STEP_LEVEL), the stored word it would have
    moved from and to, why (one of the reasons above) and, for a step, its index (-1 for the task itself)."""

    task_id: str
    level: lifecycle_states.Level
    from_state: str
    to_state: str
    reason: str
    index: int = -1

    def line(self) -> str:
        what = f"task {self.task_id}" if self.index < 0 else f"step {self.index + 1} of task {self.task_id}"
        return f"refused {what}: {self.from_state} -> {self.to_state} ({self.level} level): {self.reason}"


class TransitionRefused(ValueError):
    """Raised for a refused write; ``refusal`` says which and why. Nothing was written."""

    def __init__(self, refusal: Refusal) -> None:
        super().__init__(refusal.line())
        self.refusal = refusal


@dataclass(frozen=True)
class Budget:
    """A long task's limits (voice_os.longtask) and what it has used of them. A budget only stops work: it never
    approves a step, and every step still asks its own approval when it runs."""

    steps: int
    seconds: float
    used_steps: int = 0
    used_seconds: float = 0.0
    # Why it stopped the task ("" while some is left).
    stopped: str = ""


@dataclass(frozen=True)
class Confirmation:
    """One confirmed step of a task (voice_os.longtask), written before the next step starts; its data checkpoint is
    the task's StepCheckpoint for that step."""

    index: int
    capability: str
    digest: str
    how: str
    at: float


@dataclass(frozen=True)
class StepCheckpoint:
    """A step after it ran: its outcome (voice_os.contracts.Outcome, from its audit records), whether it was
    verified, its evidence (the records' evidence codes, as the audit log keeps them: a private capability's are
    lengths only) and what it produced (voice_os.snapshot.ContextSnapshot.produced: the window kind, plain title, id
    and address it left). Never the spoken reply, page text or dictated words. ``failure``: the failure class of a
    step that did not succeed (voice_os.recovery.FAILURES, Phase 8 M8.3), "" for one that did or for a checkpoint
    written before classes were kept; it is a name from that fixed set, never words the step said."""

    outcome: str
    verified: bool
    evidence: str = ""
    produced: Mapping[str, str] = field(default_factory=dict)
    at: float = 0.0
    failure: str = ""

    def __post_init__(self) -> None:
        object.__setattr__(self, "produced", MappingProxyType(dict(self.produced)))

    @staticmethod
    def of(outcome: Outcome, verified: bool, evidence: Iterable[str], after: ContextSnapshot | None,
           at: float | None = None, failure: str = "") -> StepCheckpoint:
        said = "; ".join(item for item in evidence if item)
        return StepCheckpoint(outcome.value, verified, said[:KEEP_CHARS], after.produced() if after else {},
                              time.time() if at is None else at, failure)

    def to_json(self) -> dict[str, Any]:
        kept = {"outcome": self.outcome, "verified": self.verified, "evidence": self.evidence,
                "produced": dict(self.produced), "at": self.at}
        return {**kept, "failure": self.failure} if self.failure else kept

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
        # A class this Voice OS does not know (a changed row, a newer version) is not said.
        failure = raw.get("failure", "")
        return StepCheckpoint(raw["outcome"], raw["verified"], raw["evidence"][:KEEP_CHARS],
                              {key: value[:KEEP_CHARS] for key, value in produced.items()}, float(raw["at"]),
                              failure if isinstance(failure, str) and failure in FAILURES else "")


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
    """``persist`` False (read-only and dry-run mode, voice_os.policy.persists): the file at ``path`` is read into
    memory once (voice_os.sessiononly.session_copy) and never written, made, set aside or pruned; tasks then live in
    memory for the session, as with no ``path``."""

    def __init__(self, path: Path | None, *, persist: bool = True) -> None:
        self.path = path if persist else None
        self._memory: sqlite3.Connection | None = None
        # One write transaction at a time from this object (the in-memory store shares one connection).
        self._lock = threading.RLock()
        # Task ids a resume is going on with (resuming), with how many blocks hold each.
        self._resumes: Counter[str] = Counter()
        # The latest refused writes (Refusal), newest last; each was logged on stderr too.
        self.refusals: list[Refusal] = []
        # Said once by the actor: the file could not be read, so it was set aside and an empty one started.
        self.problem = ""
        if path is not None and not persist:
            self._memory, why = session_copy(path)
            if why:
                self.problem = (f"I could not read my task history in {path.name} ({why}). This session changes no "
                                "files, so I left it as it is and keep tasks in memory only.")
        path = self.path
        if path is not None:
            # Copies of a damaged file set aside earlier: the newest paths.SET_ASIDE_KEEP, whatever their age.
            prune_set_aside(path)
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
                            f"and started an empty one. I keep the last {SET_ASIDE_KEEP} such copies.")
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
                db.execute(
                    "CREATE TABLE IF NOT EXISTS budgets (task_id TEXT PRIMARY KEY, steps INTEGER, seconds REAL, "
                    "used_steps INTEGER NOT NULL DEFAULT 0, used_seconds REAL NOT NULL DEFAULT 0, "
                    "stopped TEXT NOT NULL DEFAULT '')"
                )
                db.execute(
                    "CREATE TABLE IF NOT EXISTS confirmations (task_id TEXT, idx INTEGER, capability TEXT, digest TEXT, "
                    "how TEXT, at REAL, PRIMARY KEY (task_id, idx))"
                )
                # Rows whose task is gone (an older Voice OS's forget knows only the tasks table) go now.
                db.execute("DELETE FROM budgets WHERE task_id NOT IN (SELECT id FROM tasks)")
                db.execute("DELETE FROM confirmations WHERE task_id NOT IN (SELECT id FROM tasks)")
                # Raised, never lowered: a file a newer Voice OS wrote keeps its own number.
                if int(db.execute("PRAGMA user_version").fetchone()[0]) < SCHEMA:
                    db.execute(f"PRAGMA user_version = {SCHEMA}")
        finally:
            if self.path is not None:
                db.close()

    def _connect(self) -> sqlite3.Connection:
        # Per connection, as voice_os.contextstore does: a deleted row's bytes (a forgotten goal) are overwritten with
        # zeros in the file, also where SQLite was built without SQLITE_SECURE_DELETE (WS06 O-4).
        if self.path is None:
            if self._memory is None:
                self._memory = sqlite3.connect(":memory:", check_same_thread=False)
                self._memory.execute("PRAGMA secure_delete=ON")
            return self._memory
        private_dir(self.path.parent)
        db = sqlite3.connect(self.path, timeout=5)
        db.execute("PRAGMA secure_delete=ON")  # reads nothing from the file: a damaged one fails later, as before
        return db

    @contextmanager
    def _transaction(self) -> Iterator[sqlite3.Connection]:
        """One write transaction (BEGIN IMMEDIATE: the file's write lock is taken before anything is read, so what is
        read and checked is what is written over); committed when the block ends, rolled back if it raises."""
        with self._lock:
            db = self._connect()
            try:
                db.execute("BEGIN IMMEDIATE")
                try:
                    yield db
                except BaseException:
                    db.rollback()
                    raise
                db.commit()
            finally:
                if self.path is not None:
                    db.close()

    @contextmanager
    def resuming(self, task_id: str) -> Iterator[None]:
        """While the block runs, task ``task_id`` may move out of interrupted or failed (lifecycle_states.RESUME_FROM):
        "resume the task" or "retry the failed step" was approved after orchestrator.resumable checked it again."""
        with self._lock:
            self._resumes[task_id] += 1
        try:
            yield
        finally:
            with self._lock:
                self._resumes[task_id] -= 1
                if self._resumes[task_id] <= 0:
                    del self._resumes[task_id]

    def _refuse(self, refusal: Refusal) -> TransitionRefused:
        """Log and keep a refusal; the exception to raise. The line holds the task's id and stored words only."""
        self.refusals = [*self.refusals, refusal][-KEEP_REFUSALS:]
        print(f"taskstore: {refusal.line()}", file=sys.stderr, flush=True)
        return TransitionRefused(refusal)

    def _check(self, task_id: str, level: lifecycle_states.Level, before: str, after: str,
               index: int = -1) -> Refusal | None:
        """Why the stored word ``before`` may not become ``after`` at ``level``; None when it may (or is the same)."""
        if before == after:
            return None
        table = lifecycle_states.STORED_TASK if level == TASK_LEVEL else lifecycle_states.STORED_STEP
        if before not in table or after not in table:
            return Refusal(task_id, level, before, after, UNKNOWN, index)
        old, new = table[before], table[after]
        if not lifecycle_states.can_move(level, old, new):
            return Refusal(task_id, level, before, after, NOT_ALLOWED, index)
        if (old in lifecycle_states.RESUME_FROM and new is not lifecycle_states.State.CANCELLED
                and not self._resumes[task_id]):
            return Refusal(task_id, level, before, after, NOT_A_RESUME, index)
        return None

    def _write_task(self, task: StoredTask, status: str | None = None, screen: str | None = None,
                    step: tuple[int, str] | None = None, results: list[StepCheckpoint | None] | None = None) -> None:
        """Write ``task`` with these changes, checked against its stored row in the same transaction. Only when it
        is written is ``task`` changed; a refusal leaves it and the row as they were."""
        status = task.status if status is None else status
        states = list(task.step_states)
        if step is not None:
            states[step[0]] = step[1]
        results = task.results if results is None else results
        screen = task.screen if screen is None else screen
        now = time.time()
        values = (task.goal, task.source, status, json.dumps(task.steps), json.dumps(states), json.dumps(task.tiers),
                  task.created, now, screen, json.dumps([None if spec is None else spec.to_json() for spec in task.specs]),
                  json.dumps([None if result is None else result.to_json() for result in results]))
        refusal = None
        with self._transaction() as db:
            row = db.execute("SELECT status, step_states FROM tasks WHERE id = ?", (task.task_id,)).fetchone()
            if row is None:
                # No stored row (forgotten while it ran): no state to move from, so it is stored again, as before.
                db.execute("INSERT INTO tasks (goal, source, status, steps, step_states, tiers, created, updated, "
                           "screen, specs, results, id) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                           (*values, task.task_id))
            else:
                stored_status, stored_states = str(row[0]), str(row[1])
                refusal = self._check(task.task_id, TASK_LEVEL, stored_status, status)
                before = _states(stored_states)
                settled = stored_status in SETTLED
                if refusal is None and settled and len(before) != len(states):
                    # Steps added to or dropped from a finished task: they could not be checked one for one.
                    refusal = Refusal(task.task_id, TASK_LEVEL, stored_status, status, STEPS_CHANGED)
                elif refusal is None:
                    # One for one on a settled row (equal lengths, checked above); an open row's new steps start
                    # pending and are checked when they move.
                    for index, (old, new) in enumerate(zip(before, states, strict=settled)):
                        refusal = refusal or self._check(task.task_id, STEP_LEVEL, old, new, index)
                if refusal is None:
                    cursor = db.execute(
                        "UPDATE tasks SET goal = ?, source = ?, status = ?, steps = ?, step_states = ?, tiers = ?, "
                        "created = ?, updated = ?, screen = ?, specs = ?, results = ? "
                        "WHERE id = ? AND status = ? AND step_states = ?",
                        (*values, task.task_id, stored_status, stored_states))
                    if cursor.rowcount != 1:
                        # Defensive only (belt and braces): BEGIN IMMEDIATE already holds the write lock between the
                        # read above and this UPDATE, so no test can reach this branch.
                        refusal = Refusal(task.task_id, TASK_LEVEL, stored_status, status, CHANGED)
        if refusal is not None:
            raise self._refuse(refusal)
        task.status, task.step_states, task.results, task.screen, task.updated = status, states, results, screen, now

    def create(self, task_id: str, goal: str, steps: list[str], tiers: list[int], source: str,
               specs: list[ActionSpec | None] | None = None) -> StoredTask:
        """A new task, stored as created. An id already stored is refused: replacing it would undo its history."""
        now = time.time()
        task = StoredTask(task_id, goal, source, "created", list(steps), ["pending"] * len(steps), list(tiers), now, now,
                          specs=list(specs) if specs is not None else [None] * len(steps),
                          results=[None] * len(steps))
        refusal = None
        with self._transaction() as db:
            row = db.execute("SELECT status FROM tasks WHERE id = ?", (task_id,)).fetchone()
            if row is not None:
                refusal = Refusal(task_id, TASK_LEVEL, str(row[0]), "created", STORED)
            else:
                db.execute(
                    "INSERT INTO tasks (id, goal, source, status, steps, step_states, tiers, created, updated, screen, "
                    "specs, results) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (task_id, goal, source, task.status, json.dumps(task.steps), json.dumps(task.step_states),
                     json.dumps(task.tiers), now, now, task.screen,
                     json.dumps([None if spec is None else spec.to_json() for spec in task.specs]),
                     json.dumps([None] * len(steps))))
        if refusal is not None:
            raise self._refuse(refusal)
        self._trim()
        return task

    def move(self, task: StoredTask, status: str, screen: str | None = None) -> None:
        """The task's status becomes ``status`` (checked against its stored row; TransitionRefused if not allowed)."""
        if status not in STATUSES:
            raise ValueError(status)
        self._write_task(task, status=status, screen=screen)

    def mark_step(self, task: StoredTask, index: int, state: str) -> None:
        """Step ``index``'s state becomes ``state`` (checked against its stored row; TransitionRefused if not)."""
        if state not in STEP_STATES:
            raise ValueError(state)
        self._write_task(task, step=(index, state))

    def set_budget(self, task_id: str, budget: Budget) -> None:
        self._write("INSERT OR REPLACE INTO budgets (task_id, steps, seconds, used_steps, used_seconds, stopped) "
                    "VALUES (?, ?, ?, ?, ?, ?)",
                    (task_id, budget.steps, budget.seconds, budget.used_steps, budget.used_seconds, budget.stopped))

    def budget(self, task_id: str) -> Budget | None:
        """A long task's budget; None for a task that has none."""
        row = self._one("SELECT steps, seconds, used_steps, used_seconds, stopped FROM budgets WHERE task_id = ?",
                        (task_id,))
        return None if row is None else Budget(int(row[0]), float(row[1]), int(row[2]), float(row[3]), str(row[4]))

    def confirm(self, task_id: str, point: Confirmation) -> None:
        if point.how not in CONFIRMED:
            raise ValueError(point.how)
        self._write("INSERT OR REPLACE INTO confirmations (task_id, idx, capability, digest, how, at) "
                    "VALUES (?, ?, ?, ?, ?, ?)",
                    (task_id, point.index, point.capability, point.digest, point.how, point.at))

    def confirmations(self, task_id: str) -> list[Confirmation]:
        db = self._connect()
        try:
            rows = db.execute("SELECT idx, capability, digest, how, at FROM confirmations WHERE task_id = ? ORDER BY idx",
                              (task_id,)).fetchall()
        finally:
            if self.path is not None:
                db.close()
        return [Confirmation(int(row[0]), str(row[1]), str(row[2]), str(row[3]), float(row[4])) for row in rows]

    def _write(self, sql: str, values: tuple[object, ...]) -> None:
        with self._transaction() as db:
            db.execute(sql, values)

    def _one(self, sql: str, values: tuple[object, ...]) -> tuple[Any, ...] | None:
        db = self._connect()
        try:
            row = db.execute(sql, values).fetchone()
        finally:
            if self.path is not None:
                db.close()
        return None if row is None else tuple(row)

    def checkpoint(self, task: StoredTask, index: int, result: StepCheckpoint) -> None:
        """Step ``index``'s checkpoint after it ran, written at once (with the task's state checked, as any write)."""
        results = list(task.results)
        if len(results) < len(task.steps):
            results.extend([None] * (len(task.steps) - len(results)))
        results[index] = result
        self._write_task(task, results=results)

    def get(self, task_id: str) -> StoredTask | None:
        return next((task for task in self._rows("WHERE id = ?", (task_id,))), None)

    def recent(self, limit: int = 5) -> list[StoredTask]:
        return self._rows("ORDER BY updated DESC LIMIT ?", (limit,))

    def resumable(self) -> StoredTask | None:
        """The newest task that stopped part way: interrupted, failed or waiting, with steps left.

        A round of an autopilot plan (id "<plan>-<n>") that a later round of the same plan came after is not one: the
        plan went on past it, tried it again or replanned it, so resuming it would run again what the plan ran since.
        """
        marks = ", ".join("?" * len(RESUMABLE))
        for task in self._rows(f"WHERE status IN ({marks}) ORDER BY updated DESC LIMIT 10", RESUMABLE):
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
        """At start: tasks left running or waiting by an exit or crash become interrupted. Returns how many. Only the
        statuses the task table lets become interrupted are matched (INTERRUPTIBLE), in one statement: any other row,
        settled or a word this Voice OS does not know, is left as it is."""
        with self._transaction() as db:
            cursor = db.execute(
                f"UPDATE tasks SET status = 'interrupted', updated = ? "
                f"WHERE status IN ({', '.join('?' * len(INTERRUPTIBLE))})",
                (time.time(), *sorted(INTERRUPTIBLE)),
            )
            count = cursor.rowcount
        return int(count)

    def ids(self) -> list[str]:
        """Every stored task's id, sorted: what "forget my tasks" asks to delete, and its approval is bound to."""
        db = self._connect()
        found = sorted(str(row[0]) for row in db.execute("SELECT id FROM tasks"))
        if self.path is not None:
            db.close()
        return found

    def forget(self, ids: Iterable[str]) -> int:
        """Delete the stored tasks with these ids, with their budgets and confirmations and no other rows; a task stored
        since they were counted is kept. Returns how many were deleted. The audit log is separate and kept."""
        chosen = [(task_id,) for task_id in dict.fromkeys(ids)]
        with self._transaction() as db:
            before = int(db.execute("SELECT COUNT(*) FROM tasks").fetchone()[0])
            db.executemany("DELETE FROM tasks WHERE id = ?", chosen)
            count = before - int(db.execute("SELECT COUNT(*) FROM tasks").fetchone()[0])
            # Only the chosen tasks' rows: one written for a task whose row is not there yet is not this forget's.
            db.executemany("DELETE FROM budgets WHERE task_id = ?", chosen)
            db.executemany("DELETE FROM confirmations WHERE task_id = ?", chosen)
        return count

    def count(self) -> int:
        db = self._connect()
        number = int(db.execute("SELECT COUNT(*) FROM tasks").fetchone()[0])
        if self.path is not None:
            db.close()
        return number

    def _trim(self) -> None:
        with self._transaction() as db:
            db.execute(
                "DELETE FROM tasks WHERE id NOT IN (SELECT id FROM tasks ORDER BY updated DESC LIMIT ?)",
                (KEEP_TASKS,),
            )
            # A trimmed task's budget and confirmations go with it.
            db.execute("DELETE FROM budgets WHERE task_id NOT IN (SELECT id FROM tasks)")
            db.execute("DELETE FROM confirmations WHERE task_id NOT IN (SELECT id FROM tasks)")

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


def forget_question(count: int) -> str:
    """What "forget my tasks" asks: deleting stored data is tier 3 (AGENTS.md section 6), so "approve submit"."""
    return (f"Say approve submit to delete {count} stored task{'s' if count != 1 else ''} from state/tasks.sqlite3. "
            "The audit log is kept.")


def _states(raw: str) -> list[str]:
    """A row's stored step states; a damaged list reads as none (each step's word is then not checked)."""
    try:
        stored = json.loads(raw or "[]")
    except ValueError:
        return []
    return [str(item) for item in stored] if isinstance(stored, list) else []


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
