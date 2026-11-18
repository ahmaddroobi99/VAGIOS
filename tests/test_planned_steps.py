"""I-9: every planned step goes through the runtime's gate, never through the actor's own branches (Ahmad,
2026-11-16: "Enforce the authorization gate on every execution path"; scope decided the same day: every planned step
goes through the existing runtime gate; docs/gios/phase-c/I9_PLANNED_STEPS.md).

Before the fix, the steps of a task (a sentence of several commands, a long task, a model's plan, a resumed task) and
of the fix job ran as speech: ``Actor._run_one`` called ``Actor.accept`` with the step's words, so a branch of the actor
that comes before the runtime (dictation into a field, Mousepad or a page, a task command, a waiting question's
answer) could take them, and the record it wrote by hand counted as the step's result. The tests marked ``GAP`` show
that on the code before the fix: each is a strict expected failure, and only a failed check of this file's own
(``Gap``) counts as the expected one, so a broken fixture fails the run. The fix removes each marker. The tests
without the marker pin what must not change.

``pytest --runxfail tests/test_planned_steps.py`` runs the marked tests as ordinary ones and shows how each fails.
Every model, desktop, window and field here is a fake; the fix job's project is a scratch folder whose tests run with
this repository's Python (as in tests/test_fixes.py).
"""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import pytest

import tests.test_fixes as fix_tests
from tests.test_dictation import Box, _actor, _firefox

STEPS = ["what windows are open", "what windows are open"]


class Gap(AssertionError):
    """A failed check of this file's own (the expected failure while the tests wait for the fix)."""


GAP = pytest.mark.xfail(strict=True, raises=Gap,
                        reason="I-9 (before the fix): a planned step is taken by the actor outside the gate")


def _capabilities(actor: object) -> list[str]:
    return [str(record["capability"]) for record in actor.runtime.audit.records]  # type: ignore[attr-defined]


class FixJobDuringDictationTests(unittest.TestCase):
    """"fix the failing tests" asks; dictation starts while it waits; "approve" runs the job's steps."""

    failureException = Gap

    def setUp(self) -> None:
        fix_tests.FixTests.setUp(self)  # type: ignore[arg-type]
        own = next(wid for wid, item in self.desk.windows.items() if item["title"] == "Voice OS")
        self.box = Box()
        firefox = self.desk.add("navigator firefox_firefox", "Issue #4 — Mozilla Firefox", [self.box])
        self.asked = self.actor.accept("fix the failing tests")
        self.desk.order = [wid for wid in self.desk.order if wid not in {firefox, own}] + [firefox, own]
        self.dictating = self.actor.accept("start dictation")

    @GAP
    def test_the_job_steps_run_through_the_runtime_and_nothing_is_typed(self):
        self.assertTrue(self.asked.startswith("I will work on calc by myself"), self.asked)
        self.assertEqual(self.dictating, "Dictation on in Firefox. I check every phrase and never press Enter.")
        said = self.actor.accept("approve")
        self.assertEqual(self.box.text, "", f"a step's words were typed into the field; said {said!r}")
        self.assertNotIn("insert_text", _capabilities(self.actor))
        self.assertIn("run_tests", _capabilities(self.actor), said)
        self.assertIn("The tests of calc pass now.", said)
        leased = [record for record in self.actor.runtime.audit.records if record["capability"] == "run_tests"]
        self.assertTrue(all(str(record["approval"]).startswith("lease ") for record in leased), leased)


class StepsDuringDictationTests(unittest.TestCase):
    """A task's steps while dictation into a Firefox field is on, however the task was started (a resume, an approve,
    a long task said before the I-5 fix): each step is the runtime's, from its stored spec."""

    failureException = Gap

    def setUp(self) -> None:
        self.desk, _wid, _panel, self.page = _firefox()
        self.actor = _actor(self.desk, tasks=Path(tempfile.mkdtemp()) / "tasks.sqlite3")
        self.assertEqual(self.actor.accept("start dictation"),
                         "Dictation on in Firefox. I check every phrase and never press Enter.")

    @GAP
    def test_a_step_is_never_typed_and_its_record_is_the_runtimes(self):
        said = self.actor._run_steps(list(STEPS))
        self.assertEqual(self.page.text, "", f"a step's words were typed into the field; said {said!r}")
        self.assertNotIn("insert_text", _capabilities(self.actor), said)
        task = self.actor.tasks.recent(1)[0]
        stepped = [record for record in self.actor.runtime.audit.records
                   if str(record.get("action_id") or "").startswith(f"{task.task_id}:")]
        self.assertTrue(stepped, f"no record of the runtime for the task's steps; said {said!r}")
        spec = task.specs[0]
        self.assertEqual(stepped[0]["capability"], spec.capability if spec is not None else None)

    @GAP
    def test_a_step_waits_on_no_actor_branch_and_the_task_says_dictation_stopped_the_rest(self):
        said = self.actor._run_steps(list(STEPS))
        # The first step ran as itself; dictation being on still stops the task before the next (unchanged).
        self.assertIn("Dictation is on, so I did not run: what windows are open.", said)
        self.assertNotIn("Wrote that.", said)

    def test_without_dictation_the_steps_run_as_before(self):
        # Unchanged: with dictation off, each step runs through the runtime and the task completes.
        self.assertEqual(self.actor.accept("stop dictation"), "Dictation stopped.")
        said = self.actor._run_steps(list(STEPS))
        self.assertTrue(said.startswith("Done, 2 steps."), said)
        self.assertEqual(self.actor.tasks.recent(1)[0].status, "completed")


if __name__ == "__main__":
    unittest.main()
