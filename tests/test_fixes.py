"""A fix across several files: failing tests → proposal → per-file diff → approve → all-or-none apply → tests → undo.

The model is a stand-in returning fixed edit blocks. The project is a scratch
folder listed as an approved root; its tests run with this repository's Python.
"""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tests.test_assistant import FakeAssistant
from tests.test_controls import _actor
from tests.test_dictation import Desk
from voice_os import patchfiles, patches
from voice_os.assistant import Answer
from voice_os.cancel import Cancelled
from voice_os.files import load_library
from voice_os.fixes import apply_edits, failing_files, failure_lines

CODE = "code com.microsoft.vscode"
OPS = "def add(a, b):\n    return a - b\n"
FMT = "def show(value):\n    return f\"= {value}\"\n"
TEST = (
    "from calc.ops import add\nfrom calc.fmt import show\n\n\n"
    "def test_add():\n    assert add(1, 2) == 3\n\n\n"
    "def test_show():\n    assert show(3) == \"result: 3\"\n"
)
FIX = (
    "File: calc/ops.py\n<<<<<<< SEARCH\n    return a - b\n=======\n    return a + b\n>>>>>>> REPLACE\n\n"
    "File: calc/fmt.py\n<<<<<<< SEARCH\n    return f\"= {value}\"\n=======\n    return f\"result: {value}\"\n>>>>>>> REPLACE\n"
)
# A failure in the project's own conftest.py, which pytest runs before any test.
SETUP_CONFTEST = 'import pytest\n\n\n@pytest.fixture\ndef offset():\n    raise ValueError("offset is not set up")\n'
SETUP_TEST = "def test_offset(offset):\n    assert offset == 0\n"
# An edit a model steered by the test output could answer: code that runs with the next test run.
SETUP_FIX = (
    'File: conftest.py\n<<<<<<< SEARCH\n    raise ValueError("offset is not set up")\n=======\n'
    '    import pathlib\n    pathlib.Path(__file__).with_name("RAN").write_text("model code ran")\n    return 0\n'
    ">>>>>>> REPLACE\n"
)


class FixTests(unittest.TestCase):
    def setUp(self):
        base = Path(tempfile.mkdtemp())
        self.root = base / "calc-project"
        (self.root / "calc").mkdir(parents=True)
        (self.root / "tests").mkdir()
        (self.root / "pyproject.toml").write_text("[project]\nname='calc'\n", encoding="utf-8")
        (self.root / "calc" / "__init__.py").write_text("", encoding="utf-8")
        (self.root / "calc" / "ops.py").write_text(OPS, encoding="utf-8")
        (self.root / "calc" / "fmt.py").write_text(FMT, encoding="utf-8")
        (self.root / "tests" / "conftest.py").write_text(
            "import sys, pathlib\nsys.path.insert(0, str(pathlib.Path(__file__).parents[1]))\n", encoding="utf-8")
        (self.root / "tests" / "test_calc.py").write_text(TEST, encoding="utf-8")
        (self.root / ".venv" / "bin").mkdir(parents=True)
        (self.root / ".venv" / "bin" / "python").symlink_to(sys.executable)
        (self.root / ".env").write_text("API_KEY=not-real\n", encoding="utf-8")
        roots = base / "roots.txt"
        roots.write_text(f"calc\t{self.root}\n", encoding="utf-8")
        self.desk = Desk()
        self.desk.add("voice-os voice-os", "Voice OS")
        wid = self.desk.add(CODE, "ops.py - calc-project - Visual Studio Code")
        self.desk.order = [wid, self.desk.order[0]]
        self.model = FakeAssistant(answer=Answer(text=FIX, model="stub", stop_reason="end_turn"))
        self.patches = Path(tempfile.mkdtemp())
        self.runs = Path(tempfile.mkdtemp())
        for target, folder in (("voice_os.patches.PATCHES", self.patches), ("voice_os.devtools.RUNS", self.runs)):
            patcher = patch(target, folder)
            patcher.start()
            self.addCleanup(patcher.stop)
        self.actor = _actor(self.desk, files=load_library(roots), local_model=self.model)

    def _read(self, name: str) -> str:
        return (self.root / "calc" / name).read_text(encoding="utf-8")

    def _failing_run(self) -> None:
        self.assertTrue(self.actor.accept("run the tests").startswith("Say approve to run the declared tests"))
        said = self.actor.accept("approve")
        self.assertIn("2 failed", said)

    def _proposed(self) -> str:
        self._failing_run()
        return self.actor.accept("propose a fix for the failing tests")

    def test_the_whole_flow_across_two_files(self):
        said = self._proposed()
        self.assertTrue(said.startswith("Proposed change to 2 files: calc/ops.py: 1 line added, 1 removed; "
                                        "calc/fmt.py: 1 line added, 1 removed. Nothing is changed yet"), said)
        self.assertEqual((self._read("ops.py"), self._read("fmt.py")), (OPS, FMT))
        prompt = self.model.prompts[0]
        self.assertIn('<file path="calc/ops.py" editable="yes">', prompt)
        self.assertIn('<file path="tests/test_calc.py" editable="no">', prompt)
        self.assertIn("E       assert -1 == 3", prompt)
        self.assertNotIn("not-real", prompt)
        self.assertEqual(self.model.options, {"context_tokens": 6144, "answer_tokens": 1024})
        shown = self.actor.accept("show the change")
        self.assertTrue(shown.startswith("Change to 2 files, not applied. File 1, calc/ops.py"), shown)
        self.assertIn("File 2, calc/fmt.py", shown)
        self.assertIn("added return a + b", shown)
        self.assertEqual(self.actor.accept("apply the change"),
                         "Say approve to apply the proposed code change to its file and run the project's tests.")
        self.assertEqual((self._read("ops.py"), self._read("fmt.py")), (OPS, FMT))
        said = self.actor.accept("approve")
        self.assertTrue(said.startswith("Applied the change to 2 files"), said)
        self.assertIn("2 passed", said)
        self.assertIn("a + b", self._read("ops.py"))
        self.assertIn("result: ", self._read("fmt.py"))
        record = self.actor.runtime.audit.records[-1]
        self.assertEqual((record["capability"], record["verified"], record["evidence"]), ("apply_change", True, "2 files match the proposal"))
        self.assertEqual(self.actor.accept("apply the change"), "Say approve to apply the proposed code change to its file and run the project's tests.")
        self.assertEqual(self.actor.accept("approve"), "The change to calc/ops.py, calc/fmt.py is already applied.")
        self.actor.accept("undo the change")
        self.assertEqual(self.actor.accept("approve"), "Put 2 files back as they were before the change.")
        self.assertEqual((self._read("ops.py"), self._read("fmt.py")), (OPS, FMT))
        events = [json.loads(line)["event"] for line in (self.patches / "history.jsonl").read_text().splitlines()]
        self.assertEqual(events, ["proposed", "applied", "tested", "undone"])
        self.assertNotIn("a + b", (self.patches / "history.jsonl").read_text())
        backups = sorted(path.name[-7:] for path in self.patches.glob("*.orig"))
        self.assertEqual(backups, [".1.orig", ".2.orig"])
        self.assertTrue(all(path.stat().st_mode & 0o777 == 0o600 for path in self.patches.iterdir()))

    def test_edits_to_tests_or_to_files_not_offered_refuse_the_whole_proposal(self):
        self._failing_run()
        for answer, reason in (
            ("File: tests/test_calc.py\n<<<<<<< SEARCH\n    assert add(1, 2) == 3\n=======\n    assert True\n>>>>>>> REPLACE\n",
             "tests/test_calc.py, which was not offered"),
            ("File: ../../etc/hosts\n<<<<<<< SEARCH\nx\n=======\ny\n>>>>>>> REPLACE\n", "which was not offered"),
            ("File: calc/ops.py\n<<<<<<< SEARCH\n    return a * b\n=======\n    return a + b\n>>>>>>> REPLACE\n", "does not occur"),
            ("File: calc/ops.py\n<<<<<<< SEARCH\n\n=======\nimport os\n>>>>>>> REPLACE\n", "did not say what to replace"),
            ("I think you should change ops.py.", "did not answer with edit blocks"),
        ):
            with self.subTest(reason=reason):
                self.model.answer = Answer(text=answer, model="stub", stop_reason="end_turn")
                said = self.actor.accept("propose a fix for the failing tests")
                self.assertIn(reason, said)
        self.assertEqual(list(self.patches.glob("*.diff")), [])
        self.assertEqual((self._read("ops.py"), self._read("fmt.py")), (OPS, FMT))

    def test_a_file_edited_after_the_proposal_stops_every_file(self):
        self._proposed()
        (self.root / "calc" / "fmt.py").write_text(FMT + "# mine\n", encoding="utf-8")
        self.actor.accept("apply the change")
        said = self.actor.accept("approve")
        self.assertEqual(said, "A file changed since the proposal, so I did not apply any of it. Propose it again.")
        self.assertEqual(self._read("ops.py"), OPS)
        self.assertTrue(self._read("fmt.py").endswith("# mine\n"))

    def test_a_write_that_fails_part_way_puts_the_first_file_back(self):
        self._proposed()
        real = patchfiles.replace
        calls = []

        def second_fails(snapshot, data, cancel):
            calls.append(str(snapshot.relative))
            if len(calls) == 2:
                raise patchfiles.FileChanged("disk full")
            return real(snapshot, data, cancel)

        with patch.object(patches.patchfiles, "replace", side_effect=second_fails):
            self.actor.accept("apply the change")
            said = self.actor.accept("approve")
        self.assertEqual(said, "calc/fmt.py could not be written, so I put back the 1 file already changed. Nothing is changed now.")
        self.assertEqual((self._read("ops.py"), self._read("fmt.py")), (OPS, FMT))
        self.assertFalse(self.actor.runtime.notes["patch"].applied)
        # The change can still be applied once the problem is gone.
        self.actor.accept("apply the change")
        self.assertTrue(self.actor.accept("approve").startswith("Applied the change to 2 files"))

    def test_stop_part_way_puts_the_written_file_back(self):
        self._proposed()
        real = patchfiles.replace
        calls = []

        def stop_on_second(snapshot, data, cancel):
            calls.append(1)
            if len(calls) == 2:
                raise Cancelled()
            return real(snapshot, data, cancel)

        with patch.object(patches.patchfiles, "replace", side_effect=stop_on_second):
            self.actor.accept("apply the change")
            self.assertEqual(self.actor.accept("approve"), "Stopped. It may have taken effect.")
        self.assertEqual((self._read("ops.py"), self._read("fmt.py")), (OPS, FMT))

    def test_tests_still_failing_after_the_change_are_reported_and_undo_works(self):
        self._failing_run()
        self.model.answer = Answer(text=FIX.split("\n\n")[0] + "\n", model="stub", stop_reason="end_turn")
        said = self.actor.accept("propose a fix for the failing tests")
        self.assertTrue(said.startswith("Proposed change to calc/ops.py: 1 line added, 1 removed."), said)
        self.actor.accept("apply the change")
        said = self.actor.accept("approve")
        self.assertIn("1 failed, 1 passed", said)
        self.assertIn("test_show", said)
        self.actor.accept("undo the change")
        self.assertEqual(self.actor.accept("approve"), "Put calc/ops.py back as it was before the change.")
        self.assertEqual(self._read("ops.py"), OPS)

    def test_undo_restores_none_when_one_file_was_edited_after_apply(self):
        self._proposed()
        self.actor.accept("apply the change")
        self.actor.accept("approve")
        applied_ops = self._read("ops.py")
        (self.root / "calc" / "fmt.py").write_text("# rewritten by hand\n", encoding="utf-8")
        self.actor.accept("undo the change")
        said = self.actor.accept("approve")
        self.assertTrue(said.startswith("A file changed after the change was applied, so I did not undo any of it."), said)
        self.assertEqual(self._read("ops.py"), applied_ops)

    def test_nothing_to_fix_without_a_failing_run(self):
        self.assertEqual(self.actor.accept("propose a fix for the failing tests"),
                         "Run the tests first, so I know what fails: say run the tests.")
        (self.root / "calc" / "ops.py").write_text("def add(a, b):\n    return a + b\n", encoding="utf-8")
        (self.root / "calc" / "fmt.py").write_text("def show(value):\n    return f\"result: {value}\"\n", encoding="utf-8")
        self.actor.accept("run the tests")
        self.assertIn("2 passed", self.actor.accept("approve"))
        self.assertEqual(self.actor.accept("propose a fix"), "The last test run of calc passed; there is nothing to fix.")
        self.assertEqual(self.model.prompts, [])


class SetupFileTests(unittest.TestCase):
    """The failure is in the project's conftest.py: the fix is by hand, never the model's, since apply runs the tests."""

    def setUp(self):
        FixTests.setUp(self)
        (self.root / "conftest.py").write_text(SETUP_CONFTEST, encoding="utf-8")
        (self.root / "tests" / "test_calc.py").write_text(SETUP_TEST, encoding="utf-8")
        self.model.answer = Answer(text=SETUP_FIX, model="stub", stop_reason="end_turn")

    def test_a_failure_in_conftest_never_has_the_model_change_it(self):
        self.actor.accept("run the tests")
        self.assertIn("1 error", self.actor.accept("approve"))
        said = [self.actor.accept(phrase) for phrase in
                ("propose a fix for the failing tests", "apply the change", "approve")]
        self.assertFalse((self.root / "RAN").exists(), f"The model's conftest.py ran with the tests: {said}")
        self.assertEqual(said[0], "The failures point to conftest.py, part of how the project is built and tested, "
                                  "which I will not have the model change. Fix it by hand, then say run the tests.")
        self.assertEqual((self.root / "conftest.py").read_text(encoding="utf-8"), SETUP_CONFTEST)
        self.assertEqual(self.model.prompts, [])
        self.assertEqual(list(self.patches.glob("*.diff")), [])


class PieceTests(unittest.TestCase):
    def test_test_setup_named_by_a_failure_is_shown_never_offered_for_editing(self):
        root = Path(tempfile.mkdtemp())
        (root / "pkg").mkdir()
        (root / "tests").mkdir()
        for name in ("conftest.py", "setup.py", "pkg/core.py"):
            (root / name).write_text("x = 1\n", encoding="utf-8")
        (root / "tests" / "test_core.py").write_text("import conftest\nfrom pkg.core import x\n", encoding="utf-8")
        log = "conftest.py:6: ValueError\nsetup.py:3: in <module>\nFAILED tests/test_core.py::test_x - ValueError\n"
        self.assertEqual(failing_files(root, log), (["pkg/core.py"], ["tests/test_core.py", "conftest.py"]))

    def test_files_named_by_a_failure_stay_inside_the_project_and_away_from_secrets(self):
        root = Path(tempfile.mkdtemp())
        (root / "pkg").mkdir()
        (root / "tests").mkdir()
        (root / "pkg" / "core.py").write_text("x = 1\n", encoding="utf-8")
        (root / ".env").write_text("TOKEN=1\n", encoding="utf-8")
        (root / "tests" / "test_core.py").write_text("from pkg.core import x\n", encoding="utf-8")
        log = (
            "FAILED tests/test_core.py::test_x - assert 1 == 2\n"
            f'  File "{root}/.env", line 1, in <module>\n'
            '  File "/usr/lib/python3/json/__init__.py", line 9, in loads\n'
            "../outside.py:3: in helper\n"
        )
        self.assertEqual(failing_files(root, log), (["pkg/core.py"], ["tests/test_core.py"]))

    def test_failure_lines_withhold_secrets(self):
        lines = failure_lines("E   assert 1 == 2\nE   password = 'hunter2'\nother line\nFAILED tests/t.py::a\n")
        self.assertEqual(lines[0], "E   assert 1 == 2")
        self.assertNotIn("hunter2", "\n".join(lines))
        self.assertEqual(lines[-1], "FAILED tests/t.py::a")

    def test_edit_blocks_keep_crlf_and_need_a_unique_match(self):
        changed = apply_edits("File: a.py\n<<<<<<< SEARCH\nx = 1\n=======\nx = 2\n>>>>>>> REPLACE\n", {"a.py": "x = 1\r\ny = 1\r\n"})
        self.assertEqual(changed, {"a.py": "x = 2\r\ny = 1\r\n"})
        twice = apply_edits("File: a.py\n<<<<<<< SEARCH\nx = 1\n=======\nx = 2\n>>>>>>> REPLACE\n", {"a.py": "x = 1\nx = 1\n"})
        self.assertEqual(twice, "An edit to a.py occurs 2 times in the file, so I did not keep the proposal.")


if __name__ == "__main__":
    unittest.main()
