"""DeepSeek through OpenRouter (Ahmad, 2026-11-10): which model each kind of request asks first, the labels that name
the model, and reasoning models whose message content comes back empty.

Every cloud model here has a fake opener: nothing reaches a network or a paid model.
"""

from __future__ import annotations

import json
import tempfile
import unittest
import urllib.error
from pathlib import Path
from typing import Any

from tests.test_autonomy import Scripted, _Response
from tests.test_controls import _actor
import tests.test_patches as patch_tests
from tests.test_patches import NEW, ORIGINAL, _fenced
from voice_os.cancel import Cancelled, CancelToken
from voice_os.llm import PROVIDERS, CloudModel, ModelChain, default_chain
from voice_os.report import PURPOSES, AgentSettings, load_settings
from tests.grants import with_grant

ROOT = Path(__file__).resolve().parents[1]
FLASH = "deepseek/deepseek-v4.1-flash"
PRO = "deepseek/deepseek-v4-pro"


class Requests:
    """A fake transport: answers each request with the next reply and keeps (model, body, timeout) of each."""

    def __init__(self, *replies: dict[str, Any] | int) -> None:
        self.replies = list(replies)
        self.seen: list[tuple[str, dict[str, Any], float]] = []

    def __call__(self, request: Any, timeout: float) -> _Response:
        body = json.loads(request.data)
        self.seen.append((str(body["model"]), body, timeout))
        reply = self.replies.pop(0) if self.replies else _reply("OK")
        if isinstance(reply, int):
            raise urllib.error.HTTPError(request.full_url, reply, "x", {}, None)  # type: ignore[arg-type]
        return _Response(json.dumps(reply).encode())

    @property
    def models(self) -> list[str]:
        return [model for model, _body, _timeout in self.seen]


def _reply(content: str | None, reasoning: str = "", finish: str = "stop", model: str = FLASH) -> dict[str, Any]:
    message: dict[str, Any] = {"role": "assistant", "content": content}
    if reasoning:
        message["reasoning"] = reasoning
    return {"model": model, "choices": [{"message": message, "finish_reason": finish}],
            "usage": {"prompt_tokens": 9, "completion_tokens": 20}}


def _provider(name: str) -> Any:
    return next(provider for provider in PROVIDERS if provider.name == name)


def _shipped_chain(transport: Requests, log: Path, local: Scripted) -> ModelChain:
    """The chain the app builds from the shipped config/agent.txt and config/cloud-models.txt, every key set."""
    settings = load_settings(ROOT / "config" / "agent.txt")
    environ = {provider.key_env: "k" for provider in PROVIDERS}
    chain = default_chain(environ=environ, key_file=Path("/nonexistent"), local=local, order=settings.providers,
                          usage=log, routes=dict(settings.routes))
    for model in chain.models:
        if isinstance(model, CloudModel):
            model.opener = transport
    return chain


class ShippedRouteTests(unittest.TestCase):
    @with_grant("cloud_send")
    def test_flash_answers_plans_checks_summaries_and_code_and_pro_answers_code_changes(self):
        with tempfile.TemporaryDirectory() as folder:
            transport, local = Requests(), Scripted("local")
            chain = _shipped_chain(transport, Path(folder) / "u.jsonl", local)
            for purpose in ("plan", "check", "summary", "code", "change"):
                chain.for_purpose(purpose).ask(f"a {purpose} request")
            entries = [json.loads(line) for line in (Path(folder) / "u.jsonl").read_text().splitlines()]
        self.assertEqual(transport.models, [FLASH, FLASH, FLASH, FLASH, PRO])
        self.assertEqual([(entry["model"], entry["purpose"]) for entry in entries],
                         [(FLASH, "plan"), (FLASH, "check"), (FLASH, "summary"), (FLASH, "code"), (PRO, "change")])
        self.assertEqual(local.prompts, [])

    def test_the_old_fallbacks_follow_flash_and_the_local_model_stays_last(self):
        chain = _shipped_chain(Requests(), Path("/nonexistent/u.jsonl"), Scripted())
        openrouter = next(m for m in chain.models if isinstance(m, CloudModel) and m.provider.name == "openrouter")
        self.assertEqual((openrouter.provider.model, openrouter.provider.fallbacks[0]), (FLASH, "openai/gpt-4o"))
        for purpose in PURPOSES:
            with self.subTest(purpose=purpose):
                models = chain.routes[purpose]
                self.assertIsInstance(models[-1], Scripted)
                names = [m.provider.name for m in models if isinstance(m, CloudModel)]
                if purpose == "change":
                    self.assertEqual(names[:2], ["openrouter-pro", "openrouter"])
                else:
                    self.assertEqual(names[0], "openrouter")
                # Each route keeps the providers it had before DeepSeek, after OpenRouter.
                self.assertIn("groq", names)
                self.assertIn("gemini", names)

    @with_grant("cloud_send")
    def test_flash_out_of_credit_hands_over_to_gpt_4o_and_then_to_groq(self):
        with tempfile.TemporaryDirectory() as folder:
            transport = Requests(402, 402, _reply("groq plan", model="openai/gpt-oss-120b"))
            chain = _shipped_chain(transport, Path(folder) / "u.jsonl", Scripted())
            answer = chain.for_purpose("plan").ask("plan this")
        self.assertEqual(transport.models, [FLASH, "openai/gpt-4o", "openai/gpt-oss-120b"])
        self.assertEqual(answer.text, "groq plan")

    def test_status_names_the_model_of_each_route(self):
        chain = _shipped_chain(Requests(), Path("/nonexistent/u.jsonl"), Scripted())
        status = chain.status()
        self.assertIn(f"Routes: plan OpenRouter {FLASH}; check OpenRouter {FLASH}; summary OpenRouter {FLASH}; "
                      f"code OpenRouter {FLASH}; change OpenRouter {PRO}.", status)
        self.assertIn(f"OpenRouter {FLASH} (then openai/gpt-4o", status)
        self.assertEqual(chain.label, f"OpenRouter {FLASH}")


class ChangeRouteTests(unittest.TestCase):
    """A code change asks the change route; an explanation and a chain with no change route ask the code route."""

    setUp = patch_tests.PatchTests.setUp

    def test_a_proposed_change_goes_to_the_change_route(self):
        changer, coder = Scripted(_fenced(NEW)), Scripted("unused")
        chain = ModelChain([Scripted()], routes={"change": [changer], "code": [coder]})
        actor = _actor(self.desk, files=self.actor.runtime.files, local_model=chain)
        said = actor.accept("propose a change to add a docstring to total")
        self.assertTrue(said.startswith("Proposed change to app.py"), said)
        self.assertEqual((len(changer.prompts), coder.prompts), (1, []))
        self.assertEqual((self.root / "app.py").read_text(encoding="utf-8"), ORIGINAL)

    def test_without_a_change_route_a_change_asks_the_code_route(self):
        coder, other = Scripted(_fenced(NEW)), Scripted("unused")
        chain = ModelChain([other], routes={"code": [coder]})
        self.assertEqual(chain.for_purpose("change").models, [coder])
        self.assertEqual(chain.for_purpose("change").purpose, "change")
        actor = _actor(self.desk, files=self.actor.runtime.files, local_model=chain)
        self.assertTrue(actor.accept("propose a change to add a docstring to total").startswith("Proposed change"))
        self.assertEqual((len(coder.prompts), other.prompts), (1, []))


class ReasoningModelTests(unittest.TestCase):
    @with_grant("cloud_send")
    def test_pro_reasons_with_room_for_an_answer_and_more_time(self):
        transport = Requests()
        CloudModel(_provider("openrouter-pro"), environ={"OPENROUTER_API_KEY": "k"}, opener=transport).ask("x")
        _model, body, timeout = transport.seen[0]
        self.assertEqual((body["model"], body["reasoning"]["effort"]), (PRO, "medium"))
        self.assertGreaterEqual(body["max_tokens"], 8000)
        self.assertGreaterEqual(timeout, 120.0)
        flash = Requests()
        CloudModel(_provider("openrouter"), environ={"OPENROUTER_API_KEY": "k"}, opener=flash).ask("x")
        self.assertNotIn("reasoning", flash.seen[0][1])
        self.assertEqual(flash.seen[0][1]["max_tokens"], 2000)

    @with_grant("cloud_send")
    def test_content_none_with_reasoning_is_asked_again_with_more_room_and_the_reasoning_is_never_the_answer(self):
        with tempfile.TemporaryDirectory() as folder:
            log = Path(folder) / "u.jsonl"
            transport = Requests(_reply(None, reasoning="Let me think about the plan step by step", finish="length"),
                                 _reply('{"steps": []}'))
            model = CloudModel(_provider("openrouter"), environ={"OPENROUTER_API_KEY": "k"}, opener=transport, usage=log)
            answer = model.ask("plan this", purpose="plan")
            entries = [json.loads(line) for line in log.read_text().splitlines()]
        self.assertEqual(answer.text, '{"steps": []}')
        self.assertEqual(answer.problem, "")
        self.assertEqual([body["max_tokens"] for _m, body, _t in transport.seen], [2000, 8000])
        self.assertEqual([(entry["ok"], entry["problem"]) for entry in entries], [(False, "reasoning only"), (True, "")])

    @with_grant("cloud_send")
    def test_a_model_that_only_reasons_falls_through_to_the_next_model(self):
        thinking = "The user wants the secret plan; I reason at length"
        transport = Requests(*[_reply(None, reasoning=thinking, finish="length", model=PRO)] * 2)
        pro = CloudModel(_provider("openrouter-pro"), environ={"OPENROUTER_API_KEY": "k"}, opener=transport)
        local = Scripted("local answer")
        chain = ModelChain([pro, local])
        answer = chain.ask("change this file")
        self.assertEqual(answer.text, "local answer")
        self.assertEqual(len(transport.seen), 2)
        self.assertEqual(local.prompts, ["change this file"])
        single = CloudModel(_provider("openrouter-pro"), environ={"OPENROUTER_API_KEY": "k"},
                            opener=Requests(*[_reply(None, reasoning=thinking, finish="length", model=PRO)] * 2))
        problem = single.ask("x").problem
        self.assertEqual(problem, "OpenRouter spent its whole answer on reasoning and gave none.")
        self.assertNotIn("secret plan", problem)

    @with_grant("cloud_send")
    def test_an_empty_answer_without_reasoning_is_not_asked_again(self):
        transport = Requests(_reply(None, finish="stop"))
        model = CloudModel(_provider("openrouter"), environ={"OPENROUTER_API_KEY": "k"}, opener=transport)
        self.assertEqual(model.ask("x").problem, "OpenRouter returned no answer.")
        self.assertEqual(len(transport.seen), 1)

    @with_grant("cloud_send")
    def test_every_model_of_a_provider_without_credit_skips_it_for_a_while(self):
        now = [100.0]
        model = CloudModel(_provider("openrouter"), environ={"OPENROUTER_API_KEY": "k"}, opener=Requests(402, 402),
                           clock=lambda: now[0])
        self.assertEqual(model.ask("x").problem, "The OpenRouter key has no credit left.")
        self.assertIn("has no credit", model.ready())
        now[0] += 601
        self.assertEqual(model.ready(), "")


class Slow(Requests):
    """A transport on a fake clock: each request takes its whole socket timeout, then answers the next reply."""

    def __init__(self, now: list[float], *replies: dict[str, Any] | int, cancel: CancelToken | None = None) -> None:
        super().__init__(*replies)
        self.now = now
        self.cancel = cancel

    def __call__(self, request: Any, timeout: float) -> _Response:
        self.now[0] += timeout
        if self.cancel is not None:
            self.cancel.cancel()
        return super().__call__(request, timeout)


def _thinking() -> dict[str, Any]:
    return _reply(None, reasoning="still thinking", finish="length", model=PRO)


class DeadlineTests(unittest.TestCase):
    """One ask through the chain has a total deadline (the step's time limit) and stops at Stop (2026-11-10 rework)."""

    def _chain(self, now: list[float], pro: Requests, flash: Requests, local: Scripted) -> ModelChain:
        clock = lambda: now[0]  # noqa: E731
        environ = {"OPENROUTER_API_KEY": "k"}
        models = [CloudModel(_provider("openrouter-pro"), environ=environ, opener=pro, clock=clock),
                  CloudModel(_provider("openrouter"), environ=environ, opener=flash, clock=clock), local]
        return ModelChain(models, clock=clock)

    @with_grant("cloud_send")
    def test_a_slow_pro_and_its_retry_never_run_past_the_deadline(self):
        for seconds, pro_waits, flash_waits in ((160.0, [120.0], [40.0]), (300.0, [120.0, 120.0], [40.0]),
                                                (100.0, [100.0], [])):
            with self.subTest(seconds=seconds):
                now = [0.0]
                pro, flash = Slow(now, _thinking(), _thinking()), Slow(now, _reply("flash answer"))
                local = Scripted("local answer")
                answer = self._chain(now, pro, flash, local).within(seconds).ask("change this file")
                self.assertEqual([timeout for _m, _b, timeout in pro.seen], pro_waits)
                self.assertEqual([timeout for _m, _b, timeout in flash.seen], flash_waits)
                self.assertLessEqual(now[0], seconds)
                if flash_waits:
                    self.assertEqual(answer.text, "flash answer")
                else:
                    # No time was left: neither flash nor the local model was asked.
                    self.assertEqual(local.prompts, [])
                    self.assertIn("no time was left", answer.problem)

    @with_grant("cloud_send")
    def test_stop_between_models_ends_the_chain(self):
        now, token = [0.0], CancelToken()
        pro = Slow(now, 429, cancel=token)
        flash, local = Slow(now), Scripted("local answer")
        with self.assertRaises(Cancelled):
            self._chain(now, pro, flash, local).within(160.0, token).ask("change this file")
        self.assertEqual((len(pro.seen), flash.seen, local.prompts), (1, [], []))

    @with_grant("cloud_send")
    def test_stop_before_the_reasoning_retry_sends_no_retry(self):
        now, token = [0.0], CancelToken()
        pro = Slow(now, _thinking(), _thinking(), cancel=token)
        with self.assertRaises(Cancelled):
            self._chain(now, pro, Slow(now), Scripted()).within(0.0, token).ask("change this file")
        self.assertEqual(len(pro.seen), 1)

    def test_propose_change_bounds_the_chain_by_its_step_time_limit(self):
        patch_tests.PatchTests.setUp(self)  # type: ignore[arg-type]
        now = [0.0]
        pro, flash = Slow(now, _thinking(), _thinking()), Slow(now, _reply(_fenced(NEW)))
        chain = self._chain(now, pro, flash, Scripted("unused"))
        actor = _actor(self.desk, files=self.actor.runtime.files, local_model=chain)
        # A cloud route is approved first; the question names the makers of every cloud model it may reach and the
        # plan names each model (test_cloud_route): flash answers below, after pro times out, so it is there too, and
        # so is flash's own fallback, gpt-4o. The step's time limit starts when it runs.
        asked = actor.accept("propose a change to add a docstring to total")
        self.assertTrue(asked.startswith("Say approve to send project files to DeepSeek, then OpenAI models through "
                                         "OpenRouter, cloud models each named in the plan, to propose a code change"),
                        asked)
        self.assertIn(f"It may send them to, in order: {PRO} at OpenRouter, {FLASH} at OpenRouter, openai/gpt-4o at "
                      "OpenRouter.", actor.runtime.plan_text)
        self.assertEqual(pro.seen, [])
        said = actor.accept("approve")
        self.assertTrue(said.startswith("Proposed change to app.py"), said)
        # propose_change has 170 s; 15 s are kept for the rest of the step. After pro's 120 s, the retry would leave no
        # room for another model, so flash answers with the 35 s left.
        self.assertEqual([timeout for _m, _b, timeout in pro.seen], [120.0])
        self.assertEqual([timeout for _m, _b, timeout in flash.seen], [35.0])
        self.assertLessEqual(now[0], 155.0)

    @with_grant("cloud_send")
    def test_the_step_token_reaches_the_chain_so_stop_ends_it(self):
        from types import SimpleNamespace

        from voice_os.llm import within_step
        from voice_os.registry import CAPABILITIES

        now, token = [0.0], CancelToken()
        pro, flash, local = Slow(now, 429, cancel=token), Slow(now), Scripted("local answer")
        ctx = SimpleNamespace(capabilities=CAPABILITIES, cancel=token)
        bounded = within_step(self._chain(now, pro, flash, local), ctx, "propose_fix")
        self.assertEqual((bounded.budget.deadline, bounded.budget.cancel), (CAPABILITIES["propose_fix"].timeout_s - 15.0,
                                                                            token))
        with self.assertRaises(Cancelled):
            bounded.ask("fix the tests")
        self.assertEqual((len(pro.seen), flash.seen, local.prompts), (1, [], []))
        self.assertIs(within_step(local, ctx, "propose_fix"), local)


class CreditTests(unittest.TestCase):
    @with_grant("cloud_send")
    def test_a_model_without_credit_is_skipped_while_the_providers_next_model_answers(self):
        now = [0.0]
        transport = Requests(402, _reply("gpt answer", model="openai/gpt-4o"), _reply("gpt again", model="openai/gpt-4o"),
                             _reply("flash back"))
        model = CloudModel(_provider("openrouter"), environ={"OPENROUTER_API_KEY": "k"}, opener=transport,
                           clock=lambda: now[0])
        self.assertEqual(model.ask("one").text, "gpt answer")
        self.assertEqual(model.ask("two").text, "gpt again")
        self.assertEqual(model.ready(), "")
        now[0] += 601
        self.assertEqual(model.ask("three").text, "flash back")
        self.assertEqual(transport.models, [FLASH, "openai/gpt-4o", "openai/gpt-4o", FLASH])

    @with_grant("cloud_send")
    def test_pro_is_the_last_cloud_provider_for_requests_without_a_route(self):
        shipped = load_settings(ROOT / "config" / "agent.txt").providers
        for providers in (shipped, AgentSettings().providers):
            with self.subTest(providers=providers):
                self.assertEqual(providers[-1], "openrouter-pro")
        with tempfile.TemporaryDirectory() as folder:
            transport = Requests(402, 402, _reply("groq answer", model="openai/gpt-oss-120b"))
            chain = _shipped_chain(transport, Path(folder) / "u.jsonl", Scripted())
            self.assertEqual(chain.ask("what is a kalman filter").text, "groq answer")
        self.assertEqual(transport.models, [FLASH, "openai/gpt-4o", "openai/gpt-oss-120b"])


if __name__ == "__main__":
    unittest.main()
