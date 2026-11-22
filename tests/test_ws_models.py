"""WS07 models (the Master Engineering Directive, 2026-11-21): what a provider's timeout, an unreadable or empty answer
and a fallback do to a spoken question, end to end.

Each test speaks a question to the real actor (tests/test_e2e_scenarios.py's ``ScenarioCase``: sandboxed state, home
and config, no process, no connection, the RFC-01 T6 sentinel), whose model is a real ``voice_os.llm.ModelChain`` of
real ``CloudModel`` members whose HTTP opener is a stand-in: the request never leaves the process. config/agent.txt
lists the providers, so the consent gate lets the words go, as the person set it. Checked: what is heard, how many
requests each provider got (a fallback is bounded: each member at most once, in order), and the effect events of the
question (it never reads as answered when no model answered).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from voice_os.llm import PROVIDERS, CloudModel, ModelChain

from tests.test_e2e_scenarios import ScenarioCase, _by_action, _effects

QUESTION = "what is the population of lyon"
ANSWER = "About 520,000 people."
CLOUD = ("autonomy auto\nproviders groq gemini\ncloud_page_text no\ncloud_screen_text no\ncloud_files no\n"
         "animate no\npage_fetch no\n")
BY = {provider.name: provider for provider in PROVIDERS}


class _Reply:
    """An HTTP response body, as urllib's opener gives it."""

    def __init__(self, body: bytes) -> None:
        self.body = body

    def __enter__(self) -> _Reply:
        return self

    def __exit__(self, *_args: object) -> bool:
        return False

    def read(self) -> bytes:
        return self.body


def _answer(text: str) -> bytes:
    return json.dumps({"choices": [{"message": {"content": text}, "finish_reason": "stop"}]}).encode()


ANSWERED = _answer(ANSWER)


class ProviderCase(ScenarioCase):
    def setUp(self) -> None:
        super().setUp()
        self.box.agent(CLOUD)
        self.asked: list[str] = []

    def opener(self, name: str, body: bytes | BaseException) -> Any:
        """Provider ``name``'s stand-in opener: it records the request and answers ``body`` (or raises it)."""

        def opened(_request: Any, _timeout: float) -> _Reply:
            self.asked.append(name)
            if isinstance(body, BaseException):
                raise body
            return _Reply(body)

        return opened

    def chain(self, first: bytes | BaseException, second: bytes | BaseException = ANSWERED) -> ModelChain:
        env = {"GROQ_API_KEY": "k1", "GEMINI_API_KEY": "k2"}
        return ModelChain([
            CloudModel(BY["groq"], environ=env, key_file=Path("/nonexistent"), opener=self.opener("groq", first),
                       usage=None),
            CloudModel(BY["gemini"], environ=env, key_file=Path("/nonexistent"), opener=self.opener("gemini", second),
                       usage=None),
        ])

    def ask(self, chain: ModelChain) -> str:
        from tests.test_e2e_scenarios import BrowserDesk

        actor = self.actor(BrowserDesk(["GitHub"]), local_model=chain)
        return self.say(actor, QUESTION)

    def question_events(self) -> list[str]:
        actions = _by_action(_effects(self.effects_file), "answer_question", owner="actor")
        self.assertEqual(len(actions), 1, actions)
        return next(iter(actions.values()))


class FallbackTests(ProviderCase):
    """A provider that cannot answer hands the question to the next one, once each, in order."""

    def test_a_provider_that_times_out_hands_the_question_to_the_next_once(self) -> None:
        said = self.ask(self.chain(TimeoutError("timed out")))
        self.assertEqual(said, ANSWER)
        self.assertEqual(self.asked, ["groq", "gemini"])
        self.assertEqual(self.question_events(), ["requested", "authorized", "attempted", "completed"])

    def test_every_provider_failing_is_said_and_each_is_asked_once(self) -> None:
        said = self.ask(self.chain(TimeoutError("timed out"), TimeoutError("timed out")))
        self.assertNotIn(ANSWER, said)
        self.assertIn("did not answer in time", said)
        self.assertEqual(self.asked, ["groq", "gemini"])  # bounded: no member twice, no retry loop
        events = self.question_events()
        self.assertNotIn("verified", events)
        self.assertNotEqual(events[-1], "completed", "a question no model answered read as answered")

    def test_an_empty_answer_hands_the_question_to_the_next(self) -> None:
        said = self.ask(self.chain(_answer("")))
        self.assertEqual(said, ANSWER)
        self.assertEqual(self.asked, ["groq", "gemini"])


class UnreadableAnswerTests(ProviderCase):
    """WS07 "empty or malformed response": an answer whose body is not the chat-completion object the request asked
    for is no answer. It never ends the spoken question with an error of the program, and the next provider is asked
    once, as after a timeout."""

    BODIES = {
        "not json": b"<html>502 Bad Gateway</html>",
        "an empty object": b"{}",
    }

    def test_a_body_that_is_not_an_answer_hands_the_question_to_the_next(self) -> None:
        for what, body in self.BODIES.items():
            with self.subTest(body=what):
                self.asked.clear()
                said = self.ask(self.chain(body))
                self.assertEqual(said, ANSWER)
                self.assertEqual(self.asked, ["groq", "gemini"])
