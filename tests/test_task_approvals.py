"""Approvals of steps that belong to a task or a plan: what the task store says while an approved action runs, and
which approve lets a waiting task go on.

The task store is a temporary SQLite file. A crash is simulated by copying that file at the instant the approved
action happens (the click, the key, the signal, the job): the copy is what a restart would find. Nothing touches
the real desktop: desktops, screens, /proc and the fix job are fakes.
"""

from __future__ import annotations

import shutil
import tempfile
import time
import unittest
from dataclasses import replace
from pathlib import Path
from unittest import mock

from tests import test_fixes, test_keyactions, test_procctl
from tests.test_autonomy import Scripted, _plan
from tests.test_clicks import _setup as click_setup
from tests.test_clicks import _word as click_word
from tests.test_controls import _actor
from tests.test_dictation import Desk
from tests.test_hints import FakeOverlay
from tests.test_hints import _setup as hint_setup
from tests.test_hints import _words as hint_words
from tests.test_m5 import _form
from voice_os import autofix, keyactions, procctl
from voice_os.files import load_library
from voice_os.registry import CAPABILITIES
from voice_os.taskstore import TaskStore


class FixProject(unittest.TestCase):
    """The calculator project of test_fixes, and a fix job that only records that it ran."""

    def setUp(self):
        test_fixes.FixTests.setUp(self)  # the calculator project, approved, open in VS Code
        folder = Path(tempfile.mkdtemp())
        self.path, self.kept = folder / "tasks.sqlite3", folder / "kept.sqlite3"
        self.jobs: list[str] = []
        path, kept, jobs = self.path, self.kept, self.jobs

        class Job:
            """The fix job: Voice OS is killed while it runs, so the copy of the task store is what is left."""

            def __init__(self, *_args, **_kwargs) -> None:
                pass

            def go(self, name: str) -> str:
                jobs.append(name)
                shutil.copy(path, kept)
                return "The tests of calc pass now."

        patcher = mock.patch.object(autofix, "FixLoop", Job)
        patcher.start()
        self.addCleanup(patcher.stop)

    def _actor(self, tasks: Path):
        return _actor(self.desk, files=load_library(self.root.parent / "roots.txt"), local_model=self.model,
                      tasks=tasks)


class FixJobTests(FixProject):
    """"fix the failing tests" asks its own approve (Actor._offer_fix_loop); in a task that approve runs the job."""

    def test_a_crash_while_the_approved_job_runs_leaves_its_step_as_may_have_happened(self):
        actor = self._actor(self.path)
        asked = actor._run_steps(["fix the failing tests", "what windows are open"], goal="fix and look")
        self.assertTrue(asked.endswith("Say approve to let me, or reject. After that, I continue with: what windows "
                                       "are open."), asked)
        self.assertTrue(actor.accept("approve").startswith("The tests of calc pass now. Done, the last 1 of 2 steps."))
        self.assertEqual(self.jobs, ["calc"])
        left = TaskStore(self.kept).get(actor.tasks.recent(1)[0].task_id)
        assert left is not None
        self.assertEqual((left.status, left.step_states), ("running", ["running", "pending"]))
        later = self._actor(self.kept)
        # Before this fix the step was still "pending" there: "Next is step 1, fix the failing tests.", with no
        # word that the job may already have changed the project.
        self.assertIn("Step 1, fix the failing tests, was running when it stopped and may have happened; check it "
                      "first.", later.accept("resume the task"))
        self.assertEqual(self.jobs, ["calc"])


class SupersededTests(FixProject):
    """One request waits at a time (voice_os.approvals): a newer one supersedes the request a task's step asked.
    The approve that follows is the newer request's own, never the task's."""

    def setUp(self):
        super().setUp()
        keys = (keyactions.CODE_KEYBINDINGS, keyactions.KEY_WAIT)
        keyactions.CODE_KEYBINDINGS = Path(tempfile.mkdtemp()) / "keybindings.json"
        keyactions.KEY_WAIT = 0.2
        keyactions._code_cache.clear()

        def restore() -> None:
            keyactions.CODE_KEYBINDINGS, keyactions.KEY_WAIT = keys
            keyactions._code_cache.clear()

        self.addCleanup(restore)

    def _windows_read(self, actor) -> int:
        return sum(record["capability"] == "list_windows" for record in actor.runtime.audit.records)

    def test_an_approve_of_a_newer_question_never_approves_the_step_it_superseded(self):
        actor = self._actor(self.path)
        self.assertTrue(actor._run_steps(["save the file", "what windows are open"], goal="save and look")
                        .startswith("Say approve to press the keys for save"))
        self.assertTrue(actor.accept("fix the failing tests").endswith("Say approve to let me, or reject."))
        said = actor.accept("approve")
        # Before this fix the save step was recorded verified though Ctrl+S was never pressed, and the task went on:
        # "The tests of calc pass now. Done, the last 1 of 2 steps. 1 windows: VS Code."
        self.assertEqual(said, "The tests of calc pass now.")
        self.assertEqual((self.jobs, self.desk.keys, self._windows_read(actor)), (["calc"], [], 0))
        stored = actor.tasks.recent(1)[0]
        self.assertEqual((stored.goal, stored.step_states), ("save and look", ["pending", "pending"]))

    def test_an_approve_of_a_newer_command_never_counts_for_the_question_it_superseded(self):
        actor = self._actor(self.path)
        actor._run_steps(["fix the failing tests", "what windows are open"], goal="fix and look")
        self.assertTrue(actor.accept("save the file").startswith("Say approve to press the keys for save"))
        said = actor.accept("approve")
        # Before this fix the save's result was taken for the fix job's: its step was recorded verified though the
        # job never ran, and the task went on: "Pressed Ctrl+S in VS Code: save. Done, the last 1 of 2 steps. ..."
        self.assertEqual(said, "Pressed Ctrl+S in VS Code: save.")
        self.assertEqual((self.jobs, self.desk.keys, self._windows_read(actor)), ([], ["ctrl+s"], 0))
        stored = actor.tasks.recent(1)[0]
        self.assertEqual((stored.goal, stored.step_states), ("fix and look", ["pending", "pending"]))


class PackStepTests(unittest.TestCase):
    """The capability packs' approvals go through the runtime (tier from the pack, Runtime gate): in a task, each
    marks its step running before its key, click or signal, through Actor._approving."""

    def setUp(self):
        saved = (keyactions._read_shortcuts, keyactions.CODE_KEYBINDINGS, keyactions.KEY_WAIT, keyactions.CLICK_WAIT,
                 procctl.STOP_SECONDS, procctl.FORCE_SECONDS, procctl._pause)
        keyactions._read_shortcuts = lambda: test_keyactions.SHORTCUTS
        keyactions.CODE_KEYBINDINGS = Path(tempfile.mkdtemp()) / "keybindings.json"
        keyactions.KEY_WAIT = keyactions.CLICK_WAIT = 0.2
        procctl.STOP_SECONDS = procctl.FORCE_SECONDS = 0.3
        procctl._pause = lambda _seconds: None

        def restore() -> None:
            (keyactions._read_shortcuts, keyactions.CODE_KEYBINDINGS, keyactions.KEY_WAIT, keyactions.CLICK_WAIT,
             procctl.STOP_SECONDS, procctl.FORCE_SECONDS, procctl._pause) = saved
            keyactions._shortcut_cache.clear()
            keyactions._code_cache.clear()

        keyactions._shortcut_cache.clear()
        keyactions._code_cache.clear()
        self.addCleanup(restore)
        folder = Path(tempfile.mkdtemp())
        self.path, self.kept = folder / "tasks.sqlite3", folder / "kept.sqlite3"

    def _crash(self) -> None:
        shutil.copy(self.path, self.kept)

    def _check(self, actor, step: str, approve: str, asked: str) -> None:
        self.assertTrue(actor._run_steps([step, "what windows are open"], goal=f"{step} and look").startswith(asked))
        actor.accept(approve)
        left = TaskStore(self.kept).get(actor.tasks.recent(1)[0].task_id)
        assert left is not None, f"{step}: nothing ran"
        self.assertEqual((left.status, left.step_states), ("running", ["running", "pending"]), step)
        # What a restart finds: the step may have happened, so "resume the task" warns and asks before anything runs.
        later = _actor(tasks=self.kept)
        self.assertIn(f"Step 1, {step}, was running when it stopped and may have happened; check it first.",
                      later.accept("resume the task"), step)

    def test_keys_and_pointer_clicks(self):
        cases = (("press enter", "approve submit", test_keyactions.FIREFOX, "Say approve submit to press Enter"),
                 ("press space", "approve submit", test_keyactions.FIREFOX, "Say approve submit to press Space"),
                 ("save the file", "approve", test_keyactions.CODE, "Say approve to press the keys for save"),
                 ("undo", "approve", test_keyactions.CODE, "Say approve to press the keys for undo"))
        for step, approve, cls, asked in cases:
            with self.subTest(step=step):
                desk, _wid = test_keyactions._desk(cls, "Page - Mozilla Firefox" if cls == test_keyactions.FIREFOX
                                                   else "parse.py - OS - Visual Studio Code")
                desk.on_key = lambda _combo: self._crash()
                self._check(_actor(desk, tasks=self.path), step, approve, asked)
        desk, wid = test_keyactions._desk(test_keyactions.FIREFOX, "Page - Mozilla Firefox")
        desk.under, desk.here = wid, (130, 210)

        def clicked(_button: int) -> None:
            self._crash()
            desk.picture += 100

        desk.on_click = clicked
        actor = _actor(desk, tasks=self.path, screen=test_keyactions.ControlScreen([test_keyactions._word("Readme", 100,
                                                                                                           200)]))
        self._check(actor, "double click", "approve", "Say approve to double-click where the pointer is")

    def test_clicks_by_words_and_by_number(self):
        for label in ("Download", "Install"):
            with self.subTest(label=label):
                desk, wid, actor = click_setup([click_word(label, 400, 500, 1)], "navigator firefox_firefox",
                                               "Get the app - Mozilla Firefox", tasks=self.path)
                desk.on_click = lambda _x, _y, desk=desk, wid=wid: (self._crash(),
                                                                    desk.windows[wid].update(title="Thanks"))
                self._check(actor, f"click {label.lower()}", "approve submit", "Say approve submit to click the")
        desk, wid, actor = hint_setup([*hint_words("Draft", 10, 5), *hint_words("Send", 400, 500)],
                                      overlay=FakeOverlay(), cls="navigator firefox_firefox",
                                      title="Inbox — Mozilla Firefox", tasks=self.path)
        actor.accept("show numbers")
        desk.on_click = lambda _x, _y: (self._crash(), desk.windows[wid].update(title="Sent — Mozilla Firefox"))
        self._check(actor, "click two", "approve submit", "Say approve submit to click number 2, send.")

    def test_quit_force_quit_and_restart(self):
        for step, stubborn in (("quit mousepad", False), ("force quit mousepad", True), ("restart mousepad", False)):
            with self.subTest(step=step):
                proc, desk = test_procctl.FakeProc(), test_procctl.AppDesk()
                proc.add(4242, "mousepad", "/usr/bin/mousepad")
                desk.open("mousepad", "Untitled 1 - Mousepad", 4242)
                actor = _actor(desk, tasks=self.path)
                actor.runtime.proc = proc.root
                sender = test_procctl.Sender(proc, desk, stubborn={4242} if stubborn else set())
                actor.runtime.send_signal = sender
                if stubborn:
                    # The SIGKILL comes only after a quit that did not end it, and its own second approve.
                    actor.accept("quit mousepad")
                    self.assertIn("say force quit mousepad, then approve", actor.accept("approve"))

                def send(pid: int, number: int, start: int, sender=sender) -> str:
                    self._crash()
                    return sender(pid, number, start)

                actor.runtime.send_signal = send
                self._check(actor, step, "approve", "Say approve to")


class FormStepTests(unittest.TestCase):
    """A form fill (tier 2, "approve") and a form submit (tier 3, "approve submit") as steps of a task: the form
    session asks for them (voice_os.forms), not the runtime."""

    def setUp(self):
        self.snapshot, self.presses = _form()
        desk = Desk()
        desk.add("navigator firefox_firefox", "Voice OS form — Mozilla Firefox")
        folder = Path(tempfile.mkdtemp())
        self.path, self.kept = folder / "tasks.sqlite3", folder / "kept.sqlite3"
        self.desk = desk
        self.actor = self._actor(self.path)

    def _actor(self, tasks: Path):
        actor = _actor(self.desk, inspect=lambda: self.snapshot, tasks=tasks)
        actor.forms.command_line = lambda _pid: "firefox"
        return actor

    def _left(self):
        left = TaskStore(self.kept).get(self.actor.tasks.recent(1)[0].task_id)
        assert left is not None
        return left.status, left.step_states

    def test_an_approved_fill_is_marked_running_before_it_types_and_the_task_goes_on(self):
        field = self.snapshot.fields[0]
        typed = field.set_text

        def set_text(text: str) -> bool:
            shutil.copy(self.path, self.kept)
            return bool(typed(text))

        field.set_text = set_text
        asked = self.actor._run_steps(["fill the form my first name is ada", "what windows are open"], goal="fill")
        self.assertTrue(asked.endswith("Say approve to fill. I will not submit. After that, I continue with: what "
                                       "windows are open."), asked)
        said = self.actor.accept("approve")
        # Before this fix the fill ran with its step "pending" and the task stopped there for good: "Filled First
        # name. I did not submit." and nothing more, though it had said it would continue.
        self.assertEqual(said, "Filled First name. I did not submit. Done, the last 1 of 2 steps. 1 windows: Firefox.")
        self.assertEqual(self._left(), ("running", ["running", "pending"]))
        stored = self.actor.tasks.recent(1)[0]
        self.assertEqual((stored.status, stored.step_states), ("completed", ["verified", "verified"]))

    def test_a_crash_while_an_approved_submit_runs_is_never_offered_again_as_not_started(self):
        def press() -> bool:
            shutil.copy(self.path, self.kept)
            self.presses.append(True)
            return True

        self.snapshot.buttons[0].press = press
        asked = self.actor._run_steps(["submit the form", "what windows are open"], goal="send the form")
        self.assertTrue(asked.startswith("Say approve submit to submit the form."), asked)
        self.assertTrue(self.actor.accept("approve submit").startswith("Submitted the form. Done, the last 1 of 2"))
        self.assertEqual(self._left(), ("running", ["running", "pending"]))
        later = self._actor(self.kept)
        # Before this fix the step was "pending" there: "Next is step 1, submit the form.", and a second approve
        # submit sent the form again with no word that it may have been sent.
        self.assertIn("Step 1, submit the form, was running when it stopped and may have happened; check it first.",
                      later.accept("resume the task"))
        self.assertEqual(self.presses, [True])

    def test_a_plain_approve_to_the_submit_asks_for_approve_submit_and_it_still_waits(self):
        self.actor._run_steps(["submit the form", "what windows are open"], goal="send the form")
        # Before this fix: "There is nothing to approve.", though the submit stayed armed for approve submit.
        self.assertEqual(self.actor.accept("approve"), "Say approve submit.")
        stored = self.actor.tasks.recent(1)[0]
        self.assertEqual((stored.status, stored.step_states, self.presses),
                         ("awaiting_approval", ["pending", "pending"], []))
        self.assertTrue(self.actor.accept("approve submit").startswith("Submitted the form. Done, the last 1 of 2"))
        self.assertEqual(self.presses, [True])


class CancelTaskTests(unittest.TestCase):
    """"cancel the task" ends the task in hand: the step that waits for its approve, the plan that step belongs to
    or that Pause holds, and the plan's file. An older stored task is never the one cancelled while one is in hand.
    "save the file" presses Ctrl+S in a fake VS Code after "approve", so a key in ``desk.keys`` is a step that ran."""

    GOAL = "save the file and tell me what windows are open"

    def setUp(self):
        PackStepTests.setUp(self)  # the shortcut fixtures, no real keybindings.json; self.path is the task store
        self.desk, _wid = test_keyactions._desk()
        self.plan_file = self.path.parent / "autopilot.json"

    def _actor(self, *answers):
        actor = _actor(self.desk, tasks=self.path, agent_model=Scripted(*answers))
        actor.autopilot.store = self.plan_file
        return actor

    def test_cancel_while_a_step_waits_ends_the_task_and_a_later_approve_runs_nothing(self):
        actor = self._actor()
        asked = actor._run_steps(["save the file", "what windows are open"], goal="save and look")
        self.assertTrue(asked.startswith("Say approve to press the keys for save"), asked)
        self.assertEqual(actor.accept("cancel the task"), "Cancelled the task save and look. Nothing more of it will run.")
        # Before this fix the step's approval still waited: "approve" pressed Ctrl+S, moved the cancelled task back to
        # running and finished it ("Done, the last 1 of 2 steps.").
        self.assertEqual(actor.accept("approve"), "There is nothing to approve.")
        self.assertEqual(self.desk.keys, [])
        stored = actor.tasks.recent(1)[0]
        self.assertEqual((stored.status, stored.step_states), ("cancelled", ["pending", "pending"]))
        self.assertEqual(actor.accept("resume the task"), "There is no interrupted task to resume.")

    def test_cancel_while_a_plan_step_waits_ends_the_plan_and_removes_its_file(self):
        actor = self._actor(_plan(["save the file", "tell me what windows are open"],
                                  {"part": 1, "do": "save the file"}, {"part": 2, "do": "what windows are open"}))
        asked = actor.accept(f"autopilot {self.GOAL}")
        self.assertIn("Say approve to press the keys for save", asked)
        self.assertTrue(self.plan_file.exists())
        self.assertEqual(actor.accept("cancel the task"), f"Cancelled the task {self.GOAL}. Nothing more of it will run.")
        # Before this fix "approve" pressed Ctrl+S and the plan went on to its end.
        self.assertEqual(actor.accept("approve"), "There is nothing to approve.")
        self.assertEqual(self.desk.keys, [])
        self.assertEqual((actor.autopilot.paused, actor.autopilot.last.state), (None, "cancelled"))
        self.assertFalse(self.plan_file.exists())
        self.assertEqual(actor.tasks.recent(1)[0].status, "cancelled")
        self.assertEqual(actor.accept("continue the plan"), "There is no paused plan.")

    def test_cancel_while_pause_holds_a_plan_cancels_that_plan_not_an_older_task(self):
        import voice_os.autopilot as autopilot

        old = autopilot.SEGMENT
        autopilot.SEGMENT = 1  # one step a round: Pause holds the plan between rounds
        self.addCleanup(setattr, autopilot, "SEGMENT", old)
        goal = "tell me what windows are open and save the file"
        actor = self._actor(_plan(["tell me what windows are open", "save the file"],
                                  {"part": 1, "do": "what windows are open"}, {"part": 2, "do": "save the file"}))
        older = actor.tasks.create("older", "open the old notes", ["open mousepad", "what windows are open"], [1, 0],
                                   "sentence")
        actor.tasks.move(older, "failed")
        run = actor.orchestrator.hooks.run

        def run_then_pause(step):
            said = run(step)
            actor.paused = True  # the window's Pause, pressed while the first step ran
            return said

        actor.orchestrator.hooks.run = run_then_pause
        self.assertTrue(actor.accept(f"autopilot {goal}").endswith(
            "Paused the plan after 1 of 2 steps. Resume listening, then say continue the plan, or stop."))
        actor.orchestrator.hooks.run = run
        actor.paused = False  # the window's Resume
        # Before this fix: "Cancelled the task open the old notes. ...", and the held plan and its file stayed.
        self.assertEqual(actor.accept("cancel the task"), f"Cancelled the task {goal}. Nothing more of it will run.")
        self.assertEqual(actor.tasks.get("older").status, "failed")
        self.assertIsNone(actor.autopilot.held)
        self.assertFalse(self.plan_file.exists())
        self.assertEqual(actor.accept("continue the plan"), "There is no paused plan.")
        self.assertEqual(self.desk.keys, [])

    def test_cancel_while_resume_asks_refuses_the_question_and_the_task_stays_cancelled(self):
        actor = self._actor()
        stored = actor.tasks.create("t1", "save and look", ["save the file", "what windows are open"], [2, 0],
                                    "sentence")
        actor.tasks.move(stored, "interrupted")
        self.assertTrue(actor.accept("resume the task").endswith("Say approve to continue from step 1, or reject."))
        self.assertEqual(actor.accept("cancel the task"), "Cancelled the task save and look. Nothing more of it will run.")
        # Without the question refused, "approve" ran the cancelled task again from step 1.
        self.assertEqual(actor.accept("approve"), "There is nothing to approve.")
        self.assertEqual((actor.tasks.get("t1").status, self.desk.keys), ("cancelled", []))


class PauseInRoundTests(unittest.TestCase):
    """Pause while a round of a plan runs, through the real actor and orchestrator and the default round size: the
    plan holds before its next step, which neither runs nor counts as failed."""

    setUp = CancelTaskTests.setUp
    _actor = CancelTaskTests._actor

    def test_pause_while_a_round_runs_holds_the_plan_before_its_next_step_and_continue_runs_it(self):
        goal = "tell me what windows are open and save the file"
        actor = self._actor(_plan(["tell me what windows are open", "save the file"],
                                  {"part": 1, "do": "what windows are open"}, {"part": 2, "do": "save the file"}))
        run = actor.orchestrator.hooks.run

        def run_then_pause(step):
            said = run(step)
            actor.paused = True  # the window's Pause, pressed while the first step ran
            return said

        actor.orchestrator.hooks.run = run_then_pause
        said = actor.accept(f"autopilot {goal}")
        actor.orchestrator.hooks.run = run
        # Before this fix the round went on: "save the file" was refused while paused ("Voice OS is paused. Say resume
        # listening."), recorded failed, replanned once, and the plan ended "Not done".
        self.assertTrue(said.endswith("Paused the plan after 1 of 2 steps. Resume listening, then say continue the "
                                      "plan, or stop."), said)
        session = actor.autopilot.last
        self.assertEqual((session.state, session.failed, session.blocked, session.replans), ("paused", {}, set(), 0))
        stored = actor.tasks.recent(1)[0]
        self.assertEqual((stored.status, stored.step_states), ("interrupted", ["verified", "pending"]))
        self.assertTrue(self.plan_file.exists())
        actor.paused = False  # the window's Resume
        self.assertIn("Say approve to press the keys for save", actor.accept("continue the plan"))
        said = actor.accept("approve")
        self.assertEqual([combo for _wid, combo in self.desk.keys], ["ctrl+s"])
        self.assertTrue(said.endswith("Every part of the request was carried out and checked: 2 parts, 2 steps."), said)
        self.assertFalse(self.plan_file.exists())

    def test_pause_before_an_approved_steps_rest_holds_the_plan_after_that_step(self):
        goal = "save the file and tell me what windows are open"
        actor = self._actor(_plan(["save the file", "tell me what windows are open"],
                                  {"part": 1, "do": "save the file"}, {"part": 2, "do": "what windows are open"}))
        self.assertIn("Say approve to press the keys for save", actor.accept(f"autopilot {goal}"))
        actor.paused = True  # the window's Pause; "approve" is still heard while paused
        said = actor.accept("approve")
        self.assertEqual([combo for _wid, combo in self.desk.keys], ["ctrl+s"])
        self.assertTrue(said.startswith("Pressed Ctrl+S in VS Code: save."), said)
        self.assertTrue(said.endswith("Paused the plan after 1 of 2 steps. Resume listening, then say continue the "
                                      "plan, or stop."), said)
        self.assertEqual(actor.autopilot.last.state, "paused")
        actor.paused = False
        said = actor.accept("continue the plan")
        self.assertTrue(said.endswith("Every part of the request was carried out and checked: 2 parts, 2 steps."), said)
        self.assertEqual([combo for _wid, combo in self.desk.keys], ["ctrl+s"])

    def test_cancel_after_a_pause_in_a_round_leaves_nothing_to_resume(self):
        goal = "tell me what windows are open and save the file"
        actor = self._actor(_plan(["tell me what windows are open", "save the file"],
                                  {"part": 1, "do": "what windows are open"}, {"part": 2, "do": "save the file"}))
        run = actor.orchestrator.hooks.run
        actor.orchestrator.hooks.run = lambda step: (run(step), setattr(actor, "paused", True))[0]
        actor.accept(f"autopilot {goal}")
        actor.orchestrator.hooks.run = run
        actor.paused = False
        self.assertEqual(actor.accept("cancel the task"), f"Cancelled the task {goal}. Nothing more of it will run.")
        # The held round is cancelled with its plan, so it is not resumed on its own outside the plan.
        self.assertEqual(actor.tasks.recent(1)[0].status, "cancelled")
        self.assertEqual(actor.accept("resume the task"), "There is no interrupted task to resume.")
        self.assertEqual((self.desk.keys, self.plan_file.exists()), ([], False))


class LiveStatusTests(unittest.TestCase):
    """"what are you doing", the window's checklist and plan line, and the orb's step follow the step in hand while a
    round of a plan runs or waits, not the round's first step; a task of several steps that waits is described too."""

    setUp = CancelTaskTests.setUp
    _actor = CancelTaskTests._actor
    GOAL = "tell me what windows are open and save the file"

    def _planned(self):
        return self._actor(_plan(["tell me what windows are open", "save the file"],
                                 {"part": 1, "do": "what windows are open"}, {"part": 2, "do": "save the file"}))

    def test_while_a_step_of_the_round_waits_everything_names_that_step_and_what_is_done(self):
        from voice_os.orb import step_line

        actor = self._planned()
        self.assertIn("Say approve to press the keys for save", actor.accept(f"autopilot {self.GOAL}"))
        # Before this fix: "Step 1 of 2: what windows are open. Waiting for your approval. 0 done so far."
        self.assertEqual(actor.accept("what are you doing"), f"Working on: {self.GOAL}. Step 2 of 2: save the file. "
                                                             "Waiting for your approval. 1 done so far.")
        self.assertIn("[✓] what windows are open\n[▶] save the file\nNow: waiting for your approval",
                      actor.autopilot.board())
        self.assertEqual(actor.board_lines()[0],
                         "Autopilot, waiting: what windows are open (done); save the file (waiting)")
        session = actor.autopilot.last
        self.assertEqual(step_line(session.position, [step.phrase for step in session.plan.steps]),
                         "Step 2 of 2: save the file.")
        # The bookkeeping still takes the round in when its outcome is known: the plan ends as before.
        said = actor.accept("approve")
        self.assertTrue(said.endswith("Every part of the request was carried out and checked: 2 parts, 2 steps."), said)

    def test_while_a_round_runs_the_checklist_follows_the_step_running(self):
        actor = self._planned()
        seen: list[tuple[int, list[str]]] = []
        run = actor.orchestrator.hooks.run

        def watch(step):
            # What the window draws while this step runs.
            seen.append((actor.autopilot.last.position, actor.autopilot.board().splitlines()[2:4]))
            return run(step)

        actor.orchestrator.hooks.run = watch
        actor.accept(f"autopilot {self.GOAL}")
        # Before this fix the second step ran under "[▶] what windows are open" and position 0.
        self.assertEqual(seen, [(0, ["[▶] what windows are open", "[ ] save the file"]),
                                (1, ["[✓] what windows are open", "[▶] save the file"])])

    def test_a_task_of_several_steps_that_waits_is_described(self):
        actor = self._actor()
        self.assertIn("Say approve to press the keys for save",
                      actor._run_steps(["what windows are open", "save the file"], goal="look and save"))
        # Before this fix: "Voice OS is idle."
        self.assertEqual(actor.accept("what are you doing"), "Working on: look and save. Step 2 of 2: save the file. "
                                                             "Waiting for your approval. 1 done so far.")


class RestartPlanTests(unittest.TestCase):
    """After a restart a plan kept on disk (state/autopilot.json) is what "resume the task", "cancel the task" and the
    window's hint act on: its round never runs on its own outside the plan."""

    setUp = CancelTaskTests.setUp
    _actor = CancelTaskTests._actor
    GOAL = "tell me what windows are open and save the file"

    def _crashed(self):
        """A plan whose second step waited for its approve when Voice OS stopped, then a new Voice OS on the same files:
        the open round is marked interrupted at start and the plan file is kept."""
        actor = self._actor(_plan(["tell me what windows are open", "save the file"],
                                  {"part": 1, "do": "what windows are open"}, {"part": 2, "do": "save the file"}))
        self.assertIn("Say approve to press the keys for save", actor.accept(f"autopilot {self.GOAL}"))
        later = self._actor()
        self.assertEqual((later.interrupted_at_start, self.plan_file.exists()), (1, True))
        return later

    def test_resume_the_task_after_a_restart_goes_on_with_the_plan_not_its_round_alone(self):
        later = self._crashed()
        # Before this fix: "Task: ... 1 of 2 steps are done. Next is step 2, save the file. Say approve to continue
        # from step 2, or reject." for the round alone: approved, it ran outside the plan, with no final check, and the
        # plan file stayed "waiting".
        self.assertIn("Say approve to press the keys for save", later.accept("resume the task"))
        said = later.accept("approve")
        self.assertEqual([combo for _wid, combo in self.desk.keys], ["ctrl+s"])
        self.assertTrue(said.endswith("Every part of the request was carried out and checked: 2 parts, 2 steps."), said)
        self.assertFalse(self.plan_file.exists())

    def test_the_window_names_the_interrupted_plan_and_its_words_continue_it(self):
        later = self._crashed()
        # Before this fix the window said "A task was interrupted: say “AIOS, resume the task”." for the plan's round.
        hint = later.resume_hint()
        self.assertEqual(hint, "A plan was interrupted: say “AIOS, continue the plan”.")
        words = hint.split("“AIOS, ", 1)[1].removesuffix("”.")
        self.assertIn("Say approve to press the keys for save", later.accept(words))
        said = later.accept("approve")
        self.assertTrue(said.endswith("Every part of the request was carried out and checked: 2 parts, 2 steps."), said)
        self.assertEqual(later.resume_hint(), "")

    def test_cancel_the_task_after_a_restart_drops_the_kept_plan_with_its_round(self):
        later = self._crashed()
        self.assertEqual(later.accept("cancel the task"), f"Cancelled the task {self.GOAL}. Nothing more of it will run.")
        # Before this fix only the round was cancelled: the plan file stayed and "continue the plan" ran the rest.
        self.assertFalse(self.plan_file.exists())
        self.assertEqual(later.accept("continue the plan"), "There is no paused plan.")
        self.assertEqual(later.accept("resume the task"), "There is no interrupted task to resume.")
        self.assertEqual((later.resume_hint(), self.desk.keys), ("", []))


class TimeoutInPlanTests(unittest.TestCase):
    """A step of a plan that times out, through the real actor, orchestrator and task store at the default round size.
    The runtime trips the stop token to end the step (Runtime._once), but nobody said stop: the plan ends with its
    account, the step that may have happened is named and never repeated, and what came after it is not run."""

    setUp = CancelTaskTests.setUp

    def _actor(self, slow: str, *answers):
        """``slow``'s capability takes longer than its timeout; ``self.ran`` counts how often it was started."""
        self.ran: list[dict[str, str]] = []

        def run(arguments, _ctx):
            self.ran.append(dict(arguments))
            time.sleep(0.3)
            return "Done."

        capabilities = {**CAPABILITIES, slow: replace(CAPABILITIES[slow], run=run, timeout_s=0.05)}
        actor = _actor(self.desk, tasks=self.path, agent_model=Scripted(*answers), capabilities=capabilities)
        actor.autopilot.store = self.plan_file
        return actor

    def test_a_step_that_times_out_ends_the_plan_with_its_account_not_as_a_stop(self):
        goal = "tell me what windows are open, tell me what app this is and save the file"
        actor = self._actor("where_am_i", _plan(
            ["tell me what windows are open", "tell me what app this is", "save the file"],
            {"part": 1, "do": "what windows are open"}, {"part": 2, "do": "what app is this"},
            {"part": 3, "do": "save the file"}))
        said = actor.accept(f"autopilot {goal}")
        # Before this fix: "Step 2, what app is this: That timed out. ... Autopilot ended.", the plan cancelled as if
        # the person had said stop, with no word of what was done and what may have happened.
        self.assertIn("Step 2, what app is this: That timed out.", said)
        self.assertNotIn("Autopilot ended", said)
        self.assertIn("I will not repeat a step that may have happened", said)
        self.assertTrue(said.endswith("Done and checked: 1 of 3 steps. Not confirmed, so it may have happened: what "
                                      "app is this. Not run: save the file."), said)
        session = actor.autopilot.last
        self.assertEqual((session.state, session.unknown, list(session.done)), ("failed", ["s2"], ["s1"]))
        stored = actor.tasks.recent(1)[0]
        self.assertEqual((stored.status, stored.step_states), ("failed", ["verified", "running", "pending"]))
        self.assertEqual((len(self.ran), self.desk.keys), (1, []))

    def test_an_approved_plan_step_that_times_out_is_named_as_may_have_happened(self):
        goal = "save the file and tell me what windows are open"
        actor = self._actor("key_action", _plan(["save the file", "tell me what windows are open"],
                                                {"part": 1, "do": "save the file"},
                                                {"part": 2, "do": "what windows are open"}))
        self.assertIn("Say approve to press the keys for save", actor.accept(f"autopilot {goal}"))
        said = actor.accept("approve")
        # Before this fix the plan ended "Autopilot ended." here too.
        self.assertNotIn("Autopilot ended", said)
        self.assertTrue(said.endswith("Done and checked: 0 of 2 steps. Not confirmed, so it may have happened: save the "
                                      "file. Not run: what windows are open."), said)
        self.assertEqual((actor.autopilot.last.state, actor.autopilot.last.unknown), ("failed", ["s1"]))
        self.assertEqual(actor.tasks.recent(1)[0].step_states, ["running", "pending"])
        self.assertEqual(len(self.ran), 1)


if __name__ == "__main__":
    unittest.main()
