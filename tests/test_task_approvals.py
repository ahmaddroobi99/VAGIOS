"""Approvals of steps that belong to a task or a plan: what the task store says while an approved action runs, and
which approve lets a waiting task go on.

The task store is a temporary SQLite file. A crash is simulated by copying that file at the instant the approved
action happens (the click, the key, the signal, the job): the copy is what a restart would find. Nothing touches
the real desktop: desktops, screens, /proc and the fix job are fakes.
"""

from __future__ import annotations

import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tests import test_fixes
from tests.test_controls import _actor
from voice_os import autofix, keyactions
from voice_os.files import load_library
from voice_os.taskstore import TaskStore


class FixProject(unittest.TestCase):
    """The calculator project of test_fixes, and a fix job that only records that it ran."""

    def setUp(self):
        test_fixes.FixTests.setUp(self)  # the calculator project, approved, open in VS Code
        folder = Path(tempfile.mkdtemp())
        self.path, self.kept = folder / "tasks.sqlite3", folder / "kept.sqlite3"
        self.jobs: list[str] = []
        path, kept, jobs = self.path, self.kept, self.jobs

        class Job:
            """The fix job: Voice OS is killed while it runs, so the copy of the task store is what is left."""

            def __init__(self, *_args, **_kwargs) -> None:
                pass

            def go(self, name: str) -> str:
                jobs.append(name)
                shutil.copy(path, kept)
                return "The tests of calc pass now."

        patcher = mock.patch.object(autofix, "FixLoop", Job)
        patcher.start()
        self.addCleanup(patcher.stop)

    def _actor(self, tasks: Path):
        return _actor(self.desk, files=load_library(self.root.parent / "roots.txt"), local_model=self.model,
                      tasks=tasks)


class FixJobTests(FixProject):
    """"fix the failing tests" asks its own approve (Actor._offer_fix_loop); in a task that approve runs the job."""

    def test_a_crash_while_the_approved_job_runs_leaves_its_step_as_may_have_happened(self):
        actor = self._actor(self.path)
        asked = actor._run_steps(["fix the failing tests", "what windows are open"], goal="fix and look")
        self.assertTrue(asked.endswith("Say approve to let me, or reject. After that, I continue with: what windows "
                                       "are open."), asked)
        self.assertTrue(actor.accept("approve").startswith("The tests of calc pass now. Done, the last 1 of 2 steps."))
        self.assertEqual(self.jobs, ["calc"])
        left = TaskStore(self.kept).get(actor.tasks.recent(1)[0].task_id)
        assert left is not None
        self.assertEqual((left.status, left.step_states), ("running", ["running", "pending"]))
        later = self._actor(self.kept)
        # Before this fix the step was still "pending" there: "Next is step 1, fix the failing tests.", with no
        # word that the job may already have changed the project.
        self.assertIn("Step 1, fix the failing tests, was running when it stopped and may have happened; check it "
                      "first.", later.accept("resume the task"))
        self.assertEqual(self.jobs, ["calc"])


class SupersededTests(FixProject):
    """One request waits at a time (voice_os.approvals): a newer one supersedes the request a task's step asked.
    The approve that follows is the newer request's own, never the task's."""

    def setUp(self):
        super().setUp()
        keys = (keyactions.CODE_KEYBINDINGS, keyactions.KEY_WAIT)
        keyactions.CODE_KEYBINDINGS = Path(tempfile.mkdtemp()) / "keybindings.json"
        keyactions.KEY_WAIT = 0.2
        keyactions._code_cache.clear()

        def restore() -> None:
            keyactions.CODE_KEYBINDINGS, keyactions.KEY_WAIT = keys
            keyactions._code_cache.clear()

        self.addCleanup(restore)

    def _windows_read(self, actor) -> int:
        return sum(record["capability"] == "list_windows" for record in actor.runtime.audit.records)

    def test_an_approve_of_a_newer_question_never_approves_the_step_it_superseded(self):
        actor = self._actor(self.path)
        self.assertTrue(actor._run_steps(["save the file", "what windows are open"], goal="save and look")
                        .startswith("Say approve to press the keys for save"))
        self.assertTrue(actor.accept("fix the failing tests").endswith("Say approve to let me, or reject."))
        said = actor.accept("approve")
        # Before this fix the save step was recorded verified though Ctrl+S was never pressed, and the task went on:
        # "The tests of calc pass now. Done, the last 1 of 2 steps. 1 windows: VS Code."
        self.assertEqual(said, "The tests of calc pass now.")
        self.assertEqual((self.jobs, self.desk.keys, self._windows_read(actor)), (["calc"], [], 0))
        stored = actor.tasks.recent(1)[0]
        self.assertEqual((stored.goal, stored.step_states), ("save and look", ["pending", "pending"]))

    def test_an_approve_of_a_newer_command_never_counts_for_the_question_it_superseded(self):
        actor = self._actor(self.path)
        actor._run_steps(["fix the failing tests", "what windows are open"], goal="fix and look")
        self.assertTrue(actor.accept("save the file").startswith("Say approve to press the keys for save"))
        said = actor.accept("approve")
        # Before this fix the save's result was taken for the fix job's: its step was recorded verified though the
        # job never ran, and the task went on: "Pressed Ctrl+S in VS Code: save. Done, the last 1 of 2 steps. ..."
        self.assertEqual(said, "Pressed Ctrl+S in VS Code: save.")
        self.assertEqual((self.jobs, self.desk.keys, self._windows_read(actor)), ([], ["ctrl+s"], 0))
        stored = actor.tasks.recent(1)[0]
        self.assertEqual((stored.goal, stored.step_states), ("fix and look", ["pending", "pending"]))


if __name__ == "__main__":
    unittest.main()
