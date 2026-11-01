"""Moving a download into a home folder after approve, never over a file, and moving it back. Scratch home folders only."""

from __future__ import annotations

import os
import tempfile
import time
import unittest
from pathlib import Path

from tests.test_controls import _actor
from tests.test_dictation import Desk
from voice_os.controls import control_command


def _touch(path: Path, age: float = 0.0, text: str = "x") -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    moment = time.time() - age
    os.utime(path, (moment, moment))
    return path


class MoveTests(unittest.TestCase):
    def setUp(self):
        self.home = Path(tempfile.mkdtemp())
        (self.home / "Documents").mkdir()
        _touch(self.home / "Downloads" / "old.zip", 3600)
        self.report = _touch(self.home / "Downloads" / "report.pdf", 60, "the report")
        _touch(self.home / "Downloads" / "movie.mkv.part")
        desk = Desk()
        desk.add("voice-os voice-os", "Voice OS")
        self.actor = _actor(desk)
        self.actor.runtime.home = self.home

    def test_parse(self):
        control = control_command("move my newest download to my documents folder")
        assert control is not None
        self.assertEqual((control.capability, control.arguments), ("move_download", {"file": "newest", "to": "documents"}))
        self.assertIsNone(control_command("move my newest download to my secrets folder"))
        self.assertEqual(control_command("move it back").capability, "move_back")  # type: ignore[union-attr]

    def test_the_approval_names_the_file_and_the_move_keeps_the_same_file(self):
        said = self.actor.accept("move my newest download to my documents folder")
        self.assertEqual(said, "Say approve to move report.pdf from Downloads to your documents folder.")
        self.assertTrue(self.report.exists())
        inode = self.report.stat().st_ino
        self.assertEqual(self.actor.accept("approve"), "Moved report.pdf to your documents folder.")
        moved = self.home / "Documents" / "report.pdf"
        self.assertEqual((moved.read_text(encoding="utf-8"), moved.stat().st_ino), ("the report", inode))
        self.assertFalse(self.report.exists())
        record = self.actor.runtime.audit.records[-1]
        self.assertEqual((record["capability"], record["tier"], record["verified"]), ("move_download", 2, True))

    def test_a_download_arriving_before_approve_is_not_the_one_moved(self):
        self.actor.accept("move my newest download to my documents folder")
        _touch(self.home / "Downloads" / "newer.iso")
        self.actor.accept("approve")
        self.assertTrue((self.home / "Documents" / "report.pdf").exists())
        self.assertTrue((self.home / "Downloads" / "newer.iso").exists())

    def test_never_over_an_existing_file_and_reject_moves_nothing(self):
        _touch(self.home / "Documents" / "report.pdf", text="mine")
        self.actor.accept("move my newest download to my documents folder")
        said = self.actor.accept("approve")
        self.assertEqual(said, "There is already a file called report.pdf in your documents folder, so I moved nothing.")
        self.assertEqual((self.home / "Documents" / "report.pdf").read_text(encoding="utf-8"), "mine")
        self.assertTrue(self.report.exists())
        self.assertFalse(self.actor.runtime.audit.records[-1]["verified"])
        self.actor.accept("move my newest download to my documents folder")
        self.assertEqual(self.actor.accept("reject"), "Rejected.")
        self.assertTrue(self.report.exists())

    def test_move_it_back_undoes_only_the_same_file(self):
        self.actor.accept("move my newest download to my documents folder")
        self.actor.accept("approve")
        self.assertEqual(self.actor.accept("move it back"), "Say approve to move the file just moved back to your downloads folder.")
        self.assertEqual(self.actor.accept("approve"), "Moved report.pdf back to your downloads folder.")
        self.assertTrue(self.report.exists())
        self.assertFalse((self.home / "Documents" / "report.pdf").exists())
        self.assertTrue(self.actor.runtime.audit.records[-1]["verified"])
        self.actor.accept("move it back")
        self.assertEqual(self.actor.accept("approve"), "There is no move to undo.")

    def test_a_replaced_file_is_not_moved_back(self):
        self.actor.accept("move my newest download to my documents folder")
        self.actor.accept("approve")
        moved = self.home / "Documents" / "report.pdf"
        moved.unlink()
        _touch(moved, text="someone else's")
        self.actor.accept("move it back")
        self.assertEqual(self.actor.accept("approve"), "The report.pdf there is not the file I moved, so I moved nothing.")
        self.assertEqual(moved.read_text(encoding="utf-8"), "someone else's")

    def test_nothing_to_move(self):
        for path in (self.home / "Downloads").iterdir():
            path.unlink()
        self.assertEqual(self.actor.accept("move my newest download to my documents folder"),
                         "There is no finished download to move.")


if __name__ == "__main__":
    unittest.main()
