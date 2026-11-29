"""The orb (voice_os.orb): what it shows, where it goes, how it is drawn, and the spoken details-window commands.

No GTK window is built here. The model, the placement maths and the shapes are plain Python; the drawing is
checked on a cairo image in memory; the details window and the second launch are fakes and a temporary folder.
"""

from __future__ import annotations

import math
import tempfile
import threading
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from tests.test_controls import _actor
from voice_os import orb
from voice_os.lifecycle import ask_running_window, take_request
from voice_os.orb import (
    BODY_LINES,
    COMPACT,
    EXPANDED,
    HEARD_SECONDS,
    LINE_CHARS,
    MARGIN,
    QUESTION_SECONDS,
    REPLY_SECONDS,
    TITLE_CHARS,
    Front,
    OrbModel,
    badge_rects,
    clip,
    numbers_fit,
    orb_rect,
    pill_spans,
    step_line,
    ui_mode,
    wrap,
)
from voice_os.parse import parse
from voice_os.registry import CAPABILITIES, tier_for

# Ahmad's screen (xdpyinfo, xprop _NET_WORKAREA on 2026-11-01): 1920x1080 with a 48-pixel panel at the top, and
# Firefox maximized inside the work area.
WORK_AREA = (0, 48, 1920, 1032)
FIREFOX = (0, 48, 1920, 1032)
STATES = ("Idle", "Listening", "Hands-free", "Working", "Speaking", "Paused", "Done", "Failed", "Refused", "Stopped",
          "Unconfirmed", "Approval")


class Clock:
    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now


def _model() -> tuple[OrbModel, Clock]:
    clock = Clock()
    return OrbModel(clock=clock), clock


class ColourTests(unittest.TestCase):
    def test_every_state_has_the_details_windows_lamp_colour(self):
        from voice_os.panel import _COLORS

        self.assertIs(_COLORS, orb.COLORS)
        model, _clock = _model()
        for state in STATES:
            with self.subTest(state=state):
                model.show(state, "")
                self.assertEqual(model.color(), _COLORS[state])
                self.assertEqual(model.view().color, _COLORS[state])
        # The microphone is on in both: red.
        self.assertEqual(orb.COLORS["Listening"], orb.COLORS["Hands-free"])
        model.show("Something new", "")
        self.assertEqual(model.color(), orb.COLORS["Idle"])

    def test_only_listening_speaking_and_working_move(self):
        model, _clock = _model()
        for state in STATES:
            with self.subTest(state=state):
                model.show(state, "")
                self.assertEqual(model.view().animated, state in {"Listening", "Speaking", "Working"})


class TextTests(unittest.TestCase):
    def test_clip_and_wrap_keep_lines_short_and_mark_what_was_cut(self):
        self.assertEqual(clip("open   firefox", 40), "open firefox")
        self.assertEqual(clip("a" * 50, 10), "a" * 9 + "…")
        self.assertEqual(wrap("", 3), ())
        self.assertEqual(wrap("short reply", 3), ("short reply",))
        long = " ".join(["word"] * 80)
        lines = wrap(long, BODY_LINES)
        self.assertEqual(len(lines), BODY_LINES)
        self.assertTrue(all(len(line) <= LINE_CHARS for line in lines))
        self.assertTrue(lines[-1].endswith("…"))
        one = wrap(long, 1)
        self.assertEqual(len(one), 1)
        self.assertTrue(one[0].endswith("…"))

    def test_a_reply_opens_the_orb_and_folds_away_after_a_few_seconds(self):
        model, clock = _model()
        model.show("Hands-free", "Listening for “AIOS”. The microphone is on.")
        model.context("Screen: Firefox, YouTube.")
        rest = model.view()
        self.assertEqual((rest.size, rest.expanded), (COMPACT, False))
        self.assertEqual((rest.title, rest.body), ("Say “Layla” or a simple command", ("Firefox, YouTube",)))
        model.heard("open firefox")
        model.show("Working", "Heard: open firefox")
        working = model.view()
        self.assertEqual((working.title, working.size), ("“open firefox”", COMPACT))
        # "Heard: …" is already the title; the line under it says where you are.
        self.assertEqual(working.body, ("Firefox, YouTube",))
        model.reply("Firefox is open and in front. " * 6)
        model.show("Speaking", "Firefox is open.")
        spoken = model.view()
        self.assertEqual((spoken.size, spoken.expanded, spoken.title), (EXPANDED, True, "“open firefox”"))
        self.assertGreater(len(spoken.body), 1)
        self.assertLessEqual(len(spoken.body), BODY_LINES)
        clock.now += REPLY_SECONDS + 0.1
        model.show("Hands-free", "Listening. The microphone is on.")
        folded = model.view()
        self.assertEqual((folded.size, folded.title, folded.body), (COMPACT, "Say “Layla” or a simple command", ("Firefox, YouTube",)))

    def test_a_question_stays_open_until_you_answer_and_an_old_reply_goes_when_you_speak(self):
        model, clock = _model()
        model.heard("open codex")
        model.reply("Codex is open in VS Code. Is the cursor in its message box?")
        clock.now += REPLY_SECONDS + 5
        self.assertTrue(model.view().expanded)
        clock.now += QUESTION_SECONDS
        self.assertFalse(model.view().expanded)
        model.reply("Is the cursor in its message box?")
        clock.now += 1
        model.heard("yes")
        model.show("Working", "Heard: yes")
        self.assertFalse(model.view().expanded)
        # Nothing heard is "nothing", never shown as words.
        model.heard("nothing")
        self.assertEqual(model.heard_text, "yes")

    def test_an_approval_shows_what_waits_until_it_is_answered(self):
        model, _clock = _model()
        model.show("Hands-free", "")
        model.approval("I am about to click number 2, send. Say approve or reject.")
        view = model.view()
        self.assertEqual((view.title, view.expanded, view.size), ("Waiting for your approval", True, EXPANDED))
        self.assertEqual(" ".join(view.body), "I am about to click number 2, send. Say approve or reject.")
        model.approval("none")
        self.assertFalse(model.view().expanded)
        # A question waits in the same place, under its own title.
        model.approval("I asked: Is the cursor in its message box?")
        self.assertEqual(model.view().title, orb.QUESTION_TITLE)
        self.assertTrue(model.view().expanded)

    def test_plan_progress_shows_while_working_and_ends_with_the_work(self):
        model, _clock = _model()
        model.heard("search the web for robots and save the summary")
        model.show("Working", "Step 2 of 3: search the web for robots.")
        self.assertEqual(model.view().body, ("Step 2 of 3: search the web for robots.",))
        model.progress(step_line(1, ["open firefox", "search the web for robots", "save the summary to a text file"]))
        self.assertEqual(model.view().body, ("Step 2 of 3: search the web for robots.",))
        model.show("Done", "Done.")
        self.assertEqual(model.progress_text, "")
        self.assertEqual(step_line(3, ["a", "b"]), "")
        self.assertEqual(step_line(0, ["open firefox."]), "Step 1 of 1: open firefox.")

    def test_heard_words_leave_the_title_after_a_while_and_titles_stay_short(self):
        model, clock = _model()
        model.heard("a very long sentence that somebody said to the computer while it listened " * 2)
        model.show("Working", "")
        self.assertLessEqual(len(model.view().title), TITLE_CHARS)
        self.assertTrue(model.view().title.endswith("…"))
        clock.now += HEARD_SECONDS + 1
        self.assertEqual(model.view().title, "Working…")
        model.show("Idle", "Microphone: USB. Hold the button or Space to talk. The microphone is off.")
        # Without a screen line, the state line shows, without the microphone sentence the colour already says.
        self.assertEqual(model.view().body, ("Microphone: USB. Hold the button or Space…",))


class MicrophoneTests(unittest.TestCase):
    """AGENTS.md: the listening indicator is always visible. The lamp is red only while listening, but hands-free
    keeps recording while an approval waits and for a few seconds after an answer (panel._resting and
    panel._hands_free_act end those lines with "The microphone is on."), under a purple, green or orange lamp."""

    ON = (
        ("Hands-free", "Listening for “AIOS” or “computer”, then a command. The microphone is on."),
        ("Listening", "Recording. Release to send. The microphone is on."),
        ("Approval", "Waiting for you: I am about to click number 2, send. Say approve or reject. The microphone is on."),
        ("Done", "Clicked number 2, save, in Mousepad. Listening for “AIOS” or “computer”, then a command. "
                 "The microphone is on."),
        ("Unconfirmed", "I clicked number 2, save, in Mousepad, but nothing visible changed. The microphone is on."),
        ("Stopped", "Stopped. Still listening for “AIOS”. The microphone is on."),
    )
    OFF = (
        ("Idle", "Stopped. The microphone is off."),
        ("Paused", "Paused. The microphone is off."),
        # Hands-free records nothing while it acts and while Voice OS speaks (panel._hands_free_ready).
        ("Working", "Heard: open firefox"),
        ("Speaking", "Firefox is open."),
    )

    def test_the_orb_knows_the_microphone_is_on_whatever_colour_its_lamp_has(self):
        model, _clock = _model()
        for state, detail in self.ON:
            with self.subTest(state=state):
                model.show(state, detail)
                self.assertTrue(model.view().microphone)
        for state, detail in self.OFF:
            with self.subTest(state=state):
                model.show(state, detail)
                self.assertFalse(model.view().microphone)


class PlacementTests(unittest.TestCase):
    def test_bottom_centre_of_the_window_sixteen_pixels_above_its_edge(self):
        x, y, width, height = orb_rect(WORK_AREA, FIREFOX, COMPACT)
        self.assertEqual((x, y, width, height), (770, 980, 380, 84))
        self.assertEqual(FIREFOX[1] + FIREFOX[3] - (y + height), MARGIN)
        # Grown for a reply, it rises: the bottom edge stays put.
        grown = orb_rect(WORK_AREA, FIREFOX, EXPANDED)
        self.assertEqual(grown[1] + grown[3], y + height)
        self.assertEqual(grown[0], x)

    def test_a_small_window_in_a_corner_keeps_the_orb_on_the_screen(self):
        self.assertEqual(orb_rect(WORK_AREA, (10, 60, 200, 150), COMPACT), (0, 110, 380, 84))
        self.assertEqual(orb_rect(WORK_AREA, (1800, 900, 300, 300), COMPACT), (1540, 996, 380, 84))
        # A window near the top: the orb is not pushed above the work area (the panel is there).
        self.assertEqual(orb_rect(WORK_AREA, (500, 40, 600, 60), COMPACT), (610, 48, 380, 84))

    def test_without_a_window_the_orb_sits_at_the_bottom_centre_of_the_screen(self):
        self.assertEqual(orb_rect(WORK_AREA, None, COMPACT), (770, 48 + 1032 - 84 - MARGIN, 380, 84))
        self.assertEqual(orb_rect(WORK_AREA, (0, 0, 0, 0), COMPACT), orb_rect(WORK_AREA, None, COMPACT))
        # A second monitor to the right: its own work area.
        self.assertEqual(orb_rect((1920, 0, 1280, 1024), None, COMPACT), (1920 + 450, 1024 - 84 - MARGIN, 380, 84))

    def test_a_tiny_screen_shrinks_the_orb_to_fit(self):
        self.assertEqual(orb_rect((0, 0, 300, 60), None, COMPACT), (0, 0, 300, 60))


class ShapeTests(unittest.TestCase):
    def test_the_pill_shape_covers_every_row_once_and_is_round_at_both_ends(self):
        width, height = COMPACT
        spans = pill_spans(width, height, height / 2)
        rows = [row for _x, top, _w, tall in spans for row in range(top, top + tall)]
        self.assertEqual(rows, list(range(height)))
        widths = {row: span for _x, top, span, tall in spans for row in range(top, top + tall)}
        self.assertLess(widths[0], width)
        self.assertLess(widths[height - 1], width)
        self.assertEqual(widths[height // 2], width)
        for left, _top, span, _tall in spans:
            # Symmetric, and inside the window.
            self.assertEqual(left * 2 + span, width)
            self.assertGreaterEqual(left, 0)
        # Merged rows: a pill is a few dozen rectangles, not one per pixel.
        self.assertLess(len(spans), height)
        self.assertEqual(pill_spans(100, 10, 0), [(0, 0, 100, 10)])

    def test_badges_sit_on_their_labels_and_never_leave_the_window(self):
        placed = badge_rects([(1, 100, 50), (12, 0, 0), (60, 795, 595)], (800, 600))
        self.assertEqual(placed[0], (1, (94, 42, 18, 18)))
        # Two digits make a wider badge; the window's edges hold it in.
        self.assertEqual(placed[1], (12, (0, 0, 22, 18)))
        number, (left, top, width, height) = placed[2]
        self.assertEqual(number, 60)
        self.assertLessEqual(left + width, 800)
        self.assertLessEqual(top + height, 600)

    def test_numbers_stay_with_their_window_and_go_when_it_moves_or_leaves(self):
        firefox = Front(7, FIREFOX, WORK_AREA, False)
        ours = Front(9, (0, 0, 380, 84), WORK_AREA, True)
        self.assertEqual(numbers_fit(7, None, firefox), (True, FIREFOX))
        self.assertEqual(numbers_fit(7, FIREFOX, firefox), (True, FIREFOX))
        # The orb or the details window in front changes nothing.
        self.assertEqual(numbers_fit(7, FIREFOX, ours), (True, FIREFOX))
        self.assertFalse(numbers_fit(7, FIREFOX, Front(8, FIREFOX, WORK_AREA, False))[0])
        self.assertFalse(numbers_fit(7, FIREFOX, Front(7, (0, 48, 960, 1032), WORK_AREA, False))[0])
        self.assertFalse(numbers_fit(7, FIREFOX, None)[0])
        self.assertFalse(numbers_fit(None, None, firefox)[0])


class FakeWindow:
    def __init__(self, xid: int, frame: tuple[int, int, int, int]) -> None:
        self.xid = xid
        self.frame = frame

    def get_xid(self):
        return self.xid

    def get_frame_extents(self):
        x, y, width, height = self.frame

        class Box:
            pass

        box = Box()
        box.x, box.y, box.width, box.height = x, y, width, height
        return box


class FakeGdk:
    """Gdk.Screen.get_active_window and the monitor's work area, without a display."""

    def __init__(self, active: FakeWindow | None) -> None:
        gdk = self

        class Monitor:
            def get_workarea(self):
                return FakeWindow(0, WORK_AREA).get_frame_extents()

        class Display:
            @staticmethod
            def get_default():
                return Display()

            def get_monitor_at_point(self, x, y):
                gdk.asked = (x, y)
                return Monitor()

            def get_primary_monitor(self):
                return Monitor()

        class Screen:
            @staticmethod
            def get_default():
                return Screen()

            def get_active_window(self):
                return active

        self.Display = Display
        self.Screen = Screen
        self.asked: tuple[int, int] | None = None


class FakeX11:
    """GdkX11.X11Window.foreign_new_for_display: the X server's corner of a window, or nothing for a gone one."""

    def __init__(self, corners: dict[int, tuple[int, int]]) -> None:
        corners_of = corners

        class Foreign:
            def __init__(self, corner: tuple[int, int]) -> None:
                self.corner = corner

            def get_origin(self):
                return (1, *self.corner)

        class X11Window:
            @staticmethod
            def foreign_new_for_display(_display, xid):
                return Foreign(corners_of[xid]) if xid in corners_of else None

        self.X11Window = X11Window


class FrontTests(unittest.TestCase):
    def test_the_window_in_front_is_read_in_process_and_voice_os_windows_are_marked(self):
        gdk = FakeGdk(FakeWindow(7, FIREFOX))
        self.assertEqual(orb.front_window(gdk, {9}), Front(7, FIREFOX, WORK_AREA, False))
        # The monitor is the one under the window's middle.
        self.assertEqual(gdk.asked, (960, 564))
        self.assertTrue(orb.front_window(FakeGdk(FakeWindow(9, (770, 980, 380, 84))), {9}).ours)
        self.assertIsNone(orb.front_window(FakeGdk(None), {9}))
        self.assertEqual(orb.work_area(FakeGdk(None)), WORK_AREA)

    def test_numbers_are_drawn_from_the_corner_clicks_are_made_from(self):
        # Thunar in a title-bar frame: xdotool's geometry puts it 27 pixels lower than its corner really is.
        gdk = FakeGdk(None)
        x11 = FakeX11({41: (100, 175)})
        self.assertEqual(orb.client_origin(gdk, 41, x11), (100, 175))
        self.assertEqual(orb.overlay_rect((100, 202, 800, 600), orb.client_origin(gdk, 41, x11)), (100, 175, 800, 600))
        # A window that is gone, or no X id: the desktop's geometry is all there is.
        self.assertIsNone(orb.client_origin(gdk, 42, x11))
        self.assertEqual(orb.overlay_rect((100, 202, 800, 600), None), (100, 202, 800, 600))


class Recorder:
    """A stand-in for Gtk.Window that records every call. No window is made: nothing here reaches a display."""

    def __init__(self, **created) -> None:
        self.created = created
        self.calls: list[tuple[str, tuple]] = []
        self.visible = False

    def __getattr__(self, name):
        def record(*args, **_kwargs):
            self.calls.append((name, args))

        return record

    def get_screen(self):
        return SimpleNamespace(get_rgba_visual=lambda: "rgba", is_composited=lambda: True)

    def show(self):
        self.calls.append(("show", ()))
        self.visible = True

    def hide(self):
        self.calls.append(("hide", ()))
        self.visible = False

    def get_visible(self):
        return self.visible

    def get_window(self):
        return None

    def called(self, name):
        return [args for called, args in self.calls if called == name]


FAKE_GTK = SimpleNamespace(Window=Recorder, WindowType=SimpleNamespace(TOPLEVEL="toplevel", POPUP="popup"))
FAKE_GDK = SimpleNamespace(
    WindowTypeHint=SimpleNamespace(NOTIFICATION="notification"),
    EventMask=SimpleNamespace(BUTTON_PRESS_MASK="button-press"),
    EventType=SimpleNamespace(BUTTON_PRESS="press", DOUBLE_BUTTON_PRESS="double"),
)


def _press(button: int, device: str = "SynPS/2 Synaptics TouchPad", kind: str = "press", x: float = 0.0,
           y: float = 0.0):
    return SimpleNamespace(button=button, type=kind, x=x, y=y,
                           get_source_device=lambda: SimpleNamespace(get_name=lambda: device))


class WindowTests(unittest.TestCase):
    """What OrbWindow and HintOverlay ask of GTK, read from a recording fake."""

    def _orb(self):
        model, _clock = _model()
        pressed: list[str] = []
        window = orb.OrbWindow(FAKE_GTK, FAKE_GDK, model, on_left=lambda: pressed.append("left"),
                               on_right=lambda: pressed.append("right"), on_stop=lambda: pressed.append("stop"),
                               on_reject=lambda: pressed.append("reject"))
        return window, model, pressed

    def test_the_orb_never_takes_focus_and_every_window_search_skips_it(self):
        from voice_os.dictation import PANEL_TITLE

        window, model, _pressed = self._orb()
        fake = window.window
        self.assertEqual(fake.created, {"type": "toplevel", "title": PANEL_TITLE})
        # Shown, moved, grown, made click-through and back: it never asks for the keyboard.
        window.show()
        window.follow(Front(7, FIREFOX, WORK_AREA, False), WORK_AREA)
        with patch("gi.repository.GLib.timeout_add", return_value=1):
            model.show("Working", "Heard: click two")
            window.refresh()
        model.reply("Clicked number 2, save, in Mousepad.")
        model.show("Done", "Clicked number 2, save, in Mousepad.")
        window.refresh()
        for name, args in (("set_accept_focus", (False,)), ("set_focus_on_map", (False,)),
                           ("set_type_hint", ("notification",)), ("set_keep_above", (True,)), ("stick", ()),
                           ("set_skip_taskbar_hint", (True,)), ("set_skip_pager_hint", (True,)),
                           ("set_decorated", (False,)), ("set_visual", ("rgba",))):
            with self.subTest(call=name):
                self.assertEqual(fake.called(name), [args])
        called = {name for name, _args in fake.calls}
        self.assertEqual(called & {"present", "grab_focus", "activate_focus", "set_modal"}, set())
        # Its size is its size request: a window that cannot be resized ignores a default size.
        self.assertEqual(fake.called("set_size_request")[-1], EXPANDED)
        self.assertEqual(fake.called("set_resizable"), [(False,)])

    def test_clicks_pass_through_while_voice_os_works_and_a_reply_grows_the_orb_upward(self):
        window, model, _pressed = self._orb()
        fake = window.window
        window.follow(Front(7, FIREFOX, WORK_AREA, False), WORK_AREA)
        self.assertEqual(fake.called("move")[-1], orb_rect(WORK_AREA, FIREFOX, COMPACT)[:2])
        self.assertFalse(fake.called("input_shape_combine_region")[-1][0].is_empty())
        with patch("gi.repository.GLib.timeout_add", return_value=1) as timer:
            model.show("Working", "Heard: click two")
            window.refresh()
        # Only the Stop control takes clicks (UI-004, decision S3 of stop-anywhere); the circle and the text let them
        # through to the window under the orb.
        working = fake.called("input_shape_combine_region")[-1][0]
        self.assertFalse(working.contains_point(orb.CIRCLE_X, orb.CIRCLE_Y))
        self.assertFalse(working.contains_point(orb.TEXT_X + 10, 20))
        extents = working.get_extents()
        self.assertEqual((extents.x, extents.y, extents.width, extents.height), orb.control_rect(model.view()))
        # The pulse runs only while Voice OS listens, speaks or works.
        self.assertEqual(timer.call_count, 1)
        model.reply("Clicked number 2, save, in Mousepad.")
        model.show("Done", "Clicked number 2, save, in Mousepad.")
        window.refresh()
        self.assertFalse(fake.called("input_shape_combine_region")[-1][0].is_empty())
        self.assertEqual(fake.called("set_size_request")[-1], EXPANDED)
        self.assertEqual(fake.called("move")[-1], orb_rect(WORK_AREA, FIREFOX, EXPANDED)[:2])
        # A Voice OS window in front leaves the orb where it is.
        moves = len(fake.called("move"))
        window.follow(Front(9, (48, 48, 540, 820), WORK_AREA, True), WORK_AREA)
        self.assertEqual(len(fake.called("move")), moves)

    def test_the_orb_steps_aside_for_voice_os_s_own_pointer_actions(self):
        """S2 of review r1 of stop-anywhere, decided in the coordinator's answer 1: while a pointer action of Voice OS's
        own is in flight the orb takes no click anywhere (an empty input shape, also when it is redrawn meanwhile), so
        a click Voice OS sends on a point under the Stop box reaches the window there; then the box takes real clicks
        again. From a worker the GTK thread empties the shape before the action runs; when it cannot in time the
        action is refused (OrbInTheWay), never run under the box, and the late GTK call changes nothing."""
        window, model, _pressed = self._orb()
        fake = window.window
        with patch("gi.repository.GLib.timeout_add", return_value=1):
            model.show("Working", "Heard: click two")
            window.refresh()
        x, y, width, height = orb.control_rect(model.view())
        middle = (x + width // 2, y + height // 2)

        def shape():
            return fake.called("input_shape_combine_region")[-1][0]

        self.assertTrue(shape().contains_point(*middle))
        seen: list[bool] = []
        with window.aside():
            seen.append(shape().is_empty())
            with window.aside():  # two at once: the box comes back after both
                seen.append(shape().is_empty())
            seen.append(shape().is_empty())
            model.show("Done", "Clicked number 2, save, in Mousepad.")  # redrawn meanwhile
            window.refresh()
            seen.append(shape().is_empty())
            model.show("Working", "Heard: click two")
            window.refresh()
        self.assertEqual(seen, [True, True, True, True])
        self.assertTrue(shape().contains_point(*middle))
        # From a worker thread, through the GTK thread.
        ran: list[bool] = []

        def worker() -> None:
            with window.aside():
                ran.append(shape().is_empty())

        with patch("gi.repository.GLib.idle_add", side_effect=lambda call, *args: call(*args)):
            thread = threading.Thread(target=worker)
            thread.start()
            thread.join(5)
        self.assertEqual(ran, [True])
        self.assertTrue(shape().contains_point(*middle))
        # The GTK thread does not answer in time: refused, and its late call leaves the box as it is.
        queued: list = []
        failed: list[BaseException] = []

        def late() -> None:
            try:
                with window.aside(wait=0.05):
                    ran.append(False)
            except orb.OrbInTheWay as exc:
                failed.append(exc)

        with patch("gi.repository.GLib.idle_add", side_effect=lambda call, *args: queued.append((call, args))):
            thread = threading.Thread(target=late)
            thread.start()
            thread.join(5)
        self.assertEqual((ran, len(failed)), ([True], 1))
        for call, args in queued:
            call(*args)
        self.assertTrue(shape().contains_point(*middle))
        with window.aside():
            self.assertTrue(shape().is_empty())
        self.assertTrue(shape().contains_point(*middle))

    def test_only_a_real_left_or_right_click_does_anything(self):
        window, _model_, pressed = self._orb()
        window._press(None, _press(1, "Virtual core XTEST pointer"))
        window._press(None, _press(1, kind="double"))
        self.assertEqual(pressed, [])
        window._press(None, _press(1))
        window._press(None, _press(3))
        window._press(None, _press(2))
        self.assertEqual(pressed, ["left", "right"])

    def test_a_real_click_on_stop_reaches_it_while_voice_os_works(self):
        """UI-004: while Voice OS works only the Stop control takes clicks (the rest of the orb still lets them
        through, so a click Voice OS makes under it lands); a real click on it is the Stop button, Voice OS's own
        click there does nothing, and once the work is over the Stop control is gone."""
        window, model, pressed = self._orb()
        fake = window.window
        with patch("gi.repository.GLib.timeout_add", return_value=1):
            model.show("Working", "Heard: open firefox go to my repositories")
            window.refresh()
        view = model.view()
        self.assertEqual(view.control, "Stop")
        x, y, width, height = orb.control_rect(view)
        middle = (x + width // 2, y + height // 2)
        region = fake.called("input_shape_combine_region")[-1][0]
        self.assertTrue(region.contains_point(*middle))
        self.assertFalse(region.contains_point(orb.CIRCLE_X, orb.CIRCLE_Y))
        self.assertFalse(region.contains_point(x - 2, middle[1]))
        window._press(None, _press(1, "Virtual core XTEST pointer", x=middle[0], y=middle[1]))
        window._press(None, _press(1, kind="double", x=middle[0], y=middle[1]))
        self.assertEqual(pressed, [])
        window._press(None, _press(1, x=middle[0], y=middle[1]))
        self.assertEqual(pressed, ["stop"])
        model.show("Done", "Firefox is open.")
        window.refresh()
        self.assertEqual(model.view().control, "")
        self.assertTrue(fake.called("input_shape_combine_region")[-1][0].contains_point(orb.CIRCLE_X, orb.CIRCLE_Y))
        window._press(None, _press(1, x=middle[0], y=middle[1]))
        self.assertEqual(pressed, ["stop", "left"])

    def test_reject_shows_only_while_a_question_waits(self):
        """UI-004: a Reject control while an approval or a question waits, and never an Approve control: approving
        stays spoken or typed."""
        window, model, pressed = self._orb()
        model.show("Hands-free", "Listening. The microphone is on.")
        window.refresh()
        self.assertEqual(model.view().control, "")
        middle = (0, 0)
        for waiting in ("I am about to close the window titled Untitled 1. Say approve or reject.",
                        "I asked: which folder, Documents or Downloads?"):
            with self.subTest(waiting=waiting):
                model.approval(waiting)
                model.show("Approval", f"Waiting for you: {waiting} The microphone is on.")
                window.refresh()
                view = model.view()
                self.assertEqual(view.control, "Reject")
                x, y, width, height = orb.control_rect(view)
                middle = (x + width // 2, y + height // 2)
                self.assertTrue(window.window.called("input_shape_combine_region")[-1][0].contains_point(*middle))
                pressed.clear()
                window._press(None, _press(1, "Virtual core XTEST pointer", x=middle[0], y=middle[1]))
                window._press(None, _press(1, x=middle[0], y=middle[1]))
                window._press(None, _press(1, x=orb.CIRCLE_X, y=orb.CIRCLE_Y))
                self.assertEqual(pressed, ["reject", "left"])
        model.approval("none")
        model.show("Hands-free", "Listening. The microphone is on.")
        window.refresh()
        self.assertEqual(model.view().control, "")
        pressed.clear()
        window._press(None, _press(1, x=middle[0], y=middle[1]))
        self.assertEqual(pressed, ["left"])
        for state in STATES:
            for waiting in ("", "I am about to click number 2, send. Say approve or reject."):
                model.approval(waiting)
                model.show(state, "")
                with self.subTest(state=state, waiting=bool(waiting)):
                    self.assertIn(model.view().control, {"", "Stop", "Reject"})

    def test_the_numbers_overlay_is_unmanaged_click_through_and_goes_with_its_window(self):
        from voice_os.dictation import PANEL_TITLE

        overlay = orb.HintOverlay(FAKE_GTK, FAKE_GDK)
        fake = overlay.window
        # A popup: no window manager places, focuses or lists it.
        self.assertEqual(fake.created, {"type": "popup", "title": PANEL_TITLE})
        with patch("voice_os.orb.client_origin", return_value=(0, 48)) as corner:
            self.assertTrue(overlay.show((0, 48, 1920, 1032), [(1, 10, 5), (2, 80, 5)], window=7))
        corner.assert_called_once_with(FAKE_GDK, 7)
        self.assertTrue(fake.called("input_shape_combine_region")[-1][0].is_empty())
        self.assertEqual((fake.called("move")[-1], fake.called("resize")[-1]), ((0, 48), (1920, 1032)))
        self.assertTrue(overlay.showing())
        overlay.follow(Front(7, FIREFOX, WORK_AREA, False))
        overlay.follow(Front(9, (770, 980, 380, 84), WORK_AREA, True))
        self.assertTrue(overlay.showing())
        overlay.follow(Front(8, FIREFOX, WORK_AREA, False))
        self.assertFalse(overlay.showing())
        self.assertFalse(overlay.show((0, 48, 1920, 1032), []))
        self.assertEqual(fake.called("set_accept_focus"), [(False,)])
        self.assertEqual(fake.called("set_focus_on_map"), [(False,)])
        self.assertEqual({name for name, _args in fake.calls} & {"present", "grab_focus", "set_modal"}, set())


class FollowTimerTests(unittest.TestCase):
    """Panel._follow, the 0.7 s timer, on a stand-in panel: no GTK window is made."""

    def _panel(self, orb_window):
        shown: list[str] = []
        fake = SimpleNamespace(
            _closed=False, orb=orb_window, overlay=SimpleNamespace(xid=lambda: None, follow=lambda _front: None),
            window=SimpleNamespace(get_window=lambda: None), _gdk=FakeGdk(FakeWindow(7, FIREFOX)),
            _follow_problem="", show_details=lambda: shown.append("details"),
            _stop_watch=None, _stop_asked=[])  # no Stop to follow or answer (Panel._watch_stop)
        return fake, shown

    def test_a_second_launch_shows_the_details_and_the_orb_goes_under_the_window_in_front(self):
        from voice_os import panel

        followed: list[object] = []
        orb_window = SimpleNamespace(xid=lambda: None, follow=lambda front, area: followed.append((front, area)),
                                     refresh=lambda: followed.append("refresh"))
        fake, shown = self._panel(orb_window)
        request = Path(tempfile.mkdtemp()) / "show-details.request"
        request.write_text("1\n", encoding="utf-8")
        with patch.object(panel, "DETAILS_REQUEST", request):
            self.assertTrue(panel.Panel._follow(fake))
            self.assertTrue(panel.Panel._follow(fake))
        # One request, one details window; the request is used up.
        self.assertEqual(shown, ["details"])
        self.assertFalse(request.exists())
        self.assertEqual(followed[0], (Front(7, FIREFOX, WORK_AREA, False), WORK_AREA))
        fake._closed = True
        self.assertFalse(panel.Panel._follow(fake))

    def test_the_timer_survives_a_failed_reading_and_logs_it_once(self):
        import io

        from voice_os import panel

        def broken(_front, _area):
            raise RuntimeError("BadWindow")

        fake, _shown = self._panel(SimpleNamespace(xid=lambda: None, follow=broken, refresh=lambda: None))
        with patch.object(panel, "DETAILS_REQUEST", Path(tempfile.mkdtemp()) / "none.request"), \
                patch("sys.stderr", new=io.StringIO()) as errors:
            # True keeps the GLib timer: a callback that raised would have been dropped for good.
            self.assertTrue(panel.Panel._follow(fake))
            self.assertTrue(panel.Panel._follow(fake))
        self.assertEqual(errors.getvalue(), "orb: RuntimeError: BadWindow\n")


class SettingTests(unittest.TestCase):
    def test_the_orb_is_the_default_and_window_is_the_only_other_choice(self):
        self.assertEqual(ui_mode({}), "orb")
        self.assertEqual(ui_mode({"ui": "window", "hands_free": True}), "window")
        self.assertEqual(ui_mode({"ui": "Window"}), "orb")
        self.assertEqual(ui_mode({"ui": True}), "orb")

    def test_a_second_launch_asks_the_running_window_and_falls_back_when_nobody_answers(self):
        folder = Path(tempfile.mkdtemp())
        request = folder / "show-details.request"
        self.assertFalse(take_request(request))

        def running_window():
            end = time.monotonic() + 2
            while time.monotonic() < end:
                if take_request(request):
                    return
                time.sleep(0.02)

        taker = threading.Thread(target=running_window)
        taker.start()
        self.assertTrue(ask_running_window(request, wait=2.0, poll=0.02))
        taker.join()
        self.assertFalse(request.exists())
        # A Voice OS from before the orb never takes it: the request is removed and the caller raises by title.
        self.assertFalse(ask_running_window(request, wait=0.1, poll=0.02))
        self.assertFalse(request.exists())
        ask_thread_left = folder / "left.request"
        ask_thread_left.write_text("1\n", encoding="utf-8")
        self.assertTrue(take_request(ask_thread_left))
        self.assertFalse(take_request(ask_thread_left))

    def test_work_for_the_gtk_thread_runs_at_once_on_it(self):
        # The tests run on the main thread, which is the GTK thread in the window.
        self.assertEqual(orb.on_main(lambda: 5), 5)

    def test_work_from_a_worker_thread_goes_to_the_gtk_thread_or_comes_back_empty(self):
        ran_on: list[str] = []
        results: dict[str, object] = {}

        def work() -> int:
            ran_on.append(threading.current_thread().name)
            return 7

        def main_loop(function):
            # Stands in for GLib's main loop: what is queued runs on another thread, "gtk".
            threading.Thread(target=function, name="gtk").start()
            return 1

        def ask(key: str, wait: float) -> None:
            results[key] = orb.on_main(work, wait=wait)

        with patch("gi.repository.GLib.idle_add", side_effect=main_loop) as queued:
            worker = threading.Thread(target=ask, args=("done", 2.0), name="worker")
            worker.start()
            worker.join(5)
        self.assertEqual((results["done"], ran_on, queued.call_count), (7, ["gtk"], 1))
        # A GTK thread that does not get to it in time: None, so no caller takes it as done.
        with patch("gi.repository.GLib.idle_add", return_value=1):
            worker = threading.Thread(target=ask, args=("late", 0.05), name="worker")
            worker.start()
            worker.join(5)
        self.assertIsNone(results["late"])
        self.assertEqual(ran_on, ["gtk"])

    def test_numbers_the_gtk_thread_did_not_report_on_are_not_taken_for_numbers_gone(self):
        # "click number two" means number two while numbers are drawn, else the second search result
        # (voice_os.hints.claim): a busy GTK thread must not read as "no numbers drawn".
        class Drawn:
            def showing(self):
                return True

        hook = orb.OverlayHook(Drawn())
        real = orb.on_main
        answers: dict[str, object] = {}

        def ask() -> None:
            try:
                answers["showing"] = hook.showing()
            except Exception as exc:
                answers["error"] = exc

        with patch("gi.repository.GLib.idle_add", return_value=1), \
                patch.object(orb, "on_main", lambda call, wait=2.0: real(call, 0.05)):
            worker = threading.Thread(target=ask, name="worker")
            worker.start()
            worker.join(5)
        self.assertNotIn("showing", answers)
        self.assertIsInstance(answers["error"], TimeoutError)
        with patch("gi.repository.GLib.idle_add", side_effect=lambda function: function()):
            worker = threading.Thread(target=ask, name="worker")
            worker.start()
            worker.join(5)
        self.assertIs(answers["showing"], True)


class FakeUi:
    def __init__(self, works: bool = True) -> None:
        self.visible = False
        self.works = works

    def show_details(self):
        self.visible = self.works
        return self.works

    def hide_details(self):
        self.visible = False
        return True

    def details_shown(self):
        return self.visible


class DetailsCommandTests(unittest.TestCase):
    def test_phrases(self):
        for phrase in ("show the details", "show details", "show the window", "show me the details"):
            with self.subTest(phrase=phrase):
                self.assertEqual(parse(phrase).name, "show_details")
        for phrase in ("hide the details", "hide the window", "close the details"):
            with self.subTest(phrase=phrase):
                self.assertEqual(parse(phrase).name, "hide_details")
        # Older meanings stay: "close this window" closes the window in use.
        self.assertEqual(parse("close this window").name, "close_window")
        # Changed on purpose: "open the details" was an app or a web search for "details"; it is this window now.
        for phrase in ("open the details", "open details", "open the details window", "open the voice os window"):
            with self.subTest(phrase=phrase):
                self.assertEqual(parse(phrase).name, "show_details")
        # "open the window" (of a room) is no command for it.
        self.assertEqual(parse("open the window").name, "open_app")
        self.assertEqual(tier_for("show_details", {}, CAPABILITIES), 0)
        self.assertEqual(tier_for("hide_details", {}, CAPABILITIES), 0)

    def test_the_details_window_opens_and_hides_and_both_are_checked(self):
        actor = _actor()
        ui = FakeUi()
        actor.runtime.ui = ui
        self.assertEqual(actor.accept("show the details"),
                         "The details window is open. Say hide the details to go back to the orb.")
        self.assertTrue(ui.visible)
        record = actor.runtime.audit.records[-1]
        self.assertEqual((record["capability"], record["tier"], record["verified"], record["evidence"]),
                         ("show_details", 0, True, "details window visible"))
        self.assertTrue(actor.accept("hide the details").startswith("The details window is hidden."))
        self.assertFalse(ui.visible)
        self.assertTrue(actor.runtime.audit.records[-1]["verified"])

    def test_a_window_that_does_not_show_is_not_reported_as_shown(self):
        actor = _actor()
        actor.runtime.ui = FakeUi(works=False)
        self.assertEqual(actor.accept("show the details"), "The details window did not open.")
        self.assertFalse(actor.runtime.audit.records[-1]["verified"])

    def test_without_a_window_it_says_so_and_nothing_counts_as_done(self):
        actor = _actor()
        self.assertEqual(actor.accept("show the details"), orb.NO_WINDOW)
        record = actor.runtime.audit.records[-1]
        self.assertEqual((record["verified"], record["evidence"]), (False, "no Voice OS window in this session"))

    def test_read_only_mode_still_shows_voice_os_own_window(self):
        actor = _actor(read_only=True)
        actor.runtime.ui = FakeUi()
        self.assertTrue(actor.accept("show the details").startswith("The details window is open."))


class PaintTests(unittest.TestCase):
    """The drawing, on a cairo image in memory: no window, no display."""

    def setUp(self) -> None:
        try:
            import cairo

            orb._pango()
        except (ImportError, ValueError) as exc:
            self.skipTest(f"cairo or Pango is not available: {exc}")
        self.cairo = cairo

    def _render(self, view, phase=0.0):
        surface = self.cairo.ImageSurface(self.cairo.FORMAT_ARGB32, *view.size)
        orb.paint_orb(self.cairo.Context(surface), view, phase)
        surface.flush()
        return surface

    @staticmethod
    def _pixel(surface, x, y):
        data = surface.get_data()
        offset = y * surface.get_stride() + x * 4
        blue, green, red, alpha = data[offset], data[offset + 1], data[offset + 2], data[offset + 3]
        return red, green, blue, alpha

    def test_the_circle_has_the_state_colour_and_the_corners_are_clear(self):
        model, _clock = _model()
        model.show("Hands-free", "")
        surface = self._render(model.view())
        red, green, blue, alpha = self._pixel(surface, orb.CIRCLE_X, orb.CIRCLE_Y)
        self.assertEqual(alpha, 255)
        for got, want in zip((red, green, blue), (0xD9, 0x30, 0x25), strict=True):
            self.assertLessEqual(abs(got - want), 2)
        self.assertEqual(self._pixel(surface, 0, 0)[3], 0)
        # The pill itself is nearly opaque behind the text.
        self.assertGreater(self._pixel(surface, 300, 42)[3], 200)

    def test_at_rest_the_orb_is_still_and_while_working_it_pulses(self):
        model, _clock = _model()
        model.show("Done", "")
        still = model.view()
        self.assertEqual(bytes(self._render(still, 0.0).get_data()), bytes(self._render(still, 1.3).get_data()))
        model.show("Working", "")
        moving = model.view()
        self.assertNotEqual(bytes(self._render(moving, 0.0).get_data()),
                            bytes(self._render(moving, math.pi / 2).get_data()))

    def test_the_control_is_drawn_where_it_takes_clicks(self):
        """UI-004: the Stop and Reject boxes are painted in their own colour where orb.control_rect puts them. While
        Voice OS works the box is Stop even when the approval line still shows a question (S1 of review r1: an
        approved action runs before the line is refreshed, and a Reject then would do nothing)."""
        model, _clock = _model()
        question = "I am about to close the window. Say approve or reject."
        for name, state, waiting in (("Stop", "Working", ""), ("Stop", "Working", question),
                                     ("Reject", "Approval", question)):
            with self.subTest(control=name, state=state, waiting=bool(waiting)):
                model.show(state, "Heard: run the tests" if state == "Working" else f"Waiting for you: {question}")
                model.approval(waiting)
                view = model.view()
                self.assertEqual(view.control, name)
                x, y, _width, height = orb.control_rect(view)
                red, green, blue, alpha = self._pixel(self._render(view), x + 4, y + height // 2)
                self.assertEqual(alpha, 255)
                want = orb._rgb(orb.CONTROL_COLORS[name])
                for got, wanted in zip((red, green, blue), want, strict=True):
                    self.assertLessEqual(abs(got - round(wanted * 255)), 2)

    def test_a_red_dot_on_a_lamp_of_another_colour_says_the_microphone_is_on(self):
        from dataclasses import replace

        model, _clock = _model()
        model.show("Approval", "Waiting for you: I am about to click number 2, send. Say approve or reject. "
                               "The microphone is on.")
        model.approval("I am about to click number 2, send. Say approve or reject.")
        waiting = model.view()
        red, green, blue, alpha = self._pixel(self._render(waiting), orb.MIC_X, orb.MIC_Y)
        self.assertEqual(alpha, 255)
        for got, want in zip((red, green, blue), (0xD9, 0x30, 0x25), strict=True):
            self.assertLessEqual(abs(got - want), 2)
        # With the microphone off the same place shows the purple lamp's glow, not red.
        red, green, blue, _alpha = self._pixel(self._render(replace(waiting, microphone=False)), orb.MIC_X, orb.MIC_Y)
        self.assertGreater(abs(red - 0xD9) + abs(green - 0x30) + abs(blue - 0x25), 60)
        # A red lamp already says it: nothing is added.
        model.approval("none")
        model.show("Hands-free", "Listening for “AIOS” or “computer”, then a command. The microphone is on.")
        listening = model.view()
        self.assertTrue(listening.microphone)
        self.assertEqual(bytes(self._render(listening).get_data()),
                         bytes(self._render(replace(listening, microphone=False)).get_data()))

    def test_badges_are_drawn_and_the_rest_stays_transparent(self):
        surface = self.cairo.ImageSurface(self.cairo.FORMAT_ARGB32, 200, 100)
        placed = badge_rects([(7, 50, 40)], (200, 100))
        orb.paint_badges(self.cairo.Context(surface), placed)
        surface.flush()
        _number, (left, top, width, height) = placed[0]
        red, green, _blue, alpha = self._pixel(surface, left + 2, top + height // 2)
        self.assertEqual(alpha, 255)
        self.assertGreater(red, 200)
        self.assertGreater(green, 150)
        self.assertEqual(self._pixel(surface, 150, 90)[3], 0)


if __name__ == "__main__":
    unittest.main()


class ScreenContextTests(unittest.TestCase):
    """The Screen line and the orb's second line come from voice_os.context, read from window titles only."""

    def test_the_window_reads_where_you_are_with_the_context_line(self):
        import inspect

        from tests.test_context import Desk
        from voice_os import panel

        self.assertIs(inspect.signature(panel.Panel.__init__).parameters["context_line"].default, panel.screen_context)
        desk = Desk()
        desk.add("code Code", "● parse.py - OS - Visual Studio Code")
        line = panel.screen_context(desk)
        self.assertEqual(line, "Screen: VS Code · OS · parse.py ●")
        self.assertEqual(desk.touched, [])
        model, _clock = _model()
        model.context(line)
        self.assertEqual(model.context_text, "VS Code · OS · parse.py ●")
        self.assertEqual(panel.screen_context(Desk()), "Screen: Nothing in front")
