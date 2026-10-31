"""Copy the selection in the window in use; paste only into a field dictation has proved.

The fake text box from the dictation tests models selection and Ctrl+Insert.
"""

from __future__ import annotations

import unittest

from tests.test_dictation import Box, Desk, _actor, _firefox
from voice_os.copying import PASTE_LIMIT, PLACEHOLDER


class ClipDesk(Desk):
    """The dictation test desktop plus the clipboard save and restore the real one has."""

    def save_clipboard(self):
        return ("text", self.clipboard.encode())

    def restore_clipboard(self, saved):
        self.clipboard = saved[1].decode()


def _page(text: str = "", selected: tuple[int, int] | None = None):
    desk = ClipDesk()
    page = Box(text)
    if selected is not None:
        page.anchor, page.caret = selected
    wid = desk.add("navigator firefox_firefox", "Notes — Mozilla Firefox", [page])
    panel = desk.add("python3 python3", "Voice OS")
    desk.raise_(panel)
    return desk, wid, page


class CopyTests(unittest.TestCase):
    def test_copy_that_keeps_the_selection_on_the_clipboard_and_logs_only_its_length(self):
        desk, wid, page = _page("Meeting at noon on Friday", selected=(11, 15))
        actor = _actor(desk)
        self.assertEqual(actor.accept("copy that"), "Copied 4 characters from Firefox.")
        self.assertEqual(desk.clipboard, "noon")
        record = actor.runtime.audit.records[-1]
        self.assertEqual((record["capability"], record["verified"], record["evidence"]), ("copy_selection", True, "clipboard holds 4 characters"))
        self.assertNotIn("noon", str(record))
        self.assertIn("ctrl+Insert", desk.keys)
        self.assertNotIn("ctrl+c", desk.keys)

    def test_with_nothing_selected_the_old_clipboard_comes_back(self):
        desk, wid, page = _page("Meeting at noon")
        actor = _actor(desk)
        self.assertEqual(actor.accept("copy that"), "Nothing is selected in Firefox, so nothing was copied.")
        self.assertEqual(desk.clipboard, "user clipboard")
        self.assertFalse(actor.runtime.audit.records[-1]["verified"])

    def test_the_terminal_gets_no_keys(self):
        desk = ClipDesk()
        desk.add("xfce4-terminal xfce4-terminal", "Terminal", [Box("ls")])
        desk.raise_(desk.add("python3 python3", "Voice OS"))
        actor = _actor(desk)
        self.assertIn("I will not press keys in the terminal", actor.accept("copy that"))
        self.assertEqual(desk.keys, [])


class PasteTests(unittest.TestCase):
    def test_paste_it_goes_into_the_proven_field_and_is_read_back(self):
        desk, wid, panel, page = _firefox()
        actor = _actor(desk)
        actor.accept("start dictation")
        desk.clipboard = "https://example.org/report"
        self.assertEqual(actor.accept("paste it"), "Wrote that.")
        self.assertEqual(page.text, "https://example.org/report")
        self.assertEqual(desk.clipboard, "https://example.org/report")

    def test_paste_without_dictation_presses_nothing(self):
        desk, wid, panel, page = _firefox()
        actor = _actor(desk)
        said = actor.accept("paste it")
        self.assertIn("I paste only while dictation is on", said)
        self.assertEqual(desk.pastes, [])
        self.assertEqual(page.text, "")

    def test_an_empty_or_huge_clipboard_is_not_pasted(self):
        desk, wid, panel, page = _firefox()
        actor = _actor(desk)
        actor.accept("start dictation")
        desk.clipboard = PLACEHOLDER
        self.assertEqual(actor.accept("paste it"), "The clipboard has no text to paste.")
        desk.clipboard = "x" * (PASTE_LIMIT + 1)
        self.assertIn(f"I paste up to {PASTE_LIMIT}", actor.accept("paste it"))
        self.assertEqual(page.text, "")

    def test_aios_paste_it_while_dictating_pastes_rather_than_types_the_words(self):
        desk, wid, panel, page = _firefox()
        actor = _actor(desk)
        actor.accept("start dictation")
        desk.clipboard = "copied words"
        actor.accept("a i o s paste it")
        self.assertEqual(page.text, "copied words")


if __name__ == "__main__":
    unittest.main()
