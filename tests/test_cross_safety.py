"""Safety scenarios that cross several parts of Voice OS (Phase 7 lead review, scenarios A-F).

Each test drives the actor the way a spoken session does and looks only at what can be observed: which programs
still run, which windows were closed, what was said and what the audit log records.
"""

from __future__ import annotations

import unittest

from tests import test_keyactions
from tests.test_keyactions import FIREFOX, MOUSEPAD, TERMINAL, _actor
from tests.test_target_binding import TerminalDesk, _to_front
from voice_os.contracts import Outcome, classify


class TargetsAcrossApprovalSaveAndTerminals(test_keyactions.Shortcuts):
    """B, D and E in one session (REQ-P7-003, 004, 005): no stale execution, no window closed, no false success."""

    def test_a_window_change_a_save_as_and_several_terminals_run_nothing_unintended_and_claim_no_success(self):
        import voice_os.windows as windows

        self.addCleanup(setattr, windows, "CLOSE_SECONDS", windows.CLOSE_SECONDS)
        windows.CLOSE_SECONDS = 0.2
        desk = TerminalDesk()
        terminals = [desk.add(TERMINAL, "Voice OS terminal"), desk.add(TERMINAL, "ahmad@acer: ~/Desktop/OS"),
                     desk.add(TERMINAL, "Voice OS terminal")]
        mail = desk.add("mail thunderbird", "Inbox - Mozilla Thunderbird")
        editor = desk.add(MOUSEPAD, "Untitled 1 - Mousepad")
        chat = desk.add(FIREFOX, "ChatGPT — Mozilla Firefox")
        desk.active = desk.panel
        actor = _actor(desk)

        # B: Enter is asked for ChatGPT; Thunderbird comes into use before "approve submit".
        self.assertTrue(actor.accept("press enter").startswith("Say approve submit"))
        _to_front(desk, mail)
        stale = actor.accept("approve submit")

        # D: Ctrl+S in an untitled Mousepad opens Save As instead of saving.
        _to_front(desk, editor)

        def save_as(combo):
            if combo == "ctrl+s":
                desk.active = desk.add("gtk-dialog gtk-dialog", "Save As")

        desk.on_key = save_as
        self.assertTrue(actor.accept("save the file").startswith("Say approve"))
        saved = actor.accept("approve")

        # E: two terminals Voice OS opened and the person's own: "close the terminal" asks which, closes none.
        desk.on_key = None
        _to_front(desk, chat)
        closing = actor.accept("close the terminal")
        late = actor.accept("approve")

        # What was done: one Ctrl+S, in Mousepad, and nothing else; no window closed; every terminal still open.
        self.assertEqual(desk.keys, [(editor, "ctrl+s")])
        self.assertEqual(desk.closed, [])
        self.assertTrue(all(wid in desk.stacking() for wid in terminals))
        # No false success: nothing the session ran is recorded as done.
        records = actor.runtime.audit.records
        self.assertEqual([record["capability"] for record in records if record["approval"] == "spoken"],
                         ["press_keys", "key_action"])
        self.assertTrue(all(classify(record) is not Outcome.SUCCEEDED for record in records), records)
        # And each is said plainly.
        self.assertEqual(stale, "The window titled ChatGPT — Mozilla Firefox is no longer the window in use, so I "
                                "pressed nothing. Say it again where you want it.")
        self.assertTrue(saved.startswith("Pressed Ctrl+S in Mousepad, but it did not save: a window opened instead, "
                                         "Save As."), saved)
        self.assertEqual((closing, late),
                         ("2 terminals Voice OS opened are open, so I do not know which one you mean and did nothing. "
                          "Go to that one and say this window instead.", "There is nothing to approve."))


if __name__ == "__main__":
    unittest.main()
