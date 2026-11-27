"""F1 (2026-11-13): read-only and dry-run mode change nothing Voice OS keeps, whatever is said or approved.

The documented contract: in read-only mode the policy gate blocks every step above tier 0 (docs/ARCHITECTURE.md §10,
the tier table and the safety flowchart: "read-only mode, tier above 0 -> blocked"); a dry run "speaks the plan and does
not touch the desktop or the files" (README.md, Run) and "previews any step below tier 4 and runs nothing"
(docs/ARCHITECTURE.md §10).

Found: the actor's own questions (Actor._ask_confirm) were not checked against either mode, so "forget my task history"
then "approve submit" deleted the stored tasks in both; and the memory forgets ("forget that", "forget the context",
"forget this project", ...) are tier 0, so read-only mode ran them and deleted remembered context.

Fixed in one place each (voice_os.policy): an actor question is classed in policy.ACTOR_QUESTIONS, and one whose approve
acts by itself (or one the table does not know) is not asked in either mode; a capability that changes what Voice OS
keeps says so (the memory effect of Capability.effects), and policy.gate blocks it in read-only mode as it blocks a step above tier 0.

Task stores, context stores and homes are temporary; nothing touches the real desktop.
"""

from __future__ import annotations

import re
import tempfile
import unittest
from pathlib import Path

from tests.test_browse import BrowserDesk, BrowserScreen
from tests.test_controls import _actor
from tests.test_remember import WIKI, MemoryTestCase
from voice_os import policy
from voice_os.registry import CAPABILITIES

SOURCE = Path(__file__).resolve().parents[1] / "src" / "voice_os"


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

    def test_read_only_mode_keeps_stored_tasks_after_forget_and_approve_submit(self):
        actor, said = self._forget_then_approve(read_only=True)
        self.assertEqual(actor.tasks.count(), 1, f"read-only mode deleted stored tasks; replies: {said}")
        self.assertEqual(said[0], "I am in read-only mode, so I kept the 1 stored task. Nothing was deleted.")
        self.assertIsNone(actor.confirm_ticket)

    def test_dry_run_keeps_stored_tasks_after_forget_and_approve_submit(self):
        actor, said = self._forget_then_approve(dry_run=True)
        self.assertEqual(actor.tasks.count(), 1, f"a dry run deleted stored tasks; replies: {said}")
        self.assertEqual(said[0], "I would delete 1 stored task. This is a dry run, so nothing was deleted.")
        self.assertIsNone(actor.confirm_ticket)

    def test_ordinary_mode_still_deletes_after_approve_submit(self):
        # The control: the seeded store and the phrases are the ones that delete when no mode restricts them.
        actor, said = self._forget_then_approve()
        self.assertTrue(said[0].startswith("Say approve submit to delete 1 stored task"), said[0])
        self.assertEqual(said[1], "Deleted 1 stored tasks. The audit log is kept.")
        self.assertEqual(actor.tasks.count(), 0)


class ActorQuestionBackstop(unittest.TestCase):
    """Actor._ask_confirm itself: a question whose approve acts by itself is never asked in either mode."""

    def _ask(self, capability: str, **mode: bool) -> tuple[str, list[str], object]:
        ran: list[str] = []
        actor = _actor(BrowserDesk(["GitHub"]), **mode)
        asked = actor._ask_confirm("Say approve to go on, or reject.", lambda: ran.append("ran") or "Ran.", capability,
                                   {})
        return asked, ran, actor

    def test_effect_and_unknown_questions_are_refused_in_both_modes_and_nothing_runs(self):
        for capability in [*sorted(n for n, k in policy.ACTOR_QUESTIONS.items() if k == policy.EFFECT), "made_up"]:
            for mode, words in (({"read_only": True}, "read-only mode"), ({"dry_run": True}, "dry run")):
                with self.subTest(capability=capability, mode=mode):
                    asked, ran, actor = self._ask(capability, **mode)
                    self.assertIn(words, asked)
                    self.assertIsNone(actor.confirm_ticket)
                    self.assertEqual(actor.accept("approve"), "There is nothing to approve.")
                    self.assertEqual(ran, [])

    def test_delegated_questions_are_still_asked_in_both_modes(self):
        # Their steps go through Runtime.run_spec, whose gate blocks or previews each one.
        self.assertEqual(sorted(n for n, k in policy.ACTOR_QUESTIONS.items() if k == policy.DELEGATED),
                         ["resume_plan", "run_plan"])
        for capability in sorted(n for n, k in policy.ACTOR_QUESTIONS.items() if k == policy.DELEGATED):
            for mode in ({"read_only": True}, {"dry_run": True}):
                with self.subTest(capability=capability, mode=mode):
                    asked, ran, actor = self._ask(capability, **mode)
                    self.assertEqual(asked, "Say approve to go on, or reject.")
                    self.assertIsNotNone(actor.confirm_ticket)

    def test_ordinary_mode_asks_every_classed_question_and_refuses_an_unknown_one(self):
        for capability in policy.ACTOR_QUESTIONS:
            with self.subTest(capability=capability):
                asked, ran, actor = self._ask(capability)
                self.assertEqual(asked, "Say approve to go on, or reject.")
                # Each is asked at its owner-table tier (C1.3): forget_tasks at 3, as its one caller always asked it.
                words = "approve submit" if policy.owner_tier("actor", capability) == 3 else "approve"
                self.assertEqual(actor.accept(words), "Ran.")
                self.assertEqual(ran, ["ran"])
        # C1.3 (Ahmad, Q7): a question the owner table does not list is refused in ordinary mode too, unasked.
        asked, ran, actor = self._ask("made_up")
        self.assertEqual((asked, ran, actor.confirm_ticket), ("I cannot do that.", [], None))
        self.assertEqual(actor.accept("approve"), "There is nothing to approve.")

    def test_every_actor_question_in_the_source_is_classed(self):
        # A new question must be put in policy.ACTOR_QUESTIONS and voice_os.authz.OWNER_TIERS (else it is refused in
        # every mode, which is safe but would be a surprise). The capability is the third argument of each call, or a name it is given.
        asked = set()
        for path in SOURCE.glob("*.py"):
            text = path.read_text(encoding="utf-8")
            for call in re.finditer(r"(?:_ask_confirm\(|\bask\(f?\")", text):
                named = re.search(r'"([a-z_]+)",\s*\{', text[call.end():call.end() + 400])
                if named:
                    asked.add(named.group(1))
        # Named through a variable: the fix job's lease (ptt.Actor._offer_fix_loop) and sched.CREATE.name.
        self.assertIn('"lease", {"job": "fix the failing tests"', (SOURCE / "ptt.py").read_text(encoding="utf-8"))
        self.assertIn('CREATE = Action("create_schedule"', (SOURCE / "schedules.py").read_text(encoding="utf-8"))
        asked |= {"lease", "create_schedule"}
        self.assertTrue({"forget_tasks", "resume_task", "run_plan", "resume_plan", "rewrite_draft"} <= asked, asked)
        self.assertEqual(asked - set(policy.ACTOR_QUESTIONS), set())


class StoresClassification(unittest.TestCase):
    def test_gate_blocks_a_storing_tier_0_step_in_read_only_mode_only(self):
        self.assertEqual(policy.gate(0, read_only=True, dry_run=False, stores=True), "block")
        self.assertEqual(policy.gate(0, read_only=True, dry_run=False), "allow")
        self.assertEqual(policy.gate(0, read_only=False, dry_run=False, stores=True), "allow")
        self.assertEqual(policy.gate(0, read_only=False, dry_run=True, stores=True), "preview")
        self.assertEqual(policy.gate(0, read_only=True, dry_run=True, stores=True), "preview")

    def test_the_memory_forgets_and_corrections_are_the_storing_capabilities(self):
        self.assertEqual(sorted(name for name, cap in CAPABILITIES.items() if "memory" in cap.effects),
                         ["clear_task_context", "correct_remembered_place", "correct_wrong_memory", "forget_context",
                          "forget_last", "forget_project_context"])

    def test_every_tier_0_file_capability_is_classed(self):
        # method "file" at tier 0 is where a write of Voice OS's own state hides. discard_change drops a proposal
        # held in the session only (its history line is an append-only log, like the audit log).
        session_only = {"discard_change"}
        for name, cap in CAPABILITIES.items():
            if cap.tier == 0 and cap.method == "file":
                with self.subTest(name=name):
                    self.assertTrue("memory" in cap.effects or name in session_only, name)


class MemoryForgetsInRestrictedModes(MemoryTestCase):
    """The memory forgets (tier 2 since I-8; tier 0 when this was written): read-only mode blocks them (the memory
    effect, and now their tier), a dry run previews them, and ordinary mode asks before it forgets."""

    PHRASES = ("forget that", "that is wrong", "clear this task context", "forget the context", "forget this project",
               "use the documents folder")

    def _seeded(self) -> None:
        self.setUp()
        self.actor().accept("open the second result")
        self.assertIn(WIKI.encode(), self.raw())

    def test_read_only_mode_forgets_nothing(self):
        for phrase in self.PHRASES:
            with self.subTest(phrase=phrase):
                self._seeded()
                before = self.raw()
                actor = self.actor(read_only=True)
                said = actor.accept(phrase)
                self.assertTrue(said.startswith("Read only mode will not "), said)
                self.assertIn(WIKI.encode(), self.raw())
                self.assertEqual(before, self.raw())
                self.assertEqual(actor.runtime.audit.records[-1]["approval"], "rejected")

    def test_dry_run_forgets_nothing(self):
        for phrase in self.PHRASES:
            with self.subTest(phrase=phrase):
                self._seeded()
                before = self.raw()
                said = self.actor(dry_run=True).accept(phrase)
                self.assertTrue(said.startswith("I would "), said)
                self.assertEqual(before, self.raw())

    def test_read_only_mode_still_recalls(self):
        self._seeded()
        said = self.actor(read_only=True).accept("what do you remember")
        self.assertTrue(said.startswith("I remember, newest first: the page Kalman filter - Wikipedia"), said)

    def test_ordinary_mode_still_forgets(self):
        self._seeded()
        actor = self.actor()
        # It asks first (I-8): nothing is deleted before "approve", and the forget runs under the spoken approval.
        self.assertTrue(actor.accept("forget that").endswith("Say approve to Forget the last thing I remembered."))
        self.assertIn(WIKI.encode(), self.raw())
        asked = actor.runtime.audit.records[-1]
        self.assertEqual((asked["capability"], asked["tier"], asked["approval"]), ("forget_last", 2, "pending"))
        self.assertTrue(actor.accept("approve").startswith("Forgotten: "))
        self.assertNotIn(WIKI.encode(), self.raw())
        done = actor.runtime.audit.records[-1]
        self.assertEqual((done["capability"], done["tier"], done["approval"], done["verified"]),
                         ("forget_last", 2, "spoken", True))
        events = [event for event in actor.gateway.effects.events if event.get("capability") == "forget_last"]
        self.assertEqual([event["event"] for event in events],
                         ["requested", "authorized", "attempted", "completed", "verified"])
        self.assertEqual((events[0]["tier"], events[0]["verdict"]), (2, "confirm"))
        # The grant names the question that was approved (a step that asks nothing says "auto").
        self.assertRegex(events[1]["approval"], r"\A[0-9a-f]{12}\Z")


if __name__ == "__main__":
    unittest.main()
