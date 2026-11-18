"""I-4: "propose a fix for the failing tests" works on the project its step is bound to and approved for, and on no
other (Ahmad, 2026-11-16: "Bind execution to the exact approved project"; docs/gios/phase-c/I4_PROJECT_BINDING.md).

Before the fix, ``run_propose_fix`` took the project of the last test run (``ctx.notes["tests"]``) and ignored its own
``project`` argument, which target binding resolves to the project in view: after the tests of one approved project
failed, with another approved project in view, the step was bound (and on a cloud route approved) for the one in view
while the files of the one tested were read and sent. The tests marked ``GAP`` show that on the code before the fix:
each is a strict expected failure, and only a failed check of this file's own (``Gap``) counts as the expected one, so
a broken fixture fails the run. The fix removes each marker. The tests without the marker pin what must not change.

``pytest --runxfail tests/test_project_binding.py`` runs the marked tests as ordinary ones and shows how each fails.
Every model here is a fake: nothing reaches a network or a paid model. The projects are scratch folders; their tests
run with this repository's Python (as in tests/test_fixes.py).
"""

from __future__ import annotations

import unittest

import pytest

import tests.test_fixes as fix_tests
from tests.test_assistant import FakeAssistant
from tests.test_controls import _actor
from voice_os.assistant import Answer
from voice_os import devtools
from voice_os.files import load_library
from voice_os.fixes import run_propose_fix
from voice_os.llm import ModelChain

FLASH = "OpenRouter deepseek/deepseek-v4.1-flash"
CODE = fix_tests.CODE
# The second approved project: its own source and a failing test of its own.
PLAN = "def steps():\n    return ['notes project text']\n"
PLAN_TEST = "from notes.plan import steps\n\n\ndef test_steps():\n    assert steps() == []\n"
PLAN_LOG = (
    "FAILED tests/test_plan.py::test_steps - AssertionError\n"
    "E       AssertionError: assert ['notes project text'] == []\n"
    "notes/plan.py:2: AssertionError\n"
)


class Gap(AssertionError):
    """A failed check of this file's own (the expected failure while the tests wait for the fix)."""


GAP = pytest.mark.xfail(strict=True, raises=Gap,
                        reason="I-4 (before the fix): propose_fix reads and sends the last test run's project")


class Cloud(FakeAssistant):
    """A cloud provider's stand-in (voice_os.report.is_cloud reads ``cloud``); its label names the provider."""

    label = FLASH
    cloud = True


class Local(FakeAssistant):
    label = "qwen3 on this computer"
    cloud = False


def _sent(model: object) -> str:
    prompts = getattr(model, "prompts", [])
    return f"the model got {len(prompts)} request(s){': ' + repr(prompts[0][:160]) if prompts else ''}"


class ProjectBindingTests(unittest.TestCase):
    """Two approved projects: calc (two failing tests, tests/test_fixes.py) and notes (a failing test of its own)."""

    failureException = Gap

    def setUp(self) -> None:
        fix_tests.FixTests.setUp(self)  # type: ignore[arg-type]
        self.notes = self.root.parent / "notes-project"
        (self.notes / "notes").mkdir(parents=True)
        (self.notes / "tests").mkdir()
        (self.notes / "notes" / "__init__.py").write_text("", encoding="utf-8")
        (self.notes / "notes" / "plan.py").write_text(PLAN, encoding="utf-8")
        (self.notes / "tests" / "test_plan.py").write_text(PLAN_TEST, encoding="utf-8")
        self.roots = self.root.parent / "roots.txt"
        self.roots.write_text(f"calc\t{self.root}\nnotes\t{self.notes}\n", encoding="utf-8")
        self.calc_window = next(wid for wid, item in self.desk.windows.items() if item["cls"] == CODE)
        self.own = next(wid for wid, item in self.desk.windows.items() if item["cls"] != CODE)
        self.notes_window = self.desk.add(CODE, "plan.py - notes-project - Visual Studio Code")
        self._in_view(self.calc_window)
        self.actor = _actor(self.desk, files=load_library(self.roots), local_model=self.model)

    def _in_view(self, wid: int) -> None:
        """``wid`` directly under the Voice OS window: the window in use (dictation.window_in_use)."""
        others = [item for item in self.desk.order if item not in {wid, self.own}]
        self.desk.order = [*others, wid, self.own]

    def _cloud_actor(self, cloud: Cloud) -> object:
        self.actor = _actor(self.desk, files=load_library(self.roots), local_model=ModelChain([cloud, Local()]))
        return self.actor

    def _calc_failed(self) -> None:
        self.assertTrue(self.actor.accept("run the tests").startswith("Say approve to run the declared tests"))
        self.assertIn("2 failed", self.actor.accept("approve"))
        run = self.actor.runtime.notes["tests"]
        self.assertEqual(run.project, "calc")

    def _notes_failed(self) -> devtools.TestRun:
        log = self.root.parent / "notes-run.log"
        log.write_text(PLAN_LOG, encoding="utf-8")
        return devtools.TestRun(project="notes", command="pytest", exit_code=1, seconds=1.0, counts="1 failed",
                       failed=["tests/test_plan.py::test_steps"], log=str(log))

    @GAP
    def test_no_fix_is_proposed_for_one_project_from_the_failures_of_another(self):
        self._calc_failed()
        self._in_view(self.notes_window)
        said = self.actor.accept("propose a fix for the failing tests")
        self.assertEqual(self.model.prompts, [], f"said {said!r}; {_sent(self.model)}")
        self.assertEqual(said, "The last test run was of calc, not notes, so I proposed nothing. Run the tests of "
                               "notes first, then say propose a fix.")
        self.assertIsNone(self.actor.runtime.notes.get("patch"))
        self.assertEqual(fix_tests.OPS, (self.root / "calc" / "ops.py").read_text(encoding="utf-8"))

    @GAP
    def test_on_a_cloud_route_the_refusal_comes_before_any_question_and_nothing_is_sent(self):
        cloud = Cloud(answer=Answer(text=fix_tests.FIX, model="deepseek", stop_reason="end_turn"))
        actor = self._cloud_actor(cloud)
        self._calc_failed()
        self._in_view(self.notes_window)
        asked = actor.accept("propose a fix for the failing tests")  # type: ignore[attr-defined]
        self.assertFalse(asked.startswith("Say approve"), f"asked {asked!r} for notes; then approve sends calc's files")
        actor.accept("approve")  # type: ignore[attr-defined]
        self.assertEqual(cloud.prompts, [], _sent(cloud))
        self.assertIn("The last test run was of calc, not notes", asked)

    @GAP
    def test_the_handler_works_only_on_the_project_it_was_given(self):
        self._calc_failed()
        said = run_propose_fix({"project": "notes"}, self.actor.runtime)
        self.assertEqual(self.model.prompts, [], f"said {said!r}; {_sent(self.model)}")
        self.assertTrue(said.startswith("The last test run was of calc, not notes"), said)

    @GAP
    def test_a_test_run_of_another_project_after_the_question_sends_nothing_on_approve(self):
        cloud = Cloud(answer=Answer(text=fix_tests.FIX, model="deepseek", stop_reason="end_turn"))
        actor = self._cloud_actor(cloud)
        self._calc_failed()
        asked = actor.accept("propose a fix for the failing tests")  # type: ignore[attr-defined]
        self.assertTrue(asked.startswith(f"Say approve to send project files to {FLASH}"), asked)
        # The last test run is now another project's (a run in the background, a job): the approval was for calc.
        actor.runtime.notes["tests"] = self._notes_failed()  # type: ignore[attr-defined]
        said = actor.accept("approve")  # type: ignore[attr-defined]
        self.assertEqual(cloud.prompts, [], f"said {said!r}; {_sent(cloud)}")
        self.assertTrue(said.startswith("The last test run was of notes, not calc"), said)

    def test_the_project_in_view_whose_tests_failed_gets_its_fix(self):
        # Unchanged: calc failed and is in view.
        self._calc_failed()
        said = self.actor.accept("propose a fix for the failing tests")
        self.assertTrue(said.startswith("Proposed change to 2 files"), said)
        self.assertIn('<file path="calc/ops.py" editable="yes">', self.model.prompts[0])

    def test_with_no_project_in_view_the_project_tested_last_is_the_one_meant(self):
        # Unchanged: "this" is the project used last when no VS Code window is in use (projects.current_project).
        self._calc_failed()
        firefox = self.desk.add("Navigator firefox", "Example - Mozilla Firefox")
        self._in_view(firefox)
        said = self.actor.accept("propose a fix for the failing tests")
        self.assertTrue(said.startswith("Proposed change to 2 files"), said)

    def test_with_no_test_run_the_reply_is_unchanged(self):
        said = self.actor.accept("propose a fix for the failing tests")
        self.assertEqual(said, "Run the tests first, so I know what fails: say run the tests.")
        self.assertEqual(self.model.prompts, [])


if __name__ == "__main__":
    unittest.main()
