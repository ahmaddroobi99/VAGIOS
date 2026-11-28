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
from tests.grants import with_grant

FLASH = "OpenRouter deepseek/deepseek-v4.1-flash"
GROQ = "Groq llama-3.3-70b"


class Local(FakeAssistant):
    label = "qwen3 on this computer"
    cloud = False


class Cloud(FakeAssistant):
    """A cloud provider's stand-in: ``cloud`` True, as voice_os.report.is_cloud reads it."""

    label = FLASH
    cloud = True


class Groq(Cloud):
    label = GROQ


class Failing(Cloud):
    """A provider that is ready but fails when asked (a rate limit, a timeout)."""

    def ask(self, prompt: str, system: str = "", **options: int) -> Answer:
        self.prompts.append(prompt)
        return Answer(problem="429 too many requests")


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

    def test_a_local_route_keeps_each_base_tier_and_a_cloud_route_is_tier_2(self):
        for name, arguments, base in (
                ("explain_failures", {}, 0), ("explain_file", {"project": "this", "file": "this"}, 0),
                ("propose_fix", {"project": "this"}, 1), ("explain_architecture", {"project": "this"}, 1),
                ("propose_tests", {"project": "this", "file": "this", "what": "the adder"}, 1),
                ("propose_change", {"project": "this", "file": "this", "instruction": "add a docstring"}, 1),
                ("describe_screen", {}, 1)):
            with self.subTest(name=name):
                self.assertEqual(tier_for(name, {**arguments, "route": "local"}, CAPABILITIES), base)
                self.assertEqual(tier_for(name, {**arguments, "route": FLASH}, CAPABILITIES), 2)
                self.assertEqual(tier_for(name, {**arguments, "route": f"{FLASH}, {GROQ}"}, CAPABILITIES), 2)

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


class NamedProvidersTests(unittest.TestCase):
    """The question names every cloud model the run may reach; the run keeps to them, or sends nothing."""

    _fix_actor = ProjectFileTests._fix_actor

    def _chain_actor(self, *models: object) -> object:
        fix_tests.FixTests.setUp(self)  # type: ignore[arg-type]
        return _actor(self.desk, files=self.actor.runtime.files,  # type: ignore[attr-defined]
                      local_model=ModelChain(list(models)))  # type: ignore[arg-type]

    def test_a_failing_first_provider_falls_through_only_to_a_named_one(self):
        flash, groq, local = Failing(), Groq(answer=_answer("It adds two numbers.", "groq")), Local()
        actor = self._chain_actor(flash, groq, local)
        asked = actor.accept("explain this file")  # type: ignore[attr-defined]
        self.assertEqual(asked, f"Say approve to send project files to {FLASH}, or if it fails {GROQ}, cloud models, "
                                "to explain the file open in VS Code.")
        self.assertEqual(actor.accept("approve"), "About calc/ops.py. It adds two numbers.")  # type: ignore[attr-defined]
        self.assertEqual((len(flash.prompts), len(groq.prompts), local.prompts), (1, 1, []))

    def test_a_key_removed_between_the_question_and_approve_sends_nothing(self):
        flash, groq, local = Cloud(), Groq(), Local()
        actor = self._chain_actor(flash, groq, local)
        actor.accept("explain this file")  # type: ignore[attr-defined]
        flash.key = ""
        said = actor.accept("approve")  # type: ignore[attr-defined]
        self.assertEqual(said, "The cloud models changed since I asked, so I sent nothing. Say it again.")
        self.assertEqual((flash.prompts, groq.prompts, local.prompts), ([], [], []))

    def test_a_provider_that_became_ready_after_the_question_gets_nothing(self):
        flash, groq, local = Failing(), Groq(key=""), Local()
        actor = self._chain_actor(flash, groq, local)
        self.assertIn(f"to {FLASH}, a cloud model,", actor.accept("explain this file"))  # type: ignore[attr-defined]
        groq.key = "set"
        said = actor.accept("approve")  # type: ignore[attr-defined]
        self.assertEqual(said, "The cloud models changed since I asked, so I sent nothing. Say it again.")
        self.assertEqual((flash.prompts, groq.prompts, local.prompts), ([], [], []))

    def test_the_run_keeps_only_the_named_cloud_models_and_the_local_ones(self):
        from voice_os.llm import routed

        flash, groq, local = Cloud(), Groq(), Local()
        chain = ModelChain([flash, groq, local])
        kept, changed = routed(chain, {"route": f"{FLASH}, {GROQ}"})
        self.assertEqual((kept.models, changed), ([flash, groq, local], ""))
        groq.key = ""
        self.assertEqual(routed(chain, {"route": f"{FLASH}, {GROQ}"}),
                         (None, "The cloud models changed since I asked, so I sent nothing. Say it again."))


class ScheduledRouteTests(unittest.TestCase):
    """A schedule of a routed command says, when it is made, that it will ask; a changed route is refused by name."""

    def _box(self, cloud: Cloud) -> object:
        from tests.test_schedules import Scheduled

        fix_tests.FixTests.setUp(self)  # type: ignore[arg-type]
        return Scheduled(desk=self.desk, files=self.actor.runtime.files,  # type: ignore[attr-defined]
                         local_model=ModelChain([cloud, Local(answer=_answer("Local words.", "qwen3"))]))

    def test_the_preview_says_it_will_ask_and_the_fire_asks_naming_the_provider(self):
        cloud = Cloud(answer=_answer("It adds two numbers.", "deepseek"))
        box = self._box(cloud)
        self.assertEqual(box.say("at nine pm explain this file"),  # type: ignore[attr-defined]
                         "At 9:00 PM today, I would run: explain this file. It will ask you to say approve each time, "
                         "before it runs. Schedules run only while Voice OS runs. Say approve to schedule it, or "
                         "reject.")
        box.say("approve")  # type: ignore[attr-defined]
        box.wall.move(hours=6, minutes=28)  # type: ignore[attr-defined]
        heard = " ".join(box.tick())  # type: ignore[attr-defined]
        self.assertIn(f"Say approve to send project files to {FLASH}, a cloud model, to explain the file open in VS "
                      "Code.", heard)
        self.assertEqual(cloud.prompts, [])

    def test_a_fire_on_a_changed_route_is_refused_with_where_it_would_go(self):
        cloud = Cloud(answer=_answer("unused", "deepseek"))
        box = self._box(cloud)
        box.say("at nine pm explain this file", "approve")  # type: ignore[attr-defined]
        cloud.key = ""
        box.wall.move(hours=6, minutes=28)  # type: ignore[attr-defined]
        heard = " ".join(box.tick())  # type: ignore[attr-defined]
        self.assertIn("Where it would send its files changed since you scheduled it (now: the local model), so I did "
                      "not run it. Schedule it again.", heard)
        self.assertEqual(cloud.prompts, [])


class HonestWordsTests(unittest.TestCase):
    def test_a_rewrite_with_screen_text_on_asks_first_naming_the_providers(self):
        cloud = Cloud(answer=_answer("Hello NASA. I work here.", "deepseek"))
        desk, wid, actor = editor_setup(local_model=ModelChain([cloud, Groq(), Local()]))
        with _settings(cloud_screen_text=True):
            asked = actor.accept("make it shorter")
            self.assertEqual(asked, f"Say approve to send the draft to {FLASH}, or if it fails {GROQ}, cloud models, "
                                    "to make it shorter, or reject.")
            self.assertEqual(cloud.prompts, [])
            preview = actor.accept("approve")
        self.assertEqual(preview, "Revision preview: Hello NASA. I work here. Say approve within 15 seconds, or reject.")
        self.assertIn("hello  NASA . i work here", cloud.prompts[0])
        self.assertEqual(desk.body[wid], "hello  NASA . i work here")

    def test_a_waiting_rewrite_question_has_its_full_model_list_in_the_plan(self):
        from tests.test_deepseek_routes import FLASH as DS_FLASH, Requests, _provider, _reply
        from voice_os.llm import CloudModel

        transport = Requests(_reply("Hello NASA. I work here."))
        openrouter = CloudModel(_provider("openrouter"), environ={"OPENROUTER_API_KEY": "k"}, opener=transport)
        _desk_, _wid, actor = editor_setup(local_model=ModelChain([openrouter, Local()]))
        with _settings(cloud_screen_text=True):
            asked = actor.accept("make it shorter")
            self.assertEqual(asked, "Say approve to send the draft to DeepSeek, then OpenAI models through OpenRouter, "
                                    "cloud models each named in the plan, to make it shorter, or reject.")
            plan = actor.accept("show the plan")
            self.assertIn(f"It may send them to, in order: {DS_FLASH} at OpenRouter, openai/gpt-4o at OpenRouter.",
                          plan)
            self.assertEqual(transport.seen, [])
            self.assertTrue(actor.accept("approve").startswith("Revision preview: Hello NASA. I work here."))
        self.assertEqual(transport.models, [DS_FLASH])

    def test_a_free_question_that_a_cloud_model_fails_does_not_blame_a_local_model(self):
        actor = _actor(local_model=ModelChain([Failing()]))
        said = actor.accept("how does a kalman filter work")
        self.assertEqual(said, "The model could not answer: 429 too many requests")

    def test_a_local_route_says_local_and_a_cloud_route_that_lost_its_key_sends_nothing(self):
        from voice_os.codehelp import run_explain_file

        fix_tests.FixTests.setUp(self)  # type: ignore[arg-type]
        self.actor.runtime.local_model = ModelChain([Cloud(key="")])  # type: ignore[attr-defined]
        said = run_explain_file({"project": "this", "file": "this", "route": "local"}, self.actor.runtime)  # type: ignore[attr-defined]
        self.assertEqual(said, "Explaining a file needs the local model: no local model is set up.")
        groq = Groq(answer=Answer(problem="unused"))
        groq.key = ""
        self.actor.runtime.local_model = ModelChain([groq])  # type: ignore[attr-defined]
        said = run_explain_file({"project": "this", "file": "this", "route": GROQ}, self.actor.runtime)  # type: ignore[attr-defined]
        self.assertEqual(said, "The cloud models changed since I asked, so I sent nothing. Say it again.")


class ShippedChainTests(unittest.TestCase):
    """The shipped config/agent.txt and config/cloud-models.txt, every key set, a fake transport: a provider's own
    fallback models are named and bound like any other, and a router that picks the model never gets routed text."""

    def _actor(self, transport: object) -> object:
        import tempfile
        from pathlib import Path

        from tests.test_autonomy import Scripted
        from tests.test_deepseek_routes import _shipped_chain

        fix_tests.FixTests.setUp(self)  # type: ignore[arg-type]
        log = Path(tempfile.mkdtemp()) / "usage.jsonl"
        self.chain = _shipped_chain(transport, log, Scripted("local words"))  # type: ignore[arg-type]
        return _actor(self.desk, files=self.actor.runtime.files, local_model=self.chain)  # type: ignore[attr-defined]

    def test_flash_rate_limited_falls_back_to_gpt_4o_only_because_gpt_4o_is_named(self):
        from tests.test_deepseek_routes import FLASH as DS_FLASH, Requests, _reply

        transport = Requests(429, _reply("It adds two numbers.", model="openai/gpt-4o"))
        actor = self._actor(transport)
        asked = actor.accept("explain this file")  # type: ignore[attr-defined]
        self.assertEqual(asked, "Say approve to send project files to DeepSeek, then OpenAI, then Qwen, then Google "
                                "models through OpenRouter, Groq and Google Gemini, cloud models each named in the "
                                "plan, to explain the file open in VS Code.")
        route = actor.runtime.pending.steps[0].arguments["route"]  # type: ignore[attr-defined]
        self.assertTrue(route.startswith(f"{DS_FLASH} at OpenRouter, openai/gpt-4o at OpenRouter, openai/gpt-oss-120b "
                                         "at Groq, qwen/qwen3.8-27b at Groq"), route)
        # Developers Digest's own default model is the service's choice: it never gets routed text.
        self.assertNotIn("Developers Digest", route)
        self.assertIn("openai/gpt-4o at OpenRouter", actor.accept("show the plan"))  # type: ignore[attr-defined]
        self.assertEqual(transport.seen, [])
        self.assertEqual(actor.accept("approve"), "About calc/ops.py. It adds two numbers.")  # type: ignore[attr-defined]
        self.assertEqual(transport.models, [DS_FLASH, "openai/gpt-4o"])
        record = actor.runtime.audit.records[-1]  # type: ignore[attr-defined]
        self.assertEqual(record["arguments"]["route"], route)

    def test_a_model_out_of_credit_after_the_question_changes_the_route_and_nothing_is_sent(self):
        from tests.test_deepseek_routes import FLASH as DS_FLASH, Requests

        transport = Requests()
        actor = self._actor(transport)
        actor.accept("explain this file")  # type: ignore[attr-defined]
        openrouter = next(model for model in self.chain.models if getattr(model, "label", "") == f"OpenRouter {DS_FLASH}")
        openrouter.no_credit_models[DS_FLASH] = openrouter.clock() + 600.0
        self.assertEqual(actor.accept("approve"),  # type: ignore[attr-defined]
                         "The cloud models changed since I asked, so I sent nothing. Say it again.")
        self.assertEqual(transport.seen, [])

    @with_grant("cloud_send")
    def test_a_router_that_picks_any_model_never_gets_routed_text(self):
        from dataclasses import replace

        from tests.test_autonomy import Scripted
        from tests.test_deepseek_routes import Requests, _provider
        from voice_os.llm import CloudModel, route_label, routed

        transport = Requests(429, 429)
        free = CloudModel(replace(_provider("openrouter-free"), model="x/a:free", fallbacks=("openrouter/free",)),
                          environ={"OPENROUTER_API_KEY": "k"}, opener=transport)
        local = Scripted("local words")
        chain = ModelChain([free, local])
        route = route_label(chain)
        self.assertEqual(route, "x/a:free at OpenRouter free models")
        model, changed = routed(chain, {"route": route})
        self.assertEqual((model.ask("explain").text, changed), ("local words", ""))
        self.assertEqual(transport.models, ["x/a:free"])
        # A chain whose only cloud model is a service's own pick is a local route.
        digest = CloudModel(_provider("devdigest"), environ={"DEVDIGEST_API_KEY": "k"}, opener=transport)
        self.assertEqual(route_label(ModelChain([digest, local])), "local")


if __name__ == "__main__":
    unittest.main()
