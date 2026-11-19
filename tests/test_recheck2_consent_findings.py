"""Reviewer's round-2 re-check tests at 3812dcf (review-gate2-consent-recheck2.md): each states a requirement of
Ahmad's E2-E6 decision that fix round 2 does not yet meet. Fakes only: stand-in models, fake desks; no network."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tests.test_hints import _setup, _words
from voice_os import authgate
from voice_os.assistant import Answer
from voice_os.report import AgentSettings, load_settings, settings_problem

LABELS = [*_words("Jane Roe HIV results", 10, 5), *_words("Refill metformin", 300, 5),
          *_words("Message Dr Patel", 520, 5)]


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


class Recheck2Findings(unittest.TestCase):
    def test_r2_1_labels_read_off_the_screen_by_show_numbers_stay_here(self):
        """Shipped defaults (cloud_screen_text no); no overlay drawn, so show_hints says every label it read."""
        model = _Planner("show numbers")
        _desk, _wid, actor = _setup(LABELS, agent_model=model, title="patient-notes.txt - Mousepad")
        with mock.patch("voice_os.report.load_settings", return_value=AgentSettings()):
            actor.accept("autopilot show numbers")
        leaked = [prompt for sends, prompt in model.sent if "metformin" in prompt and "screen_text" not in sends]
        self.assertEqual(leaked, [], "on-screen labels went to the cloud under a grant that does not declare screen_text")

    def test_r2_2_a_mistyped_sharing_line_is_not_passed_over(self):
        """The shipped file, then a line meant to turn page text off, typed with hyphens."""
        path = Path(tempfile.mkdtemp()) / "agent.txt"
        path.write_text(Path("config/agent.txt").read_text() + "cloud-page-text no\n")
        settings = load_settings(path)
        self.assertTrue(settings.cloud_page_text is False or settings_problem(path),
                        "the line was passed over: page text still goes to cloud models, and nothing says why")


if __name__ == "__main__":
    unittest.main()
