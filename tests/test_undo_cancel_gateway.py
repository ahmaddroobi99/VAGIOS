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

import contextlib
import unittest
from dataclasses import replace
from unittest import mock

from tests.test_authgate import _folder
from tests.test_revision import setup
from tests.test_schedules import Scheduled, _book
from voice_os import authgate, authz
from tests.grants import with_grant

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
                actor.writer.recovery = replace(actor.writer.recovery, decision_id=named)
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
        # Fix round 1 (the C2 review's M3): a first undo that changed nothing no longer spends the derivation (see
        # UndoFixTests); one that began changing the draft does, and says BC-9's words again.
        for case in ("unrecorded", "revoked"):
            with self.subTest(case=case):
                desk, wid, actor, _original = _revised(self)
                revised = desk.body[wid]
                expected = NO_LONGER
                if case == "unrecorded":
                    actor.gateway.effects.healthy = False
                    actor.gateway.effects.path = None
                    expected = authgate.UNRECORDED
                else:
                    actor.gateway.revoke(owner="writer")
                self.assertEqual(actor.accept("undo last action"), expected)
                self.assertEqual(desk.body[wid], revised)


BC9 = "The undo did not finish, so the draft may be partly changed. The original draft is on the clipboard: paste it " \
      "into Mousepad."
# Fix round 2 (the C2 re-check's N3; new words, for Ahmad): BC-9 said again after the clipboard changed.
CLIPBOARD_CHANGED = ("The undo did not finish, so the draft may be partly changed. I put the original draft on the "
                     "clipboard, but it holds something else now. Check Mousepad before retrying.")


def _approve_unverified(case: unittest.TestCase, actor, desk, wid: int, draft: str) -> str:
    """A second revision in the same session, approved, whose read-back differs; its decision id."""
    actor.writer.start(wid)
    desk.body[wid] = draft
    actor.accept("proofread that")
    copy = actor.writer._copy
    reads = {"n": 0}

    def differs_after_paste(window: int):
        reads["n"] += 1
        return copy(window) if reads["n"] == 1 else "x"

    with mock.patch.object(actor.writer, "_copy", side_effect=differs_after_paste):
        case.assertEqual(actor.accept("approve"), "I could not verify the replacement. Check the editor; do not retry "
                                                  "blindly.")
    return [event for event in actor.gateway.effects.events if event["capability"] == "replace_text"][-1][
        "correlation_id"]


class UndoFixTests(unittest.TestCase):
    """GATE-2 fix round 1, E7: the auth review's M-2 and the C2 review's H1 (the undo names the revision it restores),
    the C2 review's M3 (the derivation is spent only once the draft starts to change, so the original stays
    recoverable), the auth review's L-4 (BC-9's words again) and L-5 (the derivation reserved under its check)."""

    def test_after_a_second_revision_whose_read_back_differed_the_undo_names_that_one(self):
        desk, wid, actor, _first = _revised(self)
        first = [event for event in actor.gateway.effects.events if event["capability"] == "replace_text"][0][
            "correlation_id"]
        second = _approve_unverified(self, actor, desk, wid, "teh  cat . sat here")
        # Decided (P1b): the undo of an unverified replacement runs, derived from it, as before GATE-2 (b9c1201).
        self.assertEqual(actor.accept("undo last action"), "Restored the original draft.")
        self.assertEqual(desk.body[wid], "teh  cat . sat here")
        undo = [event for event in actor.gateway.effects.events if event["capability"] == "restore_text"]
        self.assertEqual(([event["approval"] for event in undo if event["event"] == "authorized"],
                          [event["recovers"] for event in undo if event["event"] == "rolled_back"]),
                         ([second], [second]))
        outcomes = authz.outcomes(actor.gateway.effects.events)[0]
        self.assertEqual((outcomes[first], outcomes[second]), ("verified", "rolled_back"))

    def test_a_stop_after_a_revision_leaves_nothing_to_derive_and_a_later_one_names_its_own(self):
        from voice_os.cancel import CancelToken

        desk, wid, actor, _first = _revised(self)
        actor.halt()
        actor.use_cancel(CancelToken())
        actor.accept("undo last action")
        self.assertNotIn("authorized", [event["event"] for event in actor.gateway.effects.events
                                        if event["capability"] == "restore_text"])
        second = _approve_unverified(self, actor, desk, wid, "teh  cat . sat here")
        actor.accept("undo last action")
        derived = [event.get("approval") for event in actor.gateway.effects.events
                   if event["capability"] == "restore_text" and event["event"] == "authorized"]
        self.assertEqual(derived, [second])

    def test_an_undo_that_changed_nothing_gives_its_derivation_back(self):
        from voice_os.cancel import CancelToken

        for case in ("stale content", "window gone", "unrecorded", "stopped"):
            with self.subTest(case=case):
                desk, wid, actor, original = _revised(self)
                if case == "stale content":
                    with mock.patch.object(actor.writer, "_copy", return_value="not it"):
                        first = actor.accept("undo last action")
                elif case == "window gone":
                    with mock.patch.object(actor.writer, "_candidates", return_value=[]):
                        first = actor.accept("undo last action")
                elif case == "unrecorded":
                    real_sync = actor.gateway.effects._sync

                    def broken(_fd: int) -> None:
                        raise OSError("disk full")

                    actor.gateway.effects._sync = broken
                    first = actor.accept("undo last action")
                    actor.gateway.effects._sync = real_sync
                    actor.gateway.authorise(authz.AuthorisationRequest(
                        owner="runtime", capability="launch_application", tier=0, tier_source="code", arguments={},
                        summary="", seconds=15.0, read_only=False, dry_run=False))  # the log is healthy again
                else:
                    real_executing = actor.gateway.executing

                    def stop_then(grant, scope=None, *, stopped=None, real_executing=real_executing, actor=actor):
                        actor.writer.cancel.cancel()  # Stop arrives as the undo's attempted is written
                        return real_executing(grant, scope, stopped=stopped)

                    with mock.patch.object(actor.gateway, "executing", side_effect=stop_then):
                        first = actor.accept("undo last action")
                    actor.use_cancel(CancelToken())
                    actor.writer.cancel = actor.cancel
                self.assertNotEqual(first, "Restored the original draft.")
                self.assertNotEqual(desk.body[wid], original)
                self.assertEqual(actor.accept("undo last action"), "Restored the original draft.")
                self.assertEqual(desk.body[wid], original)

    def test_an_undo_that_began_and_did_not_finish_says_bc9_again_and_keeps_the_original(self):
        desk, wid, actor, original = _revised(self)
        copy = actor.writer._copy
        reads = {"n": 0}

        def wrong_after_paste(window: int):
            reads["n"] += 1
            return copy(window) if reads["n"] == 1 else "a half-pasted draft"

        with mock.patch.object(actor.writer, "_copy", side_effect=wrong_after_paste):
            self.assertEqual(actor.accept("undo last action"), BC9)
        self.assertEqual(desk.clipboard_text(), original)
        self.assertEqual(actor.accept("undo last action"), BC9)  # not "The draft is unchanged."
        self.assertEqual(_events(actor, "restore_text")[-2:], [("requested", "ok"), ("denied", "used")])

    def test_bc9_is_said_again_only_while_the_clipboard_still_holds_the_original(self):
        # Fix round 2 (the C2 re-check's N3): the person copied something since, so the repeated reply says so; the
        # clipboard is left as it is, and the original stays held (recovery).
        desk, wid, actor, original = _revised(self)
        copy = actor.writer._copy
        reads = {"n": 0}

        def wrong_after_paste(window: int):
            reads["n"] += 1
            return copy(window) if reads["n"] == 1 else "a half-pasted draft"

        with mock.patch.object(actor.writer, "_copy", side_effect=wrong_after_paste):
            self.assertEqual(actor.accept("undo last action"), BC9)
        desk.set_clipboard_text("a link the person copied since")
        self.assertEqual(actor.accept("undo last action"), CLIPBOARD_CHANGED)
        self.assertEqual(desk.clipboard_text(), "a link the person copied since")
        self.assertEqual(actor.writer.recovery.original, original)
        desk.set_clipboard_text(original)
        self.assertEqual(actor.accept("undo last action"), BC9)

    def test_two_undos_derived_at_once_get_one_grant(self):
        desk, wid, actor, _original = _revised(self)
        gateway = actor.gateway
        revision = actor.writer.recovery
        made = authz.AuthorisationRequest(
            owner="writer", capability="restore_text", tier=authz.owner_tier("writer", "restore_text"),
            tier_source="code", arguments={"window": str(revision.window_id)}, summary="restore", seconds=15.0,
            read_only=False, dry_run=False, undoes_action=revision.decision_id)
        second: list[object] = []
        real_write = gateway._grant_write

        def write(event: str, grant: object, reason: str, **kw: object) -> object:
            result = real_write(event, grant, reason, **kw)  # type: ignore[arg-type]
            if event == "authorized" and not second:
                second.append(gateway.authorise(made))  # a second undo decided while the first's grant is written
            return result

        gateway._grant_write = write  # type: ignore[method-assign]
        first = gateway.authorise(made)
        self.assertIsNotNone(first.grant)
        self.assertEqual((second[0].grant, second[0].reason), (None, "used"))  # type: ignore[attr-defined]

    def _undo_request(self, actor):
        revision = actor.writer.recovery
        return authz.AuthorisationRequest(
            owner="writer", capability="restore_text", tier=authz.owner_tier("writer", "restore_text"),
            tier_source="code", arguments={"window": str(revision.window_id)}, summary="restore", seconds=15.0,
            read_only=False, dry_run=False, undoes_action=revision.decision_id)

    def test_spend_and_give_back_take_only_the_grant_itself(self):
        # Fix round 2 (the auth re-check's N-2): matched by identity, as every other use of a grant is.
        _desk, _wid, actor, _original = _revised(self)
        gateway, made = actor.gateway, self._undo_request(actor)
        first = gateway.authorise(made)
        assert first.grant is not None
        copy = replace(first.grant)
        gateway.give_back(copy)
        self.assertEqual(gateway.authorise(made).reason, "used")  # the live grant still holds the derivation
        gateway.spend(copy)
        gateway.give_back(first.grant)
        self.assertEqual(gateway.authorise(made).reason, "undo")  # given back by the grant itself, and never spent

    def test_a_derivation_whose_grant_could_not_be_issued_is_not_reserved_for_good(self):
        # Fix round 2 (the auth re-check's N-3): the reservation ends when no grant is issued, whatever the reason.
        _desk, _wid, actor, _original = _revised(self)
        gateway, made = actor.gateway, self._undo_request(actor)
        with mock.patch.object(gateway, "_issue", side_effect=RuntimeError("could not issue")):
            refused = gateway.authorise(made)
        self.assertIsNone(refused.grant)
        self.assertEqual(gateway.authorise(made).reason, "undo")

    def test_a_replacement_whose_paste_reported_a_failure_can_still_be_undone(self):
        # Fix round 2 (the auth re-check's N-6): the paste helper may hang after its ctrl+v and report a failure while
        # the text landed, so the replacement keeps the original; the undo still acts only on exactly the proposed text.
        desk, wid, actor = setup(effects=authgate.EffectLog(_folder(self) / authgate.EFFECTS_FILE))
        original = desk.body[wid]
        actor.accept("proofread that")
        deliver = actor.writer._deliver

        def landed_but_failed(window: int, text: str, *rest: object) -> bool:
            deliver(window, text, *rest)
            return False

        with mock.patch.object(actor.writer, "_deliver", side_effect=landed_but_failed):
            self.assertEqual(actor.accept("approve"), "Replacement did not finish. Check the editor before retrying.")
        self.assertNotEqual(desk.body[wid], original)
        self.assertEqual(actor.accept("undo last action"), "Restored the original draft.")
        self.assertEqual(desk.body[wid], original)

    def test_a_later_revision_whose_paste_left_nothing_keeps_the_earlier_one_s_original(self):
        # Fix round 3 (the auth re-check 2's R2-1): revision A was verified; B's paste reported a failure and pasted
        # nothing, so A's original stays held and "undo last action" restores it; with text typed since A, the undo
        # still refuses and the typed text stays.
        for typed in ("", " and a line typed since"):
            with self.subTest(typed=bool(typed)):
                desk, wid, actor, original = _revised(self)
                revised = desk.body[wid]
                actor.writer.start(wid)
                desk.body[wid] = revised + typed
                self.assertIn("approve", actor.accept("replace work with live"))  # revision B
                with mock.patch.object(actor.writer, "_deliver", return_value=False):  # focus lost before the paste
                    self.assertEqual(actor.accept("approve"),
                                     "Replacement did not finish. Check the editor before retrying.")
                self.assertEqual(desk.body[wid], revised + typed)
                if typed:
                    self.assertEqual(actor.accept("undo last action"),
                                     "The draft changed. Ask for a new preview; nothing was replaced.")
                    self.assertEqual(desk.body[wid], revised + typed)
                else:
                    self.assertEqual(actor.accept("undo last action"), "Restored the original draft.")
                    self.assertEqual(desk.body[wid], original)

    def test_focus_lost_before_the_later_paste_keeps_the_earlier_revision_s_original(self):
        # Fix round 4 (the auth re-check 3's R2-1 leftover): revision A was verified; while B is applied, focus moves to
        # another window after the select-all and before the paste, so no Ctrl+V is pressed and nothing lands. A's
        # original stays held: with Mousepad in front again, "undo last action" restores it.
        desk, wid, actor, original = _revised(self)
        revised = desk.body[wid]
        other = desk.add("firefox", "Other - Mozilla Firefox")
        actor.writer.start(wid)
        self.assertIn("approve", actor.accept("replace work with live"))  # revision B
        real_key, real_clip, real_active = desk.key, desk.set_clipboard_text, desk.active_window
        selected = {"all": False}

        def key(combo: str) -> None:
            real_key(combo)
            selected["all"] = combo == "ctrl+a"

        def clip(text: str) -> None:
            selected["all"] = False  # the read-back's own select-all, which a copy follows
            real_clip(text)

        def active() -> object:
            if selected["all"]:
                selected["all"] = False
                desk.focus(other)  # the person clicked another window after the select-all, before the paste
            return real_active()

        pastes = len(desk.pastes)
        with mock.patch.object(desk, "key", side_effect=key), \
                mock.patch.object(desk, "set_clipboard_text", side_effect=clip), \
                mock.patch.object(desk, "active_window", side_effect=active):
            self.assertEqual(actor.accept("approve"), "Replacement did not finish. Check the editor before retrying.")
        self.assertEqual((desk.body[wid], len(desk.pastes)), (revised, pastes))  # nothing was pasted
        desk.focus(wid)
        self.assertEqual(actor.accept("undo last action"), "Restored the original draft.")
        self.assertEqual(desk.body[wid], original)

    def test_an_undo_is_derived_only_from_the_writer_s_own_replacement(self):
        desk, wid, actor, _original = _revised(self)
        target = actor.writer.recovery.decision_id
        owner, _capability, rollback = actor.gateway._completed[target]
        actor.gateway._completed[target] = (owner, "another_action", rollback)  # the same rollback, another action
        self.assertEqual(actor.accept("undo last action"), NO_LONGER)
        self.assertEqual(_events(actor, "restore_text"), [("requested", "ok"), ("denied", "changed")])


def _reporting(desk, lose_focus_to=None):
    """``desk`` (tests/test_revision's editor) given the real Desktop's paste contract (GATE-3 step 0, the auth
    re-check 4's N4-1): ``paste`` checks its guard after the clipboard holds the text and just before Ctrl+V, and says
    "not_attempted" when it refuses (no Ctrl+V); ``paste_text(text, guard=…)`` is the bool the writer read before.
    With ``lose_focus_to``, focus moves to that window inside the helper, after the clipboard write and before the
    guard (the reviewer's case 2b)."""
    plain = desk.paste_text

    def guarded(text, guard=None):
        if lose_focus_to is not None:
            desk.focus(lose_focus_to)
        if guard is not None and not guard():
            return False
        return plain(text)

    def paste(text, *, guard=None):
        if lose_focus_to is not None:
            desk.focus(lose_focus_to)
        if guard is not None and not guard():
            return "not_attempted"
        return "pasted" if plain(text) else "failed"

    stack = contextlib.ExitStack()
    stack.enter_context(mock.patch.object(desk, "paste_text", guarded))
    stack.enter_context(mock.patch.object(desk, "paste", paste, create=True))
    stack.enter_context(mock.patch("voice_os.writing.Desktop", type(desk)))
    return stack


class PasteAttemptTests(unittest.TestCase):
    """GATE-3 step 0: the auth re-check 4's N4-1 (a focus loss inside the paste helper, before its Ctrl+V, read as
    "may have landed") and N4-2 (an undo whose paste was never attempted spent its derivation)."""

    @with_grant("type")
    def test_the_desktop_says_whether_its_paste_was_attempted(self):
        from tests.test_readiness import _xclip
        from voice_os.desktop import Desktop

        desk = Desktop()
        for case, expected in (("pasted", "pasted"), ("guard refused", "not_attempted"),
                               ("clipboard unreadable", "not_attempted"), ("clipboard write failed", "not_attempted"),
                               ("key failed", "failed")):
            with self.subTest(case=case):
                answer = _xclip()

                def run(args, case=case, answer=answer, **kwargs):
                    if case == "clipboard write failed" and kwargs.get("input") == b"new words":
                        raise OSError("xclip failed")
                    return answer(args, **kwargs)

                key = mock.Mock(side_effect=OSError("no focus") if case == "key failed" else None)
                with mock.patch("voice_os.desktop.subprocess.run", side_effect=run), \
                        mock.patch.object(desk, "key", key), \
                        mock.patch.object(desk, "save_clipboard",
                                          return_value=None if case == "clipboard unreadable" else ("text", b"old")):
                    refused = case == "guard refused"
                    self.assertEqual(desk.paste("new words", guard=lambda refused=refused: not refused), expected)
                    self.assertEqual(key.called, expected != "not_attempted")  # no Ctrl+V unless attempted
                with mock.patch("voice_os.desktop.subprocess.run", side_effect=run), \
                        mock.patch.object(desk, "key", mock.Mock(side_effect=key.side_effect)), \
                        mock.patch.object(desk, "save_clipboard",
                                          return_value=None if case == "clipboard unreadable" else ("text", b"old")):
                    # paste_text keeps its bool for every other caller
                    self.assertIs(desk.paste_text("new words", guard=lambda refused=refused: not refused),
                                  expected == "pasted")

    def test_n4_1_focus_lost_inside_the_paste_helper_keeps_the_earlier_revision_s_original(self):
        desk, wid, actor, original = _revised(self)
        revised = desk.body[wid]
        other = desk.add("xfce4-terminal", "Terminal")
        actor.writer.start(wid)
        self.assertIn("approve", actor.accept("replace work with live"))  # revision B
        pastes = len(desk.pastes)
        with _reporting(desk, lose_focus_to=other):
            self.assertEqual(actor.accept("approve"), "Replacement did not finish. Check the editor before retrying.")
        self.assertEqual((desk.body[wid], len(desk.pastes)), (revised, pastes))  # no Ctrl+V: nothing landed
        desk.focus(wid)
        self.assertEqual(actor.accept("undo last action"), "Restored the original draft.")
        self.assertEqual(desk.body[wid], original)

    def test_n4_2_an_undo_whose_paste_was_not_attempted_gives_its_derivation_back(self):
        desk, wid, actor, original = _revised(self)
        revised = desk.body[wid]
        other = desk.add("xfce4-terminal", "Terminal")
        clip = desk.clip
        with _reporting(desk, lose_focus_to=other):
            self.assertEqual(actor.accept("undo last action"), "The editor is not in focus.")
        self.assertEqual(desk.body[wid], revised)  # nothing was pasted
        self.assertEqual(desk.clip, clip)  # and no original put on the clipboard: nothing may be partly changed
        self.assertIsNone(actor.writer.unfinished)  # BC-9's words are not held to be said again
        desk.focus(wid)
        self.assertEqual(actor.accept("undo last action"), "Restored the original draft.")  # derived again
        self.assertEqual(desk.body[wid], original)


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
        # Fix round 1 (the auth review's M-4, the C2 review's M1): what was proved follows "completed".
        self.assertEqual(events, ["requested", "authorized", "attempted", "completed", "verified"])

    def _rows(self, box: Scheduled) -> list[tuple[str, str, bool]]:
        return [(row["arguments"]["schedule"], row["outcome"], row["verified"]) for row in box.actor.runtime.audit.records
                if row["capability"] == "cancel_schedule"]

    def _decided_outcome(self, box: Scheduled) -> tuple[str, set[str]]:
        events = [event for event in box.actor.gateway.effects.events if event["capability"] == "cancel_schedules"]
        decision = events[-1]["correlation_id"]
        rows = {row["arguments"]["decision"] for row in box.actor.runtime.audit.records
                if row["capability"] == "cancel_schedule"}
        return authz.outcomes(box.actor.gateway.effects.events)[0][decision], rows - {decision}

    def test_every_schedule_asked_about_gets_a_row_with_its_outcome_and_the_decision_its_result(self):
        box = self._four()
        box.say("cancel all reminders")
        with mock.patch("voice_os.schedules.write_private", side_effect=OSError(28, "No space left on device")):
            box.say("approve")
        self.assertEqual(self._rows(box), [(number, "It was not cancelled.", False) for number in "1234"])
        # Fix round 2 (B2's D10): a write that raised ends "failed", never "completed" then "verification_failed".
        self.assertEqual(self._decided_outcome(box), ("failed", set()))

        box = self._four()
        box.say("cancel all reminders")
        box.actor.schedules.scheduler.book.remove(["1", "2", "3", "4"])  # every one gone before the approve
        self.assertEqual(box.say("approve"), "Cancelled 0 of 4 schedules; I could not cancel schedule 1, 2, 3, 4: they "
                                             "were no longer kept.")
        self.assertEqual(self._rows(box), [(number, "It was no longer kept.", False) for number in "1234"])
        self.assertEqual(self._decided_outcome(box), ("verification_failed", set()))

        box = self._four()
        box.say("cancel all reminders")
        box.actor.schedules.scheduler.book.remove(["2"])
        box.say("approve")
        self.assertEqual(self._rows(box), [("1", "Cancelled.", True), ("2", "It was no longer kept.", False),
                                           ("3", "Cancelled.", True), ("4", "Cancelled.", True)])
        self.assertEqual(self._decided_outcome(box), ("verified", set()))

    def test_two_single_cancels_at_the_same_moment_cancel_once(self):
        # Fix round 3 (the auth re-check 2's R2-2): the second cancel's match waits for the first's removal, so it finds
        # the schedule gone and says so; one reply says "Cancelled", one row is verified.
        import threading

        box = self._four()
        scheduler = box.actor.schedules.scheduler
        remove = scheduler.cancel
        entered, release = threading.Event(), threading.Event()

        def held(ids: list[str]) -> None:
            if not entered.is_set():
                entered.set()
                release.wait(5)  # the first cancel has matched, and has not removed yet
            remove(ids)

        replies: list[str] = []
        with mock.patch.object(scheduler, "cancel", side_effect=held):
            first = threading.Thread(target=lambda: replies.append(box.say("cancel schedule one")))
            first.start()
            self.assertTrue(entered.wait(5))
            second = threading.Thread(target=lambda: replies.append(box.say("cancel schedule one")))
            second.start()
            second.join(0.3)
            release.set()
            first.join(5)
            second.join(5)
        self.assertEqual(sum(reply.startswith("Cancelled schedule 1") for reply in replies), 1, replies)
        self.assertEqual([row for row in self._rows(box) if row[2]], [("1", "Cancelled.", True)])

    def test_cancel_all_and_a_single_cancel_at_the_same_moment_cancel_schedule_1_once(self):
        # Fix round 4 (the auth re-check 3's R2-2 leftover, its r3_bulk_race): "cancel all" matches and removes in one
        # hold of the book's lock, so the single cancel that comes while it removes finds schedule 1 gone.
        import threading

        box = self._four()
        box.say("cancel all reminders")
        scheduler = box.actor.schedules.scheduler
        remove = scheduler.cancel
        entered, release = threading.Event(), threading.Event()

        def held(ids: list[str]) -> None:
            if not entered.is_set():
                entered.set()
                release.wait(5)  # "cancel all" has matched its schedules and has not removed them yet
            remove(ids)

        said: dict[str, str] = {}
        with mock.patch.object(scheduler, "cancel", side_effect=held):
            bulk = threading.Thread(target=lambda: said.setdefault("all", box.say("approve")))
            bulk.start()
            self.assertTrue(entered.wait(5))
            single = threading.Thread(target=lambda: said.setdefault(
                "one", box.actor.schedules._cancel(scheduler, "number", "1")))
            single.start()
            single.join(0.3)
            release.set()
            bulk.join(5)
            single.join(5)
        self.assertEqual(said["all"], "Cancelled 4 schedules.")
        self.assertFalse(said["one"].startswith("Cancelled"), said["one"])
        self.assertEqual([row for row in self._rows(box) if row[0] == "1" and row[2]], [("1", "Cancelled.", True)])

    def test_stop_after_approve_but_before_the_write_cancels_nothing_and_is_recorded_cancelled(self):
        # Fix round 2 (B2's D11): Stop is honoured as late as is safe, just before the file is written.
        box = self._four()
        box.say("cancel all reminders")
        book = box.actor.schedules.scheduler.book
        kept = book.enabled

        def stopping() -> list[object]:
            box.actor.cancel.cancel()  # Stop, after the grant's attempted and before the write
            return kept()

        with mock.patch.object(book, "enabled", side_effect=stopping):
            said = box.say("approve")
        self.assertEqual(said, "Stopped.")
        self.assertEqual(len(_book(box.folder)), 4)
        self.assertEqual(self._rows(box), [])
        events = [event for event in box.actor.gateway.effects.events if event["capability"] == "cancel_schedules"]
        # Fix round 4 (the coordinator's N6 decision): the action said it did nothing, so the record says not_started.
        self.assertEqual([(event["event"], event["execution"]) for event in events][-2:],
                         [("attempted", "started"), ("cancelled", "not_started")])

    def _question_events(self, box: Scheduled, capability: str) -> tuple[list[tuple[str, str]], str]:
        """The last decision of ``capability``: its events with their execution, and how authz.outcomes reads it."""
        events = [event for event in box.actor.gateway.effects.events if event["capability"] == capability]
        decision = events[-1]["correlation_id"]
        mine = [(str(event["event"]), str(event["execution"])) for event in events
                if event["correlation_id"] == decision]
        outcomes, conflicts = authz.outcomes(box.actor.gateway.effects.events)
        self.assertEqual(conflicts.get(decision), None)
        return mine, outcomes[decision]

    def _stop_after_the_write(self, box: Scheduled) -> object:
        """Stop the moment the schedule file's write has landed (the token, as Stop's first part does)."""
        from voice_os import schedules

        write = schedules.write_private

        def landed(*args: object, **kwargs: object) -> object:
            result = write(*args, **kwargs)
            box.actor.cancel.cancel()
            return result

        return mock.patch("voice_os.schedules.write_private", side_effect=landed)

    def test_n6_on_a_question_s_action_cancel_all_and_making_a_schedule(self):
        # Fix round 5 (the C2 re-check 4's N10): the Outcome path of questions.answer, for "cancel all" and for making
        # a schedule. Stop before the write: cancelled, not_started, read "cancelled", nothing written. Stop after the
        # write landed: cancelled (returned), then the write's proof, read "verified", no conflict.
        ended = [("requested", ""), ("authorized", ""), ("attempted", "started")]
        box = self._four()
        box.say("cancel all reminders")
        book = box.actor.schedules.scheduler.book
        kept = book.enabled

        def stopping() -> list[object]:
            box.actor.cancel.cancel()  # Stop while it matches its schedules again, before the write
            return kept()

        with mock.patch.object(book, "enabled", side_effect=stopping):
            self.assertEqual(box.say("approve"), "Stopped.")
        self.assertEqual(len(_book(box.folder)), 4)
        self.assertEqual(self._question_events(box, "cancel_schedules"),
                         ([*ended, ("cancelled", "not_started")], "cancelled"))

        box = self._four()
        box.say("cancel all reminders")
        with self._stop_after_the_write(box):
            self.assertEqual(box.say("approve"), "Cancelled 4 schedules.")
        self.assertEqual(_book(box.folder), [])
        self.assertEqual(self._question_events(box, "cancel_schedules"),
                         ([*ended, ("cancelled", "returned"), ("verified", "returned")], "verified"))

        from voice_os.cancel import CancelToken

        box = Scheduled()
        box.say("remind me in twenty minutes to stretch")
        real = box.actor.gateway.executing

        def stop_first(grant: object, scope: object = None, *, stopped: object = None) -> object:
            box.actor.cancel.cancel()  # Stop while its attempted is written: nothing is written
            return real(grant, scope, stopped=stopped)  # type: ignore[arg-type]

        with mock.patch.object(box.actor.gateway, "executing", side_effect=stop_first):
            self.assertEqual(box.say("approve"), "Stopped.")
        self.assertFalse((box.folder / "schedules.json").exists())  # nothing written
        self.assertEqual(self._question_events(box, "create_schedule"),
                         ([*ended, ("cancelled", "not_started")], "cancelled"))

        box.actor.use_cancel(CancelToken())
        box.say("remind me in twenty minutes to stretch")
        with self._stop_after_the_write(box):
            self.assertTrue(box.say("approve").startswith("Scheduled. Schedule 1:"))
        self.assertEqual(len(_book(box.folder)), 1)
        self.assertEqual(self._question_events(box, "create_schedule"),
                         ([*ended, ("cancelled", "returned"), ("verified", "returned")], "verified"))

    def test_the_question_names_the_timers_its_approve_cancels_and_only_those(self):
        box = Scheduled()
        box.say("remind me in twenty minutes to stretch", "approve")
        box.say("set a timer for five minutes")
        asked = box.say("cancel all reminders")
        self.assertTrue(asked.endswith(", and 1 timer or reminder. Say approve to cancel them, or reject."), asked)
        box.say("set a timer for ten minutes")  # set after the question: not named, so not cancelled
        self.assertEqual(box.say("approve"), "Cancelled 1 schedule. Cancelled 1 timer or reminder.")
        self.assertEqual(len(box.actor.reminders.waiting), 1)
        box.actor.reminders.cancel_all()

    def test_making_a_schedule_records_what_was_proved(self):
        # Fix round 2 (the C2 re-check's M1 residual, B2's D10): read back, verified; written but not read back,
        # verification_failed; a write that raised, failed. The words are unchanged.
        from voice_os import schedules

        box = Scheduled()
        box.say("remind me in twenty minutes to stretch")
        self.assertTrue(box.say("approve").startswith("Scheduled. Schedule 1:"))
        box.say("remind me in thirty minutes to drink water")
        with mock.patch("voice_os.schedules.write_private", side_effect=OSError(28, "No space left on device")):
            self.assertEqual(box.say("approve"), "I could not save the schedule: No space left on device.")
        box.say("remind me in forty minutes to call home")
        lost = replace(schedules.CREATE, verify=lambda _path, ids: (False, f"schedules.json does not hold {ids[0]}"))
        with mock.patch("voice_os.schedules.CREATE", lost):
            self.assertEqual(box.say("approve"), "I could not confirm the schedule: schedules.json does not hold 2.")
        decisions: dict[str, list[str]] = {}
        for event in box.actor.gateway.effects.events:
            if event["capability"] == "create_schedule":
                decisions.setdefault(str(event["correlation_id"]), []).append(str(event["event"]))
        self.assertEqual([events[3:] for events in decisions.values()],
                         [["completed", "verified"], ["failed"], ["completed", "verification_failed"]])

    def test_read_only_and_dry_run_keep_their_words_and_the_gateway_records_the_refusal(self):
        # Fix round 1 (the auth review's M-3): the gateway decides and records each refusal; a dry run of "cancel all"
        # says what approve would cancel (a BC-10 variant).
        preview = ("This is a dry run, so I cancelled no schedule. It would cancel 4 schedules: schedule 1, remind you: "
                   "stretch, today at 2:52 PM; schedule 2, remind you: drink water, today at 2:52 PM; schedule 3, "
                   "remind you: call home, today at 2:52 PM; and 1 more.")
        for flags, phrase, words, pair in (
                ({"read_only": True}, "cancel all reminders", "Read only mode will not cancel schedules.",
                 "cancel_schedules"),
                ({"dry_run": True}, "cancel all reminders", preview, "cancel_schedules"),
                ({"read_only": True}, "cancel schedule two", "Read only mode will not cancel schedules.",
                 "cancel_schedule"),
                ({"dry_run": True}, "cancel schedule two", "This is a dry run, so I cancelled no schedule.",
                 "cancel_schedule")):
            with self.subTest(flags=flags, phrase=phrase):
                box = self._four()
                restricted = Scheduled(box.folder, **flags)
                self.assertEqual(restricted.say(phrase), words)
                self.assertEqual(len(_book(box.folder)), 4)
                self.assertEqual(_events(restricted.actor, pair), [("requested", "ok"), ("denied", next(iter(flags)))])


if __name__ == "__main__":
    unittest.main()
