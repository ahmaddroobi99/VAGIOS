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


class ControlNameTests(unittest.TestCase):
    """D6: the checklist and the changelog name the window's controls and the menu entry as the screen shows them
    (panel.py's labels, lifecycle.entry_text's Name=)."""

    def test_the_checklist_names_controls_as_the_screen_does(self) -> None:
        from voice_os.lifecycle import entry_text

        source = (ROOT / "src" / "voice_os" / "panel.py").read_text(encoding="utf-8")
        labels = set(re.findall(r'Gtk\.(?:Button|CheckButton|Expander)\(label="([^"]+)"\)', source))
        labels |= set(re.findall(r'set_label\("([^"]+)"\)', source))
        self.assertIn("Quit Layla", labels)
        entry = re.search(r"^Name=(.+)$", entry_text(Path("/x/voice-os"), autostart=False), re.MULTILINE)
        assert entry is not None
        for path in (CHECKLIST, ROOT / "CHANGELOG.md"):
            text = " ".join(path.read_text(encoding="utf-8").split())
            with self.subTest(path=path.name):
                for stale in ("Quit Voice OS", "Turn Listen on"):
                    self.assertFalse(stale in text, f"{path.name} still says {stale!r}")
                named = re.findall(r"Settings → \*\*([^*]+)\*\*", text)
                self.assertTrue(named, f"{path.name} names no Settings control")
                for name in named:
                    self.assertIn(name, labels, f"{path.name} names a control the window does not have: {name!r}")
        checklist = " ".join(CHECKLIST.read_text(encoding="utf-8").split())
        wanted = f"applications menu (its entry is **{entry.group(1)}**)"
        self.assertTrue(wanted in checklist, f"the checklist does not say {wanted!r}")


class BridgeLimitTests(unittest.TestCase):
    """N-controllers-1: KNOWN_LIMITS and the live checklist describe the Bridge as bridge.py has it since the merged
    fixes (the server's proof over the add-on's nonce, the connection cap, an add-on that stops answering counted as
    gone after one unanswered request), and keep the limits that are still true."""

    def test_the_documents_describe_the_bridge_as_the_code_has_it(self) -> None:
        from voice_os.bridge import CONNECTED_SECONDS, MAX_CONNECTIONS

        limits = " ".join((ROOT / "docs" / "KNOWN_LIMITS.md").read_text(encoding="utf-8").split())
        for stale in ("there is no challenge", "The Bridge server proving it holds the token"):
            self.assertFalse(stale in limits, f"KNOWN_LIMITS still says {stale!r}")
        for said in ("POST /v1/challenge", f"{MAX_CONNECTIONS} connections", f"{CONNECTED_SECONDS:.0f} seconds",
                     "mode 600", "did not answer in time"):
            self.assertTrue(said in limits, f"KNOWN_LIMITS does not say {said!r}")
        check = " ".join(_section(CHECKLIST, "### HW-1.4").split())
        for stale in ("dead-poll-and-stale-connection is open", "Wait 60 seconds"):
            self.assertFalse(stale in check, f"HW-1.4 still says {stale!r}")
        for said in ("did not answer in time", "is not connected"):
            self.assertTrue(said in check, f"HW-1.4 does not say {said!r}")


# Workflow 02, "search ROS 2 documentation", as README.md and docs/USER_GUIDE.md give it (N-controllers-3).
ROS_SEARCH = "Layla, search the ros docs for launch files"
ROS_OPEN = "Layla, open ros docs"


class WorkflowTests(unittest.TestCase):
    """N-controllers-3: the owner's second workflow has a documented phrase, and the phrase plans the catalog's ROS 2
    Documentation site (webcatalog ros_docs): a search limited to docs.ros.org, or the site itself."""

    def setUp(self) -> None:
        desk, _firefox, _page = _desk()
        self.actor = _actor(desk)

    def test_the_ros_documentation_phrase_plans_a_search(self) -> None:
        from voice_os.runtime import plan
        from voice_os.task import Task

        for said, capability, query in ((ROS_SEARCH, "search_web_site", "launch files"), (ROS_OPEN, "open_site", None)):
            with self.subTest(said=said):
                heard = _heard(said)
                # The phrase carries your words or a catalog site, so it is not a simple command: it needs her name.
                self.assertFalse(direct(_heard(said.removeprefix("Layla, "))), said)
                command = Gate(Clock()).admit(heard, self.actor)
                self.assertIsNotNone(command, said)
                assert command is not None
                task = plan(command, library=None)
                self.assertIsInstance(task, Task, f"{said!r} plans {task!r}")
                assert isinstance(task, Task)
                self.assertEqual([step.capability for step in task.steps], [capability], said)
                self.assertEqual(task.steps[0].arguments.get("site"), "ros_docs", said)
                if query is not None:
                    self.assertEqual(task.steps[0].arguments.get("query"), query, said)
                self.assertEqual(task.risk, 1, said)

    def test_the_guides_give_the_ros_documentation_phrases(self) -> None:
        for path in (ROOT / "README.md", ROOT / "docs" / "USER_GUIDE.md"):
            text = " ".join(path.read_text(encoding="utf-8").split())
            with self.subTest(path=path.name):
                for said in (ROS_SEARCH, ROS_OPEN):
                    self.assertTrue(f"`{said}`" in text, f"{path.name} does not give {said!r}")


class FirstRunTests(unittest.TestCase):
    """docs-first-run-r1-C2: README's step 8 says what "what can I say" speaks (sites.help_speech(): a short overview
    and the topics), not that it speaks the list of phrases."""

    def test_step_8_says_what_the_first_command_speaks(self) -> None:
        from voice_os.sites import help_speech

        desk, _firefox, _page = _desk()
        reply = _actor(desk).accept("what can i say")
        self.assertEqual(reply, help_speech())
        text = " ".join((ROOT / "README.md").read_text(encoding="utf-8").split())
        step = re.search(r"8\. \*\*First spoken command:\*\*(.*?) 9\. \*\*", text)
        assert step is not None, "README has no step 8"
        self.assertNotIn("the list of phrases", step.group(1))
        topics = re.search(r"Say help with, then a topic: [^.]+\.", reply)
        assert topics is not None, reply
        self.assertIn(topics.group(0), step.group(1))
        # The topic phrase acts without her name (handsfree.direct); the whole list needs it.
        self.assertTrue(direct("help with sites"))
        self.assertFalse(direct("list every command"))
        for said in ("`help with sites`", "`Layla, list every command`"):
            self.assertIn(said, step.group(1))
