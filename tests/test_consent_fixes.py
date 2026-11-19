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


if __name__ == "__main__":
    unittest.main()
