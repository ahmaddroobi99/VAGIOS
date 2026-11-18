"""I-5: while dictation is on, the actor's task commands are words to write, never commands (Ahmad, 2026-11-16:
"Ensure dictated content cannot unexpectedly execute commands"; docs/gios/phase-c/I5_DICTATION_COMMANDS.md).

Before the fix, the actor tried its task commands (Actor._task_command) before the words went to the field, Mousepad
or the page being written: said while dictating, by anyone near a hands-free microphone (the gate admits every word
while dictation is on, handsfree.Gate.admit), "cancel the task" cancelled the task in hand, "forget my tasks" and
"resume the task" asked, "long task …" started a task, and "task history" was answered; none was typed. Only the
supervision phrases stood aside (voice_os.supervise). The tests marked ``GAP`` show that on the code before the fix:
each is a strict expected failure, and only a failed check of this file's own (``Gap``) counts as the expected one,
so a broken fixture fails the run. The fix removes each marker. The tests without the marker pin what must not change.

``pytest --runxfail tests/test_dictation_commands.py`` runs the marked tests as ordinary ones and shows how each fails.
Every desktop, window and field here is a fake.
"""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import pytest

from tests.test_dictation import _actor, _firefox
from voice_os.handsfree import Gate

GOAL = "what windows are open then minimize this window"


class Gap(AssertionError):
    """A failed check of this file's own (the expected failure while the tests wait for the fix)."""


GAP = pytest.mark.xfail(strict=True, raises=Gap,
                        reason="I-5 (before the fix): task commands act during dictation")


class DictatedTaskWordsTests(unittest.TestCase):
    """Dictation into a Firefox field, with a task that stopped part way (the one "resume the task" offers)."""

    failureException = Gap

    def setUp(self) -> None:
        self.desk, _wid, _panel, self.page = _firefox()
        self.actor = _actor(self.desk, tasks=Path(tempfile.mkdtemp()) / "tasks.sqlite3")
        task = self.actor.tasks.create("t1", GOAL, ["what windows are open", "minimize this window"], [0, 1],
                                       "sentence")
        for status in ("planned", "running", "interrupted"):
            self.actor.tasks.move(task, status)
        self.assertEqual(self.actor.accept("start dictation"),
                         "Dictation on in Firefox. I check every phrase and never press Enter.")

    def _typed(self, words: str) -> None:
        """``words`` said while dictating are written, and nothing else happened: the task is as it was, no other task
        was stored, and no question waits."""
        said = self.actor.accept(words)
        self.assertEqual(said, "Wrote that.", f"{words!r} was not typed: said {said!r}")
        self.assertIn(words[:1].upper() + words[1:], self.page.text)
        stored = self.actor.tasks.get("t1")
        self.assertEqual(stored.status if stored is not None else None, "interrupted")
        self.assertEqual([task.task_id for task in self.actor.tasks.recent(5)], ["t1"])
        self.assertIsNone(self.actor.approvals.waiting())
        self.assertIsNone(self.actor.confirm_wait)

    @GAP
    def test_cancel_the_task_is_typed_and_the_task_is_kept(self):
        self._typed("cancel the task")

    @GAP
    def test_the_other_cancel_words_are_typed_too(self):
        self._typed("drop the task")
        self._typed("cancel my task")

    @GAP
    def test_forget_my_tasks_is_typed_and_asks_nothing(self):
        self._typed("forget my tasks")

    @GAP
    def test_resume_the_task_is_typed_and_asks_nothing(self):
        self._typed("resume the task")

    @GAP
    def test_continue_the_plan_is_typed(self):
        self._typed("continue the plan")

    @GAP
    def test_a_long_task_said_while_dictating_starts_nothing(self):
        # Before the fix it started, and its first step's words were typed and counted as done (I-9).
        self._typed(f"long task {GOAL}")

    @GAP
    def test_fix_the_failing_tests_is_typed_and_asks_nothing(self):
        self._typed("fix the failing tests")

    @GAP
    def test_task_history_and_progress_are_typed_not_answered(self):
        self._typed("task history")
        self._typed("how far along are you")

    @GAP
    def test_hands_free_the_words_are_admitted_as_dictation_and_typed(self):
        # The gate admits every word while dictation is on (unchanged); the actor now types them.
        gate = Gate(clock=lambda: 1000.0)
        heard = gate.admit("cancel the task", self.actor)
        self.assertEqual(heard, "cancel the task")
        self._typed(str(heard))

    def test_stop_dictation_still_stops_and_the_task_command_then_acts(self):
        # Unchanged: dictation's own words act, and after it the task command does.
        self.assertEqual(self.actor.accept("stop dictation"), "Dictation stopped.")
        self.assertEqual(self.actor.accept("cancel the task"),
                         f"Cancelled the task {GOAL}. Nothing more of it will run.")
        stored = self.actor.tasks.get("t1")
        self.assertEqual(stored.status if stored is not None else None, "cancelled")

    def test_ordinary_dictated_words_are_typed_as_before(self):
        self.assertEqual(self.actor.accept("hello world"), "Wrote that.")
        self.assertIn("Hello world", self.page.text)


class OtherDictationTests(unittest.TestCase):
    """Mousepad (the writer) and page dictation: the task command does not act, whatever the writing makes of it."""

    failureException = Gap

    @GAP
    def test_writer_and_page_dictation_do_not_cancel_the_task(self):
        desk, _wid, _panel, _page = _firefox()
        actor = _actor(desk, tasks=Path(tempfile.mkdtemp()) / "tasks.sqlite3")
        task = actor.tasks.create("t1", GOAL, ["what windows are open", "minimize this window"], [0, 1], "sentence")
        for status in ("planned", "running", "interrupted"):
            actor.tasks.move(task, status)
        for owner in (actor.writer, actor.page):
            # No subTest: a strict expected failure must fail as one test.
            owner.drafting = True
            try:
                said = actor.accept("cancel the task")
            finally:
                owner.drafting = False
            self.assertFalse(said.startswith("Cancelled the task"), f"{type(owner).__name__}: said {said!r}")
            stored = actor.tasks.get("t1")
            self.assertEqual(stored.status if stored is not None else None, "interrupted", type(owner).__name__)


if __name__ == "__main__":
    unittest.main()
