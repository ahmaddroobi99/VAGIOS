"""The model choice: the local model, or OpenRouter with a private key, falling back to the local model. No network."""

from __future__ import annotations

import io
import os
import tempfile
import unittest
import urllib.error
from pathlib import Path

from voice_os.assistant import Answer
from voice_os.brain import Brain, CloudModel, brain_setting, read_key


class FakeLocal:
    label = "the local model"

    def __init__(self, problem: str = "") -> None:
        self.problem = problem
        self.asked: list[str] = []

    def ready(self) -> str:
        return self.problem

    def status(self) -> str:
        return "Local model: none fits."

    def release(self) -> bool:
        return False

    def ask(self, prompt: str, system: str = "", **options: int) -> Answer:
        self.asked.append(prompt)
        return Answer(problem=self.problem) if self.problem else Answer(text="local answer", model="qwen3")


def _key_file(text: str, mode: int = 0o600) -> Path:
    path = Path(tempfile.mkdtemp()) / ".env"
    path.write_text(text, encoding="utf-8")
    os.chmod(path, mode)
    return path


class Post:
    def __init__(self, reply=None, error: Exception | None = None) -> None:
        self.reply = reply or {"model": "openai/gpt-4o", "choices": [{"message": {"content": "**Forty** two ."},
                                                                      "finish_reason": "stop"}],
                               "usage": {"prompt_tokens": 12, "completion_tokens": 3}}
        self.error = error
        self.calls: list[tuple[str, dict, str]] = []

    def __call__(self, url, body, key, timeout):
        self.calls.append((url, body, key))
        if self.error is not None:
            raise self.error
        return self.reply


class SettingTests(unittest.TestCase):
    def test_brain_file(self):
        folder = Path(tempfile.mkdtemp())
        cases = {"# comment\nopenrouter openai/gpt-4o\n": ("openrouter", "openai/gpt-4o"), "local\n": ("local", ""),
                 "openrouter\n": ("local", ""), "something else\n": ("local", ""), "": ("local", "")}
        for text, expected in cases.items():
            (folder / "brain.txt").write_text(text, encoding="utf-8")
            self.assertEqual(brain_setting(folder / "brain.txt"), expected, text)
        self.assertEqual(brain_setting(folder / "missing.txt"), ("local", ""))

    def test_the_key_comes_from_the_environment_or_a_private_file_only(self):
        self.assertEqual(read_key("OPENROUTER_API_KEY", {"OPENROUTER_API_KEY": "env-key"}, Path("/nonexistent")), ("env-key", ""))
        private = _key_file("ANTHROPIC_API_KEY=a\nexport OPENROUTER_API_KEY='file-key'\n")
        self.assertEqual(read_key("OPENROUTER_API_KEY", {}, private), ("file-key", ""))
        shared = _key_file("OPENROUTER_API_KEY=file-key\n", 0o644)
        key, problem = read_key("OPENROUTER_API_KEY", {}, shared)
        self.assertEqual(key, "")
        self.assertIn("chmod 600", problem)


class CloudTests(unittest.TestCase):
    def test_an_answer_with_secret_lines_withheld_and_the_key_only_in_the_header(self):
        post = Post()
        model = CloudModel("openai/gpt-4o", environ={}, key_file=_key_file("OPENROUTER_API_KEY=sk-or-test\n"), post=post)
        self.assertEqual(model.ready(), "")
        answer = model.ask("Explain this.\npassword = hunter2\napi_key: sk-live-abcdefghijklmnopqrstuvwx", system="Be brief.")
        self.assertEqual((answer.text, answer.model, answer.input_tokens), ("Forty two.", "openai/gpt-4o", 12))
        url, body, key = post.calls[0]
        self.assertEqual((url, key, body["model"]), ("https://openrouter.ai/api/v1/chat/completions", "sk-or-test", "openai/gpt-4o"))
        sent = str(body["messages"])
        for secret in ("hunter2", "sk-live", "sk-or-test"):
            self.assertNotIn(secret, sent)

    def test_errors_are_said_plainly(self):
        key_file = _key_file("OPENROUTER_API_KEY=k\n")
        for code, words in ((401, "refused the key"), (402, "no credit"), (429, "rate limiting"), (500, "status 500")):
            error = urllib.error.HTTPError("u", code, "x", {}, io.BytesIO(b""))  # type: ignore[arg-type]
            answer = CloudModel("m/x", environ={}, key_file=key_file, post=Post(error=error)).ask("hi")
            self.assertIn(words, answer.problem)
        self.assertIn("could not be reached", CloudModel("m/x", environ={}, key_file=key_file,
                                                         post=Post(error=OSError())).ask("hi").problem)
        self.assertIn("not set", CloudModel("m/x", environ={}, key_file=Path("/nonexistent")).ready())


class BrainTests(unittest.TestCase):
    def test_cloud_first_then_the_local_model_when_the_cloud_fails_and_a_local_model_fits(self):
        key_file = _key_file("OPENROUTER_API_KEY=k\n")
        local = FakeLocal()
        brain = Brain(CloudModel("openai/gpt-4o", environ={}, key_file=key_file, post=Post()), local)
        self.assertEqual((brain.ask("q").text, brain.label, brain.ready()), ("Forty two.", "OpenRouter openai/gpt-4o", ""))
        self.assertEqual(local.asked, [])
        failing = Brain(CloudModel("m/x", environ={}, key_file=key_file, post=Post(error=OSError())), local)
        self.assertEqual(failing.ask("q").text, "local answer")
        # No local model either: the cloud's own problem is what is said.
        nothing = Brain(CloudModel("m/x", environ={}, key_file=key_file, post=Post(error=OSError())), FakeLocal("none fits"))
        self.assertIn("could not be reached", nothing.ask("q").problem)

    def test_without_a_key_or_with_local_set_the_local_model_answers(self):
        local = FakeLocal()
        self.assertEqual(Brain(CloudModel("m/x", environ={}, key_file=Path("/nonexistent")), local).ask("q").text, "local answer")
        self.assertEqual(Brain(None, local).ask("q").text, "local answer")
        self.assertIn("not set", Brain(CloudModel("m/x", environ={}, key_file=Path("/nonexistent")), FakeLocal("none fits")).ready())


if __name__ == "__main__":
    unittest.main()
