"""The bounded fix job: one approve, a lease for this project's tests and changes only, rounds until green or stuck.

The project is test_fixes' disposable two-module calculator with two failing
tests; its tests really run. The model is a stand-in that returns one edit
answer per request, in order.
"""

from __future__ import annotations

import unittest

from tests import test_fixes
from tests.test_assistant import FakeAssistant
from voice_os import autofix
from voice_os.approvals import Broker
from voice_os.assistant import Answer

FIX_OPS = "File: calc/ops.py\n<<<<<<< SEARCH\n    return a - b\n=======\n    return a + b\n>>>>>>> REPLACE\n"
FIX_FMT = ("File: calc/fmt.py\n<<<<<<< SEARCH\n    return f\"= {value}\"\n=======\n"
           "    return f\"result: {value}\"\n>>>>>>> REPLACE\n")
WRONG = "File: calc/ops.py\n<<<<<<< SEARCH\n    return a - b\n=======\n    return a * b\n>>>>>>> REPLACE\n"


class Answers(FakeAssistant):
    """One answer per request, in order; ``on_ask`` runs before each answer."""

    def __init__(self, texts: list[str]) -> None:
        super().__init__()
        self.texts = list(texts)
        self.on_ask = lambda: None

    def ask(self, prompt: str, system: str = "", **options: int) -> Answer:
        self.prompts.append(prompt)
        self.on_ask()
        return Answer(text=self.texts.pop(0) if self.texts else "", model="stub", stop_reason="end_turn")


class FixLoopTests(unittest.TestCase):
    def setUp(self):
        test_fixes.FixTests.setUp(self)  # the calculator project, approved, open in VS Code
        self.model = Answers([FIX_OPS, FIX_FMT])
        self.actor.runtime.local_model = self.model

    def _read(self, name: str) -> str:
        return (self.root / "calc" / name).read_text(encoding="utf-8")

    def test_one_approve_runs_rounds_until_the_tests_pass_and_every_change_stays_undoable(self):
        said = self.actor.accept("fix the failing tests")
        self.assertTrue(said.startswith("I will work on calc by myself"), said)
        self.assertTrue(said.endswith("Say approve to let me, or reject."), said)
        self.assertEqual(self.actor.runtime.audit.records, [])

        said = self.actor.accept("approve")
        self.assertEqual(said, "At the start, 2 failing. Round 1: 1 failing, down from 2. Round 2: all tests pass. "
                               "The tests of calc pass now. Say undo the change to put back the newest change.")
        self.assertIn("a + b", self._read("ops.py"))
        self.assertIn("result: ", self._read("fmt.py"))
        records = self.actor.runtime.audit.records
        self.assertNotIn("pending", [record["approval"] for record in records])
        leased = [record["capability"] for record in records if str(record["approval"]).startswith("lease ")]
        self.assertEqual(leased, ["run_tests", "apply_change", "apply_change"])
        # The lease ended with the job: the next test run asks again.
        self.assertIsNone(self.actor.approvals.lease)
        self.assertTrue(self.actor.accept("run the tests").startswith("Say approve to run the declared tests"))
        self.actor.accept("reject")
        # Newest change first, then the earlier one.
        self.actor.accept("undo the change")
        said = self.actor.accept("approve")
        self.assertTrue(said.startswith("Put calc/fmt.py back as it was before the change. The earlier change to calc/ops.py"), said)
        self.actor.accept("undo the change")
        self.assertEqual(self.actor.accept("approve"), "Put calc/ops.py back as it was before the change.")
        self.assertEqual((self._read("ops.py"), self._read("fmt.py")), (test_fixes.OPS, test_fixes.FMT))

    def test_a_round_that_does_not_help_is_undone_and_the_job_stops(self):
        self.model.texts = [WRONG]
        self.actor.accept("fix the failing tests")
        said = self.actor.accept("approve")
        self.assertEqual(said, "At the start, 2 failing. Round 1 did not help (2 still failing). I put it back.")
        self.assertEqual((self._read("ops.py"), self._read("fmt.py")), (test_fixes.OPS, test_fixes.FMT))
        leased = [record["capability"] for record in self.actor.runtime.audit.records
                  if str(record["approval"]).startswith("lease ")]
        self.assertEqual(leased, ["run_tests", "apply_change", "undo_change"])

    def test_reject_runs_nothing_and_opens_no_lease(self):
        self.actor.accept("fix the failing tests")
        self.assertEqual(self.actor.accept("reject"), "Rejected. Nothing ran.")
        self.assertEqual(self.actor.runtime.audit.records, [])
        self.assertIsNone(self.actor.approvals.lease)
        self.assertEqual(self.model.prompts, [])

    def test_stop_during_the_job_ends_it_and_its_lease_with_nothing_written(self):
        self.model.on_ask = lambda: self.actor.cancel.cancel()
        self.actor.accept("fix the failing tests")
        said = self.actor.accept("approve")
        self.assertTrue(said.startswith("At the start, 2 failing. Round 1: no fix was proposed."), said)
        self.assertIsNone(self.actor.approvals.lease)
        self.assertEqual((self._read("ops.py"), self._read("fmt.py")), (test_fixes.OPS, test_fixes.FMT))

    def test_passing_tests_need_no_job(self):
        (self.root / "calc" / "ops.py").write_text("def add(a, b):\n    return a + b\n", encoding="utf-8")
        (self.root / "calc" / "fmt.py").write_text("def show(value):\n    return f\"result: {value}\"\n", encoding="utf-8")
        self.actor.accept("fix the tests")
        self.assertEqual(self.actor.accept("approve"), "The tests of calc already pass. I changed nothing.")
        self.assertEqual(self.model.prompts, [])


class SetupFileLoopTests(unittest.TestCase):
    def setUp(self):
        test_fixes.SetupFileTests.setUp(self)  # the failure is in the project's own conftest.py
        self.model = Answers([test_fixes.SETUP_FIX])
        self.actor.runtime.local_model = self.model

    def test_the_lease_never_applies_a_model_change_to_the_tests_setup(self):
        self.actor.accept("fix the failing tests")
        said = self.actor.accept("approve")
        self.assertFalse((self.root / "RAN").exists(), f"A leased apply ran the model's conftest.py: {said}")
        leased = [record["capability"] for record in self.actor.runtime.audit.records
                  if str(record["approval"]).startswith("lease ")]
        self.assertEqual(leased, ["run_tests"])
        self.assertEqual(said, "At the start, 1 failing. Round 1: no fix was proposed. The failures point to "
                               "conftest.py, part of how the project is built and tested, which I will not have the "
                               "model change. Fix it by hand, then say run the tests.")
        self.assertEqual(self.model.prompts, [])


class LeaseTests(unittest.TestCase):
    def setUp(self):
        self.now = [0.0]
        self.broker = Broker()

    def _granted(self, capability: str = "lease"):
        request = self.broker.ask("actor", capability=capability, arguments={"project": "calc"}, tier=2,
                                  summary="job", seconds=30, clock=lambda: self.now[0])
        self.assertEqual(self.broker.grant(request, "approve", capability, {"project": "calc"}, 2), "")
        return request

    def _open(self, uses: int = 2):
        return self.broker.open_lease(self._granted(), project="calc", capabilities=frozenset({"run_tests", "apply_change"}),
                                      uses=uses, seconds=60, clock=lambda: self.now[0])

    def test_a_lease_needs_its_own_granted_request_and_only_tier_two_steps(self):
        with self.assertRaises(ValueError):
            self.broker.open_lease(self._granted("close_window"), project="calc", capabilities=frozenset({"run_tests"}),
                                   uses=1, seconds=60)
        for capabilities in (frozenset({"send_message"}), frozenset({"submit_form"}), frozenset({"click_control"}), frozenset()):
            with self.subTest(capabilities=capabilities):
                with self.assertRaises(ValueError):
                    self.broker.open_lease(self._granted(), project="calc", capabilities=capabilities, uses=1, seconds=60)
        waiting = self.broker.ask("actor", capability="lease", arguments={}, tier=2, summary="job", seconds=30)
        with self.assertRaises(ValueError):
            self.broker.open_lease(waiting, project="calc", capabilities=frozenset({"run_tests"}), uses=1, seconds=60)

    def test_it_covers_only_its_project_its_steps_tier_two_and_its_uses(self):
        self._open(uses=2)
        self.assertEqual(self.broker.use_lease("run_tests", "voice-os", 2), "")
        self.assertEqual(self.broker.use_lease("undo_change", "calc", 2), "")
        self.assertEqual(self.broker.use_lease("apply_change", "calc", 3), "")
        self.assertTrue(self.broker.use_lease("run_tests", "calc", 2))
        self.assertTrue(self.broker.use_lease("apply_change", "calc", 2))
        self.assertEqual(self.broker.use_lease("run_tests", "calc", 2), "")
        self.assertIsNone(self.broker.lease)

    def test_time_and_stop_end_it(self):
        self._open()
        self.now[0] = 61
        self.assertEqual(self.broker.use_lease("run_tests", "calc", 2), "")
        self._open()
        self.broker.cancel()
        self.assertIsNone(self.broker.lease)
        self.assertIn("lease_stopped", [line["event"] for line in self.broker.history])


class QuestionTests(unittest.TestCase):
    """B6 (panel B, E6): the fix-the-tests question says what is true: a model writes the fix, it is applied unseen, and
    the tests run that code on this computer as the person; it keeps every promise that holds."""

    def test_the_question_says_model_written_code_runs_unseen(self):
        said = autofix.question("calc")
        # Old: "I will not commit, push, install, or change anything outside calc", which the code run by the tests
        # does not keep.
        self.assertNotIn("change anything outside", said)
        # Review r1 S7 (E10): only the changes Voice OS makes can be undone, not what the tests' code did.
        self.assertNotIn("and every change can be undone.", said)
        for words in ("I will work on calc by myself: run its tests, have a model write a fix for what fails, apply it "
                      "without showing it to you first, and run the tests again",
                      f"for up to {autofix.MAX_ROUNDS} rounds or {int(autofix.MAX_SECONDS // 60)} minutes",
                      "The tests run that changed code on this computer as you, so it can do what you can.",
                      "I change only files in calc, and I will not commit, push, or install.",
                      "A round that does not help is undone, and every change I make can be undone.",
                      "Say approve to let me, or reject."):
            self.assertIn(words, said)

    def test_the_actor_asks_that_question_before_anything_runs(self):
        test_fixes.FixTests.setUp(self)  # the calculator project, approved, open in VS Code
        self.actor.runtime.local_model = Answers([FIX_OPS])
        self.assertEqual(self.actor.accept("fix the failing tests"), autofix.question("calc"))
        self.assertEqual(self.actor.runtime.audit.records, [])


if __name__ == "__main__":
    unittest.main()
