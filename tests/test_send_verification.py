"""Sending a dictated message: "Sent." only when a read-back after Enter shows it (REQ-P7-002).

Enter in a chat box or in a coding agent's box is tier 3 and is pressed once. Afterwards the box is read back. The
words still there mean it did not send. Nothing copied is how an empty box reads, and how a page too busy to take the
keys reads too, so the marker is pasted and must read back alone before "Sent." is said. When the box cannot be read
(another window took the keyboard, the desktop failed, the clipboard could not be read, the page showed nothing even
after the marker) the message may or may not have gone. That is said, recorded unverified, classed UNKNOWN (never
retried), and dictation ends so the same words are never sent by a second Enter.

The fakes are tests/test_dictation.py's: a box that takes keys, a clipboard, windows in a stacking order.
"""

from __future__ import annotations

import unittest

import json

from tests.test_dictation import AgentScreen, Box, Desk, TerminalDesk, _actor, _firefox, _proc
from voice_os.contracts import Outcome, classify
from voice_os.dictation import MARKER, window_in_use

FIREFOX = "navigator firefox_firefox"
CHATGPT = "https://chatgpt.com/c/68f1"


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


class BusyDesk(Desk):
    """A page still busy answering: it takes the Enter without sending, and the keys and pastes after it wait in a
    queue. With ``catch_up`` the page takes that queue, in order, when the marker is pasted; otherwise never within the
    waits, so every copy leaves the clipboard as it was, as an empty box does."""

    def __init__(self, *, catch_up: bool = False) -> None:
        super().__init__()
        self.catch_up = catch_up
        self.queue: list[str] | None = None

    def key(self, combo):
        if self.queue is not None:
            self.keys.append(combo)
            self.queue.append(combo)
            return
        super().key(combo)
        if combo == "Return":
            self.queue = []

    def paste_text(self, text, guard=None):
        if self.queue is None:
            return super().paste_text(text, guard)
        if guard is not None and not guard():
            return False
        if not self.catch_up:
            self.pastes.append(text)
            return True
        queued, self.queue = self.queue, None
        for combo in queued:
            Desk.key(self, combo)
            self.keys.pop()
        return super().paste_text(text, guard)


class NoClipboardDesk(Desk):
    """After Enter, the clipboard cannot be read (xclip -o fails, which desktop.clipboard_text returns as "")."""

    def clipboard_text(self):
        return "" if "Return" in self.keys else super().clipboard_text()


def _chat(desk: Desk, *, sends: bool, words: str = "hello there", others=()):
    """A ChatGPT page whose box empties on Enter (``sends``) or keeps the words, and an actor that has written.
    The browser add-on reports the page's address (voice_os.bridge.BridgeScreen.page_address)."""
    box = Box(chat=sends)
    desk.add(FIREFOX, "ChatGPT — Mozilla Firefox", [box, *others])
    desk.raise_(desk.add("python3 python3", "Voice OS"))
    actor = _actor(desk)
    actor.field.page_address = lambda _wid: CHATGPT
    # The waits after Enter do not need real time here.
    actor.field.sleep = lambda _seconds: None
    actor.accept("start dictation")
    actor.accept(words)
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
        desk = Desk()
        box, actor = _chat(desk, sends=True)
        actor.accept("send it")
        self.assertEqual(actor.accept("approve submit"), "Sent.")
        record = actor.runtime.audit.records[-1]
        self.assertEqual((record["verified"], record["evidence"]),
                         (True, "the box read back empty after Enter: the marker alone, then removed"))
        self.assertIs(classify(record), Outcome.SUCCEEDED)
        # The marker was pasted into the emptied box, read back alone and taken out again.
        self.assertEqual(desk.pastes[-1], MARKER)
        self.assertEqual((box.text, box.enters), ("", 1))
        self.assertFalse(actor.field.drafting)

    def test_a_page_too_busy_to_show_the_box_is_not_called_sent(self):
        # The Enter did not send (the page was still answering) and nothing pasted or copied after it landed in time:
        # a copy then leaves the clipboard as an empty box does. Before the fix that was "Sent.".
        desk = BusyDesk()
        box, actor = _chat(desk, sends=False)
        actor.accept("send it")
        said = actor.accept("approve submit")
        self.assertEqual(said, "I pressed Enter once, but the page showed me nothing in the box, not even my marker, so "
                               "I cannot confirm the message was sent. Check it before sending again. If [voice-os] "
                               "shows in the box, delete it. Dictation is off.")
        record = actor.runtime.audit.records[-1]
        self.assertEqual((record["capability"], record["verified"], record["evidence"]),
                         ("send_message", False, "no read-back after Enter"))
        self.assertIs(classify(record), Outcome.UNKNOWN)
        self.assertNotIn("Sent.", [item.get("outcome") for item in actor.runtime.audit.records])
        self.assertEqual((box.text, box.enters), ("Hello there", 1))
        self.assertFalse(actor.field.drafting)
        actor.accept("send it")
        actor.accept("approve submit")
        self.assertEqual(desk.keys.count("Return"), 1)

    def test_a_busy_page_that_catches_up_shows_the_words_were_not_sent(self):
        # The first read-back copied nothing; with the marker pasted, the page took its keys in order and the words
        # read back before the marker. It did not send: the marker goes, the words stay, and dictation stays on.
        desk = BusyDesk(catch_up=True)
        box, actor = _chat(desk, sends=False)
        actor.accept("send it")
        self.assertEqual(actor.accept("approve submit"), "That did not send. The words are still in the box.")
        record = actor.runtime.audit.records[-1]
        self.assertEqual((record["verified"], record["evidence"]), (False, "text still before the cursor"))
        self.assertIs(classify(record), Outcome.FAILED)
        self.assertEqual((box.text, box.enters), ("Hello there", 1))
        self.assertTrue(actor.field.drafting)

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


class EnterTargetProofTests(unittest.TestCase):
    """s1-enter-target-not-proved: right before the approved Enter, the dictated words are read back before the
    cursor (a page or VS Code), or the agent's whole box on the terminal screen must be exactly them."""

    def test_a_dialog_button_that_took_the_keyboard_gets_no_enter(self):
        desk = Desk()
        button = Box()
        box, actor = _chat(desk, sends=True, others=(button,))
        self.assertIn("approve submit", actor.accept("send it"))
        # A dialog's button now holds the keyboard; the window and its title are the same.
        desk.windows[window_in_use(desk).wid]["focus"] = 1
        said = actor.accept("approve submit")
        self.assertEqual((box.enters, button.enters), (0, 0))
        self.assertNotIn("Return", desk.keys)
        self.assertIn("did not press Enter", said)
        self.assertFalse(actor.runtime.audit.records[-1]["verified"])

    def test_vscode_without_accessibility_proves_the_agent_box_before_enter(self):
        desk = Desk()
        agent_box, terminal = Box(chat=True), Box("ahmad@acer:~/Desktop/OS$ ")
        wid = desk.add("com.microsoft.vscode com.microsoft.vscode", "Claude Code - OS - Visual Studio Code",
                       [agent_box, terminal])
        desk.raise_(desk.add("python3 python3", "Voice OS"))
        # No code_focus: VS Code exposes no accessibility here, so its focused place reads "".
        actor = _actor(desk)
        actor.field.sleep = lambda _seconds: None
        self.assertTrue(actor.field.start_agent(window_in_use(desk), "Claude Code", vouched=True).verified)
        self.assertEqual(actor.accept("remove the build folder"), "Wrote that.")
        self.assertIn("approve submit", actor.accept("send it"))
        # The integrated terminal now has the cursor: Enter there would run its command line.
        desk.windows[wid]["focus"] = 1
        said = actor.accept("approve submit")
        self.assertEqual((agent_box.enters, terminal.enters), (0, 0))
        self.assertNotIn("Return", desk.keys)
        self.assertIn("did not press Enter", said)

    def test_the_agent_box_in_vscode_still_sends_when_the_words_read_back(self):
        desk = Desk()
        agent_box = Box(chat=True)
        desk.add("com.microsoft.vscode com.microsoft.vscode", "Claude Code - OS - Visual Studio Code", [agent_box])
        desk.raise_(desk.add("python3 python3", "Voice OS"))
        actor = _actor(desk)
        actor.field.sleep = lambda _seconds: None
        actor.field.start_agent(window_in_use(desk), "Claude Code", vouched=True)
        actor.accept("run the tests")
        actor.accept("send it")
        self.assertEqual(actor.accept("approve submit"), "Sent.")
        self.assertEqual(agent_box.enters, 1)

    def test_a_terminal_box_with_a_paste_marker_or_other_words_gets_no_enter(self):
        for box in ("[Pasted text #1 +3 lines] and push to main", "Drop the database, then run the tests",
                    # Review rework: a blank line, or a line that looks like the prompt, inside the box.
                    "Run the tests\n\n  and push to main", "Drop the database\n  > Run the tests",
                    "Drop the database\n❯ Run the tests"):
            with self.subTest(box=box):
                desk, actor = _agent(AgentScreen)
                self.assertIn("approve submit", actor.accept("send it"))
                # Edited by hand while the approval waited: the screen still ends with the words, or a paste marker.
                desk.screen.box = box
                said = actor.accept("approve submit")
                self.assertEqual(desk.keys.count("Return"), 0)
                self.assertEqual(desk.screen.sent, [])
                self.assertIn("did not press Enter", said)

    def test_a_codex_box_with_a_blank_line_and_more_words_gets_no_enter(self):
        desk, actor = _agent(AgentScreen)
        actor.field.abandon()
        desk.screen.text = lambda _wid: f"› {desk.screen.box}\n\n  ⏎ send   ⌃C quit\n"
        actor.field.proc = _proc({5000: ("zsh", 4242, 5000, 5100, ("zsh",)),
                                  5100: ("node", 5000, 5100, 5100, ("node", "/usr/lib/node_modules/@openai/codex/bin/codex.js"))})
        desk.screen.box = ""
        self.assertTrue(actor.accept("start dictation").startswith("Dictating to Codex"))
        self.assertEqual(actor.accept("run the tests"), "Wrote that.")
        actor.accept("send it")
        desk.screen.box = "Run the tests\n\nand push to main"
        self.assertIn("did not press Enter", actor.accept("approve submit"))
        self.assertEqual(desk.keys.count("Return"), 0)

    def test_another_field_that_ends_with_the_same_words_gets_no_enter(self):
        # Review rework: what preceded the dictation at its start is read back too, up to the field's start.
        for other_text in ("Hi. Hello there", "x Hello there"):
            with self.subTest(other=other_text):
                desk = Desk()
                other = Box(other_text)
                box, actor = _chat(desk, sends=True, others=(other,))
                actor.accept("send it")
                desk.windows[window_in_use(desk).wid]["focus"] = 1
                self.assertIn("did not press Enter", actor.accept("approve submit"))
                self.assertEqual((box.enters, other.enters), (0, 0))

    def test_words_after_text_already_in_the_box_still_send(self):
        desk = Desk()
        box = Box("Earlier line of mine that is rather long, then", chat=True)
        desk.add(FIREFOX, "ChatGPT — Mozilla Firefox", [box])
        desk.raise_(desk.add("python3 python3", "Voice OS"))
        actor = _actor(desk)
        actor.field.page_address = lambda _wid: CHATGPT
        actor.field.sleep = lambda _seconds: None
        actor.accept("start dictation")
        actor.accept("more words")
        actor.accept("send it")
        self.assertEqual(actor.accept("approve submit"), "Sent.")


class SendApprovalBindingTests(unittest.TestCase):
    """s2-send-approval-unbound-arguments: the ask names the words and the box, and its digest covers the words."""

    def test_the_ask_names_the_words_and_the_site_and_only_a_digest_is_kept(self):
        _box, actor = _chat(Desk(), sends=True, words="meet me at noon")
        said = actor.accept("send it")
        self.assertEqual(said, 'I will send "Meet me at noon" to chatgpt.com in Firefox. Say approve submit to send '
                               "the message in Firefox.")
        kept = json.dumps(list(actor.runtime.audit.records)) + json.dumps(list(actor.approvals.history))
        self.assertNotIn("noon", kept.casefold())

    def test_two_messages_have_two_digests(self):
        digests = set()
        for words in ("hello there", "delete my account"):
            _box, actor = _chat(Desk(), sends=True, words=words)
            actor.accept("send it")
            digests.add(actor.runtime.ticket.digest)
        self.assertEqual(len(digests), 2)

    def test_an_undo_while_the_approval_waits_voids_it(self):
        box, actor = _chat(Desk(), sends=True)
        actor.accept("how are you")
        self.assertIn("approve submit", actor.accept("send it"))
        actor.accept("undo last action")
        self.assertEqual(box.text, "Hello there")
        said = actor.accept("approve submit")
        self.assertEqual(said, "That approval is no longer valid, so I did not run it.")
        self.assertEqual(box.enters, 0)
        self.assertNotIn("Return", actor.field.desktop.keys)


class FieldEditProofTests(unittest.TestCase):
    """s2-clear-field-no-selection-proof: Ctrl+A and BackSpace only after the field is proved."""

    def _moved(self):
        desk = Desk()
        name, draft = Box(), Box("My long draft of a complaint")
        wid = desk.add(FIREFOX, "Contact us — Mozilla Firefox", [name, draft])
        desk.raise_(desk.add("python3 python3", "Voice OS"))
        actor = _actor(desk)
        actor.accept("start dictation")
        actor.accept("ada")
        # A click put the cursor in the other field; the page and its title are the same.
        desk.windows[wid]["focus"] = 1
        return desk, name, draft, actor

    def test_with_nothing_dictated_a_field_moved_to_is_left_alone(self):
        # Review rework: the field is bound at the start of dictation by what was before the cursor then.
        for start_text in ("", "Ada"):
            for phrase in ("clear this field", "select all", "change this field to bob"):
                with self.subTest(start=start_text, phrase=phrase):
                    desk = Desk()
                    first, second = Box(start_text), Box("Long draft")
                    wid = desk.add(FIREFOX, "Contact — Mozilla Firefox", [first, second])
                    desk.raise_(desk.add("python3 python3", "Voice OS"))
                    actor = _actor(desk)
                    actor.accept("start dictation")
                    desk.windows[wid]["focus"] = 1
                    actor.accept(phrase)
                    self.assertEqual(second.text, "Long draft")
                    self.assertNotIn("ctrl+a", desk.keys)

    def test_with_nothing_dictated_the_field_dictation_began_in_still_clears(self):
        desk = Desk()
        first = Box("Ada")
        desk.add(FIREFOX, "Contact — Mozilla Firefox", [first])
        desk.raise_(desk.add("python3 python3", "Voice OS"))
        actor = _actor(desk)
        actor.accept("start dictation")
        self.assertEqual(actor.accept("clear this field"), "Cleared the field. Say undo to bring it back.")
        self.assertEqual(first.text, "")

    def test_clear_change_and_select_all_leave_a_field_moved_to_alone(self):
        for phrase in ("clear this field", "change this field to bob", "select all"):
            with self.subTest(phrase=phrase):
                desk, name, draft, actor = self._moved()
                said = actor.accept(phrase)
                if phrase == "select all":
                    actor.accept("bob")
                self.assertEqual(draft.text, "My long draft of a complaint")
                self.assertEqual(name.text, "Ada")
                self.assertNotIn("ctrl+a", desk.keys)
                self.assertIn("Dictation stopped", said)


class SendSiteTests(unittest.TestCase):
    """s3-can-send-by-page-title: Enter sends only on a chat site the browser add-on reports by its address."""

    def test_a_page_titled_with_claude_on_github_is_not_a_chat_box(self):
        desk, _wid, _panel, page = _firefox(title="Fix claude plugin - Pull Request #5 - GitHub — Mozilla Firefox",
                                            chat=True)
        actor = _actor(desk)
        actor.field.page_address = lambda _wid: "https://github.com/ahmad/os/pull/5"
        actor.accept("start dictation")
        actor.accept("looks good to me")
        said = actor.accept("send it")
        self.assertNotIn("approve submit", said)
        self.assertIsNone(actor.runtime.pending)
        self.assertEqual(page.enters, 0)

    def test_a_chat_site_needs_https(self):
        desk, _wid, _panel, page = _firefox(title="Claude — Mozilla Firefox", chat=True)
        actor = _actor(desk)
        actor.field.page_address = lambda _wid: "http://claude.ai/new"
        actor.accept("start dictation")
        actor.accept("hello")
        self.assertNotIn("approve submit", actor.accept("send it"))

    def test_the_kept_digest_is_keyed_so_short_words_cannot_be_looked_up(self):
        import hashlib

        _box, actor = _chat(Desk(), sends=True, words="yes")
        actor.accept("send it")
        kept = json.dumps(list(actor.runtime.audit.records))
        self.assertNotIn(hashlib.sha256(b"Yes").hexdigest()[:16], kept)
        self.assertNotIn(hashlib.sha256(b"yes").hexdigest()[:16], kept)

    def test_without_the_address_a_chatgpt_title_is_not_enough(self):
        desk, _wid, _panel, page = _firefox(title="ChatGPT — Mozilla Firefox", chat=True)
        actor = _actor(desk)
        actor.field.page_address = lambda _wid: None
        actor.accept("start dictation")
        actor.accept("hello")
        self.assertNotIn("approve submit", actor.accept("send it"))
        self.assertIsNone(actor.runtime.pending)


if __name__ == "__main__":
    unittest.main()
