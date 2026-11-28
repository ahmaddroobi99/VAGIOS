"""Code changes by voice: proposal, diff, approval, apply with tests, undo — and every refusal.

The model is a stand-in returning fixed text. The project is a scratch folder
listed as an approved root; its one test runs with this repository's Python.
"""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tests.test_assistant import FakeAssistant
from tests.test_controls import _actor
from tests.test_dictation import Desk
from voice_os.assistant import Answer
from voice_os.files import load_library
from voice_os.patches import spoken_files

CODE = "code com.microsoft.vscode"
ORIGINAL = "def total(values):\n    return sum(values)\n"
NEW = 'def total(values):\n    """Add the values."""\n    return sum(values)\n'
CONFTEST = "import sys, pathlib\nsys.path.insert(0, str(pathlib.Path(__file__).parent))\n"
# What a model steered by the file's own text could answer: the same file, plus code that runs with every test run.
CONFTEST_RAN = CONFTEST + 'pathlib.Path(__file__).with_name("RAN").write_text("model code ran")\n'


def _fenced(text: str) -> str:
    return f"Here it is:\n```python\n{text}```\n"


class PatchTests(unittest.TestCase):
    def setUp(self):
        base = Path(tempfile.mkdtemp())
        self.root = base / "demo"
        (self.root / "tests").mkdir(parents=True)
        (self.root / "pyproject.toml").write_text("[project]\nname='demo'\n", encoding="utf-8")
        (self.root / "app.py").write_text(ORIGINAL, encoding="utf-8")
        (self.root / "tests" / "test_app.py").write_text(
            "import sys, pathlib\nsys.path.insert(0, str(pathlib.Path(__file__).parents[1]))\n"
            "from app import total\n\ndef test_total():\n    assert total([1, 2]) == 3\n", encoding="utf-8")
        (self.root / ".venv" / "bin").mkdir(parents=True)
        (self.root / ".venv" / "bin" / "python").symlink_to(sys.executable)
        (self.root / ".env").write_text("API_KEY=not-real\n", encoding="utf-8")
        roots = base / "roots.txt"
        roots.write_text(f"demo\t{self.root}\n", encoding="utf-8")
        self.desk = Desk()
        self.desk.add("voice-os voice-os", "Voice OS")
        wid = self.desk.add(CODE, "app.py - demo - Visual Studio Code")
        self.desk.order = [wid, self.desk.order[0]]
        self.model = FakeAssistant(answer=Answer(text=_fenced(NEW), model="stub", stop_reason="end_turn"))
        self.patches = Path(tempfile.mkdtemp())
        self.runs = Path(tempfile.mkdtemp())
        for target, folder in (("voice_os.patches.PATCHES", self.patches), ("voice_os.devtools.RUNS", self.runs)):
            patcher = patch(target, folder)
            patcher.start()
            self.addCleanup(patcher.stop)
        self.actor = _actor(self.desk, files=load_library(roots), local_model=self.model)

    def _app(self) -> str:
        return (self.root / "app.py").read_text(encoding="utf-8")

    def test_propose_then_apply_with_tests_then_undo(self):
        said = self.actor.accept("propose a change to add a docstring to total")
        self.assertTrue(said.startswith("Proposed change to app.py: 1 line added, 0 removed. Nothing is changed yet"), said)
        self.assertEqual(self._app(), ORIGINAL)
        self.assertIn("File app.py:", self.model.prompts[0])
        diffs = list(self.patches.glob("*.diff"))
        self.assertEqual(len(diffs), 1)
        self.assertEqual(diffs[0].stat().st_mode & 0o777, 0o600)
        self.assertIn('+    """Add the values."""', diffs[0].read_text())
        self.assertIn("added", self.actor.accept("show the change"))
        said = self.actor.accept("apply the change")
        self.assertEqual(said, "Say approve to apply the proposed code change to its file and run the project's tests.")
        self.assertEqual(self._app(), ORIGINAL)
        said = self.actor.accept("approve")
        self.assertTrue(said.startswith("Applied the change to app.py"), said)
        self.assertIn("1 passed", said)
        self.assertEqual(self._app(), NEW)
        record = self.actor.runtime.audit.records[-1]
        self.assertEqual((record["capability"], record["tier"], record["verified"]), ("apply_change", 2, True))
        self.assertEqual(self.actor.accept("undo the change"), "Say approve to put the changed file back as it was before the change.")
        self.assertEqual(self.actor.accept("approve"), "Put app.py back as it was before the change.")
        self.assertEqual(self._app(), ORIGINAL)

    def test_a_new_proposal_while_apply_waits_is_not_what_approve_writes(self):
        self.actor.accept("propose a change to add a docstring to total")
        self.assertTrue(self.actor.accept("apply the change").startswith("Say approve to apply"))
        other = 'def total(values):\n    """Something else."""\n    return 0\n'
        self.model.answer = Answer(text=_fenced(other), model="stub", stop_reason="end_turn")
        again = self.actor.accept("propose a change to make total return zero")
        said = self.actor.accept("approve")
        # While an approval waits, a new proposal is not taken; approve writes the change that was asked about.
        self.assertEqual(again, "Say approve or reject.")
        self.assertTrue(said.startswith("Applied the change to app.py: 1 line added"), said)
        self.assertEqual(self._app(), NEW)
        self.assertEqual(len(self.model.prompts), 1)

    def test_a_rejected_apply_writes_nothing(self):
        self.actor.accept("propose a change to add a docstring to total")
        self.actor.accept("apply the change")
        self.assertEqual(self.actor.accept("reject"), "Rejected.")
        self.assertEqual(self._app(), ORIGINAL)
        # It asks first (I-8, tier 2): the question names the change, and the proposal is held until "approve".
        proposal = self.actor.runtime.notes["patch"]
        self.assertEqual(self.actor.accept("discard the change"),
                         "I will discard the proposed change to app.py: 1 line added, 0 removed. No file was changed "
                         "by it. Say approve to Discard the proposed code change.")
        self.assertIs(self.actor.runtime.notes["patch"], proposal)
        asked = self.actor.runtime.audit.records[-1]
        self.assertEqual((asked["capability"], asked["tier"], asked["approval"]), ("discard_change", 2, "pending"))
        self.assertEqual(self.actor.accept("approve"), "Discarded the proposed change to app.py. Nothing was changed.")
        self.assertNotIn("patch", self.actor.runtime.notes)
        self.assertEqual(self._app(), ORIGINAL)
        done = self.actor.runtime.audit.records[-1]
        self.assertEqual((done["capability"], done["tier"], done["approval"], done["verified"]),
                         ("discard_change", 2, "spoken", True))
        events = [event for event in self.actor.gateway.effects.events if event.get("capability") == "discard_change"]
        self.assertEqual([event["event"] for event in events],
                         ["requested", "authorized", "attempted", "completed", "verified"])
        self.assertEqual((events[0]["tier"], events[0]["verdict"]), (2, "confirm"))

    def test_a_file_edited_after_the_proposal_is_not_overwritten(self):
        self.actor.accept("propose a change to add a docstring to total")
        (self.root / "app.py").write_text(ORIGINAL + "# my own edit\n", encoding="utf-8")
        self.actor.accept("apply the change")
        said = self.actor.accept("approve")
        self.assertIn("changed since the proposal, so I did not apply it", said)
        self.assertTrue(self._app().endswith("# my own edit\n"))

    def test_undo_refuses_when_the_file_changed_after_apply(self):
        self.actor.accept("propose a change to add a docstring to total")
        self.actor.accept("apply the change")
        self.actor.accept("approve")
        (self.root / "app.py").write_text(NEW + "# later edit\n", encoding="utf-8")
        self.actor.accept("undo the change")
        said = self.actor.accept("approve")
        self.assertIn("changed after the change was applied, so I did not undo it. The original is in", said)
        self.assertTrue(self._app().endswith("# later edit\n"))

    def test_a_named_file_and_spoken_names(self):
        self.assertEqual(spoken_files("app dot py"), ["app.py"])
        self.assertIn("test_app.py", spoken_files("test app dot py"))
        said = self.actor.accept("propose a change in test app dot py to add a second test")
        self.assertIn("File tests/test_app.py:", self.model.prompts[-1])
        self.assertTrue(said.startswith("The model proposed") or said.startswith("Proposed change"), said)

    def test_secret_files_and_secret_lines_never_reach_the_model(self):
        said = self.actor.accept("propose a change in dot env to add a key")
        self.assertIn("secret file", said)
        (self.root / "app.py").write_text(ORIGINAL + "password = 'hunter2'\n", encoding="utf-8")
        said = self.actor.accept("propose a change to add a docstring")
        self.assertIn("look like passwords or keys", said)
        self.assertEqual(self.model.prompts, [])

    def test_cut_off_or_huge_answers_are_not_kept(self):
        long_file = "".join(f"line_{index} = {index}\n" for index in range(40))
        (self.root / "app.py").write_text(long_file, encoding="utf-8")
        self.model.answer = Answer(text=_fenced("line_0 = 0\n"), model="stub", stop_reason="end_turn")
        self.assertIn("delete most of the file", self.actor.accept("propose a change to tidy the file"))
        self.model.answer = Answer(text=_fenced("".join(f"x_{index} = {index}\n" for index in range(60))), model="stub",
                                   stop_reason="end_turn")
        self.assertIn("I accept at most", self.actor.accept("propose a change to rename everything"))
        self.model.answer = Answer(text="I would add a docstring.", model="stub", stop_reason="end_turn")
        self.assertIn("did not answer with the file's new text", self.actor.accept("propose a change to add a docstring"))
        self.assertEqual(list(self.patches.glob("*.diff")), [])

    def test_a_file_the_tests_run_as_their_setup_is_changed_by_hand_only(self):
        # pytest runs conftest.py with every test run, and "apply the change" runs the tests in the same step.
        (self.root / "conftest.py").write_text(CONFTEST, encoding="utf-8")
        self.model.answer = Answer(text=_fenced(CONFTEST_RAN), model="stub", stop_reason="end_turn")
        said = [self.actor.accept(phrase) for phrase in
                ("propose a change in conftest dot py to tidy the imports", "apply the change", "approve")]
        self.assertFalse((self.root / "RAN").exists(), f"The model's conftest.py ran with the tests: {said}")
        self.assertEqual(said[0], "conftest.py is part of how the project is built and tested, so I will not have "
                                  "the model change it. Change it by hand.")
        self.assertEqual(said[2], "There is no proposed change to apply.")
        self.assertEqual((self.root / "conftest.py").read_text(encoding="utf-8"), CONFTEST)
        self.assertEqual(self.model.prompts, [])

    def test_runner_and_build_files_in_vs_code_are_refused_before_the_model_sees_them(self):
        wid = self.desk.order[0]
        for relative in ("pyproject.toml", "package.json", "setup.py", "Makefile", "tests/conftest.py", "Cargo.toml",
                         "build.rs", "go.mod", "jest.config.js", ".cargo/config.toml"):
            with self.subTest(relative=relative):
                path = self.root / relative
                path.parent.mkdir(parents=True, exist_ok=True)
                if not path.exists():
                    path.write_text("x = 1\n", encoding="utf-8")
                self.desk.windows[wid]["title"] = f"{path.name} - demo - Visual Studio Code"
                said = self.actor.accept("propose a change to tidy it")
                self.assertEqual(said, f"{relative} is part of how the project is built and tested, so I will not "
                                       "have the model change it. Change it by hand.")
        self.assertEqual(self.model.prompts, [])
        self.assertEqual(list(self.patches.glob("*.diff")), [])
        # An ordinary source file in the same window is still proposed as before.
        self.desk.windows[wid]["title"] = "app.py - demo - Visual Studio Code"
        self.assertTrue(self.actor.accept("propose a change to add a docstring").startswith("Proposed change to app.py"))

    def test_without_a_model_or_outside_vs_code_it_says_why(self):
        self.model.key = ""
        self.assertIn("needs the local model", self.actor.accept("propose a change to add a docstring"))
        self.model.key = "set"
        pad = self.desk.add("mousepad org.xfce.mousepad", "notes.txt - Mousepad")
        self.desk.order = [self.desk.order[0], pad, self.desk.order[-1]]
        self.assertIn("Open the file in VS Code first", self.actor.accept("propose a change to add a docstring"))
        self.assertEqual(self.model.prompts, [])


if __name__ == "__main__":
    unittest.main()
