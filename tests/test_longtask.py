"""Long tasks (Phase 11): a step and time budget, a checkpoint after each verified step, "how far along are you", and
resume after a restart without repeating a verified step or one that may have happened, on a fake desktop."""

from __future__ import annotations

import sqlite3
import tempfile
import unittest
from pathlib import Path

from tests.test_browse import BrowserScreen
from tests.test_controls import _actor
from tests.test_windows import WindowDesk
from voice_os.longtask import MAX_LONG_STEPS, understand
from voice_os.taskstore import Budget, TaskStore

FOLDER = "make a folder called alpha in my documents folder"
FILE = "create a text file called notes in my documents folder"
CLOSE = "close this window"
LONG = f"long task within ten minutes {FOLDER} then {FILE} then {CLOSE}"
GOAL = f"{FOLDER} {FILE} {CLOSE}"


class Crash(Exception):
    """Voice OS killed while a step runs."""


def _speed_up_windows(case: unittest.TestCase) -> None:
    import voice_os.windows as windows

    case.addCleanup(setattr, windows, "WAIT_SECONDS", windows.WAIT_SECONDS)
    case.addCleanup(setattr, windows, "CLOSE_SECONDS", windows.CLOSE_SECONDS)
    windows.WAIT_SECONDS = 0.2
    windows.CLOSE_SECONDS = 0.2


class UnderstandTests(unittest.TestCase):
    def test_the_budget_and_the_steps_come_from_the_words(self):
        said = understand(f"long task within twenty minutes and at most five steps {FOLDER} then {FILE}")
        assert not isinstance(said, str) and said is not None
        self.assertEqual(said.steps, (FOLDER, FILE))
        self.assertEqual(said.budget, Budget(5, 1200.0))
        # Without limits: twice as many steps as were said, and thirty minutes.
        plain = understand("long task minimize this window then maximize this window")
        assert not isinstance(plain, str) and plain is not None
        self.assertEqual(plain.budget, Budget(4, 1800.0))

    def test_words_that_are_not_a_long_task_or_a_budget_too_big_are_refused(self):
        self.assertIsNone(understand("make a folder called beta in my documents folder"))
        self.assertEqual(understand("long task"), "Say the steps of the long task after the words long task.")
        self.assertEqual(understand("long task in at most fifty steps what windows are open"),
                         f"A long task's budget is at most {MAX_LONG_STEPS} steps. Nothing ran.")
        self.assertEqual(understand("long task within nine hours what windows are open"),
                         "A long task's time budget is from one minute to 8 hours. Nothing ran.")


class LongTaskTests(unittest.TestCase):
    def setUp(self):
        _speed_up_windows(self)
        self.folder = Path(tempfile.mkdtemp())
        self.path = self.folder / "tasks.sqlite3"
        self.home = self.folder / "home"
        (self.home / "Documents").mkdir(parents=True)

    def _actor(self):
        desk = WindowDesk()
        actor = _actor(desk, screen=BrowserScreen(desk, {}), tasks=self.path)
        actor.runtime.home = self.home
        return desk, actor

    def _capabilities(self, actor):
        return [record["capability"] for record in actor.runtime.audit.records]

    def test_no_task_and_the_name_in_front(self):
        _desk, actor = self._actor()
        self.assertEqual(actor.accept("how far along are you"), "No task of several steps is in progress or on record.")
        self.assertEqual(actor.accept("AIOS, how far along are you?"),
                         "No task of several steps is in progress or on record.")

    def test_a_confirmation_is_on_disk_before_the_next_step_starts_and_holds_no_spoken_words(self):
        desk, actor = self._actor()
        real = actor.orchestrator.hooks.run
        seen = []

        def run(step):
            if step == FILE:
                task = actor.orchestrator.running
                seen.extend(TaskStore(self.path).confirmations(task.task_id))
            return real(step)

        actor.orchestrator.hooks.run = run
        said = actor.accept(LONG)
        self.assertTrue(said.startswith("Long task, with a budget of 6 steps and 10 minutes. Made the folder alpha in "
                                        "Documents. Made the file notes.txt in Documents, empty. Say approve to close "
                                        "the window"), said)
        task = actor.tasks.recent(1)[0]
        assert task.specs[0] is not None
        self.assertEqual([(point.index, point.capability, point.digest, point.how) for point in seen],
                         [(0, "create_folder", task.specs[0].digest(), "verified")])
        self.assertEqual(len(actor.tasks.confirmations(task.task_id)), 2)
        self.assertNotIn(b"Made the folder", self.path.read_bytes())

    def test_a_step_budget_stops_the_task_and_nothing_more_of_it_runs(self):
        _desk, actor = self._actor()
        said = actor.accept("long task in at most two steps minimize this window then maximize this window then "
                            "minimize this window")
        self.assertTrue(said.endswith("I stopped before step 3 of 3 because its budget of 2 steps is used up. I did "
                                      "not run: minimize this window."), said)
        self.assertEqual(len(actor.runtime.audit.records), 2)
        task = actor.tasks.recent(1)[0]
        self.assertEqual((task.status, task.step_states), ("cancelled", ["verified", "verified", "pending"]))
        self.assertEqual(actor.accept("resume the task"), "There is no interrupted task to resume.")
        self.assertIn("It stopped because its budget of 2 steps is used up, so nothing more of it runs. Budget used: "
                      "2 of 2 steps", actor.accept("how far along are you"))

    def test_a_time_budget_counts_the_seconds_the_steps_ran(self):
        _desk, actor = self._actor()
        ticks = [0.0]

        def clock():
            ticks[0] += 61.0
            return ticks[0]

        actor.orchestrator.clock = clock
        said = actor.accept("long task within one minute minimize this window then maximize this window")
        self.assertTrue(said.endswith("I stopped before step 2 of 2 because its time budget of 1 minute is used up. "
                                      "I did not run: maximize this window."), said)
        self.assertEqual(len(actor.runtime.audit.records), 1)

    def test_a_budget_never_approves_a_step_before_or_after_a_restart(self):
        desk, actor = self._actor()
        windows = desk.stacking()
        said = actor.accept("long task within one hour what windows are open then close this window")
        self.assertIn("Say approve to close the window", said)
        self.assertEqual(desk.stacking(), windows)
        progress = actor.accept("how far along are you")
        self.assertIn("1 of 2 steps are done. The last one was confirmed just now. Step 2, close this window, is "
                      "waiting for your approval. Budget used: 2 of 4 steps and less than a minute of 1 hour.",
                      progress)
        # Voice OS restarts: the waiting step's request is gone with it, and the resume's approve is not its approve.
        desk, later = self._actor()
        windows = desk.stacking()
        offer = later.accept("resume the task")
        self.assertIn("1 of 2 steps are done. Next is step 2, close this window.", offer)
        said = later.accept("approve")
        self.assertIn("Say approve to close the window", said)
        self.assertEqual(desk.stacking(), windows)
        self.assertEqual(self._capabilities(later), ["close_window"])
        self.assertEqual(later.runtime.audit.records[-1]["approval"], "pending")
        later.accept("approve")
        self.assertEqual(len(desk.stacking()), len(windows) - 1)

    def _crash_at(self, step, after_effect):
        """The long task runs until ``step``, which is cut off by a crash before or after it did its work."""
        _desk, actor = self._actor()
        real = actor.orchestrator.hooks.run

        def run(words):
            if words == step:
                if after_effect:
                    real(words)
                raise Crash(words)
            return real(words)

        actor.orchestrator.hooks.run = run
        with self.assertRaises(Crash):
            actor.accept(LONG)
        return actor

    def test_end_to_end_interrupted_restarted_and_resumed_without_repeating_a_step(self):
        first = self._crash_at(FILE, after_effect=True)
        self.assertEqual(self._capabilities(first), ["create_folder", "create_file"])
        notes = self.home / "Documents" / "notes.txt"
        notes.write_text("kept\n")
        # A new Voice OS on the same files. The step the crash cut off counts against the budget: it began.
        desk, later = self._actor()
        windows = desk.stacking()
        self.assertEqual(later.accept("how far along are you"),
                         f"Task: {GOAL}. 1 of 3 steps are done. The last one was confirmed just now. It stopped while "
                         f"step 2, {FILE}, was running, so that step may have happened, and I check it before going "
                         "on. Say resume the task to go on. Budget used: 2 of 6 steps and less than a minute of 10 "
                         "minutes.")
        offer = later.accept("resume the task")
        self.assertIn(f"Task: {GOAL}. 1 of 3 steps are done. Step 2, {FILE}, was running when it stopped, and it had "
                      "happened: the file notes.txt is in Documents now. I will not run it again. Next is step 3, "
                      f"{CLOSE}.", offer)
        self.assertTrue(offer.endswith("Say approve to continue from step 3, or reject."), offer)
        self.assertEqual(later.runtime.audit.records, [])
        said = later.accept("approve")
        # Step 3 is tier 2: the resume's approve did not approve it; it asks now, when it is its turn.
        self.assertIn("Say approve to close the window", said)
        self.assertEqual(desk.stacking(), windows)
        later.accept("approve")
        self.assertEqual(len(desk.stacking()), len(windows) - 1)
        # Neither the verified folder nor the file that had happened was made again; the file kept its words.
        self.assertEqual(self._capabilities(later), ["close_window", "close_window"])
        self.assertEqual(notes.read_text(), "kept\n")
        task = later.tasks.recent(1)[0]
        self.assertEqual((task.status, task.step_states), ("completed", ["verified", "skipped", "verified"]))
        self.assertEqual([point.how for point in later.tasks.confirmations(task.task_id)], ["verified", "found", "verified"])
        self.assertIn("3 of 3 steps are done.", later.accept("how far along are you"))

    def test_a_step_cut_off_before_its_effect_is_checked_and_runs_again(self):
        self._crash_at(FILE, after_effect=False)
        _desk, later = self._actor()
        offer = later.accept("resume the task")
        self.assertIn(f"Step 2, {FILE}, was running when it stopped, and it did not happen: there is no file notes.txt "
                      "in Documents. So I run it again.", offer)
        said = later.accept("approve")
        self.assertIn("Made the file notes.txt in Documents, empty.", said)
        self.assertEqual(self._capabilities(later)[0], "create_file")
        self.assertTrue((self.home / "Documents" / "notes.txt").is_file())

    def test_a_step_that_cannot_be_checked_is_reported_and_never_repeated(self):
        desk, actor = self._actor()
        real = actor.orchestrator.hooks.run

        def run(words):
            if words == "minimize this window":
                real(words)
                raise Crash(words)
            return real(words)

        actor.orchestrator.hooks.run = run
        with self.assertRaises(Crash):
            actor.accept("long task minimize this window then maximize this window")
        desk, later = self._actor()
        offer = later.accept("resume the task")
        self.assertIn("Step 1, minimize this window, was running when it stopped and may have happened. I cannot check "
                      "it, so I will not run it again; check it yourself. Next is step 2, maximize this window.", offer)
        self.assertTrue(offer.endswith("Say approve to continue from step 2, or reject."), offer)
        later.accept("approve")
        self.assertEqual([(record["capability"], record["arguments"].get("action")) for record in
                          later.runtime.audit.records], [("window_control", "maximize")])
        self.assertTrue(all("hidden" not in states for states in desk.states.values()))
        self.assertIn("1 step may have happened and was not run again.", later.accept("how far along are you"))

    def test_a_step_that_only_reads_runs_again(self):
        _desk, actor = self._actor()
        real = actor.orchestrator.hooks.run

        def run(words):
            if words == "what windows are open":
                raise Crash(words)
            return real(words)

        actor.orchestrator.hooks.run = run
        with self.assertRaises(Crash):
            actor.accept("long task what windows are open then close this window")
        _desk, later = self._actor()
        offer = later.accept("resume the task")
        self.assertIn("Step 1, what windows are open, was running when it stopped and may have happened. It only "
                      "reads, so it is safe to repeat, and I run it again.", offer)
        later.accept("approve")
        self.assertEqual(self._capabilities(later), ["list_windows", "close_window"])

    def test_a_step_a_crash_cut_off_counts_against_the_step_budget(self):
        _desk, actor = self._actor()
        real = actor.orchestrator.hooks.run
        seen = []

        def run(words):
            # Counted before the step has any effect: on disk while it runs.
            seen.append(TaskStore(self.path).budget(actor.orchestrator.running.task_id))
            if words == "maximize this window":
                raise Crash(words)
            return real(words)

        actor.orchestrator.hooks.run = run
        with self.assertRaises(Crash):
            actor.accept("long task in at most two steps minimize this window then maximize this window then "
                         "minimize this window")
        self.assertEqual([budget.used_steps for budget in seen], [1, 2])
        _desk, later = self._actor()
        task = later.tasks.recent(1)[0]
        self.assertEqual(later.tasks.budget(task.task_id).used_steps, 2)
        offer = later.accept("resume the task")
        self.assertIn("It stopped because its budget of 2 steps is used up, so nothing more of it runs.", offer)
        self.assertEqual(later.runtime.audit.records, [])

    def test_a_spent_budget_found_on_resume_ends_the_task_and_an_older_one_is_offered(self):
        _desk, actor = self._actor()
        real = actor.orchestrator.hooks.run

        def run_then_pause(words):
            said = real(words)
            actor.paused = True  # the window's Pause, pressed while the first step ran
            return said

        # An older task held before its second step (interrupted, that step pending), by the window's Pause: the
        # task store refuses the completed -> interrupted move this fixture used to write (GIOS Phase C unit 2).
        actor.orchestrator.hooks.run = run_then_pause
        actor.accept("minimize this window and maximize this window")
        actor.paused = False
        older = actor.tasks.recent(1)[0]
        self.assertEqual((older.status, older.step_states), ("interrupted", ["verified", "pending"]))

        def run(words):
            said = real(words)
            if words == "maximize this window":
                raise Crash(words)
            return said

        actor.orchestrator.hooks.run = run
        with self.assertRaises(Crash):
            actor.accept("long task in at most two steps minimize this window then maximize this window then "
                         "minimize this window")
        _desk, later = self._actor()
        self.assertIn("It stopped because its budget of 2 steps is used up, so nothing more of it runs.",
                      later.accept("how far along are you"))
        self.assertIn("It stopped because its budget of 2 steps is used up, so nothing more of it runs.",
                      later.accept("resume the task"))
        stopped = later.tasks.recent(2)
        self.assertEqual(sorted(task.status for task in stopped), ["cancelled", "interrupted"])
        self.assertIn("Task: minimize this window maximize this window. 1 of 2 steps are done.",
                      later.accept("resume the task"))

    def test_progress_counts_a_found_confirmation_only_for_a_step_that_was_not_run_again(self):
        from voice_os.taskstore import Confirmation

        self._crash_at(FILE, after_effect=True)
        _desk, later = self._actor()
        task = later.tasks.recent(1)[0]
        # A row that says found for a step whose state does not agree (written by hand, or left by another version).
        later.tasks.confirm(task.task_id, Confirmation(1, "create_file", "x", "found", 0.0))
        self.assertIn("1 of 3 steps are done.", later.accept("how far along are you"))
        self.assertIn("1 of 3 steps are done.", later.accept("resume the task"))

    def test_rows_whose_task_is_gone_are_deleted_when_the_file_opens(self):
        _desk, actor = self._actor()
        actor.accept("long task minimize this window then maximize this window")
        db = sqlite3.connect(self.path)
        with db:
            db.execute("DELETE FROM tasks")  # an older Voice OS's forget, which knows no other table
        db.close()
        TaskStore(self.path)
        db = sqlite3.connect(self.path)
        try:
            counts = [db.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0] for table in ("budgets", "confirmations")]
        finally:
            db.close()
        self.assertEqual(counts, [0, 0])

    def test_an_approved_run_adds_its_seconds_to_the_time_budget(self):
        _desk, actor = self._actor()
        ticks = [0.0]

        def clock():
            ticks[0] += 100.0
            return ticks[0]

        actor.accept("long task within one hour what windows are open then close this window")
        actor.orchestrator.clock = clock
        actor.accept("approve")
        task = actor.tasks.recent(1)[0]
        self.assertEqual(task.status, "completed")
        self.assertGreaterEqual(actor.tasks.budget(task.task_id).used_seconds, 100.0)

    def test_the_long_task_in_a_sentence_is_not_a_long_task_and_help_names_it(self):
        self.assertIsNone(understand("the long task is boring"))
        _desk, actor = self._actor()
        said = actor.accept("help with everyday")
        self.assertIn("long task", said)
        self.assertIn("how far along are you", said)

    def test_a_schema_3_file_gains_the_budget_and_confirmation_tables_and_keeps_its_rows(self):
        import json

        db = sqlite3.connect(self.path)
        db.execute("CREATE TABLE tasks (id TEXT PRIMARY KEY, goal TEXT, source TEXT, status TEXT, steps TEXT, "
                   "step_states TEXT, tiers TEXT, created REAL, updated REAL, screen TEXT, "
                   "specs TEXT NOT NULL DEFAULT '[]', results TEXT NOT NULL DEFAULT '[]')")
        db.execute("INSERT INTO tasks VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                   ("old", "goal", "sentence", "interrupted", json.dumps(["a", "b"]), json.dumps(["verified", "pending"]),
                    json.dumps([1, 0]), 1.0, 2.0, "", "[]", "[]"))
        db.execute("PRAGMA user_version = 3")
        db.commit()
        db.close()
        store = TaskStore(self.path)
        old = store.get("old")
        assert old is not None
        self.assertEqual((old.step_states, store.budget("old"), store.confirmations("old")),
                         (["verified", "pending"], None, []))
        db = sqlite3.connect(self.path)
        try:
            tables = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
            version = db.execute("PRAGMA user_version").fetchone()[0]
        finally:
            db.close()
        self.assertEqual((tables >= {"tasks", "budgets", "confirmations"}, version), (True, 4))

    def test_forgetting_tasks_forgets_their_budgets_and_confirmations(self):
        _desk, actor = self._actor()
        actor.accept("long task minimize this window then maximize this window")
        actor.accept("forget my tasks")
        # Deleting stored tasks is tier 3 (sec-s2-approvals-and-audit, 2026-11-11).
        actor.accept("approve submit")
        db = sqlite3.connect(self.path)
        try:
            counts = [db.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0] for table in ("budgets", "confirmations")]
        finally:
            db.close()
        self.assertEqual(counts, [0, 0])


if __name__ == "__main__":
    unittest.main()
