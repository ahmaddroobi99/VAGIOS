"""GATE-2 step 5: E7, the writer's undo (BC-9, conditionally approved), and E8, cancel all schedules (BC-10, Ahmad:
"Require confirmation").

E7: "undo that" after an approved revision needs no question only when all four hold, each tested failing here:
1. the previous operation is identified: the approved replace_text decision, named in the undo's ``recovers``;
2. the target is valid: the same editor holding exactly the approved revision;
3. restoration is reliable: the exact original is held and read back exactly, and a failure part way keeps it (on the
   clipboard) and is recorded ``rollback_failed``;
4. the undo is authorised: a single-use grant the gateway derives from that decision, inside ``executing``.
Otherwise nothing is replaced, with today's words.

E8: cancelling every schedule asks first, naming them; "approve" cancels each still kept in one atomic write, one audit
row each naming the decision; one gone since is said; a failed write changes nothing. One named schedule stays
unasked, a gateway decision of its own. Read-only and dry-run keep their words.

Fakes only: nothing runs on the desktop, temporary folders only.
"""

from __future__ import annotations

import unittest
from unittest import mock

from tests.test_authgate import _folder
from tests.test_revision import setup
from tests.test_schedules import Scheduled, _book
from voice_os import authgate, authz

NO_LONGER = "That approval is no longer valid. The draft is unchanged."


def _revised(case: unittest.TestCase):
    desk, wid, actor = setup(effects=authgate.EffectLog(_folder(case) / authgate.EFFECTS_FILE))
    original = desk.body[wid]
    actor.accept("proofread that")
    case.assertIn("Replaced", actor.accept("approve"))
    return desk, wid, actor, original


def _events(actor, capability: str) -> list[tuple[str, str]]:
    return [(str(event["event"]), str(event["reason"])) for event in actor.gateway.effects.events
            if event["capability"] == capability]


class UndoTests(unittest.TestCase):
    def test_all_four_hold_the_undo_runs_under_a_derived_grant_and_rolls_the_revision_back(self):
        desk, wid, actor, original = _revised(self)
        replaced = [event for event in actor.gateway.effects.events if event["capability"] == "replace_text"]
        approved = replaced[0]["correlation_id"]
        self.assertEqual(actor.accept("undo last action"), "Restored the original draft.")
        self.assertEqual(desk.body[wid], original)
        undo = [event for event in actor.gateway.effects.events if event["capability"] == "restore_text"]
        self.assertEqual([event["event"] for event in undo],
                         ["requested", "authorized", "attempted", "completed", "verified", "rolled_back"])
        self.assertEqual((undo[1]["reason"], undo[1]["approval"], undo[-1]["recovers"]), ("undo", approved, approved))
        self.assertEqual(authz.outcomes(actor.gateway.effects.events)[0][approved], "rolled_back")
        self.assertIsNone(actor.gateway.waiting())  # nothing was asked

    def test_1_an_undo_that_names_no_approved_decision_replaces_nothing(self):
        for named in ("", "0123456789abcdef"):
            with self.subTest(named=named):
                desk, wid, actor, _original = _revised(self)
                revised = desk.body[wid]
                actor.writer.recovered_from = named
                self.assertEqual(actor.accept("undo last action"), NO_LONGER)
                self.assertEqual(desk.body[wid], revised)
                self.assertEqual(_events(actor, "restore_text"), [("requested", "ok"), ("denied", "changed")])

    def test_2_a_draft_that_changed_since_the_revision_is_not_replaced(self):
        desk, wid, actor, _original = _revised(self)
        desk.body[wid] = "Something the person wrote since."
        self.assertEqual(actor.accept("undo last action"), "The draft changed. Ask for a new preview; nothing was "
                                                           "replaced.")
        self.assertEqual(desk.body[wid], "Something the person wrote since.")
        self.assertIn(("rollback_failed", "not_verified"), _events(actor, "restore_text"))

    def test_3_with_no_original_held_or_a_read_back_that_differs_the_original_is_kept(self):
        desk, wid, actor, original = _revised(self)
        actor.writer.recovery = None
        self.assertEqual(actor.accept("undo last action"), "There is no safe undo.")
        desk, wid, actor, original = _revised(self)
        copy = actor.writer._copy
        reads = {"n": 0}

        def wrong_after_paste(window: int):
            reads["n"] += 1
            return copy(window) if reads["n"] == 1 else "a half-pasted draft"

        with mock.patch.object(actor.writer, "_copy", side_effect=wrong_after_paste):
            said = actor.accept("undo last action")
        self.assertEqual(said, "The undo did not finish, so the draft may be partly changed. The original draft is on "
                               "the clipboard: paste it into Mousepad.")
        self.assertEqual(desk.clipboard_text(), original)
        self.assertIsNotNone(actor.writer.recovery)
        self.assertIn(("rollback_failed", "not_verified"), _events(actor, "restore_text"))

    def test_4_an_undo_whose_grant_cannot_be_derived_replaces_nothing(self):
        for case in ("derived once already", "unrecorded", "revoked"):
            with self.subTest(case=case):
                desk, wid, actor, _original = _revised(self)
                revised = desk.body[wid]
                expected = NO_LONGER
                if case == "derived once already":
                    with mock.patch.object(actor.writer, "_copy", return_value="not it"):
                        actor.accept("undo last action")  # a first undo that changed nothing used the grant
                elif case == "unrecorded":
                    actor.gateway.effects.healthy = False
                    actor.gateway.effects.path = None
                    expected = authgate.UNRECORDED
                else:
                    actor.gateway.revoke(owner="writer")
                self.assertEqual(actor.accept("undo last action"), expected)
                self.assertEqual(desk.body[wid], revised)


class CancelAllTests(unittest.TestCase):
    def _four(self) -> Scheduled:
        box = Scheduled()
        for words in ("stretch", "drink water", "call home", "stand up"):
            box.say(f"remind me in twenty minutes to {words}", "approve")
        return box

    def test_cancel_all_asks_first_naming_the_schedules_and_approve_cancels_each(self):
        box = self._four()
        asked = box.say("cancel all reminders")
        self.assertTrue(asked.startswith("That cancels 4 schedules: schedule 1, remind you: stretch"), asked)
        self.assertIn("; and 1 more. Say approve to cancel them, or reject.", asked)
        self.assertEqual(len(_book(box.folder)), 4)
        self.assertEqual(box.say("approve"), "Cancelled 4 schedules.")
        self.assertEqual(_book(box.folder), [])
        rows = [record for record in box.actor.runtime.audit.records if record["capability"] == "cancel_schedule"]
        decision = {event["correlation_id"] for event in box.actor.gateway.effects.events
                    if event["capability"] == "cancel_schedules"}
        self.assertEqual([row["arguments"]["schedule"] for row in rows], ["1", "2", "3", "4"])
        self.assertEqual({row["arguments"]["decision"] for row in rows}, decision)

    def test_reject_cancels_nothing_and_a_schedule_gone_since_is_said(self):
        box = self._four()
        box.say("cancel all reminders")
        self.assertEqual(box.say("reject"), "Rejected. Nothing ran.")
        self.assertEqual(len(_book(box.folder)), 4)
        box.say("cancel all reminders")
        box.actor.schedules.scheduler.book.remove(["2"])  # gone before the approve (a one-time schedule that ran)
        self.assertEqual(box.say("approve"), "Cancelled 3 of 4 schedules; I could not cancel schedule 2: it was no "
                                             "longer kept.")
        self.assertEqual(_book(box.folder), [])

    def test_a_failed_write_changes_nothing_the_store_being_written_in_one_step(self):
        box = self._four()
        box.say("cancel all reminders")
        with mock.patch("voice_os.schedules.write_private", side_effect=OSError(28, "No space left on device")):
            said = box.say("approve")
        self.assertEqual(said, "I could not change the schedules: No space left on device.")
        self.assertEqual(len(_book(box.folder)), 4)

    def test_one_named_schedule_is_cancelled_unasked_under_a_decision_of_its_own(self):
        box = self._four()
        self.assertTrue(box.say("cancel schedule two").startswith("Cancelled schedule 2"))
        events = [event["event"] for event in box.actor.gateway.effects.events
                  if event["capability"] == "cancel_schedule"]
        self.assertEqual(events, ["requested", "authorized", "attempted", "completed"])

    def test_read_only_and_dry_run_keep_their_words(self):
        for flags, words in (({"read_only": True}, "Read only mode will not cancel schedules."),
                             ({"dry_run": True}, "This is a dry run, so I cancelled no schedule.")):
            with self.subTest(flags=flags):
                box = self._four()
                restricted = Scheduled(box.folder, **flags)
                self.assertEqual(restricted.say("cancel all reminders"), words)
                self.assertEqual(len(_book(box.folder)), 4)


if __name__ == "__main__":
    unittest.main()
