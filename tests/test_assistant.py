"""Read-only project explanations: the local model by default, Claude by name after approve.

The SDK test uses an in-memory transport and the local model test a stand-in
server on 127.0.0.1, so no request leaves this computer and no key is needed.
"""

from __future__ import annotations

import json
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import anthropic
import httpx2

from tests.test_controls import _actor
from tests.test_m1 import Desk
from voice_os.assistant import FALLBACK_BETA, MODEL, Answer, Assistant, LocalModel, speakable
from voice_os.files import load_library
from tests.grants import with_grant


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

    def ask(self, prompt: str, system: str = "", **options: int) -> Answer:
        self.prompts.append(prompt)
        self.options = options
        return self.answer


def _explainer(assistant=None, local=None):
    fake = assistant or FakeAssistant()
    library = load_library(_project())
    return _actor(Desk(), files=library, assistant=fake, local_model=local), fake


class LocalExplainTests(unittest.TestCase):
    def test_the_local_model_answers_without_approval_and_nothing_goes_to_claude(self):
        local = FakeAssistant(answer=Answer(text="It turns notes into slides.", model="qwen3:0.6b", stop_reason="end_turn", input_tokens=1500, output_tokens=60))
        actor, claude = _explainer(local=local)
        self.assertEqual(actor.accept("explain the project architecture"), "About lessons. It turns notes into slides.")
        self.assertEqual(claude.prompts, [])
        prompt = local.prompts[0]
        self.assertIn("Turns notes into slides.", prompt)
        self.assertNotIn("sk-not-a-real-key", prompt)
        self.assertLess(len(prompt), 9000)
        record = actor.runtime.audit.records[-1]
        self.assertEqual((record["capability"], record["tier"], record["verified"]), ("explain_architecture", 1, True))
        self.assertNotIn("slides", record["outcome"])

    def test_without_a_local_model_it_says_so(self):
        actor, _claude = _explainer()
        self.assertEqual(actor.accept("explain the architecture"), "The local model is not connected.")
        self.assertFalse(actor.runtime.audit.records[-1]["verified"])


class ExplainTests(unittest.TestCase):
    def test_files_go_to_claude_only_after_approve_and_secrets_stay_home(self):
        actor, fake = _explainer()
        said = actor.accept("ask claude to explain the project architecture")
        self.assertEqual(said, "Say approve to send this project's files to Claude Opus 5.5 to explain its architecture.")
        self.assertEqual(fake.prompts, [])
        self.assertEqual(actor.accept("approve"), "About lessons. Lesson Builder turns notes into slides.")
        prompt = fake.prompts[0]
        self.assertIn("Turns notes into slides.", prompt)
        self.assertIn("src/app.py", prompt)
        self.assertNotIn("sk-not-a-real-key", prompt)
        self.assertNotIn("also-not-real", prompt)
        self.assertNotIn(".env", prompt)
        self.assertIn("1 line that may hold a secret replaced by [a line that may hold a secret was withheld]", prompt)
        record = actor.runtime.audit.records[-1]
        self.assertTrue(record["verified"])
        # The answer is spoken, not kept. explain_with_claude is private, so its record keeps only lengths
        # (REQ-P8-001.9): the token counts are no longer logged either (DECISIONS, 2026-11-08 review rework).
        self.assertNotIn("Lesson Builder", record["outcome"])
        self.assertEqual(record["evidence"], "Private evidence: 90 characters.")

    def test_reject_sends_nothing(self):
        actor, fake = _explainer()
        actor.accept("ask claude to explain the architecture")
        self.assertEqual(actor.accept("reject"), "Rejected.")
        self.assertEqual(fake.prompts, [])

    def test_unknown_project_or_missing_key_sends_nothing(self):
        actor, fake = _explainer()
        said = actor.accept("ask claude to explain the architecture of the moon base")
        self.assertIn("moon base is not an approved project", said)
        self.assertEqual(actor.accept("approve"), "There is nothing to approve.")
        self.assertEqual(fake.prompts, [])
        self.assertFalse(actor.runtime.audit.records[-1]["verified"])
        actor, fake = _explainer(FakeAssistant(key=""))
        actor.accept("ask claude to explain the architecture")
        self.assertEqual(actor.accept("approve"), "The Claude API key is not set. Start Voice OS with ANTHROPIC_API_KEY set.")
        self.assertEqual(fake.prompts, [])

    def test_a_refusal_or_an_error_is_said_and_not_verified(self):
        actor, fake = _explainer(FakeAssistant(answer=Answer(problem="Claude declined to answer that.", stop_reason="refusal")))
        actor.accept("ask claude to explain the architecture")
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

    @with_grant("cloud_send")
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

    @with_grant("cloud_send")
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

    @with_grant("cloud_send")
    def test_no_key_means_no_request(self):
        calls = []
        nowhere = Path(tempfile.mkdtemp()) / ".env"
        client = _transport_client(lambda request: calls.append(1) or httpx2.Response(200, json=_message()))
        answer = Assistant({}, client, key_file=nowhere).ask("x")
        self.assertIn("ANTHROPIC_API_KEY", answer.problem)
        self.assertEqual(calls, [])

    @with_grant("cloud_send")
    def test_the_key_file_is_used_only_when_only_you_can_read_it(self):
        seen = []

        def handler(request):
            seen.append(request.headers.get("x-api-key"))
            return httpx2.Response(200, json=_message())

        path = Path(tempfile.mkdtemp()) / ".env"
        path.write_text('# Voice OS\nexport ANTHROPIC_API_KEY="file-key"\n', encoding="utf-8")
        path.chmod(0o644)
        open_answer = Assistant({}, _transport_client(handler), key_file=path).ask("x")
        self.assertIn("chmod 600", open_answer.problem)
        self.assertEqual(seen, [])
        path.chmod(0o600)
        answer = Assistant({}, _transport_client(handler), key_file=path).ask("x")
        self.assertEqual(answer.problem, "")
        self.assertEqual(seen, ["file-key"])
        # The environment wins over the file.
        Assistant({"ANTHROPIC_API_KEY": "env-key"}, _transport_client(handler), key_file=path).ask("x")
        self.assertEqual(seen[-1], "env-key")


class StandInOllama:
    """A tiny HTTP server on 127.0.0.1 that answers like Ollama: /api/tags, /api/ps, /api/show, /api/chat."""

    def __init__(self, models=(("qwen3:0.6b", 522_000_000),), reply="<think></think>**Lesson Builder** turns notes into slides.",
                 loaded=(), shapes=None):
        owner = self
        # Chat requests only: what reached a model.
        self.requests: list[dict] = []
        self.unloaded: list[str] = []
        self.loaded = list(loaded)
        # Qwen3 0.6B's shape: 28 layers, 8 KV heads, 128 wide; 336 MiB of cache at 3,072 tokens.
        self.shapes = shapes or {}

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def _send(self, payload):
                data = json.dumps(payload).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def do_GET(self):
                if self.path == "/api/ps":
                    self._send({"models": [{"name": name} for name in owner.loaded]})
                    return
                self._send({"models": [{"name": name, "size": size, "capabilities": ["completion"]} for name, size in models]})

            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                if self.path == "/api/show":
                    layers, heads, width = owner.shapes.get(body["model"], (28, 8, 128))
                    self._send({"details": {"family": "qwen3"}, "model_info": {
                        "general.architecture": "qwen3", "qwen3.block_count": layers,
                        "qwen3.attention.head_count_kv": heads, "qwen3.attention.key_length": width}})
                    return
                if self.path == "/api/generate":
                    owner.unloaded.append(body["model"])
                    self._send({"done": True})
                    return
                owner.requests.append(body)
                self._send({"model": body["model"], "message": {"role": "assistant", "content": reply},
                            "done": True, "done_reason": "stop", "prompt_eval_count": 1500, "eval_count": 60,
                            "load_duration": 2_000_000_000})

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.server.server_address[1]}"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def close(self):
        self.server.shutdown()
        self.server.server_close()


class LocalModelTests(unittest.TestCase):
    def setUp(self):
        self.ollama = StandInOllama()
        self.addCleanup(self.ollama.close)

    def _model(self, model="qwen3:0.6b", url=None, free=4000, metrics=None):
        return LocalModel(settings=lambda: (model, url or self.ollama.url), available_mib=lambda: free, metrics=metrics)

    def test_a_request_with_a_small_window_no_thinking_and_a_short_keep_alive(self):
        answer = self._model().ask("Explain this.")
        self.assertEqual((answer.text, answer.stop_reason, answer.input_tokens, answer.problem),
                         ("Lesson Builder turns notes into slides.", "end_turn", 1500, ""))
        body = self.ollama.requests[0]
        self.assertEqual((body["model"], body["stream"], body["think"], body["keep_alive"]), ("qwen3:0.6b", False, False, "1m"))
        self.assertEqual(body["options"]["num_ctx"], 3072)
        self.assertNotIn("tools", body)
        self.assertEqual(body["messages"][0]["role"], "system")

    def test_nothing_is_asked_when_it_cannot_be_answered_safely(self):
        # 497 MiB of weights + 336 MiB of cache + 200 runner + 600 kept free.
        self.assertEqual(self._model(free=900).ask("x").problem,
                         "Memory is too low to load a local model: 900 MiB free, 1633 MiB needed for qwen3:0.6b.")
        self.assertEqual(self._model(model="qwen3:8b", free=900).ask("x").problem,
                         "Memory is too low to load a local model: 900 MiB free, 1633 MiB needed for qwen3:0.6b. "
                         "qwen3:8b is not installed.")
        self.assertEqual(self._model(url="http://example.com:11434").ask("x").problem, "The local model address must be on this computer.")
        self.assertEqual(self.ollama.requests, [])
        self.ollama.close()
        self.assertTrue(self._model().ask("x").problem.startswith("The local model server is not running."))

    def test_a_missing_configured_model_falls_back_to_an_installed_one_that_fits(self):
        answer = self._model(model="qwen3:8b").ask("x")
        self.assertEqual((answer.problem, answer.model), ("", "qwen3:0.6b"))
        self.assertEqual(self.ollama.requests[0]["model"], "qwen3:0.6b")

    def test_metrics_hold_timings_and_counts_but_never_the_prompt_or_answer(self):
        path = Path(tempfile.mkdtemp()) / "models.jsonl"
        model = self._model(metrics=path)
        model.ask("my secret request")
        line = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual((line["model"], line["prompt_tokens"], line["output_tokens"], line["load_seconds"], line["ok"]),
                         ("qwen3:0.6b", 1500, 60, 2.0, True))
        self.assertNotIn("secret", path.read_text(encoding="utf-8"))
        self.assertNotIn("Lesson", path.read_text(encoding="utf-8"))
        self.assertEqual(path.stat().st_mode & 0o777, 0o600)

    def test_release_unloads_the_model_that_answered(self):
        model = self._model()
        self.assertFalse(model.release())
        model.ask("x")
        self.assertTrue(model.release())
        self.assertEqual(self.ollama.unloaded, ["qwen3:0.6b"])
        # Released once; nothing more to unload until it answers again.
        self.assertFalse(model.release())

    def test_spoken_text_has_no_markdown_or_thinking(self):
        self.assertEqual(speakable("<think>plan</think>## Parts\n* **panel** and `ptt`"), "Parts panel and ptt")


if __name__ == "__main__":
    unittest.main()
