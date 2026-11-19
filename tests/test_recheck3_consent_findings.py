"""Reviewer's round-3 re-check test at 9308cae (review-gate2-consent-recheck3.md): it states a requirement of Ahmad's
E2-E6 decision that fix round 3 does not yet meet. Fakes only: a stand-in model, a fake desk and screen; no network.
Copy into an export's tests/ folder and run it there under the shared lock."""

from __future__ import annotations

import json
import unittest
from unittest import mock

from tests.test_browse import _browser, sentence, word
from voice_os import authgate
from voice_os.assistant import Answer
from voice_os.contextstore import OPENED_PAGE
from voice_os.report import AgentSettings

LINES = ["Clinic portal patient record for Jane Roe.",
         "The patient record lists a diagnosis of type two diabetes for Jane Roe.",
         "The clinic portal shows the next appointment for the patient on Monday morning.",
         "Jane Roe takes metformin twice a day according to the patient record.",
         "The portal keeps the record private to the clinic and the patient."]
PAGE = [word("clinic.example/portal", 300, 40, (1, 1, 1))] + [
    item for number, line in enumerate(LINES, 2) for item in sentence(line, 160 + 40 * number, (number, 1, 1))]


class _Planner:
    label, cloud = "OpenRouter deepseek/deepseek-v4.1-flash", True

    def __init__(self, step: str) -> None:
        self.answers = [json.dumps({"parts": [step], "steps": [{"id": "s1", "part": 1, "do": step}], "say": ""}),
                        json.dumps({"parts": [{"part": 1, "done": True, "why": "ok"}], "say": "Done."})]
        self.sent: list[tuple[frozenset[str], str]] = []

    def ready(self) -> str:
        return ""

    def ask(self, prompt: str, system: str = "", **_options: object) -> Answer:
        held = authgate.current()
        self.sent.append((held[0].sends if held else frozenset(), str(prompt)))
        return Answer(text=self.answers.pop(0) if self.answers else "{}", model=self.label)


class Recheck3Findings(unittest.TestCase):
    def test_r3_1_summarize_it_reveals_page_text_not_project_files(self):
        """cloud_page_text no, cloud_files yes: "summarize it" summarizes the page opened last (summarize_page)."""
        model = _Planner("summarize it")
        _desk, _screen, actor = _browser(["Patient record"], {"Patient record": PAGE}, agent_model=model)
        actor.runtime.notes[OPENED_PAGE] = {"title": "Patient record", "url": "https://clinic.example/portal"}
        with mock.patch("voice_os.report.load_settings",
                        return_value=AgentSettings(cloud_page_text=False, cloud_files=True)):
            actor.accept("autopilot summarize it")
        leaked = [prompt for sends, prompt in model.sent if "metformin" in prompt and "page_text" not in sends]
        self.assertEqual(leaked, [], "the page's text went to the cloud check declared as project files")


if __name__ == "__main__":
    unittest.main()
