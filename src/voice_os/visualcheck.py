"""Visual action verification: after an action on a window, did it visibly change, stay the same, or go away?

A capability that acts on a window (a click, a key, a menu) takes the window's Signature just before acting, with the
pointer already in place so a hover colour is part of "before", and judges later signatures against it. A signature
is what a person would notice: the window's title, which window is in front, whether the window is still shown, and
a 32x32 grey picture of it (voice_os.desktop.Desktop.thumbnail). The verdict is one of three:

- changed: the title changed, another window came to the front, or at least 3 of the picture's 1024 pixels moved by
  more than 24 grey levels (a blinking caret moves fewer, by less). This is change detection by thresholded
  differencing of two frames (R. J. Radke, S. Andra, O. Al-Kofahi, B. Roysam, "Image change detection algorithms:
  a systematic survey", IEEE Transactions on Image Processing 14(3):294-307, 2005), on a very small frame;
- unchanged: none of that, also when an observation failed: an unreadable title, no window in front or no picture
  is no evidence of a change (the reviewed click-safety rule of 2026-10-31);
- window gone: the window was shown before and is not now (closed, minimized, or moved off this workspace).

What a verdict proves is the capability's to decide. A click counts only when the window changed; a window that went
away proves nothing about what the click did (voice_os.clicks). Nothing here is logged, and the picture is kept only
in memory.
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Any

CHANGED, UNCHANGED, GONE = "changed", "unchanged", "window gone"
# Grey levels out of 255. A blinking caret moves a 32x32 thumbnail by well under this.
PIXEL_STEP = 24
PIXELS_CHANGED = 3
POLL_SECONDS = 0.25


@dataclass(frozen=True)
class Signature:
    """What an action is judged against: the window's title, the id of the window in front, a small grey picture of
    the window, and whether the window was shown (None when that was not read). A failed reading is empty, never
    guessed."""

    title: str
    active: int | None
    picture: bytes
    shown: bool | None = None


@dataclass(frozen=True)
class Verdict:
    """CHANGED, UNCHANGED or GONE, and why the window counts as changed or gone ("" when unchanged)."""

    kind: str
    reason: str = ""

    def __post_init__(self) -> None:
        if self.kind not in {CHANGED, UNCHANGED, GONE}:
            raise ValueError(f"unknown verdict {self.kind!r}")


def take(desktop: Any, wid: int) -> Signature:
    """The signature of window ``wid`` now."""
    try:
        title = str(desktop.title(wid) or "")
    except Exception:
        title = ""
    try:
        active = desktop.active_window()
    except Exception:
        active = None
    try:
        picture = bytes(desktop.thumbnail(wid) or b"")
    except Exception:
        picture = b""
    try:
        shown: bool | None = bool(desktop.viewable(wid))
    except Exception:
        shown = None
    return Signature(title, getattr(active, "id", None), picture, shown)


def difference(before: Signature, after: Signature) -> str:
    """Why the window counts as changed, or "" when it does not. Whether it is still shown is not read here: judge()
    tells a window that went away from one that changed."""
    # Failed observations use None/empty strings. Losing that evidence is not
    # proof of a successful click, especially when a window disappears.
    if before.active is None or after.active is None:
        return ""
    if before.title and after.title and after.title != before.title:
        return "title changed"
    if after.active != before.active:
        return "another window came to the front"
    if before.picture and len(after.picture) == len(before.picture):
        moved = sum(1 for old, new in zip(before.picture, after.picture, strict=True) if abs(old - new) > PIXEL_STEP)
        if moved >= PIXELS_CHANGED:
            return f"{moved} of {len(before.picture)} thumbnail pixels changed"
    return ""


def judge(before: Signature, after: Signature) -> Verdict:
    """GONE when the window was shown and is not now; else CHANGED with difference()'s reason, or UNCHANGED."""
    if before.shown is True and after.shown is False:
        return Verdict(GONE, "the window is no longer shown")
    reason = difference(before, after)
    return Verdict(CHANGED, reason) if reason else Verdict(UNCHANGED)


def wait_for_change(desktop: Any, wid: int, before: Signature, deadline: float, cancel: Any,
                    poll: float = POLL_SECONDS) -> Verdict:
    """Look at window ``wid`` again every ``poll`` seconds until it changed or went away, or until ``deadline`` (a
    time.monotonic() value) passed: UNCHANGED then. ``cancel`` (voice_os.cancel.CancelToken) is checked before and
    after every look, so a Stop ends the wait without another observation and never returns a verdict."""
    verdict = Verdict(UNCHANGED)
    while verdict.kind == UNCHANGED and time.monotonic() < deadline:
        cancel.check()
        time.sleep(poll)
        cancel.check()
        verdict = judge(before, take(desktop, wid))
        cancel.check()
    cancel.check()
    return verdict
