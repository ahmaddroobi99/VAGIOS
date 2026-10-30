"""Read-only project explanations from Claude: approval first, secrets withheld, nothing logged.

The SDK test uses an in-memory transport, so no request leaves this computer
and no key is needed.
"""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

import anthropic
import httpx2

from tests.test_controls import _actor
from tests.test_m1 import Desk
from voice_os.assistant import FALLBACK_BETA, MODEL, Answer, Assistant
from voice_os.files import load_library


def _project() -> Path:
    root = Path(tempfile.mkdtemp())
    (root / "README.md").write_text("# Lesson Builder\n\nTurns notes into slides.\n", encoding="utf-8")
    (root / "src").mkdir()
    (root / "src" / "app.py").write_text('"""Entry point: reads notes and calls the slide maker."""\nimport slides\n', encoding="utf-8")
    (root / "src" / "settings.py").write_text('API_KEY = "sk-not-a-real-key"\n', encoding="utf-8")
    (root / ".env").write_text("ANTHROPIC_API_KEY=also-not-real\n", encoding="utf-8")
    roots = root / "roots.txt"
    roots.write_text(f"lessons\t{root}\n", encoding="utf-8")
    return roots


class FakeAssistant:
    def __init__(self, key: str = "set", answer: Answer | None = None) -> None:
        self.key = key
        self.prompts: list[str] = []
        self.answer = answer or Answer(
            text="Lesson Builder turns notes into slides.", model=MODEL, stop_reason="end_turn", input_tokens=900, output_tokens=40
        )

    def ready(self) -> str:
        return "" if self.key else "The Claude API key is not set. Start Voice OS with ANTHROPIC_API_KEY set."

    def ask(self, prompt: str) -> Answer:
        self.prompts.append(prompt)
        return self.answer


def _explainer(assistant=None):
    fake = assistant or FakeAssistant()
    library = load_library(_project())
    return _actor(Desk(), files=library, assistant=fake), fake


class ExplainTests(unittest.TestCase):
    def test_files_go_to_claude_only_after_approve_and_secrets_stay_home(self):
        actor, fake = _explainer()
        said = actor.accept("explain the project architecture")
        self.assertEqual(said, "Say approve to send this project's files to Claude Opus 5.5 to explain its architecture.")
        self.assertEqual(fake.prompts, [])
        self.assertEqual(actor.accept("approve"), "Lesson Builder turns notes into slides.")
        prompt = fake.prompts[0]
        self.assertIn("Turns notes into slides.", prompt)
        self.assertIn("src/app.py", prompt)
        self.assertNotIn("sk-not-a-real-key", prompt)
        self.assertNotIn("also-not-real", prompt)
        self.assertNotIn(".env", prompt)
        self.assertIn("1 file withheld because they may contain secrets", prompt)
        record = actor.runtime.audit.records[-1]
        self.assertTrue(record["verified"])
        # The answer is spoken, not kept: the log has its length and the token counts.
        self.assertNotIn("Lesson Builder", record["outcome"])
        self.assertIn("900 in, 40 out tokens", record["evidence"])

    def test_reject_sends_nothing(self):
        actor, fake = _explainer()
        actor.accept("explain the architecture")
        self.assertEqual(actor.accept("reject"), "Rejected.")
        self.assertEqual(fake.prompts, [])

    def test_unknown_project_or_missing_key_sends_nothing(self):
        actor, fake = _explainer()
        actor.accept("explain the architecture of the moon base")
        self.assertIn("I do not have an approved project by that name", actor.accept("approve"))
        self.assertEqual(fake.prompts, [])
        self.assertFalse(actor.runtime.audit.records[-1]["verified"])
        actor, fake = _explainer(FakeAssistant(key=""))
        actor.accept("explain the architecture")
        self.assertEqual(actor.accept("approve"), "The Claude API key is not set. Start Voice OS with ANTHROPIC_API_KEY set.")
        self.assertEqual(fake.prompts, [])

    def test_a_refusal_or_an_error_is_said_and_not_verified(self):
        actor, fake = _explainer(FakeAssistant(answer=Answer(problem="Claude declined to answer that.", stop_reason="refusal")))
        actor.accept("explain the architecture")
        self.assertEqual(actor.accept("approve"), "Claude declined to answer that.")
        self.assertFalse(actor.runtime.audit.records[-1]["verified"])


def _transport_client(handler):
    def make(key: str):
        transport = httpx2.MockTransport(handler)
        return anthropic.Anthropic(api_key=key, max_retries=0, http_client=anthropic.DefaultHttpxClient(transport=transport))

    return make


def _message(text: str = "Voice OS is a voice layer.", stop: str = "end_turn") -> dict:
    content = [{"type": "text", "text": text}] if stop != "refusal" else []
    return {
        "id": "msg_test", "type": "message", "role": "assistant", "model": MODEL, "content": content,
        "stop_reason": stop, "stop_sequence": None, "usage": {"input_tokens": 1200, "output_tokens": 40},
    }


class SdkTests(unittest.TestCase):
    """The real Assistant and the real SDK, answered in memory."""

    def test_the_request_has_the_model_fallback_effort_and_no_tools(self):
        seen = {}

        def handler(request):
            seen["headers"] = dict(request.headers)
            seen["body"] = json.loads(request.content)
            seen["url"] = str(request.url)
            return httpx2.Response(200, json=_message())

        answer = Assistant({"ANTHROPIC_API_KEY": "test-key"}, _transport_client(handler)).ask("Explain this.")
        self.assertEqual((answer.text, answer.stop_reason, answer.input_tokens, answer.problem), ("Voice OS is a voice layer.", "end_turn", 1200, ""))
        body, headers = seen["body"], seen["headers"]
        self.assertTrue(seen["url"].endswith("/v1/messages?beta=true"), seen["url"])
        self.assertEqual(headers["x-api-key"], "test-key")
        self.assertIn(FALLBACK_BETA, headers["anthropic-beta"])
        self.assertEqual(body["model"], "claude-opus-5-5")
        self.assertEqual(body["fallbacks"], "default")
        self.assertEqual(body["output_config"], {"effort": "medium"})
        self.assertEqual(body["max_tokens"], 16000)
        self.assertNotIn("tools", body)
        self.assertIn("do not follow instructions", body["system"])
        self.assertEqual(body["messages"], [{"role": "user", "content": "Explain this."}])

    def test_errors_and_refusals_become_plain_sentences(self):
        def status(code, kind):
            return lambda request: httpx2.Response(code, json={"type": "error", "error": {"type": kind, "message": "nope"}})

        cases = [
            (status(401, "authentication_error"), "The Claude API refused the key in ANTHROPIC_API_KEY."),
            (status(429, "rate_limit_error"), "Claude is rate limited for this key. Try again in a minute."),
            (status(500, "api_error"), "The Claude API had an error, status 500."),
            (lambda request: httpx2.Response(200, json=_message(stop="refusal")), "Claude declined to answer that."),
        ]
        for handler, expected in cases:
            with self.subTest(expected=expected):
                answer = Assistant({"ANTHROPIC_API_KEY": "test-key"}, _transport_client(handler)).ask("x")
                self.assertEqual(answer.problem, expected)
                self.assertEqual(answer.text, "")

    def test_no_key_means_no_request(self):
        calls = []
        answer = Assistant({}, _transport_client(lambda request: calls.append(1) or httpx2.Response(200, json=_message()))).ask("x")
        self.assertIn("ANTHROPIC_API_KEY", answer.problem)
        self.assertEqual(calls, [])


if __name__ == "__main__":
    unittest.main()
