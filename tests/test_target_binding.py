"""An approval is spent on the window it was asked for, or on nothing (REQ-P7-003).

"press enter", "save the file", "double click" and "close this window" name the window in use when they are asked.
When another window is in use by the time the approval comes, or the same window now shows something else, nothing
is pressed, clicked or closed, and Voice OS says why. Everything here runs on fake desktops.
"""

from __future__ import annotations

import unittest

from tests import test_keyactions
from tests.test_keyactions import FIREFOX, KeyDesk, _actor, _last
from tests.test_windows import WindowDesk, _windows
from voice_os import keyactions
from voice_os.cancel import CancelToken
from voice_os.registry import CAPABILITIES, validate

# The window a step is for, as parsed, before it is asked (voice_os.windows.UNBOUND). Written out, not imported, so
# this file also runs against the code before the binding and shows what it did.
UNBOUND = {"wid": "-", "class": "-", "title": "-"}
CODE = test_keyactions.CODE
MOUSEPAD = test_keyactions.MOUSEPAD
MAIL = "mail thunderbird"
CHAT = "ChatGPT — Mozilla Firefox"


def _to_front(desk: KeyDesk, wid: int) -> None:
    """The person switches to ``wid``: it becomes the window under the Voice OS panel."""
    desk.order.remove(wid)
    desk.order.insert(len(desk.order) - 1, wid)


class KeyTargetTests(test_keyactions.Shortcuts):
    def _desk(self) -> tuple[KeyDesk, int, int]:
        desk = KeyDesk()
        mail = desk.add(MAIL, "Inbox - Mozilla Thunderbird")
        chat = desk.add(FIREFOX, CHAT)
        desk.active = desk.panel
        return desk, chat, mail

    def test_enter_approved_after_another_window_came_into_use_is_not_pressed(self):
        desk, _chat, mail = self._desk()
        actor = _actor(desk)
        self.assertTrue(actor.accept("press enter").startswith("Say approve submit to press Enter"))
        _to_front(desk, mail)
        said = actor.accept("approve submit")
        self.assertEqual(desk.keys, [])
        self.assertEqual(said, f"The window titled {CHAT} is no longer the window in use, so I pressed nothing. "
                               "Say it again where you want it.")
        entry = _last(actor)
        self.assertEqual((entry["approval"], entry["verified"], entry["outcome"]), ("spoken", False, said))

    def test_save_approved_after_another_window_came_into_use_is_not_pressed(self):
        desk = KeyDesk()
        notes = desk.add(MOUSEPAD, "notes.txt - Mousepad")
        desk.add(CODE, "● parse.py - OS - Visual Studio Code")
        desk.active = desk.panel
        actor = _actor(desk)
        self.assertTrue(actor.accept("save the file").startswith("Say approve to press the keys for save"))
        _to_front(desk, notes)
        said = actor.accept("approve")
        self.assertEqual(desk.keys, [])
        self.assertIn("pressed nothing", said)

    def test_the_same_window_showing_another_page_is_not_the_window_that_was_asked_about(self):
        desk, chat, _mail = self._desk()
        actor = _actor(desk)
        actor.accept("press enter")
        # Another tab of the same Firefox window: the same X window, another page.
        desk.set_title(chat, "Inbox (3) - Gmail — Mozilla Firefox")
        said = actor.accept("approve submit")
        self.assertEqual(desk.keys, [])
        self.assertEqual(said, f"The window titled {CHAT} changed since you asked, so I did nothing. "
                               "Say the command again for the window you want.")
        self.assertFalse(_last(actor)["verified"])

    def test_the_approval_names_the_window_and_runs_there_when_nothing_changed(self):
        desk, chat, _mail = self._desk()
        actor = _actor(desk)
        self.assertEqual(actor.accept("press enter"),
                         f"Say approve submit to press Enter in the window titled {CHAT}.")
        # A notification count in the title comes and goes; it is still the same page.
        desk.set_title(chat, f"(1) {CHAT}")
        self.assertEqual(actor.accept("approve submit"), "Pressed Enter in Firefox.")
        self.assertEqual(desk.keys, [(chat, "Return")])
        entry = _last(actor)
        self.assertEqual((entry["arguments"]["wid"], entry["arguments"]["title"]), (str(chat), CHAT))

    def test_an_expired_approval_presses_nothing(self):
        desk, _chat, _mail = self._desk()
        actor = _actor(desk)
        now = {"t": 0.0}
        actor.runtime.clock = lambda: now["t"]
        actor.accept("press enter")
        now["t"] = 16.0
        self.assertEqual(actor.accept("approve submit"), "That approval expired.")
        self.assertEqual(desk.keys, [])

    def test_a_title_with_characters_the_argument_check_refuses_is_bound_without_them(self):
        desk = KeyDesk()
        wid = desk.add(FIREFOX, "Q&A | prices in $ ; `code` — Mozilla Firefox")
        desk.active = desk.panel
        actor = _actor(desk)
        self.assertEqual(actor.accept("press enter"),
                         "Say approve submit to press Enter in the window titled Q A prices in code — Mozilla Firefox.")
        self.assertEqual(actor.accept("approve submit"), "Pressed Enter in Firefox.")
        self.assertEqual(desk.keys, [(wid, "Return")])

    def test_a_step_that_reaches_its_run_unbound_presses_and_clicks_nothing(self):
        desk, _chat, _mail = self._desk()

        class Context:
            def __init__(self):
                self.notes, self.cancel, self.screen, self.desktop = {}, CancelToken(), None, desk

        ctx = Context()
        said = keyactions.run_press_keys({"keys": "Return", "times": "1", **UNBOUND}, ctx)
        self.assertEqual(said, "I did not note which window that was for, so I pressed nothing. Say it again.")
        said = keyactions.run_click_pointer({"button": "double", "mode": "word", **UNBOUND}, ctx)
        self.assertEqual(said, "I did not note which window that was for, so I did not click. Say it again.")
        self.assertEqual((desk.keys, desk.buttons, desk.activated), ([], [], []))

    def test_a_double_click_approved_after_another_window_came_into_use_is_not_done(self):
        desk, chat, mail = self._desk()
        desk.under, desk.here = chat, (130, 210)
        words = [test_keyactions._word("Inbox", 100, 200)]
        actor = _actor(desk, screen=test_keyactions.ControlScreen(words))
        self.assertTrue(actor.accept("double click").startswith("Say approve to double-click"))
        _to_front(desk, mail)
        desk.under = mail
        said = actor.accept("approve")
        self.assertEqual(desk.buttons, [])
        self.assertIn("did not click", said)


class BoundArgumentTests(unittest.TestCase):
    def test_bound_arguments_pass_the_argument_check_and_forged_or_partial_ones_do_not(self):
        named = {"wid": "102", "class": "navigator firefox", "title": CHAT}
        steps = {"press_keys": {"keys": "Return", "times": "1"}, "key_action": {"action": "save", "times": "1"},
                 "click_pointer": {"button": "double", "mode": "word"}, "close_window": {"window": "this"}}
        for name, arguments in steps.items():
            with self.subTest(capability=name):
                self.assertIsNone(validate(CAPABILITIES[name], {**arguments, **UNBOUND}))
                self.assertIsNone(validate(CAPABILITIES[name], {**arguments, **named}))
                for broken in ({**named, "wid": "-"}, {**named, "wid": "0x66"}, {**named, "title": "-"},
                               {**named, "class": "a\u0007b"}, {**named, "title": "x" * 201}):
                    self.assertIsNotNone(validate(CAPABILITIES[name], {**arguments, **broken}), broken)
                self.assertIsNotNone(validate(CAPABILITIES[name], arguments))


class CloseTargetTests(unittest.TestCase):
    def setUp(self):
        import voice_os.windows as windows

        self.addCleanup(setattr, windows, "CLOSE_SECONDS", windows.CLOSE_SECONDS)
        windows.CLOSE_SECONDS = 0.2

    def test_close_this_window_approved_after_another_window_came_into_use_closes_nothing(self):
        desk, actor = _windows()
        self.assertTrue(actor.accept("close this window").startswith("Say approve to close"))
        # VS Code comes into use while the approval waits.
        desk.order = [desk.wid, desk.code, desk.panel]
        said = actor.accept("approve")
        self.assertIn(desk.code, desk.stacking())
        self.assertIn(desk.wid, desk.stacking())
        self.assertIn("did not close", said)
        self.assertFalse(actor.runtime.audit.records[-1]["verified"])

    def test_close_an_app_approved_after_its_other_window_came_to_the_front_closes_nothing(self):
        desk, actor = _windows()
        self.assertTrue(actor.accept("close vs code").startswith("Say approve to close"))
        other = desk.add("code", "README.md - ClassroomOS - Visual Studio Code")
        desk.states[other] = set()
        desk.order = [desk.code, desk.wid, other, desk.panel]
        said = actor.accept("approve")
        self.assertIn(desk.code, desk.stacking())
        self.assertIn(other, desk.stacking())
        self.assertIn("did not close", said)

    def test_close_this_window_names_it_and_closes_it_when_nothing_changed(self):
        desk = WindowDesk()
        from tests.test_controls import _actor as control_actor

        actor = control_actor(desk)
        title = desk.title(desk.wid)
        self.assertEqual(actor.accept("close this window"), f"Say approve to close the window titled {title}.")
        self.assertEqual(actor.accept("approve"), "Closed the Firefox window.")
        self.assertNotIn(desk.wid, desk.stacking())
        self.assertIn(desk.code, desk.stacking())


TERMINAL = test_keyactions.TERMINAL
OURS = "Voice OS terminal"


class TerminalDesk(KeyDesk):
    """The keys desk with what closing needs: windows found by class, and a close that records and removes them."""

    def __init__(self) -> None:
        super().__init__()
        self.closed: list[int] = []

    def windows_by_class(self, cls):
        return [wid for wid, item in self.windows.items() if cls in item["cls"]]

    def close_window(self, wid):
        self.closed.append(wid)
        self.gone(wid)

    def gone(self, wid):
        """The window goes away, closed here or by the person."""
        self.order.remove(wid)
        del self.windows[wid]


class TerminalCloseTests(unittest.TestCase):
    """"close the terminal" closes only the terminal Voice OS opened, identified by its X id (REQ-P7-005)."""

    def setUp(self):
        import voice_os.windows as windows

        self.addCleanup(setattr, windows, "CLOSE_SECONDS", windows.CLOSE_SECONDS)
        windows.CLOSE_SECONDS = 0.2

    def _desk(self, *titles: str) -> tuple[TerminalDesk, list[int]]:
        """Terminals stacked in this order, the last one in front, under the Voice OS panel."""
        desk = TerminalDesk()
        wids = [desk.add(TERMINAL, title) for title in titles]
        desk.active = desk.panel
        return desk, wids

    # Each test says "approve" whatever was asked, and checks first which windows were closed: that is what the
    # person would lose.

    def test_the_terminal_voice_os_opened_is_closed_and_the_persons_own_terminal_in_front_is_not(self):
        desk, (ours, mine) = self._desk(OURS, "ahmad@acer: ~/Desktop/OS")
        actor = _actor(desk)
        asked = actor.accept("close the terminal")
        approved = actor.accept("approve")
        self.assertEqual(desk.closed, [ours])
        self.assertIn(mine, desk.stacking())
        self.assertEqual((asked, approved), (f"Say approve to close the window titled {OURS}.",
                                             "Closed the terminal window."))
        entry = _last(actor)
        self.assertEqual((entry["verified"], entry["arguments"]["wid"], entry["arguments"]["title"]),
                         (True, str(ours), OURS))

    def test_several_terminals_voice_os_opened_are_asked_about_and_none_is_closed(self):
        desk, (first, mine, second) = self._desk(OURS, "ahmad@acer: ~", OURS)
        actor = _actor(desk)
        asked = actor.accept("close the terminal")
        approved = actor.accept("approve")
        self.assertEqual(desk.closed, [])
        self.assertEqual((asked, approved),
                         ("2 terminals Voice OS opened are open, so I do not know which one you mean and did nothing. "
                          "Go to that one and say this window instead.", "There is nothing to approve."))
        # The person goes to the one they mean: that one, by its own id, is the only one closed.
        _to_front(desk, first)
        self.assertEqual(actor.accept("close this window"), f"Say approve to close the window titled {OURS}.")
        self.assertEqual(actor.accept("approve"), "Closed the terminal window.")
        self.assertEqual(desk.closed, [first])
        self.assertEqual([wid in desk.stacking() for wid in (mine, second)], [True, True])

    def test_with_no_terminal_voice_os_opened_the_persons_terminals_are_never_substituted(self):
        desk, mine = self._desk("ahmad@acer: ~", "claude ~/Desktop/OS")
        actor = _actor(desk)
        asked = actor.accept("close the terminal")
        approved = actor.accept("approve")
        self.assertEqual(desk.closed, [])
        self.assertEqual([wid in desk.stacking() for wid in mine], [True, True])
        self.assertEqual((asked, approved),
                         ("The terminal Voice OS opened is not open, so I did nothing. I never act on your own "
                          "terminals.", "There is nothing to approve."))

    def test_close_this_window_never_closes_a_terminal_voice_os_did_not_open(self):
        desk, (mine,) = self._desk("ahmad@acer: ~/Desktop/OS")
        actor = _actor(desk)
        asked = actor.accept("close this window")
        approved = actor.accept("approve")
        self.assertEqual(desk.closed, [])
        self.assertIn(mine, desk.stacking())
        self.assertEqual((asked, approved),
                         ("That is a terminal Voice OS did not open. Closing it ends the programs in it, so I leave it "
                          "open; close it yourself if you mean to.", "There is nothing to approve."))

    def test_the_terminal_is_checked_again_just_before_closing_and_another_is_never_closed_in_its_place(self):
        desk, (ours, mine) = self._desk(OURS, "ahmad@acer: ~")
        actor = _actor(desk)
        asked = actor.accept("close the terminal")
        # While the approval waits the person closes it and opens another: the same title, another window.
        desk.gone(ours)
        newer = desk.add(TERMINAL, OURS)
        approved = actor.accept("approve")
        self.assertEqual(desk.closed, [])
        self.assertEqual([wid in desk.stacking() for wid in (newer, mine)], [True, True])
        self.assertEqual((asked, approved),
                         (f"Say approve to close the window titled {OURS}.",
                          f"The window titled {OURS} changed since you asked, so I did nothing. "
                          "Say the command again for the window you want."))
        self.assertFalse(_last(actor)["verified"])
        # And when the one asked about is gone with none in its place, nothing else is closed either.
        actor.accept("close the terminal")
        desk.gone(newer)
        approved = actor.accept("approve")
        self.assertEqual(desk.closed, [])
        self.assertIn(mine, desk.stacking())
        self.assertEqual(approved, f"The window titled {OURS} changed since you asked, so I did nothing. "
                                   "Say the command again for the window you want.")

if __name__ == "__main__":
    unittest.main()
