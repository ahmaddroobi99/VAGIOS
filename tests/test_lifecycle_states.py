"""The one execution lifecycle (voice_os.lifecycle_states; docs/gios/phase-b/EXECUTION_STATE_MACHINE.md).

Checks that the module is a leaf, that each of the five existing vocabularies maps every one of its values (read from
the source, so a new status cannot be added without a mapping), that the task store's constants it now derives are
exactly the old literals, that "what failed" and "what was i doing" answer as before, and that every transition the
code makes while the orchestrator, long-task, approval, step-token and autonomy tests run is an allowed one.
"""

from __future__ import annotations

import ast
import io
import re
import sys
import unittest
from collections import Counter
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from voice_os import lifecycle_states as lc
from voice_os.audit import AuditLog
from voice_os.contracts import Outcome
from voice_os.lifecycle_states import State
from voice_os.recall import recent_actions

SOURCE = Path(__file__).resolve().parents[1] / "src" / "voice_os"


def _assigned(module: str, pattern: str) -> set[str]:
    """Every string literal ``pattern`` finds in a source file: what that module actually writes."""
    return set(re.findall(pattern, (SOURCE / module).read_text(encoding="utf-8")))


class LeafTests(unittest.TestCase):
    def test_it_imports_nothing_from_voice_os(self):
        tree = ast.parse((SOURCE / "lifecycle_states.py").read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom):
                self.assertFalse((node.module or "").startswith("voice_os") or node.level, ast.dump(node))
            elif isinstance(node, ast.Import):
                for alias in node.names:
                    self.assertFalse(alias.name.startswith("voice_os"), alias.name)


class VocabularyTests(unittest.TestCase):
    def test_the_state_values_are_their_names(self):
        self.assertEqual(len(State), 15)
        for state in State:
            self.assertEqual(state.value, state.name.lower())

    def test_the_runtime_task_statuses_are_all_mapped(self):
        written = _assigned("runtime.py", r'task\.status = "([a-z_]+)"')
        written |= {"planned"}  # task.Task's default
        self.assertEqual(set(lc.RUNTIME_TASK), written)

    def test_the_stored_task_statuses_are_all_mapped_in_order(self):
        self.assertEqual(tuple(lc.STORED_TASK), ("created", "planned", "awaiting_approval", "running", "verifying",
                                                 "completed", "failed", "cancelled", "interrupted"))
        moved = _assigned("orchestrator.py", r'move\(task, "([a-z_]+)"') | _assigned("longtask.py",
                                                                                  r'move\(task, "([a-z_]+)"')
        self.assertLessEqual(moved, set(lc.STORED_TASK))

    def test_the_step_states_are_all_mapped_in_order(self):
        self.assertEqual(tuple(lc.STORED_STEP), ("pending", "running", "verified", "failed", "skipped"))
        marked = _assigned("orchestrator.py", r'_mark\(task, index, "([a-z_]+)"')
        self.assertLessEqual(marked, set(lc.STORED_STEP))

    def test_every_outcome_is_mapped(self):
        self.assertEqual(set(lc.OUTCOME), {outcome.value for outcome in Outcome})

    def test_the_autopilot_states_are_all_mapped(self):
        written = _assigned("autopilot.py", r'session\.state = "([a-z_]+)"') | {"created"}
        self.assertEqual(set(lc.AUTOPILOT), written)

    def test_the_mapping_table(self):
        rows = {
            State.WAITING_APPROVAL: (lc.RUNTIME_TASK["awaiting_confirmation"], lc.STORED_TASK["awaiting_approval"],
                                     lc.OUTCOME["waiting_approval"], lc.AUTOPILOT["waiting"]),
            State.COMPLETED: (lc.RUNTIME_TASK["verified"], lc.STORED_TASK["completed"], lc.STORED_STEP["verified"],
                              lc.OUTCOME["succeeded"], lc.AUTOPILOT["completed"]),
            State.READY: (lc.RUNTIME_TASK["planned"], lc.STORED_TASK["planned"], lc.STORED_STEP["pending"],
                          lc.AUTOPILOT["planned"]),
            State.BLOCKED: (lc.RUNTIME_TASK["blocked"], lc.RUNTIME_TASK["rejected"], lc.RUNTIME_TASK["expired"],
                            lc.OUTCOME["blocked"]),
            State.UNCONFIRMED: (lc.OUTCOME["unknown"],),
            State.PREVIEWED: (lc.RUNTIME_TASK["preview"],),
            State.INTERRUPTED: (lc.STORED_TASK["interrupted"],),
            State.SKIPPED: (lc.STORED_STEP["skipped"],),
        }
        for state, mapped in rows.items():
            with self.subTest(state=state):
                self.assertEqual(set(mapped), {state})

    def test_every_state_has_some_existing_value(self):
        used = {state for table in (lc.RUNTIME_TASK, lc.STORED_TASK, lc.STORED_STEP, lc.OUTCOME, lc.AUTOPILOT)
                for state in table.values()}
        self.assertEqual(used, set(State))

    def test_the_tables_cannot_be_changed(self):
        with self.assertRaises(TypeError):
            lc.STORED_TASK["new"] = State.READY  # type: ignore[index]

    def test_groups(self):
        self.assertEqual(lc.LIVE | lc.SETTLED | {State.INTERRUPTED}, set(State))
        self.assertFalse(lc.LIVE & lc.SETTLED)
        self.assertEqual(lc.RESUMABLE, {State.INTERRUPTED, State.FAILED, State.WAITING_APPROVAL})
        self.assertEqual(lc.NOT_ACHIEVED, {State.FAILED, State.BLOCKED, State.UNCONFIRMED})
        self.assertEqual(lc.RESUME_FROM, {State.INTERRUPTED, State.FAILED})

    def test_names_keep_the_vocabularys_order(self):
        self.assertEqual(lc.names(lc.STORED_TASK, lc.LIVE),
                         ("created", "planned", "awaiting_approval", "running", "verifying"))
        self.assertEqual(lc.names(lc.STORED_TASK, lc.RESUMABLE), ("awaiting_approval", "failed", "interrupted"))


class TransitionTests(unittest.TestCase):
    def test_writing_the_same_state_again_is_always_allowed(self):
        for state in State:
            self.assertTrue(lc.can_move("task", state, state))
            self.assertTrue(lc.can_move("step", state, state))

    def test_every_live_task_may_be_interrupted(self):
        for state in lc.LIVE:
            self.assertTrue(lc.can_move("task", state, State.INTERRUPTED), state)

    def test_only_a_resume_leaves_a_settled_task(self):
        for state in lc.SETTLED:
            for after in State:
                if after is not state and lc.can_move("task", state, after):
                    self.assertIn(state, lc.RESUME_FROM, (state, after))

    def test_nothing_finished_starts_again(self):
        for before, after in [(State.COMPLETED, State.RUNNING), (State.BLOCKED, State.RUNNING),
                              (State.CANCELLED, State.READY), (State.UNCONFIRMED, State.RUNNING),
                              (State.PREVIEWED, State.RUNNING), (State.CREATED, State.COMPLETED)]:
            self.assertFalse(lc.can_move("task", before, after), (before, after))
        self.assertFalse(lc.can_move("step", State.COMPLETED, State.RUNNING))
        self.assertFalse(lc.can_move("step", State.SKIPPED, State.RUNNING))

    def test_the_moves_the_code_makes(self):
        for level, before, after in [("task", State.READY, State.RUNNING), ("task", State.RUNNING, State.VERIFYING),
                                     ("task", State.VERIFYING, State.WAITING_APPROVAL),
                                     ("task", State.WAITING_APPROVAL, State.RUNNING),
                                     ("task", State.INTERRUPTED, State.RUNNING), ("task", State.FAILED, State.RUNNING),
                                     ("step", State.RUNNING, State.READY), ("step", State.READY, State.SKIPPED)]:
            self.assertTrue(lc.can_move(level, before, after), (level, before, after))

    def test_an_unknown_level_is_refused(self):
        with self.assertRaises(ValueError):
            lc.can_move("job", State.READY, State.RUNNING)  # type: ignore[arg-type]


class AdoptionTests(unittest.TestCase):
    """The read-only users: their constants and replies are exactly as before."""

    def test_the_task_store_constants_are_the_old_literals(self):
        from voice_os import taskstore

        self.assertEqual(taskstore.STATUSES, ("created", "planned", "awaiting_approval", "running", "verifying",
                                              "completed", "failed", "cancelled", "interrupted"))
        self.assertEqual(taskstore.OPEN, frozenset({"created", "planned", "awaiting_approval", "running", "verifying"}))
        self.assertEqual(taskstore.STEP_STATES, ("pending", "running", "verified", "failed", "skipped"))
        self.assertEqual(set(taskstore.RESUMABLE), {"interrupted", "failed", "awaiting_approval"})

    def test_resumable_still_offers_interrupted_failed_and_waiting_tasks_only(self):
        from voice_os.taskstore import TaskStore

        for status, offered in [("interrupted", True), ("failed", True), ("awaiting_approval", True),
                                ("completed", False), ("cancelled", False), ("planned", False)]:
            with self.subTest(status=status):
                store = TaskStore(None)
                task = store.create("t1", "goal", ["open firefox", "open git hub"], [0, 0], "sentence", [None, None])
                store.move(task, status)
                found = store.resumable()
                self.assertEqual(found is not None and found.task_id == "t1", offered)

    def test_what_failed_skips_waits_and_stops_and_reports_the_rest(self):
        cases = [
            ({"approval": "pending", "verified": False, "outcome": "Say approve.", "evidence": "waiting"}, None),
            ({"approval": "cancelled", "verified": False, "outcome": "Stopped.", "evidence": "cancelled"}, None),
            ({"approval": "not_required", "verified": False, "outcome": "Would open.", "evidence": "dry run"}, None),
            ({"approval": "rejected", "verified": False, "outcome": "Rejected.", "evidence": "rejected"},
             "Rejected. Evidence: rejected."),
            ({"approval": "granted", "verified": False, "outcome": "Not seen.", "evidence": "timed out"},
             "Not seen. Evidence: timed out."),
            ({"approval": "not_required", "verified": False, "outcome": "No window.", "evidence": "no window"},
             "No window. Evidence: no window."),
            ({"approval": "not_required", "verified": True, "outcome": "Opened.", "evidence": "window"}, None),
        ]
        for record, said in cases:
            with self.subTest(record=record):
                log = AuditLog()
                log.append({"capability": "x", **record})
                self.assertEqual(log.last_failure(), said or "Nothing has failed.")

    def test_record_completed_is_recalls_rule(self):
        records = [
            {"goal": "Open firefox", "verified": True, "ts": "2026-11-11T10:00:00Z"},
            {"goal": "Preview", "verified": True, "dry_run": True, "ts": "2026-11-11T10:01:00Z"},
            {"goal": "Failed one", "verified": False, "ts": "2026-11-11T10:02:00Z"},
            {"goal": "No field", "ts": "2026-11-11T10:03:00Z"},
            {"goal": "Truthy only", "verified": "yes", "ts": "2026-11-11T10:04:00Z"},
        ]
        self.assertEqual([lc.record_completed(item) for item in records], [True, False, False, False, False])
        now = datetime(2026, 11, 11, 12, 0, tzinfo=timezone.utc)
        self.assertEqual(recent_actions(records, now), ["at 10:00 AM, open firefox"])


class _Recorder:
    """Every lifecycle transition made from src/voice_os (not from a test's own set-up), mapped to State."""

    def __init__(self) -> None:
        self.seen: Counter[tuple[str, State, State]] = Counter()
        self.unmapped: set[tuple[str, str]] = set()

    def note(self, level: str, table: Any, before: str, after: str) -> None:
        frame = sys._getframe(2)
        if f"{Path('src') / 'voice_os'}" not in frame.f_code.co_filename:
            return
        if before not in table or after not in table:
            self.unmapped.add((before, after))
            return
        self.seen[(level, table[before], table[after])] += 1


@contextmanager
def _recording(recorder: _Recorder) -> Iterator[None]:
    from voice_os import autopilot, task, taskstore

    store, setattrs = taskstore.TaskStore, {}
    move, mark = store.move, store.mark_step

    def moved(self: Any, item: Any, status: str, screen: str | None = None) -> None:
        recorder.note("task", lc.STORED_TASK, item.status, status)
        move(self, item, status, screen)

    def marked(self: Any, item: Any, index: int, state: str) -> None:
        if index < len(item.step_states):
            recorder.note("step", lc.STORED_STEP, item.step_states[index], state)
        mark(self, item, index, state)

    def watching(cls: type, attribute: str, table: Any) -> None:
        setattrs[cls] = cls.__setattr__

        def setattr_(self: Any, name: str, value: Any) -> None:
            if name == attribute and attribute in self.__dict__:
                recorder.note("task", table, self.__dict__[attribute], value)
            object.__setattr__(self, name, value)

        cls.__setattr__ = setattr_  # type: ignore[method-assign,assignment]

    store.move, store.mark_step = moved, marked  # type: ignore[method-assign]
    watching(task.Task, "status", lc.RUNTIME_TASK)
    watching(autopilot.Session, "state", lc.AUTOPILOT)
    try:
        yield
    finally:
        store.move, store.mark_step = move, mark  # type: ignore[method-assign]
        for cls, original in setattrs.items():
            cls.__setattr__ = original  # type: ignore[method-assign]


class ConformanceTests(unittest.TestCase):
    # test_supervise is left out: one of its tests appends steps to a finished task and runs it directly
    # (EXECUTION_STATE_MACHINE §4), which no production path does.
    MODULES = ("tests.test_orchestrator", "tests.test_longtask", "tests.test_task_approvals", "tests.test_step_tokens",
               "tests.test_autonomy")

    def test_every_transition_the_code_makes_is_allowed(self):
        recorder = _Recorder()
        suite = unittest.defaultTestLoader.loadTestsFromNames(self.MODULES)
        with _recording(recorder):
            result = unittest.TextTestRunner(stream=io.StringIO(), verbosity=0).run(suite)
        self.assertTrue(result.wasSuccessful(), [str(item[1])[:300] for item in result.failures + result.errors])
        self.assertGreater(result.testsRun, 100)
        self.assertEqual(recorder.unmapped, set())
        refused = {key: count for key, count in recorder.seen.items() if not lc.can_move(*key)}
        self.assertEqual(refused, {})
        levels = {level for level, _before, _after in recorder.seen}
        self.assertEqual(levels, {"task", "step"})


if __name__ == "__main__":
    unittest.main()
