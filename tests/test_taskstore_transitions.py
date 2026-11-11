"""The task store enforces the lifecycle tables (GIOS Phase C unit 2; docs/gios/phase-b/EXECUTION_STATE_MACHINE.md §7).

Every write of a stored task's status or of a step's state is checked against voice_os.lifecycle_states
(TASK_TRANSITIONS and STEP_TRANSITIONS, picked with level_of) in the same SQLite transaction that writes it: BEGIN
IMMEDIATE, read the stored row, check, UPDATE … WHERE id = ? AND status = ? AND step_states = ?, and the row count
verified. A refused write raises TransitionRefused (a ValueError) carrying a frozen Refusal, writes nothing, leaves the
caller's object as it was, and is logged on stderr. Writing the state a row already has is a no-op for its lifecycle.
"""

from __future__ import annotations

import contextlib
import dataclasses
import io
import json
import sqlite3
import tempfile
import threading
import time
import unittest
from pathlib import Path

from voice_os import lifecycle_states as lc
from voice_os import taskstore
from voice_os.contracts import Outcome
from voice_os.lifecycle_states import State
from voice_os.taskstore import Refusal, StepCheckpoint, TaskStore, TransitionRefused

TASK = lc.level_of(lc.STORED_TASK)
STEP = lc.level_of(lc.STORED_STEP)


def _put(store: TaskStore, task_id: str, status: str | None = None, steps: list[str] | None = None) -> None:
    """Write a row's status or step states as a file on disk would hold them (an older or newer Voice OS, a crash):
    stored data, not a move, so it is written past the store."""
    db = store._connect()
    try:
        with db:
            if status is not None:
                db.execute("UPDATE tasks SET status = ? WHERE id = ?", (status, task_id))
            if steps is not None:
                db.execute("UPDATE tasks SET step_states = ? WHERE id = ?", (json.dumps(steps), task_id))
    finally:
        if store.path is not None:
            db.close()


def _row(store: TaskStore, task_id: str) -> tuple[str, list[str]]:
    stored = store.get(task_id)
    assert stored is not None
    return stored.status, stored.step_states


def _pairs(table: dict[str, State], level: str) -> tuple[list[tuple[str, str]], list[tuple[str, str]]]:
    """Every (from, to) pair of stored words that differ, split into allowed and refused at ``level``."""
    allowed, refused = [], []
    for before, mapped_before in table.items():
        for after, mapped_after in table.items():
            if before != after:
                (allowed if lc.can_move(level, mapped_before, mapped_after) else refused).append((before, after))  # type: ignore[arg-type]
    return allowed, refused


def _resume_edge(level: str, before: str, after: str) -> bool:
    table = lc.STORED_TASK if level == TASK else lc.STORED_STEP
    return table[before] in lc.RESUME_FROM and table[after] is not State.CANCELLED


@contextlib.contextmanager
def _quiet():
    """stderr kept, so a refusal's log line can be read and does not clutter the run."""
    buffer = io.StringIO()
    with contextlib.redirect_stderr(buffer):
        yield buffer


class TableTests(unittest.TestCase):
    """The store checks with the module's own tables, picked by level_of, not a copy."""

    def test_the_levels_are_the_lifecycle_modules(self):
        self.assertEqual((TASK, STEP), ("task", "step"))

    def test_every_allowed_task_move_is_written(self):
        allowed, _refused = _pairs(dict(lc.STORED_TASK), TASK)
        self.assertGreater(len(allowed), 20)
        for before, after in allowed:
            with self.subTest(before=before, after=after):
                store = TaskStore(None)
                task = store.create("t1", "goal", ["open firefox"], [0], "sentence")
                _put(store, "t1", before)
                task.status = before
                with store.resuming("t1") if _resume_edge(TASK, before, after) else contextlib.nullcontext():
                    store.move(task, after)
                self.assertEqual((task.status, _row(store, "t1")[0]), (after, after))

    def test_every_refused_task_move_raises_and_writes_nothing(self):
        _allowed, refused = _pairs(dict(lc.STORED_TASK), TASK)
        self.assertIn(("completed", "running"), refused)
        self.assertIn(("cancelled", "planned"), refused)
        for before, after in refused:
            with self.subTest(before=before, after=after):
                store = TaskStore(None)
                task = store.create("t1", "goal", ["open firefox"], [0], "sentence")
                _put(store, "t1", before)
                task.status = before
                stamp = store.get("t1").updated  # type: ignore[union-attr]
                with _quiet(), store.resuming("t1"), self.assertRaises(TransitionRefused) as caught:
                    store.move(task, after, "Firefox: elsewhere")
                self.assertEqual(caught.exception.refusal,
                                 Refusal("t1", "task", before, after, taskstore.NOT_ALLOWED))
                self.assertEqual((task.status, task.screen), (before, ""))
                stored = store.get("t1")
                assert stored is not None
                self.assertEqual((stored.status, stored.screen, stored.updated), (before, "", stamp))

    def test_every_allowed_step_mark_is_written(self):
        allowed, _refused = _pairs(dict(lc.STORED_STEP), STEP)
        for before, after in allowed:
            with self.subTest(before=before, after=after):
                store = TaskStore(None)
                task = store.create("t1", "goal", ["open firefox", "open git hub"], [0, 0], "sentence")
                _put(store, "t1", "running", [before, "pending"])
                task.status, task.step_states = "running", [before, "pending"]
                with store.resuming("t1") if _resume_edge(STEP, before, after) else contextlib.nullcontext():
                    store.mark_step(task, 0, after)
                self.assertEqual(_row(store, "t1")[1], [after, "pending"])
                self.assertEqual(task.step_states, [after, "pending"])

    def test_every_refused_step_mark_raises_and_writes_nothing(self):
        _allowed, refused = _pairs(dict(lc.STORED_STEP), STEP)
        self.assertIn(("verified", "running"), refused)
        self.assertIn(("skipped", "pending"), refused)
        for before, after in refused:
            with self.subTest(before=before, after=after):
                store = TaskStore(None)
                task = store.create("t1", "goal", ["open firefox", "open git hub"], [0, 0], "sentence")
                _put(store, "t1", "running", ["verified", before])
                task.status, task.step_states = "running", ["verified", before]
                with _quiet(), store.resuming("t1"), self.assertRaises(TransitionRefused) as caught:
                    store.mark_step(task, 1, after)
                self.assertEqual(caught.exception.refusal,
                                 Refusal("t1", "step", before, after, taskstore.NOT_ALLOWED, 1))
                self.assertEqual(task.step_states, ["verified", before])
                self.assertEqual(_row(store, "t1")[1], ["verified", before])

    def test_a_word_that_is_no_status_is_still_a_plain_value_error(self):
        store = TaskStore(None)
        task = store.create("t1", "goal", ["open firefox"], [0], "sentence")
        for call in (lambda: store.move(task, "previewed"), lambda: store.mark_step(task, 0, "done")):
            with self.subTest(call=call), self.assertRaises(ValueError) as caught:
                call()
            self.assertNotIsInstance(caught.exception, TransitionRefused)
        self.assertEqual(_row(store, "t1"), ("created", ["pending"]))


class RefusalTests(unittest.TestCase):
    def test_the_refusal_is_frozen_and_the_exception_a_value_error(self):
        refusal = Refusal("t1", "task", "completed", "running", taskstore.NOT_ALLOWED)
        with self.assertRaises(dataclasses.FrozenInstanceError):
            refusal.reason = "x"  # type: ignore[misc]
        error = TransitionRefused(refusal)
        self.assertIsInstance(error, ValueError)
        self.assertIs(error.refusal, refusal)
        self.assertEqual(refusal.index, -1)

    def test_a_refusal_is_logged_and_kept_without_the_goal(self):
        store = TaskStore(None)
        task = store.create("t1", "my private goal words", ["open firefox"], [0], "sentence")
        store.move(task, "planned")
        store.move(task, "running")
        store.move(task, "completed")
        with _quiet() as err, self.assertRaises(TransitionRefused):
            store.move(task, "running")
        line = err.getvalue()
        self.assertEqual(line, "taskstore: refused task t1: completed -> running (task level): "
                               f"{taskstore.NOT_ALLOWED}\n")
        self.assertNotIn("private", line)
        self.assertEqual(store.refusals, [Refusal("t1", "task", "completed", "running", taskstore.NOT_ALLOWED)])

    def test_only_the_last_refusals_are_kept(self):
        store = TaskStore(None)
        task = store.create("t1", "goal", ["open firefox"], [0], "sentence")
        store.move(task, "cancelled")
        with _quiet():
            for _ in range(taskstore.KEEP_REFUSALS + 5):
                with self.assertRaises(TransitionRefused):
                    store.move(task, "running")
        self.assertEqual(len(store.refusals), taskstore.KEEP_REFUSALS)


class IdempotencyTests(unittest.TestCase):
    """Writing the state a row already has is no transition: allowed from every state, settled ones included, and
    the row's other fields are written as given (orchestrator.prepared re-saves a spec that way)."""

    def test_the_same_status_again_is_a_no_op_from_every_status(self):
        for status in taskstore.STATUSES:
            with self.subTest(status=status):
                store = TaskStore(None)
                task = store.create("t1", "goal", ["open firefox"], [0], "sentence")
                _put(store, "t1", status)
                task.status = status
                store.move(task, status, "Firefox: GitHub")
                store.move(task, status)
                stored = store.get("t1")
                assert stored is not None
                self.assertEqual((stored.status, stored.screen), (status, "Firefox: GitHub"))
                self.assertEqual(store.refusals, [])

    def test_a_retried_move_or_mark_does_not_apply_twice(self):
        store = TaskStore(None)
        task = store.create("t1", "goal", ["open firefox", "open git hub"], [0, 0], "sentence")
        store.move(task, "planned")
        store.move(task, "running")
        store.mark_step(task, 0, "running")
        point = StepCheckpoint("succeeded", True, "window", {}, 1.0)
        for _ in range(2):
            store.mark_step(task, 0, "verified")
            store.checkpoint(task, 0, point)
            store.move(task, "completed")
        stored = store.get("t1")
        assert stored is not None
        self.assertEqual((stored.status, stored.step_states, stored.results), ("completed", ["verified", "pending"],
                                                                               [point, None]))
        self.assertEqual(store.refusals, [])

    def test_a_stale_copy_repeating_a_move_already_made_is_a_no_op(self):
        store = TaskStore(None)
        task = store.create("t1", "goal", ["open firefox"], [0], "sentence")
        store.move(task, "planned")
        store.move(task, "running")
        stale = store.get("t1")
        assert stale is not None
        store.move(task, "completed")
        store.move(stale, "completed")
        self.assertEqual(_row(store, "t1")[0], "completed")


class ResumeTests(unittest.TestCase):
    """A move out of interrupted or failed is a resume (lifecycle_states.RESUME_FROM): only inside
    TaskStore.resuming (LongTasks.go_on, after "resume the task" or "retry the failed step" was approved). Cancelling
    is not a resume and is always allowed."""

    def _stored(self, status: str, steps: list[str]) -> tuple[TaskStore, taskstore.StoredTask]:
        store = TaskStore(None)
        task = store.create("t1", "goal", ["open firefox", "open git hub"], [0, 0], "sentence")
        _put(store, "t1", status, steps)
        task.status, task.step_states = status, list(steps)
        return store, task

    def test_resume_edges_outside_a_resume_are_refused(self):
        for before, after in [("interrupted", "running"), ("interrupted", "completed"), ("failed", "running"),
                              ("failed", "completed"), ("failed", "interrupted")]:
            with self.subTest(before=before, after=after):
                store, task = self._stored(before, ["verified", "pending"])
                with _quiet(), self.assertRaises(TransitionRefused) as caught:
                    store.move(task, after)
                self.assertEqual(caught.exception.refusal,
                                 Refusal("t1", "task", before, after, taskstore.NOT_A_RESUME))
                self.assertEqual(_row(store, "t1")[0], before)
                with store.resuming("t1"):
                    store.move(task, after)
                self.assertEqual(_row(store, "t1")[0], after)

    def test_a_failed_step_goes_on_only_in_a_resume(self):
        for after in ("running", "verified", "skipped"):
            with self.subTest(after=after):
                store, task = self._stored("failed", ["verified", "failed"])
                with _quiet(), self.assertRaises(TransitionRefused) as caught:
                    store.mark_step(task, 1, after)
                self.assertEqual(caught.exception.refusal.reason, taskstore.NOT_A_RESUME)
                with store.resuming("t1"):
                    store.mark_step(task, 1, after)
                self.assertEqual(_row(store, "t1")[1], ["verified", after])

    def test_cancelling_an_interrupted_or_failed_task_needs_no_resume(self):
        for before in ("interrupted", "failed"):
            with self.subTest(before=before):
                store, task = self._stored(before, ["verified", "pending"])
                store.move(task, "cancelled")
                self.assertEqual(_row(store, "t1")[0], "cancelled")

    def test_a_resume_is_one_tasks_and_ends_with_its_block(self):
        store, task = self._stored("interrupted", ["verified", "pending"])
        other = store.create("t2", "goal", ["open firefox"], [0], "sentence")
        _put(store, "t2", "interrupted")
        other.status = "interrupted"
        with store.resuming("t1"), _quiet(), self.assertRaises(TransitionRefused):
            store.move(other, "running")
        with store.resuming("t1"):
            with store.resuming("t1"):
                pass
            store.move(task, "running")  # still inside the outer block
        _put(store, "t1", "interrupted")
        task.status = "interrupted"
        with _quiet(), self.assertRaises(TransitionRefused):
            store.move(task, "running")


class StaleObjectTests(unittest.TestCase):
    """The stored row is the truth: a write from an object that is behind it is checked against the row."""

    def test_a_task_cancelled_elsewhere_is_not_moved_on_by_an_old_copy(self):
        store = TaskStore(None)
        task = store.create("t1", "goal", ["open firefox", "open git hub"], [0, 0], "sentence")
        store.move(task, "planned")
        store.move(task, "running")
        store.mark_step(task, 0, "running")
        elsewhere = store.get("t1")
        assert elsewhere is not None
        store.move(elsewhere, "cancelled")
        point = StepCheckpoint.of(Outcome.SUCCEEDED, True, ["window"], None, at=1.0)
        for name, call in [("move", lambda: store.move(task, "verifying")),
                           ("mark", lambda: store.mark_step(task, 0, "verified")),
                           ("checkpoint", lambda: store.checkpoint(task, 0, point)),
                           ("same status", lambda: store.move(task, "running"))]:
            with self.subTest(write=name), _quiet(), self.assertRaises(TransitionRefused) as caught:
                call()
            self.assertEqual((caught.exception.refusal.from_state, caught.exception.refusal.to_state),
                             ("cancelled", "running" if name != "move" else "verifying"))
        stored = store.get("t1")
        assert stored is not None
        self.assertEqual((stored.status, stored.step_states, stored.results), ("cancelled", ["running", "pending"],
                                                                               [None, None]))
        self.assertEqual(task.results, [None, None])

    def test_a_task_forgotten_while_it_ran_is_written_again_as_before(self):
        # Unchanged behaviour: with no stored row there is no state to move from, so the write stores the task again.
        store = TaskStore(None)
        task = store.create("t1", "goal", ["open firefox"], [0], "sentence")
        store.move(task, "planned")
        store.forget(["t1"])
        store.move(task, "running")
        self.assertEqual(_row(store, "t1")[0], "running")

    def test_creating_a_task_over_a_stored_one_is_refused(self):
        store = TaskStore(None)
        task = store.create("t1", "goal", ["open firefox"], [0], "sentence")
        store.move(task, "planned")
        store.move(task, "running")
        store.move(task, "completed")
        with _quiet(), self.assertRaises(TransitionRefused) as caught:
            store.create("t1", "other", ["open git hub"], [0], "sentence")
        self.assertEqual(caught.exception.refusal, Refusal("t1", "task", "completed", "created", taskstore.STORED))
        stored = store.get("t1")
        assert stored is not None
        self.assertEqual((stored.goal, stored.status), ("goal", "completed"))


class StoredDataTests(unittest.TestCase):
    """Rows a file already holds, in states the tables cannot move out of (settled, or a word this Voice OS does not
    know), load and behave as before; only a move out of them is refused."""

    def _file(self) -> Path:
        path = Path(tempfile.mkdtemp()) / "tasks.sqlite3"
        store = TaskStore(path)
        for status in (*taskstore.STATUSES, "previewed"):
            store.create(f"t-{status}", f"goal {status}", ["open firefox", "open git hub"], [0, 0], "sentence")
            _put(store, f"t-{status}", status, ["verified", "pending"])
        return path

    def test_every_row_loads_and_interrupt_open_moves_only_the_open_ones(self):
        path = self._file()
        store = TaskStore(path)
        self.assertEqual(store.count(), len(taskstore.STATUSES) + 1)
        self.assertEqual(store.interrupt_open(), len(taskstore.OPEN))
        after = {task.task_id: task.status for task in store.recent(20)}
        for status in (*taskstore.STATUSES, "previewed"):
            with self.subTest(status=status):
                self.assertEqual(after[f"t-{status}"], "interrupted" if status in taskstore.OPEN else status)

    def test_interrupt_open_takes_its_statuses_from_the_table(self):
        self.assertEqual(taskstore.INTERRUPTIBLE, taskstore.OPEN)
        for status in taskstore.INTERRUPTIBLE:
            self.assertTrue(lc.can_move(TASK, lc.STORED_TASK[status], State.INTERRUPTED))

    def test_resumable_and_forget_are_as_before(self):
        store = TaskStore(self._file())
        offered = store.resumable()
        assert offered is not None
        self.assertIn(offered.status, taskstore.RESUMABLE)
        self.assertEqual(store.forget(store.ids()), len(taskstore.STATUSES) + 1)

    def test_a_settled_task_keeps_its_number_of_steps(self):
        # Appending steps to (or dropping them from) a completed, failed or cancelled task and writing it with the same
        # status is refused: the step states are compared one for one (zip strict), so no extra step goes unchecked.
        for status in lc.names(lc.STORED_TASK, lc.SETTLED):
            for change in ("more", "fewer"):
                with self.subTest(status=status, change=change):
                    store = TaskStore(None)
                    task = store.create("t1", "goal", ["open firefox", "open git hub"], [0, 0], "sentence")
                    _put(store, "t1", status, ["verified", "failed"])
                    task.status, task.step_states = status, ["verified", "failed"]
                    if change == "more":
                        task.steps.append("open its read me")
                        task.step_states.append("pending")
                        task.tiers.append(0)
                        task.specs.append(None)
                        task.results.append(None)
                    else:
                        del task.steps[1], task.step_states[1], task.tiers[1], task.specs[1], task.results[1]
                    with _quiet(), self.assertRaises(TransitionRefused) as caught:
                        store.move(task, status)
                    self.assertEqual(caught.exception.refusal, Refusal("t1", "task", status, status,
                                                                       taskstore.STEPS_CHANGED))
                    self.assertEqual(_row(store, "t1"), (status, ["verified", "failed"]))
                    self.assertEqual(len(store.get("t1").steps), 2)  # type: ignore[union-attr]

    def test_an_open_task_may_still_be_written_whole(self):
        # Only a settled row is held to its steps; an open one is written as before.
        store = TaskStore(None)
        task = store.create("t1", "goal", ["open firefox"], [0], "sentence")
        store.move(task, "planned")
        task.steps.append("open git hub")
        task.step_states.append("pending")
        store.move(task, "running")
        self.assertEqual(_row(store, "t1"), ("running", ["pending", "pending"]))

    def test_a_settled_or_unknown_row_cannot_be_moved_out_of_but_can_be_written_again(self):
        store = TaskStore(self._file())
        for status, reason in [("completed", taskstore.NOT_ALLOWED), ("cancelled", taskstore.NOT_ALLOWED),
                               ("previewed", taskstore.UNKNOWN)]:
            with self.subTest(status=status):
                task = store.get(f"t-{status}")
                assert task is not None
                with _quiet(), store.resuming(task.task_id), self.assertRaises(TransitionRefused) as caught:
                    store.move(task, "running")
                self.assertEqual(caught.exception.refusal, Refusal(task.task_id, "task", status, "running", reason))
                task.screen = "Firefox: GitHub"
                store.checkpoint(task, 0, StepCheckpoint("succeeded", True, "window", {}, 1.0))
                self.assertEqual(_row(store, task.task_id)[0], status)

    def test_an_unknown_step_word_is_refused_as_unknown(self):
        store = TaskStore(None)
        task = store.create("t1", "goal", ["open firefox"], [0], "sentence")
        store.move(task, "planned")
        _put(store, "t1", None, ["half-done"])
        task.step_states = ["half-done"]
        with _quiet(), self.assertRaises(TransitionRefused) as caught:
            store.mark_step(task, 0, "running")
        self.assertEqual(caught.exception.refusal, Refusal("t1", "step", "half-done", "running", taskstore.UNKNOWN, 0))


class CallerTests(unittest.TestCase):
    """What a caller does on a refusal: nothing catches it, so the run stops there and nothing more of the task runs
    (the window's worker then says its usual "That did not finish."; panel._worker)."""

    def test_a_run_whose_task_was_cancelled_elsewhere_stops_before_its_next_step(self):
        from tests.test_supervise import Flaky, _spec

        store = TaskStore(None)
        flaky = Flaky("unused", 0, _spec())
        orchestrator = flaky.orchestrator(store)
        real = orchestrator.hooks.run

        def run(step: str):
            said = real(step)
            elsewhere = store.get("t1")
            assert elsewhere is not None
            store.move(elsewhere, "cancelled")  # another writer ended the task while its step ran
            return said

        orchestrator.hooks.run = run
        with _quiet() as err, self.assertRaises(TransitionRefused) as caught:
            orchestrator.start("goal", ["open git hub", "open git hub one"], task_id="t1")
        self.assertEqual(caught.exception.refusal, Refusal("t1", "task", "cancelled", "verifying",
                                                           taskstore.NOT_ALLOWED))
        self.assertEqual(flaky.ran, ["open git hub"])
        self.assertEqual(_row(store, "t1"), ("cancelled", ["running", "pending"]))
        self.assertIn("taskstore: refused task t1: cancelled -> verifying", err.getvalue())


class ConcurrencyTests(unittest.TestCase):
    """The check and the write are one transaction: a writer that changed the row first is seen, never overwritten."""

    def test_a_writer_holding_the_file_is_waited_for_and_its_change_checked(self):
        path = Path(tempfile.mkdtemp()) / "tasks.sqlite3"
        store = TaskStore(path)
        task = store.create("t1", "goal", ["open firefox"], [0], "sentence")
        store.move(task, "planned")
        store.move(task, "running")
        other = sqlite3.connect(path, isolation_level=None)
        self.addCleanup(other.close)
        other.execute("BEGIN IMMEDIATE")
        started, outcome = threading.Event(), {}

        def write() -> None:
            started.set()
            try:
                with _quiet():
                    store.move(task, "completed")
                outcome["done"] = True
            except TransitionRefused as error:
                outcome["refused"] = error.refusal

        worker = threading.Thread(target=write)
        worker.start()
        started.wait(2)
        time.sleep(0.2)  # the move is now waiting for the other connection's lock
        self.assertTrue(worker.is_alive())
        other.execute("UPDATE tasks SET status = 'cancelled' WHERE id = 't1'")
        other.execute("COMMIT")
        worker.join(5)
        self.assertEqual(outcome, {"refused": Refusal("t1", "task", "cancelled", "completed", taskstore.NOT_ALLOWED)})
        self.assertEqual(_row(store, "t1")[0], "cancelled")

    def _race(self, first: TaskStore, second: TaskStore, rounds: int) -> None:
        for number in range(rounds):
            task_id = f"t{number}"
            task = first.create(task_id, "goal", ["open firefox"], [0], "sentence")
            first.move(task, "planned")
            first.move(task, "running")
            mine, theirs = first.get(task_id), second.get(task_id)
            assert mine is not None and theirs is not None
            gate, results = threading.Barrier(2), dict[str, str]()

            def write(store: TaskStore, item: taskstore.StoredTask, status: str,
                      gate: threading.Barrier = gate, results: dict[str, str] = results) -> None:
                gate.wait()
                try:
                    store.move(item, status)
                    results[status] = "written"
                except TransitionRefused:
                    results[status] = "refused"

            threads = [threading.Thread(target=write, args=(first, mine, "completed")),
                       threading.Thread(target=write, args=(second, theirs, "cancelled"))]
            with _quiet():
                for thread in threads:
                    thread.start()
                for thread in threads:
                    thread.join(10)
            with self.subTest(round=number):
                self.assertEqual(sorted(results.values()), ["refused", "written"])
                winner = next(status for status, said in results.items() if said == "written")
                self.assertEqual(_row(first, task_id)[0], winner)

    def test_two_connections_racing_one_wins_and_the_other_is_refused(self):
        path = Path(tempfile.mkdtemp()) / "tasks.sqlite3"
        self._race(TaskStore(path), TaskStore(path), 15)

    def test_two_threads_on_the_in_memory_store_one_wins(self):
        store = TaskStore(None)
        self._race(store, store, 15)


if __name__ == "__main__":
    unittest.main()
