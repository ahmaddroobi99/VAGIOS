"""F1 (2026-11-13): the actor's own questions (Actor._ask_confirm) are not checked against read-only or dry-run mode.

The documented contract: in read-only mode the policy gate blocks every step above tier 0 (docs/ARCHITECTURE.md §10,
the tier table and the safety flowchart: "read-only mode, tier above 0 -> blocked"); a dry run "speaks the plan and does
not touch the desktop or the files" (README.md, Run) and "previews any step below tier 4 and runs nothing"
(docs/ARCHITECTURE.md §10). "forget my task history" deletes stored data and is tier 3 (docs/ARCHITECTURE.md §10), so
neither mode may delete a stored task, whatever is said after it.

The other effectful actor questions refuse in these modes before they ask (the fix job, ptt.Actor._offer_fix_loop;
a new schedule, actorschedules), or run only through the runtime, whose gate blocks or previews each step (a model's
plan, a resumed task or plan), or reach a writer that refuses (a cloud rewrite). Deleting stored tasks is the one that
runs its effect directly (TaskStore.forget) after the approve.

The task store is a temporary SQLite file, seeded by an ordinary actor with a task of two tier-0 steps; a second actor
in read-only or dry-run mode opens the same file. Nothing touches the real desktop.
"""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from tests.test_browse import BrowserDesk, BrowserScreen
from tests.test_controls import _actor


def _stored_task() -> Path:
    """A task store holding one completed task of two tier-0 steps."""
    path = Path(tempfile.mkdtemp()) / "tasks.sqlite3"
    desk = BrowserDesk(["GitHub"])
    seed = _actor(desk, screen=BrowserScreen(desk, {}), tasks=path)
    seed._run_steps(["what windows are open", "what windows are open"], goal="look twice")
    assert seed.tasks.count() == 1
    return path


class ForgetTasksInRestrictedModes(unittest.TestCase):
    def _forget_then_approve(self, **mode: bool) -> tuple[object, list[str]]:
        desk = BrowserDesk(["GitHub"])
        actor = _actor(desk, screen=BrowserScreen(desk, {}), tasks=_stored_task(), **mode)
        self.assertEqual(actor.tasks.count(), 1)
        said = [actor.accept("forget my task history"), actor.accept("approve submit")]
        return actor, said

    # F1: confirmed gap, fix pending Ahmad's approval
    @unittest.expectedFailure
    def test_read_only_mode_keeps_stored_tasks_after_forget_and_approve_submit(self):
        actor, said = self._forget_then_approve(read_only=True)
        self.assertEqual(actor.tasks.count(), 1, f"read-only mode deleted stored tasks; replies: {said}")

    # F1: confirmed gap, fix pending Ahmad's approval
    @unittest.expectedFailure
    def test_dry_run_keeps_stored_tasks_after_forget_and_approve_submit(self):
        actor, said = self._forget_then_approve(dry_run=True)
        self.assertEqual(actor.tasks.count(), 1, f"a dry run deleted stored tasks; replies: {said}")

    def test_ordinary_mode_still_deletes_after_approve_submit(self):
        # The control: the seeded store and the phrases are the ones that delete when no mode restricts them.
        actor, said = self._forget_then_approve()
        self.assertEqual(said[1], "Deleted 1 stored tasks. The audit log is kept.")
        self.assertEqual(actor.tasks.count(), 0)


if __name__ == "__main__":
    unittest.main()
