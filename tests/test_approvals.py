"""One approval broker: tiers decide the words, a grant is spent once on what was asked, Stop drops it."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from tests.test_assistant import FakeAssistant
from tests.test_browse import BrowserDesk, BrowserScreen
from tests.test_controls import _actor
from tests.test_m1 import Desk
from tests.test_m2 import step
from voice_os.approvals import CHANGED, EXPIRED, GONE, PHRASE, Broker
from voice_os.assistant import Answer
from voice_os.cancel import CancelToken
from voice_os.registry import CAPABILITIES, Capability
from voice_os.runtime import Runtime
from voice_os.task import Task


class Clock:
    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        return self.now


def _ask(broker: Broker, clock: Clock, tier: int = 2, arguments: dict | None = None, on_drop=None, owner: str = "runtime"):
    return broker.ask(owner, capability="save_note", arguments=arguments or {"text": "hello"}, tier=tier,
                      summary="save the note", seconds=15.0, clock=clock, task_id="t1", step_id="s1", on_drop=on_drop)


class BrokerTests(unittest.TestCase):
    def setUp(self):
        self.clock = Clock()
        self.broker = Broker()

    def test_only_tiers_two_and_three_can_be_asked_for(self):
        for tier in (0, 1, 4, 5):
            with self.subTest(tier=tier):
                with self.assertRaises(ValueError):
                    _ask(self.broker, self.clock, tier=tier)
        self.assertIsNone(self.broker.waiting())

    def test_the_tier_decides_the_words(self):
        request = _ask(self.broker, self.clock, tier=3)
        self.assertEqual(request.phrase, "approve submit")
        self.assertEqual(self.broker.grant(request, "approve", "save_note", {"text": "hello"}, 3), PHRASE)
        self.assertIs(self.broker.waiting(), request)
        self.assertEqual(self.broker.grant(request, "approve submit", "save_note", {"text": "hello"}, 3), "")
        request = _ask(self.broker, self.clock, tier=2)
        self.assertEqual(self.broker.grant(request, "approve submit", "save_note", {"text": "hello"}, 2), PHRASE)
        self.assertEqual(self.broker.grant(request, "approve", "save_note", {"text": "hello"}, 2), "")

    def test_a_grant_is_spent_once(self):
        request = _ask(self.broker, self.clock)
        self.assertEqual(self.broker.grant(request, "approve", "save_note", {"text": "hello"}, 2), "")
        self.assertEqual(self.broker.grant(request, "approve", "save_note", {"text": "hello"}, 2), GONE)
        self.assertIsNone(self.broker.waiting())

    def test_a_grant_cannot_be_moved_to_other_arguments_another_capability_or_a_higher_tier(self):
        for capability, arguments, tier in (("save_note", {"text": "rm -rf"}, 2), ("send_message", {"text": "hello"}, 2),
                                            ("save_note", {"text": "hello"}, 3)):
            with self.subTest(capability=capability, arguments=arguments, tier=tier):
                request = _ask(self.broker, self.clock)
                self.assertEqual(self.broker.grant(request, "approve", capability, arguments, tier), CHANGED)
                # Refused once is refused for good: the right action cannot follow on the same grant.
                self.assertEqual(self.broker.grant(request, "approve", "save_note", {"text": "hello"}, 2), GONE)

    def test_time_runs_out(self):
        request = _ask(self.broker, self.clock)
        self.clock.now = 15.5
        self.assertIsNone(self.broker.waiting())
        self.assertEqual(self.broker.grant(request, "approve", "save_note", {"text": "hello"}, 2), EXPIRED)
        self.assertEqual(self.broker.history[-1]["event"], "expired")

    def test_a_new_request_supersedes_the_old_one_and_its_owner_forgets_it(self):
        dropped: list[str] = []
        first = _ask(self.broker, self.clock, on_drop=lambda: dropped.append("first"))
        second = _ask(self.broker, self.clock, arguments={"text": "other"}, owner="forms")
        self.assertEqual(dropped, ["first"])
        self.assertEqual(self.broker.grant(first, "approve", "save_note", {"text": "hello"}, 2), GONE)
        self.assertIs(self.broker.waiting("forms"), second)
        self.assertIsNone(self.broker.waiting("runtime"))

    def test_stop_drops_what_waits(self):
        dropped: list[str] = []
        request = _ask(self.broker, self.clock, on_drop=lambda: dropped.append("x"))
        self.assertTrue(self.broker.cancel())
        self.assertEqual(dropped, ["x"])
        self.assertEqual(self.broker.grant(request, "approve", "save_note", {"text": "hello"}, 2), GONE)
        self.assertFalse(self.broker.cancel())

    def test_reject_ends_only_the_request_that_waits(self):
        old = _ask(self.broker, self.clock)
        new = _ask(self.broker, self.clock)
        self.assertFalse(self.broker.reject(old))
        self.assertFalse(self.broker.reject(None))
        self.assertIs(self.broker.waiting(), new)
        self.assertTrue(self.broker.reject(new))
        self.assertEqual(self.broker.grant(new, "approve", "save_note", {"text": "hello"}, 2), GONE)

    def test_the_trail_keeps_ids_and_digests_not_arguments(self):
        trail = Path(tempfile.mkdtemp()) / "approvals.jsonl"
        broker = Broker(trail=trail)
        request = _ask(broker, self.clock, arguments={"text": "my private words"})
        broker.grant(request, "approve", "save_note", {"text": "my private words"}, 2)
        lines = [json.loads(line) for line in trail.read_text(encoding="utf-8").splitlines()]
        self.assertEqual([line["event"] for line in lines], ["requested", "granted"])
        self.assertEqual({line["request"] for line in lines}, {request.request_id})
        self.assertNotIn("private", trail.read_text(encoding="utf-8"))
        self.assertEqual(trail.stat().st_mode & 0o777, 0o600)


def _note_capability(calls: list[str], tier: int = 2) -> Capability:
    return Capability("save_note", tier, 2.0, 0, False, frozenset({"text"}),
                      lambda arguments, _ctx: calls.append(arguments["text"]) or "Saved.",
                      lambda _a, _c, said: (said == "Saved.", "saved"))


class RuntimeBindingTests(unittest.TestCase):
    def setUp(self):
        self.calls: list[str] = []
        self.runtime = Runtime(Desk(), CancelToken(), capabilities={**CAPABILITIES, "save_note": _note_capability(self.calls)})

    def test_a_step_changed_after_the_question_does_not_run_on_the_old_approve(self):
        task = Task("note", "save the note", 2, [step("save_note", {"text": "hello"})])
        self.assertEqual(self.runtime.execute(task), "Say approve to save the note.")
        task.steps[0].arguments["text"] = "something else"
        self.assertEqual(self.runtime.approve("approve"), "That approval is no longer valid, so I did not run it.")
        self.assertEqual(self.calls, [])
        self.assertEqual(self.runtime.audit.records[-1]["evidence"], "approval changed")
        self.assertEqual(self.runtime.approve("approve"), "There is nothing to approve.")

    def test_a_step_whose_tier_rose_needs_a_new_question(self):
        task = Task("note", "save the note", 2, [step("save_note", {"text": "hello"})])
        self.runtime.execute(task)
        self.runtime.capabilities["save_note"] = _note_capability(self.calls, tier=3)
        self.assertEqual(self.runtime.approve("approve"), "That approval is no longer valid, so I did not run it.")
        self.assertEqual(self.calls, [])

    def test_a_newer_question_takes_the_place_of_the_older_one(self):
        first = Task("one", "save the first note", 2, [step("save_note", {"text": "first"})])
        second = Task("two", "save the second note", 2, [step("save_note", {"text": "second"})])
        self.runtime.execute(first)
        self.runtime.execute(second)
        self.assertEqual(first.status, "cancelled")
        self.assertEqual(self.runtime.approve("approve"), "Saved.")
        self.assertEqual(self.calls, ["second"])

    def test_tier_four_is_never_asked(self):
        task = Task("x", "run sudo", 4, [step("save_note", {"text": "sudo"})])
        self.assertEqual(self.runtime.execute(task), "I cannot do that.")
        self.assertIsNone(self.runtime.approvals.waiting())
        self.assertEqual(self.calls, [])


class ActorTests(unittest.TestCase):
    def _actor(self, text: str):
        desk = BrowserDesk(["New Tab"])
        model = FakeAssistant(answer=Answer(text=text, model="stub", stop_reason="end_turn"))
        actor = _actor(desk, screen=BrowserScreen(desk, {}), local_model=model, spawn=lambda argv: desk._show("GitHub"))
        return desk, actor

    def test_stop_drops_a_waiting_plan_so_a_later_approve_runs_nothing(self):
        desk, actor = self._actor('{"steps": ["open git hub"]}')
        said = actor.accept("please get me over to the github website now")
        self.assertTrue(said.startswith("Plan with 1 step"), said)
        self.assertEqual(actor.approvals.waiting().owner, "actor")
        self.assertEqual(actor.accept("stop"), "Stopped.")
        actor.use_cancel(CancelToken())
        self.assertIsNone(actor.approvals.waiting())
        self.assertNotEqual(actor.accept("approve"), "Done, 1 steps. GitHub is open.")
        self.assertEqual(actor.tasks.count(), 0)
        self.assertEqual(actor.runtime.audit.records, [])

    def test_one_broker_serves_the_runtime_forms_writer_and_actor(self):
        _desk, actor = self._actor('{"steps": []}')
        self.assertIs(actor.runtime.approvals, actor.approvals)
        self.assertIs(actor.forms.approvals, actor.approvals)
        self.assertIs(actor.writer.approvals, actor.approvals)

    def test_a_plan_question_cannot_be_granted_after_it_expired(self):
        _desk, actor = self._actor('{"steps": ["open git hub"]}')
        actor.accept("please get me over to the github website now")
        ticket = actor.approvals.waiting()
        assert ticket is not None
        ticket.deadline = ticket.clock() - 1
        self.assertEqual(actor.accept("approve"), "That question expired. Ask again.")
        self.assertEqual(actor.tasks.count(), 0)


if __name__ == "__main__":
    unittest.main()
