"""Menus by keyboard: the program's own mnemonic, the menu seen to open, no Enter, modifiers released on Stop."""

from __future__ import annotations

import unittest
from unittest.mock import patch

from tests.test_clicks import ClickDesk
from tests.test_controls import _actor
from voice_os.contracts import Outcome, classify

MENU_WINDOW = 900


class MenuDesk(ClickDesk):
    """Alt+<letter> opens a menu window of the program; Right/Left swap it; Escape closes it."""

    def __init__(self, draws_inside: bool = False) -> None:
        super().__init__()
        self.draws_inside = draws_inside
        self.menu_x = 0
        self.released = 0

    def geometry(self, wid):
        return (self.menu_x, 30, 200, 300) if wid == MENU_WINDOW else (0, 0, 800, 600)

    def key(self, combo):
        super().key(combo)
        if self.draws_inside:
            if combo.startswith("alt+") or combo in {"Right", "Left"}:
                self.picture = bytes([200]) * 1024
            elif combo == "Escape":
                self.picture = bytes(1024)
            return
        if combo.startswith("alt+"):
            if self.open_popups:
                # Another menu of the bar opens in place of the one that was open.
                self.menu_x += 120
            self.open_popups = [MENU_WINDOW]
        elif combo in {"Right", "Left"} and self.open_popups:
            self.menu_x += 60 if combo == "Right" else -60
        elif combo == "Escape":
            self.open_popups = []

    def release_modifiers(self):
        self.released += 1


def _setup(cls: str, title: str, draws_inside: bool = False):
    desk = MenuDesk(draws_inside)
    desk.add("voice-os voice-os", "Voice OS")
    wid = desk.add(cls, title)
    desk.order = [wid, desk.order[0]]
    desk.active = desk.order[-1]
    return desk, wid, _actor(desk)


class MenuTests(unittest.TestCase):
    def setUp(self):
        patcher = patch("voice_os.menus._WAIT_SECONDS", 0.05)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_open_move_and_close_a_menu_in_mousepad(self):
        desk, wid, actor = _setup("mousepad org.xfce.mousepad", "notes.txt - Mousepad")
        self.assertEqual(actor.accept("open the file menu"),
                         "The file menu is open. Say click and an item, next menu, or close the menu.")
        self.assertEqual(desk.keys, ["alt+f"])
        self.assertEqual(desk.active, wid)
        record = actor.runtime.audit.records[-1]
        self.assertEqual((record["capability"], record["tier"], record["verified"], record["evidence"]),
                         ("menu_key", 1, True, "alt+f: a menu window opened"))
        self.assertEqual(actor.accept("next menu"), "Moved to the next menu.")
        self.assertEqual(actor.accept("previous menu"), "Moved to the previous menu.")
        self.assertEqual(actor.accept("close the menu"), "The menu is closed.")
        self.assertEqual(desk.keys, ["alt+f", "Right", "Left", "Escape"])
        self.assertNotIn("Return", desk.keys)

    def test_each_program_uses_its_own_mnemonic_and_unknown_menus_are_refused(self):
        desk, _wid, actor = _setup("navigator firefox", "GitHub — Mozilla Firefox")
        actor.accept("open the history menu")
        self.assertEqual(desk.keys, ["alt+s"])
        desk, _wid, actor = _setup("mousepad org.xfce.mousepad", "notes.txt - Mousepad")
        said = actor.accept("open the history menu")
        self.assertEqual(said, "Mousepad has no history menu that I know. Its menus are: file, edit, search, view, document, help.")
        self.assertEqual(desk.keys, [])

    def test_no_key_without_an_open_menu_a_known_program_or_focus(self):
        desk, _wid, actor = _setup("mousepad org.xfce.mousepad", "notes.txt - Mousepad")
        self.assertEqual(actor.accept("next menu"), "No menu is open.")
        self.assertEqual(actor.accept("close the menu"), "No menu is open.")
        desk, _wid, actor = _setup("xterm xterm", "bash")
        self.assertEqual(actor.accept("open the file menu"), "I will not press keys in the terminal.")
        desk, _wid, actor = _setup("gimp gimp", "GIMP")
        self.assertTrue(actor.accept("open the file menu").startswith("I do not know the menu keys of gimp."))
        self.assertEqual(desk.keys, [])

    def test_opening_a_menu_while_another_is_open_is_seen_by_the_new_menu_window(self):
        desk, _wid, actor = _setup("mousepad org.xfce.mousepad", "notes.txt - Mousepad")
        actor.accept("open the file menu")
        self.assertTrue(actor.accept("open the help menu").startswith("The help menu is open."))

    def test_a_menu_that_does_not_appear_is_not_reported_open(self):
        desk, _wid, actor = _setup("mousepad org.xfce.mousepad", "notes.txt - Mousepad")
        desk.key = lambda combo: desk.keys.append(combo)
        self.assertEqual(actor.accept("open the edit menu"), "The edit menu did not open.")
        self.assertFalse(actor.runtime.audit.records[-1]["verified"])

    def test_vs_code_menus_drawn_inside_the_window_need_a_menu_opened_by_voice(self):
        desk, _wid, actor = _setup("code com.microsoft.vscode", "app.py - demo - Visual Studio Code", draws_inside=True)
        self.assertEqual(actor.accept("next menu"), "No menu is open.")
        self.assertTrue(actor.accept("open the selection menu").startswith("The selection menu is open."))
        self.assertEqual(desk.keys, ["alt+s"])
        self.assertEqual(actor.accept("close the menu"), "The menu is closed.")
        self.assertEqual(actor.accept("next menu"), "No menu is open.")

    def test_a_key_after_which_the_window_is_no_longer_shown_is_not_a_menu_seen_to_open(self):
        # The shared verdict (voice_os.visualcheck.judge): another window in front after the window went away is no
        # proof that a menu opened.
        desk, wid, actor = _setup("code com.microsoft.vscode", "app.py - demo - Visual Studio Code", draws_inside=True)
        other = desk.add("mousepad org.xfce.mousepad", "notes.txt - Mousepad")
        desk.order.insert(0, desk.order.pop())

        def vanish(combo):
            desk.keys.append(combo)
            desk.windows[wid]["hidden"] = True
            desk.active = other

        desk.key = vanish
        self.assertEqual(actor.accept("open the selection menu"),
                         "I pressed alt+s, and then VS Code was no longer shown, so I cannot confirm what the key "
                         "did. Check it before trying again.")
        self.assertEqual(desk.keys, ["alt+s"])
        record = actor.runtime.audit.records[-1]
        self.assertEqual((record["capability"], record["verified"], record["evidence"]),
                         ("menu_key", False, "window gone after key"))
        # The key was pressed and what it did is unknown: never retried, never taken for a key not pressed.
        self.assertEqual(classify(record), Outcome.UNKNOWN)
        # The menu was not seen open, so "next menu" does not press keys into whatever is in front now.
        self.assertNotIn("menu_open", actor.runtime.notes)

    def test_stop_releases_every_modifier(self):
        desk, _wid, actor = _setup("mousepad org.xfce.mousepad", "notes.txt - Mousepad")
        actor.accept("stop")
        self.assertEqual(desk.released, 1)

    def test_no_mnemonic_is_pressed_while_a_dialog_of_the_program_is_in_use(self):
        # s1-menu-alt-letter-into-dialogs. In a dialog Alt and a letter press its buttons: Mousepad's "Save changes?"
        # has _Don't Save (Alt+D); VS Code's native dialogs have &&Replace (Alt+R), &&Terminate and &&Trust Folder
        # (Alt+T) and &&Save (Alt+S). The menu's letter must never reach one.
        for cls, main_title, dialog_title, label, menu in (
                ("mousepad org.xfce.mousepad", "notes.txt - Mousepad", "Save Changes", "Mousepad", "document"),
                ("code code", "app.py - demo - Visual Studio Code", "Visual Studio Code", "VS Code", "run"),
                ("code code", "app.py - demo - Visual Studio Code", "Visual Studio Code", "VS Code", "terminal"),
                ("code code", "app.py - demo - Visual Studio Code", "Visual Studio Code", "VS Code", "selection")):
            with self.subTest(cls=cls, menu=menu):
                desk, main, actor = _setup(cls, main_title)
                panel = desk.order[-1]
                dialog = desk.add(cls, dialog_title, kind="dialog")
                desk.order = [main, dialog, panel]
                said = actor.accept(f"open the {menu} menu")
                self.assertEqual(desk.keys, [])
                self.assertEqual(said, f"A dialog of {label} is open, so I pressed no key: in a dialog Alt and a "
                                       "letter press one of its buttons. Answer the dialog yourself first.")
                self.assertFalse(actor.runtime.audit.records[-1]["verified"])
                # Once the dialog is gone, the program's own window gets its menu key again.
                desk.order = [main, panel]
                self.assertTrue(actor.accept(f"open the {menu} menu").startswith(f"The {menu} menu is open."))
                self.assertEqual(desk.keys, [f"alt+{menu[0]}"])

    def test_no_mnemonic_is_pressed_when_the_window_type_cannot_be_read(self):
        desk, main, actor = _setup("mousepad org.xfce.mousepad", "notes.txt - Mousepad")
        desk.windows[main]["kind"] = ""
        self.assertEqual(actor.accept("open the file menu"),
                         "I cannot tell whether that Mousepad window is a dialog, so I pressed no key.")
        self.assertEqual(desk.keys, [])


if __name__ == "__main__":
    unittest.main()
