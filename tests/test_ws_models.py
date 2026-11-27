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
import unittest
from pathlib import Path
from typing import Any

from voice_os.assistant import LocalModel
from voice_os.llm import PROVIDERS, CloudModel, ModelChain

from tests.grants import with_grant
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


# Bodies a provider can answer that are JSON but not the chat-completion object the request asked for.
MALFORMED = {
    "a list": b"[]",
    "null": b"null",
    "a number": b"7",
    "a message that is a string": b'{"choices": [{"message": "hello"}]}',
    "choices that are an object": b'{"choices": {"0": {"message": {"content": "hello"}}}}',
    "choices that are a number": b'{"choices": 5}',
    "choices that are a string": b'{"choices": "none"}',
}


def _unreadable(provider: str) -> str:
    return f"{BY[provider].label} sent an answer I could not read."


class MalformedAnswerTests(ProviderCase):
    """WS07-D1 (docs/verification/2026-11-21/WS_GAP_MAP.md): a body that is JSON but not a chat-completion object (a
    list, null, a message that is a string, choices that are not a list) raised AttributeError (or KeyError,
    TypeError) out of Actor.accept, and the next provider was never asked. It is no answer: the chain falls through to
    the next provider once, as after a timeout, and the person hears an answer or why there is none."""

    def test_a_json_body_that_is_not_an_answer_hands_the_question_to_the_next(self) -> None:
        for what, body in MALFORMED.items():
            with self.subTest(body=what):
                self.asked.clear()
                said = self.ask(self.chain(body))
                self.assertEqual(said, ANSWER)
                self.assertEqual(self.asked, ["groq", "gemini"])

    def test_the_question_ends_as_after_a_timeout(self) -> None:
        said = self.ask(self.chain(b"[]"))
        self.assertEqual(said, ANSWER)
        self.assertEqual(self.asked, ["groq", "gemini"])
        self.assertEqual(self.question_events(), ["requested", "authorized", "attempted", "completed"])

    def test_every_provider_failing_so_is_said_and_each_is_asked_once(self) -> None:
        said = self.ask(self.chain(b"null", b'{"choices": [{"message": "hello"}]}'))
        self.assertNotIn(ANSWER, said)
        self.assertIn(_unreadable("groq"), said)
        self.assertIn(f"{BY['gemini'].label} returned no answer.", said)
        self.assertEqual(self.asked, ["groq", "gemini"])  # bounded: no member twice, no retry loop
        events = self.question_events()
        self.assertNotIn("verified", events)
        self.assertNotEqual(events[-1], "completed", "a question no model answered read as answered")

    def test_usage_of_another_shape_does_not_lose_the_answer(self) -> None:
        cases = {"usage that is a string": "none", "token counts that are words": {"prompt_tokens": "many",
                                                                                 "completion_tokens": [1]}}
        for what, usage in cases.items():
            with self.subTest(usage=what):
                self.asked.clear()
                body = json.dumps({"choices": [{"message": {"content": ANSWER}, "finish_reason": "stop"}],
                                   "usage": usage}).encode()
                said = self.ask(self.chain(body, TimeoutError("never asked")))
                self.assertEqual(said, ANSWER)
                self.assertEqual(self.asked, ["groq"])


class UnreadableWordsTests(ProviderCase):
    """WS07 O-7: a provider that answered with a body that is not JSON was said as "I could not reach <provider>.
    Check the network.", though it answered; it is said as an answer that could not be read."""

    def test_a_body_that_is_not_json_is_said_as_unreadable_not_as_the_network(self) -> None:
        said = self.ask(self.chain(b"<html>502 Bad Gateway</html>", TimeoutError("timed out")))
        self.assertIn(_unreadable("groq"), said)
        self.assertIn(f"{BY['gemini'].label} did not answer in time.", said)
        self.assertNotIn("Check the network", said)
        self.assertEqual(self.asked, ["groq", "gemini"])


class UnreadableAnswerSentTests(unittest.TestCase):
    """An answer that could not be read still came from the provider: the request left (``sent`` True, so consent's
    record says it may have reached the provider), for an OpenAI-style provider and a prompt-only one alike."""

    @with_grant("cloud_send")
    def test_an_unreadable_answer_is_a_problem_and_was_sent(self) -> None:
        bodies = {"not json": b"<html>502 Bad Gateway</html>", "not utf-8": b"\xff\xfe\x00", **MALFORMED}
        prompt_only = next(provider for provider in PROVIDERS if provider.style == "prompt")
        for provider in (BY["groq"], prompt_only):
            for what, body in bodies.items():
                with self.subTest(provider=provider.name, body=what):
                    model = CloudModel(provider, environ={provider.key_env: "k"}, key_file=Path("/nonexistent"),
                                       opener=lambda _request, _timeout, body=body: _Reply(body), usage=None)
                    answer = model.ask("x")
                    self.assertEqual(answer.text, "")
                    self.assertTrue(answer.problem)
                    self.assertNotIn("Check the network", answer.problem)
                    self.assertTrue(answer.sent)
                    if what in {"not json", "not utf-8", "a list", "null", "a number"}:
                        self.assertEqual(answer.problem, f"{provider.label} sent an answer I could not read.")


def _local(body: bytes) -> LocalModel:
    """The local model over a stand-in Ollama (no server): it lists one small model and answers chat with ``body``,
    parsed as voice_os.models.http_fetch parses it."""

    def fetch(_url: str, path: str, _body: dict[str, Any] | None, _timeout: float) -> Any:
        if path == "/api/tags":
            return {"models": [{"name": "qwen3:0.6b", "size": 522_000_000, "capabilities": ["completion"]}]}
        if path == "/api/ps":
            return {"models": []}
        if path == "/api/show":
            return {"details": {"family": "qwen3"}, "model_info": {
                "general.architecture": "qwen3", "qwen3.block_count": 28, "qwen3.attention.head_count_kv": 8,
                "qwen3.attention.key_length": 128}}
        return json.loads(body)

    return LocalModel(settings=lambda: ("qwen3:0.6b", "http://127.0.0.1:11434"), available_mib=lambda: 4000,
                      fetch=fetch, metrics=None)


class LocalMalformedAnswerTests(ProviderCase):
    """WS07-D1 on this computer: voice_os.assistant.LocalModel read ``reply.get("message")`` the same way, so a local
    server's reply that is not a chat object raised out of Actor.accept too. It is said, not raised."""

    def test_a_local_reply_that_is_not_an_answer_is_a_problem_not_an_error(self) -> None:
        for what, body in MALFORMED.items():
            with self.subTest(body=what):
                answer = _local(body).ask("x")
                self.assertEqual(answer.text, "")
                self.assertTrue(answer.sent)
                self.assertIn(answer.problem, {"The local model sent an answer I could not read.",
                                               "The local model returned no answer."})
        for body in (b"[]", b"null", b"7"):
            self.assertEqual(_local(body).ask("x").problem, "The local model sent an answer I could not read.")
        self.assertEqual(_local(b'{"message": "hello"}').ask("x").problem, "The local model returned no answer.")

    def test_the_spoken_question_hears_why(self) -> None:
        said = self.ask(ModelChain([_local(b'{"message": "hello"}')]))
        self.assertEqual(said, "The model could not answer: The local model returned no answer.")
