"""The live acceptance procedures the owner follows at the desktop say what the code does.

The certification of 2026-11-27 found procedures that could not be followed as written (docs/VOICE_OS_KNOWN_LIMITATIONS.md:
N-voice-1, N-voice-2, D6, N-controllers-1, N-controllers-3, docs-first-run-r1-C2). These tests hold each procedure to
the code: the phrases it tells him to say are admitted, refused or planned as it says, and the places that give the
same procedure give the same steps. Nothing here opens the microphone, a window or the network; the gate and the
planner run on the fakes of tests/test_handsfree.py.
"""

from __future__ import annotations

import importlib.util
import re
import unittest
from pathlib import Path
from types import ModuleType

from tests.test_dictation import _actor
from tests.test_handsfree import Clock, _desk
from voice_os.handsfree import Gate, direct

ROOT = Path(__file__).resolve().parents[1]
MIC_DOC = ROOT / "docs" / "PHASE7_MICROPHONE_ACCEPTANCE.md"
CHECKLIST = ROOT / "docs" / "HARDWARE_ACCEPTANCE_CHECKLIST.md"
GUIDE = ROOT / "scripts" / "acceptance_guide.py"
_SAID = re.compile(r'Say "([^"]+)"')


def _guide() -> ModuleType:
    spec = importlib.util.spec_from_file_location("acceptance_guide_under_test", GUIDE)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _section(path: Path, heading: str) -> str:
    """The text of one markdown section: from the heading line that starts with ``heading`` to the next heading of
    the same or a higher level."""
    lines = path.read_text(encoding="utf-8").splitlines()
    for start, line in enumerate(lines):
        if line.startswith(heading):
            level = len(line) - len(line.lstrip("#"))
            body = []
            for later in lines[start + 1:]:
                stripped = later.lstrip("#")
                if later.startswith("#") and len(later) - len(stripped) <= level and stripped.startswith(" "):
                    break
                body.append(later)
            return "\n".join(body)
    raise AssertionError(f"{path.name} has no section {heading!r}")


def _heard(said: str) -> str:
    """What the recognizer gives for a phrase as the procedure writes it: lower case, no punctuation."""
    return re.sub(r"[^a-z0-9' ]", "", said.lower()).strip()


class Mic07Tests(unittest.TestCase):
    """N-voice-1: MIC-07 tests the owner's "safe direct" decision of 2026-11-14 (handsfree.direct), not the older
    rule that nothing acts without the name."""

    def setUp(self) -> None:
        self.title, self.steps, self.expected = _guide().STEPS["MIC-07"]
        desk, _firefox, _page = _desk()
        self.actor = _actor(desk)

    def test_the_direct_phrase_is_admitted_and_the_other_is_not(self) -> None:
        said = [match for step in self.steps for match in _SAID.findall(step)]
        self.assertEqual(len(said), 3, said)
        simple, other, named = said
        # (a) A phrase on the safe direct list acts without the name.
        self.assertTrue(direct(_heard(simple)), simple)
        self.assertEqual(Gate(Clock()).admit(_heard(simple), self.actor), _heard(simple))
        # (b) A phrase that is not on it, said without the name, is not admitted: nothing runs, nothing is audited.
        self.assertFalse(direct(_heard(other)), other)
        self.assertIsNone(Gate(Clock()).admit(_heard(other), self.actor))
        # (c) The same phrase with her name acts.
        self.assertTrue(named.startswith("Layla, "), named)
        self.assertEqual(named.removeprefix("Layla, "), other)
        self.assertEqual(Gate(Clock()).admit(_heard(named), self.actor), _heard(other))

    def test_the_three_documents_give_the_same_steps(self) -> None:
        places = {
            "PHASE7_MICROPHONE_ACCEPTANCE.md MIC-07": _section(MIC_DOC, "## MIC-07"),
            "HARDWARE_ACCEPTANCE_CHECKLIST.md HW-2.1": _section(CHECKLIST, "### HW-2.1"),
        }
        for place, text in places.items():
            with self.subTest(place=place):
                at = -1
                for number, step in enumerate(self.steps, 1):
                    line = f"{number}. {step}"
                    found = text.find(line)
                    self.assertGreater(found, at, f"{place} lacks, or misorders, the step {line!r}")
                    at = found
                # The older rule (nothing acts without "AIOS") is gone from the procedure.
                self.assertNotIn("(no AIOS)", text)
                self.assertNotIn("nothing scrolls", text)


class Mic10Tests(unittest.TestCase):
    """N-voice-2: paused hands-free keeps the microphone on and listens only for "Layla, resume" and the stop words
    (handsfree.Gate.admit, parse.PAUSED_PHRASES, panel.PAUSED_LINE); MIC-10 says so instead of "Pause turns the
    microphone off"."""

    def setUp(self) -> None:
        self.title, self.steps, self.expected = _guide().STEPS["MIC-10"]
        desk, _firefox, _page = _desk()
        self.actor = _actor(desk)

    def test_the_paused_phrases_do_as_the_procedure_says(self) -> None:
        from voice_os.parse import PAUSED_PHRASES

        said = [match for step in self.steps for match in _SAID.findall(step)]
        self.assertEqual(said, ["Layla, pause listening", "Layla, open firefox", "Layla, pause listening",
                                "Layla, resume"])
        self.assertEqual(Gate(Clock()).admit(_heard(said[0]), self.actor), "pause listening")
        self.actor.paused = True
        try:
            # While paused the window decodes with the tiny grammar: "open firefox" is no phrase of it, and the
            # gate would drop it even if heard; her name with resume is taken.
            self.assertNotIn(_heard(said[1]), PAUSED_PHRASES)
            self.assertIsNone(Gate(Clock()).admit(_heard(said[1]), self.actor))
            self.assertIn(_heard(said[3]), PAUSED_PHRASES)
            self.assertEqual(Gate(Clock()).admit(_heard(said[3]), self.actor), "resume")
        finally:
            self.actor.paused = False

    def test_the_three_places_say_the_microphone_stays_on(self) -> None:
        from voice_os.panel import PAUSED_LINE

        self.assertNotIn("microphone off", self.title)
        places = {
            "PHASE7_MICROPHONE_ACCEPTANCE.md MIC-10": _section(MIC_DOC, f"## MIC-10 — {self.title}"),
            "HARDWARE_ACCEPTANCE_CHECKLIST.md HW-2.3": _section(CHECKLIST, f"### HW-2.3 {self.title}"),
        }
        for place, text in places.items():
            with self.subTest(place=place):
                at = -1
                for number, step in enumerate(self.steps, 1):
                    found = text.find(f"{number}. {step}")
                    self.assertGreater(found, at, f"{place} lacks, or misorders, step {number}")
                    at = found
                self.assertIn(PAUSED_LINE, " ".join(text.split()))
                self.assertIn("Pause does not turn the microphone off", text)
                self.assertNotIn("pause turns the microphone off", text.lower())
                self.assertNotIn("stops microphone processing", text)
