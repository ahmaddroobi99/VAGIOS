"""Field dictation: Firefox fields, VS Code with a spoken yes, editors, and every safety rule.

A fake text box models the caret, a selection, Shift+Left, Right, BackSpace,
Ctrl+Insert, Ctrl+A, Ctrl+Z, Tab and Enter, so the keyboard proofs run as
they do on a real field. Nothing here touches the real desktop.
"""

from __future__ import annotations

import json
import os
import tempfile
import unittest
from tests.gateways import memory_gateway, memory_log  # noqa: F401
from pathlib import Path
from unittest import mock

from voice_os.audit import AuditLog
from voice_os.cancel import CancelToken
from voice_os.desktop import Window
from voice_os.dictation import MARKER, classify, code_place, last_sentence, lands, plain_title, window_in_use
from voice_os.ptt import Actor


class Box:
    """One text field. ``chat`` boxes empty when Enter sends them."""

    def __init__(self, text: str = "", *, chat: bool = False, lines: bool = False, submits_to: str = "") -> None:
        self.text = text
        self.caret = len(text)
        self.anchor: int | None = None
        self.history: list[tuple[str, int]] = []
        self.chat = chat
        # A textarea takes Enter as a line; a form input with submits_to loads that page.
        self.lines = lines
        self.submits_to = submits_to
        self.enters = 0

    def span(self) -> tuple[int, int] | None:
        if self.anchor is None or self.anchor == self.caret:
            return None
        return min(self.anchor, self.caret), max(self.anchor, self.caret)

    def put(self, insert: str) -> None:
        self.history.append((self.text, self.caret))
        span = self.span()
        start, end = span if span else (self.caret, self.caret)
        self.text = self.text[:start] + insert + self.text[end:]
        self.caret = start + len(insert)
        self.anchor = None


class Desk:
    """Windows in a stacking order, a clipboard, and boxes that take keys."""

    def __init__(self) -> None:
        self.windows: dict[int, dict] = {}
        self.order: list[int] = []
        self.active: int | None = None
        self.clipboard = "user clipboard"
        self.keys: list[str] = []
        self.pastes: list[str] = []
        self._next = 100

    def add(self, cls: str, title: str, boxes=None, kind: str = "normal") -> int:
        self._next += 1
        self.windows[self._next] = {"cls": cls, "title": title, "boxes": list(boxes or []), "focus": 0, "kind": kind}
        self.order.append(self._next)
        return self._next

    def raise_(self, wid: int) -> None:
        self.order.remove(wid)
        self.order.append(wid)
        self.active = wid

    def box(self):
        if self.active is None:
            return None
        window = self.windows[self.active]
        if not window["boxes"]:
            return None
        return window["boxes"][window["focus"]]

    # Desktop interface used by the code under test.
    def stacking(self):
        return list(self.order)

    def title(self, wid):
        return self.windows[wid]["title"]

    def wm_class(self, wid):
        return self.windows[wid]["cls"]

    def window_kind(self, wid):
        return self.windows[wid]["kind"]

    def viewable(self, wid):
        return not self.windows[wid].get("hidden", False)

    def windows_by_class(self, cls):
        return [wid for wid, item in self.windows.items() if cls in item["cls"]]

    def geometry(self, wid):
        return 0, 0, 800, 600

    def area(self, wid):
        return 800 * 600

    def pid(self, wid):
        return 4242

    def activate(self, wid):
        self.raise_(wid)

    def active_window(self):
        if self.active is None:
            return None
        item = self.windows[self.active]
        return Window(self.active, item["title"], item["cls"])

    def clipboard_text(self):
        return self.clipboard

    def set_clipboard_text(self, text):
        self.clipboard = text

    def paste_text(self, text, guard=None):
        if guard is not None and not guard():
            return False
        self.pastes.append(text)
        box = self.box()
        if box is not None:
            box.put(text)
        return True

    def key_repeat(self, combo, count):
        for _ in range(count):
            self.key(combo)

    def key(self, combo):
        self.keys.append(combo)
        box = self.box()
        window = self.windows.get(self.active) if self.active is not None else None
        if combo in {"Tab", "shift+Tab"} and window is not None and window["boxes"]:
            step = 1 if combo == "Tab" else -1
            window["focus"] = (window["focus"] + step) % len(window["boxes"])
            # As in Firefox, Tab into a filled input selects its text.
            entered = window["boxes"][window["focus"]]
            entered.anchor, entered.caret = 0, len(entered.text)
            return
        if box is None:
            return
        span = box.span()
        if combo == "shift+Left":
            if box.anchor is None:
                box.anchor = box.caret
            box.caret = max(0, box.caret - 1)
        elif combo == "Right":
            box.caret = span[1] if span else min(len(box.text), box.caret + 1)
            box.anchor = None
        elif combo == "BackSpace":
            if span:
                box.put("")
            elif box.caret:
                box.anchor = box.caret - 1
                box.put("")
        elif combo == "ctrl+Insert":
            if span:
                self.clipboard = box.text[span[0]:span[1]]
        elif combo == "ctrl+a":
            box.anchor, box.caret = 0, len(box.text)
        elif combo == "ctrl+End":
            box.anchor, box.caret = None, len(box.text)
        elif combo == "ctrl+z" and box.history:
            box.text, box.caret = box.history.pop()
            box.anchor = None
        elif combo == "Return":
            box.enters += 1
            if box.chat:
                box.history.append((box.text, box.caret))
                box.text, box.caret = "", 0
            elif box.lines:
                box.put("\n")
            elif box.submits_to and window is not None:
                window["title"] = box.submits_to


def _actor(desk, **kwargs):
    from voice_os.forms import Snapshot

    folder = tempfile.mkdtemp()
    clock = kwargs.pop("clock", None)
    # A fake desktop must never inspect the host accessibility bus after dictation ends.
    kwargs.setdefault("inspect", lambda: Snapshot("No form", 999999))
    kwargs.setdefault("effects", memory_log())
    return Actor(
        desk,
        CancelToken(),
        audit=AuditLog(Path(folder) / "audit.jsonl"),
        clock=clock,
        command_line=lambda pid: "mousepad",
        **kwargs,
    )


def _firefox(title="Issue #4 — Mozilla Firefox", **box_kwargs):
    desk = Desk()
    page = Box(**box_kwargs)
    wid = desk.add("navigator firefox_firefox", title, [page])
    panel = desk.add("python3 python3", "Voice OS")
    desk.raise_(panel)
    return desk, wid, panel, page


class ClassifyTests(unittest.TestCase):
    def test_classes_seen_on_this_machine(self):
        self.assertEqual(classify("navigator firefox_firefox"), ("browser", "Firefox"))
        self.assertEqual(classify("com.microsoft.vscode com.microsoft.vscode"), ("code", "VS Code"))
        self.assertEqual(classify("code code"), ("code", "VS Code"))
        self.assertEqual(classify("xfce4-terminal xfce4-terminal"), ("terminal", "the terminal"))
        self.assertEqual(classify("gnome-terminal-server gnome-terminal-server"), ("terminal", "the terminal"))
        self.assertEqual(classify("mousepad mousepad"), ("editor", "Mousepad"))
        # The class Mousepad reported in the 2026-10-30 live check.
        self.assertEqual(classify("org.xfce.mousepad org.xfce.mousepad"), ("editor", "Mousepad"))
        self.assertEqual(classify("org.gnome.gedit org.gnome.gedit"), ("editor", "Gedit"))
        self.assertEqual(classify("gedit gedit"), ("editor", "Gedit"))
        self.assertEqual(classify("thunar thunar")[0], "other")

    def test_the_window_under_voice_os_is_the_target(self):
        desk = Desk()
        desk.add("xfdesktop xfdesktop", "Desktop", kind="desktop")
        editor = desk.add("gedit gedit", "notes.txt - gedit")
        desk.add("xfce4-panel xfce4-panel", "xfce4-panel", kind="dock")
        desk.raise_(desk.add("python3 python3", "Voice OS"))
        self.assertEqual(window_in_use(desk).wid, editor)

    def test_a_hidden_window_on_top_is_not_the_window_in_use(self):
        # Handy keeps an unmapped "Recording" window on top of the stacking order.
        desk = Desk()
        editor = desk.add("gedit gedit", "notes.txt - gedit")
        overlay = desk.add("handy handy", "Recording")
        desk.windows[overlay]["hidden"] = True
        self.assertEqual(window_in_use(desk).wid, editor)

    def test_helpers(self):
        self.assertEqual(plain_title("● test.txt - OS - Visual Studio Code"), "test.txt - OS - Visual Studio Code")
        self.assertEqual(plain_title("(3) Inbox — Mozilla Firefox"), "Inbox — Mozilla Firefox")
        self.assertEqual(last_sentence("Hello there. How are you?"), " How are you?")
        self.assertEqual(last_sentence("Only one"), "Only one")
        self.assertTrue(lands("xx Hello  world.", "Hello world."))
        self.assertTrue(lands("abc\n\n", "\n\n"))
        self.assertFalse(lands("Hello", "Hello world."))


class FirefoxFieldTests(unittest.TestCase):
    def test_full_session_in_a_page_field(self):
        desk, wid, _panel, page = _firefox()
        actor = _actor(desk)
        self.assertEqual(
            actor.accept("start dictation"), "Dictation on in Firefox. I check every phrase and never press Enter."
        )
        self.assertEqual(page.text, "")
        self.assertIn(MARKER, desk.pastes)
        self.assertEqual(actor.mode_line(), "Dictation mode in Firefox. Your words are typed.")
        self.assertEqual(actor.accept("hello world period"), "Wrote that.")
        self.assertEqual(actor.accept("how are you question mark"), "Wrote that.")
        self.assertEqual(page.text, "Hello world. How are you?")
        self.assertEqual(actor.accept("delete the last sentence"), "Deleted the last sentence.")
        self.assertEqual(page.text, "Hello world.")
        self.assertEqual(actor.accept("replace the last word with there"), "Replaced world with there.")
        self.assertEqual(page.text, "Hello there.")
        self.assertEqual(actor.accept("new paragraph"), "Wrote that.")
        self.assertEqual(page.text, "Hello there.\n\n")
        self.assertEqual(actor.accept("undo"), "Removed the last phrase.")
        self.assertEqual(page.text, "Hello there.")
        self.assertEqual(desk.clipboard, "user clipboard")
        self.assertNotIn("Return", desk.keys)
        self.assertEqual(actor.accept("stop dictation"), "Dictation stopped.")
        self.assertFalse(actor.field.drafting)
        entries = actor.runtime.audit.records
        self.assertTrue(all(entry["verified"] for entry in entries if entry["capability"] == "insert_text"))

    def test_select_everything_then_undo_restores_the_old_text(self):
        desk, wid, _panel, page = _firefox(text="Old words here")
        actor = _actor(desk)
        actor.accept("start dictation")
        self.assertIn("Selected everything", actor.accept("select everything"))
        self.assertEqual(actor.accept("brand new"), "Wrote that.")
        self.assertEqual(page.text, "Brand new")
        self.assertEqual(actor.accept("undo"), "Asked Firefox to undo. Check the field.")
        self.assertEqual(page.text, "Old words here")

    def test_spoken_commands_while_dictating_are_typed_not_run(self):
        desk, wid, _panel, page = _firefox()
        launched = []
        actor = _actor(desk, spawn=lambda argv: launched.append(argv))
        actor.accept("start dictation")
        self.assertEqual(actor.accept("open terminal"), "Wrote that.")
        self.assertEqual(actor.accept("a i o s delete the last sentence"), "Deleted the last sentence.")
        self.assertEqual(launched, [])
        self.assertEqual(page.text, "")

    def test_no_text_cursor_means_no_dictation_and_no_extra_keys(self):
        desk = Desk()
        desk.add("navigator firefox_firefox", "YouTube — Mozilla Firefox", [])
        desk.raise_(desk.add("python3 python3", "Voice OS"))
        actor = _actor(desk)
        said = actor.accept("start dictation")
        self.assertTrue(said.startswith("I could not find a text cursor in Firefox."), said)
        self.assertFalse(actor.field.drafting)
        self.assertNotIn("BackSpace", desk.keys)
        self.assertNotIn("Right", desk.keys)

    def test_edits_refuse_when_the_text_before_the_cursor_changed(self):
        desk, wid, _panel, page = _firefox()
        actor = _actor(desk)
        actor.accept("start dictation")
        actor.accept("first sentence period second one period")
        page.text += " typed by hand"
        page.caret = len(page.text)
        self.assertEqual(
            actor.accept("delete the last sentence"), "The text before the cursor changed, so I did not delete it."
        )
        self.assertEqual(page.text, "First sentence. Second one. typed by hand")
        self.assertEqual(
            actor.accept("replace the last word with done"), "The text before the cursor changed, so I did not replace it."
        )

    def test_moving_to_another_window_or_page_stops_dictation(self):
        desk, wid, panel, page = _firefox()
        actor = _actor(desk)
        actor.accept("start dictation")
        other = desk.add("mousepad mousepad", "notes - Mousepad", [Box()])
        desk.raise_(other)
        desk.raise_(panel)
        self.assertEqual(
            actor.accept("more words"), "Focus moved to Mousepad. Dictation stopped. Say start dictation to write there."
        )
        self.assertEqual(page.text, "")
        self.assertFalse(actor.field.drafting)
        desk, wid, panel, page = _firefox()
        actor = _actor(desk)
        actor.accept("start dictation")
        desk.windows[wid]["title"] = "Another page — Mozilla Firefox"
        self.assertIn("The page or file changed", actor.accept("more words"))
        self.assertEqual(page.text, "")

    def test_continue_writing_proves_the_field_again(self):
        desk, wid, panel, page = _firefox()
        actor = _actor(desk)
        actor.accept("start dictation")
        actor.accept("stop dictation")
        self.assertEqual(actor.accept("continue writing"), "Dictation on in Firefox. I check every phrase and never press Enter.")
        self.assertEqual(actor.accept("back again"), "Wrote that.")
        self.assertEqual(page.text, "Back again")

    def test_next_field_moves_with_tab_and_proves_the_next_box(self):
        desk = Desk()
        first, second = Box(), Box()
        desk.add("navigator firefox_firefox", "Sign up — Mozilla Firefox", [first, second])
        desk.raise_(desk.add("python3 python3", "Voice OS"))
        actor = _actor(desk)
        actor.accept("start dictation")
        actor.accept("ada")
        self.assertEqual(actor.accept("next field"), "Next field. Dictation is on.")
        actor.accept("lovelace")
        self.assertEqual((first.text, second.text), ("Ada", "Lovelace"))
        self.assertIn("Tab", desk.keys)

    def test_dictation_continues_existing_text_and_sentences(self):
        desk, wid, _panel, page = _firefox(text="Dear Ada")
        actor = _actor(desk)
        actor.accept("start dictation")
        self.assertEqual(actor.field.lead, "a")
        actor.accept("thank you")
        actor.accept("for the notes period")
        actor.accept("see you soon")
        self.assertEqual(page.text, "Dear Ada thank you for the notes. See you soon")
        desk, wid, _panel, page = _firefox()
        actor = _actor(desk)
        actor.accept("start dictation")
        actor.accept("i think so")
        actor.accept("i agree")
        self.assertEqual(page.text, "I think so I agree")

    def test_next_field_keeps_text_already_in_the_field(self):
        desk = Desk()
        first, second = Box(), Box("ahmad")
        desk.add("navigator firefox_firefox", "Sign up — Mozilla Firefox", [first, second])
        desk.raise_(desk.add("python3 python3", "Voice OS"))
        actor = _actor(desk)
        actor.accept("start dictation")
        self.assertEqual(actor.accept("next field"), "Next field. Dictation is on.")
        actor.accept("droobi")
        # Tab selected "ahmad"; Ctrl+End came before the marker, so nothing was replaced.
        self.assertEqual(second.text, "ahmad droobi")
        self.assertLess(desk.keys.index("Tab"), desk.keys.index("ctrl+End"))

    def test_sending_needs_a_chat_page_and_approve_submit(self):
        desk, wid, _panel, page = _firefox(title="ChatGPT — Mozilla Firefox", chat=True)
        actor = _actor(desk)
        # The browser add-on reports the page's address; the title alone never makes a page a chat box.
        actor.field.page_address = lambda _wid: "https://chatgpt.com/"
        actor.accept("start dictation")
        actor.accept("hello there")
        self.assertEqual(actor.accept("send it"), 'I will send "Hello there" to chatgpt.com in Firefox. Say approve '
                                                  "submit to send the message in Firefox.")
        self.assertEqual(page.enters, 0)
        self.assertEqual(actor.accept("approve"), "Say approve submit.")
        self.assertEqual(page.enters, 0)
        self.assertEqual(actor.accept("approve submit"), "Sent.")
        self.assertEqual(page.enters, 1)
        self.assertTrue(actor.runtime.audit.records[-1]["verified"])
        desk, wid, _panel, page = _firefox(title="Issue #4 · GitHub — Mozilla Firefox")
        actor = _actor(desk)
        actor.accept("start dictation")
        actor.accept("a comment")
        self.assertIn("I only send in ChatGPT, Claude or Grok", actor.accept("send it"))
        self.assertEqual(page.enters, 0)

    def test_dry_run_and_read_only_never_type(self):
        desk, wid, _panel, page = _firefox()
        self.assertEqual(_actor(desk, dry_run=True).accept("start dictation"), "I would write in Firefox.")
        self.assertEqual(_actor(desk, read_only=True).accept("start dictation"), "Read only mode will not type.")
        self.assertEqual(desk.pastes, [])


class FormTests(unittest.TestCase):
    def _form(self, **box_kwargs):
        desk = Desk()
        name, comment = Box(), Box(**box_kwargs)
        wid = desk.add("navigator firefox_firefox", "Contact us — Mozilla Firefox", [name, comment])
        desk.raise_(desk.add("python3 python3", "Voice OS"))
        actor = _actor(desk)
        # The wait for a new page title does not need real time here.
        actor.field.sleep = lambda _seconds: None
        return desk, wid, name, comment, actor

    def test_read_clear_and_change_one_field(self):
        desk, wid, name, _comment, actor = self._form()
        actor.accept("start dictation")
        actor.accept("ada lovelace")
        self.assertEqual(actor.accept("read this field"), "The field says: Ada lovelace")
        entry = actor.runtime.audit.records[-1]
        self.assertTrue(entry["verified"])
        self.assertEqual(entry["outcome"], "Read 12 characters from the field.")
        self.assertEqual(actor.accept("change this field to ada king"), "The field now says: Ada king")
        self.assertEqual(name.text, "Ada king")
        self.assertEqual(actor.accept("clear this field"), "Cleared the field. Say undo to bring it back.")
        self.assertEqual(name.text, "")
        self.assertEqual(actor.accept("read the field"), "The field is empty.")
        actor.accept("undo")
        self.assertEqual(name.text, "Ada king")
        self.assertEqual(desk.clipboard, "user clipboard")
        self.assertNotIn("Return", desk.keys)

    def test_submit_waits_for_approve_submit_and_checks_the_page(self):
        desk, wid, name, comment, actor = self._form(submits_to="Thanks for writing — Mozilla Firefox")
        actor.accept("start dictation")
        actor.accept("ada")
        actor.accept("next field")
        actor.accept("great talk period")
        self.assertEqual(actor.accept("submit the form"), 'The field in Firefox ends with "Great talk."; I will press '
                                                          "Enter there once. Say approve submit to submit the form in "
                                                          "Firefox.")
        self.assertEqual(comment.enters, 0)
        self.assertEqual(actor.accept("approve"), "Say approve submit.")
        self.assertEqual(comment.enters, 0)
        self.assertEqual(actor.accept("approve submit"), "Submitted. The page is now Thanks for writing.")
        self.assertEqual(comment.enters, 1)
        self.assertTrue(actor.runtime.audit.records[-1]["verified"])
        self.assertFalse(actor.field.drafting)

    def test_enter_in_a_box_of_lines_is_taken_back(self):
        desk, wid, name, comment, actor = self._form(lines=True)
        actor.accept("start dictation")
        actor.accept("next field")
        actor.accept("first line")
        actor.accept("submit it")
        said = actor.accept("approve submit")
        self.assertEqual(said, "This box takes several lines, so Enter added a line instead of submitting. I removed it. Use the page's own button.")
        self.assertEqual(comment.text, "First line")
        self.assertFalse(actor.runtime.audit.records[-1]["verified"])

    def test_a_page_that_does_not_change_is_not_called_submitted(self):
        desk, wid, name, comment, actor = self._form()
        actor.accept("start dictation")
        actor.accept("next field")
        actor.accept("hello")
        actor.accept("submit the form")
        self.assertEqual(
            actor.accept("approve submit"),
            "I pressed Enter once. The page did not change, so I cannot confirm the form was sent. Check the page.",
        )
        self.assertFalse(actor.runtime.audit.records[-1]["verified"])

    def test_a_repeated_approval_never_presses_enter_twice(self):
        desk, wid, name, comment, actor = self._form(submits_to="Thanks — Mozilla Firefox")
        actor.accept("start dictation")
        actor.accept("next field")
        actor.accept("hello")
        actor.accept("submit the form")
        self.assertTrue(actor.accept("approve submit").startswith("Submitted."))
        self.assertEqual(actor.accept("approve submit"), "There is nothing to approve.")
        self.assertEqual(actor.accept("submit the form"), "There is no form in focus.")
        self.assertEqual(comment.enters, 1)

    def test_unclear_speech_while_dictating_types_nothing(self):
        desk, wid, name, comment, actor = self._form()
        actor.accept("start dictation")
        pastes = list(desk.pastes)
        self.assertEqual(actor.accept("[unk]"), "I did not catch that.")
        self.assertEqual(actor.accept("hello [unk] there"), "I did not catch that.")
        self.assertEqual(desk.pastes, pastes)
        self.assertEqual(name.text, "")
        self.assertTrue(actor.field.drafting)

    def test_field_commands_stay_out_of_editors(self):
        desk = Desk()
        doc = Box("notes")
        desk.add("gedit gedit", "notes.txt - gedit", [doc])
        desk.raise_(desk.add("python3 python3", "Voice OS"))
        actor = _actor(desk)
        actor.accept("start dictation")
        self.assertEqual(actor.accept("clear this field"), "Field commands work in Firefox page fields.")
        self.assertEqual(actor.accept("submit the form"), "I only submit forms on Firefox pages.")
        self.assertEqual(doc.text, "notes")


class SafetyTests(unittest.TestCase):
    def test_terminals_and_unknown_apps_are_refused(self):
        desk = Desk()
        desk.add("xfce4-terminal xfce4-terminal", "Terminal - ahmad@acer", [Box()])
        desk.raise_(desk.add("python3 python3", "Voice OS"))
        actor = _actor(desk)
        # No coding agent runs in it (an empty /proc here), so the terminal is refused as always.
        actor.field.proc = Path(tempfile.mkdtemp())
        self.assertTrue(actor.accept("start dictation").startswith("I will not dictate into a terminal."))
        self.assertTrue(actor.accept("start dictation in the terminal").startswith("I will not dictate into a terminal."))
        self.assertEqual(desk.pastes, [])
        files = Desk()
        files.add("thunar thunar", "Home - Thunar")
        files.raise_(files.add("python3 python3", "Voice OS"))
        said = _actor(files).accept("start dictation")
        self.assertTrue(said.startswith("I can dictate into Firefox, text editors and VS Code"), said)
        self.assertEqual(files.pastes, [])
        # A program's list or button has the keyboard: refused too.
        said = _actor(files, code_focus=lambda pid: ("table cell", "notes.txt")).accept("start dictation")
        self.assertTrue(said.startswith("I can dictate into Firefox, text editors and VS Code"), said)
        self.assertEqual(files.pastes, [])

    def test_a_text_box_another_program_shows_with_the_keyboard_takes_dictation(self):
        desk = Desk()
        box = Box()
        desk.add("thunar thunar", "Home - Thunar", [box])
        desk.raise_(desk.add("python3 python3", "Voice OS"))
        focus = {"now": ("entry", "Search")}
        actor = _actor(desk, code_focus=lambda pid: focus["now"])
        self.assertEqual(actor.accept("start dictation"),
                         "Dictation on in thunar's search box. I check every phrase and never press Enter.")
        self.assertEqual(actor.accept("holiday photos"), "Wrote that.")
        self.assertEqual(box.text, "Holiday photos")
        focus["now"] = ("table cell", "notes.txt")
        self.assertIn("Dictation stopped", actor.accept("more words"))
        self.assertEqual(box.text, "Holiday photos")


class CodeTests(unittest.TestCase):
    def _code(self):
        desk = Desk()
        source = Box("print(1)\n")
        wid = desk.add("com.microsoft.vscode com.microsoft.vscode", "test.txt - OS - Visual Studio Code", [source])
        panel = desk.add("python3 python3", "Voice OS")
        desk.raise_(panel)
        return desk, wid, panel, source

    def test_a_spoken_yes_comes_before_any_key(self):
        desk, wid, _panel, source = self._code()
        actor = _actor(desk)
        self.assertEqual(
            actor.accept("start dictation in vs code"), "Is your cursor inside the file editor, or a coding agent's message box, in VS Code? Say yes or no."
        )
        self.assertEqual(desk.pastes, [])
        self.assertEqual(desk.keys, [])
        self.assertEqual(actor.mode_line(), "Waiting for yes or no about the VS Code editor.")
        self.assertEqual(actor.accept("yes"), "Dictation on in VS Code. I check every phrase and never press Enter.")
        desk.windows[wid]["title"] = "● test.txt - OS - Visual Studio Code"
        self.assertEqual(actor.accept("a comment line"), "Wrote that.")
        self.assertEqual(source.text, "print(1)\nA comment line")
        self.assertNotIn("Return", desk.keys)
        self.assertNotIn("ctrl+c", desk.keys)

    def test_accessibility_names_the_place_when_vs_code_shows_it(self):
        # Seen in an isolated VS Code with --force-renderer-accessibility on 2026-10-30.
        title = "● test.txt - OS - Visual Studio Code"
        self.assertEqual(code_place(("entry", "test.txt"), title), "editor")
        self.assertEqual(code_place(("entry", "Terminal 1, zsh Use Shift+Alt+F1 for terminal accessibility help"), title), "terminal")
        # Any other text box is a field (2026-11-03): dictation proves it with the marker, as it proves the editor.
        self.assertEqual(code_place(("entry", "Search: Type Search Term and press Enter to search"), title), "field")
        self.assertEqual(code_place(("entry", "Message input"), title), "field")
        self.assertEqual(code_place(("terminal", ""), title), "terminal")
        self.assertEqual(code_place(("list item", "Accounts: Manage Accounts"), title), "other")
        self.assertEqual(code_place(None, title), "")

    def test_with_accessibility_the_editor_needs_no_question_and_the_terminal_is_refused(self):
        desk, wid, _panel, source = self._code()
        focus = {"now": ("entry", "test.txt")}
        actor = _actor(desk, code_focus=lambda pid: focus["now"])
        self.assertEqual(actor.accept("start dictation"), "Dictation on in VS Code. I check every phrase and never press Enter.")
        self.assertEqual(actor.accept("a comment line"), "Wrote that.")
        focus["now"] = ("entry", "Terminal 1, zsh Use Shift+Alt+F1 for terminal accessibility help")
        said = actor.accept("rm -rf build")
        self.assertEqual(said, "The cursor moved to VS Code's terminal. Dictation stopped. Click in the file, then say start dictation.")
        self.assertEqual(source.text, "print(1)\nA comment line")
        self.assertFalse(actor.field.drafting)
        pastes = len(desk.pastes)
        self.assertEqual(actor.accept("start dictation"), "The cursor is in the VS Code terminal. I will not dictate into a terminal.")
        focus["now"] = ("list item", "Accounts: Manage Accounts")
        self.assertIn("not the file", actor.accept("start dictation"))
        self.assertEqual(len(desk.pastes), pastes)

    def test_any_other_text_box_in_vs_code_takes_dictation_after_the_marker_proves_it(self):
        desk, wid, _panel, source = self._code()
        focus = {"now": ("entry", "Search: Type Search Term and press Enter to search")}
        actor = _actor(desk, code_focus=lambda pid: focus["now"])
        self.assertEqual(actor.accept("start dictation"),
                         "Dictation on in VS Code's search box. I check every phrase and never press Enter.")
        self.assertEqual(desk.pastes[0], MARKER)
        self.assertEqual(actor.accept("kalman filter"), "Wrote that.")
        self.assertNotIn("Return", desk.keys)
        # The keyboard moving to the terminal still stops it before anything is typed there.
        focus["now"] = ("entry", "Terminal 1, zsh Use Shift+Alt+F1 for terminal accessibility help")
        self.assertIn("Dictation stopped", actor.accept("rm -rf build"))
        self.assertNotIn("rm -rf build", "".join(desk.pastes))

    def test_no_or_anything_else_types_nothing(self):
        desk, wid, _panel, source = self._code()
        actor = _actor(desk)
        actor.accept("start dictation")
        self.assertEqual(actor.accept("no"), "Click inside the file in VS Code, then say start dictation.")
        self.assertEqual(desk.pastes, [])
        actor.accept("start dictation")
        actor.accept("what mode are you in")
        self.assertFalse(actor.field.awaiting_confirmation)
        self.assertEqual(actor.accept("yes"), "I did not catch that.")
        self.assertEqual(desk.pastes, [])

    def test_the_question_expires(self):
        desk, wid, _panel, source = self._code()
        now = [0.0]
        actor = _actor(desk, clock=lambda: now[0])
        actor.accept("start dictation")
        now[0] = 31.0
        self.assertFalse(actor.field.awaiting_confirmation)
        self.assertEqual(actor.field.confirm(True).said, "That question expired. Say start dictation again.")
        self.assertEqual(desk.pastes, [])

    def test_a_terminal_that_got_the_marker_is_reported_and_nothing_else_is_pressed(self):
        desk, wid, _panel, source = self._code()
        # A terminal echoes a paste but has no text selection to copy.
        desk.windows[wid]["boxes"] = []
        actor = _actor(desk)
        actor.accept("start dictation")
        said = actor.accept("yes")
        self.assertTrue(said.startswith("I could not find a text cursor in VS Code."), said)
        self.assertEqual(desk.pastes, [MARKER])
        self.assertNotIn("BackSpace", desk.keys)
        self.assertNotIn("Return", desk.keys)


class EditorTests(unittest.TestCase):
    def test_mousepad_keeps_its_own_writer_and_other_editors_use_the_field_engine(self):
        desk = Desk()
        pad = desk.add("mousepad mousepad", "notes - Mousepad", [Box()])
        desk.raise_(desk.add("python3 python3", "Voice OS"))
        actor = _actor(desk)
        self.assertEqual(actor.accept("start dictation"), "Writing in Mousepad.")
        self.assertEqual(actor.writer.window_id, pad)
        self.assertFalse(actor.field.drafting)
        desk = Desk()
        note = Box()
        desk.add("gedit gedit", "notes.txt - gedit", [note])
        desk.raise_(desk.add("python3 python3", "Voice OS"))
        actor = _actor(desk)
        self.assertEqual(actor.accept("start dictation"), "Dictation on in Gedit. I check every phrase and never press Enter.")
        actor.accept("dear diary comma today period")
        self.assertEqual(note.text, "Dear diary, today.")


if __name__ == "__main__":
    unittest.main()


def _proc(tree: dict[int, tuple[str, int, int, int, tuple[str, ...]]]) -> Path:
    """A fake /proc: pid → (name, parent, process group, terminal's foreground group, argv)."""
    root = Path(tempfile.mkdtemp())
    for pid, (comm, ppid, pgrp, tpgid, argv) in tree.items():
        folder = root / str(pid)
        folder.mkdir()
        (folder / "stat").write_text(f"{pid} ({comm}) S {ppid} {pgrp} {pgrp} 34817 {tpgid} 4194304", encoding="utf-8")
        (folder / "cmdline").write_bytes(b"\0".join(part.encode() for part in argv) + b"\0")
    return root


# Claude Code 2.1.317 in Xfce Terminal, as accessibility read it on 2026-11-03 (paths and account lines shortened).
CLAUDE_PROMPT = """ ▐▛███▛█   Claude Code v2.1.317
▝▜██████▀  Opus 5.5 with xhigh effort
 ▝▝   ▝▝   ~/Desktop/OS
───────────────────────────────────────────
❯ {box}
───────────────────────────────────────────
  ⏵⏵ auto mode on (shift+tab to cycle)
"""


class AgentScreen:
    """Claude Code's screen in Xfce Terminal: its box takes a bracketed paste and BackSpace; Enter starts work."""

    def __init__(self, desk) -> None:
        self.desk = desk
        self.box = ""
        self.mode = "prompt"
        self.sent: list[str] = []

    def text(self, _wid):
        if self.mode == "asking":
            return "Do you want to proceed?\n❯ 1. Yes\n  2. No, and tell Claude what to do differently (esc)\n"
        if self.mode == "busy":
            return f"> {self.sent[-1] if self.sent else ''}\n✻ Thinking… (esc to interrupt)\n"
        return CLAUDE_PROMPT.format(box=self.box)

    def key(self, combo):
        if self.mode != "prompt":
            return
        if combo == "ctrl+shift+v":
            self.box += self.desk.clipboard
        elif combo == "BackSpace":
            self.box = self.box[:-1]
        elif combo == "Return":
            self.sent.append(self.box)
            self.box = ""
            self.mode = "busy"


class TerminalDesk(Desk):
    def __init__(self) -> None:
        super().__init__()
        self.screen: AgentScreen | None = None

    def key(self, combo):
        super().key(combo)
        if self.screen is not None and self.active is not None and "xfce4-terminal" in self.windows[self.active]["cls"]:
            self.screen.key(combo)


class TerminalAgentTests(unittest.TestCase):
    def _setup(self, agent=("claude", ("claude",))):
        desk = TerminalDesk()
        wid = desk.add("xfce4-terminal xfce4-terminal", "Terminal - ahmad@acer")
        desk.raise_(desk.add("python3 python3", "Voice OS"))
        desk.screen = AgentScreen(desk)
        actor = _actor(desk)
        actor.field.terminal_text = desk.screen.text
        # The terminal (pid 4242, as Desk.pid says) runs zsh, whose foreground group is the agent.
        name, argv = agent
        actor.field.proc = _proc({5000: ("zsh", 4242, 5000, 5100, ("zsh",)), 5100: (name, 5000, 5100, 5100, argv)})
        return desk, wid, actor

    def test_claude_codes_box_takes_dictation_after_the_marker_shows_and_goes(self):
        desk, wid, actor = self._setup()
        self.assertEqual(actor.accept("start dictation"),
                         "Dictating to Claude Code in the terminal. Say your request. I will not press Enter; say send "
                         "it when it is ready.")
        self.assertEqual(desk.screen.box, "")
        self.assertEqual(actor.accept("fix the failing test in the parser"), "Wrote that.")
        self.assertEqual(desk.screen.box, "Fix the failing test in the parser")
        self.assertNotIn("Return", desk.keys)
        self.assertEqual(desk.clipboard, "user clipboard")

    def test_send_it_waits_for_approve_submit_then_presses_enter_once(self):
        desk, wid, actor = self._setup()
        actor.accept("start dictation")
        actor.accept("run the tests")
        self.assertIn("approve submit", actor.accept("send it"))
        self.assertNotIn("Return", desk.keys)
        self.assertEqual(actor.accept("approve submit"), "Sent.")
        self.assertEqual(desk.keys.count("Return"), 1)
        self.assertEqual(desk.screen.sent, ["Run the tests"])

    def test_nothing_is_typed_while_the_agent_asks_or_works(self):
        desk, wid, actor = self._setup()
        desk.screen.mode = "asking"
        said = actor.accept("start dictation")
        self.assertTrue(said.startswith("Claude Code is asking you something on the screen."), said)
        desk.screen.mode = "busy"
        self.assertTrue(actor.accept("start dictation").startswith("Claude Code is working."))
        self.assertNotIn("ctrl+shift+v", desk.keys)
        # A question that comes up during dictation stops it before the next words.
        desk.screen.mode = "prompt"
        actor.accept("start dictation")
        desk.screen.mode = "asking"
        said = actor.accept("yes")
        self.assertIn("Dictation stopped", said)
        self.assertEqual(desk.keys.count("ctrl+shift+v"), 1)

    def test_back_at_the_shell_nothing_is_typed(self):
        desk, wid, actor = self._setup()
        actor.field.proc = _proc({5000: ("zsh", 4242, 5000, 5000, ("zsh",))})
        self.assertTrue(actor.accept("start dictation").startswith("I will not dictate into a terminal."))
        actor.field.proc = _proc({5000: ("zsh", 4242, 5000, 5100, ("zsh",)), 5100: ("claude", 5000, 5100, 5100, ("claude",))})
        actor.accept("start dictation")
        # The agent quits: the next words would be a shell command line.
        actor.field.proc = _proc({5000: ("zsh", 4242, 5000, 5000, ("zsh",))})
        self.assertIn("Dictation stopped", actor.accept("rm -rf build"))
        self.assertNotIn("rm -rf build", desk.screen.box.casefold())

    def test_words_that_would_be_an_agent_command_are_not_typed_first(self):
        desk, wid, actor = self._setup()
        actor.accept("start dictation")
        said = actor.accept("exclamation mark rm -rf build")
        self.assertTrue(said.startswith("I do not type words that start with"), said)
        self.assertEqual(desk.screen.box, "")

    def test_an_agent_the_terminal_runs_itself_counts_and_an_older_claude_box_too(self):
        desk, wid, actor = self._setup()
        # "xfce4-terminal -x claude": no shell between them (seen 2026-11-03).
        actor.field.proc = _proc({5100: ("claude", 4242, 5100, 5100, ("claude",))})
        older = desk.screen.text
        desk.screen.text = lambda wid: older(wid).replace("❯ ", "> ")
        self.assertTrue(actor.accept("start dictation").startswith("Dictating to Claude Code in the terminal."))

    def test_codex_by_its_node_script_counts_and_edits_are_refused(self):
        desk, wid, actor = self._setup(("node", ("node", "/usr/lib/node_modules/@openai/codex/bin/codex.js")))
        desk.screen.text = lambda _wid: f"› {desk.screen.box}\n\n  ⏎ send   ⌃C quit\n"
        self.assertTrue(actor.accept("start dictation").startswith("Dictating to Codex in the terminal."))
        actor.accept("explain the parser")
        self.assertIn("I only add words and send them", actor.accept("delete the last sentence"))
        self.assertEqual(desk.screen.box, "Explain the parser")


class WriteIntoTests(unittest.TestCase):
    """A model writes code or a few sentences into the box with the keyboard (Phase 6, Workstream B)."""

    def _code(self, answer):
        from tests.test_autonomy import Scripted

        desk = Desk()
        source = Box("import numpy\n")
        desk.add("com.microsoft.vscode com.microsoft.vscode", "det.py - OS - Visual Studio Code", [source])
        desk.raise_(desk.add("python3 python3", "Voice OS"))
        model = Scripted(answer)
        actor = _actor(desk, code_focus=lambda pid: ("entry", "det.py"), agent_model=model)
        return desk, source, actor, model

    def test_code_is_written_at_the_cursor_without_fences_read_back_and_never_run(self):
        desk, source, actor, model = self._code("Here it is:\n```python\ndef det(m):\n    return m[0][0]\n```\nEnjoy.")
        said = actor.accept("write a python function that calculates the determinant of a matrix")
        self.assertEqual(said, "Wrote 2 lines into VS Code, and read it back. I did not run or save it.")
        self.assertEqual(source.text, "import numpy\ndef det(m):\n    return m[0][0]")
        self.assertNotIn("Return", desk.keys)
        self.assertNotIn("ctrl+s", desk.keys)
        self.assertFalse(actor.field.drafting)
        from voice_os.ptt import CODE_WRITE_SYSTEM

        self.assertEqual(model.systems, [CODE_WRITE_SYSTEM])

    def test_an_explanation_goes_into_the_focused_editor_named_in_the_words(self):
        desk, source, actor, model = self._code("Sensor fusion combines readings from several sensors.")
        said = actor.accept("write a short explanation of sensor fusion into the currently focused editor")
        self.assertTrue(said.startswith("Wrote 7 words into VS Code"), said)
        self.assertTrue(source.text.endswith("Sensor fusion combines readings from several sensors."), source.text)
        self.assertIn("sensor fusion", model.prompts[0])
        self.assertNotIn("editor", model.prompts[0])

    def test_without_a_model_or_a_box_nothing_is_typed(self):
        from tests.test_autonomy import Scripted

        desk = Desk()
        desk.add("com.microsoft.vscode com.microsoft.vscode", "det.py - OS - Visual Studio Code", [Box()])
        desk.raise_(desk.add("python3 python3", "Voice OS"))
        actor = _actor(desk, code_focus=lambda pid: ("entry", "det.py"),
                       agent_model=Scripted(problem="GROQ_API_KEY is not set."))
        self.assertTrue(actor.accept("write a python function that adds two numbers").startswith(
            "Writing that needs a language model"))
        self.assertEqual(desk.pastes, [])
        actor = _actor(desk, code_focus=lambda pid: ("list item", "Accounts"), agent_model=Scripted("def f(): pass"))
        self.assertIn("not the file", actor.accept("write a python function that adds two numbers"))
        self.assertEqual(desk.pastes, [])


CLAUDE_ANSWER = """> Inspect the current project
⏺ I'll look at the project structure first.
⏺ Bash(ls)
  ⎿  src tests docs
⏺ The project is a voice assistant. Tests live in tests/ and pass.
───────────────────────────────────────────
❯ {box}
───────────────────────────────────────────
  ⏵⏵ auto mode on (shift+tab to cycle)
"""


class AskAgentTests(unittest.TestCase):
    def _setup(self):
        from types import SimpleNamespace

        desk = TerminalDesk()
        desk.add("xfce4-terminal xfce4-terminal", "Terminal - ahmad@acer")
        desk.raise_(desk.add("python3 python3", "Voice OS"))
        desk.screen = AgentScreen(desk)
        actor = _actor(desk)
        actor.field.terminal_text = desk.screen.text
        actor.runtime.screen = SimpleNamespace(terminal_text=desk.screen.text)
        actor.field.proc = _proc({5000: ("zsh", 4242, 5000, 5100, ("zsh",)), 5100: ("claude", 5000, 5100, 5100,
                                                                                    ("claude",))})
        return desk, actor

    def test_ask_claude_code_types_the_request_and_waits_for_approve_submit_to_send(self):
        desk, actor = self._setup()
        said = actor.accept("ask claude code to inspect the current project")
        self.assertEqual(said, "Wrote it in Claude Code's box: Inspect the current project. Say send it to send it; "
                               "I ask for approve submit first.")
        self.assertEqual(desk.screen.box, "Inspect the current project")
        self.assertNotIn("Return", desk.keys)
        self.assertIn("approve submit", actor.accept("send it"))
        self.assertEqual(actor.accept("approve submit"), "Sent.")
        self.assertEqual(desk.screen.sent, ["Inspect the current project"])

    def test_the_file_in_use_is_named_when_the_request_says_it(self):
        desk, actor = self._setup()
        target = Path(tempfile.mkdtemp()) / "main.py"
        target.write_text("print(1)\n", encoding="utf-8")
        from voice_os.options import remember_place

        remember_place(actor.runtime.notes, file=target)
        actor.accept("ask claude code to improve it")
        self.assertEqual(desk.screen.box, f"Improve it (the file: {target})")

    def test_a_busy_or_absent_agent_types_nothing(self):
        desk, actor = self._setup()
        desk.screen.mode = "busy"
        self.assertTrue(actor.accept("ask claude code to run the tests").startswith("Claude Code is working."))
        actor.field.proc = _proc({5000: ("zsh", 4242, 5000, 5000, ("zsh",))})
        # With no Codex in a terminal the request becomes a read-only Codex job after approve submit (Phase 7,
        # voice_os.agentjobs; tests/test_agentjobs.py); with no codex program on the PATH, nothing at all. Before
        # Phase 7 this said "Codex is not running in a terminal."
        from voice_os.agentjobs import Board

        actor.runtime.agent_jobs = Board(Path(tempfile.mkdtemp()) / "jobs")
        with mock.patch.dict(os.environ, {"PATH": tempfile.mkdtemp()}):
            said = actor.accept("ask codex to run the tests")
        self.assertEqual(said, "Codex is not installed: there is no codex program on your PATH, so I started nothing.")
        self.assertIsNone(actor.runtime.pending)
        self.assertNotIn("ctrl+shift+v", desk.keys)

    def test_what_did_claude_say_reads_its_last_answer_from_the_screen(self):
        desk, actor = self._setup()
        desk.screen.text = lambda _wid: CLAUDE_ANSWER.format(box="")
        actor.runtime.screen.terminal_text = desk.screen.text
        actor.runtime.proc = actor.field.proc
        said = actor.accept("what did claude say")
        self.assertEqual(said, "Claude Code says: I'll look at the project structure first. Bash(ls) The project is a "
                               "voice assistant. Tests live in tests/ and pass.")
        record = list(actor.runtime.audit.records)[-1]
        self.assertEqual(record["capability"], "agent_answer")
        self.assertNotIn("voice assistant", json.dumps(record))
