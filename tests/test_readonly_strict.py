"""Read-only and dry-run mode make no persistent change to Voice OS's protected state (Ahmad, 2026-11-14).

The owner's table: in read-only mode memory is read, and nothing is added to the task history, no screen observation
is recorded in the context memory, no remembered entry is evicted or expired, no file is changed, no schedule is made,
cancelled or moved on, no task history is forgotten and no state-changing action runs. A dry run changes nothing
outside it either (it may build a proposed trace in memory). What is seen or done stays available in memory for the
session. The one exception is the security audit trail (voice_os.policy.AUDIT_SINKS: state/audit.jsonl and
state/approvals.jsonl), which may still be written.

Found before this batch (F1 had already closed the actor questions and the memory forgets): every task of several
steps was stored (orchestrator: TaskStore.create and move), the start marked open tasks interrupted in the file
(TaskStore.interrupt_open), the context memory recorded each step's observations and deleted expired rows
(ContextStore.after and _read), a paused autopilot plan was written to state/autopilot.json, and the schedule file
was set aside when unreadable, and moved on when a schedule fell due (ScheduleBook).

Each test runs one restricted session over a temporary state folder seeded by an ordinary one, and compares every
file in the folder, byte for byte, before and after. Nothing touches the real desktop, network or state folder.
"""

from __future__ import annotations

import sqlite3
import tempfile
import time
import unittest
from pathlib import Path

from tests.test_autonomy import Scripted, _plan
from tests.test_browse import BrowserDesk, BrowserScreen
from tests.test_controls import _actor
from tests.test_remember import WIKI, MemoryTestCase
from tests.test_schedules import Scheduled
from voice_os.taskstore import TaskStore

# The security audit trail, which the owner allows in both modes (voice_os.policy.AUDIT_SINKS).
SINKS = {"audit.jsonl", "approvals.jsonl"}
MODES = ({"read_only": True}, {"dry_run": True})


def files(folder: Path) -> dict[str, bytes]:
    """Every file under ``folder`` (by its path inside it) with its bytes."""
    return {str(path.relative_to(folder)): path.read_bytes() for path in sorted(folder.rglob("*")) if path.is_file()}


def changed(before: dict[str, bytes], after: dict[str, bytes]) -> set[str]:
    """The files made, removed or changed, but for the audit sinks."""
    return {name for name in set(before) | set(after) if before.get(name) != after.get(name)} - SINKS


def _seeded_tasks(folder: Path, *, running: bool = False) -> Path:
    """tasks.sqlite3 in ``folder`` holding one completed task of two tier-0 steps and, with ``running``, one more left
    running (as an exit or crash leaves it)."""
    path = folder / "tasks.sqlite3"
    desk = BrowserDesk(["GitHub"])
    seed = _actor(desk, screen=BrowserScreen(desk, {}), tasks=path)
    seed._run_steps(["what windows are open", "what windows are open"], goal="look twice")
    if running:
        store = TaskStore(path)
        task = store.create("left-running", "a task cut off", ["what windows are open"], [0], "spoken")
        store.move(task, "planned")
        store.move(task, "running")
    return path


class TaskHistoryTests(unittest.TestCase):
    """Add task-history record: read-only blocks it, a dry run only previews it; neither writes the task file."""

    def _session(self, **mode: bool) -> tuple[object, dict[str, bytes], dict[str, bytes], Path]:
        folder = Path(tempfile.mkdtemp())
        path = _seeded_tasks(folder)
        before = files(folder)
        desk = BrowserDesk(["GitHub"])
        actor = _actor(desk, screen=BrowserScreen(desk, {}), tasks=path, **mode)
        actor._run_steps(["what windows are open", "what windows are open"], goal="look again")
        return actor, before, files(folder), path

    @unittest.expectedFailure
    def test_a_multi_step_run_adds_no_task_record_in_read_only_mode(self):
        actor, before, after, path = self._session(read_only=True)
        self.assertEqual(changed(before, after), set())
        self.assertEqual(TaskStore(path).count(), 1)

    @unittest.expectedFailure
    def test_a_multi_step_run_adds_no_task_record_in_a_dry_run(self):
        actor, before, after, path = self._session(dry_run=True)
        self.assertEqual(changed(before, after), set())
        self.assertEqual(TaskStore(path).count(), 1)

    @unittest.expectedFailure
    def test_no_task_file_is_made_in_either_mode(self):
        for mode in MODES:
            with self.subTest(mode=mode):
                folder = Path(tempfile.mkdtemp())
                desk = BrowserDesk(["GitHub"])
                actor = _actor(desk, screen=BrowserScreen(desk, {}), tasks=folder / "tasks.sqlite3", **mode)
                actor._run_steps(["what windows are open", "what windows are open"], goal="look twice")
                self.assertEqual(files(folder), {})

    @unittest.expectedFailure
    def test_the_start_marks_no_stored_task_interrupted_in_either_mode(self):
        for mode in MODES:
            with self.subTest(mode=mode):
                folder = Path(tempfile.mkdtemp())
                path = _seeded_tasks(folder, running=True)
                before = files(folder)
                desk = BrowserDesk(["GitHub"])
                _actor(desk, screen=BrowserScreen(desk, {}), tasks=path, **mode)
                self.assertEqual(changed(before, files(folder)), set())
                self.assertEqual(TaskStore(path).get("left-running").status, "running")

    def test_ordinary_mode_still_stores_the_task_and_marks_the_cut_off_one_interrupted(self):
        # The control: the same session changes the file when no mode restricts it.
        actor, before, after, path = self._session()
        self.assertEqual(changed(before, after), {"tasks.sqlite3"})
        self.assertEqual(TaskStore(path).count(), 2)
        folder = Path(tempfile.mkdtemp())
        path = _seeded_tasks(folder, running=True)
        desk = BrowserDesk(["GitHub"])
        self.assertEqual(_actor(desk, screen=BrowserScreen(desk, {}), tasks=path).interrupted_at_start, 1)
        self.assertEqual(TaskStore(path).get("left-running").status, "interrupted")


class ContextMemoryTests(MemoryTestCase):
    """Record screen observations persistently, and evict or expire remembered entries: blocked in both modes."""

    def _seeded(self) -> dict[str, bytes]:
        self.actor().accept("open the second result")
        self.assertIn(WIKI.encode(), self.raw())
        return files(self.state)

    @unittest.expectedFailure
    def test_reading_the_results_records_nothing_in_read_only_mode(self):
        before = self._seeded()
        actor = self.actor(read_only=True)
        said = actor.accept("read the results")
        self.assertTrue(said.startswith("I can see 3 results."), said)
        self.assertEqual(changed(before, files(self.state)), set())

    def test_reading_the_results_records_it_in_ordinary_mode(self):
        before = self._seeded()
        self.actor().accept("read the results")
        self.assertEqual(changed(before, files(self.state)), {"context.sqlite3"})

    def _expire_everything(self) -> None:
        with sqlite3.connect(self.state / "context.sqlite3") as db:
            db.execute("UPDATE items SET expires = ?", (time.time() - 60,))
        db.close()

    @unittest.expectedFailure
    def test_an_expired_entry_is_not_deleted_from_the_file_in_either_mode(self):
        for mode in MODES:
            with self.subTest(mode=mode):
                self.setUp()
                self._seeded()
                self._expire_everything()
                before = files(self.state)
                actor = self.actor(**mode)
                actor.accept("what do you remember")
                self.assertEqual(changed(before, files(self.state)), set())

    def test_an_expired_entry_is_deleted_in_ordinary_mode(self):
        self._seeded()
        self._expire_everything()
        before = files(self.state)
        self.actor()
        self.assertEqual(changed(before, files(self.state)), {"context.sqlite3"})


class AutopilotPlanTests(unittest.TestCase):
    """A paused plan is kept in state/autopilot.json in ordinary mode only."""

    def _paused(self, **mode: bool) -> tuple[str, Path]:
        state = Path(tempfile.mkdtemp())
        desk = BrowserDesk(["GitHub"])
        actor = _actor(desk, screen=BrowserScreen(desk, {}),
                       agent_model=Scripted(_plan(["tell me what windows are open", "and again"],
                                                  {"part": 1, "do": "what windows are open"},
                                                  {"part": 2, "do": "what windows are open"})), **mode)
        actor.autopilot.store = state / "autopilot.json"
        run = actor.orchestrator.hooks.run

        def run_then_pause(step):
            said = run(step)
            actor.paused = True  # the window's Pause, pressed while the first step ran
            return said

        actor.orchestrator.hooks.run = run_then_pause
        said = actor.accept("autopilot tell me what windows are open and again")
        return said, state

    @unittest.expectedFailure
    def test_read_only_mode_keeps_no_plan_file(self):
        said, state = self._paused(read_only=True)
        self.assertIn("Paused the plan after 1 of 2 steps", said)
        self.assertEqual(files(state), {})

    def test_ordinary_mode_keeps_the_paused_plan(self):
        said, state = self._paused()
        self.assertIn("Paused the plan after 1 of 2 steps", said)
        self.assertEqual(set(files(state)), {"autopilot.json"})


class ScheduleFileTests(unittest.TestCase):
    """Create or cancel schedules: blocked (read-only) or previewed (dry run); and the file is never set aside or moved
    on by a restricted session."""

    def _kept(self) -> Path:
        box = Scheduled()
        box.say("remind me in twenty minutes to stretch")
        self.assertEqual(box.say("approve"), "Scheduled. Schedule 1: remind you: stretch, today at 2:52 PM.")
        return box.folder

    @unittest.expectedFailure
    def test_a_due_schedule_does_not_move_the_file_on_in_either_mode(self):
        for mode in MODES:
            with self.subTest(mode=mode):
                folder = self._kept()
                before = files(folder)
                box = Scheduled(folder, **mode)
                box.wall.move(minutes=21)
                box.tick()
                self.assertEqual(changed(before, files(folder)), set())

    @unittest.expectedFailure
    def test_an_unreadable_schedule_file_is_left_as_it_is_in_either_mode(self):
        for mode in MODES:
            with self.subTest(mode=mode):
                folder = Path(tempfile.mkdtemp())
                (folder / "schedules.json").write_text("not json", encoding="utf-8")
                before = files(folder)
                box = Scheduled(folder, **mode)
                self.assertIn("schedules", box.actor.notice)
                self.assertEqual(changed(before, files(folder)), set())

    def test_making_and_cancelling_change_nothing_in_either_mode(self):
        for mode in MODES:
            with self.subTest(mode=mode):
                folder = self._kept()
                before = files(folder)
                box = Scheduled(folder, **mode)
                box.say("remind me in thirty minutes to drink water")
                box.say("approve")
                box.say("cancel schedule 1")
                box.say("approve")
                self.assertEqual(changed(before, files(folder)), set())

    def test_ordinary_mode_moves_a_due_schedule_on(self):
        folder = self._kept()
        before = files(folder)
        box = Scheduled(folder)
        box.wall.move(minutes=21)
        self.assertEqual(box.tick(), ["Reminder: stretch."])
        self.assertEqual(changed(before, files(folder)), {"schedules.json"})


class WholeSessionTests(MemoryTestCase):
    """One restricted session over a full state folder: reads, a multi-step plan, a memory forget, forget task history,
    a schedule request and a schedule falling due. Only the audit sinks may change."""

    PHRASES = ("what do you remember", "read the results", "what windows are open", "where am i", "task history",
               "forget that", "forget my task history", "approve submit", "remind me in twenty minutes to stretch",
               "approve", "cancel schedule 1", "approve", "what do you remember about this task")

    def _full_state(self) -> Scheduled:
        """An ordinary session leaves a task, a remembered page, a schedule and approvals in the state folder."""
        self.actor().accept("open the second result")
        _seeded_tasks(self.state)
        box = Scheduled(self.state, approvals_log=self.state / "approvals.jsonl")
        box.say("remind me in twenty minutes to stretch")
        box.say("approve")
        return box

    def _session(self, **mode: bool) -> tuple[dict[str, bytes], dict[str, bytes]]:
        box = self._full_state()
        before = files(self.state)
        actor = self.actor(Scripted(_plan(["tell me what windows are open"],
                                          {"part": 1, "do": "what windows are open"})),
                           schedules=self.state / "schedules.json", schedule_clock=box.actor.schedules.scheduler.book.clock,
                           approvals_log=self.state / "approvals.jsonl", **mode)
        actor.autopilot.store = self.state / "autopilot.json"
        actor.notify = lambda line: None
        for phrase in self.PHRASES:
            actor.accept(phrase)
        actor.accept("autopilot tell me what windows are open")
        actor._run_steps(["what windows are open", "what windows are open"], goal="look twice")
        box.wall.move(minutes=21)
        actor.tick_schedules()
        return before, files(self.state)

    @unittest.expectedFailure
    def test_a_read_only_session_changes_only_the_audit_sinks(self):
        before, after = self._session(read_only=True)
        self.assertEqual(changed(before, after), set())
        self.assertNotEqual(before.get("audit.jsonl"), after.get("audit.jsonl"))

    @unittest.expectedFailure
    def test_a_dry_run_session_changes_only_the_audit_sinks(self):
        before, after = self._session(dry_run=True)
        self.assertEqual(changed(before, after), set())

    def test_an_ordinary_session_changes_the_protected_state(self):
        # The control: the same words, said in ordinary mode, change the task, context and schedule files.
        before, after = self._session()
        self.assertTrue({"tasks.sqlite3", "context.sqlite3", "schedules.json"} <= changed(before, after),
                        changed(before, after))


if __name__ == "__main__":
    unittest.main()
