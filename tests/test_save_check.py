"""'save the file' is a save only when the file is seen written on disk (REQ-P7-004).

Ctrl+S reaching the editor is not a save: a Save As window may open instead, the person may cancel it, the editor
may ask whether to overwrite, or nothing may change. Each test says "save the file" and "approve" on a fake
desktop, with the document's file in a temporary folder, and looks at what is observable: the audit record and the
outcome it gives an orchestrated plan (voice_os.contracts), the keys pressed, the file on disk and what is said.
"""

from __future__ import annotations

import os
import shutil
import tempfile
from pathlib import Path

from tests import test_keyactions
from tests.test_keyactions import KeyDesk, _actor, _last
from voice_os.contracts import Outcome, classify
from voice_os.files import ApprovedRoot, FileLibrary

CODE, MOUSEPAD = test_keyactions.CODE, test_keyactions.MOUSEPAD
DIALOG = "gtk-dialog gtk-dialog"


class SaveTests(test_keyactions.Shortcuts):
    def setUp(self):
        super().setUp()
        self.folder = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.folder, True)
        # An approved project named as VS Code titles it, with the file in a folder of its own.
        self.project = self.folder / "OS"
        (self.project / "src").mkdir(parents=True)
        self.file = self.project / "src" / "parse.py"
        self.file.write_text("old\n")
        os.utime(self.file, ns=(1_000_000_000, 1_000_000_000))
        self.library = FileLibrary((ApprovedRoot("voice os", self.project),))

    def _editor(self, cls: str, title: str) -> tuple[KeyDesk, int]:
        desk = KeyDesk()
        wid = desk.add(cls, title)
        desk.active = desk.panel
        return desk, wid

    def _save(self, desk: KeyDesk) -> tuple[str, dict]:
        """'save the file', then 'approve' whatever was asked: what was said after approve, and its audit record."""
        actor = _actor(desk, files=self.library)
        self.assertTrue(actor.accept("save the file").startswith("Say approve to press the keys for save"))
        said = actor.accept("approve")
        return said, _last(actor)

    def _written(self, desk: KeyDesk, wid: int, title: str) -> None:
        """On Ctrl+S the editor writes the file and its title drops the unsaved mark."""

        def save(combo):
            if combo == "ctrl+s":
                self.file.write_text("new\n")
                os.utime(self.file, ns=(2_000_000_000, 2_000_000_000))
                desk.set_title(wid, title)

        desk.on_key = save

    def _opens(self, desk: KeyDesk, title: str, cancelled: bool = False) -> None:
        """On Ctrl+S a window opens in front of the editor (and with ``cancelled`` is closed again at once)."""
        editor = desk.active

        def opened(combo):
            if combo != "ctrl+s":
                return
            dialog = desk.add(DIALOG, title)
            desk.active = dialog
            if cancelled:
                desk.order.remove(dialog)
                del desk.windows[dialog]
                desk.active = editor

        desk.on_key = opened

    def test_a_save_whose_file_is_written_on_disk_is_confirmed(self):
        desk, wid = self._editor(CODE, "● parse.py - OS - Visual Studio Code")
        self._written(desk, wid, "parse.py - OS - Visual Studio Code")
        said, entry = self._save(desk)
        self.assertEqual((entry["verified"], entry["evidence"]), (True, "parse.py written on disk"))
        self.assertEqual(said, "Pressed Ctrl+S in VS Code: parse.py is saved.")
        self.assertEqual(self.file.read_text(), "new\n")

    def test_save_as_opening_instead_is_not_a_save_and_nothing_is_typed_or_pressed_in_it(self):
        desk, wid = self._editor(MOUSEPAD, "Untitled 1 - Mousepad")
        desk.active = wid
        self._opens(desk, "Save As")
        said, entry = self._save(desk)
        self.assertFalse(entry["verified"])
        self.assertIsNot(classify(entry), Outcome.SUCCEEDED)
        self.assertEqual(desk.keys, [(wid, "ctrl+s")])
        self.assertEqual(said, "Pressed Ctrl+S in Mousepad, but it did not save: a window opened instead, Save As. "
                               "The file is not saved until you finish or cancel that window yourself; I do not type "
                               "a name or press Enter in it.")

    def test_a_save_as_window_cancelled_at_once_is_not_a_save(self):
        desk, wid = self._editor(MOUSEPAD, "*Untitled 1 - Mousepad")
        desk.active = wid
        self._opens(desk, "Save As", cancelled=True)
        said, entry = self._save(desk)
        self.assertEqual((entry["verified"], classify(entry)), (False, Outcome.FAILED))
        self.assertEqual(said, "Pressed Ctrl+S in Mousepad, but its title still shows unsaved changes, so it is not "
                               "saved.")

    def test_a_title_that_still_shows_unsaved_changes_is_not_a_save(self):
        desk, _wid = self._editor(CODE, "● parse.py - OS - Visual Studio Code")
        said, entry = self._save(desk)
        self.assertEqual((entry["verified"], classify(entry)), (False, Outcome.FAILED))
        self.assertEqual(self.file.read_text(), "old\n")
        self.assertEqual(said, "Pressed Ctrl+S in VS Code, but its title still shows unsaved changes, so it is not "
                               "saved.")

    def test_an_overwrite_question_is_left_to_the_person(self):
        desk, wid = self._editor(MOUSEPAD, f"*{self.file} - Mousepad")
        self._opens(desk, "Replace file?")
        said, entry = self._save(desk)
        self.assertFalse(entry["verified"])
        self.assertIsNot(classify(entry), Outcome.SUCCEEDED)
        # Nothing answers the question: no Enter, no typing, only the one Ctrl+S.
        self.assertEqual(desk.keys, [(wid, "ctrl+s")])
        self.assertEqual(self.file.read_text(), "old\n")
        self.assertTrue(said.startswith("Pressed Ctrl+S in Mousepad, but it did not save: a window opened instead, "
                                        "Replace file?"), said)

    def test_a_save_whose_file_cannot_be_found_is_said_unconfirmed(self):
        # The title names a file but not where it is: the mark leaving the title is the editor's word, not the file.
        desk, wid = self._editor(MOUSEPAD, "*notes.txt - Mousepad")
        self._written(desk, wid, "notes.txt - Mousepad")
        said, entry = self._save(desk)
        self.assertEqual((entry["verified"], classify(entry)), (False, Outcome.UNKNOWN))
        self.assertEqual(said, "Pressed Ctrl+S in Mousepad. Its title no longer shows unsaved changes, but I cannot "
                               "see the file on disk, so the save is not confirmed.")

    def test_a_path_in_the_title_is_checked_on_disk(self):
        # Mousepad showing the whole path: the file there must change, whatever the title says.
        desk, wid = self._editor(MOUSEPAD, f"*{self.file} - Mousepad")
        desk.on_key = lambda combo: desk.set_title(wid, f"{self.file} - Mousepad")
        said, entry = self._save(desk)
        self.assertEqual((entry["verified"], classify(entry)), (False, Outcome.UNKNOWN))
        self.assertEqual(said, "Pressed Ctrl+S in Mousepad. Its title no longer shows unsaved changes, but parse.py "
                               "on disk did not change, so the save is not confirmed.")
        desk, wid = self._editor(MOUSEPAD, f"*{self.file} - Mousepad")
        self._written(desk, wid, f"{self.file} - Mousepad")
        said, entry = self._save(desk)
        self.assertEqual((entry["verified"], said), (True, "Pressed Ctrl+S in Mousepad: parse.py is saved."))

    def test_no_sign_of_a_save_is_not_a_save(self):
        desk, _wid = self._editor(CODE, "parse.py - OS - Visual Studio Code")
        said, entry = self._save(desk)
        self.assertEqual((entry["verified"], classify(entry)), (False, Outcome.UNKNOWN))
        self.assertEqual(said, "Pressed Ctrl+S in VS Code, but I saw no sign that it saved, so the save is not "
                               "confirmed.")


if __name__ == "__main__":
    import unittest

    unittest.main()
