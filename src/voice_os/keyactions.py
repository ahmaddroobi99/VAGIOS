"""The keyboard, the pointer and the wheel by voice, in the apps Ahmad works in, with every tier in code.

Three kinds of command:

- Named actions per app: "focus explorer", "toggle the sidebar", "zoom in twice", "go to tab three", "show hidden
  files", "next workspace", "take a screenshot". Each has its key combination per place (VS Code, Firefox, the file
  manager, Xfce Terminal, Mousepad, any other window, and the desktop itself), a tier, whether it may repeat (1 to
  20 times), and what its check can honestly see afterwards.
- "press <keys>": spoken key names to one xdotool combination ("press control shift p", "press f five", "press
  escape", "hit enter"). Enter, and Space without Ctrl, Alt or Super (both press the button that has the keyboard),
  Delete (it deletes what is selected) and Alt with a letter (a dialog's button) are tier 3; Backspace, close, quit,
  save, cut, undo and redo are tier 2; only tier 1 keys repeat. Delete is never pressed in a file manager or a mail
  program. Logging out, xkill, text consoles and the display settings are never pressed, and
  neither is a letter, digit or punctuation key without Ctrl, Alt or Super, nor a paste key: they would write into
  a field nobody checked, and writing is dictation's, which proves the field first (voice_os.dictation).
- The pointer: "move the mouse to the top left", "move the mouse down three", "click here", "double click", "right
  click", "scroll left", "scroll down five times", and "what can I do here", which lists what the window in front
  understands. There is no middle click: on X11 it pastes the selection into whatever field or terminal is under
  the pointer, as a paste key would.

Keys go to the window in use (voice_os.dictation.window_in_use, which skips the Voice OS window). It is named when the
step is asked (bind_window, voice_os.windows.BOUND: its X id, class and title), so "approve" presses the keys or clicks
in that window or nowhere: when another window is in use by then, or the same window shows another title, nothing is
pressed or clicked. It is brought to the front first, only when it is not already there (activating a window that is
in front closes the menu it has open), and nothing is pressed unless it is in front. A terminal takes only view keys:
zoom, tabs, scrolling, copy (Ctrl+Shift+C) and shortcuts the window manager itself takes, except closing the window;
never Enter, Ctrl+C, Ctrl+D or any typing. VS Code may have its terminal panel holding the keyboard without Voice OS
seeing it, so "press" never sends VS Code Ctrl+C, Ctrl+D or Ctrl+Backslash, nor Ctrl+O or Alt+A (Enter to the shell there), nor
the keys that run the project's code (F5, Ctrl+Shift+B), nor Enter or Space: they run or press whatever has the
keyboard (a quick pick's command, a commit, the terminal's line), which no approval could name. Run dialogs (xfrun4) are never opened by a key. A click always lands where the pointer already is,
and only when the pointer is over that window or a menu it has open; it never answers a robot check.

The key combinations are the ones bound on this machine, read on 2026-11-01:

- VS Code 1.143.1 has no keybindings.json, so its Linux defaults apply (a key such a file later binds or unbinds is
  not pressed for a named action, see code_rebound). They were decoded from its workbench bundle
  (/usr/share/code/resources/app/out/vs/workbench/workbench.desktop.main.js, KeyMod CtrlCmd 2048, Shift 1024,
  Alt 512, KeyA 31): Show Output is Ctrl+K Ctrl+H on Linux (Ctrl+Shift+U elsewhere), Go Back is Ctrl+Alt+Minus,
  Go Forward Ctrl+Shift+Minus, Reset Zoom Ctrl+Numpad0 (Ctrl+0 focuses the side bar), Format Document
  Ctrl+Shift+I, Open Editor At Index N Alt+N.
- Thunar and Mousepad accels.scm hold only defaults (Thunar's own F4 and Ctrl+Shift+F custom actions are not used);
  xfce4-terminal 1.1.5 uses its defaults.
- Desktop shortcuts are not assumed: they are read from ``xfconf-query -c xfce4-keyboard-shortcuts -l -v`` when a
  desktop action runs (here: Alt+Tab cycles windows, Ctrl+Alt+Left/Right change workspace, Ctrl+F1..F12 go to a
  workspace, Super+D shows the desktop, Ctrl+Escape opens the Whisker menu, Print starts xfce4-screenshooter,
  Ctrl+Alt+L locks). A desktop action whose shortcut is not bound is not pressed, and any key bound to logging out,
  xkill, a power or settings command is never pressed.

Checks never claim an effect Voice OS cannot see: a tab or editor switch must change the title, a window switch
must bring another window to the front, a workspace switch must change the workspace number, a scroll must move the
window's picture, a click must change something visible. "save the file" is confirmed only by the file written on
disk while the title shows no unsaved changes; a Save As or overwrite window opening instead is not a save and is
left to the person, and no evidence leaves the save unconfirmed (_check_save). Other keys are reported as pressed,
with the window still in front as the only evidence.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import time
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any

from voice_os.clicks import (
    _PIXEL_STEP, _PIXELS_CHANGED, CHANGE_SECONDS, WINDOW_GONE, _accessible, control_text, tier_for_label,
)
from voice_os.dictation import OWN_TITLES, Target, window_in_use
from voice_os.packs import Match, Pack, PackCapability
from voice_os.pagecontrol import robot_check
from voice_os.screen import Word
from voice_os.visualcheck import CHANGED, GONE, judge, take
from voice_os.text import number_word
from voice_os.windows import BOUND, UNBOUND, binding, bound_ok, moved, unbound, window_said

ANY = "any"
VSCODE = "vscode"
FIREFOX = "firefox"
THUNAR = "thunar"
TERMINAL = "terminal"
MOUSEPAD = "mousepad"
DESKTOP = "desktop"
_LABELS = {VSCODE: "VS Code", FIREFOX: "Firefox", THUNAR: "the file manager", TERMINAL: "the terminal",
           MOUSEPAD: "Mousepad", DESKTOP: "the desktop"}

# What a check can see after the keys.
FRONT = "front"          # nothing but the window that got the keys, still in front
TITLE = "title"          # the window title changes (tab, editor, folder switches)
WINDOW = "window"        # another window comes to the front (window switch, menu, dialog, new window)
WORKSPACE = "workspace"  # the workspace number changes
SAVED = "saved"          # the file is written: the file on disk changes and the title shows no unsaved changes

MAX_TIMES = 20
MAX_SAID = 12
# Seconds a check waits for the title, the window in front or the workspace to change. Tests shorten them.
KEY_WAIT = 2.0
CLICK_WAIT = CHANGE_SECONDS
SCROLL_SETTLE = 0.3
# The pointer moves 50 pixels per step; one "time" of the wheel is five clicks, half of what "scroll down" turns.
STEP_PIXELS = 50
WHEEL_STEP = 5
# Places are this far in from the edge of the window or the screen, so the pointer lands inside it.
EDGE = 0.1


@dataclass(frozen=True)
class KeyAction:
    name: str
    # What the keys do, said after them: "Pressed Ctrl+Shift+E in VS Code: explorer."
    does: str
    # The first phrase is the short form, heard by the grammar and listed by "what can I do here".
    phrases: tuple[str, ...]
    # Place → xdotool combination; a space separates the keys of a chord ("ctrl+k ctrl+h"). "" means not there.
    keys: Mapping[str, str]
    tier: int = 1
    repeats: bool = False
    check: str = FRONT
    # Place → why the keys are never pressed there.
    refuse: Mapping[str, str] = field(default_factory=dict)
    # A desktop shortcut: the xfwm4 action or the command it must be bound to here (keys[DESKTOP] is the usual one).
    bound: str = ""
    listed: bool = True
    # Place → the phrase "what can I do here" lists there, when the first one would read oddly ("next terminal tab").
    named: Mapping[str, str] = field(default_factory=dict)
    # Said after the keys when the rest is the person's ("go to line forty two": the number is never typed).
    then: str = ""


_V, _F, _T, _X, _M, _D, _A = VSCODE, FIREFOX, THUNAR, TERMINAL, MOUSEPAD, DESKTOP, ANY
_UNDO_IN_FILES = ("Undo and redo in the file manager can delete the files a copy made or move files back, so I do "
                  "not press them. Use its Edit menu yourself.")
_EVERY_TAB = {_F: "ctrl+Next", _V: "ctrl+Next", _M: "ctrl+Next", _X: "ctrl+Next", _T: "ctrl+Next"}
_EVERY_TAB_BACK = {place: "ctrl+Prior" for place in _EVERY_TAB}

CATALOG: tuple[KeyAction, ...] = (
    # VS Code views. Ctrl+Shift+F opens the search view only; nothing is typed into it.
    KeyAction("explorer", "explorer", ("focus explorer", "show explorer", "focus the explorer", "show the explorer",
                                       "open the explorer"), {_V: "ctrl+shift+e"}),
    KeyAction("search_view", "search view", ("show the search view", "open the search view", "focus the search view",
                                             "open search view", "go to the search view"),
              {_V: "ctrl+shift+f"}),
    KeyAction("source_control", "source control", ("show source control", "open source control",
                                                   "focus source control", "show the source control"),
              {_V: "ctrl+shift+g"}),
    KeyAction("debug_view", "run and debug", ("show the debug view", "open the debug view", "show run and debug",
                                              "open run and debug"), {_V: "ctrl+shift+d"}),
    KeyAction("extensions_view", "extensions", ("show the extensions", "show extensions", "open the extensions view",
                                                "browse extensions", "browse the extensions", "open extensions",
                                                "open the extensions", "go to extensions", "go to the extensions",
                                                "show me the extensions", "browse the marketplace"),
              {_V: "ctrl+shift+x"},
              then="Say search, then what you are looking for: search themes."),
    # The color theme picker: it only opens; the theme changes when one is used (voice_os.choose, use_option).
    KeyAction("color_theme", "color themes", ("change the color theme", "change the theme", "show the color themes",
                                              "open the color themes", "show my themes", "pick a color theme"),
              {_V: "ctrl+k ctrl+t"},
              then="Say read the options, or tell me what you like and I will pick one."),
    KeyAction("sidebar", "side bar", ("toggle the sidebar", "toggle sidebar", "toggle the side bar", "hide the sidebar",
                                      "show the sidebar", "hide the side bar", "show the side bar", "open the sidebar",
                                      "open the side bar"),
              {_V: "ctrl+b", _T: "F9"}),
    KeyAction("panel", "panel", ("toggle the panel", "toggle panel", "hide the panel", "show the panel",
                                 "open the panel"), {_V: "ctrl+j"}),
    # Not "open the terminal" or "show the terminal": those open the allowlisted terminal app (voice_os.apps).
    KeyAction("terminal_panel", "terminal panel", ("toggle the terminal", "toggle terminal", "hide the terminal",
                                                   "open the terminal panel", "show the terminal panel",
                                                   "open the integrated terminal", "show the integrated terminal"),
              {_V: "ctrl+grave"}),
    KeyAction("new_terminal", "new terminal", ("new terminal", "create a new terminal", "open a new terminal",
                                               "open new terminal"),
              {_V: "ctrl+shift+grave"}),
    KeyAction("problems", "problems", ("show the problems", "show problems", "open the problems"),
              {_V: "ctrl+shift+m"}),
    KeyAction("output", "output", ("show the output", "show output", "open the output"), {_V: "ctrl+k ctrl+h"}),
    KeyAction("next_editor", "next tab", ("next editor", "next tab here", "next document", "next terminal tab"),
              _EVERY_TAB, repeats=True, check=TITLE,
              named={_X: "next terminal tab", _M: "next document", _F: "next tab here", _T: "next tab here"}),
    KeyAction("previous_editor", "previous tab", ("previous editor", "previous tab here", "previous document",
                                                  "previous terminal tab"),
              _EVERY_TAB_BACK, repeats=True, check=TITLE,
              named={_X: "previous terminal tab", _M: "previous document", _F: "previous tab here",
                     _T: "previous tab here"}),
    # VS Code and Mousepad ask before closing a file with unsaved changes, and "reopen the closed editor" brings it back.
    KeyAction("close_editor", "close the editor", ("close the editor", "close this editor", "close editor",
                                                   "close the document"), {_V: "ctrl+w", _M: "ctrl+w"}, check=TITLE,
              named={_M: "close the document"}),
    KeyAction("reopen_editor", "reopen the closed editor", ("reopen the closed editor", "reopen the editor",
                                                            "reopen closed editor"), {_V: "ctrl+shift+t"}, check=TITLE),
    # Not Ctrl+Backslash (Split Editor): VS Code passes it to its terminal panel when that panel has the keyboard,
    # where it quits the program running (xterm.js sends it as ^\). A chord starting with Ctrl+K is always VS
    # Code's own, terminal or not, so this is Split Editor Orthogonal, Ctrl+K Ctrl+Backslash: one editor above the
    # other, since side by side is to the right here.
    KeyAction("split_editor", "split editor down", ("split the editor", "split editor"),
              {_V: "ctrl+k ctrl+backslash"}),
    KeyAction("definition", "go to definition", ("go to definition", "go to the definition"), {_V: "F12"}),
    KeyAction("navigate_back", "navigate back", ("navigate back",), {_V: "ctrl+alt+minus"}, repeats=True),
    KeyAction("navigate_forward", "navigate forward", ("navigate forward",), {_V: "ctrl+shift+minus"}, repeats=True),
    # These open a box only: Voice OS types nothing into it.
    KeyAction("command_palette", "command palette", ("open the command palette", "show the command palette",
                                                     "command palette", "open command palette"), {_V: "ctrl+shift+p"}),
    KeyAction("quick_open", "quick open", ("quick open", "go to file", "open quick open"), {_V: "ctrl+p"}),
    KeyAction("goto_line", "go to line", ("go to line",), {_V: "ctrl+g", _M: "ctrl+l"},
              then="Type the line number yourself; I type nothing into that box."),
    KeyAction("find_bar", "find bar", ("open the find bar", "show the find bar"),
              {_V: "ctrl+f", _M: "ctrl+f", _F: "ctrl+f", _T: "ctrl+f"}),
    # Not "find next": "find <name>" already searches your approved files.
    KeyAction("find_next", "next match", ("next match", "go to the next match"),
              {_V: "F3", _M: "ctrl+g", _F: "ctrl+g"}, repeats=True),
    KeyAction("find_previous", "previous match", ("previous match", "go to the previous match"),
              {_V: "shift+F3", _M: "ctrl+shift+g", _F: "ctrl+shift+g"}, repeats=True),
    # Zoom, everywhere it is bound.
    KeyAction("zoom_in", "zoom in", ("zoom in",), {_V: "ctrl+equal", _F: "ctrl+plus", _T: "ctrl+plus",
                                                   _X: "ctrl+plus", _M: "ctrl+plus"}, repeats=True),
    KeyAction("zoom_out", "zoom out", ("zoom out",), {_V: "ctrl+minus", _F: "ctrl+minus", _T: "ctrl+minus",
                                                      _X: "ctrl+minus", _M: "ctrl+minus"}, repeats=True),
    KeyAction("zoom_reset", "reset zoom", ("reset the zoom", "reset zoom", "zoom reset"),
              {_V: "ctrl+KP_0", _F: "ctrl+0", _T: "ctrl+0", _X: "ctrl+0", _M: "ctrl+0"}),
    KeyAction("full_screen", "full screen", ("full screen", "toggle full screen", "go full screen", "exit full screen",
                                             "leave full screen"), {_V: "F11", _F: "F11", _M: "F11", _X: "F11"}),
    # Editing keys change the file: tier 2.
    # Pressed keys are not a save: only the file written on disk is (SAVED, _check_save).
    KeyAction("save", "save", ("save the file", "save this file", "save file", "save the document"),
              {_V: "ctrl+s", _M: "ctrl+s", _A: "ctrl+s", _F: "", _T: ""}, tier=2, check=SAVED),
    KeyAction("undo", "undo", ("undo", "undo the edit", "undo the typing"),
              {_V: "ctrl+z", _M: "ctrl+z", _F: "ctrl+z", _A: "ctrl+z"}, tier=2, repeats=True,
              refuse={_T: _UNDO_IN_FILES}),
    KeyAction("redo", "redo", ("redo", "redo the edit"), {_V: "ctrl+y", _M: "ctrl+y", _F: "ctrl+shift+z"}, tier=2,
              repeats=True, refuse={_T: _UNDO_IN_FILES}),
    KeyAction("comment_line", "comment line", ("comment the line", "comment this line", "comment line",
                                               "toggle the comment", "toggle comment"), {_V: "ctrl+slash"}, tier=2),
    KeyAction("format_document", "format document", ("format the document", "format document", "format the file",
                                                     "format this file"), {_V: "ctrl+shift+i"}, tier=2),
    KeyAction("delete_line", "delete line", ("delete the line", "delete this line", "delete line"),
              {_V: "ctrl+shift+k"}, tier=2),
    KeyAction("select_all", "select all", ("select all", "select everything"),
              {_V: "ctrl+a", _M: "ctrl+a", _F: "ctrl+a", _T: "ctrl+a", _A: "ctrl+a"}),
    KeyAction("new_document", "new document", ("new document", "new file", "open a new document", "open new document"),
              {_M: "ctrl+n", _V: "ctrl+n"}, check=TITLE),
    # Firefox, beyond what page control already does (scroll, back, forward, reload, tabs).
    KeyAction("history_sidebar", "history", ("show the history", "show history", "open the history sidebar",
                                             "open the history"),
              {_F: "ctrl+h"}),
    KeyAction("bookmarks_sidebar", "bookmarks", ("show the bookmarks", "show bookmarks", "open the bookmarks sidebar",
                                                 "open the bookmarks"),
              {_F: "ctrl+b"}),
    KeyAction("downloads", "downloads", ("show the downloads list", "open the downloads list",
                                         "show the firefox downloads"), {_F: "ctrl+shift+y"}, check=WINDOW),
    # Opens and selects the address bar only.
    KeyAction("address_bar", "address bar", ("focus the address bar", "go to the address bar", "select the address bar",
                                             "focus the location bar", "go to the location bar"),
              {_F: "ctrl+l", _T: "ctrl+l"}),
    KeyAction("private_window", "private window", ("open a private window", "new private window", "private window",
                                                   "open incognito", "open an incognito window"),
              {_F: "ctrl+shift+p"}, check=WINDOW),
    # The file manager. Delete moves to the trash and Shift+Delete deletes: never pressed (press_tier, _never_here).
    KeyAction("parent_folder", "parent folder", ("go up a folder", "go to the parent folder", "open the parent folder",
                                                 "parent folder", "up a folder", "go up one folder"),
              {_T: "alt+Up"}, repeats=True, check=TITLE),
    KeyAction("folder_back", "previous folder", ("go back a folder", "previous folder", "back a folder"),
              {_T: "alt+Left"}, repeats=True, check=TITLE),
    KeyAction("folder_forward", "next folder", ("go forward a folder", "next folder", "forward a folder"),
              {_T: "alt+Right"}, repeats=True, check=TITLE),
    KeyAction("hidden_files", "hidden files", ("show hidden files", "hide hidden files", "toggle hidden files",
                                               "show the hidden files", "hide the hidden files"), {_T: "ctrl+h"}),
    KeyAction("new_tab_here", "new tab", ("new tab here", "open a new tab here"),
              {_T: "ctrl+t", _X: "ctrl+shift+t"}),
    KeyAction("icon_view", "icon view", ("icon view", "show as icons", "view as icons"), {_T: "ctrl+1"}),
    KeyAction("list_view", "list view", ("list view", "detailed list view", "show as a list", "view as a list"),
              {_T: "ctrl+2"}),
    KeyAction("compact_view", "compact view", ("compact view", "compact list view", "view as a compact list"),
              {_T: "ctrl+3"}),
    KeyAction("reload_folder", "reload", ("reload the folder", "refresh the folder", "reload folder"), {_T: "F5"}),
    # Xfce Terminal: its own scroll keys move the view and send nothing to the program inside.
    KeyAction("terminal_up", "scroll up", ("scroll the terminal up",), {_X: "shift+Prior"}, repeats=True),
    KeyAction("terminal_down", "scroll down", ("scroll the terminal down",), {_X: "shift+Next"}, repeats=True),
    # The desktop. Each is pressed only while it is bound here (xfconf); keys[DESKTOP] is what is bound today.
    KeyAction("switch_window", "switch window", ("switch window", "switch windows", "next window",
                                                 "switch to the next window"),
              {_D: "alt+Tab"}, check=WINDOW, bound="cycle_windows_key"),
    KeyAction("previous_window", "previous window", ("previous window", "switch to the previous window"),
              {_D: "alt+shift+Tab"}, check=WINDOW, bound="cycle_reverse_windows_key"),
    KeyAction("next_workspace", "next workspace", ("next workspace", "go to the next workspace",
                                                   "workspace to the right"),
              {_D: "ctrl+alt+Right"}, repeats=True, check=WORKSPACE, bound="right_workspace_key"),
    KeyAction("previous_workspace", "previous workspace", ("previous workspace", "go to the previous workspace",
                                                           "workspace to the left"),
              {_D: "ctrl+alt+Left"}, repeats=True, check=WORKSPACE, bound="left_workspace_key"),
    KeyAction("show_desktop", "show desktop", ("show desktop", "show the desktop", "show me the desktop",
                                               "hide all windows"),
              {_D: "super+d"}, check=WINDOW, bound="show_desktop_key"),
    KeyAction("app_menu", "application menu", ("open the application menu", "show the application menu",
                                               "open the applications menu", "open the start menu",
                                               "open the whisker menu"),
              {_D: "ctrl+Escape"}, check=WINDOW, bound="xfce4-popup-whiskermenu"),
    # xfce4-screenshooter shows its own dialog; nothing is saved until you choose in it.
    KeyAction("screenshot", "screenshot", ("take a screenshot", "take a screen shot", "screenshot",
                                           "take a screenshot of the screen"),
              {_D: "Print"}, check=WINDOW, bound="xfce4-screenshooter -f"),
    KeyAction("window_screenshot", "window screenshot", ("take a screenshot of the window", "screenshot the window"),
              {_D: "alt+Print"}, check=WINDOW, bound="xfce4-screenshooter -w"),
    KeyAction("region_screenshot", "region screenshot", ("take a screenshot of a region",
                                                         "take a screenshot of an area", "screenshot a region"),
              {_D: "shift+Print"}, check=WINDOW, bound="xfce4-screenshooter -r"),
    KeyAction("lock_screen", "lock screen", ("lock the screen", "lock screen", "lock the computer"),
              {_D: "ctrl+alt+l"}, tier=2, bound="xflock4"),
    # "go to tab three": Alt+N in Firefox, VS Code (open editor N) and Mousepad. Not in the terminal, where an
    # unbound Alt+digit would reach the shell.
    *(KeyAction(f"tab_{number}", f"tab {number}", (), {_F: f"alt+{number}", _V: f"alt+{number}", _M: f"alt+{number}"},
                check=TITLE, listed=False) for number in range(1, 9)),
    *(KeyAction(f"workspace_{number}", f"workspace {number}", (), {_D: f"ctrl+F{number}"}, check=WORKSPACE,
                bound=f"workspace_{number}_key", listed=False) for number in range(1, 13)),
)
BY_NAME = {action.name: action for action in CATALOG}
_BY_PHRASE = {phrase: action for action in CATALOG for phrase in action.phrases}
_SHOWN = re.compile(r"^(?:show|open|focus|toggle|hide|go to|switch to|navigate to)(?: the| a| an)? (?P<part>.+)$")
# The parts of a window the catalog shows, opens or goes to ("quick open", "search view", "new terminal"), as
# "open <part>" names them: none is a place to look for on the web or an app to start (voice_os.webplace).
PARTS = frozenset(found.group("part") for action in CATALOG for phrase in action.phrases
                  if (found := _SHOWN.match(phrase)) is not None)


def context_of(target: Target | None) -> str:
    """The place a window belongs to: its app, any other window, or the desktop when no window is in use."""
    if target is None:
        return DESKTOP
    if target.kind == "code":
        return VSCODE
    if target.kind == "browser":
        return FIREFOX
    if target.kind == "terminal":
        return TERMINAL
    if target.kind == "editor" and target.label == "Mousepad":
        return MOUSEPAD
    if target.kind == "other" and target.label == "thunar":
        return THUNAR
    return ANY


def label_of(target: Target | None) -> str:
    context = context_of(target)
    return _LABELS.get(context) or (target.label if target is not None else "this window")


def combo_for(action: KeyAction, context: str) -> str:
    """The keys of an action in a place; "" when it has none there. "any" never reaches a terminal."""
    if DESKTOP in action.keys:
        return action.keys[DESKTOP]
    if context in action.keys:
        return action.keys[context]
    return "" if context in {TERMINAL, DESKTOP} else action.keys.get(ANY, "")


# Spoken key names. Multi-word names are read first.
_MODIFIERS = {"control": "ctrl", "ctrl": "ctrl", "shift": "shift", "alt": "alt", "super": "super",
              "windows": "super"}
_ORDER = ("ctrl", "alt", "shift", "super")
_KEY_WORDS = {
    "enter": "Return", "return": "Return", "escape": "Escape", "tab": "Tab", "space": "space", "space bar": "space",
    "backspace": "BackSpace", "back space": "BackSpace", "delete": "Delete", "insert": "Insert", "home": "Home",
    "end": "End", "page up": "Prior", "page down": "Next", "up": "Up", "down": "Down", "left": "Left",
    "right": "Right", "up arrow": "Up", "down arrow": "Down", "left arrow": "Left", "right arrow": "Right",
    "arrow up": "Up", "arrow down": "Down", "arrow left": "Left", "arrow right": "Right", "plus": "plus",
    "minus": "minus", "equals": "equal", "equal": "equal", "slash": "slash", "backslash": "backslash",
    "back slash": "backslash", "comma": "comma", "period": "period", "dot": "period", "grave": "grave",
    "back tick": "grave", "semicolon": "semicolon", "apostrophe": "apostrophe", "print screen": "Print",
}
_NUMBER_NAMES = ("zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine")
_KEY_WORDS.update({name: str(digit) for digit, name in enumerate(_NUMBER_NAMES)})
_KEY_WORDS.update({str(digit): str(digit) for digit in range(10)})
_KEY_WORDS.update({letter: letter for letter in "abcdefghijklmnopqrstuvwxyz"})
# Letters as the speech model writes them after "control" ("control see" is Ctrl+C).
_KEY_WORDS.update({"see": "c", "sea": "c", "bee": "b", "be": "b", "dee": "d", "gee": "g", "jay": "j", "kay": "k",
                   "pee": "p", "queue": "q", "are": "r", "tea": "t", "tee": "t", "you": "u", "ex": "x", "why": "y",
                   "zed": "z", "zee": "z"})
_F_NAMES = ("one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve")
_KEY_WORDS.update({f"f {name}": f"F{index}" for index, name in enumerate(_F_NAMES, start=1)})
_KEY_WORDS.update({f"f{index}": f"F{index}" for index in range(1, 13)})
_KEY_WORDS.update({f"f {index}": f"F{index}" for index in range(1, 13)})
# Keys that are a key press even said alone ("press escape"). Others, alone, are also control labels on a page
# ("press home", "press delete"): those need a modifier or the word "key" ("press the delete key").
_ALONE = frozenset({"Return", "Escape", "Tab", "space", "BackSpace", "Prior", "Next", "Print",
                    *(f"F{index}" for index in range(1, 13))})
_ARROWS = frozenset(name for name in _KEY_WORDS if "arrow" in name)
_KEYSYMS = frozenset(_KEY_WORDS.values()) | {"KP_0"}
_COMBO = re.compile(r"^(?:(?:ctrl|alt|shift|super)\+)*[A-Za-z0-9_]+$")
_PRESS = re.compile(r"^(?:press|hit)(?: the)? (?P<keys>.+?)(?: keys?)?$")


def canonical(combo: str) -> str:
    """One way to write a combination: modifiers in a fixed order, a letter in lower case ("ctrl+shift+p")."""
    parts = []
    for chord in combo.split():
        *mods, key = chord.split("+")
        names = sorted({mod.casefold() for mod in mods}, key=lambda mod: _ORDER.index(mod) if mod in _ORDER else 9)
        parts.append("+".join([*names, key.casefold() if len(key) == 1 else key]))
    return " ".join(parts)


def _mods(combo: str) -> set[str]:
    return set(combo.split()[-1].split("+")[:-1])


def spoken_combo(combo: str) -> str:
    """Keys as they are said: "ctrl+shift+e" is Ctrl+Shift+E, "Return" is Enter, "ctrl+k ctrl+h" two chords."""
    names = {"Return": "Enter", "Prior": "Page Up", "Next": "Page Down", "BackSpace": "Backspace", "space": "Space",
             "grave": "Backtick", "backslash": "Backslash", "slash": "Slash", "equal": "Equals", "minus": "Minus",
             "plus": "Plus", "period": "Period", "comma": "Comma", "semicolon": "Semicolon",
             "apostrophe": "Apostrophe", "KP_0": "Numpad 0", "Print": "Print Screen"}
    chords = []
    for chord in combo.split():
        *mods, key = chord.split("+")
        said = names.get(key, key.upper() if len(key) == 1 else key)
        chords.append("+".join([*(mod.capitalize() for mod in mods), said]))
    return " ".join(chords)


def parse_keys(words: str) -> tuple[str, bool] | None:
    """Spoken keys to one combination, and whether it is a key press said alone; None when they are not keys.

    "control shift p" is ctrl+shift+p; "f five" F5; "control plus" Ctrl+Plus, while "control plus c" and
    "control and c" are Ctrl+C. Exactly one key that is not a modifier, after any modifiers.
    """
    tokens = words.split()
    mods: list[str] = []
    key = ""
    spoken = ""
    index = 0
    while index < len(tokens):
        if key:
            return None
        pair = " ".join(tokens[index:index + 2])
        word = tokens[index]
        if word in _MODIFIERS and not key:
            if _MODIFIERS[word] in mods:
                return None
            mods.append(_MODIFIERS[word])
            index += 1
        elif word in {"and", "plus"} and mods and index + 1 < len(tokens):
            index += 1
        elif len(tokens) > index + 1 and pair in _KEY_WORDS:
            key, spoken = _KEY_WORDS[pair], pair
            index += 2
        elif word in _KEY_WORDS:
            key, spoken = _KEY_WORDS[word], word
            index += 1
        else:
            return None
    if not key:
        return None
    alone = not mods and (key in _ALONE or spoken in _ARROWS)
    return canonical("+".join([*mods, key])), alone


def _count(words: str | None) -> int | None:
    """A small spoken count: "five", "12", "twenty one"; None when the words are not one ("five five")."""
    tokens = (words or "").split()
    values = [number_word(token) for token in tokens]
    if len(values) == 1:
        return values[0]
    if len(tokens) == 2 and tokens[0] == "twenty" and values[1] is not None and 1 <= values[1] <= 9:
        return 20 + values[1]
    return None


def _times(phrase: str) -> tuple[str, int]:
    """The phrase without a trailing count, and the count (1 when none is said): "zoom in twice", "press tab three
    times". A count out of range comes back as it was said, for the caller to refuse."""
    words = phrase.split()
    if len(words) >= 2 and words[-1] in {"once", "twice", "thrice"}:
        return " ".join(words[:-1]), {"once": 1, "twice": 2, "thrice": 3}[words[-1]]
    if len(words) >= 3 and words[-1] in {"time", "times"}:
        for size in (2, 1):
            if len(words) > size + 1:
                count = _count(" ".join(words[-1 - size:-1]))
                if count is not None:
                    return " ".join(words[:-1 - size]), count
    return phrase, 1


# Never pressed by voice, with why. These are bound on this machine (xfconf, 2026-11-01) or are the X server's own.
_NEVER = {
    "ctrl+alt+Delete": "it logs you out",
    "ctrl+alt+Escape": "it starts xkill, which kills the next window you click",
    "ctrl+alt+BackSpace": "it can end the whole desktop session",
    "super+p": "it opens the display settings",
}
_CONSOLE = re.compile(r"F(?:[1-9]|1[0-2])")
_POWER_KEYS = frozenset({"XF86PowerOff", "XF86Sleep", "XF86Suspend", "XF86Hibernate", "XF86LogOff", "XF86Display"})
# A letter, digit or punctuation key without Ctrl, Alt or Super writes a character into whatever has the keyboard.
_TYPED = frozenset({*"abcdefghijklmnopqrstuvwxyz", *"0123456789", "plus", "minus", "equal", "slash", "backslash",
                    "comma", "period", "grave", "semicolon", "apostrophe", "KP_0"})
_COMMAND_MODS = frozenset({"ctrl", "alt", "super"})
TYPES = "it would type a character into a field I have not checked. Say start dictation to write"
# Pasting writes the clipboard into whatever field has the keyboard: as "paste it", only while dictation is on.
_PASTES = frozenset({"ctrl+v", "ctrl+shift+v", "shift+Insert"})
PASTES = "I paste only while dictation is on, so I can check it. Say start dictation in the field, then paste it"
# Keys that close, quit, save, cut, undo or lock: tier 2.
_CHANGES = frozenset({"ctrl+w", "ctrl+shift+w", "ctrl+q", "ctrl+shift+q", "alt+F4", "ctrl+F4", "ctrl+s",
                      "ctrl+shift+s", "ctrl+x", "ctrl+z", "ctrl+shift+z", "ctrl+y", "ctrl+alt+l", "super+l"})
_ENTER = frozenset({"Return", "KP_Enter", "ISO_Enter"})
# Delete, with any modifier: in a list it deletes what is selected (Shift+Delete for good), not a character.
_DELETE = frozenset({"Delete", "KP_Delete"})
# Ctrl+M is Return (^M) and Ctrl+J a newline (^J) to a terminal, so a terminal on a page (xterm.js) runs the line
# typed there, as with Enter. VS Code's terminal panel never gets them: both are in its default
# terminal.integrated.commandsToSkipShell (Toggle Tab Key Moves Focus, Toggle Panel; read from the installed 1.143.1
# workbench bundle on 2026-11-10), so there they are VS Code's own commands ("toggle the panel" is Ctrl+J).
_ENTER_CHORDS = frozenset({"ctrl+m", "ctrl+j"})


def never_reason(combo: str) -> str:
    """Why these keys are never pressed by voice; "" when they may be."""
    for chord in canonical(combo).split():
        *mods, key = chord.split("+")
        held = set(mods)
        if chord in _NEVER:
            return _NEVER[chord]
        if key in _POWER_KEYS:
            return "it powers off or changes settings"
        if {"ctrl", "alt"} <= held:
            # With Ctrl and Alt held these keys belong to the X server or the session, whatever else is held.
            if _CONSOLE.fullmatch(key):
                return "it switches to a text console"
            if key in {"Delete", "KP_Delete", "Escape", "BackSpace"}:
                return _NEVER[f"ctrl+alt+{key.removeprefix('KP_')}"]
        if key in _TYPED and not held & _COMMAND_MODS:
            return TYPES
        if chord in _PASTES:
            return PASTES
    return ""


def press_tier(combo: str) -> int:
    """4 never; 3 for Enter (Ctrl+M and Ctrl+J are Enter to a terminal), and Space without Ctrl, Alt or Super, since
    both press the button that has the keyboard (a focused Send is sent by either), for Delete with any modifier, which deletes the selected files or messages
    (Shift+Delete for good), and for Alt with a letter without Ctrl or Super, which presses a dialog's button by its
    underlined letter (VS Code's "Don't Save" is Alt+N; a page's access key is Alt+Shift and its letter in Firefox);
    2 for Backspace and keys that close, quit, save, cut, undo or lock; else 1."""
    if never_reason(combo):
        return 4
    tier = 1
    for chord in canonical(combo).split():
        *mods, key = chord.split("+")
        held = set(mods)
        if (key in _ENTER or (key == "space" and not held & _COMMAND_MODS) or key in _DELETE
                or chord in _ENTER_CHORDS):
            tier = max(tier, 3)
        elif "alt" in held and not held & {"ctrl", "super"} and key.isalpha() and len(key) == 1:
            tier = max(tier, 3)
        elif key == "BackSpace" or chord in _CHANGES:
            tier = max(tier, 2)
    return tier


# The only keys a terminal gets: Xfce Terminal's own zoom, tab, scroll, full screen and copy keys, which the
# terminal takes for itself and never passes to the program in it (its defaults; no accels.scm here).
TERMINAL_KEYS = frozenset({"ctrl+shift+c", "shift+Prior", "shift+Next", "ctrl+plus", "ctrl+minus", "ctrl+0",
                           "ctrl+shift+t", "ctrl+Next", "ctrl+Prior", "F11"})
_THUNAR_NEVER = "In the file manager Delete moves files to the trash or deletes them, so I never press it."
_MAIL_NEVER = ("In the mail program Delete moves the selected messages to the trash or deletes them, so I never "
               "press it.")
# Where Delete deletes what is selected, never text: file managers, and mail programs (Thunderbird 159's main window
# binds Delete and Shift+Delete to deleting messages and Backspace to nothing, read from its omni.ja on 2026-11-08).
# By the WM_CLASS word an "other" window is labelled with (voice_os.dictation.classify): "org.gnome.nautilus", "caja",
# or a snap's "thunderbird_thunderbird".
_FILE_MANAGERS = frozenset({"thunar", "nautilus", "caja", "nemo", "pcmanfm", "pcmanfm-qt", "dolphin", "konqueror",
                            "spacefm", "doublecmd"})
_MAIL_PROGRAMS = frozenset({"thunderbird", "betterbird", "evolution", "geary", "claws-mail", "kmail", "kmail2",
                            "sylpheed", "mailspring", "balsa"})


def _program(label: str, names: frozenset[str]) -> bool:
    """True when a window's label is one of these programs' WM_CLASS words ("org.kde.dolphin", "nemo", a snap's
    "thunderbird_thunderbird")."""
    word = label.casefold()
    return any(word == name or word.endswith(f".{name}") or word.startswith(f"{name}_") for name in names)
# VS Code passes these to a program running in its terminal panel whenever that panel has the keyboard, which
# nothing shows here (VS Code shows no focus to accessibility unless started with --force-renderer-accessibility,
# and it is not, 2026-11-02): Ctrl+C interrupts the program, Ctrl+D ends the shell, Ctrl+\ quits the program.
# "copy that" copies with Ctrl+Insert, which never reaches a program.
_CODE_SIGNALS = frozenset({"ctrl+c", "ctrl+d", "ctrl+backslash"})
# Ctrl+O is not among the commands VS Code keeps from its terminal (its default commands-to-skip-shell list, read
# from the 1.143.1 workbench bundle on 2026-11-02), so it reaches the shell there as ^O, which zsh (the terminal
# profile here, emacs keys) binds to accept-line-and-down-history: the line typed at the prompt runs, as with Enter.
# Alt keys reach it too (terminal.integrated.allowMnemonics is off by default), and Alt+A is accept-and-hold.
_CODE_ENTERS = frozenset({"ctrl+o", "alt+a", "alt+shift+a"})
# And these run the project's code (debug, run, restart, the build task): code runs only after approve, as for
# "run the tests".
_CODE_RUNS = frozenset({"F5", "ctrl+F5", "ctrl+shift+F5", "ctrl+shift+b"})
# Enter, with any modifier, runs whatever has the keyboard: the command a quick pick shows (choose.py never runs one),
# a commit in source control (Ctrl+Enter), a notebook cell (Shift+Enter, Ctrl+Enter: the Jupyter extension), the line
# typed in the terminal panel. Space presses the focused button (Commit, Sync Changes). None of that shows here, so
# an approval could only name the key, never what it runs: they are not pressed in VS Code at all.
_CODE_ENTER = ("In VS Code {keys} would run whatever has the keyboard: a command in a quick pick, a commit in source "
               "control or the line typed in its terminal panel, and I cannot see which part has it, so I do not press "
               "it. Press it yourself.")
_CODE_SPACE = ("In VS Code {keys} would press the button that has the keyboard, such as Commit or Sync Changes, and I "
               "cannot see which one that is, so I do not press it. Press it yourself.")


def _never_here(combo: str, context: str, label: str = "") -> str:
    """Why the keys are never pressed in this place, or "". ``label`` is the window's (voice_os.dictation.Target): in a
    file manager or a mail program Delete deletes what is selected."""
    files = context == THUNAR or _program(label, _FILE_MANAGERS)
    mail = _program(label, _MAIL_PROGRAMS)
    for chord in canonical(combo).split():
        if (files or mail) and chord.split("+")[-1] in _DELETE:
            return _THUNAR_NEVER if files else _MAIL_NEVER
        if context == THUNAR and chord in {"ctrl+z", "ctrl+shift+z", "ctrl+y"}:
            return _UNDO_IN_FILES
        if context == VSCODE and chord in _CODE_SIGNALS:
            return (f"In VS Code {spoken_combo(chord)} would stop a program running in its terminal panel, and I "
                    "cannot see which part has the keyboard, so I do not press it. To copy, say copy that.")
        if context == VSCODE and chord in _CODE_ENTERS:
            return (f"In VS Code {spoken_combo(chord)} would run the line typed in its terminal panel, as Enter does, "
                    "and I cannot see which part has the keyboard, so I do not press it.")
        if context == VSCODE and chord in _CODE_RUNS:
            return (f"In VS Code {spoken_combo(chord)} runs the project's code, which I do only after you approve "
                    "it: say run the tests.")
        *mods, key = chord.split("+")
        if context == VSCODE and key in _ENTER:
            return _CODE_ENTER.format(keys=spoken_combo(chord))
        if context == VSCODE and key == "space" and not set(mods) & _COMMAND_MODS:
            return _CODE_SPACE.format(keys=spoken_combo(chord))
    return ""


def pressed_keys(phrase: str) -> Match:
    """"press control shift p" → press_keys; a refusal for keys that are never pressed; None for anything else.

    "press save" and "press the sign in button" are not keys: they stay clicks on a control's words.
    """
    rest, times = _times(phrase)
    found = _PRESS.match(rest)
    if found is None:
        return None
    named = rest.endswith((" key", " keys"))
    keys = parse_keys(found.group("keys"))
    if keys is None:
        return None
    combo, alone = keys
    if not alone and not named and not _mods(combo):
        return None
    tier = press_tier(combo)
    if tier >= 4:
        return f"I never press {spoken_combo(combo)}: {never_reason(combo)}."
    if not 1 <= times <= MAX_TIMES:
        return f"I press a key at most {MAX_TIMES} times."
    if tier >= 2 and times > 1:
        # One approval is for one press: twenty Backspaces or Ctrl+Ws are not one change.
        word = "approve submit" if tier >= 3 else "approve"
        return f"I press {spoken_combo(combo)} only once at a time, and only after you say {word}."
    return "press_keys", {"keys": combo, "times": str(times), **unbound()}


# Desktop shortcuts as this machine binds them.
_XFCONF = ("xfconf-query", "-c", "xfce4-keyboard-shortcuts", "-l", "-v")
_SHORTCUT = re.compile(r"^/(?:xfwm4|commands)/custom/(?P<accel>(?:<[A-Za-z0-9_]+>)*[A-Za-z0-9_]+)(?:\s+(?P<value>.*?))?\s*$")
_ACCEL_MODS = {"primary": "ctrl", "control": "ctrl", "ctrl": "ctrl", "alt": "alt", "mod1": "alt", "shift": "shift",
               "super": "super", "mod4": "super", "meta": "super"}
# xfwm4 keys that act only while windows are being cycled: they are not taken from other programs.
_CYCLE_ONLY = frozenset({"up_key", "down_key", "left_key", "right_key", "cancel_key"})
# Commands no spoken key may start: logging out, killing windows, power, settings, root, run dialogs, which start
# any command line (and keep earlier ones a Down arrow brings back; Alt+F2 and Super+R open xfrun4 here), and task
# managers, which end programs (Ctrl+Shift+Escape here; stopping a program is not done by keys).
_DANGEROUS = re.compile(r"\b(?:xfce4-session-logout|xkill|shutdown|reboot|poweroff|halt|systemctl|loginctl|pkexec|"
                        r"sudo|gksu|xfce4-settings-manager|xfce4-display-settings|xfrun4|xfce4-appfinder|gmrun|"
                        r"dmenu_run|rofi|krunner|xfce4-taskmanager|gnome-system-monitor)\b")
# The only commands a desktop shortcut may start when its keys are pressed: the desktop's own launchers, menus and
# screenshots (this machine's xfconf, 2026-11-10). Any other command, a script of one's own included, may do anything
# its name does not say, so its keys are never pressed. xfwm4's own actions are named "<what>_key".
_DESKTOP_COMMANDS = frozenset({
    "xfce4-popup-whiskermenu", "xfce4-screenshooter -f", "xfce4-screenshooter -w", "xfce4-screenshooter -r",
    "xflock4", "xfce4-find-cursor", "xfce4-clipman-history", "exo-open --launch WebBrowser",
    "exo-open --launch FileManager", "exo-open --launch TerminalEmulator", "exo-open --launch MailReader"})
_XFWM_ACTION = re.compile(r"[a-z0-9_]+_key")


def _unknown_command(value: str) -> bool:
    """True when a shortcut starts a command that is not one of the desktop's own (_DESKTOP_COMMANDS)."""
    return bool(value) and _XFWM_ACTION.fullmatch(value) is None and " ".join(value.split()) not in _DESKTOP_COMMANDS


_OWN_COMMAND = "I never press {keys} here: it is bound to a command of its own, which may do anything."
# The window manager's own action that ends every program in a terminal: closing its window.
_CLOSES = "close_window_key"
_SHORTCUTS_SECONDS = 60.0
_shortcut_cache: dict[str, Any] = {}


def _read_shortcuts() -> str:
    try:
        done = subprocess.run(list(_XFCONF), capture_output=True, text=True, timeout=3, check=False)
    except (OSError, subprocess.SubprocessError):
        return ""
    return done.stdout if done.returncode == 0 else ""


def accel_combo(accel: str) -> str:
    """A GTK accelerator as xfconf stores it ("<Primary><Alt>Right") as an xdotool combination ("ctrl+alt+Right")."""
    mods = [_ACCEL_MODS.get(name.casefold()) for name in re.findall(r"<([A-Za-z0-9_]+)>", accel)]
    key = re.sub(r"<[^>]*>", "", accel)
    if not key or any(mod is None for mod in mods):
        return ""
    return canonical("+".join([*(mod for mod in mods if mod), key]))


def parse_shortcuts(listing: str) -> dict[str, str]:
    """Combination → what it is bound to (an xfwm4 action or a command), from the custom shortcuts only."""
    bound: dict[str, str] = {}
    for line in listing.splitlines():
        found = _SHORTCUT.match(line.strip())
        if found is None or found.group("accel") == "override":
            continue
        combo = accel_combo(found.group("accel"))
        value = (found.group("value") or "").strip()
        if combo and value:
            bound[combo] = value
    return bound


def shortcuts() -> dict[str, str]:
    """The desktop's shortcuts now, read again after a minute; {} when xfconf cannot be read."""
    now = time.monotonic()
    if "at" not in _shortcut_cache or now - float(_shortcut_cache["at"]) > _SHORTCUTS_SECONDS:
        _shortcut_cache["at"] = now
        _shortcut_cache["bound"] = parse_shortcuts(_read_shortcuts())
    found = _shortcut_cache["bound"]
    return dict(found) if isinstance(found, dict) else {}


def desktop_combo(action: KeyAction, bound: Mapping[str, str]) -> str:
    """The combination bound here to a desktop action: the usual one when it still is, else the first one bound."""
    usual = canonical(action.keys.get(DESKTOP, ""))
    if bound.get(usual) == action.bound:
        return usual
    return next((combo for combo, value in bound.items() if value == action.bound), "")


def _taken_by_desktop(combo: str, bound: Mapping[str, str]) -> bool:
    """True when the window manager or a desktop command takes these keys before any program sees them."""
    value = bound.get(combo, "")
    return bool(value) and value not in _CYCLE_ONLY and not _DANGEROUS.search(value)


# VS Code's named actions use its Linux defaults. A key its keybindings.json binds or unbinds may mean something
# else there, so a named action never presses it (the file does not exist here, 2026-11-02).
CODE_KEYBINDINGS = Path.home() / ".config" / "Code" / "User" / "keybindings.json"
_CODE_MODS = {"ctrl": "ctrl", "shift": "shift", "alt": "alt", "meta": "super", "win": "super", "cmd": "super"}
_CODE_NAMES = {"`": "grave", "\\": "backslash", "=": "equal", "-": "minus", "/": "slash", ",": "comma", ".": "period",
               ";": "semicolon", "'": "apostrophe", "numpad0": "KP_0", "pagedown": "Next", "pageup": "Prior",
               "escape": "Escape", "enter": "Return", "tab": "Tab", "space": "space", "backspace": "BackSpace",
               "delete": "Delete", "insert": "Insert", "home": "Home", "end": "End", "up": "Up", "down": "Down",
               "left": "Left", "right": "Right"}
_code_cache: dict[str, Any] = {}


def code_key(key: str) -> str:
    """A VS Code key ("ctrl+shift+e", "ctrl+k ctrl+h", "ctrl+`") as an xdotool combination; "" when it is not one."""
    chords = []
    for chord in key.casefold().split():
        *mods, main = chord.split("+")
        names = [_CODE_MODS.get(mod) for mod in mods]
        if not main or any(name is None for name in names):
            return ""
        main = _CODE_NAMES.get(main, main.upper() if re.fullmatch(r"f\d{1,2}", main) else main)
        chords.append("+".join([*(name for name in names if name), main]))
    return canonical(" ".join(chords))


def code_rebound() -> frozenset[str] | None:
    """The combinations VS Code's keybindings.json binds or unbinds, read again when the file changes; none without
    the file, and None when it is there but cannot be read. Its comments are not parsed: a key in one counts too."""
    try:
        stamp = CODE_KEYBINDINGS.stat().st_mtime
    except OSError:
        return frozenset()
    if _code_cache.get("file") != (CODE_KEYBINDINGS, stamp):
        try:
            text = CODE_KEYBINDINGS.read_text(encoding="utf-8", errors="replace")
        except OSError:
            return None
        keys: set[str] = set()
        for raw in re.findall(r'"key"\s*:\s*"((?:[^"\\]|\\.)*)"', text):
            try:
                keys.add(code_key(str(json.loads(f'"{raw}"'))))
            except ValueError:
                continue
        keys.discard("")
        _code_cache.update(file=(CODE_KEYBINDINGS, stamp), keys=frozenset(keys))
    found = _code_cache.get("keys")
    return found if isinstance(found, frozenset) else None


@dataclass(frozen=True)
class Pressed:
    """What the keys were pressed in, and how it looked before, for the run's check and verify()."""

    wid: int | None
    label: str
    title: str
    active: int | None
    workspace: int | None
    check: str
    combo: str
    outcome: str = ""
    # SAVED only: the file was seen written on disk.
    saved: bool = False


def _active_id(desktop: Any) -> int | None:
    try:
        active = desktop.active_window()
    except Exception:
        return None
    return getattr(active, "id", None)


def _title(desktop: Any, wid: int | None) -> str:
    if wid is None:
        return ""
    try:
        return str(desktop.title(wid) or "")
    except Exception:
        return ""


def _workspace(desktop: Any) -> int | None:
    try:
        value = desktop.workspace()
    except Exception:
        return None
    return value if isinstance(value, int) else None


def _bring_to_front(desktop: Any, target: Target) -> bool:
    """True when the window is in front; it is activated only when it is not (that would close an open menu)."""
    for _ in range(2):
        if _active_id(desktop) == target.wid:
            return True
        try:
            desktop.activate(target.wid)
        except Exception:
            return False
    return _active_id(desktop) == target.wid


def _times_said(times: int) -> str:
    return "" if times == 1 else " twice" if times == 2 else f" {times} times"


def _capital(label: str) -> str:
    return f"{label[:1].upper()}{label[1:]}"


def _send(ctx: Any, target: Target | None, chords: list[str], *, follow: bool) -> int:
    """Press the chords one by one and say how many were pressed. With ``follow`` the window must still be in front
    before each one after the first (the first is checked by the caller): keys never go on into another window."""
    for done, chord in enumerate(chords):
        ctx.cancel.check()
        if follow and done and target is not None and _active_id(ctx.desktop) != target.wid:
            return done
        ctx.desktop.key(chord)
    return len(chords)


def _outcome(desktop: Any, before: Pressed) -> str:
    """What changed that the check can see; "" while nothing has. A reading that failed, before or after, is no
    evidence of a change (as voice_os.visualcheck.difference)."""
    if before.check == TITLE:
        title = _title(desktop, before.wid)
        return "title changed" if before.title and title and title != before.title else ""
    if before.check == WINDOW:
        active = _active_id(desktop)
        seen = active is not None and before.active is not None
        return "another window came to the front" if seen and active != before.active else ""
    if before.check == WORKSPACE:
        now = _workspace(desktop)
        seen = now is not None and before.workspace is not None
        return f"workspace {now + 1} is in front" if seen and now is not None and now != before.workspace else ""
    return ""


_STILL = {TITLE: "the title did not change", WINDOW: "the same window is still in front",
          WORKSPACE: "the workspace did not change"}


def _press(ctx: Any, target: Target | None, combo: str, times: int, check: str, does: str, *,
           desktop_keys: bool = False, then: str = "") -> str:
    """Bring the window to the front, press the keys, and wait for what the check can see.

    Named actions and "press" both come here, so the never list is checked once more on the keys themselves (a
    desktop shortcut read from xfconf included). Keys for the window are pressed only while it stays in front;
    ``desktop_keys`` are the window manager's, which takes them whatever is in front, so a workspace switch repeats.
    """
    desktop = ctx.desktop
    label = label_of(target)
    never = never_reason(combo)
    if never:
        return f"I never press {spoken_combo(combo)}: {never}."
    if target is not None and not _bring_to_front(desktop, target):
        return f"{_capital(label)} did not take focus, so I pressed nothing."
    ctx.cancel.check()
    wid = target.wid if target is not None else None
    before = Pressed(wid, label, _title(desktop, wid), _active_id(desktop), _workspace(desktop), check, combo)
    saving = _document(ctx, target) if check == SAVED and target is not None else None
    chords = combo.split() * times
    pressed = _send(ctx, target, chords, follow=not desktop_keys)
    if pressed < len(chords):
        return f"{_capital(label)} lost the keyboard after {pressed} of {len(chords)} key presses, so I stopped."
    if saving is not None and target is not None:
        return _check_save(ctx, target, before, saving)
    outcome = ""
    if check != FRONT:
        end = time.monotonic() + KEY_WAIT
        outcome = _outcome(desktop, before)
        while not outcome and time.monotonic() < end:
            ctx.cancel.check()
            time.sleep(0.15)
            outcome = _outcome(desktop, before)
    ctx.notes["keys"] = Pressed(wid, label, before.title, before.active, before.workspace, check, combo, outcome)
    said = f"Pressed {spoken_combo(combo)}{_times_said(times)} {'on' if target is None else 'in'} {label}"
    if check != FRONT and not outcome:
        return f"{said}, but {_STILL[check]}."
    done = f"{said}: {does}." if does else f"{said}."
    return f"{done} {then}" if then else done


@dataclass(frozen=True)
class Saving:
    """A document before its save key: the file name its title shows, whether the title shows unsaved changes, and
    the files on disk it may be, each with its modification time (None while it does not exist)."""

    name: str
    unsaved: bool
    files: tuple[tuple[Path, int | None], ...]


# Files of the title's name looked at on disk, and entries listed in a project to find them; folders never searched.
_MAX_NAMED = 20
_MAX_LISTED = 20000
_SKIPPED = frozenset({"node_modules", "__pycache__", "venv", "build", "dist", "target"})
# What a save left that is evidence of nothing: the step is unconfirmed (voice_os.contracts), never repeated.
_UNSEEN = "no read-back"


def _mtime(path: Path) -> int | None:
    try:
        return path.stat().st_mtime_ns if path.is_file() else None
    except OSError:
        return None


def _named_files(root: Path, name: str) -> list[Path]:
    """The files called ``name`` in a project folder: at most _MAX_NAMED, from at most _MAX_LISTED entries, never in
    hidden or generated folders. Fewer when the folder is larger; then the save may stay unconfirmed."""
    found: list[Path] = []
    listed = 0
    for folder, folders, files in os.walk(root):
        folders[:] = sorted(item for item in folders if not item.startswith(".") and item not in _SKIPPED)
        listed += len(folders) + len(files)
        if name in files:
            found.append(Path(folder) / name)
        if len(found) >= _MAX_NAMED or listed > _MAX_LISTED:
            break
    return found


def _title_of(kind: str, title: str) -> tuple[str, bool]:
    """The file name a window title shows and whether it shows unsaved changes (voice_os.context.parse_title: VS
    Code's leading "●", Mousepad's and gedit's "*")."""
    from voice_os.context import parse_title

    named = parse_title(kind, title)
    return (named.name.strip() if named.view == "file" else ""), named.unsaved


def _document(ctx: Any, target: Target) -> Saving:
    """The document in ``target`` before its save key. Where it is on disk is known from a path in the title itself
    ("/home/ahmad/notes.txt - Mousepad", gedit's "notes.txt (~/Documents) - gedit") or, in VS Code, from the
    approved project its title names (the files of that name there); otherwise it has no files, and its save can
    only be unconfirmed."""
    from voice_os.context import code_title
    from voice_os.projects import find_root

    name, unsaved = _title_of(target.kind, target.title)
    paths: list[Path] = []
    try:
        folder = re.fullmatch(r"(?P<name>[^()]+?) \((?P<folder>~?/[^()]*)\)", name)
        if folder:
            paths = [Path(folder.group("folder")).expanduser() / folder.group("name")]
        elif name.startswith(("/", "~/")):
            paths = [Path(name).expanduser()]
        elif name and "/" not in name and target.kind == "code":
            root = find_root(ctx.files, code_title(target.title).workspace)
            paths = [] if root is None else _named_files(root.path, name)
    except Exception:
        paths = []
    return Saving(name, unsaved, tuple((path, _mtime(path)) for path in paths))


def _front_other(desktop: Any, wid: int) -> str:
    """The title of the window in front when it is neither ``wid`` nor Voice OS: a dialog the save key opened
    (Save As, an overwrite or error question); "" when there is none."""
    active = _active_id(desktop)
    if active is None or active == wid:
        return ""
    title = " ".join(_title(desktop, active).split())
    if title in OWN_TITLES:
        return ""
    return title[:60] or "a window with no title"


def _check_save(ctx: Any, target: Target, before: Pressed, saving: Saving) -> str:
    """Said after the save key, from what shows the file was written: a file of the title's name changed on disk
    while the title shows no unsaved changes. A window that opens instead (Save As, a question) is not a save and
    is left to the person: nothing is typed or pressed in it. An unchanged title or no evidence is not a save."""
    desktop, label = ctx.desktop, before.label
    said = f"Pressed {spoken_combo(before.combo)} in {label}"
    end = time.monotonic() + KEY_WAIT
    while True:
        dialog = _front_other(desktop, target.wid)
        if dialog:
            note, text = f"a window opened: {dialog}", (
                f"{said}, but it did not save: a window opened instead, {dialog}. The file is not saved until you "
                "finish or cancel that window yourself; I do not type a name or press Enter in it.")
            break
        name, unsaved = _title_of(target.kind, _title(desktop, target.wid))
        written = [path for path, mtime in saving.files if _mtime(path) not in (None, mtime)]
        if written and not unsaved:
            ctx.notes["keys"] = replace(before, outcome=f"{written[0].name} written on disk", saved=True)
            return f"{said}: {written[0].name} is saved."
        cleared = saving.unsaved and not unsaved and name == saving.name
        if cleared and not saving.files:
            note, text = _UNSEEN, (f"{said}. Its title no longer shows unsaved changes, but I cannot see the file "
                                   "on disk, so the save is not confirmed.")
            break
        if time.monotonic() >= end:
            if written:
                note, text = _UNSEEN, (f"{said}. The file changed on disk, but the title still shows unsaved "
                                       "changes, so the save is not confirmed.")
            elif unsaved:
                note, text = "unsaved changes still shown", (f"{said}, but its title still shows unsaved changes, so "
                                                             "it is not saved.")
            elif cleared:
                note, text = _UNSEEN, (f"{said}. Its title no longer shows unsaved changes, but "
                                       f"{saving.files[0][0].name} on disk did not change, so the save is not "
                                       "confirmed.")
            else:
                note, text = _UNSEEN, f"{said}, but I saw no sign that it saved, so the save is not confirmed."
            break
        ctx.cancel.check()
        time.sleep(0.15)
    ctx.notes["keys"] = replace(before, outcome=note)
    return text


def verify_keys(_arguments: dict[str, str], ctx: Any, said: str) -> tuple[bool, str]:
    """The keys reached the window: it is still in front, or the title, window or workspace changed as checked."""
    note = ctx.notes.get("keys")
    if not isinstance(note, Pressed) or not said.startswith("Pressed "):
        return False, said
    if note.check == SAVED:
        # Only the file seen written on disk is a save; a dialog, an unchanged title or no evidence is not.
        return note.saved, note.outcome or "no read-back"
    if note.check != FRONT:
        if note.outcome:
            return True, note.outcome
        # The keys may have done something the check cannot see: unconfirmed, and never repeated.
        return False, "title unchanged" if note.check == TITLE else "no read-back"
    active = _active_id(ctx.desktop)
    if active is None:
        return False, "no read-back"
    if note.wid is None or active == note.wid:
        return True, f"{note.label} is still in front; the effect of the keys is not visible to Voice OS"
    return True, "another window came to the front after the keys"


def run_key_action(arguments: dict[str, str], ctx: Any) -> str:
    action = BY_NAME[arguments["action"]]
    times = int(arguments["times"])
    ctx.notes.pop("keys", None)
    target = window_in_use(ctx.desktop)
    context = context_of(target)
    if action.bound:
        bound = shortcuts()
        if not bound:
            return "I cannot read the desktop's keyboard shortcuts, so I pressed nothing."
        combo = desktop_combo(action, bound)
        if not combo:
            return f"No key is bound to {action.does} on this desktop, so I pressed nothing."
        danger = _DANGEROUS.search(bound.get(combo, ""))
        if danger:
            return f"I never press {spoken_combo(combo)} here: it is bound to {danger.group(0)}."
        if _unknown_command(bound.get(combo, "")):
            return _OWN_COMMAND.format(keys=spoken_combo(combo))
        return _press(ctx, target, combo, times, action.check, action.does, desktop_keys=True)
    elsewhere = moved(arguments, ctx.desktop, None if target is None else target.wid, "pressed nothing")
    if elsewhere:
        return elsewhere
    if target is None:
        return "I cannot see a window to press keys in."
    why = action.refuse.get(context)
    if why:
        return why
    combo = combo_for(action, context)
    if not combo:
        return f"{_capital(label_of(target))} has no {action.does}. Say what can I do here."
    if context == TERMINAL and not _xfce_terminal(ctx.desktop, target):
        return "I press keys only in Xfce Terminal, whose own keys never reach the program inside."
    if context == TERMINAL and not all(chord in TERMINAL_KEYS for chord in combo.split()):
        return "In the terminal I press only its own keys, which never reach the program in it. Nothing was pressed."
    if context == VSCODE:
        rebound = code_rebound()
        if rebound is None:
            return "I cannot read VS Code's keybindings.json, so I do not know what its keys do there. Nothing was pressed."
        if combo in rebound or any(chord in rebound for chord in combo.split()):
            return (f"Your VS Code keybindings.json changes {spoken_combo(combo)}, so I do not press it for "
                    f"{action.does}. Say press and the keys you want.")
    return _press(ctx, target, combo, times, action.check, action.does, then=action.then)


def _xfce_terminal(desktop: Any, target: Target) -> bool:
    try:
        return "xfce4-terminal" in str(desktop.wm_class(target.wid))
    except Exception:
        return False


def run_press_keys(arguments: dict[str, str], ctx: Any) -> str:
    combo = canonical(arguments["keys"])
    times = int(arguments["times"])
    ctx.notes.pop("keys", None)
    target = window_in_use(ctx.desktop)
    elsewhere = moved(arguments, ctx.desktop, None if target is None else target.wid, "pressed nothing")
    if elsewhere:
        return elsewhere
    if target is None:
        return "I cannot see a window to press keys in."
    context = context_of(target)
    never = _never_here(combo, context, target.label)
    if never:
        return never
    if context == FIREFOX and robot_check(target.title):
        return "This page is a robot check, which I do not answer, so I pressed nothing."
    if context == VSCODE:
        # A key keybindings.json binds may run anything there (git.push), whatever press_tier says of its keys.
        rebound = code_rebound()
        if rebound is None:
            return "I cannot read VS Code's keybindings.json, so I do not know what its keys do there. Nothing was pressed."
        changed_here = combo if combo in rebound else next((chord for chord in combo.split() if chord in rebound), "")
        if changed_here:
            return (f"Your VS Code keybindings.json changes {spoken_combo(changed_here)}, so I do not know what it "
                    "does there. Nothing was pressed.")
    bound = shortcuts()
    if not bound:
        # Unread, any key may start a run dialog, the task manager or a logout here (Alt+F2, Super+R,
        # Ctrl+Shift+Escape): as for the desktop's own actions, nothing is pressed.
        return ("I cannot read the desktop's keyboard shortcuts, so I do not know what these keys would start. "
                "Nothing was pressed.")
    for chord in combo.split():
        danger = _DANGEROUS.search(bound.get(chord, ""))
        if danger:
            # Only the program is said: a command line bound to a key may hold anything (it goes to the audit log).
            return f"I never press {spoken_combo(chord)} here: it is bound to {danger.group(0)}."
        if _unknown_command(bound.get(chord, "")):
            # Not even the program is said: a script's path or arguments may hold anything.
            return _OWN_COMMAND.format(keys=spoken_combo(chord))
    desktop_keys = all(_taken_by_desktop(chord, bound) for chord in combo.split())
    if context == TERMINAL:
        if any(bound.get(chord) == _CLOSES for chord in combo.split()):
            return "That closes the terminal, which ends the programs in it, so I do not press it there."
        terminal_keys = _xfce_terminal(ctx.desktop, target) and all(chord in TERMINAL_KEYS for chord in combo.split())
        if not terminal_keys and not desktop_keys:
            return ("In the terminal I press only keys that zoom, switch tabs, scroll or copy; nothing else reaches "
                    "the program in it. Nothing was pressed.")
    return _press(ctx, target, combo, times, FRONT, "", desktop_keys=desktop_keys)


# The pointer.
_PLACES = {
    "centre": (0.5, 0.5), "center": (0.5, 0.5), "middle": (0.5, 0.5),
    "top": (0.5, EDGE), "bottom": (0.5, 1 - EDGE), "left": (EDGE, 0.5), "right": (1 - EDGE, 0.5),
    "top left": (EDGE, EDGE), "top right": (1 - EDGE, EDGE), "bottom left": (EDGE, 1 - EDGE),
    "bottom right": (1 - EDGE, 1 - EDGE),
}
_PLACE_WORDS = {"upper left": "top left", "upper right": "top right", "lower left": "bottom left",
                "lower right": "bottom right", "center": "centre", "middle": "centre"}
_DIRECTIONS = {"up": (0, -1), "down": (0, 1), "left": (-1, 0), "right": (1, 0)}
# No middle button: on X11 it pastes the selection into the text box or terminal under the pointer (VS Code's
# editor and terminal panel and Firefox do so on Linux), a field nobody checked, as Ctrl+V would (_PASTES).
_BUTTONS = {"left": 1, "right": 3, "double": 1}
_WHEEL = {"up": 4, "down": 5, "left": 6, "right": 7}


def place_point(rect: tuple[int, int, int, int], place: str) -> tuple[int, int]:
    """A named place inside a rectangle (left, top, width, height), a tenth in from its edges."""
    left, top, width, height = rect
    across, down = _PLACES[place]
    return left + round(across * width), top + round(down * height)


def clamp(point: tuple[int, int], screen: tuple[int, int] | None) -> tuple[int, int]:
    """The point kept on the screen."""
    if screen is None:
        return max(0, point[0]), max(0, point[1])
    return min(max(0, point[0]), screen[0] - 1), min(max(0, point[1]), screen[1] - 1)


def _screen_size(desktop: Any) -> tuple[int, int] | None:
    try:
        size = desktop.screen_size()
    except Exception:
        return None
    if isinstance(size, tuple) and len(size) == 2 and size[0] > 0 and size[1] > 0:
        return int(size[0]), int(size[1])
    return None


def _pointer(desktop: Any) -> tuple[int, int] | None:
    try:
        here = desktop.pointer()
    except Exception:
        return None
    return (int(here[0]), int(here[1])) if here else None


def run_move_pointer(arguments: dict[str, str], ctx: Any) -> str:
    desktop = ctx.desktop
    ctx.notes.pop("pointer", None)
    place, whole = arguments["place"], arguments["of"]
    screen = _screen_size(desktop)
    if whole == "screen":
        if screen is None:
            return "I cannot read the screen's size, so the pointer did not move."
        rect, where = (0, 0, screen[0], screen[1]), "the screen"
    else:
        target = window_in_use(desktop)
        if target is None:
            return "I cannot see a window to move the pointer to."
        left, top, width, height = desktop.geometry(target.wid)
        rect, where = (int(left), int(top), int(width), int(height)), label_of(target)
        if rect[2] <= 0 or rect[3] <= 0:
            return f"I cannot read where {where} is, so the pointer did not move."
    point = clamp(place_point(rect, place), screen)
    ctx.cancel.check()
    desktop.point(point[0], point[1])
    ctx.notes["pointer"] = point
    return f"The pointer is at the {place} of {where}."


def run_nudge_pointer(arguments: dict[str, str], ctx: Any) -> str:
    desktop = ctx.desktop
    ctx.notes.pop("pointer", None)
    here = _pointer(desktop)
    if here is None:
        return "I cannot find the pointer."
    steps = int(arguments["steps"])
    across, down = _DIRECTIONS[arguments["direction"]]
    point = clamp((here[0] + across * steps * STEP_PIXELS, here[1] + down * steps * STEP_PIXELS), _screen_size(desktop))
    ctx.cancel.check()
    desktop.point(point[0], point[1])
    ctx.notes["pointer"] = point
    moved = abs(point[0] - here[0]) + abs(point[1] - here[1])
    if moved == 0:
        edge = {"up": "top", "down": "bottom"}.get(arguments["direction"], arguments["direction"])
        return f"The pointer is already at the {edge} edge of the screen."
    return f"Moved the pointer {arguments['direction']} {moved} pixels."


def verify_pointer(_arguments: dict[str, str], ctx: Any, said: str) -> tuple[bool, str]:
    wanted = ctx.notes.get("pointer")
    here = _pointer(ctx.desktop)
    if not isinstance(wanted, tuple) or here is None:
        return False, said
    near = abs(here[0] - wanted[0]) <= 3 and abs(here[1] - wanted[1]) <= 3
    return near and not said.startswith("The pointer is already"), f"pointer at {here[0]},{here[1]}"


def word_under(words: Iterable[Word], x: int, y: int, slack: int = 3) -> Word | None:
    """The readable word whose box holds the point (screen coordinates), the smallest when boxes overlap."""
    found = [word for word in words
             if word.conf >= 30 and re.search(r"[A-Za-z0-9]", word.text)
             and word.origin_x + word.left - slack <= x <= word.origin_x + word.left + word.width + slack
             and word.origin_y + word.top - slack <= y <= word.origin_y + word.top + word.height + slack]
    return min(found, key=lambda word: word.width * word.height) if found else None


def _popups(desktop: Any, wid: int) -> list[int]:
    try:
        return [int(popup) for popup in desktop.popups(wid)]
    except Exception:
        return []


def _pointer_window(desktop: Any) -> int | None:
    try:
        found = desktop.pointer_window()
    except Exception:
        return None
    return int(found) if isinstance(found, int) else None


# A robot check's own words, as the screen reader spells them ("I'm not a robot" reads as "i m not a robot").
_ROBOT_WORDS = re.compile(r"\b(?:not a robot|captcha|recaptcha|hcaptcha|verify you are human|are you human|"
                          r"i am human)\b")
# File names that run something when opened: launchers, scripts, programs.
_RUNNABLE = re.compile(r"\.(?:desktop|sh|bash|zsh|run|bin|appimage|exe|py|pl|rb|jar)$", re.IGNORECASE)


def _span(words: list[Word], match: Word) -> list[Word]:
    """The words of the label the pointer is on, as voice_os.clicks.control_text joins them."""
    label = control_text(words, match)
    return [word for word in words if word.line == match.line and control_text(words, word) == label]


def _runnable(words: list[Word], match: Word) -> bool:
    """True when the label the pointer is on names a launcher, script or program ("Install Handy.desktop")."""
    return any(_RUNNABLE.search(word.text.strip(" \"'()[]")) for word in _span(words, match))


def _sayable(label: str, raw: str) -> str:
    """A label as it may be said, and so kept in the audit log: "" when it is long or may hold a secret (a key's
    shape or "password:", as voice_os.files withholds them)."""
    from voice_os.files import _withhold

    tokens = label.split()
    if len(tokens) > 6 or any(len(token) > 24 for token in tokens):
        return ""
    return "" if _withhold(raw)[1] else label


def _shown(words: list[Word], match: Word) -> str:
    """The label the pointer is on as it may be said ("" when long or perhaps secret)."""
    return _sayable(control_text(words, match), " ".join(word.text for word in _span(words, match)))


def _named_under(screen: Any, wid: int, x: int, y: int) -> tuple[str, str]:
    """The accessible name of the smallest named control whose box holds the point, as spoken words and as it may be
    said; ("", "") when the accessibility tree names none there. An icon button's name ("Send", "Delete") shows in
    no screenshot, as voice_os.clicks finds when it clicks a control by its words."""
    found = [control for control in _accessible(screen, wid)
             if re.search(r"[A-Za-z0-9]", control.name)
             and control.x <= x <= control.x + control.width and control.y <= y <= control.y + control.height]
    if not found:
        return "", ""
    name = min(found, key=lambda control: control.width * control.height).name
    spoken = " ".join(re.findall(r"[a-z0-9]+", name.casefold()))
    return spoken, _sayable(spoken, name)


def run_click_pointer(arguments: dict[str, str], ctx: Any) -> str:
    """Click where the pointer is. The words under it, and the accessible name of the control there, are read first
    and decide whether the click is allowed.

    The step's tier is known before the click: "click here" is tier 1 and clicks only a plain readable word (one
    with a letter); double clicks are tier 2, were approved, and need words or an accessible name; "click anyway"
    is tier 3, since what nothing names may be an icon-only Send, Delete or Sync button, and waits for approve
    submit. None of them clicks a control whose words or accessible name send, pay or delete: that is "click
    send", which asks for approve submit. Nothing here raises a tier.
    A robot check is never answered. The file manager opens what is clicked (single-click is on here: xfconf
    thunar /misc-single-click, 2026-11-02), so a launcher, script or program is never clicked there, and neither
    is anything without a readable name under the pointer (an icon, whose name is drawn beside it).
    """
    button, mode = arguments["button"], arguments["mode"]
    desktop = ctx.desktop
    ctx.notes.pop("pointer_click", None)
    target = window_in_use(desktop)
    elsewhere = moved(arguments, desktop, None if target is None else target.wid, "did not click")
    if elsewhere:
        return elsewhere
    if target is None:
        return "I cannot see a window to click in."
    if target.kind == "terminal":
        return "I will not click in the terminal."
    label = label_of(target)
    here = _pointer(desktop)
    if here is None:
        return "I cannot find the pointer."
    popups = _popups(desktop, target.wid)
    under = _pointer_window(desktop)
    if under is None or (under != target.wid and under not in popups):
        return f"The pointer is not over {label}, so I did not click. Say move the mouse to the centre."
    words = shown = ""
    if button in {"left", "double"}:
        if ctx.screen is None:
            return "I cannot read the screen, so I did not click."
        seen = list(ctx.screen.control_words(under, cancel=ctx.cancel))
        ctx.cancel.check()
        word = word_under(seen, *here)
        words = control_text(seen, word) if word is not None else ""
        shown = _shown(seen, word) if word is not None else ""
        # The tree is the window's own: over an open menu it would name the control beneath the menu.
        named, named_shown = _named_under(ctx.screen, target.wid, *here) if under == target.wid else ("", "")
        ctx.cancel.check()
        if (robot_check(target.title, " ".join(item.text for item in seen)) or _ROBOT_WORDS.search(words)
                or _ROBOT_WORDS.search(named)):
            return "That is a robot check, which I do not answer, so I did not click."
        # The screen's words, then the accessible name: an icon-only Send button reads as nothing on the screen.
        for found, said in ((words, shown), (named, named_shown)):
            if found and tier_for_label(found) >= 3:
                if not said:
                    return ("The pointer is on a control that sends, pays or deletes. Say click and its words; I "
                            "will ask for approve submit.")
                return f"The pointer is on {said}. Say click {said}; I will ask for approve submit."
        # I-3: a control that closes, quits or saves is tier 2 by its words (clicks.CLOSES); "click here" is tier 1,
        # fixed before the screen was read, so it is refused and the click by its words, which asks, is offered.
        for found, said in ((words, shown), (named, named_shown)):
            if found and tier_for_label(found) == 2 and button == "left" and mode == "word":
                if not said:
                    return ("The pointer is on a control that closes, quits or saves. Say click and its words; I will "
                            "ask for approve.")
                return f"The pointer is on {said}. Say click {said}; I will ask for approve."
        if word is not None and context_of(target) == THUNAR and _runnable(seen, word):
            return (f"In the file manager a click opens {shown or 'that file'}, which looks like a launcher, script "
                    "or program, so I did not click. Open it yourself if you mean to.")
        if word is None and context_of(target) == THUNAR:
            # On an icon the name is drawn beside or under it, not under the pointer: it could be a launcher.
            return ("In the file manager a click opens what it is on, and no name is under the pointer to show what "
                    "that is, so I did not click. Point at its name, then say click here.")
        # A read without letters (a count or badge on an icon: "2", "+") names nothing the control does.
        readable = bool(re.search(r"[A-Za-z]", words))
        if not readable and button == "left" and mode == "word":
            return ("Nothing readable is under the pointer, so I did not click. Say click anyway, and I will ask "
                    "for approve submit.")
        if not readable and not named and button == "double":
            return ("Nothing readable is under the pointer, so I did not double-click. Say click anyway, and I will "
                    "ask for approve submit.")
        if _pointer(desktop) != here:
            return "The pointer moved, so I did not click."
    if under == target.wid and not _bring_to_front(desktop, target):
        return f"{_capital(label)} did not take focus, so I did not click."
    ctx.cancel.check()
    before, menus = take(desktop, target.wid), set(popups)
    desktop.press_button(_BUTTONS[button], 2 if button == "double" else 1)
    reason, gone = "", False
    end = time.monotonic() + CLICK_WAIT
    while True:
        ctx.cancel.check()
        # The click path's verdict (voice_os.visualcheck): a window that went away proves nothing about the click.
        verdict = judge(before, take(desktop, target.wid))
        gone = verdict.kind == GONE
        reason = verdict.reason if verdict.kind == CHANGED else ""
        if not reason and not gone and set(_popups(desktop, target.wid)) != menus:
            reason = "a menu opened or closed"
        if reason or gone or time.monotonic() >= end:
            break
        time.sleep(0.2)
    ctx.notes["pointer_click"] = reason or (WINDOW_GONE if gone else "nothing changed after click")
    done = {"left": "Clicked", "double": "Double-clicked", "right": "Right-clicked"}[button]
    what = f" {shown}" if shown else (" at the pointer" if button in {"left", "double"} else "")
    if gone:
        return (f"I {done[:1].lower()}{done[1:]}{what} in {label}, and then its window was no longer shown, so I "
                "cannot confirm what the click did. Check it before trying again.")
    if not reason:
        return f"I {done[:1].lower()}{done[1:]}{what} in {label}, but nothing visible changed. Check it before trying again."
    return f"{done}{what} in {label}."


def verify_click_pointer(_arguments: dict[str, str], ctx: Any, said: str) -> tuple[bool, str]:
    evidence = str(ctx.notes.get("pointer_click", said))
    done = said.startswith(("Clicked", "Double-clicked", "Right-clicked"))
    return done and evidence != "nothing changed after click", evidence


def _thumbnail(desktop: Any, wid: int) -> bytes:
    try:
        return bytes(desktop.thumbnail(wid) or b"")
    except Exception:
        return b""


def _moved(before: bytes, after: bytes) -> bool:
    """True when the window's picture moved, judged as voice_os.visualcheck.difference judges a click: a blinking caret or a
    hover colour changes a pixel of the 32x32 picture by less than that, and does not count as a scroll."""
    if not before or len(after) != len(before):
        return False
    return sum(1 for old, new in zip(before, after, strict=True) if abs(old - new) > _PIXEL_STEP) >= _PIXELS_CHANGED


def run_scroll_pointer(arguments: dict[str, str], ctx: Any) -> str:
    """Turn the wheel over the window in use: where the pointer is when it is over that window, else at its centre
    when nothing covers it there (and the pointer goes back). A terminal scrolls by its own Shift+Page keys, which
    send nothing to the program."""
    direction, times = arguments["direction"], int(arguments["times"])
    desktop = ctx.desktop
    ctx.notes.pop("scroll", None)
    target = window_in_use(desktop)
    if target is None:
        return "I cannot see a window to scroll."
    label = label_of(target)
    # The picture before is taken once the terminal is in front or the pointer is in place, just before the scroll.
    if target.kind == "terminal":
        if direction in {"left", "right"}:
            return "I scroll the terminal only up or down."
        if not _xfce_terminal(desktop, target):
            return "I scroll only Xfce Terminal, by its own keys, so nothing reaches the program inside."
        if not _bring_to_front(desktop, target):
            return "The terminal did not take focus, so I did not scroll."
        before = _thumbnail(desktop, target.wid)
        pressed = _send(ctx, target, ["shift+Prior" if direction == "up" else "shift+Next"] * times, follow=True)
        if pressed < times:
            return f"The terminal lost the keyboard after {pressed} of {times} key presses, so I stopped."
    else:
        here = _pointer(desktop)
        mine = {target.wid, *_popups(desktop, target.wid)}
        over = here is not None and _pointer_window(desktop) in mine
        if not over:
            left, top, width, height = desktop.geometry(target.wid)
            desktop.point(left + width // 2, top + height // 2)
            if _pointer_window(desktop) not in mine:
                # The wheel turns whatever window is under the pointer, and another one covers this one there.
                if here is not None:
                    desktop.point(here[0], here[1])
                return f"Another window covers the middle of {label}, so I did not scroll."
        before = _thumbnail(desktop, target.wid)
        ctx.cancel.check()
        desktop.wheel(_WHEEL[direction], times * WHEEL_STEP)
        if not over and here is not None:
            desktop.point(here[0], here[1])
    ctx.cancel.check()
    time.sleep(SCROLL_SETTLE)
    after = _thumbnail(desktop, target.wid)
    moved = _moved(before, after)
    ctx.notes["scroll"] = "the window moved" if moved else "the window did not move"
    if not moved:
        return f"I scrolled {direction} in {label}, but nothing moved. It may be at the end."
    return f"Scrolled {direction}{_times_said(times)} in {label}."


def verify_scroll(_arguments: dict[str, str], ctx: Any, said: str) -> tuple[bool, str]:
    evidence = str(ctx.notes.get("scroll", said))
    return said.startswith("Scrolled ") and evidence == "the window moved", evidence


# "what can I do here"
_GENERAL = ("press and the keys", "move the mouse to the centre", "click here", "right click", "scroll down five times")
# What each place refuses of those: no click in a terminal, and with no window in use only the screen is left.
_NOT_HERE = {TERMINAL: frozenset({"click here", "right click"}), DESKTOP: frozenset(_GENERAL)}


def can_do(context: str) -> list[str]:
    """The short phrases the place understands: its own actions, the desktop's, then the pointer and keys."""
    own: list[str] = []
    for action in CATALOG:
        if action.listed and not action.bound and context not in action.refuse and combo_for(action, context):
            own.append(action.named.get(context, action.phrases[0]))
    if any(combo_for(BY_NAME[f"tab_{number}"], context) for number in range(1, 9)):
        own.append("go to tab three")
    desktop = [action.phrases[0] for action in CATALOG if action.listed and action.bound]
    general = [phrase for phrase in _GENERAL if phrase not in _NOT_HERE.get(context, frozenset())]
    if context == DESKTOP:
        general.append("move the mouse to the centre of the screen")
    return [*own, *desktop, "go to workspace two", *general]


def run_list_key_actions(arguments: dict[str, str], ctx: Any) -> str:
    target = window_in_use(ctx.desktop)
    context = context_of(target)
    phrases = can_do(context)
    start = 0
    earlier = ctx.notes.get("can_do")
    if arguments["page"] == "next" and isinstance(earlier, tuple) and earlier[0] == context and earlier[1] < len(phrases):
        start = int(earlier[1])
    chunk = phrases[start:start + MAX_SAID]
    end = start + len(chunk)
    ctx.notes["can_do"] = (context, end, len(phrases))
    place = label_of(target)
    more = f" And {len(phrases) - end} more: say what else can I do here." if end < len(phrases) else ""
    lead = "Also in" if start else "In"
    return f"{lead} {place} you can say: {', '.join(chunk)}.{more}"


def verify_list_key_actions(_arguments: dict[str, str], ctx: Any, said: str) -> tuple[bool, str]:
    note = ctx.notes.get("can_do")
    if not isinstance(note, tuple):
        return False, said
    return said.startswith(("In ", "Also ")), f"{note[1]} of {note[2]} phrases said for {note[0]}"


# Phrases.
_HELP = frozenset({"what can i do here", "what can i do in this window", "what can i do in this app",
                   "what can i say here", "what keys can i press", "what shortcuts are there"})
_HELP_MORE = frozenset({"what else can i do here", "what else can i do", "what else can i say here"})
_CLICKS = {
    "click": ("left", "word"), "click here": ("left", "word"), "left click": ("left", "word"),
    "left click here": ("left", "word"), "click anyway": ("left", "anyway"), "click here anyway": ("left", "anyway"),
    "left click anyway": ("left", "anyway"), "double click": ("double", "word"), "double click here": ("double", "word"),
    "right click": ("right", "word"), "right click here": ("right", "word"),
}
_MIDDLE = frozenset({"middle click", "middle click here"})
MIDDLE = ("I never middle-click: it pastes the selection into whatever text box or terminal is under the "
          "pointer. To paste, start dictation in the field, then say paste it.")
_POINTER = r"(?:the )?(?:mouse|pointer|mouse pointer|mouse cursor)"
_PLACE = (r"(?P<place>top left|top right|bottom left|bottom right|upper left|upper right|lower left|lower right"
          r"|top|bottom|left|right|centre|center|middle)")
_MOVE_TO = re.compile(rf"^(?:move|put) {_POINTER} to the {_PLACE}(?: corner| side| edge)?"
                      r"(?: of (?:the |this |my )?(?P<of>window|screen))?$")
_NUDGE = re.compile(rf"^move {_POINTER} (?P<direction>up|down|left|right)"
                    r"(?: (?:(?P<bit>a bit|a little)|(?P<n>[a-z0-9]+(?: [a-z0-9]+)??)(?: steps?| times?)?))?$")
_SCROLL = re.compile(r"^scroll (?P<direction>left|right|up|down)$")
_GOTO_TAB = re.compile(r"^(?:go to|switch to|open) tab (?:number )?(?P<n>[a-z0-9]+)$")
_WORKSPACE = re.compile(r"^(?:go to|switch to|show) workspace (?:number )?(?P<n>[a-z0-9]+)$")
_GOTO_LINE = re.compile(r"^go to line(?: (?:number )?(?P<n>[a-z0-9]+(?: [a-z0-9]+){0,4}))?$")
_LINE_WORDS = frozenset({*_NUMBER_NAMES, "ten", "eleven", "twelve", "thirteen", "fourteen", "fifteen", "sixteen",
                         "seventeen", "eighteen", "nineteen", "twenty", "thirty", "forty", "fifty", "sixty",
                         "seventy", "eighty", "ninety", "hundred", "thousand", "and"})


def match(phrase: str) -> Match:
    keys = pressed_keys(phrase)
    if keys is not None:
        return keys
    if phrase in _HELP:
        return "list_key_actions", {"page": "first"}
    if phrase in _HELP_MORE:
        return "list_key_actions", {"page": "next"}
    if phrase in _MIDDLE:
        return MIDDLE
    if phrase in _CLICKS:
        button, mode = _CLICKS[phrase]
        return "click_pointer", {"button": button, "mode": mode, **unbound()}
    found = _MOVE_TO.match(phrase)
    if found:
        place = _PLACE_WORDS.get(found.group("place"), found.group("place"))
        return "move_pointer", {"place": place, "of": found.group("of") or "window"}
    found = _NUDGE.match(phrase)
    if found:
        steps = 1 if found.group("bit") or not found.group("n") else _count(found.group("n"))
        if steps is None:
            return None
        if not 1 <= steps <= MAX_TIMES:
            return f"I move the pointer at most {MAX_TIMES} steps at a time."
        return "nudge_pointer", {"direction": found.group("direction"), "steps": str(steps)}
    found = _GOTO_TAB.match(phrase)
    if found:
        number = number_word(found.group("n"))
        if number is None:
            return None
        return ("key_action", {"action": f"tab_{number}", "times": "1", **unbound()}) if 1 <= number <= 8 else (
            "I go to tabs one to eight by number.")
    found = _WORKSPACE.match(phrase)
    if found:
        number = number_word(found.group("n"))
        if number is None:
            return None
        return ("key_action", {"action": f"workspace_{number}", "times": "1", **unbound()}) if 1 <= number <= 12 else (
            "I go to workspaces one to twelve by number.")
    found = _GOTO_LINE.match(phrase)
    if found and all(token.isdigit() or token in _LINE_WORDS for token in (found.group("n") or "").split()):
        # The box opens; the number is never typed into it (it is not a proved field).
        return "key_action", {"action": "goto_line", "times": "1", **unbound()}
    rest, times = _times(phrase)
    found = _SCROLL.match(rest)
    if found and (rest != phrase or found.group("direction") in {"left", "right"}):
        # "scroll down" alone stays page control; a count or a sideways scroll is the wheel here.
        if not 1 <= times <= MAX_TIMES:
            return f"I scroll at most {MAX_TIMES} times at once."
        return "scroll_pointer", {"direction": found.group("direction"), "times": str(times)}
    action = _BY_PHRASE.get(rest)
    if action is None:
        return None
    if rest != phrase and not action.repeats:
        return f"I do {action.does} once at a time. Say it again to repeat it."
    if not 1 <= times <= MAX_TIMES:
        return f"I repeat a key at most {MAX_TIMES} times."
    return "key_action", {"action": action.name, "times": str(times), **unbound()}


def takes(phrase: str) -> bool:
    """True for a key or pointer phrase that the click parser would otherwise read as words on a control:
    "press control shift p", "press enter", "hit escape", "click here", "click anyway"."""
    return pressed_keys(phrase) is not None or phrase in _CLICKS


# Argument checks and tiers.
def _number(value: str, top: int = MAX_TIMES) -> bool:
    return value.isdigit() and 1 <= int(value) <= top


def _valid_action(arguments: dict[str, str]) -> bool:
    action = BY_NAME.get(arguments.get("action", ""))
    times = arguments.get("times", "")
    return (set(arguments) == {"action", "times", *BOUND} and bound_ok(arguments) and action is not None
            and _number(times) and (times == "1" or action.repeats))


def _valid_combo(combo: str) -> bool:
    chords = combo.split()
    return 1 <= len(chords) <= 2 and all(_COMBO.match(chord) and chord.split("+")[-1] in _KEYSYMS for chord in chords)


def _valid_press(arguments: dict[str, str]) -> bool:
    combo, times = arguments.get("keys", ""), arguments.get("times", "")
    if (set(arguments) != {"keys", "times", *BOUND} or not bound_ok(arguments) or not _valid_combo(combo)
            or not _number(times)):
        return False
    tier = press_tier(combo)
    return tier < 4 and (tier < 2 or times == "1")


def _action_tier(arguments: dict[str, str]) -> int:
    action = BY_NAME.get(arguments.get("action", ""))
    return action.tier if action is not None else 4


def _press_tier(arguments: dict[str, str]) -> int:
    combo = arguments.get("keys", "")
    return press_tier(combo) if _valid_combo(combo) else 4


def _click_tier(arguments: dict[str, str]) -> int:
    """1 for a click on a plain word under the pointer or a right click, 2 for double clicks, 3 for "click anyway"
    (nothing names what it presses: it may be an icon-only Send or Delete), 4 for any other button (a middle click
    pastes the selection: MIDDLE)."""
    button, mode = arguments.get("button", ""), arguments.get("mode", "")
    if button == "right" or (button == "left" and mode == "word"):
        return 1
    if button not in _BUTTONS:
        return 4
    return 3 if button == "left" else 2


def _action_goal(arguments: dict[str, str]) -> str:
    action = BY_NAME.get(arguments.get("action", ""))
    if action is None:
        return "Press a key."
    times = int(arguments.get("times", "1") or 1)
    # A desktop shortcut goes to the window manager, whatever window is in use.
    where = "the window you are using" if action.bound else window_said(arguments)
    said = f"press the keys for {action.does}{_times_said(times)} in {where}"
    # A tier-2 goal is read inside "Say approve to …", so it stays lower case.
    return said if action.tier >= 2 else f"{said[:1].upper()}{said[1:]}."


def _press_goal(arguments: dict[str, str]) -> str:
    combo = arguments.get("keys", "")
    said = f"press {spoken_combo(combo)}{_times_said(int(arguments.get('times', '1') or 1))} in {window_said(arguments)}"
    return said if press_tier(combo) >= 2 else f"{said[:1].upper()}{said[1:]}."


def _click_goal(arguments: dict[str, str]) -> str:
    button, mode = arguments.get("button", ""), arguments.get("mode", "")
    named = window_said(arguments, "")
    where = f" in {named}" if named else ""
    if button == "left" and mode == "word":
        return f"Click the word under the pointer{where}."
    if button == "right":
        return f"Right-click where the pointer is{where}."
    if button == "double":
        return f"double-click where the pointer is{where}"
    return f"click where the pointer is{where}, though nothing readable is there"


def bind_window(arguments: dict[str, str], ctx: Any) -> str:
    """Before the tier and any approval (Runtime._bind): the window in use now becomes part of the step
    (voice_os.windows.BOUND), so its approval is spent on that window or on nothing. Arguments that are not unbound
    are left as they are, for the argument check."""
    if [arguments.get(key) for key in BOUND] != [UNBOUND] * len(BOUND):
        return ""
    target = window_in_use(ctx.desktop)
    arguments.update(binding(ctx.desktop, None if target is None else target.wid))
    return ""


def bind_press(arguments: dict[str, str], ctx: Any) -> str:
    """bind_window, then keys that are never pressed in the window it named are refused now, before an approval is
    asked for them (run_press_keys checks again before it presses anything)."""
    bind_window(arguments, ctx)
    target = window_in_use(ctx.desktop)
    if target is None or arguments.get("wid") != str(target.wid):
        return ""
    return _never_here(arguments.get("keys", ""), context_of(target), target.label)


PACK = Pack(
    name="keys and pointer",
    capabilities=(
        PackCapability(
            name="key_action",
            tier=1,
            arguments=frozenset({"action", "times", *BOUND}),
            run=run_key_action,
            verify=verify_keys,
            valid=_valid_action,
            goal=_action_goal,
            timeout_s=15.0,
            idempotent=False,
            tier_of=_action_tier,
            bind=bind_window,
            verify_level="delivered",
            method="keys",
            target_kind="window",
            expects="The keys were pressed in the window the step was asked for.",
            retry_limit=0,
            effects=frozenset({"keys", "pointer"}),
            category="desktop-app-control", rollback="key_action", reversible="partial",
        ),
        PackCapability(
            name="press_keys",
            tier=1,
            arguments=frozenset({"keys", "times", *BOUND}),
            run=run_press_keys,
            verify=verify_keys,
            valid=_valid_press,
            goal=_press_goal,
            timeout_s=15.0,
            idempotent=False,
            tier_of=_press_tier,
            bind=bind_press,
            verify_level="delivered",
            method="keys",
            target_kind="window",
            expects="The keys were pressed in the window the step was asked for.",
            retry_limit=0,
            effects=frozenset({"keys", "pointer"}),
            category="desktop-app-control", rollback="", reversible="no",
        ),
        PackCapability(
            name="move_pointer",
            tier=1,
            arguments=frozenset({"place", "of"}),
            run=run_move_pointer,
            verify=verify_pointer,
            valid=lambda arguments: set(arguments) == {"place", "of"} and arguments["place"] in _PLACES
                       and arguments["of"] in {"window", "screen"},
            goal=lambda arguments: f"Move the pointer to the {arguments.get('place', '')} of the "
                       f"{'screen' if arguments.get('of') == 'screen' else 'window you are using'}.",
            timeout_s=5.0,
            idempotent=True,
            verify_level="effect",
            method="click",
            target_kind="window",
            expects="The pointer is at the {place} of the {of}.",
            retry_limit=0,
            effects=frozenset({"pointer"}),
            category="desktop-app-control", rollback="move_pointer", reversible="yes",
        ),
        PackCapability(
            name="nudge_pointer",
            tier=1,
            arguments=frozenset({"direction", "steps"}),
            run=run_nudge_pointer,
            verify=verify_pointer,
            valid=lambda arguments: set(arguments) == {"direction", "steps"}
                       and arguments["direction"] in _DIRECTIONS and _number(arguments["steps"]),
            goal=lambda arguments: f"Move the pointer {arguments.get('direction', '')} by "
                       f"{int(arguments.get('steps', '1') or 1) * STEP_PIXELS} pixels.",
            timeout_s=5.0,
            idempotent=False,
            verify_level="effect",
            method="click",
            target_kind="none",
            expects="The pointer moved {direction} by the asked distance.",
            retry_limit=0,
            effects=frozenset({"pointer"}),
            category="desktop-app-control", rollback="nudge_pointer", reversible="yes",
        ),
        PackCapability(
            name="click_pointer",
            tier=1,
            arguments=frozenset({"button", "mode", *BOUND}),
            run=run_click_pointer,
            verify=verify_click_pointer,
            valid=lambda arguments: set(arguments) == {"button", "mode", *BOUND} and bound_ok(arguments)
                       and arguments["button"] in _BUTTONS and arguments["mode"] in {"word", "anyway"},
            goal=_click_goal,
            timeout_s=60.0,
            idempotent=False,
            tier_of=_click_tier,
            bind=bind_window,
            verify_level="delivered",
            method="click",
            target_kind="window",
            expects="The pointer clicked in the window the step was asked for, and the window changed.",
            retry_limit=0,
            effects=frozenset({"pointer"}),
            category="desktop-app-control", rollback="", reversible="no",
        ),
        PackCapability(
            name="scroll_pointer",
            tier=1,
            arguments=frozenset({"direction", "times"}),
            run=run_scroll_pointer,
            verify=verify_scroll,
            valid=lambda arguments: set(arguments) == {"direction", "times"}
                       and arguments["direction"] in _WHEEL and _number(arguments["times"]),
            goal=lambda arguments: f"Scroll {arguments.get('direction', '')}"
                       f"{_times_said(int(arguments.get('times', '1') or 1))} in the window you are using.",
            timeout_s=30.0,
            idempotent=False,
            verify_level="delivered",
            method="click",
            target_kind="window",
            expects="The window in use scrolled {direction}.",
            retry_limit=0,
            effects=frozenset({"keys", "pointer"}),
            category="desktop-app-control", rollback="scroll_pointer", reversible="yes",
        ),
        PackCapability(
            name="list_key_actions",
            tier=0,
            arguments=frozenset({"page"}),
            run=run_list_key_actions,
            verify=verify_list_key_actions,
            valid=lambda arguments: set(arguments) == {"page"} and arguments["page"] in {"first", "next"},
            goal=lambda _arguments: "Say what can be done in the window you are using.",
            timeout_s=5.0,
            idempotent=True,
            verify_level="self_reported",
            method="speech",
            target_kind="window",
            expects="The phrases that work in the window in use are said.",
            retry_limit=0,
            effects=frozenset(),
            category="desktop-app-control", rollback="", reversible="yes",
        ),
    ),
    match=match,
    phrases=lambda: (
        "what can i do here", "focus explorer", "toggle the sidebar", "toggle the panel", "toggle the terminal",
        "new terminal", "show the problems", "show the output", "show source control", "show the extensions",
        "show the search view", "next editor", "previous editor", "close the editor", "split the editor", "zoom in",
        "zoom out", "reset the zoom", "go to definition", "navigate back", "navigate forward",
        "open the command palette", "quick open", "go to line", "save the file", "undo", "redo", "comment the line",
        "format the document", "delete the line", "select all", "open the find bar", "next match", "previous match",
        "new document", "full screen", "show the history", "show the bookmarks", "focus the address bar",
        "open a private window", "go up a folder", "go back a folder", "show hidden files", "list view",
        "icon view", "switch window", "next workspace", "previous workspace", "show desktop",
        "open the application menu", "take a screenshot", "lock the screen", "go to tab two", "go to tab three",
        "go to workspace two", "press enter", "press escape", "press tab", "press control shift p",
        "move the mouse to the center", "click here", "right click", "double click", "scroll down five times",
    ),
    commands=("press <keys> (control shift p, alt tab, escape, f five; enter waits for approve submit) | "
              "what can i do here | focus explorer | toggle the sidebar | toggle the terminal | show the problems | "
              "zoom in | zoom out | go to tab <n> | next editor | go to definition | open the command palette | "
              "save the file | undo | show hidden files | go up a folder | switch window | next workspace | "
              "go to workspace <n> | show desktop | take a screenshot | move the mouse to the <top left..centre> | "
              "move the mouse <up/down/left/right> <n> | click here | right click | double click | "
              "scroll left | scroll down <n> times"),
)
