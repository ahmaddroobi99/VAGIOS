"""Reviewer's tests for GATE-2 step 4 (review-gate2-consent.md), adopted in fix round 1, each with its fix: each states
a requirement of Ahmad's decision on E2-E6 and fails at 2701eee. Fakes only: CloudModel with fake openers, a fake desk
and screen; no network."""

from __future__ import annotations

import json
import unittest
from unittest import mock
from pathlib import Path
import tempfile

from tests.test_browse import BrowserDesk, _browser, sentence, word
from tests.test_controls import _actor
from voice_os.llm import PROVIDERS, CloudModel, ModelChain
from voice_os import authgate
from voice_os.assistant import Answer
from voice_os.report import AgentSettings

BY = {provider.name: provider for provider in PROVIDERS}
PAGE = [word("clinic.example/portal", 300, 40, (1, 1, 1))] + [
    item for number, line in enumerate(["Clinic portal patient record for Jane Roe.",
                                        "The patient record lists a diagnosis of type two diabetes for Jane Roe.",
                                        "Jane Roe takes metformin twice a day according to the patient record."], 2)
    for item in sentence(line, 160 + 40 * number, (number, 1, 1))]


class _Resp:
    def __init__(self, text: str) -> None:
        self.body = json.dumps({"choices": [{"message": {"content": text}, "finish_reason": "stop"}]}).encode()

    def __enter__(self) -> _Resp:
        return self

    def __exit__(self, *_args: object) -> bool:
        return False

    def read(self) -> bytes:
        return self.body


class _Planner:
    label, cloud = "OpenRouter deepseek/deepseek-v4.1-flash", True

    def __init__(self, phrase: str) -> None:
        self.answers = [json.dumps({"parts": [phrase], "steps": [{"id": "s1", "part": 1, "do": phrase}], "say": ""}),
                        json.dumps({"parts": [{"part": 1, "done": True, "why": "ok"}], "say": "Done."})]
        self.sent: list[tuple[str, frozenset[str]]] = []

    def ready(self) -> str:
        return ""

    def ask(self, prompt: str, system: str = "", **_options: object) -> Answer:
        held = authgate.current()
        self.sent.append((prompt, held[0].sends if held else frozenset()))
        return Answer(text=self.answers.pop(0) if self.answers else "{}", model="m")


class ReviewFindings(unittest.TestCase):
    def test_h1_an_autopilot_request_sends_no_content_its_grant_does_not_declare(self):
        for phrase, settings in (("read this page", AgentSettings(cloud_page_text=False)),
                                 ("what is on my screen", AgentSettings())):  # the shipped default: screen text no
            with self.subTest(phrase=phrase):
                model = _Planner(phrase)
                _desk, screen, actor = _browser(["Patient record"], {"Patient record": PAGE}, agent_model=model)
                screen.words_private = screen.words
                with mock.patch("voice_os.report.load_settings", return_value=settings):
                    actor.accept(f"autopilot {phrase}")
                for prompt, sends in model.sent:
                    if "metformin" in prompt:
                        self.assertTrue(sends - {"words", "title"},
                                        f"page or screen text sent under a grant declaring {sorted(sends)}")

    def test_h2_stop_ends_the_chain_no_provider_is_asked_after_it(self):
        actor = _actor(BrowserDesk(["GitHub"]),
                       effects=authgate.EffectLog(Path(tempfile.mkdtemp()) / authgate.EFFECTS_FILE))
        after_stop: list[str] = []

        def groq(request: object, timeout: float) -> _Resp:
            actor.halt()  # Stop while the request is in flight
            raise TimeoutError("timed out")

        def gemini(request: object, timeout: float) -> _Resp:
            after_stop.append("gemini")
            return _Resp("An answer.")

        env = {"GROQ_API_KEY": "k1", "GEMINI_API_KEY": "k2"}
        actor.runtime.local_model = ModelChain([
            CloudModel(BY["groq"], environ=env, key_file=Path("/nonexistent"), opener=groq, usage=None),
            CloudModel(BY["gemini"], environ=env, key_file=Path("/nonexistent"), opener=gemini, usage=None)])
        with mock.patch("voice_os.report.load_settings", return_value=AgentSettings()):
            actor._answer("what is the population of lyon")
        self.assertEqual(after_stop, [], "the question went to another provider after Stop")

    def test_h3_providers_local_written_while_running_keeps_the_next_request_here(self):
        sent: list[str] = []

        def groq(request: object, timeout: float) -> _Resp:
            sent.append("groq")
            return _Resp("A cloud answer.")

        actor = _actor(BrowserDesk(["GitHub"]),
                       effects=authgate.EffectLog(Path(tempfile.mkdtemp()) / authgate.EFFECTS_FILE))
        actor.runtime.local_model = ModelChain([CloudModel(BY["groq"], environ={"GROQ_API_KEY": "k"},
                                                           key_file=Path("/nonexistent"), opener=groq, usage=None)])
        with mock.patch("voice_os.report.load_settings", return_value=AgentSettings(providers=("local",))):
            actor._answer("what is the population of lyon")
        self.assertEqual(sent, [], "config/agent.txt says providers local, yet the question went to Groq")


if __name__ == "__main__":
    unittest.main()
