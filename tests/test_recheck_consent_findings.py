"""Reviewer's re-check tests at 397af7b (review-gate2-consent-recheck.md): each states a requirement of Ahmad's E2-E6
decision that fix round 1 does not yet meet. Fakes only: stand-in models, a fake desk and screen, a mock HTTP transport
for the Anthropic SDK; no network."""

from __future__ import annotations

import json
import os
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from tests.test_browse import _browser, sentence, word
from voice_os import authgate, consent
from voice_os.assistant import Answer
from voice_os.autopilot import MAX_RESULT, _data
from voice_os.llm import ModelChain
from voice_os.report import AgentSettings

LINES = ["Clinic portal patient record for Jane Roe.",
         "The patient record lists a diagnosis of type two diabetes for Jane Roe.",
         "Jane Roe takes metformin twice a day according to the patient record."]
PAGE = [word("clinic.example/portal", 300, 40, (1, 1, 1))] + [
    item for number, line in enumerate(LINES, 2) for item in sentence(line, 160 + 40 * number, (number, 1, 1))]


class _Recorder:
    def __init__(self, label: str, cloud: bool, answers: list[dict]) -> None:
        self.label, self.cloud, self.answers = label, cloud, [json.dumps(answer) for answer in answers]
        self.sent: list[tuple[frozenset[str], str]] = []

    def ready(self) -> str:
        return ""

    def ask(self, prompt: str, system: str = "", **_options: object) -> Answer:
        held = authgate.current()
        self.sent.append((held[0].sends if held else frozenset(), prompt))
        return Answer(text=self.answers.pop(0) if self.answers else "{}", model=self.label)


def _undeclared(model: _Recorder, marker: str, kind: str) -> list[str]:
    return [prompt for sends, prompt in model.sent if marker in prompt and kind not in sends]


class RecheckFindings(unittest.TestCase):
    def test_n1_what_a_round_says_after_approve_is_kept_with_its_kinds(self):
        """Shipped defaults (cloud_screen_text no): a round waits for approve at a tier-2 step, then reads the screen."""
        one, two = "move my newest download to my documents folder", "what is on my screen"
        model = _Recorder("OpenRouter deepseek/deepseek-v4.1-flash", True, [
            {"parts": [one, two], "steps": [{"id": "s1", "part": 1, "do": one},
                                            {"id": "s2", "part": 2, "do": two, "needs": ["s1"]}], "say": ""},
            {"parts": [{"part": 1, "done": True, "why": "ok"}, {"part": 2, "done": True, "why": "ok"}], "say": "Done."}])
        home = Path(tempfile.mkdtemp())
        (home / "Documents").mkdir()
        (home / "Downloads").mkdir()
        download = home / "Downloads" / "lab-results.pdf"
        download.write_text("x")
        os.utime(download, (time.time() - 60, time.time() - 60))
        _desk, screen, actor = _browser(["Patient record"], {"Patient record": PAGE}, agent_model=model)
        screen.words_private = screen.words
        actor.runtime.home = home
        with mock.patch("voice_os.report.load_settings", return_value=AgentSettings()):
            self.assertTrue(actor.accept(f"autopilot {one} and {two}").startswith("Say approve"))
            actor.accept("approve")
        self.assertEqual(_undeclared(model, "metformin", "screen_text"), [],
                         "the window's text went to the cloud check under a grant that does not declare screen_text")

    def test_n2_a_kept_text_left_shorter_than_the_window_is_taken_out_or_declared(self):
        actor = SimpleNamespace()
        first = ("Done, 1 steps. Patient record. Clinic portal patient record for Jane Roe. The patient record lists a "
                 "diagnosis of type two diabetes for Jane Roe.")
        second = "Done, 1 steps. Jane Roe, diabetic."
        consent.disclose(actor, first, {consent.PAGE})
        consent.disclose(actor, second, {consent.SCREEN})
        prompt = "What Voice OS said so far:\n" + _data(" ".join([first, second]), MAX_RESULT * 2, latest=True)
        off = AgentSettings(cloud_page_text=False, cloud_screen_text=False)
        screened, declared = consent._screened(actor, prompt, True, off)
        self.assertFalse("diabetic" in screened and consent.SCREEN not in declared,
                         f"sent undeclared: {screened!r}, declared {sorted(declared)}")

    def test_n3_text_a_local_model_wrote_from_kept_content_does_not_go_to_a_cloud_route_undeclared(self):
        """cloud_page_text no; "route plan local" (the local model plans and decides); the check route is cloud."""
        local = _Recorder("the local model", False, [
            {"parts": ["read this page", "find the medicine on it"],
             "steps": [{"id": "s1", "part": 1, "do": "read this page"},
                       {"id": "s2", "part": 2, "decide": "which medicine the page names, then find it on the page",
                        "needs": ["s1"]}], "say": ""},
            {"steps": [{"do": "find metformin on this page"}]}])
        cloud = _Recorder("OpenRouter deepseek/deepseek-v4.1-flash", True, [
            {"parts": [{"part": 1, "done": True, "why": "ok"}, {"part": 2, "done": True, "why": "ok"}], "say": "Done."}])
        chain = ModelChain([cloud, local], routes={"plan": [local], "check": [cloud, local]})
        settings = AgentSettings(cloud_page_text=False, routes=(("plan", ("local",)), ("check", ("openrouter",))))
        _desk, _screen, actor = _browser(["Patient record"], {"Patient record": PAGE}, agent_model=chain)
        with mock.patch("voice_os.report.load_settings", return_value=settings):
            actor.accept("autopilot read this page and find the medicine on it")
        self.assertEqual(_undeclared(cloud, "metformin", "page_text"), [],
                         "a word of the page went to the cloud check under a grant that does not declare page_text")

    def test_n4_stop_ends_the_claude_send_no_request_after_it(self):
        import anthropic
        import httpx2

        from tests.test_assistant import _explainer
        from voice_os.assistant import TIMEOUT_SECONDS, Assistant

        holder: dict[str, object] = {}
        after_stop: list[str] = []
        message = {"id": "m", "type": "message", "role": "assistant", "model": "claude-opus-5-5",
                   "content": [{"type": "text", "text": "It turns notes into slides."}], "stop_reason": "end_turn",
                   "stop_sequence": None, "usage": {"input_tokens": 1, "output_tokens": 1}}

        def handler(request: httpx2.Request) -> httpx2.Response:
            actor = holder["actor"]
            if actor.cancel.cancelled:  # type: ignore[attr-defined]
                after_stop.append("sent after Stop")
                return httpx2.Response(200, json=message)
            actor.halt()  # type: ignore[attr-defined]  # Stop while the request is in flight
            return httpx2.Response(529, headers={"retry-after-ms": "20"},
                                   json={"type": "error", "error": {"type": "overloaded_error", "message": "busy"}})

        def client(key: str) -> object:  # as voice_os.assistant._client, on a mock transport
            return anthropic.Anthropic(api_key=key, timeout=TIMEOUT_SECONDS, max_retries=1,
                                       http_client=httpx2.Client(transport=httpx2.MockTransport(handler)))

        assistant = Assistant(environ={"ANTHROPIC_API_KEY": "k"}, client=client, key_file=Path("/nonexistent"))
        actor, _fake = _explainer(assistant=assistant)
        holder["actor"] = actor
        actor.accept("ask claude to explain the project architecture")
        actor.accept("approve")
        self.assertEqual(after_stop, [], "the project's files went to the Claude API again after Stop")


if __name__ == "__main__":
    unittest.main()
