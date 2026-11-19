"""GATE-2 fix round 1 (review-gate2-consent.md): the consented model requests, made to meet Ahmad's conditions on E2-E6.

- H-1: every step's reply goes with what it reveals (consent.REPLY_KINDS, every capability named; an unnamed one counts
  as revealing every kind); an autopilot request leaves out, on a cloud route, each kept text a switch keeps here, and
  declares what it still carries, so the gateway's check sees what is really sent.

Fakes only: stand-in models and settings; no network.
"""

from __future__ import annotations

import unittest
from unittest import mock

from tests.test_authgate import _folder
from tests.test_browse import BrowserDesk
from tests.test_controls import _actor
from voice_os import authgate, consent
from voice_os.assistant import Answer
from voice_os.installcap import browser_capabilities
from voice_os.report import AgentSettings


class Cloud:
    label, cloud = "fake-model at Fake Cloud", True

    def __init__(self) -> None:
        self.sent: list[tuple[str, frozenset[str]]] = []

    def ready(self) -> str:
        return ""

    def ask(self, prompt: str, system: str = "", **_options: object) -> Answer:
        held = authgate.current()
        self.sent.append((prompt, held[0].sends if held else frozenset()))
        return Answer(text="ok", model=self.label)


def _settings(**switches: bool):
    return mock.patch("voice_os.report.load_settings", return_value=AgentSettings(**switches))


class ReplyKindsTests(unittest.TestCase):
    def test_every_registered_and_pack_capability_says_what_its_reply_reveals(self):
        self.assertEqual(sorted(set(browser_capabilities()) - set(consent.REPLY_KINDS)), [])
        self.assertEqual(consent.reply_kinds(["a_capability_nobody_named"]), consent.ALL_KINDS)
        self.assertEqual(consent.reply_kinds(["read_page"]), frozenset({consent.PAGE}))

    def test_a_reply_a_switch_keeps_here_is_left_out_and_one_it_allows_is_declared(self):
        cases = ((consent.PAGE, "cloud_page_text", "The patient record lists a diagnosis of type two diabetes."),
                 (consent.SCREEN, "cloud_screen_text", "It reads: account number 1234 5678 on the bank statement."),
                 (consent.OUTPUT, "cloud_command_output", "ERROR: password rejected for user ahmad on host lab."),
                 (consent.CHOICES, "cloud_choice_text", "Found 3 folders: taxes 2025, medical letters, private notes."))
        for kind, switch, reply in cases:
            for allowed in (False, True):
                with self.subTest(kind=kind, allowed=allowed):
                    actor = _actor(BrowserDesk(["GitHub"]),
                                   effects=authgate.EffectLog(_folder(self) / authgate.EFFECTS_FILE))
                    consent.disclose(actor, reply, {kind})
                    model = Cloud()
                    with _settings(**{switch: allowed}):
                        consent.gated(actor, model, "autopilot_round", None).ask(
                            "What Voice OS said so far:\n<data>\n[cut] " + reply[3:] + "\n</data>")
                    (prompt, sends), = model.sent
                    if allowed:
                        self.assertIn(reply[3:], prompt)
                        self.assertIn(kind, sends)
                    else:
                        self.assertIn(consent.PRIVATE, prompt)
                        for word in reply.split()[2:]:
                            if len(word) > 3:
                                self.assertNotIn(word, prompt.replace(consent.PRIVATE, ""), word)
                        self.assertNotIn(kind, sends)

    def test_a_kept_text_that_cannot_be_taken_out_whole_is_declared_and_refused(self):
        actor = _actor(BrowserDesk(["GitHub"]), effects=authgate.EffectLog(_folder(self) / authgate.EFFECTS_FILE))
        consent.disclose(actor, "It reads: account number 1234 5678 on the bank statement.", {consent.SCREEN})
        model = Cloud()
        with _settings(), mock.patch.object(consent, "_taken_out", side_effect=lambda prompt, _text: prompt):
            answer = consent.gated(actor, model, "autopilot_round", None).ask(
                "It reads: account number 1234 5678 on the bank statement.")
        self.assertEqual(model.sent, [])
        self.assertEqual(answer.problem, "config/agent.txt does not let screen text go to cloud models, so I sent "
                                         "nothing.")


class _Resp:
    def __init__(self, text: str) -> None:
        import json

        self.body = json.dumps({"choices": [{"message": {"content": text}, "finish_reason": "stop"}]}).encode()

    def __enter__(self) -> _Resp:
        return self

    def __exit__(self, *_args: object) -> bool:
        return False

    def read(self) -> bytes:
        return self.body


class StopTests(unittest.TestCase):
    """H-2: after Stop no provider, no provider's next model and no retry is asked; the reply is "Stopped." and the
    action reads cancelled."""

    def _chain(self, actor, first, second):
        from pathlib import Path

        from voice_os.llm import PROVIDERS, CloudModel, ModelChain

        by = {provider.name: provider for provider in PROVIDERS}
        env = {"GROQ_API_KEY": "k1", "GEMINI_API_KEY": "k2"}
        return ModelChain([CloudModel(by["groq"], environ=env, key_file=Path("/nonexistent"), opener=first, usage=None),
                           CloudModel(by["gemini"], environ=env, key_file=Path("/nonexistent"), opener=second,
                                      usage=None)])

    def test_stop_while_a_provider_is_asked_ends_the_chain_for_each_sender(self):
        for sender in ("answer_question", "autopilot_round"):
            with self.subTest(sender=sender):
                actor = _actor(BrowserDesk(["GitHub"]), effects=authgate.EffectLog(_folder(self) / authgate.EFFECTS_FILE))
                after: list[str] = []

                def first(_request: object, timeout: float, actor=actor) -> _Resp:
                    actor.halt()
                    raise TimeoutError("timed out")

                def second(_request: object, timeout: float, after=after) -> _Resp:
                    after.append("gemini")
                    return _Resp("An answer.")

                chain = self._chain(actor, first, second)
                with _settings():
                    if sender == "answer_question":
                        actor.runtime.local_model = chain
                        said = actor._answer("what is the population of lyon")
                    else:
                        said = consent.unanswered(consent.gated(actor, chain, sender, None).ask("open github").problem)
                self.assertEqual((after, said), ([], "Stopped."))
                ends = [event["event"] for event in actor.gateway.effects.events if event["capability"] == sender]
                self.assertEqual(ends[-1], "cancelled")

    def test_a_runtime_send_is_bounded_by_its_step_s_token(self):
        from types import SimpleNamespace

        from voice_os import codehelp
        from voice_os.cancel import Cancelled, CancelToken

        token = CancelToken()
        asked: list[str] = []

        def first(_request: object, timeout: float) -> _Resp:
            token.cancel()
            raise TimeoutError("timed out")

        def second(_request: object, timeout: float) -> _Resp:
            asked.append("gemini")
            return _Resp("An answer.")

        model = codehelp._stoppable(self._chain(None, first, second), SimpleNamespace(cancel=token, capabilities={}))
        with self.assertRaises(Cancelled):
            model.ask("summarize this page")
        self.assertEqual(asked, [])



class SettingsNowTests(unittest.TestCase):
    """H-3, L-2, L-4, I-3, I-5: config/agent.txt is the consent, read when each request is decided."""

    def _groq(self, sent: list[str]):
        from pathlib import Path

        from voice_os.llm import PROVIDERS, CloudModel, ModelChain

        by = {provider.name: provider for provider in PROVIDERS}

        def groq(_request: object, timeout: float) -> _Resp:
            sent.append("groq")
            return _Resp("A cloud answer.")

        return ModelChain([CloudModel(by["groq"], environ={"GROQ_API_KEY": "k"}, key_file=Path("/nonexistent"),
                                      opener=groq, usage=None)])

    def test_the_providers_and_route_lines_as_they_read_now_decide_where_a_request_goes(self):
        # The reviewer's P4: the chain built at start reaches Groq; the file now says "providers local" and
        # "route plan local". The free question and the plan request are answered here; nothing leaves.
        from voice_os.llm import ModelChain

        class Local:
            label, cloud = "the local model", False

            def ready(self) -> str:
                return ""

            def ask(self, prompt: str, system: str = "", **_options: object) -> Answer:
                return Answer(text="A local answer.")

        for now in (AgentSettings(providers=("local",), routes=(("plan", ("local",)),)),
                    AgentSettings(providers=("gemini", "openrouter"))):
            with self.subTest(now=now):
                sent: list[str] = []
                groq = self._groq(sent).models[0]
                brain = ModelChain([groq, Local()], routes={"plan": [groq, Local()]})
                actor = _actor(BrowserDesk(["GitHub"]), effects=authgate.EffectLog(_folder(self) / authgate.EFFECTS_FILE))
                actor.runtime.local_model = actor.runtime.agent_model = brain
                with mock.patch("voice_os.report.load_settings", return_value=now):
                    self.assertEqual(consent.decide(brain, "", {"words"}).route, "local")
                    said = actor._answer("what is the population of lyon")
                    plan = consent.gated(actor, brain, "plan_request", (consent.WORDS, consent.TITLE)).for_purpose(
                        "plan").ask("Request: x")
                self.assertEqual((said, plan.text, sent), ("A local answer.", "A local answer.", []))
        # A route line that leaves a provider out narrows that purpose only.
        sent = []
        groq = self._groq(sent).models[0]
        brain = ModelChain([groq, Local()], routes={"plan": [groq, Local()]})
        with mock.patch("voice_os.report.load_settings",
                        return_value=AgentSettings(routes=(("plan", ("gemini",)), ("code", ("groq",))))):
            self.assertEqual(consent.decide(brain, "plan", {"words"}).route, "local")
            self.assertEqual(consent.decide(brain, "change", {"words"}).route, "openai/gpt-oss-120b at Groq")

    def test_with_nothing_left_to_ask_the_reply_is_the_one_for_no_model(self):
        for now in (AgentSettings(providers=("local",)), AgentSettings(providers=("gemini",)),
                    AgentSettings(routes=(("plan", ("local",)),))):
            with self.subTest(now=now):
                actor = _actor(BrowserDesk(["GitHub"]), effects=authgate.EffectLog(_folder(self) / authgate.EFFECTS_FILE))
                sent: list[str] = []
                actor.runtime.local_model = self._groq(sent)
                with mock.patch("voice_os.report.load_settings", return_value=now):
                    gated = consent.gated(actor, actor.runtime.local_model, "plan_request").for_purpose("plan")
                    self.assertEqual(gated.ready(), consent.NOTHING_READY)
                    said = gated.ask("x")
                    if now.routes:
                        free = ""
                    else:
                        free = actor._answer("what is the population of lyon")
                self.assertEqual((sent, said.problem), ([], consent.NOTHING_READY))
                if free:
                    self.assertEqual(free, "No command does that, and answering questions needs a language model: "
                                           "no local model is set up.")
                self.assertEqual([(event["event"], event.get("reason")) for event in actor.gateway.effects.events
                                  if event["capability"] == "plan_request"][-1], ("denied", "released"))

    def test_a_send_whose_provider_left_the_file_after_the_decision_sends_nothing(self):
        from voice_os.llm import ROUTE_CHANGED

        actor = _actor(BrowserDesk(["GitHub"]), effects=authgate.EffectLog(_folder(self) / authgate.EFFECTS_FILE))
        sent: list[str] = []
        chain = self._groq(sent)
        now = {"settings": AgentSettings(providers=("groq",))}
        decide = consent.decide

        def edited_after(*args: object, **kwargs: object) -> object:
            decided = decide(*args, **kwargs)
            now["settings"] = AgentSettings(providers=("local",))  # the file edited between the decision and the send
            return decided

        with mock.patch("voice_os.report.load_settings", side_effect=lambda *_a, **_k: now["settings"]), \
                mock.patch.object(consent, "decide", side_effect=edited_after):
            said = consent.gated(actor, chain, "answer_question").ask("what is the population of lyon")
        self.assertEqual((sent, said.problem), ([], ROUTE_CHANGED))
        self.assertEqual(actor.gateway.effects.events[-1]["reason"], "changed")

    def test_a_file_that_cannot_stand_as_consent_sends_nothing(self):
        import tempfile
        from pathlib import Path

        from voice_os.report import CLOSED, load_settings

        folder = Path(tempfile.mkdtemp())
        path = folder / "agent.txt"
        self.assertEqual(load_settings(folder / "missing.txt"), AgentSettings())  # the documented defaults, for Ahmad
        for text, switch in (("cloud_page_text no.\n", "cloud_page_text"), ("cloud_command_output 0\n",
                                                                           "cloud_command_output"),
                             ("cloud_files = no\n", "cloud_files"), ("cloud_page_text\n", "cloud_page_text")):
            with self.subTest(text=text):
                path.write_text(text)
                self.assertFalse(getattr(load_settings(path), switch))
        path.write_text("providers\n")
        self.assertEqual(load_settings(path).providers, ("local",))
        path.write_text("cloud_page_text yes\nproviders groq\n")
        self.assertEqual((load_settings(path).cloud_page_text, load_settings(path).providers), (True, ("groq",)))
        with mock.patch.object(Path, "read_text", side_effect=PermissionError("denied")):
            self.assertEqual(load_settings(path), CLOSED)
        sent: list[str] = []
        actor = _actor(BrowserDesk(["GitHub"]), effects=authgate.EffectLog(_folder(self) / authgate.EFFECTS_FILE))
        actor.runtime.local_model = self._groq(sent)
        with mock.patch("voice_os.report.load_settings", return_value=CLOSED):
            actor._answer("what is the population of lyon")
        self.assertEqual(sent, [])

    def test_explain_with_claude_and_the_routed_file_capabilities_follow_cloud_files_now(self):
        from types import SimpleNamespace

        from voice_os import assistant, registry

        asked: list[str] = []
        ctx = SimpleNamespace(assistant=SimpleNamespace(ask=lambda *_a, **_k: asked.append("claude")),
                              local_model=self._groq([]))
        for allowed, route in ((False, "local"), (True, "openai/gpt-oss-120b at Groq")):
            with self.subTest(cloud_files=allowed), _settings(cloud_files=allowed):
                arguments: dict[str, str] = {}
                registry._route_binder("explain_file")(arguments, ctx)
                self.assertEqual(arguments["route"], route)
        refused = "config/agent.txt does not let project files go to cloud models, so I sent nothing."  # BC-11
        with _settings(cloud_files=False):
            self.assertEqual(registry.CAPABILITIES["explain_with_claude"].bind({}, ctx), refused)  # before approve
            self.assertEqual(assistant.run_explain_with_claude({}, ctx), refused)  # and when it runs
        with _settings(cloud_files=True):
            self.assertEqual(registry.CAPABILITIES["explain_with_claude"].bind({}, ctx), "")
        self.assertEqual(asked, [])
        actor = _actor(BrowserDesk(["GitHub"]), effects=authgate.EffectLog(_folder(self) / authgate.EFFECTS_FILE))
        with _settings(cloud_files=False):
            self.assertEqual(actor.accept("ask claude to explain the architecture"), refused)
        self.assertIsNone(actor.gateway.waiting())  # nothing was asked

    def test_the_local_route_never_picks_a_model_ollama_serves_from_its_cloud(self):
        from voice_os.models import ModelManager

        tags = {"models": [
            {"name": "gpt-oss:120b-cloud", "size": 384, "details": {"family": "gptoss"}},
            {"name": "deepseek-v3.1:cloud", "size": 384, "details": {"family": "deepseek"}},
            {"name": "kimi-k2", "size": 400, "remote_host": "https://ollama.com:443", "details": {"family": "kimi"}},
            {"name": "qwen3:4b", "size": 2_500_000_000, "details": {"family": "qwen3"}}]}

        def fetch(_url: str, path: str, _body: object, _timeout: float) -> dict[str, object]:
            return tags if path == "/api/tags" else {"models": []}

        for wanted in ("gpt-oss:120b-cloud", "deepseek-v3.1:cloud", "kimi-k2", ""):
            with self.subTest(wanted=wanted):
                manager = ModelManager(lambda wanted=wanted: (wanted, "http://127.0.0.1:11434"), lambda: 64_000, fetch,
                                       metrics=None)
                self.assertEqual(manager.choose().model, "qwen3:4b")
        alone = {"models": tags["models"][:3]}
        manager = ModelManager(lambda: ("", "http://127.0.0.1:11434"), lambda: 64_000,
                               lambda _u, path, _b, _t: alone if path == "/api/tags" else {"models": []}, metrics=None)
        self.assertEqual(manager.choose().model, "")


if __name__ == "__main__":
    unittest.main()
