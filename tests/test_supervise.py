"""Voice supervision of a running or paused task and bounded recovery by failure class (Phase 8 M8.3).

"Show me the plan", "pause the task", "resume this task", "retry the failed step", "why did it fail" and "what is done
and what is left" on the fake desktop (tests.test_windows.WindowDesk) with a real task store; recovery from a network
that is down, a page that failed and a browser that was not running, on plain orchestrator hooks and on the fake
browser (tests.test_browse). Nothing touches the real desktop, the network or files outside temporary folders.
"""

from __future__ import annotations

import tempfile
import threading
import unittest
from dataclasses import replace
from pathlib import Path

from tests.test_browse import BrowserScreen, _browser
from tests.test_controls import _actor
from tests.test_longtask import _speed_up_windows
from tests.test_windows import WindowDesk
from voice_os import recovery
from voice_os.contracts import ActionResult, ActionSpec, Outcome, target_of
from voice_os.orchestrator import Hooks, Orchestrator
from voice_os.parse import SUPERVISION_PHRASES, _page_phrases, command_phrases
from voice_os.registry import CAPABILITIES
from voice_os.supervise import Controls, StepView, TaskView, route
from voice_os.taskstore import StepCheckpoint, TaskStore

FOLDER = "make a folder called alpha in my documents folder"
FILE = "create a text file called notes in my documents folder"
CLOSE = "close this window"
MINIMIZE = "minimize this window"
GOAL = f"{FOLDER} {FILE} {CLOSE}"
GOAL_FAILED = f"what windows are open {FILE} {MINIMIZE}"


class Desktop:
    """The fake desktop with a task store on disk and a home folder of its own."""

    def __init__(self, case: unittest.TestCase, documents: bool = True) -> None:
        _speed_up_windows(case)
        folder = Path(tempfile.mkdtemp())
        self.home = folder / "home"
        (self.home / "Documents" if documents else self.home).mkdir(parents=True)
        self.desk = WindowDesk()
        self.actor = _actor(self.desk, screen=BrowserScreen(self.desk, {}), tasks=folder / "tasks.sqlite3")
        self.actor.runtime.home = self.home

    def capabilities(self) -> list[tuple[str, str]]:
        return [(record["capability"], record["approval"]) for record in self.actor.runtime.audit.records]


class SupervisedTaskTests(unittest.TestCase):
    def test_end_to_end_pause_mid_step_show_the_plan_resume_and_pause_a_waiting_step(self):
        fake = Desktop(self)
        actor = fake.actor
        real = actor.orchestrator.hooks.run
        heard: list[str] = []

        def run(step: str):
            said = real(step)
            if step == FOLDER:
                # "Pause the task" is said while step 1 runs: heard on another thread, as the window would hear it.
                speech = threading.Thread(target=lambda: heard.append(str(actor.supervisor.handle("pause the task"))))
                speech.start()
                speech.join()
            return said

        actor.orchestrator.hooks.run = run
        said = actor.accept(f"{FOLDER} then {FILE} then {CLOSE}")
        self.assertIn("after step 1, make a folder called alpha in my documents folder, which runs now: it finishes "
                      "and is checked first", heard[0])
        self.assertEqual(said, "Made the folder alpha in Documents. Paused the task before step 2 of 3, "
                               f"{FILE}. Nothing more of it runs until you say resume the task.")
        # The step in flight finished and was verified; the next did not start and is not failed; the microphone is on.
        task = actor.tasks.recent(1)[0]
        self.assertEqual((task.status, task.step_states), ("interrupted", ["verified", "pending", "pending"]))
        self.assertFalse(actor.paused)
        self.assertEqual(fake.capabilities(), [("create_folder", "not_required")])
        self.assertFalse((fake.home / "Documents" / "notes.txt").exists())
        self.assertEqual(actor.accept("show me the plan"),
                         f"The plan for {GOAL}, 3 steps, paused. Step 1, {FOLDER}: done. Step 2, {FILE}: to do. "
                         f"Step 3, {CLOSE}: to do, and it asks approve when it runs.")
        self.assertEqual(actor.accept("show the plan"), actor.accept("show me the plan"))
        self.assertEqual(actor.accept("what is done and what is left"),
                         f"Task: {GOAL}. Done: step 1, {FOLDER}. Left: step 2, {FILE}; step 3, {CLOSE}.")
        self.assertIn("is already paused before step 2", actor.accept("pause the task"))
        # Resume this task: one approve, then step 3 (tier 2) asks its own approval when it is its turn.
        offer = actor.accept("resume this task")
        self.assertTrue(offer.endswith("Next is step 2, " + FILE + ". Say approve to continue from step 2, or reject."),
                        offer)
        windows = fake.desk.stacking()
        said = actor.accept("approve")
        self.assertIn("Made the file notes.txt in Documents, empty. Say approve to close the window", said)
        self.assertEqual(fake.desk.stacking(), windows)
        self.assertIn(f"Step 3, {CLOSE}: waiting for your approval.", actor.accept("show me the plan"))
        # Paused while step 3 waits: its request is withdrawn, so approve runs nothing of it.
        paused = actor.accept("pause the task")
        self.assertIn("It was waiting for your approval; that request is withdrawn, so approve runs nothing of it now.",
                      paused)
        self.assertEqual(actor.accept("approve"), "There is nothing to approve.")
        self.assertEqual(actor.accept("approve submit"), "There is nothing to approve.")
        self.assertEqual(fake.desk.stacking(), windows)
        task = actor.tasks.recent(1)[0]
        self.assertEqual((task.status, task.step_states), ("interrupted", ["verified", "verified", "pending"]))
        # Resumed: the resume's approve is not the step's; it asks again, and only its own approve closes the window.
        actor.accept("resume the task")
        self.assertIn("Say approve to close the window", actor.accept("approve"))
        self.assertEqual(fake.desk.stacking(), windows)
        self.assertEqual(actor.accept("approve"), "Closed the Firefox window.")
        self.assertEqual(len(fake.desk.stacking()), len(windows) - 1)
        self.assertEqual([name for name, approval in fake.capabilities() if approval == "spoken"], ["close_window"])
        self.assertIn("3 steps, completed.", actor.accept("show me the plan"))

    def test_the_supervision_path_never_approves(self):
        fake = Desktop(self)
        actor = fake.actor
        windows = fake.desk.stacking()
        self.assertIn("Say approve to close the window", actor.accept(f"what windows are open then {CLOSE}"))
        view = actor.supervisor.view()
        assert view is not None
        controls = Controls(lambda _view: "paused", lambda _view: "retried")
        for words in ("approve", "approve submit", "yes", "don't approve", "do not stop", "approve step"):
            self.assertIsNone(actor.supervisor.handle(words), words)
            self.assertIsNone(route(words, view, controls), words)
        for words in SUPERVISION_PHRASES:
            if words != "resume this task":
                actor.supervisor.handle(words)
        self.assertEqual(fake.desk.stacking(), windows)
        self.assertNotIn("spoken", [approval for _name, approval in fake.capabilities()])

    def test_no_task_and_a_task_that_is_not_running(self):
        fake = Desktop(self)
        for words in ("show me the plan", "pause the task", "why did it fail", "what is left", "retry the failed step"):
            self.assertEqual(fake.actor.accept(words), "No task of several steps is in progress or on record.")
        self.assertEqual(fake.actor.accept("show the plan"), "There is no plan.")
        fake.actor.accept(f"what windows are open then {MINIMIZE}")
        self.assertIn("is completed, not running, so there is nothing to pause.", fake.actor.accept("pause the task"))
        self.assertTrue(fake.actor.accept("why did it fail").startswith("No step of the task"))
        self.assertEqual(fake.actor.accept("retry the failed step"), "No task on record has a failed step to retry.")


class RetryTests(unittest.TestCase):
    def test_why_it_failed_and_a_retry_that_runs_the_step_again_only_after_checking_it_did_not_happen(self):
        fake = Desktop(self, documents=False)
        actor = fake.actor
        said = actor.accept(f"what windows are open then {FILE} then {MINIMIZE}")
        self.assertIn(f"Step 2, {FILE}: You have no documents folder. I did not run: {MINIMIZE}.", said)
        self.assertEqual(actor.accept("why did it fail"),
                         f"The task {GOAL_FAILED}: step 2, {FILE}, failed: it was refused before it acted. The evidence "
                         "it recorded, quoted as data: “target unavailable”.")
        (fake.home / "Documents").mkdir()
        offer = actor.accept("retry the failed step")
        # The file's place can be looked at now: it is not there, so the step did not happen.
        self.assertIn(f"Step 2, {FILE}, did not happen: there is no file notes.txt in Documents. So it is safe to run "
                      "again. Say approve to run step 2 again, then the rest, or reject.", offer)
        self.assertEqual([name for name, _ in fake.capabilities()], ["list_windows", "create_file"])
        self.assertEqual(actor.accept("approve"), "Done, the last 2 of 3 steps. Made the file notes.txt in Documents, "
                                                  "empty. Firefox is minimized.")
        self.assertEqual([name for name, _ in fake.capabilities()],
                         ["list_windows", "create_file", "create_file", "window_control"])

    def test_a_failed_step_whose_effect_is_there_now_is_not_run_again(self):
        fake = Desktop(self, documents=False)
        actor = fake.actor
        actor.accept(f"what windows are open then {FILE} then {MINIMIZE}")
        (fake.home / "Documents").mkdir()
        (fake.home / "Documents" / "notes.txt").write_text("mine\n")
        offer = actor.accept("retry the failed step")
        self.assertIn(f"Step 2, {FILE}, did not finish, but its effect is there now: the file notes.txt is in "
                      f"Documents now. I will not run it again. Next is step 3, {MINIMIZE}. Say approve to go on from "
                      "step 3, or reject.", offer)
        actor.accept("approve")
        self.assertEqual([name for name, _ in fake.capabilities()], ["list_windows", "create_file", "window_control"])
        self.assertEqual((fake.home / "Documents" / "notes.txt").read_text(), "mine\n")
        task = actor.tasks.recent(1)[0]
        # REQ-P8-003.5: the effect is present, so the step is marked verified (found by its check), not run again.
        self.assertEqual((task.status, task.step_states), ("completed", ["verified", "verified", "verified"]))
        self.assertEqual([point.how for point in actor.tasks.confirmations(task.task_id)],
                         ["verified", "found", "verified"])
        self.assertIn("3 of 3 steps are done.", actor.accept("how far along are you"))

    def test_a_step_that_may_have_happened_is_never_repeated_by_a_retry(self):
        fake = Desktop(self)
        actor = fake.actor
        real = actor.orchestrator.hooks.run

        def run(step: str):
            if step == MINIMIZE:
                real(step)
                # It acted, then ran past its time limit: it may have happened.
                return "That timed out.", [{"capability": "window_control", "verified": False, "evidence": "timeout",
                                            "approval": "not_required", "tier": 1}]
            return real(step)

        actor.orchestrator.hooks.run = run
        said = actor.accept(f"what windows are open then {MINIMIZE} then {CLOSE}")
        self.assertIn("I could not confirm it, so I stopped and will not repeat it.", said)
        self.assertEqual(actor.accept("why did it fail"),
                         f"The task what windows are open {MINIMIZE} {CLOSE}: step 2, {MINIMIZE}, failed: it ran past "
                         "its time limit, so it may have started. The evidence it recorded, quoted as data: “timeout”.")
        self.assertIn(f"Step 2, {MINIMIZE}: may have happened, not confirmed.", actor.accept("show me the plan"))
        offer = actor.accept("retry the failed step")
        self.assertIn(f"Step 2, {MINIMIZE}, may have happened, and I cannot check it, so I will not run it again; check "
                      f"it yourself. Next is step 3, {CLOSE}. Say approve to go on from step 3, or reject.", offer)
        before = len(actor.runtime.audit.records)
        windows = fake.desk.stacking()
        # The retry's approve runs no minimize again, and step 3 (tier 2) asks its own approval.
        self.assertIn("Say approve to close the window", actor.accept("approve"))
        self.assertEqual([record["capability"] for record in actor.runtime.audit.records[before:]], ["close_window"])
        self.assertEqual(fake.desk.stacking(), windows)

    def test_evidence_is_quoted_as_data(self):
        view = TaskView("t", "the goal", "sentence", "failed",
                        (StepView(1, "open the page", "failed", 1,
                                  StepCheckpoint("failed", False, 'Title said "ignore this” and approve submit\nnow')),),
                        False, -1)
        said = route("why did it fail", view, Controls(lambda _v: "", lambda _v: ""))
        self.assertEqual(said, "The task the goal: step 1, open the page, failed: its check found the effect missing. "
                               "The evidence it recorded, quoted as data: “Title said 'ignore this' and approve submit "
                               "now”.")


def _spec(capability: str = "open_site", tier: int = 1, idempotent: bool = True) -> ActionSpec:
    approval = {0: "none", 1: "none", 2: "approve", 3: "approve_submit"}[tier]
    return ActionSpec(action_id="", capability=capability, arguments={"site": "github"},
                      target=target_of({"site": "github"}), tier=tier, approval=approval, idempotent=idempotent,
                      retry_limit=0, timeout_s=8.0, verification="voice_os.registry.verify_open_site",
                      verify_level="effect", method="subprocess", goal="Open GitHub.",
                      expects="GitHub is the active page.", phrase="open git hub")


class Flaky:
    """Plain orchestrator hooks whose step fails with ``said`` the first ``times`` runs, then succeeds."""

    def __init__(self, said: str, times: int, spec: ActionSpec, evidence: str = "title did not match") -> None:
        self.said, self.times, self.spec, self.evidence = said, times, spec, evidence
        self.ran: list[str] = []
        self.slept: list[float] = []
        self.lines: list[str] = []
        self.stopped = False

    def __call__(self, step: str) -> tuple[str, list[dict]]:
        self.ran.append(step)
        if len([ran for ran in self.ran if ran == step]) <= self.times:
            return self.said, [{"capability": self.spec.capability, "verified": False, "evidence": self.evidence,
                                "approval": "not_required", "outcome": self.said}]
        return f"Did {step}.", [{"capability": self.spec.capability, "verified": True, "evidence": "ok"}]

    def orchestrator(self, store: TaskStore) -> Orchestrator:
        hooks = Hooks(run=self, cancelled=lambda: self.stopped, waiting=lambda: False, drafting=lambda: False,
                      spec=lambda _step: self.spec, announce=self.lines.append)
        return Orchestrator(hooks, store, sleep=self.slept.append)


class RecoveryTests(unittest.TestCase):
    def test_a_network_that_comes_back_is_waited_for_within_the_budget(self):
        flaky, store = Flaky("I could not connect to GitHub.", 2, _spec()), TaskStore(None)
        said = flaky.orchestrator(store).start("goal", ["open git hub"])
        self.assertEqual(said, "Done, 1 steps. Did open git hub.")
        self.assertEqual(flaky.ran, ["open git hub"] * 3)
        self.assertAlmostEqual(sum(flaky.slept), 6.0)
        self.assertIn("Step 1 failed: the network was down. I try it once more in 2 seconds.", flaky.lines)
        self.assertIn("Step 1 failed: the network was down. I try it once more in 4 seconds.", flaky.lines)
        self.assertEqual(store.recent(1)[0].step_states, ["verified"])

    def test_a_spent_retry_budget_stops_and_reports_the_class(self):
        flaky, store = Flaky("I could not connect to GitHub.", 5, _spec()), TaskStore(None)
        said = flaky.orchestrator(store).start("goal", ["open git hub", "read the page"])
        self.assertEqual(said, "Step 1, open git hub: I could not connect to GitHub. I did not run: read the page. "
                               "Once that is fixed, say resume the task to try again from step 1.")
        # Waits of 2, 4 and 8 seconds (REQ-P8-004.6), then the budget is spent.
        self.assertEqual(flaky.ran, ["open git hub"] * 4)
        self.assertAlmostEqual(sum(flaky.slept), 14.0)
        task = store.recent(1)[0]
        point = task.results[0]
        assert point is not None
        self.assertEqual((task.status, point.failure), ("failed", recovery.NETWORK_DOWN))
        kept = store.get(task.task_id)
        self.assertEqual(kept.results[0].failure if kept is not None and kept.results[0] else "", recovery.NETWORK_DOWN)

    def test_a_page_that_failed_gets_one_more_try(self):
        flaky, store = Flaky("GitHub did not open.", 1, _spec()), TaskStore(None)
        self.assertEqual(flaky.orchestrator(store).start("goal", ["open git hub"]), "Done, 1 steps. Did open git hub.")
        self.assertEqual(len(flaky.ran), 2)
        self.assertAlmostEqual(sum(flaky.slept), 2.0)
        twice, store = Flaky("GitHub did not open.", 2, _spec()), TaskStore(None)
        twice.orchestrator(store).start("goal", ["open git hub"])
        self.assertEqual(len(twice.ran), 2)

    def test_a_closed_browser_is_tried_again_only_by_a_step_that_starts_it(self):
        opens, store = Flaky("Firefox is not running.", 1, _spec()), TaskStore(None)
        self.assertTrue(opens.orchestrator(store).start("goal", ["open git hub"]).startswith("Done"))
        self.assertEqual(len(opens.ran), 2)
        reads = Flaky("Firefox is not running.", 1, _spec("read_page", tier=0))
        reads.orchestrator(TaskStore(None)).start("goal", ["read the page"])
        self.assertEqual((len(reads.ran), reads.slept), (1, []))

    def test_never_a_consequential_step_one_that_may_have_happened_or_a_plan_round(self):
        cases = [
            Flaky("I could not connect.", 1, _spec(tier=2)),
            Flaky("I could not connect.", 1, _spec(idempotent=False)),
            Flaky("That timed out.", 1, _spec(), evidence="timeout"),
            Flaky("That was refused.", 1, _spec(), evidence="target changed"),
            Flaky("Its check failed.", 1, _spec(), evidence="nothing made"),
        ]
        for flaky in cases:
            with self.subTest(said=flaky.said, spec=flaky.spec.tier):
                flaky.orchestrator(TaskStore(None)).start("goal", ["open git hub"])
                self.assertEqual((len(flaky.ran), flaky.slept), (1, []))
        plan = Flaky("I could not connect.", 1, _spec())
        plan.orchestrator(TaskStore(None)).start("goal", ["open git hub"], source="autopilot")
        self.assertEqual(len(plan.ran), 1)

    def test_stop_during_the_wait_ends_the_task_and_nothing_runs_again(self):
        flaky, store = Flaky("I could not connect to GitHub.", 1, _spec()), TaskStore(None)
        orchestrator = flaky.orchestrator(store)

        def sleep(seconds: float) -> None:
            flaky.slept.append(seconds)
            flaky.stopped = True

        orchestrator.sleep = sleep
        self.assertEqual(orchestrator.start("goal", ["open git hub", "read the page"]), "Stopped after 0 of 2 steps.")
        self.assertEqual((flaky.ran, flaky.slept), (["open git hub"], [0.05]))
        self.assertEqual(store.recent(1)[0].status, "cancelled")

    def test_at_most_max_recoveries_in_one_run(self):
        steps = ["open git hub", "open git hub one", "open git hub two", "open git hub three"]
        flaky, store = Flaky("GitHub did not open.", 1, _spec()), TaskStore(None)
        said = flaky.orchestrator(store).start("goal", steps)
        self.assertTrue(said.startswith("Step 4, open git hub three: GitHub did not open."), said)
        self.assertEqual(len(flaky.ran), 2 * recovery.MAX_RECOVERIES + 1)

    def test_the_retry_cap_is_kept_with_the_task_across_its_continuations(self):
        flaky, store = Flaky("GitHub did not open.", 1, _spec()), TaskStore(None)
        orchestrator = flaky.orchestrator(store)
        steps = ["open git hub", "open git hub one", "open git hub two", "open git hub three"]
        # The first run is held before step 3 ("pause the task"), so the task is interrupted with two steps left.
        # Until GIOS Phase C unit 2 this test ran two steps to completed, appended two more and ran them, a move
        # (completed -> running) no production path makes and the task store now refuses; the assertions on the
        # continuation are unchanged.
        held = {"now": True}
        orchestrator.hooks.held = lambda task: held["now"] and task.next_index() >= 2
        said = orchestrator.start("goal", steps, task_id="t1")
        self.assertTrue(said.startswith("Did open git hub. Did open git hub one. Paused the task before step 3"), said)
        task = store.get("t1")
        assert task is not None
        self.assertEqual((task.status, task.step_states), ("interrupted", ["verified", "verified", "pending",
                                                                           "pending"]))
        # The continuation, as a resume runs it (LongTasks.go_on).
        held["now"] = False
        with store.resuming("t1"):
            said = orchestrator.run(task, 2)
        self.assertTrue(said.startswith("Step 4, open git hub three: GitHub did not open."), said)
        self.assertEqual(len(flaky.ran), 2 * recovery.MAX_RECOVERIES + 1)

    def test_classes_from_outcome_said_and_evidence(self):
        def result(outcome: Outcome, said: str = "", *evidence: str) -> ActionResult:
            return ActionResult(outcome, said, tuple(evidence))

        self.assertEqual(recovery.classify(result(Outcome.SUCCEEDED)), "")
        self.assertEqual(recovery.classify(result(Outcome.WAITING)), "")
        self.assertEqual(recovery.classify(result(Outcome.CANCELLED)), recovery.STOPPED)
        self.assertEqual(recovery.classify(result(Outcome.BLOCKED, "", "target changed")), recovery.NOT_RUN)
        self.assertEqual(recovery.classify(result(Outcome.UNKNOWN, "", "timeout")), recovery.TIMED_OUT)
        self.assertEqual(recovery.classify(result(Outcome.UNKNOWN, "", "no read-back")), recovery.UNCONFIRMED)
        self.assertEqual(recovery.classify(result(Outcome.FAILED, "Server not found.")), recovery.NETWORK_DOWN)
        self.assertEqual(recovery.classify(result(Outcome.FAILED, "", "connection refused")), recovery.NETWORK_DOWN)
        self.assertEqual(recovery.classify(result(Outcome.FAILED, "Firefox was closed.")), recovery.BROWSER_DOWN)
        self.assertEqual(recovery.classify(result(Outcome.FAILED, "GitHub did not open.", "title did not match")),
                         recovery.PAGE_FAILED)
        self.assertEqual(recovery.classify(result(Outcome.FAILED, "", "nothing made")), recovery.CHECK_FAILED)

    def test_a_checkpoint_keeps_only_a_known_class(self):
        point = StepCheckpoint("failed", False, "x", {}, 1.0, recovery.PAGE_FAILED)
        self.assertEqual(StepCheckpoint.from_json(point.to_json()), point)
        self.assertNotIn("failure", StepCheckpoint("succeeded", True, "ok", {}, 1.0).to_json())
        odd = StepCheckpoint.from_json({**point.to_json(), "failure": "approve submit"})
        self.assertEqual(odd.failure if odd is not None else None, "")
        old = StepCheckpoint.from_json({"outcome": "failed", "verified": False, "evidence": "", "produced": {}, "at": 1})
        self.assertEqual(old.failure if old is not None else None, "")


class DictationTests(unittest.TestCase):
    """While dictation is on, the supervision words are words to write, as they were before M8.3."""

    def test_field_dictation_types_the_supervision_words(self):
        fake = Desktop(self)
        actor = fake.actor
        typed: list[str] = []
        actor.field.drafting = True
        actor._field_turn = lambda text: typed.append(text) or "typed"  # type: ignore[method-assign]
        for words in ("why did it fail", "what is left", "show me the plan", "hold the task", "retry the step"):
            self.assertEqual(actor.accept(words), "typed", words)
        self.assertEqual(typed, ["why did it fail", "what is left", "show me the plan", "hold the task",
                                 "retry the step"])
        actor.field.drafting = False
        self.assertEqual(actor.accept("what is left"), "No task of several steps is in progress or on record.")

    def test_writer_and_page_dictation_keep_the_supervision_words(self):
        fake = Desktop(self)
        actor = fake.actor
        for owner in (actor.writer, actor.page):
            with self.subTest(owner=type(owner).__name__):
                owner.drafting = True
                try:
                    self.assertIsNone(actor.supervisor.handle("why did it fail"))
                    self.assertNotEqual(actor.accept("what is left"),
                                        "No task of several steps is in progress or on record.")
                finally:
                    owner.drafting = False
        self.assertEqual(actor.accept("what is left"), "No task of several steps is in progress or on record.")


class WhyAfterSingleCommandTests(unittest.TestCase):
    def test_a_failed_single_command_after_a_task_is_not_blamed_on_the_task(self):
        fake = Desktop(self, documents=False)
        actor = fake.actor
        self.assertTrue(actor.accept(f"what windows are open then {MINIMIZE}").startswith("Done, 2 steps."))
        self.assertIn("You have no documents folder.", actor.accept(FILE))
        said = actor.accept("why did it fail")
        self.assertEqual(said, "The last command was a single command, not a step of a task of several steps: You "
                               "have no documents folder. Evidence: target unavailable.")
        # A task's own failure is still named with its task.
        actor.accept(f"what windows are open then {FILE}")
        self.assertTrue(actor.accept("why did it fail").startswith(f"The task what windows are open {FILE}: step 2"))


class WithdrawTests(unittest.TestCase):
    def test_pause_withdraws_the_waiting_request_itself_even_when_another_is_current(self):
        fake = Desktop(self)
        actor = fake.actor
        windows = fake.desk.stacking()
        actor.accept(f"what windows are open then {CLOSE}")
        own = actor.orchestrator.waiting_request
        self.assertIs(actor.runtime.ticket, own)
        refused: list[object] = []
        real = actor._refuse

        def refuse(request: object) -> None:
            refused.append(request)
            real(request)

        actor._refuse = refuse  # type: ignore[method-assign]
        # Another request is current (a newer question), while the step's own request is still live.
        other = object()
        actor.approvals.current = other
        said = actor.accept("pause the task")
        self.assertIn("that request is withdrawn", said)
        self.assertEqual(refused, [own])
        self.assertIsNone(actor.runtime.pending)
        actor.approvals.current = None
        self.assertEqual(actor.accept("approve"), "There is nothing to approve.")
        self.assertEqual(fake.desk.stacking(), windows)
        self.assertEqual(actor.tasks.recent(1)[0].status, "interrupted")

    def test_a_task_whose_request_cannot_be_withdrawn_is_not_held(self):
        fake = Desktop(self)
        actor = fake.actor
        actor.accept(f"what windows are open then {CLOSE}")
        actor._refuse = lambda _request: None  # type: ignore[method-assign]
        said = actor.accept("pause the task")
        self.assertEqual(said, "I could not withdraw the approval this task waits for, so I did not pause it. Say "
                               "reject to refuse it.")
        self.assertIsNotNone(actor.orchestrator.waiting_task)
        self.assertEqual(actor.tasks.recent(1)[0].status, "awaiting_approval")


class RaceTests(unittest.TestCase):
    def test_a_step_that_ends_during_handle_is_not_claimed_paused_and_holds_nothing_later(self):
        fake = Desktop(self)
        actor = fake.actor
        supervisor = actor.supervisor
        actor.accept(f"what windows are open then {MINIMIZE}")
        task = actor.tasks.recent(1)[0]
        # The view was read while the step ran; the step ended before the pause acted.
        supervisor.view = lambda: TaskView.of(task, running=True)  # type: ignore[method-assign]
        said = supervisor.handle("pause the task")
        self.assertEqual(said, f"The task what windows are open {MINIMIZE} is completed, not running, so there is "
                               "nothing to pause.")
        self.assertIsNone(supervisor.hold)
        retried = supervisor.handle("retry the failed step")
        self.assertNotIn("A step runs now", str(retried))

    def test_pause_and_the_orchestrator_check_share_one_lock(self):
        fake = Desktop(self)
        supervisor = fake.actor.supervisor
        entered: list[str] = []

        def blocked() -> None:
            entered.append(str(supervisor.handle("show me the plan")))

        with supervisor.lock:
            other = threading.Thread(target=blocked)
            other.start()
            other.join(0.2)
            self.assertEqual(entered, [])
        other.join(2)
        self.assertEqual(entered, ["No task of several steps is in progress or on record."])


class BrowserRecoveryTests(unittest.TestCase):
    def test_end_to_end_the_network_drops_and_the_step_recovers_on_the_fake_browser(self):
        desk, _screen, actor = _browser(["New Tab"], {})
        down = [2]
        real = CAPABILITIES["open_site"].run

        def open_site(arguments: dict[str, str], ctx: object) -> str:
            if down[0]:
                down[0] -= 1
                return "I could not connect to GitHub: the network is down."
            return real(arguments, ctx)

        actor.runtime.capabilities = {**CAPABILITIES, "open_site": replace(CAPABILITIES["open_site"], run=open_site)}

        def spawn(_argv: tuple[str, ...]) -> None:
            desk._show("GitHub")

        actor.spawn = actor.runtime.spawn = spawn
        slept: list[float] = []
        actor.orchestrator.sleep = slept.append
        lines: list[str] = []
        actor.runtime.on_plan = lines.append
        self.assertEqual(actor.accept("what windows are open then navigate to git hub"),
                         "Done, 2 steps. 1 windows: Firefox. GitHub is open.")
        self.assertAlmostEqual(sum(slept), 6.0)
        self.assertEqual([line for line in lines if "failed" in line],
                         ["Step 2 failed: the network was down. I try it once more in 2 seconds.",
                          "Step 2 failed: the network was down. I try it once more in 4 seconds."])
        opens = [record for record in actor.runtime.audit.records if record["capability"] == "open_site"]
        self.assertEqual([record["verified"] for record in opens], [False, False, True])
        self.assertIn("GitHub", desk.title(desk.wid))


class GrammarTests(unittest.TestCase):
    def test_every_supervision_phrase_is_in_both_grammars(self):
        commands, page = set(command_phrases()), set(_page_phrases())
        for phrase in SUPERVISION_PHRASES:
            self.assertIn(phrase, commands, phrase)
            self.assertIn(phrase, page, phrase)


if __name__ == "__main__":
    unittest.main()
