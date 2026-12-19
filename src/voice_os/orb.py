"""The orb: a small floating shape that shows what Voice OS heard and answered, in place of the big window.

Ahmad asked on 2026-11-01 for "simple, like Siri": no window taking half the screen, a small shape that travels
with him through pages and replies directly. The orb is a dark pill about 380x84 pixels at the bottom centre of
the window in front, 16 pixels above that window's bottom edge, kept inside the screen's work area (the area the
panels leave free). While a reply, a question or an approval is showing it grows upward to about 380x190. Its
circle has the colour of the big window's lamp (red while Voice OS listens) and pulses only while Voice OS
listens, speaks or works; otherwise it is still and nothing is redrawn. Hands-free keeps the microphone on under
lamps of other colours too (an approval waiting, an answer shown for a few seconds), so then a red dot on the
circle says the microphone is on: the listening indicator is always visible (AGENTS.md).

The orb never takes the keyboard: it is a notification-type window that refuses focus, so the window in use keeps
it, which dictation and every "window in use" check rely on. Its title is exactly "Layla"
(voice_os.dictation.PANEL_TITLE; "Voice OS" before 2026-11-10), which every window search skips. Left click turns listening on or off, right
click shows or hides the details window (the big window, now hidden at start unless state/settings.json says
"ui": "window"). While Voice OS works, the orb lets clicks through except on its Stop control (its input shape is
only that box), and for each pointer action of Voice OS's own it steps aside (OrbWindow.aside: no input shape at all
until the action is over), so a click that Voice OS itself makes on the window under the orb lands on that window,
under the box too (review r1 S2 of batch stop-anywhere). A click from xdotool's virtual pointer never toggles the orb
or presses its control. Its one control (detailed-b UI-004) is Stop while Voice OS works and Reject while an approval
or a question waits and nothing works; there is no Approve control.

The same module draws the numbers of "show numbers" (voice_os.hints) as small badges in a click-through window over
the window in use, and holds the spoken commands for the details window ("show the details", "hide the details").

What is shown and where (OrbModel, orb_rect, pill_spans, badge_rects) is plain Python, tested in tests/test_orb.py;
the GTK classes only draw it. GTK is imported inside functions, so loading this module (a capability pack, see
voice_os.packs) costs nothing in the command line and the tests.
"""

from __future__ import annotations

import math
import textwrap
import threading
import time
import warnings
from collections.abc import Callable, Collection, Iterable, Iterator, Mapping
from contextlib import contextmanager
from dataclasses import dataclass
from typing import Any, TypeVar

from voice_os.dictation import PANEL_TITLE
from voice_os.presence import SLEEP_TITLE
from voice_os.packs import Match, Pack, PackCapability

Rect = tuple[int, int, int, int]
T = TypeVar("T")

# The lamp colour of each state; the details window uses the same table (voice_os.panel).
COLORS = {
    "Idle": "#9aa0a6",
    "Listening": "#d93025",
    # Hands-free keeps the microphone on, so its lamp is red too.
    "Hands-free": "#d93025",
    "Working": "#e37400",
    "Speaking": "#1a73e8",
    "Paused": "#e37400",
    # Asleep (voice_os.presence): a calm slate; only "Hey Layla" is listened for.
    "Sleeping": "#5c6bc0",
    # After an action, for a few seconds: what its audit records say happened.
    "Done": "#188038",
    "Failed": "#b3261e",
    "Refused": "#b3261e",
    "Stopped": "#e37400",
    "Unconfirmed": "#e37400",
    "Approval": "#a142f4",
}
# The orb's first line when nothing more specific is showing.
TITLES = {
    "Idle": "Microphone off · click to listen",
    "Listening": "Listening…",
    "Hands-free": "Say “Layla” or a simple command",
    "Working": "Working…",
    "Speaking": "Speaking",
    "Paused": "Paused · microphone off",
    "Sleeping": "Sleeping · microphone off",
    "Done": "Done",
    "Failed": "That did not work",
    "Refused": "Refused",
    "Stopped": "Stopped",
    "Unconfirmed": "Not confirmed",
    "Approval": "Waiting for your approval",
}
# A question waits in the same place as an approval (voice_os.ptt.Actor.about_line: "I asked: …").
QUESTION_TITLE = "Waiting for your answer"
PAUSED_LISTENING = "Paused · say “Layla, resume”"
# The circle pulses only in these; at rest the orb is still and costs no drawing.
ANIMATED = frozenset({"Listening", "Speaking", "Working"})

COMPACT = (380, 84)
EXPANDED = (380, 190)
# Above the bottom edge of the window in front.
MARGIN = 16
# How long a reply keeps the orb open, how long the heard words stay its first line, and how long a question waits.
REPLY_SECONDS = 10.0
HEARD_SECONDS = 12.0
QUESTION_SECONDS = 60.0
# Characters per line at the orb's width (282 pixels of 10-point Sans); Pango still ellipsizes what overflows.
LINE_CHARS = 44
TITLE_CHARS = 40
BODY_LINES = 6
# Sentences the details window adds to every state line. The orb leaves them out of its text: its red lamp, or the
# red dot on a lamp of another colour (OrbView.microphone), says the microphone is on.
_MICROPHONE = (" The microphone is on.", " The microphone is off.")
# The lamp states in which the microphone is on whatever the line says.
_LISTENING = frozenset({"Listening", "Hands-free"})

# Where things are drawn inside the pill, in pixels.
CIRCLE_X = 42
CIRCLE_Y = 42
CIRCLE_RADIUS = 15
# The red dot that says the microphone is on while the lamp has another colour: on the circle's upper right.
MIC_X = CIRCLE_X + 12
MIC_Y = CIRCLE_Y - 12
MIC_RADIUS = 5
TEXT_X = 80
TEXT_RIGHT = 18
# The orb's one control (detailed-b UI-004), at its top right: Stop while Voice OS works, Reject while an approval or
# a question waits. There is no Approve control: approving stays spoken or typed.
CONTROL_WIDTH = 64
CONTROL_HEIGHT = 26
CONTROL_TOP = 13
CONTROL_COLORS = {"Stop": "#b3261e", "Reject": "#5f6368"}
BACKGROUND = (0.063, 0.067, 0.078)
# The follow timer of the panel, and one animation frame (about 30 a second).
FOLLOW_MS = 700
FRAME_MS = 33
# One pulse of the circle, in seconds.
PULSE_SECONDS = 1.2

# Number badges of "show numbers": height, padding and one digit's width at 9-point bold Sans.
BADGE_HEIGHT = 18
BADGE_PAD = 8
BADGE_DIGIT = 7
BADGE_COLOR = (1.0, 0.82, 0.25)
BADGE_INK = (0.08, 0.06, 0.05)

UI_KEY = "ui"


def ui_mode(settings: Mapping[str, object]) -> str:
    """How Voice OS starts: "orb" (the default) shows only the orb; "window" opens the details window as well."""
    return "window" if settings.get(UI_KEY) == "window" else "orb"


def clip(text: str, limit: int) -> str:
    """One line of at most ``limit`` characters, cut after a whole word where it can be, with an ellipsis."""
    words = " ".join(text.split())
    if len(words) <= limit:
        return words
    cut = words[: max(0, limit - 1)]
    space = cut.rfind(" ")
    if space > limit // 2:
        cut = cut[:space]
    return cut.rstrip() + "…"


def wrap(text: str, lines: int, width: int = LINE_CHARS) -> tuple[str, ...]:
    """At most ``lines`` lines of ``width`` characters; the last one ends in an ellipsis when text is left over."""
    words = " ".join(text.split())
    if not words or lines < 1:
        return ()
    found = textwrap.wrap(words, width, break_long_words=True, break_on_hyphens=False)
    if len(found) <= lines:
        return tuple(found)
    kept = found[:lines]
    # With the next line's words added the last line always overflows, so clip() ends it with the ellipsis.
    kept[-1] = clip(f"{kept[-1]} {found[lines]}", width)
    return tuple(kept)


def _short(detail: str) -> str:
    for sentence in _MICROPHONE:
        detail = detail.replace(sentence, "")
    return detail.strip()


@dataclass(frozen=True)
class OrbView:
    """One drawing of the orb: what OrbWindow paints, compared with the last one so nothing is redrawn for nothing."""

    color: str
    title: str
    body: tuple[str, ...]
    expanded: bool
    animated: bool
    size: tuple[int, int]
    # The microphone is on (a red lamp, or a red dot on a lamp of another colour).
    microphone: bool = False
    # The control a real click reaches (control_rect): "Stop", "Reject" or "" (none).
    control: str = ""


@dataclass
class OrbModel:
    """What the orb shows. The panel feeds it the same updates as the details window; view() decides the drawing."""

    clock: Callable[[], float] = time.monotonic
    state: str = "Idle"
    detail: str = ""
    heard_text: str = ""
    heard_at: float = -math.inf
    reply_text: str = ""
    reply_at: float = -math.inf
    progress_text: str = ""
    approval_text: str = ""
    context_text: str = ""
    microphone: bool = False

    def show(self, state: str, detail: str) -> None:
        """The lamp state and its line, as the details window shows them."""
        self.state = state
        self.detail = " ".join(detail.split())
        # The details window's line ends by saying whether the microphone is on (panel._resting); hands-free keeps it
        # on while an approval waits and after an answer, when the lamp is purple, green or orange.
        self.microphone = state in _LISTENING or self.detail.endswith(_MICROPHONE[0].strip())
        if state != "Working":
            # "Step 2 of 5" belongs to the work in progress only.
            self.progress_text = ""

    def heard(self, text: str) -> None:
        clean = " ".join(text.split())
        if clean and clean != "nothing":
            self.heard_text = clean
            self.heard_at = self.clock()

    def reply(self, text: str) -> None:
        clean = " ".join(text.split())
        if clean:
            self.reply_text = clean
            self.reply_at = self.clock()

    def progress(self, text: str) -> None:
        """A plan's progress, such as "Step 2 of 5: open firefox."; "" when no plan runs."""
        self.progress_text = " ".join(text.split())

    def approval(self, text: str) -> None:
        """What waits for "approve" or "approve submit"; "" or "none" when nothing waits."""
        clean = " ".join(text.split())
        self.approval_text = "" if clean.casefold() in {"", "none"} else clean

    def context(self, text: str) -> None:
        """Where you are, from the details window's Screen line ("Screen: Firefox, YouTube.")."""
        clean = " ".join(text.split())
        self.context_text = clean.removeprefix("Screen:").strip().rstrip(".")

    def color(self) -> str:
        return COLORS.get(self.state, COLORS["Idle"])

    def animated(self) -> bool:
        return self.state in ANIMATED

    def view(self) -> OrbView:
        now = self.clock()
        heard = self.heard_text if now - self.heard_at <= HEARD_SECONDS else ""
        # Only a reply to the last thing heard is shown; an older one is out of date once you speak again.
        replied = self.reply_text if self.reply_text and self.reply_at >= self.heard_at else ""
        recent = bool(replied) and now - self.reply_at <= REPLY_SECONDS
        question = replied.endswith("?") and now - self.reply_at <= QUESTION_SECONDS
        said = f"“{heard}”" if heard else ""
        # Paused in hands-free still listens for "Layla, resume", and the orb says so.
        resting = (PAUSED_LISTENING if self.state == "Paused" and self.microphone
                   else SLEEP_TITLE if self.state == "Sleeping" and self.microphone
                   else TITLES.get(self.state, self.state))
        if self.approval_text:
            asked = self.approval_text.startswith("I asked:")
            title, body, expanded = QUESTION_TITLE if asked else TITLES["Approval"], self.approval_text, True
        elif self.state == "Listening":
            title, body, expanded = TITLES["Listening"], self.context_text, False
        elif self.state == "Working":
            detail = "" if self.detail.startswith("Heard:") else _short(self.detail)
            title, body, expanded = said or TITLES["Working"], self.progress_text or detail or self.context_text, False
        elif question or recent:
            title, body, expanded = said or resting, replied, True
        else:
            title, body, expanded = resting, self.context_text or _short(self.detail), False
        return OrbView(
            color=self.color(),
            title=clip(title, TITLE_CHARS),
            body=wrap(body, BODY_LINES if expanded else 1),
            expanded=expanded,
            animated=self.animated(),
            size=EXPANDED if expanded else COMPACT,
            microphone=self.microphone,
            # Working wins: an approved action runs before the approval line is refreshed, and a Reject then would do
            # nothing (the window's worker is busy); Stop also drops what waits (S1 of review r1).
            control="Stop" if self.state == "Working" else ("Reject" if self.approval_text else ""),
        )


def step_line(position: int, phrases: list[str]) -> str:
    """The orb's progress line for a plan: "Step 2 of 5: search the web for robots."; "" past its end."""
    if not 0 <= position < len(phrases):
        return ""
    return f"Step {position + 1} of {len(phrases)}: {phrases[position].strip().rstrip('.')}."


def control_rect(view: OrbView) -> Rect | None:
    """Where the orb's control is drawn and takes clicks, inside the pill at its top right; None when it has none."""
    if not view.control:
        return None
    return view.size[0] - TEXT_RIGHT - CONTROL_WIDTH, CONTROL_TOP, CONTROL_WIDTH, CONTROL_HEIGHT


def _inside(rect: Rect, x: float, y: float) -> bool:
    left, top, width, height = rect
    return left <= x < left + width and top <= y < top + height


def orb_rect(area: Rect, window: Rect | None, size: tuple[int, int], margin: int = MARGIN) -> Rect:
    """Where the orb goes: centred under ``window``, ``margin`` above its bottom edge, kept inside ``area``.

    ``area`` is the work area of the screen the window is on; with no window the orb sits at the bottom centre of
    that area. A window smaller than the orb, or partly off the screen, still gets an orb fully on the screen.
    """
    left, top, area_width, area_height = area
    width, height = min(size[0], area_width), min(size[1], area_height)
    if window is None or window[2] <= 0 or window[3] <= 0:
        x = left + (area_width - width) // 2
        y = top + area_height - height - margin
    else:
        window_x, window_y, window_width, window_height = window
        x = window_x + (window_width - width) // 2
        y = window_y + window_height - height - margin
    x = max(left, min(x, left + area_width - width))
    y = max(top, min(y, top + area_height - height))
    return x, y, width, height


def pill_spans(width: int, height: int, radius: float) -> list[Rect]:
    """The rounded rectangle as rows of pixels, rows with the same span merged: the orb window's shape.

    Each row reaches one pixel past the curve, so the anti-aliased edge drawn inside it is never cut off.
    """
    radius = max(0.0, min(radius, width / 2, height / 2))
    spans: list[Rect] = []
    for row in range(height):
        middle = row + 0.5
        if middle < radius:
            rise = radius - middle
        elif middle > height - radius:
            rise = middle - (height - radius)
        else:
            rise = 0.0
        inset = radius - math.sqrt(max(0.0, radius * radius - rise * rise)) if rise > 0 else 0.0
        left = max(0, math.floor(inset) - 1)
        span = width - 2 * left
        if spans and spans[-1][0] == left and spans[-1][2] == span and spans[-1][1] + spans[-1][3] == row:
            first = spans[-1]
            spans[-1] = (first[0], first[1], first[2], first[3] + 1)
        else:
            spans.append((left, row, span, 1))
    return spans


def badge_rects(hints: Iterable[tuple[int, int, int]], bounds: tuple[int, int]) -> list[tuple[int, Rect]]:
    """Each number's badge inside the window: over the top-left corner of its label, as Vimium places its hints.

    ``hints`` are (number, x, y) with x, y the label's top-left corner in the window; ``bounds`` is the window's
    size. A badge never leaves the window.
    """
    width_max, height_max = bounds
    placed: list[tuple[int, Rect]] = []
    for number, x, y in hints:
        width = max(BADGE_HEIGHT, BADGE_PAD + BADGE_DIGIT * len(str(number)))
        left = min(max(0, x - 6), max(0, width_max - width))
        top = min(max(0, y - 8), max(0, height_max - BADGE_HEIGHT))
        placed.append((number, (left, top, width, BADGE_HEIGHT)))
    return placed


# Drawing. ``cr`` is a cairo context: a window's in GTK, an image surface's in the tests.


def _rgb(color: str) -> tuple[float, float, float]:
    value = color.lstrip("#")
    return int(value[0:2], 16) / 255, int(value[2:4], 16) / 255, int(value[4:6], 16) / 255


def _rounded(cr: Any, x: float, y: float, width: float, height: float, radius: float) -> None:
    radius = max(0.0, min(radius, width / 2, height / 2))
    cr.new_sub_path()
    cr.arc(x + width - radius, y + radius, radius, -math.pi / 2, 0)
    cr.arc(x + width - radius, y + height - radius, radius, 0, math.pi / 2)
    cr.arc(x + radius, y + height - radius, radius, math.pi / 2, math.pi)
    cr.arc(x + radius, y + radius, radius, math.pi, 3 * math.pi / 2)
    cr.close_path()


def _pango() -> tuple[Any, Any]:
    import gi

    gi.require_version("Pango", "1.0")
    gi.require_version("PangoCairo", "1.0")
    from gi.repository import Pango, PangoCairo

    return Pango, PangoCairo


def _write(cr: Any, text: str, font: str, x: float, y: float, width: int, color: tuple[float, float, float],
           centred: bool = False) -> None:
    """One line of text, ellipsized at ``width`` pixels (centred in them when ``centred``)."""
    pango, pango_cairo = _pango()
    layout = pango_cairo.create_layout(cr)
    layout.set_font_description(pango.FontDescription.from_string(font))
    layout.set_width(max(1, width) * pango.SCALE)
    layout.set_ellipsize(pango.EllipsizeMode.END)
    if centred:
        layout.set_alignment(pango.Alignment.CENTER)
    layout.set_text(text, -1)
    cr.set_source_rgb(*color)
    cr.move_to(x, y)
    pango_cairo.show_layout(cr, layout)


def _clear(cr: Any) -> None:
    import cairo

    cr.set_operator(cairo.OPERATOR_SOURCE)
    cr.set_source_rgba(0, 0, 0, 0)
    cr.paint()
    cr.set_operator(cairo.OPERATOR_OVER)


def paint_orb(cr: Any, view: OrbView, phase: float = 0.0) -> None:
    """The pill, the circle in the state's colour (pulsing by ``phase`` when animated) and the text lines."""
    width, height = view.size
    cr.save()
    _clear(cr)
    _rounded(cr, 0.5, 0.5, width - 1, height - 1, height / 2 if not view.expanded else 26)
    cr.set_source_rgba(*BACKGROUND, 0.94)
    cr.fill_preserve()
    cr.set_source_rgba(1, 1, 1, 0.12)
    cr.set_line_width(1)
    cr.stroke()
    red, green, blue = _rgb(view.color)
    pulse = (math.sin(phase) + 1) / 2 if view.animated else 0.0
    cr.set_source_rgba(red, green, blue, 0.22 + 0.18 * (1 - pulse))
    cr.arc(CIRCLE_X, CIRCLE_Y, CIRCLE_RADIUS + 4 + 6 * pulse, 0, 2 * math.pi)
    cr.fill()
    cr.set_source_rgb(red, green, blue)
    cr.arc(CIRCLE_X, CIRCLE_Y, CIRCLE_RADIUS + 1.5 * pulse, 0, 2 * math.pi)
    cr.fill()
    if view.microphone and view.color != COLORS["Listening"]:
        # The microphone is on under a lamp of another colour: a red dot, ringed in the pill's colour, says so.
        cr.set_source_rgb(*BACKGROUND)
        cr.arc(MIC_X, MIC_Y, MIC_RADIUS + 2, 0, 2 * math.pi)
        cr.fill()
        cr.set_source_rgb(*_rgb(COLORS["Listening"]))
        cr.arc(MIC_X, MIC_Y, MIC_RADIUS, 0, 2 * math.pi)
        cr.fill()
    text_width = width - TEXT_X - TEXT_RIGHT
    title_width = text_width
    box = control_rect(view)
    if box is not None:
        # Stop or Reject (UI-004): a filled box with its word; the title gives way to it.
        left, top, box_width, box_height = box
        _rounded(cr, left, top, box_width, box_height, 8)
        cr.set_source_rgb(*_rgb(CONTROL_COLORS[view.control]))
        cr.fill()
        _write(cr, view.control, "Sans Bold 10", left, top + 5, box_width, (1.0, 1.0, 1.0), centred=True)
        title_width = left - TEXT_X - 8
    _write(cr, view.title, "Sans Bold 11", TEXT_X, 18, title_width, (0.96, 0.95, 0.94))
    for number, line in enumerate(view.body):
        _write(cr, line, "Sans 10", TEXT_X, 45 + 20 * number, text_width, (0.77, 0.76, 0.79))
    cr.restore()


def paint_badges(cr: Any, placed: list[tuple[int, Rect]]) -> None:
    """Yellow rounded badges with dark numbers; everything else stays transparent."""
    pango, pango_cairo = _pango()
    cr.save()
    _clear(cr)
    for number, (x, y, width, height) in placed:
        _rounded(cr, x + 0.5, y + 0.5, width - 1, height - 1, 5)
        cr.set_source_rgb(*BADGE_COLOR)
        cr.fill_preserve()
        cr.set_source_rgba(*BADGE_INK, 0.7)
        cr.set_line_width(1)
        cr.stroke()
        layout = pango_cairo.create_layout(cr)
        layout.set_font_description(pango.FontDescription.from_string("Sans Bold 9"))
        layout.set_text(str(number), -1)
        text_width, text_height = layout.get_pixel_size()
        cr.set_source_rgb(*BADGE_INK)
        cr.move_to(x + (width - text_width) / 2, y + (height - text_height) / 2)
        pango_cairo.show_layout(cr, layout)
    cr.restore()


# The windows. Built only by the panel, on the GTK thread; never in tests.


@dataclass(frozen=True)
class Front:
    """The window in front as the orb follows it: its X id, its frame on the screen, the work area around it."""

    xid: int
    frame: Rect
    area: Rect
    ours: bool


def numbers_fit(target: int | None, frame: Rect | None, front: Front | None) -> tuple[bool, Rect | None]:
    """Whether numbers drawn over window ``target`` still fit what is in front, and the frame they belong to.

    A Voice OS window in front changes nothing. Another window in front, or this one moved or resized, ends them.
    The first frame seen after the numbers were drawn is the one they belong to.
    """
    if target is None:
        return False, None
    if front is not None and front.ours:
        return True, frame
    if front is None or front.xid != target:
        return False, None
    if frame is None:
        return True, front.frame
    return front.frame == frame, frame


def work_area(gdk: Any, frame: Rect | None = None) -> Rect:
    """The work area (the screen minus panels) of the monitor under ``frame``'s centre, or of the primary one."""
    display = gdk.Display.get_default()
    monitor = None
    if frame is not None:
        monitor = display.get_monitor_at_point(frame[0] + frame[2] // 2, frame[1] + frame[3] // 2)
    if monitor is None:
        monitor = display.get_primary_monitor() or display.get_monitor(0)
    area = monitor.get_workarea()
    return area.x, area.y, area.width, area.height


def front_window(gdk: Any, own: Collection[int]) -> Front | None:
    """The active window (_NET_ACTIVE_WINDOW), read in this process: no xdotool call every 0.7 seconds.

    ``own`` holds the X ids of Voice OS's own windows; when one of them is in front, ``ours`` is True and the orb
    stays where it is.
    """
    screen = gdk.Screen.get_default()
    with warnings.catch_warnings():
        # Deprecated in GTK 3.22 in favour of nothing for X11; it still reads _NET_ACTIVE_WINDOW.
        warnings.simplefilter("ignore")
        window = screen.get_active_window()
    if window is None:
        return None
    try:
        xid = int(window.get_xid())
        extents = window.get_frame_extents()
    except Exception:
        return None
    frame = (extents.x, extents.y, extents.width, extents.height)
    return Front(xid, frame, work_area(gdk, frame), xid in own)


def client_origin(gdk: Any, xid: int, gdk_x11: Any = None) -> tuple[int, int] | None:
    """The screen position of window ``xid``'s own top-left corner, read from the X server; None when it is gone.

    A click by number is ``xdotool mousemove --window <xid> x y``, which translates (x, y) from this corner
    (XTranslateCoordinates from the window to the root), so badges drawn from it sit where those clicks land.
    xdotool's getwindowgeometry is not used for the corner: for a window inside a title-bar frame it adds the
    frame's inset a second time (its X, Y are the corner plus the window's offset in its frame).
    """
    try:
        x11 = gdk_x11
        if x11 is None:
            from gi.repository import GdkX11

            x11 = GdkX11
        window = x11.X11Window.foreign_new_for_display(gdk.Display.get_default(), xid)
        if window is None:
            return None
        found = window.get_origin()
    except Exception:
        return None
    # PyGObject returns (ignored, x, y).
    return int(found[-2]), int(found[-1])


def overlay_rect(rect: Rect, origin: tuple[int, int] | None) -> Rect:
    """The overlay over a window: its size from ``rect`` (desktop.geometry), its corner from the X server when known."""
    x, y, width, height = rect
    return (origin[0], origin[1], width, height) if origin is not None else (x, y, width, height)


def window_xid(widget: Any) -> int | None:
    """The X id of a realized GTK window, or None before it is shown."""
    window = widget.get_window()
    if window is None:
        return None
    try:
        return int(window.get_xid())
    except Exception:
        return None


def on_main(call: Callable[[], T], wait: float = 2.0) -> T | None:
    """Run ``call`` on the GTK thread and return its result; None when it did not run within ``wait`` seconds.

    Capabilities run in worker threads (voice_os.runtime.Runtime._once), and GTK may only be used from its own.
    """
    if threading.current_thread() is threading.main_thread():
        return call()
    from gi.repository import GLib

    box: dict[str, T] = {}
    done = threading.Event()

    def once() -> bool:
        try:
            box["value"] = call()
        finally:
            done.set()
        return False

    GLib.idle_add(once)
    if not done.wait(wait):
        return None
    return box.get("value")


# How long a pointer action of Voice OS's own waits for the orb to step aside (OrbWindow.aside) before it is refused.
ASIDE_WAIT = 1.0


class OrbInTheWay(RuntimeError):
    """The orb could not step aside in time for a pointer action of Voice OS's own: the action is not made, so no click
    the orb's Stop box could have taken is reported as made (review r1 S2 of batch stop-anywhere)."""


class _Aside:
    """One OrbWindow.aside: whether the GTK thread stepped aside for it, or the waiting worker gave up first."""

    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.ready = threading.Event()
        self.done = False
        self.given_up = False


def _region(rects: Iterable[Rect]) -> Any:
    import cairo

    return cairo.Region([cairo.RectangleInt(*rect) for rect in rects])


def _xtest(event: Any) -> bool:
    """True for a click from xdotool's virtual pointer ("Virtual core XTEST pointer"): Voice OS's own clicks."""
    try:
        device = event.get_source_device()
        name = str(device.get_name() or "") if device is not None else ""
    except Exception:
        return False
    return "XTEST" in name.upper()


class OrbWindow:
    """The orb on the screen: paints OrbModel's view, moves under the window in front, never takes focus."""

    def __init__(self, gtk: Any, gdk: Any, model: OrbModel, on_left: Callable[[], None],
                 on_right: Callable[[], None], on_stop: Callable[[], None] | None = None,
                 on_reject: Callable[[], None] | None = None) -> None:
        self._gtk = gtk
        self._gdk = gdk
        self.model = model
        self._on_left = on_left
        self._on_right = on_right
        # The control's own (UI-004): the Stop button's path, and the spoken "reject"'s.
        self._on_control = {"Stop": on_stop, "Reject": on_reject}
        window = gtk.Window(type=gtk.WindowType.TOPLEVEL, title=PANEL_TITLE)
        window.set_decorated(False)
        window.set_resizable(False)
        window.set_keep_above(True)
        window.stick()
        window.set_skip_taskbar_hint(True)
        window.set_skip_pager_hint(True)
        window.set_type_hint(gdk.WindowTypeHint.NOTIFICATION)
        window.set_accept_focus(False)
        window.set_focus_on_map(False)
        window.set_app_paintable(True)
        screen = window.get_screen()
        visual = screen.get_rgba_visual()
        self.composited = visual is not None and bool(screen.is_composited())
        if self.composited:
            window.set_visual(visual)
        window.add_events(gdk.EventMask.BUTTON_PRESS_MASK)
        window.connect("draw", self._draw)
        window.connect("button-press-event", self._press)
        self.window = window
        self._view = model.view()
        self._phase = 0.0
        self._timer = 0
        self._passing = False
        # Pointer actions of Voice OS's own in flight (aside): while any is, the orb takes no click at all.
        self._aside = 0
        self._area: Rect | None = None
        self._frame: Rect | None = None
        self._rect: Rect | None = None
        self._size(self._view.size)
        self._shape()

    def show(self) -> None:
        self.window.show()

    def xid(self) -> int | None:
        return window_xid(self.window)

    def refresh(self) -> None:
        """Draw the model again when its view changed; start or stop the pulse; let clicks through while working,
        except on the Stop control."""
        view = self.model.view()
        if view != self._view:
            resized = view.size != self._view.size
            control = view.control != self._view.control
            self._view = view
            if resized:
                self._size(view.size)
            if resized or control:
                self._shape()
            if resized:
                self._place()
            self.window.queue_draw()
        self._let_through(self.model.state == "Working")
        if view.animated and not self._timer:
            from gi.repository import GLib

            self._timer = GLib.timeout_add(FRAME_MS, self._tick)

    @contextmanager
    def aside(self, wait: float | None = None) -> Iterator[None]:
        """For one pointer action of Voice OS's own (a click, a hover, a wheel turn): until it is over the orb takes no
        click anywhere (an empty input shape, in force at the X server before the action runs), so a click Voice OS
        sends on a point under the Stop box reaches the window there (review r1 S2). From a worker the GTK thread
        steps aside first; if it has not within ``wait`` (ASIDE_WAIT) seconds, OrbInTheWay is raised and the action does
        not run, and the late GTK call then changes nothing."""
        main = threading.current_thread() is threading.main_thread()
        ticket = _Aside()
        if main:
            self._step_aside(ticket)
        else:
            from gi.repository import GLib

            GLib.idle_add(self._step_aside, ticket)
            ticket.ready.wait(ASIDE_WAIT if wait is None else wait)
            with ticket.lock:
                if not ticket.done:
                    ticket.given_up = True
                    raise OrbInTheWay("The orb could not step aside in time, so Voice OS did not click under it.")
        try:
            yield
        finally:
            if main:
                self._step_back()
            else:
                from gi.repository import GLib

                GLib.idle_add(self._step_back)

    def _step_aside(self, ticket: _Aside) -> bool:
        with ticket.lock:
            if ticket.given_up:
                return False
            self._aside += 1
            if self._aside == 1:
                self.window.input_shape_combine_region(_region([]))
                self._sync()
            ticket.done = True
        ticket.ready.set()
        return False

    def _step_back(self) -> bool:
        self._aside = max(0, self._aside - 1)
        if not self._aside:
            self._shape()
        return False

    def _sync(self) -> None:
        """A round trip to the X server, so the new input shape is in force before Voice OS's click is sent."""
        try:
            display = self._gdk.Display.get_default()
            if display is not None:
                display.sync()
        except Exception:
            pass

    def follow(self, front: Front | None, area: Rect) -> None:
        """Go under the window in front; stay put while a Voice OS window is in front."""
        if front is not None and front.ours:
            return
        self._frame = None if front is None else front.frame
        self._area = area if front is None else front.area
        self._place()

    def _place(self) -> None:
        if self._area is None:
            return
        rect = orb_rect(self._area, self._frame, self._view.size)
        if rect != self._rect:
            self._rect = rect
            self.window.move(rect[0], rect[1])

    def _size(self, size: tuple[int, int]) -> None:
        # A window that cannot be resized is as large as its size request (its default size is ignored), and this
        # one has no child to ask for any: the request is the orb's size, and resize() asks the server for it now.
        self.window.set_size_request(*size)
        self.window.resize(*size)

    def _shape(self) -> None:
        width, height = self._view.size
        pill = pill_spans(width, height, height / 2 if not self._view.expanded else 26)
        # The shape keeps a compositor from drawing a shadow around the transparent corners, and without a
        # compositor it is what makes the pill round at all.
        self.window.shape_combine_region(_region(pill))
        # While Voice OS works only its control takes clicks (UI-004); the rest of the orb lets them through. While a
        # pointer action of Voice OS's own is in flight nothing does (aside).
        box = control_rect(self._view)
        taking = ([box] if box is not None else []) if self._passing else pill
        self.window.input_shape_combine_region(_region([] if self._aside else taking))

    def _let_through(self, passing: bool) -> None:
        if passing != self._passing:
            self._passing = passing
            self._shape()

    def _tick(self) -> bool:
        self._phase = (self._phase + 2 * math.pi * FRAME_MS / 1000 / PULSE_SECONDS) % (2 * math.pi)
        self.window.queue_draw()
        if self._view.animated:
            return True
        self._timer = 0
        return False

    def _draw(self, _widget: Any, cr: Any) -> bool:
        paint_orb(cr, self._view, self._phase if self._view.animated else 0.0)
        return True

    def _press(self, _widget: Any, event: Any) -> bool:
        if _xtest(event) or event.type != self._gdk.EventType.BUTTON_PRESS:
            # Voice OS's own clicks, and the extra events of a double click, do nothing.
            return True
        box = control_rect(self._view)
        if event.button == 1 and box is not None and _inside(box, event.x, event.y):
            pressed = self._on_control.get(self._view.control)
            if pressed is not None:
                pressed()
            return True
        if self._passing:
            # While Voice OS works only the control takes clicks.
            return True
        if event.button == 1:
            self._on_left()
        elif event.button == 3:
            self._on_right()
        return True


class HintOverlay:
    """The numbers of "show numbers": badges in a transparent window over the window in use.

    An override-redirect window, so no window manager places it, focuses it or lists it; its input shape is empty,
    so every click passes through to the window under it; its drawn shape is the badges alone, so the rest of the
    window is not there at all, with or without a compositor.
    """

    def __init__(self, gtk: Any, gdk: Any) -> None:
        self._gdk = gdk
        window = gtk.Window(type=gtk.WindowType.POPUP, title=PANEL_TITLE)
        window.set_app_paintable(True)
        window.set_accept_focus(False)
        window.set_focus_on_map(False)
        window.set_keep_above(True)
        window.set_skip_taskbar_hint(True)
        window.set_skip_pager_hint(True)
        screen = window.get_screen()
        visual = screen.get_rgba_visual()
        if visual is not None and screen.is_composited():
            window.set_visual(visual)
        window.connect("draw", self._draw)
        self.window = window
        self.target: int | None = None
        self.frame: Rect | None = None
        self._placed: list[tuple[int, Rect]] = []

    def show(self, rect: Rect, hints: list[tuple[int, int, int]], window: int | None = None) -> bool:
        """Badges for (number, x, y) inside ``rect``, the window's place on the screen; False when none fit.

        With the window's X id given, the corner is read from the X server (client_origin), so each badge sits where
        a click by its number lands.
        """
        x, y, width, height = overlay_rect(rect, client_origin(self._gdk, window) if window is not None else None)
        if width <= 0 or height <= 0 or not hints:
            self.hide()
            return False
        self._placed = badge_rects(hints, (width, height))
        self.window.move(x, y)
        self.window.resize(width, height)
        self.window.input_shape_combine_region(_region([]))
        self.window.shape_combine_region(
            _region((left - 1, top - 1, wide + 2, high + 2) for _number, (left, top, wide, high) in self._placed))
        self.window.show()
        self.window.queue_draw()
        self.target = window
        self.frame = None
        return True

    def hide(self) -> None:
        self.window.hide()
        self.target = None
        self.frame = None
        self._placed = []

    def showing(self) -> bool:
        return bool(self.window.get_visible())

    def xid(self) -> int | None:
        return window_xid(self.window)

    def follow(self, front: Front | None) -> None:
        """Numbers belong to one window: they go when another window comes to the front or this one moves."""
        if self.target is None or not self.window.get_visible():
            return
        keep, self.frame = numbers_fit(self.target, self.frame, front)
        if not keep:
            self.hide()

    def _draw(self, _widget: Any, cr: Any) -> bool:
        paint_badges(cr, self._placed)
        return True


class DetailsHook:
    """runtime.ui in the window: the spoken "show the details" and "hide the details" reach the panel through it."""

    def __init__(self, show: Callable[[], bool], hide: Callable[[], bool], shown: Callable[[], bool]) -> None:
        self._show = show
        self._hide = hide
        self._shown = shown

    def show_details(self) -> bool:
        return bool(on_main(self._show))

    def hide_details(self) -> bool:
        return bool(on_main(self._hide))

    def details_shown(self) -> bool:
        return bool(on_main(self._shown))


class OverlayHook:
    """runtime.overlay in the window: draws and removes the numbers of "show numbers" from a worker thread."""

    def __init__(self, overlay: HintOverlay) -> None:
        self._overlay = overlay

    def show_hints(self, rect: Rect, hints: Iterable[tuple[int, int, int]], window: int | None = None) -> bool:
        listed = list(hints)
        return bool(on_main(lambda: self._overlay.show(rect, listed, window)))

    def hide(self) -> None:
        on_main(self._overlay.hide)

    def showing(self) -> bool:
        """Whether the numbers are drawn. TimeoutError when the GTK thread did not say in time: that is not "no
        numbers", which would give "click number two" its other meaning, the second search result (hints.claim)."""
        shown = on_main(self._overlay.showing)
        if shown is None:
            raise TimeoutError("the Voice OS window did not answer")
        return bool(shown)


# Spoken commands for the details window (a capability pack, voice_os.packs).

NO_WINDOW = "There is no Voice OS window in this session, so there is nothing to show or hide."
# "open the details" is the other half of "close the details": no app or site is called details, and a web search
# for the word (voice_os.webplace) opens nothing anyone meant.
_SHOW_DETAILS = frozenset({
    "show the details", "show details", "show me the details", "show the details window", "show the window",
    "show your window", "show the voice os window", "open the details", "open details", "open the details window",
    "open the voice os window",
})
_HIDE_DETAILS = frozenset({
    "hide the details", "hide details", "hide the details window", "hide the window", "hide your window",
    "hide the voice os window", "close the details", "close the details window",
})


def run_show_details(_arguments: dict[str, str], ctx: Any) -> str:
    ui = getattr(ctx, "ui", None)
    if ui is None:
        return NO_WINDOW
    if not ui.show_details():
        return "The details window did not open."
    return "The details window is open. Say hide the details to go back to the orb."


def verify_show_details(_arguments: dict[str, str], ctx: Any, said: str) -> tuple[bool, str]:
    ui = getattr(ctx, "ui", None)
    if ui is None:
        return False, "no Voice OS window in this session"
    shown = bool(ui.details_shown())
    return shown and said.startswith("The details window is open"), (
        "details window visible" if shown else "details window not visible")


def run_hide_details(_arguments: dict[str, str], ctx: Any) -> str:
    ui = getattr(ctx, "ui", None)
    if ui is None:
        return NO_WINDOW
    if not ui.hide_details():
        return "The details window did not close."
    return "The details window is hidden. The orb stays; say show the details to bring the window back."


def verify_hide_details(_arguments: dict[str, str], ctx: Any, said: str) -> tuple[bool, str]:
    ui = getattr(ctx, "ui", None)
    if ui is None:
        return False, "no Voice OS window in this session"
    shown = bool(ui.details_shown())
    return not shown and said.startswith("The details window is hidden"), (
        "details window not visible" if not shown else "details window still visible")


def match(phrase: str) -> Match:
    if phrase in _SHOW_DETAILS:
        return "show_details", {}
    if phrase in _HIDE_DETAILS:
        return "hide_details", {}
    return None


def _no_arguments(arguments: dict[str, str]) -> bool:
    return arguments == {}


PACK = Pack(
    name="details window",
    capabilities=(
        # Tier 0: only Voice OS's own window changes, so this works in read-only mode too.
        PackCapability(
            name="show_details",
            tier=0,
            arguments=frozenset(),
            run=run_show_details,
            verify=verify_show_details,
            valid=_no_arguments,
            goal=lambda _arguments: "Show the Voice OS details window.",
            timeout_s=5.0,
            idempotent=True,
            verify_level="effect",
            method="speech",
            target_kind="none",
            expects="Voice OS's details window is visible.",
            retry_limit=0,
            effects=frozenset(),
            category="desktop-app-control", rollback="hide_details", reversible="yes",
        ),
        PackCapability(
            name="hide_details",
            tier=0,
            arguments=frozenset(),
            run=run_hide_details,
            verify=verify_hide_details,
            valid=_no_arguments,
            goal=lambda _arguments: "Hide the Voice OS details window; the orb stays.",
            timeout_s=5.0,
            idempotent=True,
            verify_level="effect",
            method="speech",
            target_kind="none",
            expects="Voice OS's details window is hidden.",
            retry_limit=0,
            effects=frozenset(),
            category="desktop-app-control", rollback="show_details", reversible="yes",
        ),
    ),
    match=match,
    phrases=lambda: ("show the details", "hide the details"),
)
