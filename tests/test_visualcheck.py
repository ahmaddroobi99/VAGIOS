"""Visual action verification (voice_os.visualcheck): a window's signature before and after an action, and the verdict
changed, unchanged or window gone, open to any capability (the click path's use: tests/test_clicks.py).

Stand-in desktops only: the picture is bytes the test sets, the window's shown state a flag.
"""

from __future__ import annotations

import time
import unittest
from unittest.mock import patch

from voice_os.cancel import CancelToken, Cancelled
from voice_os.visualcheck import CHANGED, GONE, UNCHANGED, Signature, judge, take, wait_for_change


class Window:
    def __init__(self, wid: int, title: str) -> None:
        self.id = wid
        self.title = title


class Screenless:
    """One window whose title, picture, place in front and shown state the test changes; it counts its pictures."""

    def __init__(self) -> None:
        self.title_text = "notes.txt - Mousepad"
        self.front: int | None = 7
        self.picture = bytes(1024)
        self.shown = True
        self.pictures = 0
        self.after_picture = None

    def title(self, wid):
        return self.title_text

    def active_window(self):
        return None if self.front is None else Window(self.front, self.title_text)

    def thumbnail(self, wid):
        self.pictures += 1
        if self.after_picture is not None:
            self.after_picture()
        return self.picture

    def viewable(self, wid):
        return self.shown


class VerdictTests(unittest.TestCase):
    def test_a_signature_holds_title_front_window_picture_and_whether_the_window_is_shown(self):
        desk = Screenless()
        self.assertEqual(take(desk, 7), Signature("notes.txt - Mousepad", 7, bytes(1024), True))
        desk.shown = False
        self.assertFalse(take(desk, 7).shown)

    def test_failed_readings_are_left_empty_never_guessed(self):
        class Broken:
            def title(self, wid):
                raise OSError

            def active_window(self):
                raise OSError

            def thumbnail(self, wid):
                raise OSError

            def viewable(self, wid):
                raise OSError

        self.assertEqual(take(Broken(), 7), Signature("", None, b"", None))

    def test_the_three_verdicts(self):
        before = Signature("A", 1, bytes(1024), True)
        self.assertEqual(judge(before, Signature("B", 1, bytes(1024), True)).kind, CHANGED)
        self.assertEqual(judge(before, Signature("A", 2, bytes(1024), True)).reason, "another window came to the front")
        self.assertEqual(judge(before, Signature("A", 1, bytes([40] * 10) + bytes(1014), True)).reason,
                         "10 of 1024 thumbnail pixels changed")
        # A hover colour or a caret: two pixels by 30 grey levels.
        self.assertEqual(judge(before, Signature("A", 1, bytes([30, 30]) + bytes(1022), True)).kind, UNCHANGED)
        gone = judge(before, Signature("", 2, b"", False))
        self.assertEqual((gone.kind, gone.reason), (GONE, "the window is no longer shown"))

    def test_lost_observations_are_no_change_and_an_unknown_shown_state_is_not_gone(self):
        before = Signature("Notes", 1, bytes(1024), True)
        for after in (Signature("", 1, b"", True), Signature("Notes", None, b"", True), Signature("", None, b"", None)):
            with self.subTest(after=after):
                self.assertEqual(judge(before, after).kind, UNCHANGED)
        self.assertEqual(judge(Signature("Notes", 1, bytes(1024), None), Signature("Notes", 1, bytes(1024), False)).kind,
                         UNCHANGED)


def _thumbnail(frame: list[list[int]], size: int = 32) -> bytes:
    """A size x size grey picture of ``frame`` by averaging each block of pixels (a box filter, as a resize to 32x32
    roughly does; voice_os.desktop.Desktop.thumbnail asks ImageMagick for it)."""
    height, width = len(frame), len(frame[0])
    out = bytearray()
    for row in range(size):
        top, bottom = row * height // size, (row + 1) * height // size
        for column in range(size):
            left, right = column * width // size, (column + 1) * width // size
            block = [frame[y][x] for y in range(top, bottom) for x in range(left, right)]
            out.append(sum(block) // len(block))
    return bytes(out)


class ResolutionTests(unittest.TestCase):
    """What the whole-window signature cannot see: there are no region signatures (docs/PROGRAM_PHASES_8_12.md,
    p9-perception), so a small change in a large window is below the thumbnail's resolution."""

    def test_a_small_change_in_a_large_window_is_no_change(self):
        frame = [[0] * 1920 for _ in range(1080)]
        before = Signature("notes.txt - Mousepad", 7, _thumbnail(frame), True)
        # A 20x10 inline error drawn white on black, inside one thumbnail block (60x33 screen pixels).
        for y in range(40, 50):
            frame[y][600:620] = [255] * 20
        after = Signature("notes.txt - Mousepad", 7, _thumbnail(frame), True)
        self.assertEqual(sum(1 for old, new in zip(before.picture, after.picture, strict=True) if old != new), 1)
        self.assertEqual(judge(before, after).kind, UNCHANGED)


class WaitTests(unittest.TestCase):
    def test_any_capability_can_wait_for_its_effect(self):
        desk = Screenless()
        cancel = CancelToken()
        before = take(desk, 7)
        # Its action shows a dialog over part of the window a moment later.
        desk.after_picture = lambda: setattr(desk, "picture", bytes([200] * 300) + bytes(724)) if desk.pictures > 2 else None
        verdict = wait_for_change(desk, 7, before, time.monotonic() + 5, cancel, poll=0.01)
        self.assertEqual((verdict.kind, verdict.reason), (CHANGED, "300 of 1024 thumbnail pixels changed"))
        self.assertEqual(desk.pictures, 3)

    def test_a_window_that_goes_away_ends_the_wait_as_gone(self):
        desk = Screenless()
        before = take(desk, 7)
        desk.shown, desk.front = False, None
        self.assertEqual(wait_for_change(desk, 7, before, time.monotonic() + 5, CancelToken(), poll=0.01).kind, GONE)

    def test_nothing_changing_until_the_deadline_is_unchanged(self):
        desk = Screenless()
        before = take(desk, 7)
        verdict = wait_for_change(desk, 7, before, time.monotonic() + 0.05, CancelToken(), poll=0.01)
        self.assertEqual((verdict.kind, verdict.reason), (UNCHANGED, ""))

    def test_stop_during_the_wait_ends_it_without_another_look(self):
        desk = Screenless()
        cancel = CancelToken()
        before = take(desk, 7)
        looked = desk.pictures
        with patch("voice_os.visualcheck.time.sleep", side_effect=lambda _seconds: cancel.cancel()):
            with self.assertRaises(Cancelled):
                wait_for_change(desk, 7, before, time.monotonic() + 5, cancel)
        self.assertEqual(desk.pictures, looked)


if __name__ == "__main__":
    unittest.main()
