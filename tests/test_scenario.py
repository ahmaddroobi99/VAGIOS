"""The mission's developer scenario end to end on the fake desktop, with real pytest runs and a stand-in model.

"AIOS, open GitHub, find my ClassroomOS repository, open the project in VS
Code, run its tests, explain the results, and propose a fix for the failing
tests." The desktop and browser are fakes, the model returns fixed edit
blocks, and ClassroomOS is a disposable fixture listed as an approved root:
nothing here touches the real desktop, a real model or the real ClassroomOS.
The project's tests really run, before and after the approved change.
"""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tests import test_windows
from voice_os.assistant import Answer

LESSONS = "def count(lessons):\n    return len(lessons) - 1\n"
TEST = "from classroom.lessons import count\n\n\ndef test_count():\n    assert count(['a', 'b']) == 2\n"
FIX = "File: classroom/lessons.py\n<<<<<<< SEARCH\n    return len(lessons) - 1\n=======\n    return len(lessons)\n>>>>>>> REPLACE\n"
SENTENCE = ("AIOS, open GitHub, find my ClassroomOS repository, open the project in VS Code, run its tests, "
            "explain the results, and propose a fix for the failing tests.")


class Scenario(unittest.TestCase):
    """The fake desktop, a disposable approved ClassroomOS with one failing test, and a stand-in model; no tests here."""

    def setUp(self):
        self.desk, self.actor = test_windows.FinalScenarioRunTests._scenario(self, open_in_code=False)
        self.project = Path(self.actor.runtime.files.named("classroomos").path)
        (self.project / "pyproject.toml").write_text("[project]\nname='classroom'\n", encoding="utf-8")
        (self.project / "classroom").mkdir()
        (self.project / "classroom" / "__init__.py").write_text("", encoding="utf-8")
        (self.project / "classroom" / "lessons.py").write_text(LESSONS, encoding="utf-8")
        (self.project / "tests").mkdir()
        (self.project / "tests" / "conftest.py").write_text(
            "import sys, pathlib\nsys.path.insert(0, str(pathlib.Path(__file__).parents[1]))\n", encoding="utf-8")
        (self.project / "tests" / "test_lessons.py").write_text(TEST, encoding="utf-8")
        (self.project / ".venv" / "bin").mkdir(parents=True)
        (self.project / ".venv" / "bin" / "python").symlink_to(sys.executable)
        opened = self.actor.runtime.spawn

        def spawn(argv):
            # Firefox opens GitHub in its window; code opens the folder in a new VS Code window.
            return opened(argv) if argv[0] == "code" else self.desk._show("GitHub")

        self.actor.runtime.spawn = spawn
        self.local.answer = Answer(text=FIX, model="stub", stop_reason="end_turn")
        for target, folder in (("voice_os.devtools.RUNS", tempfile.mkdtemp()), ("voice_os.patches.PATCHES", tempfile.mkdtemp())):
            patcher = patch(target, Path(folder))
            patcher.start()
            self.addCleanup(patcher.stop)
        memory = patch("voice_os.projects.available_memory_bytes", return_value=4 << 30)
        memory.start()
        self.addCleanup(memory.stop)



class DeveloperScenarioTests(Scenario):
    def test_open_find_open_run_explain_propose_then_apply_after_approve_and_tests_pass(self):
        said = self.actor.accept(SENTENCE)
        # Four steps ran; running the project's code waits for approve, and the rest waits with it.
        self.assertTrue(said.startswith("GitHub is open. Opened ahmaddroobi99/ClassroomOS. classroomos is open in VS Code. "
                                        "Say approve to run the declared tests of this project"), said)
        self.assertTrue(said.endswith("After that, I continue with: explain the results, propose a fix for the failing tests."), said)
        stored = self.actor.tasks.recent(1)[0]
        self.assertEqual(stored.tiers, [1, 1, 1, 2, 0, 1])

        said = self.actor.accept("approve")
        self.assertIn("Tests of classroomos", said)
        self.assertIn("1 failed", said)
        self.assertIn("Proposed change to classroom/lessons.py: 1 line added, 1 removed. Nothing is changed yet", said)
        self.assertEqual((self.project / "classroom" / "lessons.py").read_text(encoding="utf-8"), LESSONS)
        verified = [record["capability"] for record in self.actor.runtime.audit.records if record.get("verified")]
        self.assertEqual(verified, ["open_site", "open_own_repository", "open_project", "run_tests", "test_results",
                                    "propose_fix"])
        stored = self.actor.tasks.recent(1)[0]
        self.assertEqual((stored.status, stored.step_states.count("verified")), ("completed", 6))
        # The model saw the failing test as data and the source as the one file it may change.
        prompt = self.local.prompts[-1]
        self.assertIn('<file path="classroom/lessons.py" editable="yes">', prompt)
        self.assertIn('<file path="tests/test_lessons.py" editable="no">', prompt)

        self.assertIn("added return len(lessons)", self.actor.accept("show the change"))
        self.assertEqual(self.actor.accept("apply the change"),
                         "Say approve to apply the proposed code change to its file and run the project's tests.")
        said = self.actor.accept("approve")
        self.assertTrue(said.startswith("Applied the change to classroom/lessons.py"), said)
        self.assertIn("1 passed", said)
        self.assertEqual((self.project / "classroom" / "lessons.py").read_text(encoding="utf-8"),
                         "def count(lessons):\n    return len(lessons)\n")

    def test_rejecting_the_test_run_runs_nothing_after_it(self):
        self.actor.accept(SENTENCE)
        self.assertEqual(self.actor.accept("reject"), "Rejected. I did not run: explain the results, propose a fix for the failing tests.")
        self.assertEqual(self.local.prompts, [])
        self.assertEqual(self.actor.tasks.recent(1)[0].status, "cancelled")

    def test_stop_during_the_wait_ends_the_task_and_leaves_the_project_untouched(self):
        self.actor.accept(SENTENCE)
        self.assertEqual(self.actor.accept("stop"), "Stopped.")
        from voice_os.cancel import CancelToken

        self.actor.use_cancel(CancelToken())
        self.assertEqual(self.actor.accept("approve"), "There is nothing to approve.")
        self.assertEqual(self.local.prompts, [])
        self.assertEqual((self.project / "classroom" / "lessons.py").read_text(encoding="utf-8"), LESSONS)
        self.assertEqual(self.actor.tasks.recent(1)[0].status, "cancelled")
        self.assertEqual(self.actor.accept("resume the task"), "There is no interrupted task to resume.")
        # Said the long way, it is the same question, not a new plan for a model.
        self.assertEqual(self.actor.accept("continue the task you were doing yesterday"),
                         "There is no interrupted task to resume.")




class AutonomousScenarioTests(Scenario):
    """The actor-only fix job cannot enter a plan; it remains available as a separately approved command."""

    SENTENCE = ("AIOS, open GitHub, find my ClassroomOS repository, open the project in VS Code, "
                "and fix the failing tests.")

    def test_plan_with_fix_job_is_refused_before_opening_and_a_separate_job_can_be_approved(self):
        said = self.actor.accept(self.SENTENCE)
        self.assertIn("Step 4, fix the failing tests", said)
        self.assertIn("no registered capability", said)
        self.assertIn("nothing ran", said)
        self.assertEqual((self.actor.tasks.recent(), self.actor.runtime.audit.records, self.local.prompts),
                         ([], [], []))
        self.assertIsNone(self.actor.approvals.waiting())
        self.assertEqual((self.project / "classroom" / "lessons.py").read_text(encoding="utf-8"), LESSONS)

        self.assertEqual(self.actor.accept("open classroom os in vs code"), "classroomos is open in VS Code.")
        self.assertIn("Say approve to let me, or reject.", self.actor.accept("fix the failing tests"))
        self.assertEqual((self.project / "classroom" / "lessons.py").read_text(encoding="utf-8"), LESSONS)

        said = self.actor.accept("approve")
        self.assertEqual(said, "At the start, 1 failing. Round 1: all tests pass. The tests of classroomos pass now. "
                               "Say undo the change to put back the newest change.")
        self.assertEqual((self.project / "classroom" / "lessons.py").read_text(encoding="utf-8"),
                         "def count(lessons):\n    return len(lessons)\n")
        self.assertEqual(self.actor.tasks.recent(), [])
        self.assertIsNone(self.actor.approvals.lease)

    def test_rejected_plan_stores_nothing_and_rejecting_a_separate_job_leaves_source_unchanged(self):
        self.assertIn("no registered capability", self.actor.accept(self.SENTENCE))
        self.assertEqual(self.actor.tasks.recent(), [])
        self.assertEqual(self.actor.accept("reject"), "There is nothing to reject.")
        self.actor.accept("open classroom os in vs code")
        self.assertIn("Say approve to let me, or reject.", self.actor.accept("fix the failing tests"))
        self.assertEqual(self.actor.accept("reject"), "Rejected. Nothing ran.")
        self.assertEqual(self.actor.tasks.recent(), [])
        self.assertEqual(self.local.prompts, [])
        self.assertIsNone(self.actor.approvals.waiting())
        self.assertEqual((self.project / "classroom" / "lessons.py").read_text(encoding="utf-8"), LESSONS)


if __name__ == "__main__":
    unittest.main()


class AutopilotScenarioTests(Scenario):
    """Autopilot must refuse a proposed actor-only fix step before starting any part of the workflow."""

    GOAL = ("open GitHub, find my ClassroomOS repository, inspect its current status, open it in VS Code, run the "
            "tests, fix the failures, and tell me what changed")

    def test_workflow_with_an_unregistered_fix_step_is_refused_before_any_action(self):
        import subprocess

        from tests.test_autonomy import Scripted, _plan

        git = ["git", "-C", str(self.project), "-c", "user.name=t", "-c", "user.email=t@example.invalid"]
        subprocess.run(["git", "init", "-q", "-b", "main", str(self.project)], check=True)
        (self.project / ".gitignore").write_text(".venv/\n__pycache__/\n.pytest_cache/\n", encoding="utf-8")
        subprocess.run([*git, "add", "-A"], check=True)
        subprocess.run([*git, "commit", "-q", "-m", "lessons"], check=True)
        proposed = _plan(["open GitHub", "find my ClassroomOS repository", "inspect its current status", "open it in VS Code",
                   "run the tests", "fix the failures", "tell me what changed"],
                  {"part": 1, "do": "open git hub"},
                  {"part": 2, "do": "find my classroom os repository", "needs": ["s1"]},
                  {"part": 4, "do": "open classroom os in vs code", "needs": ["s2"]},
                  {"part": 3, "do": "what changed in the project", "needs": ["s3"]},
                  {"part": 5, "do": "run the tests", "needs": ["s3"]},
                  {"part": 6, "do": "fix the failing tests", "needs": ["s5"]},
                  {"part": 7, "do": "what changed in the project", "needs": ["s6"]})
        # Even after the planner is told why the first plan was refused, it proposes the same unsafe step.
        model = Scripted(proposed, proposed)
        self.actor.runtime.agent_model = model
        self.actor.autopilot.model = model
        said = self.actor.accept(f"autopilot {self.GOAL}")
        self.assertIn("I could not plan that", said)
        self.assertIn("no registered capability", said)
        self.assertIn("no registered capability", model.prompts[1])
        self.assertEqual((self.actor.tasks.recent(), self.actor.runtime.audit.records, self.local.prompts),
                         ([], [], []))
        self.assertIsNone(self.actor.approvals.waiting())
        self.assertIsNone(self.actor.autopilot.paused)
        self.assertEqual(self.actor.accept("approve"), "There is nothing to approve.")
        self.assertEqual((self.project / "classroom" / "lessons.py").read_text(encoding="utf-8"), LESSONS)
