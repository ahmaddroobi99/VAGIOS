"""Sending a dictated message: "Sent." only when a read-back after Enter shows it (REQ-P7-002).

Enter in a chat box or in a coding agent's box is tier 3 and is pressed once. Afterwards the box is read back.
Nothing before the cursor while the page kept the keyboard is how a sent box looks; the words still there mean it
did not send. When the box cannot be read at all (another window took the keyboard, the desktop failed, the
clipboard could not be read) the message may or may not have gone. That is said, recorded unverified, classed
UNKNOWN (never retried), and dictation ends so the same words are never sent by a second Enter.

The fakes are tests/test_dictation.py's: a box that takes keys, a clipboard, windows in a stacking order.
"""

from __future__ import annotations

import unittest

from tests.test_dictation import AgentScreen, Box, Desk, TerminalDesk, _actor, _proc
from voice_os.contracts import Outcome, classify


class DialogDesk(Desk):
    """Enter in the page brings up a window of its own, which takes the keyboard before the box is read."""

    def key(self, combo):
        super().key(combo)
        if combo == "Return":
            self.raise_(self.add("navigator firefox_firefox", "Leave page? — Mozilla Firefox", kind="dialog"))


class BrokenSelectDesk(Desk):
    """After Enter, selecting with Shift+Left fails (xdotool exits with an error)."""

    def key_repeat(self, combo, count):
        if "Return" in self.keys:
            raise OSError("xdotool failed")
        super().key_repeat(combo, count)


class NoClipboardDesk(Desk):
    """After Enter, the clipboard cannot be read (xclip -o fails, which desktop.clipboard_text returns as "")."""

    def clipboard_text(self):
        return "" if "Return" in self.keys else super().clipboard_text()


def _chat(desk: Desk, *, sends: bool):
    """A ChatGPT page whose box empties on Enter (``sends``) or keeps the words, and an actor that has written."""
    box = Box(chat=sends)
    desk.add("navigator firefox_firefox", "ChatGPT — Mozilla Firefox", [box])
    desk.raise_(desk.add("python3 python3", "Voice OS"))
    actor = _actor(desk)
    # The waits after Enter do not need real time here.
    actor.field.sleep = lambda _seconds: None
    actor.accept("start dictation")
    actor.accept("hello there")
    return box, actor


class UnreadBoxTests(unittest.TestCase):
    def test_a_box_that_cannot_be_read_back_after_enter_is_not_called_sent(self):
        cases = [
            (DialogDesk, "another window took the keyboard before I could read the box back"),
            (BrokenSelectDesk, "I could not read the box back"),
            (NoClipboardDesk, "I could not read the box back"),
        ]
        for desk_class, why in cases:
            with self.subTest(desk=desk_class.__name__):
                desk = desk_class()
                box, actor = _chat(desk, sends=False)
                self.assertIn("approve submit", actor.accept("send it"))
                said = actor.accept("approve submit")
                self.assertEqual(
                    said,
                    f"I pressed Enter once, but {why}, so I cannot confirm the message was sent. Check it before "
                    "sending again. Dictation is off.",
                )
                record = actor.runtime.audit.records[-1]
                self.assertEqual((record["capability"], record["verified"], record["evidence"]),
                                 ("send_message", False, "no read-back after Enter"))
                self.assertIs(classify(record), Outcome.UNKNOWN)
                # The words were in fact not sent, and Enter is never pressed again for them.
                self.assertEqual((box.text, box.enters), ("Hello there", 1))
                self.assertFalse(actor.field.drafting)
                actor.accept("send it")
                actor.accept("approve submit")
                self.assertEqual((box.enters, desk.keys.count("Return")), (1, 1))

    def test_an_emptied_box_with_the_page_in_front_is_sent(self):
        box, actor = _chat(Desk(), sends=True)
        actor.accept("send it")
        self.assertEqual(actor.accept("approve submit"), "Sent.")
        record = actor.runtime.audit.records[-1]
        self.assertEqual((record["verified"], record["evidence"]), (True, "nothing before the cursor after Enter"))
        self.assertIs(classify(record), Outcome.SUCCEEDED)
        self.assertEqual((box.text, box.enters), ("", 1))
        self.assertFalse(actor.field.drafting)

    def test_words_still_in_the_box_are_a_failure_not_an_unknown(self):
        box, actor = _chat(Desk(), sends=False)
        actor.accept("send it")
        self.assertEqual(actor.accept("approve submit"), "That did not send. The words are still in the box.")
        record = actor.runtime.audit.records[-1]
        self.assertEqual((record["verified"], record["evidence"]), (False, "text still before the cursor"))
        self.assertIs(classify(record), Outcome.FAILED)
        # Read back, so known not sent: dictation stays on and the person may send it again.
        self.assertTrue(actor.field.drafting)
        self.assertEqual(box.text, "Hello there")


class StalledScreen(AgentScreen):
    """An agent that has not taken the Enter yet: its screen stays as it was."""

    def key(self, combo):
        if combo != "Return":
            super().key(combo)


def _agent(screen_class):
    """Claude Code in Xfce Terminal (as tests/test_dictation.py sets it up) with words dictated into its box."""
    desk = TerminalDesk()
    desk.add("xfce4-terminal xfce4-terminal", "Terminal - ahmad@acer")
    desk.raise_(desk.add("python3 python3", "Voice OS"))
    desk.screen = screen_class(desk)
    actor = _actor(desk)
    actor.field.sleep = lambda _seconds: None
    actor.field.terminal_text = desk.screen.text
    actor.field.proc = _proc({5000: ("zsh", 4242, 5000, 5100, ("zsh",)), 5100: ("claude", 5000, 5100, 5100, ("claude",))})
    actor.accept("start dictation")
    actor.accept("run the tests")
    return desk, actor


class TerminalSendTests(unittest.TestCase):
    def test_an_enter_the_screen_does_not_show_is_unconfirmed_and_never_pressed_again(self):
        desk, actor = _agent(StalledScreen)
        actor.accept("send it")
        said = actor.accept("approve submit")
        self.assertEqual(said, "I pressed Enter once, but the screen did not change, so I cannot confirm Claude Code "
                               "got the message. Check the terminal before sending again. Dictation is off.")
        record = actor.runtime.audit.records[-1]
        self.assertEqual((record["verified"], record["evidence"]), (False, "screen unchanged after Enter"))
        self.assertIs(classify(record), Outcome.UNKNOWN)
        self.assertFalse(actor.field.drafting)
        actor.accept("send it")
        actor.accept("approve submit")
        self.assertEqual(desk.keys.count("Return"), 1)
        self.assertEqual(desk.screen.box, "Run the tests")

    def test_a_screen_that_cannot_be_read_after_enter_is_unconfirmed(self):
        desk, actor = _agent(AgentScreen)
        shown = desk.screen.text
        actor.field.terminal_text = lambda wid: None if "Return" in desk.keys else shown(wid)
        actor.accept("send it")
        said = actor.accept("approve submit")
        self.assertEqual(said, "I pressed Enter once, but I could not read the terminal back, so I cannot confirm "
                               "Claude Code got the message. Check the terminal before sending again. Dictation is off.")
        record = actor.runtime.audit.records[-1]
        self.assertEqual((record["verified"], record["evidence"]), (False, "no read-back after Enter"))
        self.assertIs(classify(record), Outcome.UNKNOWN)
        self.assertFalse(actor.field.drafting)

    def test_a_screen_that_changes_after_enter_is_sent(self):
        desk, actor = _agent(AgentScreen)
        actor.accept("send it")
        self.assertEqual(actor.accept("approve submit"), "Sent.")
        self.assertIs(classify(actor.runtime.audit.records[-1]), Outcome.SUCCEEDED)
        self.assertEqual(desk.screen.sent, ["Run the tests"])


if __name__ == "__main__":
    unittest.main()
