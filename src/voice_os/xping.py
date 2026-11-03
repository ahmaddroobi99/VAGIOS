"""_NET_WM_PING: whether the program behind a window still answers, asked the way a window manager asks (EWMH).

Voice OS runs this file as a process of its own (voice_os.procctl.ping_windows: ``python -I xping.py SECONDS
WINDOW...``), so its X connection and its error handler never meet the GTK of the Voice OS window. It opens its own
connection to the display, sends a ping to each window that lists _NET_WM_PING in WM_PROTOCOLS, and waits up to
SECONDS for the answers, which the window's program sends to the root window. It prints one line per window:

    <window> <milliseconds>   the program answered
    <window> silent           it did not answer in time: its main loop is busy or stuck
    <window> cannot           the window is gone or does not take part in the protocol

and nothing when there is no display or no libX11. A ping changes nothing: it is the question a window manager
asks before it offers to end a program that hangs. Standard library only (ctypes and the system's libX11), so no
package is installed for it.
"""

from __future__ import annotations

import ctypes
import ctypes.util
import select
import sys
import time
from typing import Any

# From X11/X.h.
CLIENT_MESSAGE = 33
SUBSTRUCTURE_NOTIFY = 1 << 19
NO_EVENT_MASK = 0
# Windows asked at most, and the longest wait.
MOST_WINDOWS = 16
MOST_SECONDS = 10.0


class ClientMessage(ctypes.Structure):
    """XClientMessageEvent (X11/Xlib.h)."""

    _fields_ = [
        ("type", ctypes.c_int),
        ("serial", ctypes.c_ulong),
        ("send_event", ctypes.c_int),
        ("display", ctypes.c_void_p),
        ("window", ctypes.c_ulong),
        ("message_type", ctypes.c_ulong),
        ("format", ctypes.c_int),
        ("data", ctypes.c_long * 5),
    ]


class Event(ctypes.Union):
    """XEvent: every event fits in its 24 longs."""

    _fields_ = [("type", ctypes.c_int), ("xclient", ClientMessage), ("pad", ctypes.c_long * 24)]


class ErrorEvent(ctypes.Structure):
    """XErrorEvent (X11/Xlib.h)."""

    _fields_ = [
        ("type", ctypes.c_int),
        ("display", ctypes.c_void_p),
        ("resourceid", ctypes.c_ulong),
        ("serial", ctypes.c_ulong),
        ("error_code", ctypes.c_ubyte),
        ("request_code", ctypes.c_ubyte),
        ("minor_code", ctypes.c_ubyte),
    ]


ERROR_HANDLER = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.c_void_p, ctypes.POINTER(ErrorEvent))


def _xlib() -> Any:
    """libX11 with the signatures used here, or None."""
    name = ctypes.util.find_library("X11")
    if not name:
        return None
    try:
        x = ctypes.CDLL(name)
    except OSError:
        return None
    display, window, atom = ctypes.c_void_p, ctypes.c_ulong, ctypes.c_ulong
    x.XSetErrorHandler.restype = ctypes.c_void_p
    x.XSetErrorHandler.argtypes = [ERROR_HANDLER]
    x.XOpenDisplay.restype = display
    x.XOpenDisplay.argtypes = [ctypes.c_char_p]
    x.XCloseDisplay.argtypes = [display]
    x.XDefaultRootWindow.restype = window
    x.XDefaultRootWindow.argtypes = [display]
    x.XInternAtom.restype = atom
    x.XInternAtom.argtypes = [display, ctypes.c_char_p, ctypes.c_int]
    x.XGetWMProtocols.restype = ctypes.c_int
    x.XGetWMProtocols.argtypes = [display, window, ctypes.POINTER(ctypes.POINTER(atom)), ctypes.POINTER(ctypes.c_int)]
    x.XFree.argtypes = [ctypes.c_void_p]
    x.XSelectInput.argtypes = [display, window, ctypes.c_long]
    x.XSendEvent.restype = ctypes.c_int
    x.XSendEvent.argtypes = [display, window, ctypes.c_int, ctypes.c_long, ctypes.POINTER(Event)]
    x.XSync.argtypes = [display, ctypes.c_int]
    x.XPending.argtypes = [display]
    x.XNextEvent.argtypes = [display, ctypes.POINTER(Event)]
    x.XConnectionNumber.argtypes = [display]
    return x


def _takes_ping(x: Any, display: int, window: int, ping: int) -> bool:
    listed = ctypes.POINTER(ctypes.c_ulong)()
    count = ctypes.c_int(0)
    if not x.XGetWMProtocols(display, window, ctypes.byref(listed), ctypes.byref(count)):
        return False
    try:
        return any(listed[index] == ping for index in range(count.value))
    finally:
        if listed:
            x.XFree(listed)


def ping(windows: list[int], seconds: float) -> dict[int, int | str]:
    """Each window's answer: milliseconds, "silent" or "cannot"; {} when the display cannot be reached."""
    x = _xlib()
    if x is None:
        return {}
    failed: set[int] = set()

    def on_error(_display: int, error: Any) -> int:
        # BadWindow and the like: the window went away. Recorded, never fatal (Xlib's own handler exits).
        failed.add(int(error.contents.resourceid))
        return 0

    handler = ERROR_HANDLER(on_error)
    x.XSetErrorHandler(handler)
    display = x.XOpenDisplay(None)
    if not display:
        return {}
    answers: dict[int, int | str] = {}
    try:
        root = x.XDefaultRootWindow(display)
        protocols = x.XInternAtom(display, b"WM_PROTOCOLS", 0)
        ping_atom = x.XInternAtom(display, b"_NET_WM_PING", 0)
        # Answers go to the root window: listen there before asking. Never 0 (CurrentTime), which xfwm4 refuses.
        x.XSelectInput(display, root, SUBSTRUCTURE_NOTIFY)
        stamp = (int(time.time() * 1000) & 0x7FFFFFFF) or 1
        asked: dict[int, float] = {}
        for window in windows[:MOST_WINDOWS]:
            if window <= 0 or not _takes_ping(x, display, window, ping_atom) or window in failed:
                answers[window] = "cannot"
                continue
            event = Event()
            event.xclient.type = CLIENT_MESSAGE
            event.xclient.window = window
            event.xclient.message_type = protocols
            event.xclient.format = 32
            event.xclient.data[0] = ping_atom
            event.xclient.data[1] = stamp
            event.xclient.data[2] = window
            # No event mask: the event goes to the program that made the window, as the window manager's does.
            x.XSendEvent(display, window, 0, NO_EVENT_MASK, ctypes.byref(event))
            asked[window] = time.monotonic()
        x.XSync(display, 0)
        for window in [window for window in asked if window in failed]:
            answers[window] = "cannot"
            del asked[window]
        reply = Event()
        connection = x.XConnectionNumber(display)
        deadline = time.monotonic() + min(max(seconds, 0.0), MOST_SECONDS)
        while asked:
            while asked and x.XPending(display):
                x.XNextEvent(display, ctypes.byref(reply))
                message = reply.xclient
                if (reply.type != CLIENT_MESSAGE or message.message_type != protocols or message.format != 32
                        or message.data[0] & 0xFFFFFFFF != ping_atom or message.data[1] & 0xFFFFFFFF != stamp):
                    continue
                window = message.data[2] & 0xFFFFFFFF
                if window in asked:
                    answers[window] = max(0, round((time.monotonic() - asked.pop(window)) * 1000))
            left = deadline - time.monotonic()
            if not asked or left <= 0:
                break
            select.select([connection], [], [], left)
        for window in asked:
            answers[window] = "silent"
    finally:
        x.XCloseDisplay(display)
    return answers


def main(argv: list[str]) -> int:
    try:
        seconds = float(argv[0])
        windows = [int(word) for word in argv[1:]]
    except (IndexError, ValueError):
        print("usage: xping.py SECONDS WINDOW...", file=sys.stderr)
        return 2
    for window, answer in ping(windows, seconds).items():
        print(f"{window} {answer}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
