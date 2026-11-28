"""Each step runs on its own child of the utterance's cancel token (Phase 8 roadmap task 9; REQ-P8-003.6, critic C4).

A step past its time limit cancels only its own token, so only the helpers it started end: the spoken reply, the
recording and anything else on the utterance's token go on, and the token is not left cancelled. Stop cancels the
utterance's token and with it every step's. A second Stop is a no-op: it signals nothing again, so a process id
that ended and was reused is never hit. A program a step opens is never on any token (REQ-P7-001), so neither ends
it. Real ``sleep`` processes stand for helpers and programs (tests/faults.py); the desktop is a fake.
"""

from __future__ import annotations

import dataclasses
import gc
import tempfile
import threading
import time
import unittest
from tests.gateways import memory_gateway, memory_log  # noqa: F401
from pathlib import Path
from unittest import mock

from tests.faults import FAKE_CONTRACT, Faults, ended, running
from tests.test_controls import _actor
from tests.test_m1 import Desk
from tests.test_m2 import step
from voice_os.cancel import Cancelled, CancelToken
from voice_os.contracts import result_from_records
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
            runtime = Runtime(Desk(), CancelToken(), capabilities={"inspect_active_window": late}, gateway=memory_gateway())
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
                              capabilities={"inspect_active_window": late_writer(target, writes, seconds=1.0)}, gateway=memory_gateway())
            task = Task("t", "Read the active window.", 0, [step("inspect_active_window", {})])
            self.assertEqual(runtime.execute(task), "That timed out.")
            said = runtime.execute(Task("t2", "Read the active window.", 0, [step("inspect_active_window", {})]))
            self.assertTrue(said.startswith("The last inspect active window step is still running past its time "
                                            "limit, so I did not start it again."), said)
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
                              capabilities={"inspect_active_window": late_writer(target, writes, seconds=0.2)}, gateway=memory_gateway())
            said = runtime.execute(Task("t", "Read the active window.", 0, [step("inspect_active_window", {})]))
            self.assertTrue(target.exists())
            self.assertEqual(said, "Wrote the file.")
            record = runtime.audit.records[-1]
            self.assertEqual((record["verified"], record["evidence"]),
                             (True, "the file is there; finished after its time limit"))


    def test_the_desktop_app_says_a_late_finish_through_the_actor(self):
        with tempfile.TemporaryDirectory() as folder:
            target, writes, heard = Path(folder) / "out.txt", [], []
            actor = _actor(capabilities={**CAPABILITIES,
                                         "inspect_active_window": late_writer(target, writes, seconds=0.8)})
            # The window shows and speaks what the actor says unasked (panel: actor.notify = its _confirm).
            actor.notify = heard.append
            self.assertIn("That timed out.", actor.accept("what window is this"))
            self.assertEqual(heard, [])
            self.assertTrue(self.wait_for(lambda: bool(heard)), "the desktop app never said the late finish")
            self.assertTrue(target.exists())
            self.assertEqual(len(heard), 1)
            self.assertTrue(heard[0].startswith("A step that timed out finished after all: "), heard)

    def test_a_late_effect_whose_notes_write_is_refused_is_said_as_maybe_done(self):
        with tempfile.TemporaryDirectory() as folder:
            made, heard = Path(folder) / "made", []

            def run(_arguments: dict[str, str], ctx) -> str:
                # The makefiles pattern: check the token, commit (slowly), then note what was made.
                ctx.cancel.check()
                time.sleep(0.8)
                made.mkdir()
                ctx.notes["made"] = ("folder", str(made), "")
                return "Made the folder."

            slow = Capability("inspect_active_window", 0, 0.1, 0, False, frozenset(), run,
                              lambda *_: (True, ""), **FAKE_CONTRACT)
            runtime = Runtime(Desk(), CancelToken(), capabilities={"inspect_active_window": slow}, gateway=memory_gateway())
            runtime.notify = heard.append
            said = runtime.execute(Task("t", "Make a folder.", 0, [step("inspect_active_window", {})]))
            self.assertEqual(said, "That timed out.")
            self.assertTrue(self.wait_for(lambda: len(runtime.audit.records) >= 2))
            self.assertTrue(made.exists())
            late = runtime.audit.records[-1]
            self.assertEqual((late["evidence"], late["verified"]), ("outcome unknown after its time limit", False))
            self.assertNotIn("without finishing", late["outcome"])
            self.assertEqual(heard, ["A step that timed out may have finished after all: Make a folder. Check it "
                                     "before you ask for it again."])

    def test_a_step_stopped_at_its_own_check_after_the_limit_is_not_said(self):
        heard: list[str] = []

        def run(_arguments: dict[str, str], ctx) -> str:
            time.sleep(0.8)
            ctx.cancel.check()
            raise AssertionError("ran past its check")

        slow = Capability("inspect_active_window", 0, 0.1, 0, False, frozenset(), run,
                          lambda *_: (True, ""), **FAKE_CONTRACT)
        runtime = Runtime(Desk(), CancelToken(), capabilities={"inspect_active_window": slow}, gateway=memory_gateway())
        runtime.notify = heard.append
        self.assertEqual(runtime.execute(Task("t", "Look.", 0, [step("inspect_active_window", {})])), "That timed out.")
        self.assertTrue(self.wait_for(lambda: len(runtime.audit.records) >= 2))
        self.assertEqual(runtime.audit.records[-1]["evidence"], "ended after its time limit")
        self.assertEqual(heard, [])

    def test_a_late_record_is_not_counted_as_a_later_requests_record(self):
        with tempfile.TemporaryDirectory() as folder:
            target, writes = Path(folder) / "out.txt", []
            runtime = Runtime(Desk(), CancelToken(),
                              capabilities={"inspect_active_window": late_writer(target, writes, seconds=0.8)}, gateway=memory_gateway())
            runtime.execute(Task("t", "Read the active window.", 0, [step("inspect_active_window", {})]))
            # Another request begins; the first step's worker ends while it runs.
            before = runtime.audit.mark()
            self.assertTrue(self.wait_for(lambda: len(runtime.audit.records) >= 2))
            late = runtime.audit.records[-1]
            self.assertEqual(late["task_id"], "t")
            self.assertEqual(runtime.audit.since(before), [], "a late row counted as the next request's record")
            ok = {"task_id": "u", "verified": True, "approval": "not_required", "outcome": "Done.", "evidence": "x"}
            self.assertEqual(result_from_records([ok, late], "Done.").outcome, result_from_records([ok], "Done.").outcome)

    def test_a_private_steps_late_notice_names_the_step_not_the_request(self):
        with tempfile.TemporaryDirectory() as folder:
            target, writes, heard = Path(folder) / "out.txt", [], []
            private = dataclasses.replace(late_writer(target, writes, seconds=0.8), private=True)
            runtime = Runtime(Desk(), CancelToken(), capabilities={"inspect_active_window": private}, gateway=memory_gateway())
            runtime.notify = heard.append
            runtime.execute(Task("t", "Read my secret diary entry.", 0, [step("inspect_active_window", {})]))
            self.assertTrue(self.wait_for(lambda: bool(heard)))
            self.assertNotIn("diary", heard[0])
            self.assertEqual(heard, ["A step that timed out finished after all: the inspect active window step."])

    def test_the_refusal_to_start_it_again_expires(self):
        with tempfile.TemporaryDirectory() as folder:
            target, writes = Path(folder) / "out.txt", []
            # A limit of 0.3 s: refused for ten times that (3 s) from its worker's start at most, though the worker
            # runs for 6 s. (It was 0.1 s and 2 s; a loaded machine took more than the 0.5 s that left between the
            # report and the second ask: the 2026-11-20 merge of #32, stop report AIOS-STOP-20261120T1046-merge.)
            stuck = late_writer(target, writes, seconds=6.0, limit=0.3)
            runtime = Runtime(Desk(), CancelToken(), capabilities={"inspect_active_window": stuck}, gateway=memory_gateway())
            # Preserve main's timing slack and guard the measured interval from heap collection.
            gc.collect()
            collecting = gc.isenabled()
            gc.disable()
            try:
                self.assertEqual(runtime.execute(Task("t", "Look.", 0, [step("inspect_active_window", {})])),
                                 "That timed out.")
                # Reported timed out at least 0.7 s after its worker began (its 0.3 s limit, then the runtime's 0.4 s
                # wait), so the refusal has at most 2.3 s left here, however late the worker began: the second ask has
                # that long to come, which outlasts a pause such as a long collection on a loaded machine (decisions
                # entry 46).
                reported = time.monotonic()
                said = runtime.execute(Task("t2", "Look.", 0, [step("inspect_active_window", {})]))
            finally:
                if collecting:
                    gc.enable()
            self.assertRegex(said, r"^The last inspect active window step is still running past its time limit, so I "
                                   r"did not start it again\. If it does not finish, say it again in [123] seconds?\.$")
            time.sleep(max(0.0, reported + 2.31 - time.monotonic()))
            # It runs again because its refusal ended, not because its worker did: the first worker, 6 s long, began
            # at most 0.7 s before the report, so it has not written yet.
            self.assertEqual(writes, [])
            self.assertEqual(runtime.execute(Task("t3", "Look.", 0, [step("inspect_active_window", {})])),
                             "That timed out.")
            self.assertTrue(self.wait_for(lambda: len(writes) == 2, seconds=12))

    def test_a_tier_2_step_is_refused_until_its_late_worker_ends(self):
        with tempfile.TemporaryDirectory() as folder:
            target, writes = Path(folder) / "out.txt", []
            # The worker runs 2 s, so a pause in this test (decisions entry 46) cannot end it before the second ask.
            consequential = dataclasses.replace(late_writer(target, writes, seconds=2.0, limit=0.05), tier=2)
            runtime = Runtime(Desk(), CancelToken(), capabilities={"inspect_active_window": consequential}, gateway=memory_gateway())

            def ask_and_approve(task_id: str) -> str:
                asked = runtime.execute(Task(task_id, "Write the file.", 2, [step("inspect_active_window", {})]))
                self.assertIn("Say approve", asked)
                return runtime.approve("approve")

            self.assertEqual(ask_and_approve("t"), "That timed out.")
            # Past ten times its limit (0.5 s): a tier-2 step stays refused while its worker lives.
            time.sleep(0.6)
            self.assertEqual(ask_and_approve("t2"), "The last inspect active window step is still running past its "
                                                    "time limit, so I did not start it again; check it before you ask "
                                                    "again.")
            self.assertTrue(self.wait_for(lambda: any(record.get("late") for record in runtime.audit.records)))
            self.assertEqual(ask_and_approve("t3"), "That timed out.")
            self.assertTrue(self.wait_for(lambda: len(writes) == 2, seconds=4))


class StepTimeoutTests(unittest.TestCase):
    def test_a_step_past_its_time_limit_ends_only_its_own_helper(self):
        faults = Faults(self)
        token = CancelToken()
        # The spoken reply of this utterance, on its token as the window puts it.
        reply = faults.launch()
        token.track(reply)
        runtime = Runtime(Desk(), token, capabilities={"inspect_active_window": faults.hanging()}, gateway=memory_gateway())
        said = runtime.execute(Task("t", "Read the active window.", 0, [step("inspect_active_window", {})]))
        self.assertEqual(said, "That timed out.")
        self.assertTrue(ended(faults.helpers[0]), "the timed-out step's helper still runs")
        self.assertFalse(token.cancelled, "a step's timeout cancelled the whole utterance")
        self.assertTrue(running(reply), "a step's timeout ended the utterance's spoken reply")

    def test_stop_during_a_step_still_ends_the_steps_helper(self):
        faults = Faults(self)
        token = CancelToken()
        runtime = Runtime(Desk(), token, capabilities={"inspect_active_window": faults.hanging(seconds=10.0)}, gateway=memory_gateway())

        def stop_once_the_helper_runs() -> None:
            deadline = time.monotonic() + 10
            while not faults.helpers and time.monotonic() < deadline:
                time.sleep(0.01)
            token.cancel()

        stopper = threading.Thread(target=stop_once_the_helper_runs, daemon=True)
        stopper.start()
        said = runtime.execute(Task("t", "Read the active window.", 0, [step("inspect_active_window", {})]))
        stopper.join(5)
        self.assertEqual(said, "Stopped. It may have taken effect.")  # its run had begun (honest-outcomes H7)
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
