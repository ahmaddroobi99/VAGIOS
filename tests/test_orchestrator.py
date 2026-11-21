"""The task orchestrator and the task store: states, limits, cancellation, approval, crash and resume.

Steps are plain functions or the fake desktop; the store is a temporary
SQLite file or memory. Nothing touches the real desktop.
"""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from tests.test_browse import BrowserDesk, BrowserScreen
from tests.test_controls import _actor
from voice_os.orchestrator import MAX_STEPS, Hooks, Orchestrator, check_limits
from voice_os.taskstore import TaskStore


def _ok(step: str) -> tuple[str, list[dict]]:
    return f"Did {step}.", [{"capability": "x", "verified": True, "outcome": f"Did {step}.", "tier": 1}]


class Run:
    """A fake actor: each step succeeds unless told otherwise; a flag stands for the Stop button."""

    def __init__(self, fail: str = "", stop_after: str = "", wait_on: str = "") -> None:
        self.ran: list[str] = []
        self.stopped = False
        self.fail, self.stop_after, self.wait_on = fail, stop_after, wait_on
        self.waiting = False

    def __call__(self, step: str) -> tuple[str, list[dict]]:
        self.ran.append(step)
        if step == self.fail:
            return "That did not work.", [{"capability": "x", "verified": False, "outcome": "That did not work.",
                                           "evidence": "title stayed", "approval": "not_required"}]
        if step == self.wait_on:
            self.waiting = True
            return "Say approve to close it.", [{"capability": "x", "verified": False, "approval": "pending",
                                                 "outcome": "Say approve to close it.", "evidence": "waiting"}]
        if step == self.stop_after:
            self.stopped = True
        return _ok(step)

    def hooks(self) -> Hooks:
        return Hooks(run=self, cancelled=lambda: self.stopped, waiting=lambda: self.waiting, drafting=lambda: False)


STEPS = ["open firefox", "open git hub", "find my classroom os repository", "open its read me", "explain the project architecture"]


class OrchestratorTests(unittest.TestCase):
    def test_a_task_runs_in_order_and_every_step_is_recorded_verified(self):
        run, store = Run(), TaskStore(None)
        said = Orchestrator(run.hooks(), store).start("the demo", STEPS[:2])
        self.assertEqual(said, "Done, 2 steps. Did open firefox. Did open git hub.")
        task = store.recent(1)[0]
        self.assertEqual((task.status, task.step_states), ("completed", ["verified", "verified"]))

    def test_stop_at_step_two_of_five_runs_no_later_step(self):
        run, store = Run(stop_after="open git hub"), TaskStore(None)
        said = Orchestrator(run.hooks(), store).start("the demo", STEPS)
        self.assertEqual(said, "Stopped after 1 of 5 steps.")
        self.assertEqual(run.ran, STEPS[:2])
        self.assertEqual(store.recent(1)[0].status, "cancelled")

    def test_a_failed_check_stops_the_task_and_says_what_did_not_run(self):
        run, store = Run(fail="open git hub"), TaskStore(None)
        said = Orchestrator(run.hooks(), store).start("the demo", STEPS[:3])
        self.assertEqual(said, "Step 2, open git hub: That did not work. I did not run: find my classroom os repository. "
                               "Once that is fixed, say resume the task to try again from step 2.")
        self.assertEqual(store.recent(1)[0].step_states, ["verified", "failed", "pending"])
        self.assertEqual(store.resumable().next_index(), 1)

    def test_a_failed_last_step_offers_no_retry(self):
        run, store = Run(fail="find my classroom os repository"), TaskStore(None)
        said = Orchestrator(run.hooks(), store).start("the demo", STEPS[:3])
        self.assertNotIn("resume the task", said)

    def test_limits_refuse_a_task_before_anything_runs(self):
        self.assertIn(f"at most {MAX_STEPS}", check_limits(["scroll down"] * (MAX_STEPS + 1)))
        self.assertIn("repeats scroll down", check_limits(["scroll down"] * 4))
        self.assertEqual(check_limits(["scroll down"] * 3), "")
        run = Run()
        Orchestrator(run.hooks(), TaskStore(None)).start("too long", ["open firefox"] * 11)
        self.assertEqual(run.ran, [])

    def test_an_approved_step_lets_the_task_go_on_and_a_rejected_one_ends_it(self):
        run, store = Run(wait_on="close this window"), TaskStore(None)
        orchestrator = Orchestrator(run.hooks(), store)
        said = orchestrator.start("tidy", ["open firefox", "close this window", "open git hub"])
        # What ran before the question is said first (2026-11-01), then the question.
        self.assertEqual(said, "Did open firefox. Say approve to close it. After that, I continue with: open git hub.")
        self.assertEqual(store.recent(1)[0].status, "awaiting_approval")
        run.waiting = False
        said = orchestrator.after_approval([{"capability": "x", "verified": True, "outcome": "Closed."}], "Closed.")
        self.assertEqual(said, "Done, the last 1 of 3 steps. Did open git hub.")
        self.assertEqual(store.recent(1)[0].step_states, ["verified", "verified", "verified"])
        run, store = Run(wait_on="close this window"), TaskStore(None)
        orchestrator = Orchestrator(run.hooks(), store)
        orchestrator.start("tidy", ["open firefox", "close this window", "open git hub"])
        self.assertEqual(orchestrator.after_rejection(), "I did not run: open git hub.")
        self.assertEqual(run.ran, ["open firefox", "close this window"])
        self.assertEqual(store.recent(1)[0].status, "cancelled")


class PauseTests(unittest.TestCase):
    def test_pause_holds_the_task_before_its_next_step_which_neither_runs_nor_fails(self):
        run, store, paused = Run(), TaskStore(None), [False]

        def run_then_pause(step: str) -> tuple[str, list[dict]]:
            said = run(step)
            paused[0] = True  # the window's Pause, pressed while the first step ran
            return said

        hooks = run.hooks()
        hooks.run, hooks.paused = run_then_pause, lambda: paused[0]
        said = Orchestrator(hooks, store).start("the demo", STEPS[:3])
        # Before this fix the next steps ran anyway; through the actor each was refused ("Voice OS is paused.") and
        # recorded failed.
        self.assertEqual(run.ran, STEPS[:1])
        self.assertEqual(said, "Did open firefox. Paused before step 2 of 3, open git hub. Resume listening, then say "
                               "resume the task.")
        task = store.recent(1)[0]
        self.assertEqual((task.status, task.step_states), ("interrupted", ["verified", "pending", "pending"]))
        self.assertEqual(store.resumable().next_index(), 1)


class DryRunTests(unittest.TestCase):
    def test_a_dry_run_previews_every_step_and_runs_none(self):
        def preview(step):
            return f"{step} would run.", [{"capability": "x", "verified": False, "approval": "not_required",
                                           "outcome": f"{step} would run.", "evidence": "dry run", "dry_run": True}]

        store = TaskStore(None)
        hooks = Hooks(run=preview, cancelled=lambda: False, waiting=lambda: False, drafting=lambda: False)
        said = Orchestrator(hooks, store).start("demo", ["open firefox", "open git hub"])
        self.assertEqual(said, "Dry run, 2 steps; nothing ran. open firefox would run. open git hub would run.")
        self.assertEqual(store.recent(1)[0].step_states, ["skipped", "skipped"])


class CrashTests(unittest.TestCase):
    def test_a_crash_leaves_an_interrupted_task_that_resumes_after_its_last_verified_step(self):
        path = Path(tempfile.mkdtemp()) / "tasks.sqlite3"
        store = TaskStore(path)
        task = store.create("abc123", "the demo", STEPS[:3], [1, 1, 1], "sentence")
        store.move(task, "planned")
        store.move(task, "running")
        store.mark_step(task, 0, "verified")
        store.mark_step(task, 1, "verified")
        # The process dies here, during step 3. A new window starts:
        self.assertEqual(TaskStore(path).interrupt_open(), 1)
        restarted = TaskStore(path)
        stored = restarted.get("abc123")
        assert stored is not None
        self.assertEqual((stored.status, stored.next_index()), ("interrupted", 2))
        self.assertEqual(path.stat().st_mode & 0o777, 0o600)

    def test_resume_asks_first_and_never_repeats_verified_steps(self):
        path = Path(tempfile.mkdtemp()) / "tasks.sqlite3"
        store = TaskStore(path)
        task = store.create("abc123", "look around", ["open git hub", "what windows are open", "what windows are open"],
                            [1, 0, 0], "sentence")
        store.move(task, "planned")
        store.move(task, "running")
        store.mark_step(task, 0, "verified")
        store.mark_step(task, 1, "running")
        desk = BrowserDesk(["GitHub"])
        actor = _actor(desk, screen=BrowserScreen(desk, {}), tasks=path)
        self.assertEqual(actor.interrupted_at_start, 1)
        said = actor.accept("resume the task")
        self.assertIn("Task: look around. 1 of 3 steps are done.", said)
        self.assertIn("Step 2, what windows are open, was running when it stopped and may have happened", said)
        self.assertTrue(said.endswith("Say approve to continue from step 2, or reject."), said)
        self.assertEqual(actor.runtime.audit.records, [])
        said = actor.accept("approve")
        self.assertTrue(said.startswith("Done, the last 2 of 3 steps."), said)
        capabilities = [record["capability"] for record in actor.runtime.audit.records]
        # "open git hub" was verified before the crash and did not run again.
        self.assertEqual(capabilities, ["list_windows", "list_windows"])
        self.assertEqual(actor.accept("resume the task"), "There is no interrupted task to resume.")

    def test_approving_a_resume_never_approves_a_step_that_then_waits_for_its_own_approve(self):
        import voice_os.windows as windows
        from tests.test_windows import WindowDesk

        self.addCleanup(setattr, windows, "CLOSE_SECONDS", windows.CLOSE_SECONDS)
        windows.CLOSE_SECONDS = 0.2
        path = Path(tempfile.mkdtemp()) / "tasks.sqlite3"
        store = TaskStore(path)
        task = store.create("abc123", "look and close", ["what windows are open", "close this window",
                                                         "what windows are open"], [0, 2, 0], "sentence")
        store.move(task, "planned")
        store.move(task, "running")
        store.mark_step(task, 0, "running")
        desk = WindowDesk()
        actor = _actor(desk, screen=BrowserScreen(desk, {}), tasks=path)
        actor.accept("resume the task")
        open_windows = desk.stacking()
        said = actor.accept("approve")
        self.assertIn("Say approve to close", said)
        # Before 2026-11-02 this approve also counted for the close: step 2 was marked verified though it never ran.
        stored = TaskStore(path).get("abc123")
        assert stored is not None
        self.assertEqual((stored.status, stored.step_states), ("awaiting_approval", ["verified", "pending", "pending"]))
        self.assertEqual(desk.stacking(), open_windows)
        actor.accept("approve")
        stored = TaskStore(path).get("abc123")
        assert stored is not None
        self.assertEqual((stored.status, stored.step_states), ("completed", ["verified", "verified", "verified"]))
        self.assertEqual(len(desk.stacking()), len(open_windows) - 1)

    def test_a_crash_while_an_approved_step_runs_leaves_it_as_may_have_happened(self):
        import shutil

        from tests.test_clicks import _setup, _word

        folder = Path(tempfile.mkdtemp())
        path, at_click = folder / "tasks.sqlite3", folder / "at-click.sqlite3"
        page = ([_word("Download", 400, 500, 1)], "navigator firefox_firefox", "Get the app - Mozilla Firefox")
        desk, wid, actor = _setup(*page, tasks=path)
        actor._run_steps(["click download", "what windows are open"], goal="get the app")

        def clicked(x, y):
            # Voice OS is killed while the approved click runs: this copy of the task store is what is left.
            shutil.copy(path, at_click)
            desk.windows[wid].update(title="Thanks for downloading - Mozilla Firefox")

        desk.on_click = clicked
        self.assertTrue(actor.accept("approve submit").startswith("Clicked download in Firefox."))
        left = TaskStore(at_click).get(actor.tasks.recent(1)[0].task_id)
        assert left is not None
        self.assertEqual((left.status, left.step_states), ("running", ["running", "pending"]))
        later_desk, _wid, later = _setup(*page, tasks=at_click)
        said = later.accept("resume the task")
        # Before 2026-11-02 the step was still "pending" there: "Next is step 1, click download.", and a second
        # approve submit downloaded it again.
        self.assertIn("Step 1, click download, was running when it stopped and may have happened; check it first.", said)
        self.assertEqual(later_desk.clicks, [])

    def test_history_and_forgetting_need_no_guessing(self):
        desk = BrowserDesk(["GitHub"])
        actor = _actor(desk, screen=BrowserScreen(desk, {}), tasks=Path(tempfile.mkdtemp()) / "tasks.sqlite3")
        self.assertEqual(actor.accept("task history"), "There are no tasks of several steps on record.")
        actor._run_steps(["what windows are open", "what windows are open"], goal="look twice")
        self.assertEqual(actor.accept("task history"), "Most recent first. look twice: completed, 2 of 2 steps done.")
        said = actor.accept("forget my task history")
        # Deleting stored tasks is tier 3 (sec-s2-approvals-and-audit, 2026-11-11): approve submit, not approve.
        self.assertEqual(said, "Say approve submit to delete 1 stored task from state/tasks.sqlite3. "
                               "The audit log is kept.")
        self.assertEqual(actor.accept("reject"), "Rejected. Nothing ran.")
        self.assertEqual(actor.tasks.count(), 1)
        actor.accept("forget my task history")
        self.assertEqual(actor.accept("approve submit"), "Deleted 1 stored tasks. The audit log is kept.")
        self.assertEqual(actor.tasks.count(), 0)


if __name__ == "__main__":
    unittest.main()


class ValidationTests(unittest.TestCase):
    """Every step is checked before the first runs; a resumed task is checked again."""

    def _actor(self, path: Path | None = None):
        desk = BrowserDesk(["New Tab"])
        return desk, _actor(desk, screen=BrowserScreen(desk, {}), spawn=lambda argv: desk._show("GitHub"), tasks=path)

    def test_a_forbidden_step_anywhere_refuses_the_whole_task_before_anything_runs(self):
        desk, actor = self._actor()
        said = actor.accept("open git hub and run apt upgrade")
        self.assertTrue(said.startswith("Step 2, run apt upgrade:"), said)
        self.assertTrue(said.endswith("I did not start the task, so nothing ran."), said)
        self.assertEqual(desk.keys, [])
        self.assertEqual(actor.runtime.audit.records, [])
        self.assertEqual(actor.tasks.count(), 0)

    def test_the_stored_task_holds_each_steps_tier_from_the_registry(self):
        _desk, actor = self._actor()
        actor.accept("open git hub and close this window")
        stored = actor.tasks.recent(1)[0]
        self.assertEqual(stored.tiers, [1, 2])
        self.assertEqual(stored.status, "awaiting_approval")

    def test_a_missing_capability_or_a_refusal_from_the_check_stops_the_task(self):
        run = Run()
        hooks = run.hooks()
        hooks.check = lambda step: (0, "That is not a command I can run.") if step == "fly" else (1, "")
        said = Orchestrator(hooks, TaskStore(None)).start("demo", ["open firefox", "fly", "open git hub"])
        self.assertEqual(said, "Step 2, fly: That is not a command I can run. I did not start the task, so nothing ran.")
        self.assertEqual(run.ran, [])

    def test_an_unconfirmed_step_ends_the_task_and_resume_warns_it_may_have_happened(self):
        store = TaskStore(None)

        def timeout(step):
            if step == "open git hub":
                return "That timed out.", [{"capability": "open_site", "verified": False, "evidence": "timeout",
                                            "approval": "not_required", "outcome": "That timed out."}]
            return _ok(step)

        hooks = Hooks(run=timeout, cancelled=lambda: False, waiting=lambda: False, drafting=lambda: False)
        said = Orchestrator(hooks, store).start("demo", ["open firefox", "open git hub", "open its read me"])
        self.assertEqual(said, "Step 2, open git hub: That timed out. I could not confirm it, so I stopped and will not "
                               "repeat it. I did not run: open its read me.")
        task = store.recent(1)[0]
        self.assertEqual((task.status, task.step_states), ("failed", ["verified", "running", "pending"]))
        self.assertEqual(store.resumable(), task)

    def test_an_autopilot_round_that_its_plan_went_on_past_is_not_resumed_on_its_own(self):
        store = TaskStore(Path(tempfile.mkdtemp()) / "tasks.sqlite3")
        older = store.create("old000000000", "list windows", ["what windows are open"], [0], "sentence")
        store.move(older, "planned")
        store.move(older, "failed")
        first = store.create("a1b2c3d4e5f6-1", "plan", ["open you tube", "open my documents folder"], [1, 1], "autopilot")
        store.mark_step(first, 0, "failed")
        store.move(first, "planned")
        store.move(first, "failed")
        # While it is the plan's last round, resuming it tries the failed step and what never ran after it.
        self.assertEqual(store.resumable(), first)
        later = store.create("a1b2c3d4e5f6-2", "plan", ["open my documents folder"], [1], "autopilot")
        store.move(later, "planned")
        store.move(later, "running")
        store.mark_step(later, 0, "verified")
        store.move(later, "completed")
        # The plan ran the folder step in round 2: round 1 is passed, and an older task of its own is found instead.
        self.assertEqual(store.resumable(), older)
        # Another plan's rounds, and a sentence task whose id has a dash, are not affected.
        other = store.create("ffffffffffff-1", "plan two", ["open you tube"], [1], "autopilot")
        store.move(other, "interrupted")
        self.assertEqual(store.resumable(), other)
        dashed = store.create("my-task-1", "typed", ["open you tube"], [1], "sentence")
        store.create("my-task-2", "typed", ["open you tube"], [1], "sentence")
        store.move(dashed, "planned")
        store.move(dashed, "failed")
        self.assertEqual(store.resumable(), dashed)

    def test_a_resumed_task_is_checked_again(self):
        path = Path(tempfile.mkdtemp()) / "tasks.sqlite3"
        store = TaskStore(path)
        task = store.create("abc", "clean up", ["open git hub", "delete everything in downloads"], [1, 4], "sentence")
        store.move(task, "planned")
        store.move(task, "running")
        store.mark_step(task, 0, "verified")
        _desk, actor = self._actor(path)
        said = actor.accept("resume the task")
        self.assertTrue(said.startswith("I cannot resume clean up. Step 2, delete everything in downloads:"), said)
        self.assertIsNone(actor.approvals.waiting())
        self.assertEqual(actor.accept("approve"), "There is nothing to approve.")
        self.assertEqual(actor.runtime.audit.records, [])


class NoEvidenceTests(unittest.TestCase):
    def test_a_last_step_that_recorded_nothing_is_never_reported_done(self):
        store = TaskStore(None)

        def run(step):
            return (f"Did {step}.", _ok(step)[1]) if step == "open firefox" else ("I will not do that.", [])

        hooks = Hooks(run=run, cancelled=lambda: False, waiting=lambda: False, drafting=lambda: False)
        said = Orchestrator(hooks, store).start("demo", ["open firefox", "do the last thing"])
        self.assertEqual(said, "Step 2, do the last thing: I will not do that. I could not check it.")
        self.assertEqual(store.recent(1)[0].status, "failed")


class PapersRestartTests(unittest.TestCase):
    """The papers recipe on the Phase 7 stand-ins (tests.test_phase7_flow), cut off by a crash while its save waits for
    approve: a new Voice OS on the same state folder goes on with the kept plan from the save, through the real actor,
    orchestrator, task store and context store, and runs nothing again that was done before the crash. (Going on past
    a web step that had not finished needs the browser's place in its pages, which a restart does not keep: Phase 8.)"""

    def setUp(self):
        from tests.test_phase7_flow import ResearchFlowTests

        ResearchFlowTests.setUp(self)  # self.state (the state folder) and self.home (a temporary home)

    def _actor(self, model):
        from tests.test_phase7_flow import ResearchFlowTests

        actor, _desk, spawned = ResearchFlowTests._actor(self, model)
        actor.autopilot.store = self.state / "autopilot.json"
        return actor, spawned

    def test_a_restart_at_the_save_approval_goes_on_from_the_save_and_repeats_nothing(self):
        from tests.test_autonomy import Scripted
        from tests.test_phase7_flow import CHECK, FIRST, GOAL, SECOND, TUTORIAL, WIKI

        actor, _spawned = self._actor(Scripted(FIRST, SECOND))
        self.assertIn("Say approve to", actor.accept(GOAL))
        self.assertTrue((self.state / "autopilot.json").exists())
        # Voice OS dies here, before the approve; a new one starts on the same state folder.
        later, spawned = self._actor(Scripted(CHECK))
        mark = later.runtime.audit.mark()
        self.assertIn("continue the plan", later.resume_hint())
        said = later.accept("continue the plan")
        self.assertIn("will hold 2 summaries (Kalman Filter Tutorial; Kalman filter - Wikipedia)", said)
        notes = self.home / "Documents"
        self.assertEqual([path.name for path in notes.glob("kalman*")], [])
        said = later.accept("approve")
        self.assertEqual((notes / "kalman-filter-notes.txt").read_text(encoding="utf-8"),
                         f"Kalman Filter Tutorial\n{TUTORIAL}\n{FIRST}\n\nKalman filter - Wikipedia\n{WIKI}\n{SECOND}\n")
        self.assertIn("checked", said)
        # Nothing done before the crash ran again: no search, pick or summary, only the save.
        self.assertEqual((spawned, {record.get("capability") for record in later.runtime.audit.since(mark)}),
                         ([], {"save_summary_file"}))
        self.assertFalse((self.state / "autopilot.json").exists())
        self.assertEqual((later.resume_hint(), later.accept("resume the task")),
                         ("", "There is no interrupted task to resume."))
