"""The one execution lifecycle (voice_os.lifecycle_states; docs/gios/phase-b/EXECUTION_STATE_MACHINE.md).

Checks that the module is a leaf, that each of the five existing vocabularies maps every one of its values (read from
the source, so a new status cannot be added without a mapping), that the task store's constants it now derives are
exactly the old literals, that "what failed" and "what was i doing" answer as before, and that every transition the
code makes while the orchestrator, long-task, approval, step-token and autonomy tests run is an allowed one.
"""

from __future__ import annotations

import ast
import io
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
from tests.grants import with_grant

SOURCE = Path(__file__).resolve().parents[1] / "src" / "voice_os"


def _literals(node: ast.AST | None) -> set[str]:
    """The strings an expression can be: a literal, or either branch of a conditional ("a" if … else "b")."""
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return {node.value}
    if isinstance(node, ast.IfExp):
        return _literals(node.body) | _literals(node.orelse)
    return set()


def _trees(*modules: str) -> Iterator[ast.AST]:
    for module in modules or tuple(path.name for path in sorted(SOURCE.glob("*.py"))):
        yield ast.parse((SOURCE / module).read_text(encoding="utf-8"))


def _assigned(attribute: str, *modules: str) -> set[str]:
    """Every string written to ``<anything>.<attribute>`` in those modules, in any assignment form."""
    found: set[str] = set()
    for tree in _trees(*modules):
        for node in ast.walk(tree):
            if isinstance(node, (ast.Assign, ast.AnnAssign)):
                targets = node.targets if isinstance(node, ast.Assign) else [node.target]
                if any(isinstance(target, ast.Attribute) and target.attr == attribute for target in targets):
                    found |= _literals(node.value)
    return found


def _built(name: str, position: int, keyword: str) -> set[str]:
    """Every string given to ``name(…)`` as argument ``position`` or as ``keyword=`` anywhere in voice_os."""
    found: set[str] = set()
    for tree in _trees():
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == name:
                if len(node.args) > position:
                    found |= _literals(node.args[position])
                found |= {text for item in node.keywords if item.arg == keyword for text in _literals(item.value)}
    return found


def _passed(method: str, position: int, *modules: str) -> set[str]:
    """Every string passed as argument ``position`` of a call to ``<anything>.<method>(…)`` in those modules (all of
    voice_os when none is named)."""
    found: set[str] = set()
    for tree in _trees(*modules):
        for node in ast.walk(tree):
            if (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == method
                    and len(node.args) > position):
                found |= _literals(node.args[position])
    return found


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
        written = _assigned("status", "runtime.py", "orchestrator.py", "ptt.py", "actorschedules.py", "engine.py")
        written |= {"planned"}  # task.Task's default
        self.assertEqual(set(lc.RUNTIME_TASK), written)

    def test_the_stored_task_statuses_are_all_mapped_in_order(self):
        self.assertEqual(tuple(lc.STORED_TASK), ("created", "planned", "awaiting_approval", "running", "verifying",
                                                 "completed", "failed", "cancelled", "interrupted"))
        moved = _passed("move", 1)  # TaskStore.move(task, status, …) anywhere; window moves pass numbers
        self.assertIn("cancelled", moved)
        self.assertLessEqual(moved, set(lc.STORED_TASK))

    def test_the_step_states_are_all_mapped_in_order(self):
        self.assertEqual(tuple(lc.STORED_STEP), ("pending", "running", "verified", "failed", "skipped"))
        marked = _passed("_mark", 2, "orchestrator.py") | _passed("mark_step", 2) | _built("Resumption", 4, "mark")
        self.assertIn("verified", _built("Resumption", 4, "mark"))  # supervise's retry whose check found the effect
        marked |= {"skipped"}  # longtask.Resumption.mark's default
        self.assertLessEqual(marked, set(lc.STORED_STEP))

    def test_every_outcome_is_mapped(self):
        self.assertEqual(set(lc.OUTCOME), {outcome.value for outcome in Outcome})

    def test_the_autopilot_states_are_all_mapped(self):
        # Session.state: any ".state =" of autopilot.py, and the actor's (ptt.py: plan.state = "cancelled").
        written = _assigned("state", "autopilot.py", "ptt.py") | {"created"}  # the dataclass default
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
            for level in ("command", "task", "step"):
                self.assertTrue(lc.can_move(level, state, state))

    def test_a_command_goes_on_to_its_next_step_after_a_verified_one(self):
        # runtime.Runtime._execute (runtime.py:548-552): Task.status "verified" is the last step's, not the command's.
        for after in (State.WAITING_APPROVAL, State.FAILED, State.BLOCKED, State.CANCELLED):
            self.assertTrue(lc.can_move("command", State.COMPLETED, after), after)
            self.assertFalse(lc.can_move("task", State.COMPLETED, after), after)
        self.assertFalse(lc.can_move("command", State.PREVIEWED, State.RUNNING))

    def test_every_open_stored_task_may_be_interrupted(self):
        # TaskStore.interrupt_open (taskstore.py:363-374) at start, over taskstore.OPEN.
        for name in lc.names(lc.STORED_TASK, lc.LIVE):
            self.assertTrue(lc.can_move("task", lc.STORED_TASK[name], State.INTERRUPTED), name)

    def test_a_verified_command_is_not_settled_at_its_own_level(self):
        # SETTLED is a task- and step-level rule: a command's "verified" is its last step's (finding 8).
        self.assertTrue(lc.can_move("command", State.COMPLETED, State.FAILED))
        for level in ("task", "step"):
            for state in lc.SETTLED - lc.RESUME_FROM:
                self.assertFalse(any(lc.can_move(level, state, after) for after in State if after is not state),
                                 (level, state))

    def test_each_vocabulary_names_its_level(self):
        self.assertEqual(lc.level_of(lc.RUNTIME_TASK), "command")
        self.assertEqual(lc.level_of(lc.STORED_TASK), "task")
        self.assertEqual(lc.level_of(lc.AUTOPILOT), "task")
        self.assertEqual(lc.level_of(lc.STORED_STEP), "step")
        # An outcome is read from a step's records; it has no moves of its own.
        with self.assertRaises(ValueError):
            lc.level_of(lc.OUTCOME)
        with self.assertRaises(ValueError):
            lc.level_of(dict(lc.STORED_TASK))  # a copy is not a vocabulary of this module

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

    def test_moves_no_code_makes_are_refused(self):
        # Review of 2026-11-11: no writer at 5f3afbf (EXECUTION_STATE_MACHINE §3.1, §3.3).
        for level, before, after in [("task", State.CREATED, State.FAILED), ("task", State.CREATED, State.BLOCKED),
                                     ("task", State.READY, State.PAUSED),
                                     ("task", State.RECOVERING, State.WAITING_APPROVAL),
                                     ("task", State.PAUSED, State.RECOVERING),
                                     ("task", State.PAUSED, State.WAITING_APPROVAL),
                                     ("task", State.INTERRUPTED, State.READY),
                                     ("task", State.INTERRUPTED, State.FAILED),
                                     ("task", State.FAILED, State.READY),
                                     # Only a planned command (V1, level "command") makes these:
                                     ("task", State.READY, State.WAITING_APPROVAL),
                                     ("task", State.READY, State.COMPLETED), ("task", State.READY, State.BLOCKED),
                                     ("task", State.READY, State.PREVIEWED),
                                     ("task", State.WAITING_APPROVAL, State.BLOCKED)]:
            self.assertFalse(lc.can_move(level, before, after), (level, before, after))

    def test_a_resume_with_nothing_left_completes_the_task(self):
        # longtask.LongTasks.go_on (longtask.py:362-364) from any status TaskStore.resumable offers.
        for before in lc.RESUMABLE:
            self.assertTrue(lc.can_move("task", before, State.COMPLETED), before)

    def test_an_unknown_level_is_refused(self):
        with self.assertRaises(ValueError):
            lc.can_move("job", State.READY, State.RUNNING)  # type: ignore[arg-type]

    def test_after_approval_called_directly_marks_a_pending_step(self):
        # orchestrator.after_approval (:423 verified, :433 failed) when no approving() came first: direct calls only.
        self.assertTrue(lc.can_move("step", State.READY, State.COMPLETED))
        self.assertTrue(lc.can_move("step", State.READY, State.FAILED))
        self.assertTrue(lc.can_move("task", State.WAITING_APPROVAL, State.FAILED))  # :434, the same call

    def test_after_approval_called_directly_on_a_failed_step_makes_allowed_moves(self):
        from tests.test_orchestrator import Run
        from voice_os.orchestrator import Orchestrator
        from voice_os.taskstore import TaskStore

        run, store = Run(wait_on="close this window"), TaskStore(None)
        orchestrator = Orchestrator(run.hooks(), store)
        orchestrator.start("tidy", ["open firefox", "close this window", "open git hub"])
        run.waiting = False
        recorder = _Recorder()
        with _recording(recorder):
            said = orchestrator.after_approval([{"capability": "x", "verified": False, "outcome": "No.",
                                                 "evidence": "title stayed", "approval": "granted"}], "No.")
        self.assertEqual(said, "I did not run: open git hub.")
        self.assertEqual(dict(recorder.seen), {("step", State.READY, State.FAILED): 1,
                                               ("task", State.WAITING_APPROVAL, State.FAILED): 1})
        self.assertEqual([key for key in recorder.seen if not lc.can_move(*key)], [])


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
                _walk(store, task, status)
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


def _walk(store: Any, task: Any, status: str) -> None:
    """Move a stored task to ``status`` by the shortest path of moves the task store allows (no resume edges), as
    orchestrator.start does (created, then planned, then on): the store refuses any other (GIOS Phase C unit 2)."""
    goal = lc.STORED_TASK[status]
    paths = {lc.STORED_TASK[task.status]: [task.status]}
    queue = [lc.STORED_TASK[task.status]]
    while queue and goal not in paths:
        here = queue.pop(0)
        if here in lc.RESUME_FROM:
            continue
        for name, state in lc.STORED_TASK.items():
            if state not in paths and lc.can_move("task", here, state):
                paths[state] = [*paths[here], name]
                queue.append(state)
    for name in paths[goal][1:]:
        store.move(task, name)


class _Recorder:
    """Every lifecycle transition made from src/voice_os (not from a test's own set-up), mapped to State."""

    def __init__(self) -> None:
        self.seen: Counter[tuple[str, State, State]] = Counter()
        self.unmapped: set[tuple[str, str]] = set()

    def note(self, table: Any, before: str, after: str) -> None:
        level = lc.level_of(table)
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
        recorder.note(lc.STORED_TASK, item.status, status)
        move(self, item, status, screen)

    def marked(self: Any, item: Any, index: int, state: str) -> None:
        if index < len(item.step_states):
            recorder.note(lc.STORED_STEP, item.step_states[index], state)
        mark(self, item, index, state)

    def watching(cls: type, attribute: str, table: Any) -> None:
        setattrs[cls] = cls.__setattr__

        def setattr_(self: Any, name: str, value: Any) -> None:
            if name == attribute and attribute in self.__dict__:
                recorder.note(table, self.__dict__[attribute], value)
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


class _Actor:
    """What LongTasks.go_on reads of the actor: its task store and the screen note."""

    def __init__(self) -> None:
        from voice_os.taskstore import TaskStore

        self.tasks = TaskStore(None)

    def _screen_note(self) -> str:
        return ""


class ResumeToTheEndTests(unittest.TestCase):
    """A resume whose last step was cut off and cannot be checked skips that step and stores the task completed
    (voice_os.longtask.plan_resume, the "check it yourself" end; LongTasks.go_on, "Nothing else was left to run")."""

    def test_a_resume_that_skips_the_last_step_finishes_the_task_by_an_allowed_move(self):
        from voice_os.longtask import LongTasks, plan_resume

        for status in ("interrupted", "failed", "awaiting_approval"):
            with self.subTest(status=status):
                actor = _Actor()
                store = actor.tasks
                task = store.create("t1", "goal", ["open firefox", "close this window"], [0, 2], "long", [None, None])
                store.mark_step(task, 0, "verified")
                store.mark_step(task, 1, "running")
                _walk(store, task, status)
                plan = plan_resume(task, None)
                self.assertEqual((plan.start, plan.skip, plan.found), (2, 1, False))
                recorder = _Recorder()
                with _recording(recorder):
                    said = LongTasks(actor).go_on(task, plan)
                self.assertEqual(said, "Done: goal. Nothing else was left to run.")
                self.assertEqual((task.status, task.step_states), ("completed", ["verified", "skipped"]))
                before = lc.STORED_TASK[status]
                self.assertEqual(dict(recorder.seen), {("step", State.RUNNING, State.SKIPPED): 1,
                                                       ("task", before, State.COMPLETED): 1})
                refused = [key for key in recorder.seen if not lc.can_move(*key)]
                self.assertEqual(refused, [])


class RetryOfAStepThatMayHaveHappenedTests(unittest.TestCase):
    """"Retry the failed step" on a step that wrote no record (marked failed, checkpointed unknown): Supervisor.check
    cannot tell whether it happened, so the retry skips it (supervise.py:383-384, applied at longtask.py:357) and
    goes on, or finishes the task when it was the last step (longtask.py:362-364; EXECUTION_STATE_MACHINE finding 7)."""

    def _failed_task(self, steps: list[str]) -> Any:
        from tests.test_supervise import MINIMIZE, Desktop

        fake = Desktop(self)
        actor = fake.actor
        real = actor.orchestrator.hooks.run

        def run(step: str) -> Any:
            if step == MINIMIZE:
                real(step)
                return "Minimized.", []  # it acted, but no record proves it
            return real(step)

        actor.orchestrator.hooks.run = run
        said = actor.accept(" then ".join(steps))
        self.assertIn("I could not check it", said)
        return actor

    def test_the_skipped_step_is_an_allowed_move_and_the_rest_runs(self):
        from tests.test_supervise import FILE, MINIMIZE

        actor = self._failed_task(["what windows are open", MINIMIZE, FILE])
        task = actor.tasks.recent(1)[0]
        self.assertEqual((task.status, task.step_states), ("failed", ["verified", "failed", "pending"]))
        self.assertIn("I cannot check it, so I will not run it again", actor.accept("retry the failed step"))
        recorder = _Recorder()
        with _recording(recorder):
            actor.accept("approve")
        task = actor.tasks.recent(1)[0]
        self.assertEqual((task.status, task.step_states), ("completed", ["verified", "skipped", "verified"]))
        self.assertIn(("step", State.FAILED, State.SKIPPED), recorder.seen)
        self.assertEqual([key for key in recorder.seen if not lc.can_move(*key)], [])

    def test_when_it_was_the_last_step_the_task_is_stored_completed(self):
        from tests.test_supervise import MINIMIZE

        actor = self._failed_task(["what windows are open", MINIMIZE])
        self.assertIn("Say approve to finish the task", actor.accept("retry the failed step"))
        recorder = _Recorder()
        with _recording(recorder):
            self.assertIn("Nothing else was left to run.", actor.accept("approve"))
        task = actor.tasks.recent(1)[0]
        # Completed although its last step was never seen to happen: finding 7.
        self.assertEqual((task.status, task.step_states), ("completed", ["verified", "skipped"]))
        self.assertEqual(dict(recorder.seen), {("step", State.FAILED, State.SKIPPED): 1,
                                               ("task", State.FAILED, State.COMPLETED): 1})
        self.assertEqual([key for key in recorder.seen if not lc.can_move(*key)], [])


class PauseDuringARecoveryTests(unittest.TestCase):
    """A plan's round fails, the autopilot recovers (recovering), and the person had paused during the round: the
    plan holds before going on (autopilot.py:742 → :765, then :656-657 → :751, recovering → paused)."""

    def test_recovering_then_paused_is_an_allowed_move(self):
        from tests.test_autonomy import Scripted, _plan
        from voice_os.autopilot import Autopilot, Hooks
        from voice_os.files import FileLibrary
        from voice_os.runtime import plan

        paused = {"now": False}

        def run_round(goal: str, phrases: list[str], tiers: list[int], task_id: str) -> tuple[str, str]:
            paused["now"] = True  # Pause pressed while the round ran
            return "It failed.", "failed"

        model = Scripted(_plan(["open youtube", "say what is open"], {"part": 1, "do": "open you tube"},
                               {"part": 2, "do": "what windows are open", "needs": ["s1"]}))
        hooks = Hooks(plan=lambda text: plan(text, FileLibrary(())), run_round=run_round, observe=lambda: "Firefox",
                      cancelled=lambda: False, inspect=lambda _task_id: ("failed", ["failed", "pending"]),
                      paused=lambda: paused["now"])
        recorder = _Recorder()
        with _recording(recorder):
            said = Autopilot(model, hooks).start("open youtube and say what is open")
        self.assertIn("Paused", said)
        self.assertIn(("task", State.RECOVERING, State.PAUSED), recorder.seen)
        self.assertEqual([key for key in recorder.seen if not lc.can_move(*key)], [])


class ConformanceTests(unittest.TestCase):
    """Runs six test modules and two runtime tests again (181 tests, about 25 s) under the recorder: add a module only
    knowing it runs twice in a full run."""

    MODULES = ("tests.test_orchestrator", "tests.test_longtask", "tests.test_task_approvals", "tests.test_step_tokens",
               "tests.test_autonomy", "tests.test_supervise")
    # None since GIOS Phase C unit 2: test_the_retry_cap_is_kept_with_the_task_across_its_continuations appended
    # steps to a finished task (completed → running), which the task store now refuses; it holds the task first.
    LEFT_OUT: frozenset[str] = frozenset()
    # A command of two steps whose second one times out or is stopped after the first was verified (command level:
    # completed → failed, completed → cancelled).
    COMMANDS = ("tests.test_cancel_safety.TimeoutLeavesOpenedAppsRunning",
                "tests.test_cancel_safety.StopDuringAPlan")

    def _suite(self) -> unittest.TestSuite:
        def flat(suite: unittest.TestSuite) -> Iterator[unittest.TestCase]:
            for item in suite:
                if isinstance(item, unittest.TestSuite):
                    yield from flat(item)
                else:
                    yield item

        cases = list(flat(unittest.defaultTestLoader.loadTestsFromNames(self.MODULES + self.COMMANDS)))
        kept = [case for case in cases if case.id().rsplit(".", 1)[-1] not in self.LEFT_OUT]
        self.assertEqual(len(cases) - len(kept), len(self.LEFT_OUT))
        return unittest.TestSuite(kept)

    @with_grant("cloud_send", "spawn")
    def test_every_transition_the_code_makes_is_allowed(self):
        recorder = _Recorder()
        suite = self._suite()
        with _recording(recorder):
            result = unittest.TextTestRunner(stream=io.StringIO(), verbosity=0).run(suite)
        self.assertTrue(result.wasSuccessful(), [str(item[1])[:300] for item in result.failures + result.errors])
        self.assertGreater(result.testsRun, 100)
        self.assertEqual(recorder.unmapped, set())
        refused = {key: count for key, count in recorder.seen.items() if not lc.can_move(*key)}
        self.assertEqual(refused, {})
        levels = {level for level, _before, _after in recorder.seen}
        self.assertEqual(levels, {"command", "task", "step"})
        self.assertIn(("command", State.COMPLETED, State.FAILED), recorder.seen)
        self.assertIn(("command", State.COMPLETED, State.CANCELLED), recorder.seen)


if __name__ == "__main__":
    unittest.main()
