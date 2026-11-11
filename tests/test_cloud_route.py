"""Where screen text, drafts and project files go (s2-local-model-is-cloud-chain, 2026-11-11).

``ctx.local_model`` is the window's model chain (llm.files_model): with ``cloud_files yes`` its cloud providers come
before the local model. Screen words and drafts stay on the local model unless config/agent.txt's
``cloud_screen_text`` allows the cloud; project files go to a cloud model only after "approve" (tier 2, from the
route bound before the tier, never from a model), and the question names the provider.

Every model here is a fake: nothing reaches a network or a paid model.
"""

from __future__ import annotations

import unittest
from unittest import mock

import tests.test_fixes as fix_tests
import tests.test_patches as patch_tests
from tests.test_assistant import FakeAssistant, _explainer
from tests.test_controls import _actor
from tests.test_handsfree import PAGE_WORDS, Screen, _desk
from tests.test_patches import NEW, _fenced
from tests.test_revision import setup as editor_setup
from voice_os.assistant import Answer
from voice_os.llm import ModelChain
from voice_os.registry import CAPABILITIES, tier_for
from voice_os.report import AgentSettings

FLASH = "OpenRouter deepseek/deepseek-v4.1-flash"


class Local(FakeAssistant):
    label = "qwen3 on this computer"
    cloud = False


class Cloud(FakeAssistant):
    """A cloud provider's stand-in: ``cloud`` True, as voice_os.report.is_cloud reads it."""

    label = FLASH
    cloud = True


def _answer(text: str, model: str) -> Answer:
    return Answer(text=text, model=model, stop_reason="end_turn")


def _settings(**changes: object) -> mock._patch[object]:
    return mock.patch("voice_os.report.load_settings", return_value=AgentSettings(**changes))  # type: ignore[arg-type]


def _approvals(actor: object) -> list[dict[str, object]]:
    return [record for record in actor.runtime.audit.records if record["approval"] == "pending"]  # type: ignore[attr-defined]


class ScreenTextTests(unittest.TestCase):
    """"describe my screen" (tier 1) sends up to 4000 OCR characters; cloud_screen_text decides where."""

    def _actor(self) -> tuple[object, Cloud, Local]:
        desk, _firefox, _page = _desk()
        cloud = Cloud(answer=_answer("A cloud description.", "deepseek"))
        local = Local(answer=_answer("An installation guide.", "qwen3"))
        return _actor(desk, screen=Screen(PAGE_WORDS), local_model=ModelChain([cloud, local])), cloud, local

    def test_with_screen_text_off_the_words_reach_only_the_local_model(self):
        actor, cloud, local = self._actor()
        with _settings(cloud_screen_text=False):
            said = actor.accept("describe my screen")  # type: ignore[attr-defined]
        self.assertEqual(said, "An installation guide.")
        self.assertEqual(cloud.prompts, [])
        self.assertIn("Run the installer once.", local.prompts[0])
        self.assertEqual(_approvals(actor), [])

    def test_with_screen_text_on_a_cloud_model_gets_the_words_only_after_approve(self):
        actor, cloud, local = self._actor()
        with _settings(cloud_screen_text=True):
            asked = actor.accept("describe my screen")  # type: ignore[attr-defined]
            self.assertEqual(asked, f"Say approve to send the words on the screen to {FLASH}, a cloud model, to "
                                    "describe the screen.")
            self.assertEqual((cloud.prompts, local.prompts), ([], []))
            self.assertEqual(actor.accept("approve"), "A cloud description.")  # type: ignore[attr-defined]
        self.assertIn("Run the installer once.", cloud.prompts[0])
        self.assertEqual(actor.runtime.audit.records[-1]["tier"], 2)  # type: ignore[attr-defined]

    def test_a_rewrite_draft_reaches_only_the_local_model_while_screen_text_is_off(self):
        cloud = Cloud(answer=_answer("Cloud rewrite.", "deepseek"))
        local = Local(answer=_answer("Hello NASA. I work here.", "qwen3"))
        desk, wid, actor = editor_setup(local_model=ModelChain([cloud, local]))
        with _settings(cloud_screen_text=False):
            preview = actor.accept("make it shorter")
        self.assertEqual(preview, "Revision preview: Hello NASA. I work here. Say approve within 15 seconds, or reject.")
        self.assertEqual(cloud.prompts, [])
        self.assertIn("hello  NASA . i work here", local.prompts[0])
        self.assertEqual(desk.body[wid], "hello  NASA . i work here")

    def test_a_rewrite_without_a_local_model_says_so_and_sends_nothing(self):
        cloud = Cloud(answer=_answer("Cloud rewrite.", "deepseek"))
        _desk_, _wid, actor = editor_setup(local_model=ModelChain([cloud]))
        with _settings(cloud_screen_text=False):
            said = actor.accept("rewrite professionally")
        self.assertIn("local language model", said)
        self.assertEqual(cloud.prompts, [])


class ProjectFileTests(unittest.TestCase):
    """Project files on a cloud route are tier 2, as the same files sent to Claude (explain_with_claude) are."""

    def _fix_actor(self, cloud: Cloud, local: Local) -> object:
        fix_tests.FixTests.setUp(self)  # type: ignore[arg-type]
        return _actor(self.desk, files=self.actor.runtime.files,  # type: ignore[attr-defined]
                      local_model=ModelChain([cloud, local]))

    def test_explain_this_file_asks_before_the_file_goes_to_a_cloud_model(self):
        cloud = Cloud(answer=_answer("It adds two numbers.", "deepseek"))
        local = Local(answer=_answer("unused", "qwen3"))
        actor = self._fix_actor(cloud, local)
        asked = actor.accept("explain this file")  # type: ignore[attr-defined]
        self.assertEqual(asked, f"Say approve to send project files to {FLASH}, a cloud model, to explain the file "
                                "open in VS Code.")
        self.assertEqual((cloud.prompts, local.prompts), ([], []))
        self.assertEqual(actor.accept("approve"), "About calc/ops.py. It adds two numbers.")  # type: ignore[attr-defined]
        self.assertIn("def add(a, b):", cloud.prompts[0])
        record = actor.runtime.audit.records[-1]  # type: ignore[attr-defined]
        self.assertEqual((record["capability"], record["tier"], record["approval"]), ("explain_file", 2, "spoken"))

    def test_a_local_route_explains_at_tier_0_and_never_falls_through_to_the_cloud(self):
        # The cloud provider has no key now: the local model answers, with no question asked.
        cloud = Cloud(key="", answer=_answer("unused", "deepseek"))
        local = Local(answer=_answer("It adds two numbers.", "qwen3"))
        actor = self._fix_actor(cloud, local)
        self.assertEqual(actor.accept("explain this file"), "About calc/ops.py. It adds two numbers.")  # type: ignore[attr-defined]
        self.assertEqual(cloud.prompts, [])
        self.assertEqual(actor.runtime.audit.records[-1]["tier"], 0)  # type: ignore[attr-defined]

    def test_a_step_that_says_its_route_is_local_still_binds_the_route_of_the_configured_chain(self):
        # A model's plan cannot lower the tier by naming a route: the binder always writes the route it finds.
        cloud, local = Cloud(), Local()
        actor = self._fix_actor(cloud, local)
        arguments = {"project": "this", "file": "this", "route": "local"}
        self.assertEqual(CAPABILITIES["explain_file"].bind(arguments, actor.runtime), "")  # type: ignore[attr-defined, misc]
        self.assertEqual(arguments["route"], FLASH)
        self.assertEqual(tier_for("explain_file", arguments, CAPABILITIES), 2)

    def test_a_local_route_runs_on_the_local_model_even_when_a_cloud_model_is_ready_by_then(self):
        from voice_os.codehelp import run_explain_file

        cloud = Cloud(answer=_answer("unused", "deepseek"))
        local = Local(answer=_answer("It adds two numbers.", "qwen3"))
        actor = self._fix_actor(cloud, local)
        said = run_explain_file({"project": "this", "file": "this", "route": "local"}, actor.runtime)  # type: ignore[attr-defined]
        self.assertEqual(said, "About calc/ops.py. It adds two numbers.")
        self.assertEqual(cloud.prompts, [])

    def test_explain_failures_and_code_changes_on_a_cloud_route_are_tier_2(self):
        for name, arguments in (("explain_failures", {}), ("propose_fix", {"project": "this"}),
                                ("propose_tests", {"project": "this", "file": "this", "what": "the adder"}),
                                ("explain_architecture", {"project": "this"})):
            with self.subTest(name=name):
                self.assertLessEqual(tier_for(name, {**arguments, "route": "local"}, CAPABILITIES) or 0, 1)
                self.assertEqual(tier_for(name, {**arguments, "route": FLASH}, CAPABILITIES), 2)

    def test_a_proposed_change_asks_first_and_the_cloud_gets_the_file_after_approve(self):
        patch_tests.PatchTests.setUp(self)  # type: ignore[arg-type]
        cloud = Cloud(answer=_answer(_fenced(NEW), "deepseek"))
        local = Local(answer=_answer("unused", "qwen3"))
        actor = _actor(self.desk, files=self.actor.runtime.files,  # type: ignore[attr-defined]
                       local_model=ModelChain([Local(answer=_answer("unused", "qwen3"))],
                                              routes={"change": [cloud, local]}))
        asked = actor.accept("propose a change to add a docstring to total")
        self.assertTrue(asked.startswith(f"Say approve to send project files to {FLASH}, a cloud model, to propose "
                                         "a code change to the file open in VS Code"), asked)
        self.assertEqual(cloud.prompts, [])
        self.assertTrue(actor.accept("approve").startswith("Proposed change to app.py"))
        self.assertEqual(len(cloud.prompts), 1)

    def test_explain_the_architecture_on_a_cloud_route_asks_and_claude_gets_nothing(self):
        cloud = Cloud(answer=_answer("It turns notes into slides.", "deepseek"))
        actor, claude = _explainer(local=ModelChain([cloud, Local()]))
        asked = actor.accept("explain the project architecture")
        self.assertEqual(asked, f"Say approve to send project files to {FLASH}, a cloud model, to explain this "
                                "project's architecture.")
        self.assertEqual((cloud.prompts, claude.prompts), ([], []))
        self.assertEqual(actor.accept("approve"), "About lessons. It turns notes into slides.")
        self.assertNotIn("sk-not-a-real-key", cloud.prompts[0])

    def test_the_fix_job_lease_never_covers_sending_files_to_a_cloud_model(self):
        # "fix the failing tests" leases run, apply and undo only: on a cloud route its fix step asks on its own and
        # the job ends there, with nothing sent.
        from tests.test_autofix import FIX_FMT, FIX_OPS, Answers

        fix_tests.FixTests.setUp(self)  # type: ignore[arg-type]
        cloud = Answers([FIX_OPS, FIX_FMT])
        cloud.cloud, cloud.label = True, FLASH  # type: ignore[attr-defined]
        self.actor.runtime.local_model = ModelChain([cloud, Local()])  # type: ignore[attr-defined]
        self.actor.accept("fix the failing tests")  # type: ignore[attr-defined]
        said = self.actor.accept("approve")  # type: ignore[attr-defined]
        self.assertEqual(said, f"At the start, 2 failing. Round 1: no fix was proposed. Say approve to send project "
                               f"files to {FLASH}, a cloud model, to propose a fix for the failing tests, across the "
                               "files they point to.")
        self.assertEqual(cloud.prompts, [])


if __name__ == "__main__":
    unittest.main()
