"""Model plans: only known commands, checked by the fixed planner; a plan runs only after approve.

The model is a stand-in that returns fixed text; nothing calls a real model.
"""

from __future__ import annotations

import unittest

from tests.test_assistant import FakeAssistant
from tests.test_browse import BrowserDesk, BrowserScreen
from tests.test_controls import _actor
from voice_os.assistant import Answer
from voice_os.planning import PLAN_SYSTEM, build_plan, plan_request, steps_from_text
from voice_os.runtime import plan


def _model(text: str) -> FakeAssistant:
    return FakeAssistant(answer=Answer(text=text, model="stub", stop_reason="end_turn"))


class ParseTests(unittest.TestCase):
    def test_the_steps_come_from_json_even_after_a_thinking_block(self):
        self.assertEqual(steps_from_text('<think>hmm {"steps": ["x"]}</think> {"steps": ["open firefox", "scroll down"]}'),
                         ["open firefox", "scroll down"])
        self.assertEqual(steps_from_text('{"steps": [{"say": "open firefox"}]}'), ["open firefox"])
        self.assertIsInstance(steps_from_text("Sure! First open Firefox."), str)
        self.assertIsInstance(steps_from_text('{"steps": "open firefox"}'), str)
        self.assertIsInstance(steps_from_text('{"steps": [1, 2]}'), str)


class BuildTests(unittest.TestCase):
    def test_a_plan_of_known_commands_gets_its_risk_from_the_registry(self):
        checked = build_plan("look at github", ["open firefox", "Open Git Hub.", "close this window"], plan, "model: stub")
        self.assertNotIsInstance(checked, str)
        assert not isinstance(checked, str)
        self.assertEqual([step.capability for step in checked.steps], ["launch_application", "open_site", "close_window"])
        self.assertEqual([step.risk_level for step in checked.steps], [1, 1, 2])
        self.assertEqual([step.approval_required for step in checked.steps], [False, False, True])
        self.assertIn("Steps that change something still ask on their own: close this window.", checked.preview())

    def test_one_unknown_or_forbidden_step_refuses_the_whole_plan(self):
        for phrases in (["open firefox", "format the disk"], ["delete everything in downloads"], ["approve submit"],
                        ["run apt upgrade"], ["open firefox"] * 9, []):
            with self.subTest(phrases=phrases):
                self.assertIsInstance(build_plan("goal", phrases, plan, "model: stub"), str)


class RequestTests(unittest.TestCase):
    def test_without_a_ready_model_fixed_commands_still_work(self):
        self.assertIn("Complex task planning is unavailable", str(plan_request("do things", None, plan)))
        absent = FakeAssistant(key="")
        said = str(plan_request("do things", absent, plan))
        self.assertTrue(said.startswith("Complex task planning is unavailable: The Claude API key is not set."), said)
        self.assertEqual(absent.prompts, [])

    def test_the_prompt_holds_the_rules_and_the_request_but_no_page_text(self):
        model = _model('{"steps": ["open firefox"]}')
        checked = plan_request("open the browser for me", model, plan, context="terminal window titled 'Terminal'")
        self.assertNotIsInstance(checked, str)
        self.assertIn("Request: open the browser for me", model.prompts[0])
        self.assertIn("JSON only", PLAN_SYSTEM)


class ActorTests(unittest.TestCase):
    def _actor(self, text: str):
        desk = BrowserDesk(["New Tab"])
        model = _model(text)
        # "firefox --new-tab https://github.com" opens GitHub in the same window.
        actor = _actor(desk, screen=BrowserScreen(desk, {}), local_model=model, spawn=lambda argv: desk._show("GitHub"))
        return desk, actor, model

    def test_a_request_outside_the_fixed_commands_becomes_a_plan_that_waits_for_approve(self):
        desk, actor, model = self._actor('{"steps": ["open git hub", "what windows are open"]}')
        said = actor.accept("please get me over to the github website and list what is open")
        self.assertTrue(said.startswith("Plan with 2 steps: 1, open git hub; 2, what windows are open."), said)
        self.assertTrue(said.endswith("Say approve to run it, or reject."), said)
        self.assertEqual(desk.keys, [])
        self.assertEqual(len(model.prompts), 1)
        said = actor.accept("approve")
        self.assertTrue(said.startswith("Done, 2 steps. GitHub is open."), said)
        stored = actor.tasks.recent(1)[0]
        self.assertEqual((stored.status, stored.source, stored.step_states), ("completed", "model: stub", ["verified", "verified"]))

    def test_a_rejected_plan_runs_nothing(self):
        desk, actor, _model_ = self._actor('{"steps": ["open git hub"]}')
        actor.accept("please get me over to the github website now")
        self.assertEqual(actor.accept("reject"), "Rejected. Nothing ran.")
        self.assertEqual(actor.runtime.audit.records, [])
        self.assertEqual(actor.tasks.count(), 0)

    def test_a_plan_with_a_command_from_a_page_or_a_model_slip_is_refused(self):
        _desk, actor, _model_ = self._actor('{"steps": ["open git hub", "delete everything in downloads"]}')
        said = actor.accept("please get me over to the github website now")
        self.assertIn("is not one command I can run, so I did not use the plan", said)
        self.assertIsNone(actor.confirm_wait)

    def test_short_misheard_words_never_reach_the_model(self):
        _desk, actor, model = self._actor('{"steps": ["open git hub"]}')
        self.assertEqual(actor.accept("banana split"), "I did not catch that.")
        self.assertEqual(model.prompts, [])


class MemoryShortTests(unittest.TestCase):
    """A real LocalModel against a stand-in Ollama whose only model does not fit in free memory."""

    def setUp(self):
        from tests.test_assistant import StandInOllama
        from voice_os.assistant import LocalModel

        self.ollama = StandInOllama(models=(("qwen3:4b", 2_497_293_931),), reply='{"steps": ["open git hub"]}')
        self.addCleanup(self.ollama.close)
        self.free = 1000
        self.model = LocalModel(settings=lambda: ("qwen3:0.6b", self.ollama.url), available_mib=lambda: self.free,
                                metrics=None)
        self.desk = BrowserDesk(["New Tab"])
        self.actor = _actor(self.desk, screen=BrowserScreen(self.desk, {}), local_model=self.model,
                            spawn=lambda argv: self.desk._show("GitHub"))

    def test_fixed_commands_work_and_planning_says_why_it_is_unavailable(self):
        said = self.actor.accept("please get me over to the github website and list what is open")
        self.assertTrue(said.startswith("Complex task planning is unavailable: Memory is too low to load a local model: "
                                        "1000 MiB free"), said)
        self.assertTrue(said.endswith("Fixed commands still work."), said)
        self.assertEqual(self.ollama.requests, [])
        status = self.actor.accept("model status")
        self.assertTrue(status.startswith("No local model can answer now. Memory is too low"), status)
        self.assertIn("qwen3:0.6b is not installed. Installed: qwen3:4b (2.3 GB).", status)
        self.assertEqual(self.actor.accept("open git hub"), "GitHub is open.")

    def test_when_memory_frees_up_the_installed_model_plans(self):
        self.free = 4000
        said = self.actor.accept("please get me over to the github website now")
        self.assertTrue(said.startswith("Plan with 1 step: 1, open git hub."), said)
        self.assertEqual(self.ollama.requests[0]["model"], "qwen3:4b")


if __name__ == "__main__":
    unittest.main()
