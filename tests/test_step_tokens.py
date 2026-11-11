"""Each step runs on its own child of the utterance's cancel token (Phase 8 roadmap task 9; REQ-P8-003.6, critic C4).

A step past its time limit cancels only its own token, so only the helpers it started end: the spoken reply, the
recording and anything else on the utterance's token go on, and the token is not left cancelled. Stop cancels the
utterance's token and with it every step's. A second Stop is a no-op: it signals nothing again, so a process id
that ended and was reused is never hit. A program a step opens is never on any token (REQ-P7-001), so neither ends
it. Real ``sleep`` processes stand for helpers and programs (tests/faults.py); the desktop is a fake.
"""

from __future__ import annotations

import gc
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

from tests.faults import FAKE_CONTRACT, Faults, ended, running
from tests.test_controls import _actor
from tests.test_m1 import Desk
from tests.test_m2 import step
from voice_os.cancel import Cancelled, CancelToken
from voice_os.registry import CAPABILITIES, Capability
from voice_os.runtime import Runtime
from voice_os.task import Task

MOUSEPAD = ("mousepad", "Untitled - Mousepad", 900, 700)


class ChildTokenTests(unittest.TestCase):
    def test_stop_cancels_every_child_and_ends_each_childs_helper(self):
        faults = Faults(self)
        utterance = CancelToken()
        first, second = utterance.child(), utterance.child()
        helper = faults.launch()
        second.track(helper)
        utterance.cancel()
        for child in (first, second):
            with self.assertRaises(Cancelled):
                child.check()
        self.assertTrue(ended(helper))

    def test_cancelling_a_child_leaves_the_utterance_and_its_helpers(self):
        faults = Faults(self)
        utterance = CancelToken()
        reply = faults.launch()
        utterance.track(reply)
        child = utterance.child()
        helper = faults.launch()
        child.track(helper)
        child.cancel()
        self.assertTrue(ended(helper))
        utterance.check()
        self.assertTrue(running(reply), "cancelling one step ended a helper of the whole utterance")

    def test_a_step_that_begins_after_stop_is_cancelled_at_once(self):
        faults = Faults(self)
        utterance = CancelToken()
        utterance.cancel()
        child = utterance.child()
        with self.assertRaises(Cancelled):
            child.check()
        late = faults.launch()
        child.track(late)
        self.assertTrue(ended(late))

    def test_a_repeated_stop_signals_nothing_again_even_after_the_helper_exited(self):
        faults = Faults(self)
        utterance = CancelToken()
        child = utterance.child()
        helper = faults.launch()
        child.track(helper)
        # The helper ends on its own; its process group id may now be given to another program.
        faults.exit(helper)
        with mock.patch("voice_os.cancel._signal") as signal:
            utterance.cancel()
            self.assertEqual(signal.call_count, 1)
            utterance.cancel()
            child.cancel()
            self.assertEqual(signal.call_count, 1)
        with self.assertRaises(Cancelled):
            child.check()


    def test_stop_ends_a_helper_a_finished_step_left_running(self):
        faults = Faults(self)
        utterance = CancelToken()
        child = utterance.child()
        helper = faults.launch()
        child.track(helper)
        # The step is over and its token gone; its helper still runs.
        del child
        gc.collect()
        utterance.cancel()
        self.assertTrue(ended(helper), "Stop left running a helper a finished step had started")

    def test_a_helper_a_steps_time_limit_ended_is_not_signalled_again_by_stop(self):
        faults = Faults(self)
        utterance = CancelToken()
        child = utterance.child()
        child.track(faults.launch())
        with mock.patch("voice_os.cancel._signal") as signal:
            child.cancel()
            self.assertEqual(signal.call_count, 1)
            utterance.cancel()
            self.assertEqual(signal.call_count, 1)


    def test_a_helper_tracked_after_its_step_timed_out_is_signalled_once_and_not_remembered(self):
        faults = Faults(self)
        utterance = CancelToken()
        child = utterance.child()
        # The step's time limit ran out; its worker starts a helper afterwards.
        child.cancel()
        late = faults.launch()
        with mock.patch("voice_os.cancel._signal") as signal:
            child.track(late)
            self.assertEqual(signal.call_count, 1)
            faults.exit(late)
            self.assertNotIn(late.pid, utterance._groups, "a helper of a timed-out step stays on the utterance")
            self.assertNotIn(late.pid, child._groups)
            # A later Stop must not signal that process id again: it may belong to another program now.
            utterance.cancel()
            self.assertEqual(signal.call_count, 1)


def late_writer(path: Path, writes: list[float], seconds: float = 0.3, limit: float = 0.1) -> Capability:
    """A step that works in-process past its time limit, never checking its token, and then writes ``path``."""

    def run(_arguments: dict[str, str], _ctx: object) -> str:
        time.sleep(seconds)
        path.write_text("written")
        writes.append(time.monotonic())
        return "Wrote the file."

    return Capability("inspect_active_window", 0, limit, 0, False, frozenset(), run,
                      lambda *_: (path.exists(), "the file is there"), **FAKE_CONTRACT)


class LateCompletionTests(unittest.TestCase):
    """A step past its time limit whose in-process work ends later: the record must not say it never happened."""

    def wait_for(self, condition, seconds: float = 3.0) -> bool:
        deadline = time.monotonic() + seconds
        while time.monotonic() < deadline:
            if condition():
                return True
            time.sleep(0.01)
        return condition()

    def test_a_late_effect_is_recorded_and_said_when_it_lands(self):
        with tempfile.TemporaryDirectory() as folder:
            target, writes, heard = Path(folder) / "out.txt", [], []
            # Past its limit (0.1 s) and the 0.4 s the runtime waits after cancelling its token.
            late = late_writer(target, writes, seconds=0.8)
            runtime = Runtime(Desk(), CancelToken(), capabilities={"inspect_active_window": late})
            runtime.speaker = heard.append
            said = runtime.execute(Task("t", "Read the active window.", 0, [step("inspect_active_window", {})]))
            self.assertEqual(said, "That timed out.")
            self.assertFalse(target.exists())
            self.assertEqual(runtime.audit.records[-1]["evidence"], "timeout")
            self.assertTrue(self.wait_for(lambda: len(runtime.audit.records) >= 2), "the late effect left no record")
            self.assertTrue(target.exists())
            late = runtime.audit.records[-1]
            self.assertEqual((late["task_id"], late["capability"], late["verified"]), ("t", "inspect_active_window", False))
            self.assertEqual(late["evidence"], "finished after its time limit; not verified")
            self.assertIn("Wrote the file.", late["outcome"])
            self.assertEqual(heard, ["A step that timed out finished after all: Read the active window."])

    def test_the_same_step_is_not_started_again_while_the_late_one_still_runs(self):
        with tempfile.TemporaryDirectory() as folder:
            target, writes = Path(folder) / "out.txt", []
            runtime = Runtime(Desk(), CancelToken(),
                              capabilities={"inspect_active_window": late_writer(target, writes, seconds=1.0)})
            task = Task("t", "Read the active window.", 0, [step("inspect_active_window", {})])
            self.assertEqual(runtime.execute(task), "That timed out.")
            said = runtime.execute(Task("t2", "Read the active window.", 0, [step("inspect_active_window", {})]))
            self.assertEqual(said, "The last time it was asked, that step ran past its time limit and is still "
                                   "running, so I did not start it again.")
            self.assertEqual(runtime.audit.records[-1]["evidence"], "still running")
            self.assertTrue(self.wait_for(lambda: len(writes) == 1))
            time.sleep(0.2)
            self.assertEqual(len(writes), 1, "a second run began while the first still worked")
            # Once the late one is over, the step runs again as before.
            self.assertTrue(self.wait_for(lambda: len(runtime.audit.records) >= 3))
            self.assertEqual(runtime.execute(Task("t3", "Read the active window.", 0, [step("inspect_active_window", {})])),
                             "That timed out.")
            self.assertTrue(self.wait_for(lambda: len(writes) == 2))

    def test_a_step_that_ends_just_after_its_limit_says_what_it_did(self):
        with tempfile.TemporaryDirectory() as folder:
            target, writes = Path(folder) / "out.txt", []
            runtime = Runtime(Desk(), CancelToken(),
                              capabilities={"inspect_active_window": late_writer(target, writes, seconds=0.2)})
            said = runtime.execute(Task("t", "Read the active window.", 0, [step("inspect_active_window", {})]))
            self.assertTrue(target.exists())
            self.assertEqual(said, "Wrote the file.")
            record = runtime.audit.records[-1]
            self.assertEqual((record["verified"], record["evidence"]),
                             (True, "the file is there; finished after its time limit"))


class StepTimeoutTests(unittest.TestCase):
    def test_a_step_past_its_time_limit_ends_only_its_own_helper(self):
        faults = Faults(self)
        token = CancelToken()
        # The spoken reply of this utterance, on its token as the window puts it.
        reply = faults.launch()
        token.track(reply)
        runtime = Runtime(Desk(), token, capabilities={"inspect_active_window": faults.hanging()})
        said = runtime.execute(Task("t", "Read the active window.", 0, [step("inspect_active_window", {})]))
        self.assertEqual(said, "That timed out.")
        self.assertTrue(ended(faults.helpers[0]), "the timed-out step's helper still runs")
        self.assertFalse(token.cancelled, "a step's timeout cancelled the whole utterance")
        self.assertTrue(running(reply), "a step's timeout ended the utterance's spoken reply")

    def test_stop_during_a_step_still_ends_the_steps_helper(self):
        faults = Faults(self)
        token = CancelToken()
        runtime = Runtime(Desk(), token, capabilities={"inspect_active_window": faults.hanging(seconds=10.0)})

        def stop_once_the_helper_runs() -> None:
            deadline = time.monotonic() + 10
            while not faults.helpers and time.monotonic() < deadline:
                time.sleep(0.01)
            token.cancel()

        stopper = threading.Thread(target=stop_once_the_helper_runs, daemon=True)
        stopper.start()
        said = runtime.execute(Task("t", "Read the active window.", 0, [step("inspect_active_window", {})]))
        stopper.join(5)
        self.assertEqual(said, "Stopped.")
        self.assertTrue(ended(faults.helpers[0]), "Stop left the step's helper running")


class TaskTimeoutTests(unittest.TestCase):
    """Through the actor and the orchestrator: step 1 opens Mousepad, step 2 runs past its time limit, then Stop."""

    def test_a_timeout_after_a_launch_and_a_stop_leave_the_launched_program_running(self):
        faults = Faults(self)
        desk = Desk()
        launched: list = []

        def spawn(_argv):
            program = faults.launch()
            launched.append(program)
            desk.add(*MOUSEPAD)
            return program

        actor = _actor(desk, spawn=spawn,
                       capabilities={**CAPABILITIES, "inspect_active_window": faults.hanging()})
        # An empty /proc stand-in: the memory check before a start passes whatever this machine has free.
        actor.runtime.proc = Path(tempfile.mkdtemp())
        said = actor._run_steps(["open mousepad", "what window is this"], goal="open mousepad and look")
        self.assertEqual(said, "Step 2, what window is this: That timed out. I could not confirm it, so I stopped "
                               "and will not repeat it.")
        self.assertEqual(len(launched), 1)
        self.assertTrue(ended(faults.helpers[0]), "the timed-out step's helper still runs")
        self.assertFalse(actor.cancel.cancelled, "a step's timeout cancelled the whole utterance")
        self.assertTrue(running(launched[0]), "the timeout ended the Mousepad step 1 opened")
        self.assertEqual(actor.accept("stop"), "Stopped.")
        self.assertEqual(actor.accept("stop"), "Stopped.")
        self.assertTrue(running(launched[0]), "Stop ended the Mousepad step 1 opened")


if __name__ == "__main__":
    unittest.main()
