"""Keys, the pointer and the wheel by voice (voice_os.keyactions), on a fake desktop that records every key and click.

Nothing here reaches the real screen, keyboard or mouse: the desktop, the screen reader and the desktop's shortcut
list (xfconf) are all fakes.
"""

from __future__ import annotations

import itertools
import json
import tempfile
import unittest
from tests.gateways import memory_gateway, memory_log  # noqa: F401
from pathlib import Path

from voice_os import keyactions
from voice_os.a11y import Control, Item, ItemList
from voice_os.appcatalog import SYSTEM
from voice_os.audit import AuditLog
from voice_os.cancel import CancelToken
from voice_os.controls import control_command
from voice_os.desktop import Desktop, Window
from voice_os.files import FileLibrary
from voice_os.keyactions import (
    BY_NAME, CATALOG, accel_combo, can_do, canonical, clamp, combo_for, match, parse_keys, parse_shortcuts,
    place_point, press_tier, spoken_combo, takes, word_under,
)
from voice_os.options import is_quick_pick
from voice_os.parse import command_phrases, parse
from voice_os.ptt import Actor
from voice_os.registry import CAPABILITIES, tier_for, validate
from voice_os.screen import Word
from voice_os.windows import unbound
from tests.grants import with_grant

# The window a key, press or pointer-click step is for, as parsed: named only when the step is asked
# (voice_os.keyactions.bind_window; tests/test_target_binding.py).
UNBOUND_WINDOW = unbound()

# A part of this machine's `xfconf-query -c xfce4-keyboard-shortcuts -l -v` (2026-11-01), as xfconf prints it.
SHORTCUTS = """\
/commands/custom/<Alt>F1                   xfce4-popup-whiskermenu
/commands/custom/<Alt>F2                   xfrun4
/commands/custom/<Alt>F2/startup-notify    true
/commands/custom/<Alt>Print                xfce4-screenshooter -w
/commands/custom/override                  true
/commands/custom/<Primary><Alt>Delete      xfce4-session-logout
/commands/custom/<Primary><Alt>Escape      xkill
/commands/custom/<Primary><Alt>l           xflock4
/commands/custom/<Primary>Escape           xfce4-popup-whiskermenu
/commands/custom/<Primary><Shift>Escape    xfce4-taskmanager
/commands/custom/Print                     xfce4-screenshooter -f
/commands/custom/<Shift>Print              xfce4-screenshooter -r
/commands/custom/<Super>p                  xfce4-display-settings --minimal
/xfwm4/custom/<Alt>F4                      close_window_key
/xfwm4/custom/<Alt><Shift>Tab              cycle_reverse_windows_key
/xfwm4/custom/<Alt>Tab                     cycle_windows_key
/xfwm4/custom/Escape                       cancel_key
/xfwm4/custom/<Primary><Alt>Left           left_workspace_key
/xfwm4/custom/<Primary><Alt>Right          right_workspace_key
/xfwm4/custom/<Primary>F1                  workspace_1_key
/xfwm4/custom/<Primary>F2                  workspace_2_key
/xfwm4/custom/<Primary>F3                  workspace_3_key
/xfwm4/custom/<Super>d                     show_desktop_key
/xfwm4/custom/<Super>Down
/xfwm4/default/<Alt>F3                     move_window_key
"""

VOICE, CODE, FIREFOX, FILES, TERMINAL, MOUSEPAD, XTERM = (
    "voice-os", "code code", "navigator firefox", "thunar thunar", "xfce4-terminal xfce4-terminal",
    "org.xfce.mousepad mousepad", "xterm xterm")


# Grey levels a scroll changes the fake window picture by.
SCROLLED = 40


class KeyDesk:
    """Windows stacked bottom to top, the Voice OS panel on top. Records keys by the window in front."""

    def __init__(self) -> None:
        self.windows: dict[int, dict] = {}
        self.order: list[int] = []
        self.active: int | None = None
        self.focusable = True
        self.keys: list[tuple[int | None, str]] = []
        self.activated: list[int] = []
        self.on_key = None
        self.here = (500, 400)
        self.under: int | None = None
        # The window under the pointer at a given place, else ``under``.
        self.under_at: dict[tuple[int, int], int] = {}
        self.moves: list[tuple[int, int]] = []
        self.buttons: list[tuple[int, int, tuple[int, int]]] = []
        self.wheels: list[tuple[int, int, tuple[int, int]]] = []
        self.on_click = None
        self.picture = 0
        self.desktop_number = 0
        self.menus: list[int] = []
        self._next = 100
        self.panel = self.add(VOICE, "Voice OS")

    def add(self, cls: str, title: str, rect=(0, 0, 1000, 800)) -> int:
        self._next += 1
        self.windows[self._next] = {"cls": cls, "title": title, "rect": rect}
        self.order.insert(max(0, len(self.order) - 1) if self.order else 0, self._next)
        return self._next

    def stacking(self):
        return list(self.order)

    def title(self, wid):
        return self.windows[wid]["title"]

    def set_title(self, wid, title):
        self.windows[wid]["title"] = title

    def wm_class(self, wid):
        return self.windows[wid]["cls"]

    def window_kind(self, wid):
        return "normal"

    def viewable(self, wid):
        return not self.windows[wid].get("hidden", False)

    def geometry(self, wid):
        return self.windows[wid]["rect"]

    def activate(self, wid):
        self.activated.append(wid)
        if self.focusable or wid == self.panel:
            self.active = wid

    def active_window(self):
        if self.active is None:
            return None
        return Window(self.active, self.title(self.active), self.wm_class(self.active))

    def key(self, combo):
        self.keys.append((self.active, combo))
        if self.on_key is not None:
            self.on_key(combo)

    def pointer(self):
        return self.here

    def point(self, x, y, window=None):
        self.here = (x, y)
        self.moves.append((x, y))

    def pointer_window(self):
        return self.under_at.get(self.here, self.under)

    def screen_size(self):
        return 1920, 1080

    def popups(self, wid):
        return list(self.menus)

    def press_button(self, button, count=1):
        self.buttons.append((button, count, self.here))
        if self.on_click is not None:
            self.on_click(button)

    def wheel(self, button, clicks):
        self.wheels.append((button, clicks, self.here))
        # A scroll moves the window's whole picture, well past a blinking caret.
        self.picture += SCROLLED

    def thumbnail(self, wid):
        return bytes([self.picture % 256]) * 16

    def workspace(self):
        return self.desktop_number


class ControlScreen:
    def __init__(self, words):
        self.words = words
        self.reads = 0

    def control_words(self, wid, cancel=None):
        self.reads += 1
        return self.words


class NamedScreen(ControlScreen):
    """Screen words, and the window's accessible controls with their boxes in screen pixels."""

    def __init__(self, words, controls):
        super().__init__(words)
        self.controls = controls

    def accessible_controls(self, wid, wait=2.0):
        return list(self.controls)


def _word(text, left, top, width=60, height=20, line=(1, 1, 1)):
    return Word(text=text, left=left, top=top, width=width, height=height, conf=95.0, line=line)


def _actor(desk, **kwargs):
    folder = tempfile.mkdtemp()
    kwargs.setdefault("effects", memory_log())
    return Actor(desk, CancelToken(), audit=AuditLog(Path(folder) / "audit.jsonl"), **kwargs)


def _last(actor):
    return list(actor.runtime.audit.records)[-1]


def _desk(cls=CODE, title="parse.py - OS - Visual Studio Code"):
    desk = KeyDesk()
    wid = desk.add(cls, title)
    desk.active = desk.panel
    return desk, wid


class Shortcuts(unittest.TestCase):
    """Every test reads the fixture listing above, never the real xfconf, and no real VS Code keybindings.json."""

    listing = SHORTCUTS

    def setUp(self):
        self._read = keyactions._read_shortcuts
        keyactions._read_shortcuts = lambda: self.listing
        keyactions._shortcut_cache.clear()
        self._bindings = keyactions.CODE_KEYBINDINGS
        keyactions.CODE_KEYBINDINGS = Path(tempfile.mkdtemp()) / "keybindings.json"
        keyactions._code_cache.clear()
        self._waits = keyactions.KEY_WAIT, keyactions.CLICK_WAIT, keyactions.SCROLL_SETTLE
        keyactions.KEY_WAIT, keyactions.CLICK_WAIT, keyactions.SCROLL_SETTLE = 0.2, 0.2, 0.0

    def tearDown(self):
        keyactions._read_shortcuts = self._read
        keyactions._shortcut_cache.clear()
        keyactions.CODE_KEYBINDINGS = self._bindings
        keyactions._code_cache.clear()
        keyactions.KEY_WAIT, keyactions.CLICK_WAIT, keyactions.SCROLL_SETTLE = self._waits


class ParseTests(unittest.TestCase):
    def test_spoken_keys_become_one_combination(self):
        cases = {
            "control shift p": ("ctrl+shift+p", False), "shift control p": ("ctrl+shift+p", False),
            "alt tab": ("alt+Tab", False), "escape": ("Escape", True), "f five": ("F5", True), "f5": ("F5", True),
            "page down": ("Next", True), "up arrow": ("Up", True), "up": ("Up", False), "shift tab": ("shift+Tab", False),
            "space": ("space", True), "enter": ("Return", True), "back space": ("BackSpace", True),
            "delete": ("Delete", False), "control plus": ("ctrl+plus", False), "control plus c": ("ctrl+c", False),
            "control and c": ("ctrl+c", False), "control see": ("ctrl+c", False), "alt f four": ("alt+F4", False),
            "control grave": ("ctrl+grave", False), "a": ("a", False), "control seven": ("ctrl+7", False),
        }
        for words, expected in cases.items():
            with self.subTest(words=words):
                self.assertEqual(parse_keys(words), expected)
        for words in ("control", "control shift", "save", "sign in", "control control p", "p q", "escape now"):
            with self.subTest(words=words):
                self.assertIsNone(parse_keys(words))

    def test_press_phrases_parse_to_press_keys_with_a_bounded_count(self):
        cases = {
            "press control shift p": {"keys": "ctrl+shift+p", "times": "1"},
            "press enter": {"keys": "Return", "times": "1"},
            "hit escape": {"keys": "Escape", "times": "1"},
            "press the delete key": {"keys": "Delete", "times": "1"},
            "press the home key": {"keys": "Home", "times": "1"},
            "press tab three times": {"keys": "Tab", "times": "3"},
            "press down arrow twice": {"keys": "Down", "times": "2"},
            "press f twelve": {"keys": "F12", "times": "1"},
            "can you press alt tab please": {"keys": "alt+Tab", "times": "1"},
        }
        for phrase, arguments in cases.items():
            with self.subTest(phrase=phrase):
                command = parse(phrase)
                self.assertEqual((command.name, command.extra), ("press_keys", {**arguments, **UNBOUND_WINDOW}))
        self.assertEqual(parse("press tab twenty five times").kind, "refuse")
        self.assertEqual(parse("press enter twice").text,
                         "I press Enter only once at a time, and only after you say approve submit.")

    def test_words_on_a_control_stay_clicks_and_keys_are_not_clicked(self):
        # A key name that is also a label on pages is a click unless a modifier or "key" makes it a key.
        for phrase, label in (("press the sign in button", "sign in"), ("press save", "save"), ("press home", "home"),
                              ("press delete", "delete"), ("click save", "save"), ("press a", "a")):
            with self.subTest(phrase=phrase):
                command = parse(phrase)
                self.assertEqual((command.name, command.extra.get("label")), ("click_control", label))
        self.assertEqual(parse("click enter").text,
                         "Keys are pressed, not clicked: say press and the key, such as press escape.")
        self.assertEqual(parse("click it").kind, "refuse")

    def test_numbers_after_click_are_left_to_the_numbered_hints(self):
        for phrase in ("click twelve", "click number five", "click 7", "click three"):
            with self.subTest(phrase=phrase):
                self.assertFalse(takes(phrase))
                self.assertIsNone(match(phrase))

    def test_never_keys_are_refused_with_a_reason(self):
        self.assertEqual(parse("press control alt delete").text, "I never press Ctrl+Alt+Delete: it logs you out.")
        self.assertIn("xkill", parse("press control alt escape").text)
        self.assertIn("text console", parse("press control alt f two").text)
        self.assertIn("display settings", parse("press super p").text)
        # Another modifier held with Ctrl+Alt does not make those keys safe.
        self.assertIn("text console", parse("press control alt shift f one").text)
        self.assertEqual(parse("press control alt shift delete").text,
                         "I never press Ctrl+Alt+Shift+Delete: it logs you out.")

    def test_a_key_that_would_type_a_character_is_never_pressed(self):
        # A letter, digit or punctuation key types into a field nobody checked; writing is dictation's.
        for phrase, keys in (("press the a key", "A"), ("press shift a", "Shift+A"), ("press the five key", "5"),
                             ("press the slash key", "Slash"), ("hit the x key", "X")):
            with self.subTest(phrase=phrase):
                self.assertEqual(parse(phrase).text, f"I never press {keys}: {keyactions.TYPES}.")
        # With Ctrl, Alt or Super the same keys are shortcuts.
        for phrase, keys in (("press control a", "ctrl+a"), ("press alt three", "alt+3"),
                             ("press control shift p", "ctrl+shift+p"), ("press super d", "super+d")):
            with self.subTest(phrase=phrase):
                self.assertEqual(parse(phrase).extra["keys"], keys)

    def test_paste_keys_are_never_pressed_outside_dictation(self):
        # As "paste it": the clipboard goes only into a field dictation has proved.
        for phrase, keys in (("press control v", "Ctrl+V"), ("press control shift v", "Ctrl+Shift+V"),
                             ("press shift insert", "Shift+Insert")):
            with self.subTest(phrase=phrase):
                self.assertEqual(parse(phrase).text, f"I never press {keys}: {keyactions.PASTES}.")

    def test_space_is_pressed_once_like_enter(self):
        self.assertEqual(parse("press space").extra, {"keys": "space", "times": "1", **UNBOUND_WINDOW})
        self.assertEqual(parse("press space twice").text,
                         "I press Space only once at a time, and only after you say approve submit.")
        self.assertEqual(parse("press control space").extra, {"keys": "ctrl+space", "times": "1", **UNBOUND_WINDOW})

    def test_named_actions_and_their_counts(self):
        cases = {
            "focus explorer": ("key_action", {"action": "explorer", "times": "1"}),
            "toggle the sidebar": ("key_action", {"action": "sidebar", "times": "1"}),
            "zoom in three times": ("key_action", {"action": "zoom_in", "times": "3"}),
            "zoom out twice": ("key_action", {"action": "zoom_out", "times": "2"}),
            "go to tab three": ("key_action", {"action": "tab_3", "times": "1"}),
            "go to workspace two": ("key_action", {"action": "workspace_2", "times": "1"}),
            "go to line forty two": ("key_action", {"action": "goto_line", "times": "1"}),
            "go to line 120": ("key_action", {"action": "goto_line", "times": "1"}),
            "next workspace": ("key_action", {"action": "next_workspace", "times": "1"}),
            "show hidden files": ("key_action", {"action": "hidden_files", "times": "1"}),
            "save the file": ("key_action", {"action": "save", "times": "1"}),
            "what can i do here": ("list_key_actions", {"page": "first"}),
            "what else can i do here": ("list_key_actions", {"page": "next"}),
            "move the mouse to the top left": ("move_pointer", {"place": "top left", "of": "window"}),
            "move the pointer to the centre of the screen": ("move_pointer", {"place": "centre", "of": "screen"}),
            "move the mouse to the lower right corner": ("move_pointer", {"place": "bottom right", "of": "window"}),
            "move the mouse up three": ("nudge_pointer", {"direction": "up", "steps": "3"}),
            "move the mouse left a bit": ("nudge_pointer", {"direction": "left", "steps": "1"}),
            "move the mouse down five steps": ("nudge_pointer", {"direction": "down", "steps": "5"}),
            "click here": ("click_pointer", {"button": "left", "mode": "word"}),
            "click": ("click_pointer", {"button": "left", "mode": "word"}),
            "click anyway": ("click_pointer", {"button": "left", "mode": "anyway"}),
            "double click": ("click_pointer", {"button": "double", "mode": "word"}),
            "right click here": ("click_pointer", {"button": "right", "mode": "word"}),
            "scroll down five times": ("scroll_pointer", {"direction": "down", "times": "5"}),
            "scroll left": ("scroll_pointer", {"direction": "left", "times": "1"}),
            "scroll up twice": ("scroll_pointer", {"direction": "up", "times": "2"}),
        }
        for phrase, (name, arguments) in cases.items():
            with self.subTest(phrase=phrase):
                command = parse(phrase)
                bound = name in {"key_action", "press_keys", "click_pointer"}
                self.assertEqual((command.name, command.extra), (name, {**arguments, **UNBOUND_WINDOW} if bound else arguments))
        self.assertEqual(parse("zoom in twenty one times").text, "I repeat a key at most 20 times.")
        # Two numbers in a row are not a count ("five five" is not ten).
        self.assertEqual(parse("zoom in two three times").kind, "dictation")
        self.assertEqual(parse("move the mouse up five five").kind, "dictation")
        self.assertEqual(parse("save the file twice").kind, "refuse")
        self.assertEqual(parse("go to tab nine").kind, "refuse")
        self.assertEqual(parse("move the mouse up thirty").kind, "dictation")

    def test_older_phrases_keep_their_meaning(self):
        for phrase, name in (("scroll down", "page_control"), ("next tab", "page_control"),
                             ("close the tab", "page_control"), ("reopen the closed tab", "page_control"),
                             ("go back", "page_control"), ("copy that", "copy_selection"),
                             ("close this window", "close_window"), ("find next", "search_approved_files"),
                             ("open the file menu", "menu_key"), ("show the terminal", "open_app")):
            with self.subTest(phrase=phrase):
                self.assertEqual(parse(phrase).name, name)

    def test_open_and_go_to_forms_of_a_part_it_has_are_its_key_action(self):
        # Before, these searched the web for "new terminal" or looked for an app called "integrated terminal", or
        # were no command at all. A VS Code panel or view toggle is a key action; nothing is typed into a terminal.
        cases = {
            "open new terminal": "new_terminal", "open the terminal panel": "terminal_panel",
            "show the terminal panel": "terminal_panel", "open the integrated terminal": "terminal_panel",
            "show the integrated terminal": "terminal_panel", "open the panel": "panel", "open the sidebar": "sidebar",
            "open the side bar": "sidebar", "open command palette": "command_palette", "open search view": "search_view",
            "go to the search view": "search_view", "open new document": "new_document",
            "open the history": "history_sidebar", "open the bookmarks": "bookmarks_sidebar",
            "open incognito": "private_window", "open an incognito window": "private_window",
        }
        for phrase, action in cases.items():
            with self.subTest(phrase=phrase):
                command = parse(phrase)
                self.assertEqual((command.name, command.extra),
                                 ("key_action", {"action": action, "times": "1", **UNBOUND_WINDOW}))

    def test_the_terminal_app_settings_and_symbols_keep_their_meaning(self):
        # The allowlisted terminal opens as before (never typed into); settings stay refused, as the never list and
        # the refused settings shortcuts say; "go to symbol" stays no command: no key of its is pressed by name.
        for phrase in ("open the terminal", "open terminal", "show the terminal", "go to the terminal",
                       "open a terminal", "focus terminal"):
            with self.subTest(phrase=phrase):
                command = parse(phrase)
                self.assertEqual(command.name, "open_app")
                self.assertIn(command.target, {"terminal", "a terminal"})
        for phrase in ("open settings", "open the settings", "go to settings", "go to the settings", "open preferences"):
            with self.subTest(phrase=phrase):
                command = parse(phrase)
                self.assertEqual((command.kind, command.text), ("refuse", SYSTEM))
        for phrase in ("go to symbol", "go to the symbol", "open keyboard shortcuts"):
            with self.subTest(phrase=phrase):
                self.assertEqual(parse(phrase).name, "open_app")

    def test_every_catalog_phrase_reaches_its_action_and_none_is_shadowed(self):
        for action in CATALOG:
            for phrase in action.phrases:
                with self.subTest(phrase=phrase):
                    found = control_command(phrase)
                    self.assertIsNotNone(found)
                    self.assertEqual((found.capability, found.arguments["action"]), ("key_action", action.name))
        phrases = [phrase for action in CATALOG for phrase in action.phrases]
        self.assertEqual(len(phrases), len(set(phrases)))

    def test_grammar_phrases_are_heard_and_parse_to_this_pack(self):
        grammar = set(command_phrases())
        for phrase in keyactions.PACK.phrases():
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, grammar)
                self.assertIn(parse(phrase).name, {capability.name for capability in keyactions.PACK.capabilities})
        self.assertLessEqual(len(tuple(keyactions.PACK.phrases())), 70)


class TierTests(unittest.TestCase):
    def tier(self, phrase):
        command = parse(phrase)
        return tier_for(command.name, command.extra, CAPABILITIES)

    def test_tiers_are_computed_from_the_keys(self):
        cases = {
            "press enter": 3, "press control enter": 3, "press shift enter": 3, "press the delete key": 3,
            "press back space": 2, "press control w": 2, "press control q": 2, "press alt f four": 2,
            "press control s": 2, "press control x": 2, "press control z": 2, "press alt n": 3,
            "press alt shift d": 3, "press alt three": 1, "press control alt t": 1,
            "press control y": 2, "press control shift p": 1, "press escape": 1, "press f five": 1,
            "press space": 3, "press shift space": 3, "press control space": 1, "press tab": 1,
            "save the file": 2, "undo": 2, "redo": 2, "delete the line": 2, "format the document": 2,
            "comment the line": 2, "lock the screen": 2, "focus explorer": 1, "zoom in": 1, "go to tab three": 1,
            "click here": 1, "right click": 1, "click anyway": 3, "double click": 2,
            "move the mouse to the centre": 1, "scroll left": 1, "what can i do here": 0,
        }
        for phrase, tier in cases.items():
            with self.subTest(phrase=phrase):
                self.assertEqual(self.tier(phrase), tier)

    def test_never_keys_are_tier_four_and_fail_the_argument_check_even_if_planned(self):
        for combo in ("ctrl+alt+Delete", "ctrl+alt+Escape", "ctrl+alt+F1", "ctrl+alt+BackSpace", "super+p",
                      "ctrl+alt+shift+F7", "a", "shift+a", "5", "slash", "KP_0", "ctrl+v", "shift+Insert"):
            with self.subTest(combo=combo):
                self.assertEqual(press_tier(combo), 4)
                self.assertEqual(tier_for("press_keys", {"keys": combo, "times": "1"}, CAPABILITIES), 4)
                self.assertIsNotNone(validate(CAPABILITIES["press_keys"], {"keys": combo, "times": "1", **UNBOUND_WINDOW}))
        # Enter is never repeated; unknown keys and shell characters never pass.
        for arguments in ({"keys": "Return", "times": "2"}, {"keys": "space", "times": "2"},
                          {"keys": "ctrl+shift+p", "times": "21"},
                          {"keys": "XF86PowerOff", "times": "1"}, {"keys": "ctrl+c;ls", "times": "1"},
                          {"keys": "Tab", "times": "0"}):
            with self.subTest(arguments=arguments):
                self.assertIsNotNone(validate(CAPABILITIES["press_keys"], {**arguments, **UNBOUND_WINDOW}))
        self.assertIsNone(validate(CAPABILITIES["press_keys"], {"keys": "ctrl+shift+p", "times": "1", **UNBOUND_WINDOW}))
        self.assertIsNotNone(validate(CAPABILITIES["key_action"], {"action": "save", "times": "2", **UNBOUND_WINDOW}))
        self.assertIsNotNone(validate(CAPABILITIES["key_action"], {"action": "no_such", "times": "1", **UNBOUND_WINDOW}))

    def test_catalog_keys_are_valid_and_spoken_plainly(self):
        for action in CATALOG:
            for place, combo in action.keys.items():
                if combo:
                    with self.subTest(action=action.name, place=place):
                        self.assertEqual(canonical(combo), combo)
                        self.assertLess(press_tier(combo), 4)
                        # A terminal gets only Xfce Terminal's own keys, which never reach the program in it.
                        if place == "terminal":
                            self.assertTrue(set(combo.split()) <= keyactions.TERMINAL_KEYS)
                        # Keys that change something wait for approve whatever the action is called. Desktop
                        # shortcuts are the window manager's (Ctrl+F4 is workspace four, pressed only while xfconf
                        # binds it so); closing an editor is tier 1 since VS Code and Mousepad ask before closing
                        # unsaved work.
                        # VS Code's panel key, Ctrl+J, is a newline to a terminal, but VS Code keeps it from its
                        # terminal panel (commandsToSkipShell), so there it only toggles the panel.
                        if action.name not in {"close_editor", "panel"} and not action.bound:
                            self.assertGreaterEqual(action.tier, press_tier(combo))
        self.assertEqual(spoken_combo("ctrl+shift+e"), "Ctrl+Shift+E")
        self.assertEqual(spoken_combo("ctrl+k ctrl+h"), "Ctrl+K Ctrl+H")
        self.assertEqual(spoken_combo("Return"), "Enter")

    def test_each_place_has_its_own_keys(self):
        cases = {
            ("explorer", "vscode"): "ctrl+shift+e", ("explorer", "firefox"): "",
            ("zoom_in", "vscode"): "ctrl+equal", ("zoom_in", "firefox"): "ctrl+plus", ("zoom_in", "terminal"): "ctrl+plus",
            ("zoom_reset", "vscode"): "ctrl+KP_0", ("zoom_reset", "firefox"): "ctrl+0",
            ("output", "vscode"): "ctrl+k ctrl+h", ("navigate_back", "vscode"): "ctrl+alt+minus",
            ("navigate_forward", "vscode"): "ctrl+shift+minus", ("format_document", "vscode"): "ctrl+shift+i",
            ("sidebar", "thunar"): "F9", ("hidden_files", "thunar"): "ctrl+h", ("parent_folder", "thunar"): "alt+Up",
            ("list_view", "thunar"): "ctrl+2", ("history_sidebar", "firefox"): "ctrl+h",
            ("private_window", "firefox"): "ctrl+shift+p", ("tab_3", "firefox"): "alt+3", ("tab_3", "vscode"): "alt+3",
            ("tab_3", "terminal"): "", ("new_document", "mousepad"): "ctrl+n", ("goto_line", "mousepad"): "ctrl+l",
            ("redo", "mousepad"): "ctrl+y", ("save", "any"): "ctrl+s", ("save", "firefox"): "",
            ("select_all", "terminal"): "", ("select_all", "any"): "ctrl+a", ("new_tab_here", "terminal"): "ctrl+shift+t",
            ("terminal_down", "terminal"): "shift+Next", ("undo", "terminal"): "",
        }
        for (name, place), combo in cases.items():
            with self.subTest(action=name, place=place):
                self.assertEqual(combo_for(BY_NAME[name], place), combo)


class ShortcutListTests(unittest.TestCase):
    def test_xfconf_accelerators_become_xdotool_keys(self):
        self.assertEqual(accel_combo("<Primary><Alt>Right"), "ctrl+alt+Right")
        self.assertEqual(accel_combo("<Super>d"), "super+d")
        self.assertEqual(accel_combo("<Alt><Shift>Tab"), "alt+shift+Tab")
        self.assertEqual(accel_combo("<Hyper>x"), "")
        bound = parse_shortcuts(SHORTCUTS)
        self.assertEqual(bound["alt+Tab"], "cycle_windows_key")
        self.assertEqual(bound["ctrl+alt+l"], "xflock4")
        self.assertEqual(bound["Print"], "xfce4-screenshooter -f")
        # Defaults, "override", startup-notify switches and empty bindings are not shortcuts.
        self.assertNotIn("alt+F3", bound)
        self.assertNotIn("override", bound)
        self.assertNotIn("super+Down", bound)
        self.assertEqual(bound["alt+F2"], "xfrun4")


class KeyRunTests(Shortcuts):
    def test_keys_go_to_the_window_in_use_after_it_is_in_front(self):
        desk, wid = _desk()
        actor = _actor(desk)
        said = actor.accept("focus explorer")
        self.assertEqual(said, "Pressed Ctrl+Shift+E in VS Code: explorer.")
        self.assertEqual(desk.keys, [(wid, "ctrl+shift+e")])
        self.assertEqual(desk.activated, [wid])
        entry = _last(actor)
        self.assertTrue(entry["verified"])
        self.assertIn("still in front", entry["evidence"])

    def test_nothing_is_pressed_when_the_window_will_not_come_to_the_front(self):
        desk, _wid = _desk()
        desk.focusable = False
        actor = _actor(desk)
        self.assertEqual(actor.accept("toggle the sidebar"), "VS Code did not take focus, so I pressed nothing.")
        self.assertEqual(desk.keys, [])
        self.assertFalse(_last(actor)["verified"])

    def test_an_action_with_no_keys_in_that_app_says_so(self):
        desk, _wid = _desk(FIREFOX, "GitHub — Mozilla Firefox")
        actor = _actor(desk)
        self.assertEqual(actor.accept("focus explorer"), "Firefox has no explorer. Say what can I do here.")
        self.assertEqual(desk.keys, [])

    def test_repeats_are_pressed_one_by_one_and_bounded(self):
        desk, wid = _desk(FIREFOX, "Docs — Mozilla Firefox")
        actor = _actor(desk)
        self.assertEqual(actor.accept("zoom in three times"), "Pressed Ctrl+Plus 3 times in Firefox: zoom in.")
        self.assertEqual(desk.keys, [(wid, "ctrl+plus")] * 3)
        self.assertEqual(actor.accept("zoom in twenty five times"), "I repeat a key at most 20 times.")
        self.assertEqual(len(desk.keys), 3)

    def test_keys_stop_when_the_window_loses_the_keyboard(self):
        desk = KeyDesk()
        other = desk.add(CODE, "parse.py - OS - Visual Studio Code")
        wid = desk.add(FIREFOX, "Docs — Mozilla Firefox")
        desk.active = desk.panel
        # Another program's window takes the keyboard after the first key: the rest must not follow it there.
        desk.on_key = lambda combo: setattr(desk, "active", other)
        actor = _actor(desk)
        self.assertEqual(actor.accept("zoom in three times"),
                         "Firefox lost the keyboard after 1 of 3 key presses, so I stopped.")
        self.assertEqual(desk.keys, [(wid, "ctrl+plus")])
        self.assertFalse(_last(actor)["verified"])

    def test_a_chord_is_pressed_as_its_keys_in_order(self):
        desk, wid = _desk()
        self.assertEqual(_actor(desk).accept("show the output"), "Pressed Ctrl+K Ctrl+H in VS Code: output.")
        self.assertEqual(desk.keys, [(wid, "ctrl+k"), (wid, "ctrl+h")])

    def test_editing_keys_wait_for_approve(self):
        desk, wid = _desk()
        # No approved projects, so no real file is looked at (tests/test_save_check.py checks saves on disk).
        actor = _actor(desk, files=FileLibrary(()))
        self.assertEqual(actor.accept("save the file"),
                         "Say approve to press the keys for save in the window titled parse.py - OS - Visual Studio "
                         "Code.")
        self.assertEqual(desk.keys, [])
        # The keys reached VS Code, but nothing shows a save: pressed, not saved (REQ-P7-004).
        self.assertEqual(actor.accept("approve"),
                         "Pressed Ctrl+S in VS Code, but I saw no sign that it saved, so the save is not confirmed.")
        self.assertEqual(desk.keys, [(wid, "ctrl+s")])
        self.assertFalse(_last(actor)["verified"])

    def test_enter_waits_for_approve_submit_and_is_pressed_once(self):
        desk, wid = _desk(FIREFOX, "ChatGPT — Mozilla Firefox")
        actor = _actor(desk)
        self.assertEqual(actor.accept("press enter"),
                         "Say approve submit to press Enter in the window titled ChatGPT — Mozilla Firefox.")
        self.assertEqual(actor.accept("approve"), "Say approve submit.")
        self.assertEqual(desk.keys, [])
        self.assertEqual(actor.accept("approve submit"), "Pressed Enter in Firefox.")
        self.assertEqual(desk.keys, [(wid, "Return")])

    def test_space_presses_a_focused_button_so_it_waits_for_approve_submit(self):
        desk, wid = _desk(FIREFOX, "Messages — Mozilla Firefox")
        actor = _actor(desk)
        self.assertEqual(actor.accept("press space"),
                         "Say approve submit to press Space in the window titled Messages — Mozilla Firefox.")
        self.assertEqual(actor.accept("approve"), "Say approve submit.")
        self.assertEqual(desk.keys, [])
        self.assertEqual(actor.accept("approve submit"), "Pressed Space in Firefox.")
        self.assertEqual(desk.keys, [(wid, "space")])

    def test_a_typed_character_is_refused_before_any_window_is_touched(self):
        desk, _wid = _desk()
        actor = _actor(desk)
        self.assertTrue(actor.accept("press the q key").startswith("I never press Q: it would type a character"))
        self.assertEqual((desk.keys, desk.activated), ([], []))

    def test_a_tab_switch_counts_only_when_the_title_changes(self):
        desk, wid = _desk(FIREFOX, "One — Mozilla Firefox")
        actor = _actor(desk)
        desk.on_key = lambda combo: desk.set_title(wid, "Three — Mozilla Firefox") if combo == "alt+3" else None
        self.assertEqual(actor.accept("go to tab three"), "Pressed Alt+3 in Firefox: tab 3.")
        self.assertEqual(_last(actor)["evidence"], "title changed")
        desk.on_key = None
        self.assertEqual(actor.accept("go to tab three"), "Pressed Alt+3 in Firefox, but the title did not change.")
        entry = _last(actor)
        self.assertEqual((entry["verified"], entry["evidence"]), (False, "title unchanged"))

    def test_go_to_line_opens_the_box_and_types_nothing(self):
        desk, wid = _desk()
        self.assertEqual(_actor(desk).accept("go to line forty two"),
                         "Pressed Ctrl+G in VS Code: go to line. Type the line number yourself; I type nothing into "
                         "that box.")
        self.assertEqual(desk.keys, [(wid, "ctrl+g")])


class TerminalTests(Shortcuts):
    def test_the_terminal_gets_only_view_keys(self):
        desk, wid = _desk(TERMINAL, "ahmad@acer: ~")
        actor = _actor(desk)
        self.assertEqual(actor.accept("zoom in"), "Pressed Ctrl+Plus in the terminal: zoom in.")
        self.assertEqual(actor.accept("press control shift c"), "Pressed Ctrl+Shift+C in the terminal.")
        self.assertEqual(desk.keys, [(wid, "ctrl+plus"), (wid, "ctrl+shift+c")])
        for phrase in ("press control c", "press control d", "press the up arrow", "press tab"):
            with self.subTest(phrase=phrase):
                self.assertTrue(actor.accept(phrase).startswith("In the terminal I press only keys"))
        self.assertEqual(actor.accept("select all"), "The terminal has no select all. Say what can I do here.")
        self.assertEqual(len(desk.keys), 2)

    def test_enter_in_a_terminal_is_refused_even_after_approve_submit(self):
        desk, _wid = _desk(TERMINAL, "ahmad@acer: ~")
        actor = _actor(desk)
        actor.accept("press enter")
        self.assertTrue(actor.accept("approve submit").startswith("In the terminal I press only keys"))
        self.assertEqual(desk.keys, [])

    def test_a_desktop_shortcut_still_works_over_the_terminal(self):
        desk, wid = _desk(TERMINAL, "ahmad@acer: ~")
        self.assertEqual(_actor(desk).accept("press super d"), "Pressed Super+D in the terminal.")
        self.assertEqual(desk.keys, [(wid, "super+d")])

    def test_the_window_manager_never_closes_a_terminal_by_voice(self):
        # Alt+F4 is the window manager's (close_window_key), so it would reach no program, but closing the terminal
        # ends every program in it.
        desk, _wid = _desk(TERMINAL, "ahmad@acer: ~")
        actor = _actor(desk)
        self.assertEqual(actor.accept("press alt f four"), "Say approve to press Alt+F4 in the window titled ahmad@acer: ~.")
        self.assertEqual(actor.accept("approve"),
                         "That closes the terminal, which ends the programs in it, so I do not press it there.")
        self.assertEqual(desk.keys, [])

    def test_another_terminal_gets_no_keys(self):
        desk, _wid = _desk(XTERM, "xterm")
        actor = _actor(desk)
        self.assertEqual(actor.accept("zoom in"),
                         "I press keys only in Xfce Terminal, whose own keys never reach the program inside.")
        self.assertTrue(actor.accept("press control shift c").startswith("In the terminal I press only keys"))
        self.assertEqual(desk.keys, [])


class FileManagerTests(Shortcuts):
    def test_delete_undo_and_redo_are_never_pressed_in_the_file_manager(self):
        desk, _wid = _desk(FILES, "Downloads - File Manager")
        actor = _actor(desk)
        # Keys "press" never sends here are refused at once, before any approval is asked.
        self.assertEqual(actor.accept("press the delete key"), keyactions._THUNAR_NEVER)
        self.assertEqual(actor.accept("press shift delete"), keyactions._THUNAR_NEVER)
        actor.accept("undo")
        self.assertEqual(actor.accept("approve"), keyactions._UNDO_IN_FILES)
        self.assertEqual(actor.accept("press control z"), keyactions._UNDO_IN_FILES)
        self.assertEqual(actor.accept("approve"), "There is nothing to approve.")
        self.assertEqual(desk.keys, [])

    def test_file_manager_actions(self):
        desk, wid = _desk(FILES, "Downloads - File Manager")
        actor = _actor(desk)
        self.assertEqual(actor.accept("show hidden files"), "Pressed Ctrl+H in the file manager: hidden files.")
        desk.on_key = lambda combo: desk.set_title(wid, "ahmad - File Manager")
        self.assertEqual(actor.accept("go up a folder"), "Pressed Alt+Up in the file manager: parent folder.")
        self.assertEqual([combo for _wid, combo in desk.keys], ["ctrl+h", "alt+Up"])


class DesktopActionTests(Shortcuts):
    def test_switch_window_uses_the_bound_key_and_sees_another_window_in_front(self):
        desk, wid = _desk()
        other = desk.add(FIREFOX, "Docs — Mozilla Firefox")
        # The window in use is the one just under Voice OS: Firefox. Alt+Tab brings VS Code back.
        desk.on_key = lambda combo: setattr(desk, "active", wid) if combo == "alt+Tab" else None
        actor = _actor(desk)
        self.assertEqual(actor.accept("switch window"), "Pressed Alt+Tab in Firefox: switch window.")
        self.assertEqual(_last(actor)["evidence"], "another window came to the front")
        self.assertEqual(desk.keys, [(other, "alt+Tab")])
        self.assertNotEqual(wid, other)

    def test_workspace_changes_are_checked(self):
        desk, _wid = _desk()
        desk.on_key = lambda combo: setattr(desk, "desktop_number", desk.desktop_number + 1)
        actor = _actor(desk)
        self.assertEqual(actor.accept("next workspace"), "Pressed Ctrl+Alt+Right in VS Code: next workspace.")
        self.assertEqual(_last(actor)["evidence"], "workspace 2 is in front")
        desk.on_key = None
        self.assertEqual(actor.accept("go to workspace three"),
                         "Pressed Ctrl+F3 in VS Code, but the workspace did not change.")
        self.assertFalse(_last(actor)["verified"])

    def test_a_reading_that_failed_before_the_keys_is_no_evidence_of_a_change(self):
        # The workspace and the title cannot be read until the keys are pressed, then they can: that is no change seen.
        desk, _wid = _desk()
        pressed: list[str] = []
        desk.workspace = lambda: 3 if pressed else None
        desk.on_key = pressed.append
        actor = _actor(desk)
        self.assertEqual(actor.accept("next workspace"),
                         "Pressed Ctrl+Alt+Right in VS Code, but the workspace did not change.")
        self.assertFalse(_last(actor)["verified"])
        firefox, page = _desk(FIREFOX, "One — Mozilla Firefox")
        shown = firefox.title
        firefox.title = lambda window: shown(window) if window != page or pressed else ""
        firefox.on_key = lambda combo: (pressed.append(combo), firefox.set_title(page, "Two — Mozilla Firefox"))
        pressed.clear()
        actor = _actor(firefox)
        self.assertEqual(actor.accept("go to tab two"), "Pressed Alt+2 in Firefox, but the title did not change.")
        self.assertEqual(firefox.keys, [(page, "alt+2")])
        self.assertFalse(_last(actor)["verified"])

    def test_workspace_keys_repeat_although_the_window_in_front_changes(self):
        desk = KeyDesk()
        other = desk.add(FIREFOX, "Docs — Mozilla Firefox")
        desk.add(CODE, "parse.py - OS - Visual Studio Code")
        desk.active = desk.panel

        def switch(_combo):
            # The window manager takes the keys; the next workspace shows another window in front.
            desk.desktop_number += 1
            desk.active = other

        desk.on_key = switch
        actor = _actor(desk)
        self.assertEqual(actor.accept("next workspace three times"),
                         "Pressed Ctrl+Alt+Right 3 times in VS Code: next workspace.")
        self.assertEqual([combo for _wid, combo in desk.keys], ["ctrl+alt+Right"] * 3)

    def test_a_desktop_action_is_pressed_only_while_it_is_bound_here(self):
        desk, _wid = _desk()
        actor = _actor(desk)
        # Ctrl+F7 is not bound in the listing above.
        self.assertEqual(actor.accept("go to workspace seven"),
                         "No key is bound to workspace 7 on this desktop, so I pressed nothing.")
        self.assertEqual(desk.keys, [])

    def test_the_lock_key_waits_for_approve(self):
        desk, wid = _desk()
        actor = _actor(desk)
        self.assertTrue(actor.accept("lock the screen").startswith("Say approve to"))
        self.assertEqual(actor.accept("approve"), "Pressed Ctrl+Alt+L in VS Code: lock screen.")
        self.assertEqual(desk.keys, [(wid, "ctrl+alt+l")])


class UnreadShortcutTests(Shortcuts):
    listing = ""

    def test_without_the_shortcut_list_no_desktop_key_is_pressed(self):
        desk, _wid = _desk()
        actor = _actor(desk)
        self.assertEqual(actor.accept("show desktop"),
                         "I cannot read the desktop's keyboard shortcuts, so I pressed nothing.")
        self.assertEqual(desk.keys, [])

    def test_without_the_shortcut_list_no_key_is_pressed_by_name(self):
        # Unread, Alt+F2 may open the run dialog (xfrun4 here) and Ctrl+Shift+Escape the task manager.
        desk, _wid = _desk()
        actor = _actor(desk)
        for phrase in ("press alt f two", "press control shift escape", "press escape"):
            with self.subTest(phrase=phrase):
                self.assertEqual(actor.accept(phrase), "I cannot read the desktop's keyboard shortcuts, so I do not "
                                                       "know what these keys would start. Nothing was pressed.")
        self.assertEqual((desk.keys, desk.activated), ([], []))


class DangerousBindingTests(Shortcuts):
    listing = (SHORTCUTS + "/commands/custom/<Super>q                  xfce4-session-logout\n"
               "/commands/custom/<Super>F12                sh -c 'echo hunter2 | sudo -S reboot'\n")

    def test_only_the_program_of_a_dangerous_binding_is_said(self):
        desk, _wid = _desk()
        actor = _actor(desk)
        self.assertEqual(actor.accept("press super f twelve"), "I never press Super+F12 here: it is bound to sudo.")
        self.assertNotIn("hunter2", json.dumps(list(actor.runtime.audit.records)))
        self.assertEqual(desk.keys, [])

    def test_a_key_bound_here_to_logging_out_is_never_pressed(self):
        desk, _wid = _desk()
        actor = _actor(desk)
        self.assertEqual(actor.accept("press super q"), "I never press Super+Q here: it is bound to xfce4-session-logout.")
        self.assertEqual(desk.keys, [])

    def test_a_run_dialog_or_the_task_manager_is_never_opened_by_a_key(self):
        # xfrun4 starts any command line, and a Down arrow in it brings back earlier ones; the task manager ends
        # programs.
        desk, _wid = _desk(TERMINAL, "ahmad@acer: ~")
        actor = _actor(desk)
        self.assertEqual(actor.accept("press alt f two"), "I never press Alt+F2 here: it is bound to xfrun4.")
        self.assertEqual(actor.accept("press control shift escape"),
                         "I never press Ctrl+Shift+Escape here: it is bound to xfce4-taskmanager.")
        self.assertEqual(desk.keys, [])


class CustomCommandBindingTests(Shortcuts):
    # s3-xfconf-bound-command-denylist. A desktop shortcut may start any script; only the window manager's own
    # actions and the desktop's known launchers are pressed, whatever else a script's name says.
    listing = (SHORTCUTS + "/commands/custom/<Super>F9                 /home/ahmad/bin/deploy.sh --push prod\n"
               "/commands/custom/<Primary><Alt>g           git -C /home/ahmad/Desktop/OS push\n"
               "/commands/custom/<Super>e                  exo-open --launch FileManager\n")

    def test_a_key_bound_to_a_command_that_is_not_the_desktops_own_is_never_pressed(self):
        desk, _wid = _desk(FIREFOX, "Chat — Mozilla Firefox")
        actor = _actor(desk)
        for phrase, keys in (("press super f nine", "Super+F9"), ("press control alt g", "Ctrl+Alt+G")):
            with self.subTest(phrase=phrase):
                said = actor.accept(phrase)
                if said.startswith("Say approve"):
                    said = actor.accept("approve submit" if said.startswith("Say approve submit") else "approve")
                self.assertEqual(said, f"I never press {keys} here: it is bound to a command of its own, which may do "
                                       "anything.")
        self.assertEqual(desk.keys, [])
        records = json.dumps(list(actor.runtime.audit.records))
        self.assertNotIn("deploy", records)
        self.assertNotIn("push", records)
        # The desktop's own launchers and the window manager's actions are pressed as before.
        self.assertEqual(actor.accept("press super e"), "Pressed Super+E in Firefox.")
        self.assertEqual(actor.accept("press control f two"), "Pressed Ctrl+F2 in Firefox.")
        self.assertEqual([keys for _wid, keys in desk.keys], ["super+e", "ctrl+F2"])

class CodeTests(Shortcuts):
    def test_keys_a_program_in_the_terminal_panel_would_take_are_not_pressed_in_vs_code(self):
        desk, _wid = _desk()
        actor = _actor(desk)
        for phrase, keys in (("press control c", "Ctrl+C"), ("press control d", "Ctrl+D"),
                             ("press control backslash", "Ctrl+Backslash")):
            with self.subTest(phrase=phrase):
                self.assertTrue(actor.accept(phrase).startswith(f"In VS Code {keys} would stop a program"))
        self.assertTrue(actor.accept("press f five").startswith("In VS Code F5 runs the project's code"))
        self.assertTrue(actor.accept("press control shift b").startswith("In VS Code Ctrl+Shift+B runs"))
        self.assertEqual((desk.keys, desk.activated), ([], []))

    def test_ctrl_o_is_not_pressed_in_vs_code_since_its_terminal_panel_runs_the_typed_line(self):
        # VS Code passes Ctrl+O to its terminal panel (not in its commands-to-skip-shell list), and zsh's emacs keys
        # bind ^O to accept-line-and-down-history: the half-typed command would run as if Enter were pressed.
        desk, _wid = _desk()
        actor = _actor(desk)
        self.assertEqual(actor.accept("press control o"),
                         "In VS Code Ctrl+O would run the line typed in its terminal panel, as Enter does, and I "
                         "cannot see which part has the keyboard, so I do not press it.")
        # Alt keys reach that shell as well, and zsh binds Alt+A (and Alt+Shift+A) to accept-and-hold. They are
        # refused at once, before the approve submit an Alt letter would otherwise ask for.
        for phrase, keys in (("press alt a", "Alt+A"), ("press alt shift a", "Alt+Shift+A")):
            with self.subTest(phrase=phrase):
                self.assertTrue(actor.accept(phrase).startswith(f"In VS Code {keys} would run the line typed"))
                self.assertEqual(actor.accept("approve submit"), "There is nothing to approve.")
        self.assertEqual((desk.keys, desk.activated), ([], []))
        firefox, page = _desk(FIREFOX, "Docs — Mozilla Firefox")
        self.assertEqual(_actor(firefox).accept("press control o"), "Pressed Ctrl+O in Firefox.")
        self.assertEqual(firefox.keys, [(page, "ctrl+o")])

    def test_no_named_action_presses_a_key_that_press_refuses_in_vs_code(self):
        # A named action must not reach a program in the terminal panel by a key "press" refuses there. After a
        # first chord of Ctrl+K VS Code waits for the second, so the second never reaches the terminal. Desktop
        # shortcuts (Ctrl+F5 is workspace five here) are taken by the window manager before VS Code sees them.
        for action in CATALOG:
            chords = combo_for(action, "vscode").split()
            if chords and not action.bound:
                with self.subTest(action=action.name):
                    self.assertEqual(keyactions._never_here(chords[0], "vscode"), "")
                    self.assertTrue(len(chords) == 1 or chords[0] == "ctrl+k")

    def test_split_the_editor_never_sends_ctrl_backslash_alone(self):
        # Ctrl+Backslash alone quits a program running in VS Code's terminal panel; the Ctrl+K chord stays VS Code's.
        desk, wid = _desk()
        self.assertEqual(_actor(desk).accept("split the editor"),
                         "Pressed Ctrl+K Ctrl+Backslash in VS Code: split editor down.")
        self.assertEqual(desk.keys, [(wid, "ctrl+k"), (wid, "ctrl+backslash")])

    def test_vs_code_keys_read_as_xdotool_keys(self):
        cases = {"ctrl+shift+e": "ctrl+shift+e", "ctrl+k ctrl+h": "ctrl+k ctrl+h", "ctrl+`": "ctrl+grave",
                 "ctrl+numpad0": "ctrl+KP_0", "shift+f3": "shift+F3", "ctrl+\\": "ctrl+backslash",
                 "ctrl+pagedown": "ctrl+Next", "shift+alt+f": "alt+shift+f", "hyper+x": ""}
        for key, combo in cases.items():
            with self.subTest(key=key):
                self.assertEqual(keyactions.code_key(key), combo)

    def test_a_key_the_keybindings_file_changes_is_not_pressed_for_a_named_action(self):
        keyactions.CODE_KEYBINDINGS.write_text(
            '// Place your key bindings in this file to override the defaults\n[\n'
            '  { "key": "ctrl+shift+e", "command": "-workbench.view.explorer" },\n'
            '  { "key": "ctrl+`", "command": "workbench.action.terminal.focus" }\n]\n', encoding="utf-8")
        desk, wid = _desk()
        actor = _actor(desk)
        self.assertEqual(actor.accept("focus explorer"), "Your VS Code keybindings.json changes Ctrl+Shift+E, so I do "
                                                         "not press it for explorer. Say press and the keys you want.")
        self.assertTrue(actor.accept("toggle the terminal").startswith(
            "Your VS Code keybindings.json changes Ctrl+Backtick"))
        self.assertEqual(actor.accept("show the problems"), "Pressed Ctrl+Shift+M in VS Code: problems.")
        # Keys said by name are refused too: what the file binds them to is not read (s3-press-keys-ignores-vscode-bindings).
        self.assertEqual(actor.accept("press control shift e"), "Your VS Code keybindings.json changes Ctrl+Shift+E, "
                                                                "so I do not know what it does there. Nothing was "
                                                                "pressed.")
        self.assertEqual(desk.keys, [(wid, "ctrl+shift+m")])

    def test_a_key_the_keybindings_file_binds_is_not_pressed_by_name(self):
        # s3-press-keys-ignores-vscode-bindings. Ctrl+Alt+P bound to git.push would push at tier 1.
        keyactions.CODE_KEYBINDINGS.write_text(
            '[\n  { "key": "ctrl+alt+p", "command": "git.push" }\n]\n', encoding="utf-8")
        desk, wid = _desk()
        actor = _actor(desk)
        self.assertEqual(actor.accept("press control alt p"), "Your VS Code keybindings.json changes Ctrl+Alt+P, so I "
                                                              "do not know what it does there. Nothing was pressed.")
        self.assertEqual(desk.keys, [])
        # Keys it does not name are pressed as before, and the same keys elsewhere.
        self.assertEqual(actor.accept("press control shift p"), "Pressed Ctrl+Shift+P in VS Code.")
        firefox, page = _desk(FIREFOX, "Docs — Mozilla Firefox")
        self.assertEqual(_actor(firefox).accept("press control alt p"), "Pressed Ctrl+Alt+P in Firefox.")
        self.assertEqual((desk.keys, firefox.keys), ([(wid, "ctrl+shift+p")], [(page, "ctrl+alt+p")]))

    def test_the_same_keys_are_pressed_elsewhere(self):
        desk, wid = _desk(FIREFOX, "Docs — Mozilla Firefox")
        actor = _actor(desk)
        self.assertEqual(actor.accept("press control c"), "Pressed Ctrl+C in Firefox.")
        self.assertEqual(actor.accept("press f five"), "Pressed F5 in Firefox.")
        self.assertEqual(desk.keys, [(wid, "ctrl+c"), (wid, "F5")])


class NeverBoundTests(Shortcuts):
    # The workspace-one action bound to a text-console switch: the binding is read, the keys are still never pressed.
    listing = SHORTCUTS.replace("/xfwm4/custom/<Primary>F1 ", "/xfwm4/custom/<Primary><Alt>F1 ")

    def test_a_desktop_action_bound_to_a_never_key_is_not_pressed(self):
        self.assertEqual(parse_shortcuts(self.listing)["ctrl+alt+F1"], "workspace_1_key")
        desk, _wid = _desk()
        self.assertEqual(_actor(desk).accept("go to workspace one"),
                         "I never press Ctrl+Alt+F1: it switches to a text console.")
        self.assertEqual((desk.keys, desk.activated), ([], []))


class PointerTests(Shortcuts):
    def test_places_are_a_tenth_in_from_the_edges_and_kept_on_the_screen(self):
        rect = (100, 50, 1000, 500)
        self.assertEqual(place_point(rect, "centre"), (600, 300))
        self.assertEqual(place_point(rect, "top left"), (200, 100))
        self.assertEqual(place_point(rect, "bottom right"), (1000, 500))
        self.assertEqual(place_point(rect, "right"), (1000, 300))
        self.assertEqual(clamp((-40, 2000), (1920, 1080)), (0, 1079))
        self.assertEqual(clamp((2500, 10), (1920, 1080)), (1919, 10))

    def test_move_the_mouse_to_a_place_of_the_window_or_the_screen(self):
        desk = KeyDesk()
        desk.add(CODE, "parse.py - OS - Visual Studio Code", (100, 50, 1000, 500))
        actor = _actor(desk)
        self.assertEqual(actor.accept("move the mouse to the top left"), "The pointer is at the top left of VS Code.")
        self.assertEqual(desk.here, (200, 100))
        self.assertTrue(_last(actor)["verified"])
        self.assertEqual(actor.accept("move the mouse to the bottom right of the screen"),
                         "The pointer is at the bottom right of the screen.")
        self.assertEqual(desk.here, (1728, 972))

    def test_steps_of_fifty_pixels_stop_at_the_screen_edge(self):
        desk, _wid = _desk()
        desk.here = (500, 100)
        actor = _actor(desk)
        self.assertEqual(actor.accept("move the mouse up three"), "Moved the pointer up 100 pixels.")
        self.assertEqual(desk.here, (500, 0))
        self.assertEqual(actor.accept("move the mouse up"), "The pointer is already at the top edge of the screen.")
        self.assertFalse(_last(actor)["verified"])
        self.assertEqual(actor.accept("move the mouse right four steps"), "Moved the pointer right 200 pixels.")
        self.assertEqual(desk.here, (700, 0))


class ClickTests(Shortcuts):
    def _click_desk(self, words):
        desk, wid = _desk(FIREFOX, "Results — Mozilla Firefox")
        desk.under = wid
        desk.here = (130, 210)
        return desk, wid, _actor(desk, screen=ControlScreen(words))

    def test_a_plain_word_under_the_pointer_is_clicked_at_tier_one(self):
        desk, wid, actor = self._click_desk([_word("Open", 100, 200)])
        desk.on_click = lambda button: desk.set_title(wid, "Opened — Mozilla Firefox")
        self.assertEqual(actor.accept("click here"), "Clicked open in Firefox.")
        self.assertEqual(desk.buttons, [(1, 1, (130, 210))])
        self.assertTrue(_last(actor)["verified"])

    def test_a_click_after_which_its_window_is_no_longer_shown_is_unconfirmed(self):
        # The shared verdict (voice_os.visualcheck.judge): another window in front after the window went away proves
        # nothing about what the click did.
        desk, wid, actor = self._click_desk([_word("Open", 100, 200)])
        other = desk.add(MOUSEPAD, "notes.txt - Mousepad")
        # Behind the window in use.
        desk.order.remove(other)
        desk.order.insert(0, other)

        def close(_button):
            desk.windows[wid]["hidden"] = True
            desk.active = other

        desk.on_click = close
        self.assertEqual(actor.accept("click here"), "I clicked open in Firefox, and then its window was no longer "
                                                     "shown, so I cannot confirm what the click did. Check it before "
                                                     "trying again.")
        self.assertEqual(len(desk.buttons), 1)
        record = _last(actor)
        self.assertEqual((record["capability"], record["verified"], record["evidence"]),
                         ("click_pointer", False, "window gone after click"))

    def test_a_word_that_sends_is_not_clicked_from_the_pointer(self):
        for phrase in ("click here", "click anyway", "double click"):
            with self.subTest(phrase=phrase):
                desk, _wid, actor = self._click_desk([_word("Send", 100, 200)])
                said = actor.accept(phrase)
                if said.startswith("Say approve"):
                    said = actor.accept("approve submit" if said.startswith("Say approve submit") else "approve")
                self.assertEqual(said, "The pointer is on send. Say click send; I will ask for approve submit.")
                self.assertEqual(desk.buttons, [])

    def test_a_middle_click_is_never_done_since_it_pastes_the_selection(self):
        # On X11 a middle click pastes the selection into the field or terminal under the pointer: VS Code's
        # editor and its terminal panel (middleClickBehavior "default" pastes on Linux) and Firefox's text boxes.
        desk, wid = _desk()
        desk.under, desk.here = wid, (130, 210)
        actor = _actor(desk, screen=ControlScreen([_word("main", 100, 200)]))
        for phrase in ("middle click", "middle click here"):
            with self.subTest(phrase=phrase):
                self.assertEqual(actor.accept(phrase), keyactions.MIDDLE)
        self.assertEqual(actor.accept("approve"), "There is nothing to approve.")
        self.assertEqual(desk.buttons, [])
        # A planned middle click fails the argument check and is never pressed.
        arguments = {"button": "middle", "mode": "word", **UNBOUND_WINDOW}
        self.assertIsNotNone(validate(CAPABILITIES["click_pointer"], arguments))
        self.assertEqual(tier_for("click_pointer", arguments, CAPABILITIES), 4)

    def test_an_icon_that_sends_or_deletes_is_not_clicked_by_its_accessible_name(self):
        # No screen word is under the pointer, but the accessibility tree names the icon button there.
        for name, phrase in (("Send", "click anyway"), ("Delete", "double click"), ("Send message", "click here")):
            with self.subTest(name=name, phrase=phrase):
                desk, wid = _desk(FIREFOX, "Chat — Mozilla Firefox")
                desk.under, desk.here = wid, (130, 210)
                screen = NamedScreen([], [Control("push button", name, 110, 195, 40, 30),
                                          Control("panel", "Composer", 0, 0, 1000, 800)])
                actor = _actor(desk, screen=screen)
                said = actor.accept(phrase)
                if said.startswith("Say approve"):
                    said = actor.accept("approve submit" if said.startswith("Say approve submit") else "approve")
                spoken = name.lower()
                self.assertEqual(said, f"The pointer is on {spoken}. Say click {spoken}; I will ask for approve submit.")
                self.assertEqual(desk.buttons, [])

    def test_an_icon_with_a_plain_accessible_name_is_clicked_as_before(self):
        desk, wid = _desk(FIREFOX, "Chat — Mozilla Firefox")
        desk.under, desk.here = wid, (130, 210)
        desk.on_click = lambda button: desk.set_title(wid, "Search — Mozilla Firefox")
        actor = _actor(desk, screen=NamedScreen([], [Control("push button", "Search", 110, 195, 40, 30)]))
        self.assertTrue(actor.accept("click anyway").startswith("Say approve submit"))
        self.assertEqual(actor.accept("approve submit"), "Clicked at the pointer in Firefox.")
        self.assertEqual(desk.buttons, [(1, 1, (130, 210))])

    def test_a_menu_item_is_judged_by_its_own_words_not_the_control_beneath_the_menu(self):
        # The window's accessibility tree still lists the Delete button the open menu covers.
        desk, wid = _desk(FIREFOX, "Mail — Mozilla Firefox")
        desk.active, desk.menus, desk.under, desk.here = wid, [900], 900, (130, 210)
        desk.on_click = lambda button: desk.menus.clear()
        screen = NamedScreen([_word("Copy", 100, 200)], [Control("push button", "Delete", 110, 195, 40, 30)])
        self.assertEqual(_actor(desk, screen=screen).accept("click here"), "Clicked copy in Firefox.")
        self.assertEqual(desk.buttons, [(1, 1, (130, 210))])

    def test_a_robot_check_named_only_by_accessibility_is_not_clicked(self):
        desk, wid = _desk(FIREFOX, "Sign up — Mozilla Firefox")
        desk.under, desk.here = wid, (130, 210)
        actor = _actor(desk, screen=NamedScreen([], [Control("check box", "I'm not a robot", 110, 195, 40, 30)]))
        actor.accept("click anyway")
        self.assertEqual(actor.accept("approve submit"),
                         "That is a robot check, which I do not answer, so I did not click.")
        self.assertEqual(desk.buttons, [])

    def test_a_robot_check_is_never_clicked(self):
        words = [_word("I'm", 100, 200, width=20), _word("not", 125, 200, width=25), _word("a", 155, 200, width=8),
                 _word("robot", 167, 200, width=40)]
        for phrase in ("click here", "click anyway", "double click"):
            with self.subTest(phrase=phrase):
                desk, _wid, actor = self._click_desk(words)
                said = actor.accept(phrase)
                if said.startswith("Say approve"):
                    said = actor.accept("approve submit" if said.startswith("Say approve submit") else "approve")
                self.assertEqual(said, "That is a robot check, which I do not answer, so I did not click.")
                self.assertEqual(desk.buttons, [])

    def test_nothing_is_clicked_or_pressed_on_a_robot_check_page(self):
        desk, wid, actor = self._click_desk([_word("Continue", 100, 200)])
        desk.set_title(wid, "Just a moment... — Mozilla Firefox")
        self.assertEqual(actor.accept("click here"), "That is a robot check, which I do not answer, so I did not click.")
        self.assertEqual(actor.accept("press tab"),
                         "This page is a robot check, which I do not answer, so I pressed nothing.")
        self.assertEqual((desk.buttons, desk.keys), ([], []))

    def test_the_file_manager_never_clicks_a_launcher_script_or_program_open(self):
        # Single-click is on here, so a click in the file manager opens what it is on.
        cases = (([_word("Handy.desktop", 100, 200, width=120)], (130, 210)),
                 ([_word("tools.sh", 100, 200, width=80)], (130, 210)),
                 ([_word("My", 100, 200, width=20), _word("App.AppImage", 125, 200, width=110)], (105, 210)))
        for words, here in cases:
            with self.subTest(words=words[-1].text):
                desk, wid = _desk(FILES, "Desktop - File Manager")
                desk.under, desk.here = wid, here
                said = _actor(desk, screen=ControlScreen(words)).accept("click here")
                self.assertTrue(said.startswith("In the file manager a click opens"), said)
                self.assertEqual(desk.buttons, [])
        # The pointer on a launcher's icon, its name drawn under it: nothing readable says what would open.
        for phrase in ("double click", "click anyway", "click here"):
            with self.subTest(phrase=phrase):
                desk, wid = _desk(FILES, "Desktop - File Manager")
                desk.under, desk.here = wid, (130, 210)
                actor = _actor(desk, screen=ControlScreen([_word("Handy.desktop", 100, 260, width=120)]))
                said = actor.accept(phrase)
                if said.startswith("Say approve"):
                    said = actor.accept("approve submit" if said.startswith("Say approve submit") else "approve")
                self.assertEqual(said, "In the file manager a click opens what it is on, and no name is under the "
                                       "pointer to show what that is, so I did not click. Point at its name, then "
                                       "say click here.")
                self.assertEqual(desk.buttons, [])
        desk, wid = _desk(FILES, "Desktop - File Manager")
        desk.under, desk.here = wid, (130, 210)
        desk.on_click = lambda button: desk.set_title(wid, "notes.txt - Mousepad")
        actor = _actor(desk, screen=ControlScreen([_word("notes.txt", 100, 200, width=80)]))
        self.assertEqual(actor.accept("click here"), "Clicked notes txt in the file manager.")
        self.assertEqual(desk.buttons, [(1, 1, (130, 210))])

    def test_screen_words_that_may_hold_a_secret_are_not_said_or_logged(self):
        desk, wid, actor = self._click_desk([_word("sk-proj-abcdefgh12345678", 100, 200, width=200)])
        desk.on_click = lambda button: desk.set_title(wid, "Changed — Mozilla Firefox")
        self.assertEqual(actor.accept("click here"), "Clicked at the pointer in Firefox.")
        desk, _wid, actor = self._click_desk([_word("Delete", 100, 200), _word("token=abcdefgh", 165, 200, width=90)])
        self.assertEqual(actor.accept("click here"), "The pointer is on a control that sends, pays or deletes. Say "
                                                     "click and its words; I will ask for approve submit.")
        self.assertEqual(desk.buttons, [])
        self.assertNotIn("abcdefgh", json.dumps(list(actor.runtime.audit.records)))

    def test_nothing_readable_needs_click_anyway_and_an_approval(self):
        desk, wid, actor = self._click_desk([_word("Elsewhere", 600, 600)])
        self.assertEqual(actor.accept("click here"), "Nothing readable is under the pointer, so I did not click. "
                                                     "Say click anyway, and I will ask for approve submit.")
        self.assertEqual(desk.buttons, [])
        self.assertEqual(actor.accept("click anyway"),
                         "Say approve submit to click where the pointer is in the window titled Results — Mozilla "
                         "Firefox, though nothing readable is there.")
        desk.on_click = lambda button: desk.set_title(wid, "Changed — Mozilla Firefox")
        self.assertEqual(actor.accept("approve submit"), "Clicked at the pointer in Firefox.")
        self.assertEqual(desk.buttons, [(1, 1, (130, 210))])

    def test_a_control_nothing_names_waits_for_approve_submit(self):
        # s1-click-anyway-unnamed-control. An icon-only Send, Delete or Sync button that neither the screen nor the
        # accessibility tree names reads as nothing, so a plain "approve" must not press it.
        desk, wid = _desk(FIREFOX, "Chat — Mozilla Firefox")
        desk.under, desk.here = wid, (130, 210)
        desk.on_click = lambda button: desk.set_title(wid, "Sent — Mozilla Firefox")
        actor = _actor(desk, screen=NamedScreen([], []))
        self.assertEqual(actor.accept("click anyway"),
                         "Say approve submit to click where the pointer is in the window titled Chat — Mozilla "
                         "Firefox, though nothing readable is there.")
        self.assertEqual(actor.accept("approve"), "Say approve submit.")
        self.assertEqual(desk.buttons, [])
        self.assertEqual(actor.accept("approve submit"), "Clicked at the pointer in Firefox.")
        self.assertEqual(desk.buttons, [(1, 1, (130, 210))])
        # A double click on it is refused: nothing says what it opens or sends.
        desk.buttons.clear()
        said = actor.accept("double click")
        if said.startswith("Say approve"):
            said = actor.accept("approve")
        self.assertEqual(said, "Nothing readable is under the pointer, so I did not double-click. Say click anyway, "
                               "and I will ask for approve submit.")
        self.assertEqual(desk.buttons, [])

    def test_a_read_without_letters_is_nothing_readable(self):
        # A message count or badge ("2", "+") drawn on an icon button names nothing it does.
        for text in ("2", "+", "12"):
            with self.subTest(text=text):
                desk, _wid, actor = self._click_desk([_word(text, 100, 200)])
                self.assertEqual(actor.accept("click here"), "Nothing readable is under the pointer, so I did not "
                                                             "click. Say click anyway, and I will ask for approve "
                                                             "submit.")
                self.assertEqual(desk.buttons, [])

    def test_no_click_when_the_pointer_is_over_another_window_or_a_terminal(self):
        desk, _wid, actor = self._click_desk([_word("Open", 100, 200)])
        desk.under = desk.panel
        self.assertEqual(actor.accept("click here"),
                         "The pointer is not over Firefox, so I did not click. Say move the mouse to the centre.")
        terminal_desk, terminal = _desk(TERMINAL, "ahmad@acer: ~")
        terminal_desk.under = terminal
        self.assertEqual(_actor(terminal_desk).accept("right click"), "I will not click in the terminal.")
        self.assertEqual(desk.buttons + terminal_desk.buttons, [])

    def test_a_right_click_that_opens_a_menu_is_seen(self):
        desk, _wid, actor = self._click_desk([])
        desk.on_click = lambda button: desk.menus.append(900)
        self.assertEqual(actor.accept("right click"), "Right-clicked in Firefox.")
        self.assertEqual(desk.buttons, [(3, 1, (130, 210))])
        self.assertEqual(_last(actor)["evidence"], "a menu opened or closed")

    def test_an_item_in_an_open_menu_is_clicked_without_closing_the_menu(self):
        desk, wid, actor = self._click_desk([_word("Copy", 100, 200)])
        desk.active = wid
        desk.menus = [900]
        desk.under = 900
        desk.on_click = lambda button: desk.menus.clear()
        self.assertEqual(actor.accept("click here"), "Clicked copy in Firefox.")
        self.assertEqual(desk.activated, [])

    def test_a_click_that_changes_nothing_is_reported_and_unconfirmed(self):
        desk, _wid, actor = self._click_desk([_word("Open", 100, 200)])
        self.assertEqual(actor.accept("click here"),
                         "I clicked open in Firefox, but nothing visible changed. Check it before trying again.")
        entry = _last(actor)
        self.assertEqual((entry["verified"], entry["evidence"]), (False, "nothing changed after click"))

    def test_the_word_under_the_pointer_is_found_in_screen_coordinates(self):
        words = [Word("Big", 0, 0, 400, 400, 95.0, (1, 1, 1), 10, 20), Word("Small", 90, 90, 40, 20, 95.0, (1, 1, 2), 10, 20)]
        self.assertEqual(word_under(words, 120, 115).text, "Small")
        self.assertEqual(word_under(words, 300, 300).text, "Big")
        self.assertIsNone(word_under(words, 5, 5))


class ScrollTests(Shortcuts):
    def test_the_wheel_turns_where_the_pointer_is_over_the_window(self):
        desk, wid = _desk()
        desk.under = wid
        actor = _actor(desk)
        self.assertEqual(actor.accept("scroll down five times"), "Scrolled down 5 times in VS Code.")
        self.assertEqual(desk.wheels, [(5, 25, (500, 400))])
        self.assertEqual(desk.moves, [])
        self.assertEqual(actor.accept("scroll left"), "Scrolled left in VS Code.")
        self.assertEqual(desk.wheels[-1][:2], (6, 5))

    def test_elsewhere_the_wheel_turns_at_the_window_centre_and_the_pointer_comes_back(self):
        desk = KeyDesk()
        wid = desk.add(CODE, "parse.py - OS - Visual Studio Code", (100, 50, 1000, 500))
        desk.under, desk.under_at[(600, 300)] = desk.panel, wid
        self.assertEqual(_actor(desk).accept("scroll up twice"), "Scrolled up twice in VS Code.")
        self.assertEqual(desk.wheels, [(4, 10, (600, 300))])
        self.assertEqual(desk.moves, [(600, 300), (500, 400)])

    def test_no_wheel_turns_where_another_window_covers_the_centre(self):
        # The wheel turns the window under the pointer: at the centre of VS Code, the window in use, another window
        # kept on top covers it.
        desk = KeyDesk()
        desk.add(CODE, "parse.py - OS - Visual Studio Code", (100, 50, 1000, 500))
        other = desk.add(FIREFOX, "Docs — Mozilla Firefox", (500, 200, 300, 300))
        desk.order = [other, *[wid for wid in desk.order if wid != other]]
        desk.under, desk.under_at[(600, 300)] = desk.panel, other
        self.assertEqual(_actor(desk).accept("scroll up twice"),
                         "Another window covers the middle of VS Code, so I did not scroll.")
        self.assertEqual(desk.wheels, [])
        self.assertEqual(desk.here, (500, 400))

    def test_the_terminal_scrolls_by_its_own_keys(self):
        desk, wid = _desk(TERMINAL, "ahmad@acer: ~")
        desk.on_key = lambda combo: setattr(desk, "picture", desk.picture + SCROLLED)
        actor = _actor(desk)
        self.assertEqual(actor.accept("scroll up three times"), "Scrolled up 3 times in the terminal.")
        self.assertEqual(desk.keys, [(wid, "shift+Prior")] * 3)
        self.assertEqual(desk.wheels, [])
        self.assertEqual(actor.accept("scroll left"), "I scroll the terminal only up or down.")

    def test_the_terminal_scroll_stops_when_the_terminal_loses_the_keyboard(self):
        desk = KeyDesk()
        other = desk.add(CODE, "parse.py - OS - Visual Studio Code")
        wid = desk.add(TERMINAL, "ahmad@acer: ~")
        desk.active = desk.panel
        desk.on_key = lambda combo: setattr(desk, "active", other)
        self.assertEqual(_actor(desk).accept("scroll up three times"),
                         "The terminal lost the keyboard after 1 of 3 key presses, so I stopped.")
        self.assertEqual(desk.keys, [(wid, "shift+Prior")])

    def test_a_blinking_caret_is_not_a_scroll(self):
        # Nothing scrolls, but the caret's cell of the 32x32 picture blinks 9 grey levels lighter in between.
        desk, wid = _desk()
        desk.under = wid
        desk.wheel = lambda button, clicks: None
        frames = itertools.cycle([b"\x80" * 16, b"\x89" + b"\x80" * 15])
        desk.thumbnail = lambda window: next(frames)
        actor = _actor(desk)
        self.assertEqual(actor.accept("scroll down twice"), "I scrolled down in VS Code, but nothing moved. "
                                                           "It may be at the end.")
        entry = _last(actor)
        self.assertEqual((entry["verified"], entry["evidence"]), (False, "the window did not move"))

    def test_a_scroll_that_moves_nothing_says_so(self):
        desk, wid = _desk()
        desk.under = wid
        desk.wheel = lambda button, clicks: None
        actor = _actor(desk)
        self.assertEqual(actor.accept("scroll down twice"), "I scrolled down in VS Code, but nothing moved. "
                                                           "It may be at the end.")
        self.assertFalse(_last(actor)["verified"])


class WhatCanIDoTests(Shortcuts):
    def test_the_window_in_front_lists_its_own_phrases_first(self):
        desk, _wid = _desk()
        actor = _actor(desk)
        said = actor.accept("what can i do here")
        self.assertTrue(said.startswith("In VS Code you can say: focus explorer, show the search view,"))
        self.assertIn("more: say what else can I do here.", said)
        self.assertEqual(said.split(": ", 1)[1].count(", ") + 1, 12)
        more = actor.accept("what else can i do here")
        self.assertTrue(more.startswith("Also in VS Code you can say:"))
        self.assertTrue(_last(actor)["verified"])
        self.assertEqual(desk.keys, [])

    def test_each_place_lists_only_what_it_has(self):
        firefox, terminal = can_do("firefox"), can_do("terminal")
        self.assertNotIn("focus explorer", firefox)
        self.assertIn("show the history", firefox)
        self.assertIn("go to tab three", firefox)
        self.assertIn("next terminal tab", terminal)
        self.assertNotIn("select all", terminal)
        self.assertNotIn("go to tab three", terminal)
        self.assertNotIn("undo", can_do("thunar"))
        self.assertIn("switch window", can_do("desktop"))

    def test_nothing_listed_is_refused_in_that_place(self):
        # No click in a terminal; with no window in use, nothing needs a window.
        self.assertFalse({"click here", "right click"} & set(can_do("terminal")))
        self.assertIn("scroll down five times", can_do("terminal"))
        desktop = can_do("desktop")
        self.assertFalse(set(keyactions._GENERAL) & set(desktop))
        self.assertIn("move the mouse to the centre of the screen", desktop)
        desk = KeyDesk()
        actor = _actor(desk)
        self.assertEqual(actor.accept("move the mouse to the centre of the screen"),
                         "The pointer is at the centre of the screen.")
        for phrase in ("click here", "right click", "scroll down five times", "press escape",
                       "move the mouse to the centre"):
            with self.subTest(phrase=phrase):
                self.assertTrue(actor.accept(phrase).startswith("I cannot see a window"))


class DesktopMethodTests(unittest.TestCase):
    @with_grant("pointer")
    def test_pointer_window_screen_size_and_workspace_are_read_from_xdotool_and_xprop(self):
        import subprocess

        outputs = {
            "getmouselocation": b"X=1081\nY=600\nSCREEN=0\nWINDOW=65011735\n",
            "getdisplaygeometry": b"1920 1080\n",
            "_NET_CURRENT_DESKTOP": b"_NET_CURRENT_DESKTOP(CARDINAL) = 2\n",
        }
        calls = []

        class Fake(Desktop):
            def _run(self, args, **_kw):
                calls.append(args)
                out = next((value for key, value in outputs.items() if key in args), b"")
                return subprocess.CompletedProcess(args, 0, out, b"")

        desk = Fake(motion=keyactions_motion())
        self.assertEqual(desk.pointer_window(), 65011735)
        self.assertEqual(desk.screen_size(), (1920, 1080))
        self.assertEqual(desk.workspace(), 2)
        desk.press_button(3)
        desk.wheel(7, 5)
        self.assertIn(["xdotool", "click", "--repeat", "1", "--delay", "80", "3"], calls)
        self.assertEqual(calls[-1][:4], ["xdotool", "click", "--repeat", "5"])


def keyactions_motion():
    from voice_os.motion import MotionSettings

    return MotionSettings(animate=False)


# Security batch sec-s1-keys-and-menu-tiers (2026-11-08). Each class names the finding it reproduces, through what is
# said and what reaches the fake desktop, so it also runs against the code before the fixes.


class DeleteAndMnemonicTests(Shortcuts):
    """s1-delete-and-alt-letter-tier-2. Delete deletes what is selected (Shift+Delete for good) and Alt with a letter
    presses a dialog's button by its underlined letter ("Don't Save", Send, a wiki's Save page): both wait for approve
    submit. Delete is never pressed in a file manager or a mail program, and a key above tier 1 is pressed once."""

    def test_delete_and_alt_with_a_letter_wait_for_approve_submit(self):
        for combo in ("Delete", "shift+Delete", "ctrl+Delete", "ctrl+shift+Delete", "alt+s", "alt+d", "alt+shift+s"):
            with self.subTest(combo=combo):
                self.assertEqual(press_tier(combo), 3)
        # Backspace still erases at tier 2; Alt with a digit or an arrow is still a tab or a folder step.
        self.assertEqual((press_tier("BackSpace"), press_tier("alt+3"), press_tier("alt+Up")), (2, 1, 1))

    def test_a_dialog_button_pressed_by_its_letter_is_not_pressed_on_approve(self):
        title = "Compose: Re: the invoice — Mozilla Firefox"
        desk, wid = _desk(FIREFOX, title)
        actor = _actor(desk)
        asked = actor.accept("press alt s")
        approved = actor.accept("approve")
        self.assertEqual(desk.keys, [])
        self.assertEqual((asked, approved),
                         (f"Say approve submit to press Alt+S in the window titled {title}.", "Say approve submit."))
        self.assertEqual(actor.accept("approve submit"), "Pressed Alt+S in Firefox.")
        self.assertEqual(desk.keys, [(wid, "alt+s")])

    def test_delete_is_never_pressed_in_a_file_manager_or_a_mail_program(self):
        files = "In the file manager Delete moves files to the trash or deletes them, so I never press it."
        mail = ("In the mail program Delete moves the selected messages to the trash or deletes them, so I never "
                "press it.")
        places = (("org.gnome.Nautilus org.gnome.Nautilus", "Downloads", files), ("caja Caja", "Downloads", files),
                  ("pcmanfm Pcmanfm", "Downloads", files), ("dolphin org.kde.dolphin", "Downloads — Dolphin", files),
                  ("nemo Nemo", "Downloads", files),
                  ("Mail thunderbird_thunderbird", "Inbox - Mozilla Thunderbird", mail),
                  ("evolution Evolution", "Inbox - Evolution", mail), ("geary org.gnome.Geary", "Inbox", mail))
        for cls, title, refusal in places:
            for phrase in ("press shift delete", "press the delete key", "press control delete"):
                with self.subTest(cls=cls, phrase=phrase):
                    desk, _wid = _desk(cls, title)
                    actor = _actor(desk)
                    said = actor.accept(phrase)
                    for word in ("approve", "approve submit"):
                        if said.startswith("Say approve"):
                            said = actor.accept(word)
                    self.assertEqual(desk.keys, [])
                    self.assertEqual(said, refusal)

    def test_a_key_above_tier_one_is_pressed_once_at_a_time(self):
        # One approval used to press Backspace (in a mail program, a delete key) up to 20 times.
        desk, _wid = _desk(FIREFOX, "Inbox — Mozilla Firefox")
        actor = _actor(desk)
        said = actor.accept("press back space five times")
        if said.startswith("Say approve"):
            said = actor.accept("approve")
        self.assertEqual(desk.keys, [])
        self.assertEqual(said, "I press Backspace only once at a time, and only after you say approve.")
        self.assertEqual(parse("press back space five times").text,
                         "I press Backspace only once at a time, and only after you say approve.")
        self.assertEqual(parse("press the delete key twenty times").text,
                         "I press Delete only once at a time, and only after you say approve submit.")
        self.assertIsNotNone(validate(CAPABILITIES["press_keys"], {"keys": "BackSpace", "times": "5", **UNBOUND_WINDOW}))
        self.assertEqual(parse("press tab three times").extra["times"], "3")


class ListScreen(ControlScreen):
    """No words on the screen; the lists the window shows, as accessibility reads them (voice_os.options)."""

    def __init__(self, lists):
        super().__init__([])
        self.lists = lists

    def accessible_lists(self, wid, wait=2.0):
        return list(self.lists)


class CodeEnterTests(Shortcuts):
    """s1-vscode-return-approval-not-bound-to-pending-item. In VS Code Enter runs whatever has the keyboard: the
    command a quick pick shows, a commit in source control, the line typed in its terminal panel. Voice OS cannot name
    which, so no "press Enter in VS Code" approval is asked or spent (voice_os.choose refuses a quick pick's items)."""

    def test_enter_is_not_pressed_in_vs_code_while_a_quick_pick_shows_git_push(self):
        push = Item("list item", "Git: Push", 300, 40, 600, 22, selected=True)
        picker = ItemList("list box", "Type the name of a command to run.", 300, 0, 600, 300, (push,), focused=True)
        self.assertTrue(is_quick_pick(picker, "code"))
        desk, _wid = _desk()
        actor = _actor(desk, screen=ListScreen([picker]))
        said = actor.accept("press enter")
        if said.startswith("Say approve submit"):
            said = actor.accept("approve submit")
        self.assertEqual(desk.keys, [])
        self.assertEqual(said, "In VS Code Enter would run whatever has the keyboard: a command in a quick pick, a "
                               "commit in source control or the line typed in its terminal panel, and I cannot see "
                               "which part has it, so I do not press it. Press it yourself.")
        self.assertEqual(actor.accept("approve submit"), "There is nothing to approve.")

    def test_no_enter_or_space_is_pressed_in_vs_code_and_firefox_still_gets_them(self):
        # Ctrl+Enter commits in source control and runs a Jupyter cell; Space presses a focused Commit button.
        desk, _wid = _desk()
        actor = _actor(desk)
        for phrase, keys in (("press control enter", "Ctrl+Enter"), ("press shift enter", "Shift+Enter"),
                             ("press space", "Space")):
            with self.subTest(phrase=phrase):
                said = actor.accept(phrase)
                if said.startswith("Say approve submit"):
                    said = actor.accept("approve submit")
                self.assertTrue(said.startswith(f"In VS Code {keys} would "), said)
        self.assertEqual(desk.keys, [])
        firefox, page = _desk(FIREFOX, "Chat — Mozilla Firefox")
        actor = _actor(firefox)
        self.assertEqual(actor.accept("press enter"), "Say approve submit to press Enter in the window titled Chat — "
                                                      "Mozilla Firefox.")
        self.assertEqual(actor.accept("approve submit"), "Pressed Enter in Firefox.")
        self.assertEqual(firefox.keys, [(page, "Return")])

    def test_ctrl_m_and_ctrl_j_are_enter_and_wait_for_approve_submit(self):
        # s2-ctrl-m-enter-synonym-tier-1. A terminal reads Ctrl+M as Return (^M) and Ctrl+J as a newline (^J), so a
        # terminal on a page runs the line typed there. VS Code keeps both from its terminal panel (its default
        # commandsToSkipShell), so "toggle the panel" (Ctrl+J) stays tier 1 there.
        for combo in ("ctrl+m", "ctrl+j"):
            with self.subTest(combo=combo):
                self.assertEqual(keyactions.press_tier(combo), 3)
        firefox, page = _desk(FIREFOX, "Shell — Mozilla Firefox")
        actor = _actor(firefox)
        for phrase, keys in (("press control m", "Ctrl+M"), ("press control j", "Ctrl+J")):
            with self.subTest(phrase=phrase):
                self.assertEqual(actor.accept(phrase), f"Say approve submit to press {keys} in the window titled "
                                                       "Shell — Mozilla Firefox.")
                self.assertEqual(actor.accept("approve"), "Say approve submit.")
                self.assertEqual(actor.accept("reject"), "Rejected.")
        self.assertEqual(firefox.keys, [])
        self.assertEqual(actor.accept("press control m"), "Say approve submit to press Ctrl+M in the window titled "
                                                          "Shell — Mozilla Firefox.")
        self.assertEqual(actor.accept("approve submit"), "Pressed Ctrl+M in Firefox.")
        self.assertEqual(firefox.keys, [(page, "ctrl+m")])
        command = parse("toggle the panel")
        self.assertEqual(tier_for(command.name, command.extra, CAPABILITIES), 1)

if __name__ == "__main__":
    unittest.main()
