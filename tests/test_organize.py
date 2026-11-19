"""Moving a download into a home folder after approve, never over a file, and moving it back. Scratch home folders only."""

from __future__ import annotations

import os
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

from tests.test_controls import _actor
from tests.test_dictation import Desk
from voice_os import filejournal, organize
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


class ArrivingAndRaceTests(MoveTests):
    """A download still arriving is never "the newest", and a file saved over the approved name while it moves keeps a
    name (sec-s2-file-effects)."""

    def _files(self) -> dict[str, bytes]:
        return {str(path.relative_to(self.home)): path.read_bytes()
                for path in self.home.rglob("*") if path.is_file() and not path.is_symlink()}

    def test_firefox_placeholder_beside_its_part_file_is_still_downloading(self):
        # Firefox keeps an empty file at the final name beside name.part until the download ends.
        _touch(self.home / "Downloads" / "big.zip", 0, "")
        _touch(self.home / "Downloads" / "big.zip.part", 0, "half")
        self.assertEqual(organize.newest_download(self.home), "report.pdf")
        said = self.actor.accept("move my newest download to my documents folder")
        self.assertEqual(said, "Say approve to move report.pdf from Downloads to your documents folder.")
        self.actor.accept("reject")
        ctx = self.actor.runtime
        said = organize.run_move_download({"file": "big.zip", "to": "documents"}, ctx)
        self.assertEqual(said, "big.zip is still downloading, so I moved nothing.")
        self.assertFalse(organize.verify_move({}, ctx, said)[0])
        self.assertTrue((self.home / "Downloads" / "big.zip").exists())
        self.assertFalse((self.home / "Documents" / "big.zip").exists())

    def _swap(self, path: Path, text: str):
        """Patches that put a different file at ``path`` the instant before the move (either way of moving)."""
        real_link, real_move = os.link, filejournal.move_noreplace
        swapped: list[bool] = []

        def put_new() -> None:
            if swapped:
                return
            swapped.append(True)
            fresh = path.with_name(path.name + ".fresh")
            fresh.write_text(text, encoding="utf-8")
            os.replace(fresh, path)

        def link(*arguments, **keywords):
            real_link(*arguments, **keywords)
            put_new()

        def move(*arguments):
            put_new()
            real_move(*arguments)

        return mock.patch.object(organize.os, "link", link), mock.patch.object(filejournal, "move_noreplace", move)

    def test_a_file_saved_over_the_approved_name_while_it_moves_keeps_its_name(self):
        self.actor.accept("move my newest download to my documents folder")
        first, second = self._swap(self.report, "a newer report")
        with first, second:
            said = self.actor.accept("approve")
        self.assertEqual(said, "report.pdf changed just before the move, so I moved nothing.")
        self.assertEqual((self.home / "Downloads" / "report.pdf").read_bytes(), b"a newer report")
        self.assertIn(b"a newer report", self._files().values(), "the file saved over the name lost its only name")
        self.assertFalse(self.actor.runtime.audit.records[-1]["verified"])

    def test_a_put_back_that_cannot_be_done_says_where_each_file_is(self):
        real = filejournal.move_noreplace
        calls: list[int] = []

        def move(from_dir, old, to_dir, new):
            calls.append(1)
            if len(calls) == 1:
                # Another program saves over the approved name just before the move, then saves a third file there.
                fresh = self.report.with_name("fresh")
                fresh.write_text("other", encoding="utf-8")
                os.replace(fresh, self.report)
                real(from_dir, old, to_dir, new)
                self.report.write_text("third", encoding="utf-8")
                return
            real(from_dir, old, to_dir, new)

        self.actor.accept("move my newest download to my documents folder")
        with mock.patch.object(filejournal, "move_noreplace", move):
            said = self.actor.accept("approve")
        self.assertEqual(said, "report.pdf changed just before the move: another program had saved a different file "
                               "under that name, and I could not give it its name back, so that file is now report.pdf "
                               "in your documents folder, and the report.pdf in your downloads folder is newer still. "
                               "Nothing was deleted.")
        self.assertNotIn("Nothing changed", said)
        self.assertEqual(self._files(), {"Downloads/report.pdf": b"third", "Documents/report.pdf": b"other",
                                         "Downloads/old.zip": b"x", "Downloads/movie.mkv.part": b"x"})
        self.assertFalse(self.actor.runtime.audit.records[-1]["verified"])

    def test_a_file_saved_over_the_moved_name_while_it_moves_back_keeps_its_name(self):
        self.actor.accept("move my newest download to my documents folder")
        self.actor.accept("approve")
        self.actor.accept("move it back")
        first, second = self._swap(self.home / "Documents" / "report.pdf", "edited in documents")
        with first, second:
            said = self.actor.accept("approve")
        self.assertEqual(said, "The report.pdf there changed just before the move, so I moved nothing.")
        self.assertIn(b"edited in documents", self._files().values(), "the file saved over the name lost its only name")
        self.assertFalse(self.actor.runtime.audit.records[-1]["verified"])


if __name__ == "__main__":
    unittest.main()
