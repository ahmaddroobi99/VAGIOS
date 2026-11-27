"""Irreversible forgets ask first (I-8 of docs/gios/phase-c/C1_ACTION_REGISTRY.md §5.3; Ahmad's Q6, 2026-11-16:
"Require explicit authorization"): "forget that", "that is wrong", "clear this task context", "forget this project"
and "forget the context" say what they will forget and wait for "approve"; "reject" keeps everything; the approval
is bound to what was previewed, so a memory that changed while it waited is not forgotten on a stale "approve".
"discard the change" asks the same way, naming the proposed change, and discards that proposal or nothing.
"read the report" (I-7) keeps a length in the audit log, as the summaries it reads do.

The stand-in Firefox, home and state folder of tests.test_remember: no browser, desktop, network or real home folder.
"""

from __future__ import annotations

import dataclasses
import json
import unittest
from types import SimpleNamespace
from typing import Any

from tests import test_patches
from tests.grants import run_granted
from tests.test_remember import WIKI, MemoryTestCase
from voice_os.contextstore import OPENED_PAGE
from voice_os.handsfree import direct
from voice_os.ptt import Actor
from voice_os.registry import CAPABILITIES, tier_for

PAGE = "the page Kalman filter - Wikipedia, at en.wikipedia.org"
KEPT_LOG = "The log of past actions is kept."
# Said, its capability, the preview, the question, and the reply after "approve": one remembered page, in the project
# "demo".
CASES = (
    ("forget that", "forget_last", f"I will forget {PAGE}.", "Say approve to Forget the last thing I remembered.",
     f"Forgotten: {PAGE}. {KEPT_LOG}"),
    ("that is wrong", "correct_wrong_memory", f"I will forget {PAGE}.",
     "Say approve to Correct the last thing I remembered.",
     f"Forgotten: {PAGE}. What should I remember instead? {KEPT_LOG}"),
    ("clear this task context", "clear_task_context", f"I will forget 1 thing I remembered for this task: {PAGE}.",
     "Say approve to Forget what I remembered for this task.",
     f"Cleared what I remembered for this task: {PAGE}. {KEPT_LOG}"),
    ("forget this project", "forget_project_context",
     f"I will forget 1 thing I remember for the project demo: {PAGE}.",
     "Say approve to Forget what I remember for this project.", f"Forgotten for this project: {PAGE}. {KEPT_LOG}"),
    ("forget the context", "forget_context",
     "I will forget everything I keep about the work in hand: 1 remembered item, and this session's folder, file, "
     "options and likes.", "Say approve to Forget the task's context.",
     "Forgotten: the folder, file, options and likes I was keeping for this task, and the pages, summaries and files "
     f"I remembered. {KEPT_LOG}"),
)
CHANGED = "What I remember changed since I asked, so I forgot nothing. Say it again."
# The id of an approval question, as the effect log keeps it on the grant it gave.
APPROVAL_ID = r"\A[0-9a-f]{12}\Z"


class ForgetAsksTests(MemoryTestCase):
    def seeded(self, **mode: bool) -> Actor:
        """A fresh state folder with one remembered page of the project "demo", and an actor over it."""
        self.setUp()
        first = self.actor()
        first.runtime.notes["project"] = "demo"
        self.assertEqual(first.accept("open the second result"), f"Opened Kalman filter - Wikipedia, at {WIKI}.")
        self.assertIn(WIKI.encode(), self.raw())
        if not mode:
            return first
        actor = self.actor(**mode)
        actor.runtime.notes["project"] = "demo"
        return actor

    def events(self, actor: Actor, capability: str) -> list[dict[str, Any]]:
        return [dict(event) for event in actor.gateway.effects.events if event.get("capability") == capability]

    def test_each_forget_previews_what_goes_and_waits_for_approve(self):
        for phrase, name, preview, question, reply in CASES:
            with self.subTest(phrase=phrase):
                actor = self.seeded()
                self.assertEqual(tier_for(name, {}, CAPABILITIES), 2)
                self.assertEqual(actor.accept(phrase), f"{preview} {question}")
                # Nothing is deleted before "approve": not in the session, not in the file.
                self.assertIn(WIKI.encode(), self.raw())
                self.assertIn(OPENED_PAGE, actor.runtime.notes)
                self.assertIn("page", actor.memory.entries)
                pending = actor.runtime.audit.records[-1]
                self.assertEqual((pending["capability"], pending["tier"], pending["approval"], pending["verified"]),
                                 (name, 2, "pending", False))
                # The audit row of the question keeps no remembered word, only the preview's length.
                self.assertNotIn("Kalman", json.dumps(pending))
                self.assertEqual([event["event"] for event in self.events(actor, name)], ["requested"])
                self.assertEqual(actor.accept("approve"), reply)
                self.assertNotIn(WIKI.encode(), self.raw())
                self.assertNotIn(b"Kalman filter - Wikipedia", self.raw())
                self.assertNotIn(OPENED_PAGE, actor.runtime.notes)
                done = actor.runtime.audit.records[-1]
                self.assertEqual((done["capability"], done["tier"], done["approval"], done["verified"]),
                                 (name, 2, "spoken", True))
                self.assertNotIn("Kalman", json.dumps(done))
                # The gateway's record: asked at tier 2, granted by the spoken approval, verified by its effect.
                events = self.events(actor, name)
                self.assertEqual([event["event"] for event in events],
                                 ["requested", "authorized", "attempted", "completed", "verified"])
                self.assertEqual((events[0]["tier"], events[0]["verdict"]), (2, "confirm"))
                # Its grant names the question that was approved (a step that asks nothing says "auto").
                self.assertRegex(events[1]["approval"], APPROVAL_ID)
                self.assertEqual(events[-1]["verify_level"], "effect")

    def test_reject_keeps_everything(self):
        for phrase, name, _preview, question, _reply in CASES:
            with self.subTest(phrase=phrase):
                actor = self.seeded()
                before = actor.memory.stored()
                self.assertTrue(actor.accept(phrase).endswith(question))
                self.assertEqual(actor.accept("reject"), "Rejected.")
                self.assertEqual(actor.memory.stored(), before)
                self.assertIn(WIKI.encode(), self.raw())
                self.assertIn(OPENED_PAGE, actor.runtime.notes)
                # The question is over: a later "approve" finds nothing, and the page is still there after a restart.
                self.assertEqual(actor.accept("approve"), "There is nothing to approve.")
                self.assertEqual([event["event"] for event in self.events(actor, name)], ["requested", "denied"])
                again = self.actor()
                again.runtime.notes["project"] = "demo"
                self.assertIn(PAGE, again.accept("what do you remember"))

    def test_the_grant_does_not_survive_a_changed_memory(self):
        for phrase, name, _preview, question, _reply in CASES:
            # The memory changes while the question waits, as a late write of an earlier step changes it: once so
            # that the preview's words differ (another title), once so that they cannot (the same title at another
            # address on the same site).
            for what, page, refusal in (
                    ("words", {"title": "Particle filter - Wikipedia",
                               "url": "https://en.wikipedia.org/wiki/Particle_filter"},
                     "That approval is no longer valid, so I did not run it."),
                    ("address", {"title": "Kalman filter - Wikipedia",
                                 "url": "https://en.wikipedia.org/wiki/Extended_Kalman_filter"}, CHANGED)):
                if name == "forget_context":
                    # Its preview is a count, so its words do not differ either time: the forget itself refuses.
                    refusal = CHANGED
                with self.subTest(phrase=phrase, changed=what):
                    actor = self.seeded()
                    self.assertTrue(actor.accept(phrase).endswith(question))
                    actor.runtime.notes[OPENED_PAGE] = page
                    actor.memory.sync(actor.runtime.notes)
                    said = actor.accept("approve")
                    self.assertEqual(said, refusal)
                    # Nothing was forgotten on the stale approval: the changed page is still remembered and stored.
                    self.assertEqual(actor.runtime.notes[OPENED_PAGE], page)
                    self.assertIn(page["url"].encode(), self.raw())
                    self.assertFalse(actor.runtime.audit.records[-1]["verified"])
                    # Said again, it asks again, about the items as they are now; that approval forgets them.
                    self.assertTrue(actor.accept(phrase).endswith(question))
                    self.assertTrue(actor.accept("approve").startswith(("Forgotten", "Cleared")))
                    self.assertNotIn(page["url"].encode(), self.raw())

    def test_nothing_to_forget_asks_nothing(self):
        self.setUp()
        actor = self.actor()
        for phrase, reply in (
                ("forget that", "I remember nothing, so there is nothing to forget."),
                ("that is wrong", "I remember nothing, so there is nothing to forget."),
                ("clear this task context", "I remember nothing about this task, so there is nothing to clear."),
                ("forget this project", "I do not know which project is current, so nothing was forgotten.")):
            with self.subTest(phrase=phrase):
                self.assertEqual(actor.accept(phrase), reply)
                self.assertIsNone(actor.runtime.pending)
                self.assertEqual(actor.accept("approve"), "There is nothing to approve.")
        actor.runtime.notes["project"] = "demo"
        self.assertEqual(actor.accept("forget this project"),
                         "I remember nothing for this project, so there is nothing to forget.")
        self.assertIsNone(actor.runtime.pending)

    def test_a_private_item_is_named_by_its_label_only(self):
        # What the sanitizer refuses to keep (a summary with a password in it) stays in the session only, and no
        # reply says its words: the preview names it by what it is.
        self.setUp()
        actor = self.actor()
        actor.runtime.notes.update({"summary": "The page says the password is hunter2.",
                                    "summary_url": "https://example.org/secret"})
        actor.memory.sync(actor.runtime.notes)
        self.assertFalse(actor.memory.entries["summaries"].kept)
        for phrase, label in (("forget that", "the last page summary"),
                              ("clear this task context", "the page summaries")):
            with self.subTest(phrase=phrase):
                asked = actor.accept(phrase)
                self.assertIn(f"I will forget {label}." if phrase == "forget that" else f": {label}.", asked)
                self.assertNotIn("hunter2", asked)
                self.assertNotIn("example.org", asked)
                self.assertEqual(actor.accept("reject"), "Rejected.")
        asked = actor.accept("forget the context")
        self.assertNotIn("hunter2", asked)
        self.assertNotIn("hunter2", json.dumps(actor.runtime.audit.records))

    def test_a_forget_without_its_bound_digest_forgets_nothing(self):
        # The runtime binds the digest of what was previewed before it asks (the capability's bind); a run that
        # carries none, or another one, is refused by the forget itself.
        for _phrase, name, _preview, _question, _reply in CASES:
            for arguments in ({}, {"items": "0" * 16}):
                with self.subTest(capability=name, arguments=arguments):
                    actor = self.seeded()
                    ctx = SimpleNamespace(notes=actor.runtime.notes, memory=actor.memory)
                    self.assertEqual(run_granted(CAPABILITIES[name], dict(arguments), ctx), CHANGED)
                    self.assertIn(WIKI.encode(), self.raw())
                    self.assertIn(OPENED_PAGE, actor.runtime.notes)
        # And with the digest its binder gives, it runs.
        for _phrase, name, _preview, _question, reply in CASES:
            with self.subTest(capability=name, bound=True):
                actor = self.seeded()
                ctx = SimpleNamespace(notes=actor.runtime.notes, memory=actor.memory)
                arguments: dict[str, str] = {}
                self.assertEqual(CAPABILITIES[name].bind(arguments, ctx), "")
                self.assertRegex(arguments["items"], r"\A[0-9a-f]{16}\Z")
                self.assertEqual(run_granted(CAPABILITIES[name], arguments, ctx), reply)
                self.assertNotIn(WIKI.encode(), self.raw())

    def test_read_only_blocks_and_a_dry_run_previews_as_before(self):
        for phrase, _name, _preview, _question, _reply in CASES:
            with self.subTest(phrase=phrase, mode="read only"):
                actor = self.seeded(read_only=True)
                before = self.raw()
                said = actor.accept(phrase)
                self.assertTrue(said.startswith("Read only mode will not "), said)
                self.assertIsNone(actor.runtime.pending)
                self.assertEqual(self.raw(), before)
                self.assertEqual(actor.runtime.audit.records[-1]["approval"], "rejected")
            with self.subTest(phrase=phrase, mode="dry run"):
                actor = self.seeded(dry_run=True)
                before = self.raw()
                said = actor.accept(phrase)
                self.assertTrue(said.startswith("I would "), said)
                self.assertIsNone(actor.runtime.pending)
                self.assertEqual(self.raw(), before)

    def test_hands_free_still_needs_the_name(self):
        for phrase, _name, _preview, _question, _reply in CASES:
            with self.subTest(phrase=phrase):
                self.assertFalse(direct(phrase))


NOT_THAT_CHANGE = ("The proposed change is not the one I asked about, so I discarded nothing. Say discard the change "
                   "again.")


class DiscardAsksTests(unittest.TestCase):
    """"discard the change" names the proposed change and waits for "approve" (I-8; tier 2, it was tier 0), and the
    approval covers that proposal only. The scratch project and stand-in model of tests.test_patches."""

    setUp = test_patches.PatchTests.setUp
    QUESTION = ("I will discard the proposed change to app.py: 1 line added, 0 removed. No file was changed by it. "
                "Say approve to Discard the proposed code change.")

    def proposed(self) -> Any:
        said = self.actor.accept("propose a change to add a docstring to total")
        self.assertTrue(said.startswith("Proposed change to app.py: 1 line added, 0 removed."), said)
        return self.actor.runtime.notes["patch"]

    def history(self) -> list[str]:
        file = self.patches / "history.jsonl"
        return [json.loads(line)["event"] for line in file.read_text(encoding="utf-8").splitlines()]

    def test_discard_change_names_the_change_and_waits_for_approve(self):
        proposal = self.proposed()
        self.assertEqual(tier_for("discard_change", {}, CAPABILITIES), 2)
        self.assertEqual(self.actor.accept("discard the change"), self.QUESTION)
        # Nothing is dropped before "approve": the proposal is still the one held, and no history line says otherwise.
        self.assertIs(self.actor.runtime.notes["patch"], proposal)
        self.assertNotIn("discarded", self.history())
        pending = self.actor.runtime.audit.records[-1]
        self.assertEqual((pending["capability"], pending["tier"], pending["approval"], pending["verified"]),
                         ("discard_change", 2, "pending", False))
        # The approval is bound to that proposal, by its id.
        self.assertEqual(pending["arguments"], {"change": proposal.patch_id})
        self.assertEqual(self.actor.accept("approve"), "Discarded the proposed change to app.py. Nothing was changed.")
        self.assertNotIn("patch", self.actor.runtime.notes)
        self.assertEqual(self.history().count("discarded"), 1)
        done = self.actor.runtime.audit.records[-1]
        self.assertEqual((done["capability"], done["tier"], done["approval"], done["verified"]),
                         ("discard_change", 2, "spoken", True))
        events = [dict(event) for event in self.actor.gateway.effects.events
                  if event.get("capability") == "discard_change"]
        self.assertEqual([event["event"] for event in events],
                         ["requested", "authorized", "attempted", "completed", "verified"])
        self.assertEqual((events[0]["tier"], events[0]["verdict"]), (2, "confirm"))
        self.assertRegex(events[1]["approval"], APPROVAL_ID)

    def test_reject_keeps_the_proposal(self):
        proposal = self.proposed()
        self.assertEqual(self.actor.accept("discard the change"), self.QUESTION)
        self.assertEqual(self.actor.accept("reject"), "Rejected.")
        self.assertIs(self.actor.runtime.notes["patch"], proposal)
        self.assertNotIn("discarded", self.history())
        self.assertIn("added", self.actor.accept("show the change"))
        self.assertEqual(self.actor.accept("approve"), "There is nothing to approve.")

    def test_another_proposal_is_not_what_approve_discards(self):
        proposal = self.proposed()
        self.assertEqual(self.actor.accept("discard the change"), self.QUESTION)
        # Another proposal takes its place while the question waits (a late write of a slow step), with the same
        # file and counts, so the preview's words are the same: the discard itself refuses.
        other = dataclasses.replace(proposal, patch_id="0badc0de")
        self.actor.runtime.notes["patch"] = other
        self.assertEqual(self.actor.accept("approve"), NOT_THAT_CHANGE)
        self.assertIs(self.actor.runtime.notes["patch"], other)
        self.assertNotIn("discarded", self.history())
        self.assertFalse(self.actor.runtime.audit.records[-1]["verified"])
        # Said again, it asks about the proposal held now, and that approval discards it.
        self.assertEqual(self.actor.accept("discard the change"), self.QUESTION)
        self.assertEqual(self.actor.runtime.audit.records[-1]["arguments"], {"change": "0badc0de"})
        self.assertTrue(self.actor.accept("approve").startswith("Discarded the proposed change to app.py."))

    def test_nothing_to_discard_asks_nothing(self):
        self.assertEqual(self.actor.accept("discard the change"), "There is no proposed change.")
        self.assertIsNone(self.actor.runtime.pending)
        self.proposed()
        self.assertTrue(self.actor.accept("apply the change").startswith("Say approve to apply"))
        self.assertTrue(self.actor.accept("approve").startswith("Applied the change to app.py"))
        self.assertEqual(self.actor.accept("discard the change"), "The change is applied. Say undo the change first.")
        self.assertIsNone(self.actor.runtime.pending)

    def test_read_only_blocks_the_discard_and_a_dry_run_previews_it(self):
        proposal = self.proposed()
        for mode, said in (({"read_only": True}, "Read only mode will not discard the proposed code change."),
                           ({"dry_run": True}, "I would discard the proposed code change.")):
            with self.subTest(mode=mode):
                actor = test_patches._actor(self.desk, files=self.actor.runtime.files, local_model=self.model, **mode)
                actor.runtime.notes["patch"] = proposal
                self.assertEqual(actor.accept("discard the change"), said)
                self.assertIsNone(actor.runtime.pending)
                self.assertIs(actor.runtime.notes["patch"], proposal)
        self.assertNotIn("discarded", self.history())
        self.assertFalse(direct("discard the change"))


class PrivacyTests(unittest.TestCase):
    """I-7 of C1 §5.3: "read the report" says the page summaries that "summarize this page" made, and is as private as
    that command: its audit row keeps the reply's length, never its words. What is heard is unchanged."""

    def test_read_report_leaves_a_length_in_the_audit_log(self):
        self.assertTrue(CAPABILITIES["read_report"].private)
        actor = test_patches._actor(test_patches.Desk())
        actor.runtime.notes["reports"] = [("Install notes", "It explains how to install the program.",
                                           "https://example.org/install-notes", "")]
        said = actor.accept("read the report")
        self.assertEqual(said, "Report of 1 page. 1, Install notes: It explains how to install the program.")
        row = actor.runtime.audit.records[-1]
        self.assertEqual((row["capability"], row["verified"]), ("read_report", True))
        self.assertEqual(row["outcome"], f"Said {len(said)} characters; the words are not kept.")
        kept = json.dumps(actor.runtime.audit.records)
        for words in ("Install notes", "explains how to install", "example.org"):
            self.assertNotIn(words, kept)


if __name__ == "__main__":
    unittest.main()
