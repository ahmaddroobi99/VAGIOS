"""Keyboard, mouse, clipboard, and windows on this X11 desktop."""

from __future__ import annotations

import re
import signal
import subprocess
import time
from dataclasses import dataclass
from collections.abc import Callable
from typing import Any, Literal

from voice_os.cancel import Cancelled, end_group, helpers, tracking

from voice_os.motion import MotionSettings, glide_args, glide_path, load_motion
from voice_os.authgate import require


# xclip -i stays in the background to serve the clipboard. Without these it would
# keep the caller's stdout open, so `./voice-os run ... | tee` never finished.
_DETACHED: dict[str, Any] = {"stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL}
# How long a desktop helper may run (GATE-2 fix round 1, the C2 review's M2): a key, a window query, the clipboard;
# typing is given its own, from its length (TYPE_MARGIN, twice the time its delay asks for, xdotool type --delay).
HELPER_SECONDS = 5.0
CLIPBOARD_SECONDS = 2.0
TYPE_MARGIN = 2.0
# The longest one typing helper may run (GATE-3 step 0, entry 85: typing's limit had no ceiling). A longer text is
# typed by several helpers, each of at most this time limit, and Stop is looked for before each (a tracked helper
# raises Cancelled once its token is cancelled), so no one helper outlasts it.
TYPE_CEILING = 60.0


class HelperFailed(OSError):
    """A desktop helper inside a typing phrase that did not finish: past its time limit, or killed from outside. The
    call fails, so the phrase records that, never "completed" (the C2 review's M2)."""


def typing_seconds(text: str, delay_ms: float) -> float:
    """The time limit of ``xdotool type`` for ``text`` at ``delay_ms`` a character: twice that, and TYPE_MARGIN."""
    return TYPE_MARGIN + 2.0 * len(text) * max(float(delay_ms), 1.0) / 1000.0


def typing_chunks(text: str, delay_ms: float) -> list[str]:
    """``text`` in pieces each typed within TYPE_CEILING (``typing_seconds``), in order; one piece when it fits."""
    most = max(1, int((TYPE_CEILING - TYPE_MARGIN) * 1000.0 / (2.0 * max(float(delay_ms), 1.0))))
    return [text[start:start + most] for start in range(0, len(text), most)] or [text]
# What one paste did (Desktop.paste, GATE-3 step 0: the auth re-check 4's N4-1): "pasted", Ctrl+V pressed; "failed",
# Ctrl+V tried and reported a failure (the text may have landed); "not_attempted", it returned before Ctrl+V (the
# clipboard could not be saved or written, or its guard refused), so nothing can have landed.
Pasted = Literal["pasted", "failed", "not_attempted"]
# Text types a clipboard owner may offer, preferred first.
_TEXT_TARGETS = ("UTF8_STRING", "text/plain;charset=utf-8", "STRING", "TEXT", "text/plain")


def _move(x: int, y: int, window: int | None) -> list[str]:
    where = [] if window is None else ["--window", str(window)]
    return ["mousemove", *where, str(int(x)), str(int(y))]


class DesktopError(RuntimeError):
    pass


@dataclass
class Window:
    id: int
    title: str
    cls: str


class Desktop:
    def __init__(self, display: str | None = None, motion: MotionSettings | None = None):
        self.display = display
        # Visible pointer glides and paced typing (voice_os.motion); read once from config/agent.txt.
        self.motion = motion if motion is not None else load_motion()

    def pointer(self) -> tuple[int, int] | None:
        here = self._run(["xdotool", "getmouselocation", "--shell"]).stdout.decode(errors="replace")
        place = dict(line.split("=", 1) for line in here.splitlines() if "=" in line)
        x, y = place.get("X", ""), place.get("Y", "")
        return (int(x), int(y)) if x.isdigit() and y.isdigit() else None

    def glide(self, x: int, y: int, window: int | None = None) -> None:
        """Move the pointer visibly to (x, y) (inside ``window`` when given). Best effort: the exact move follows."""
        require("pointer", "desktop.Desktop.glide")
        self._glide(x, y, window)

    def _glide(self, x: int, y: int, window: int | None = None) -> None:
        if not self.motion.animate:
            return
        try:
            start = self.pointer()
            if start is None:
                return
            if window is not None:
                left, top, _width, _height = self.geometry(window)
                x, y = left + x, top + y
            path = glide_path(start, (int(x), int(y)), self.motion.glide_ms)
            if len(path) > 1:
                self._run(["xdotool", *glide_args(path, self.motion.glide_ms)])
        except (OSError, ValueError, subprocess.SubprocessError):
            return

    def active_window(self) -> Window | None:
        wid = self._id("getactivewindow")
        if wid is None:
            return None
        return self.describe(wid)

    def describe(self, wid: int) -> Window:
        return Window(id=wid, title=self.title(wid), cls=self.window_class(wid))

    def title(self, wid: int) -> str:
        result = self._run(["xdotool", "getwindowname", str(wid)])
        return str(result.stdout.decode(errors="replace").strip())

    def window_class(self, wid: int) -> str:
        return self.wm_class(wid)

    def activate(self, wid: int) -> None:
        require("pointer", "desktop.Desktop.activate")
        self._run(["xdotool", "windowactivate", "--sync", str(wid)])
        time.sleep(0.15)

    def resize(self, wid: int, width: int, height: int) -> None:
        require("pointer", "desktop.Desktop.resize")
        self._run(["xdotool", "windowsize", str(wid), str(width), str(height)])

    def move(self, wid: int, x: int, y: int) -> None:
        require("pointer", "desktop.Desktop.move")
        self._run(["xdotool", "windowmove", str(wid), str(x), str(y)])

    def geometry(self, wid: int) -> tuple[int, int, int, int]:
        result = self._run(["xdotool", "getwindowgeometry", "--shell", str(wid)])
        values = {}
        for line in result.stdout.decode(errors="replace").splitlines():
            if "=" in line:
                key, value = line.split("=", 1)
                values[key] = int(value)
        return values.get("X", 0), values.get("Y", 0), values.get("WIDTH", 0), values.get("HEIGHT", 0)

    def area(self, wid: int) -> int:
        _, _, width, height = self.geometry(wid)
        return width * height

    def pid(self, wid: int) -> int:
        result = self._run(["xdotool", "getwindowpid", str(wid)])
        return int(result.stdout.decode().strip() or "0")

    def click(self, x: int, y: int, window: int | None = None) -> None:
        # Coordinates are inside the window image when a window is given, else on the screen.
        # No --sync: when the pointer already sat on the spot, xdotool waited 15 s for a move
        # that never came (2026-10-31). The server handles the move before the press either way.
        require("pointer", "desktop.Desktop.click")
        self._glide(x, y, window)
        self._run(["xdotool", *_move(x, y, window), "sleep", "0.05", "click", "1"])
        time.sleep(0.15)

    def point(self, x: int, y: int, window: int | None = None) -> None:
        """Move the pointer without clicking, so a hover colour shows before a click is judged."""
        require("pointer", "desktop.Desktop.point")
        self._glide(x, y, window)
        self._run(["xdotool", *_move(x, y, window)])
        time.sleep(0.15)

    def click_word(self, window: int, word: Any) -> None:
        require("pointer", "desktop.Desktop.click_word")
        self.click(word.left + word.width // 2, word.top + word.height // 2, window=window)

    def pointer_window(self) -> int | None:
        """The window under the pointer: the client window, as getmouselocation reports it (seen 2026-11-01)."""
        here = self._run(["xdotool", "getmouselocation", "--shell"]).stdout.decode(errors="replace")
        place = dict(line.split("=", 1) for line in here.splitlines() if "=" in line)
        window = place.get("WINDOW", "")
        return int(window) if window.isdigit() else None

    def screen_size(self) -> tuple[int, int] | None:
        """Width and height of the whole screen in pixels; None when xdotool cannot read it."""
        found = self._run(["xdotool", "getdisplaygeometry"]).stdout.decode(errors="replace").split()
        return (int(found[0]), int(found[1])) if len(found) == 2 and all(part.isdigit() for part in found) else None

    def press_button(self, button: int, count: int = 1) -> None:
        """Press a mouse button where the pointer is: 1 left, 2 middle, 3 right; two quick presses are a double click."""
        require("pointer", "desktop.Desktop.press_button")
        self._run(["xdotool", "click", "--repeat", str(max(1, count)), "--delay", "80", str(button)])
        time.sleep(0.15)

    def wheel(self, button: int, clicks: int) -> None:
        """Turn the wheel where the pointer is: 4 up, 5 down, 6 left, 7 right."""
        require("pointer", "desktop.Desktop.wheel")
        if clicks <= 0:
            return
        delay = str(self.motion.scroll_delay_ms if self.motion.animate else 15)
        self._run(["xdotool", "click", "--repeat", str(clicks), "--delay", delay, str(button)])

    def workspace(self) -> int | None:
        """The workspace in front, counted from 0 (EWMH ``_NET_CURRENT_DESKTOP``)."""
        text = self._run(["xprop", "-root", "_NET_CURRENT_DESKTOP"]).stdout.decode(errors="replace")
        found = re.search(r"=\s*(\d+)", text)
        return int(found.group(1)) if found else None

    def key(self, combo: str) -> None:
        require("keys", "desktop.Desktop.key")
        self._run(["xdotool", "key", "--clearmodifiers", combo])
        time.sleep(0.08)

    def release_modifiers(self) -> None:
        """Release every modifier key, so a Stop in the middle of a key press leaves none held down. Stop's own safety
        action (authgate.EXEMPT): it runs outside any tracking, so a cancelled token never refuses it."""
        require("keys", "desktop.Desktop.release_modifiers")
        with tracking(None):
            self._run(["xdotool", "keyup", "Shift_L", "Shift_R", "Control_L", "Control_R", "Alt_L", "Alt_R",
                       "Super_L", "Super_R", "ISO_Level3_Shift"])

    def key_repeat(self, combo: str, count: int) -> None:
        """Press one key several times in one xdotool call."""
        require("keys", "desktop.Desktop.key_repeat")
        if count <= 0:
            return
        self._run(["xdotool", "key", "--clearmodifiers", "--repeat", str(count), "--delay", "2", combo])
        time.sleep(0.05)

    def wm_class(self, wid: int) -> str:
        """WM_CLASS instance and class, lower case: "navigator firefox", "code code".

        This xdotool has no getwindowclassname, so xprop reads the property.
        """
        result = self._run(["xprop", "-id", str(wid), "WM_CLASS"])
        return " ".join(re.findall(r'"([^"]*)"', result.stdout.decode(errors="replace"))).casefold()

    def window_kind(self, wid: int) -> str:
        """The EWMH window type, such as "normal", "dialog", "dock", or "" when unset."""
        result = self._run(["xprop", "-id", str(wid), "_NET_WM_WINDOW_TYPE"])
        found = re.search(r"_NET_WM_WINDOW_TYPE_([A-Z_]+)", result.stdout.decode(errors="replace"))
        return found.group(1).casefold() if found else ""

    def window_state(self, wid: int) -> set[str]:
        """EWMH states in lower case, such as "maximized_vert", "maximized_horz", "hidden"."""
        result = self._run(["xprop", "-id", str(wid), "_NET_WM_STATE"])
        return {name.casefold() for name in re.findall(r"_NET_WM_STATE_([A-Z_]+)", result.stdout.decode(errors="replace"))}

    def viewable(self, wid: int) -> bool:
        """False for a listed window that cannot be seen: minimized, on another workspace, or never shown.

        Handy's hidden "Recording" window sat on top of the stacking order on
        2026-10-30 (Map State IsUnMapped), and would have been taken for the
        window in use.
        """
        if "hidden" in self.window_state(wid):
            return False
        result = self._run(["xwininfo", "-id", str(wid)])
        return "IsViewable" in result.stdout.decode(errors="replace")

    def popups(self, wid: int) -> list[int]:
        """Menus and lists the program of ``wid`` has open, topmost first.

        They are separate override-redirect windows, so a picture of ``wid``
        does not show them (a GTK menu, 2026-10-31). Kept: shown windows of the
        same WM_CLASS that the window manager does not manage.
        """
        names = re.findall(r'"([^"]*)"', self._run(["xprop", "-id", str(wid), "WM_CLASS"]).stdout.decode(errors="replace"))
        if len(names) < 2:
            return []
        tree = self._run(["xwininfo", "-root", "-children"]).stdout.decode(errors="replace")
        found = []
        for line in tree.splitlines():
            child = re.match(r'\s*(0x[0-9a-fA-F]+) .*\("([^"]*)" "([^"]*)"\)\s+(\d+)x(\d+)', line)
            if child is None or [child.group(2), child.group(3)] != names[:2]:
                continue
            window = int(child.group(1), 16)
            if window == wid or int(child.group(4)) < 20 or int(child.group(5)) < 10:
                continue
            info = self._run(["xwininfo", "-id", hex(window)]).stdout.decode(errors="replace")
            if "IsViewable" in info and "Override Redirect State: yes" in info:
                found.append(window)
        return list(reversed(found))

    def maximize(self, wid: int) -> None:
        require("pointer", "desktop.Desktop.maximize")
        self._run(["wmctrl", "-i", "-r", hex(wid), "-b", "add,maximized_vert,maximized_horz"])

    def unmaximize(self, wid: int) -> None:
        require("pointer", "desktop.Desktop.unmaximize")
        self._run(["wmctrl", "-i", "-r", hex(wid), "-b", "remove,maximized_vert,maximized_horz"])

    def minimize(self, wid: int) -> None:
        require("pointer", "desktop.Desktop.minimize")
        self._run(["xdotool", "windowminimize", str(wid)])

    def close_window(self, wid: int) -> None:
        """Ask the window to close, as its title-bar button does. The program may ask to save first."""
        require("pointer", "desktop.Desktop.close_window")
        self._run(["wmctrl", "-i", "-c", hex(wid)])

    def stacking(self) -> list[int]:
        """Managed windows from bottom to top (EWMH ``_NET_CLIENT_LIST_STACKING``)."""
        result = self._run(["xprop", "-root", "_NET_CLIENT_LIST_STACKING"])
        text = result.stdout.decode(errors="replace")
        return [int(value, 16) for value in re.findall(r"0x[0-9a-fA-F]+", text)]

    def scroll(self, wid: int, clicks: int, *, down: bool) -> None:
        """Turn the wheel over the page, then put the pointer back where it was.

        The wheel scrolls even when a text box on the page has the keyboard. No ``--sync`` on the move: the glide
        has already put the pointer there, and xdotool then waits about 15 s for a move that never comes (timed
        live, 2026-11-01: 16 s per scroll).
        """
        require("pointer", "desktop.Desktop.scroll")
        here = self._run(["xdotool", "getmouselocation", "--shell"]).stdout.decode(errors="replace")
        place = dict(line.split("=", 1) for line in here.splitlines() if "=" in line)
        _x, _y, width, height = self.geometry(wid)
        self._glide(width // 2, int(height * 0.6), wid)
        delay = str(self.motion.scroll_delay_ms if self.motion.animate else 15)
        self._run(
            [
                "xdotool",
                "mousemove",
                "--window",
                str(wid),
                str(width // 2),
                str(int(height * 0.6)),
                "click",
                "--repeat",
                str(clicks),
                "--delay",
                delay,
                "5" if down else "4",
            ]
        )
        if place.get("X", "").isdigit() and place.get("Y", "").isdigit():
            self._run(["xdotool", "mousemove", place["X"], place["Y"]])

    def thumbnail(self, wid: int) -> bytes:
        """A 32x32 grey picture of the window, to tell whether the page moved."""
        try:
            result = subprocess.run(
                ["import", "-silent", "-window", str(wid), "-resize", "32x32!", "-depth", "8", "gray:-"],
                capture_output=True,
                timeout=5,
                check=False,
            )
        except (OSError, subprocess.SubprocessError):
            return b""
        return result.stdout if result.returncode == 0 else b""

    def clipboard_text(self) -> str:
        try:
            result = self._clip_read(["xclip", "-selection", "clipboard", "-o"])
        except subprocess.TimeoutExpired:
            return ""  # not read in time: read as unreadable, as an exit that is not 0
        if result.returncode != 0:
            return ""
        return result.stdout.decode("utf-8", errors="replace")

    def set_clipboard_text(self, text: str) -> None:
        require("clipboard", "desktop.Desktop.set_clipboard_text")
        self._clip_write(text.encode("utf-8"))

    def paste_text(self, text: str, *, guard: Callable[[], bool] | None = None) -> bool:
        """Paste into the focused window and put the old clipboard back: whether Ctrl+V was pressed (``paste`` says
        whether a paste that was not was even attempted)."""
        require("type", "desktop.Desktop.paste_text")
        return self._attempt(text, guard) == "pasted"

    def paste(self, text: str, *, guard: Callable[[], bool] | None = None) -> Pasted:
        """``paste_text``, saying what it did (Pasted): ``guard`` is asked after the clipboard holds the text and just
        before Ctrl+V, and a refusal there is "not_attempted", as is a clipboard that could not be saved or written."""
        require("type", "desktop.Desktop.paste")
        return self._attempt(text, guard)

    def _attempt(self, text: str, guard: Callable[[], bool] | None) -> Pasted:
        if text == "":
            return "not_attempted"
        return self._paste(text, guard=guard)

    def type_text(self, text: str) -> None:
        require("type", "desktop.Desktop.type_text")
        if text == "":
            return
        # Keystrokes keep the text inside the focused window. Paste is the
        # fallback for characters this keyboard layout cannot type.
        delay = str(self.motion.typing_delay_ms if self.motion.animate else 8)
        if text.isascii() and "\n" not in text:
            for piece in typing_chunks(text, float(delay)):
                self._typed(["xdotool", "type", "--delay", delay, "--clearmodifiers", piece], piece, float(delay))
            return
        if self._paste(text) == "pasted":
            if "\n" in text:
                return
        lines = text.split("\n")
        for index, line in enumerate(lines):
            if line and line.isascii():
                for piece in typing_chunks(line, float(delay)):
                    self._typed(["xdotool", "type", "--delay", delay, "--clearmodifiers", piece], piece, float(delay))
            elif line:
                self._paste(line)
            if index < len(lines) - 1:
                self.key("Return")

    def windows_by_class(self, cls: str) -> list[int]:
        return self._search("--class", cls)

    def windows_by_name(self, token: str) -> list[int]:
        return self._search("--name", token)

    def firefox_windows(self) -> list[int]:
        return self.windows_by_class("firefox")

    def largest_firefox(self) -> int | None:
        windows = self.firefox_windows()
        if not windows:
            return None
        return max(windows, key=self.area)

    def save_clipboard(self) -> tuple[str, bytes] | None:
        """What the clipboard holds and its type; ("", b"") when nothing does; None when it cannot be read.

        An empty clipboard has no owner, so ``xclip -o`` exits 1 ("target
        STRING not available"). That used to refuse every paste, and with it
        all dictation, until something was copied (seen 2026-10-30 22:11 in
        ChatGPT). A picture is kept by its own type, not as text.
        """
        try:
            listed = self._clip_read(["xclip", "-selection", "clipboard", "-o", "-t", "TARGETS"])
        except (OSError, subprocess.SubprocessError):
            return None
        if listed.returncode != 0:
            return "", b""
        offered = listed.stdout.decode("utf-8", errors="replace").split()
        target = next((name for name in _TEXT_TARGETS if name in offered), None)
        if target is None:
            target = next((name for name in offered if "/" in name), None)
        if target is None:
            return "", b""
        try:
            held = self._clip_read(["xclip", "-selection", "clipboard", "-o", "-t", target])
        except (OSError, subprocess.SubprocessError):
            return None
        if held.returncode != 0:
            return None
        return ("text" if target in _TEXT_TARGETS else target), held.stdout

    def restore_clipboard(self, saved: tuple[str, bytes]) -> None:
        """Put back what ``save_clipboard`` read. An empty clipboard comes back empty, not holding our words."""
        require("clipboard", "desktop.Desktop.restore_clipboard")
        self._restore(saved)

    def _restore(self, saved: tuple[str, bytes]) -> None:
        target, data = saved
        args = ["xclip", "-selection", "clipboard", "-i"]
        if target not in {"", "text"}:
            args[3:3] = ["-t", target]
        try:
            subprocess.run(args, input=data, check=False, timeout=2, **_DETACHED)
        except (OSError, subprocess.SubprocessError):
            pass

    def _paste(self, text: str, *, guard: Callable[[], bool] | None = None) -> Pasted:
        # If the clipboard cannot be read, refuse to overwrite it.
        previous = self.save_clipboard()
        if previous is None:
            return "not_attempted"
        try:
            try:
                self._clip_write(text.encode("utf-8"))
            except (OSError, subprocess.SubprocessError):
                return "not_attempted"
            time.sleep(0.05)
            if guard is not None and not guard():
                return "not_attempted"
            try:
                self.key("ctrl+v")
            except (OSError, subprocess.SubprocessError):
                return "failed"
            # The program fetches the clipboard after the key. Put back too soon, the old
            # clipboard won: right after a GitHub 404 loaded, Firefox pasted nothing at
            # 0.2 s and the whole address at 0.3 s (2026-10-31).
            time.sleep(0.4)
            return "pasted"
        finally:
            # PRIMARY is never changed. Restore CLIPBOARD even if paste fails.
            self._restore(previous)  # inside the type primitive

    def _clip_read(self, args: list[str]) -> subprocess.CompletedProcess[bytes]:
        """One ``xclip -o``, waited for at most CLIPBOARD_SECONDS (TimeoutExpired past it). Inside a phrase or a step
        (voice_os.cancel.helpers) it runs in a session of its own, tracked by that token: refused once Stop came
        (Cancelled), and Stop ends it (GATE-3 step 0, entry 85)."""
        token = helpers()
        if token is None:
            return subprocess.run(args, capture_output=True, check=False, timeout=CLIPBOARD_SECONDS)
        if token.cancelled:
            raise Cancelled()
        process = subprocess.Popen(args, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                   stderr=subprocess.DEVNULL, start_new_session=True)
        token.track(process)
        try:
            output, late = end_group(process, CLIPBOARD_SECONDS)
        finally:
            token.untrack(process)
        if token.cancelled:
            raise Cancelled()
        if late:
            raise subprocess.TimeoutExpired(args, CLIPBOARD_SECONDS)
        return subprocess.CompletedProcess(args, process.returncode if process.returncode is not None else -9,
                                           output, b"")

    def _clip_write(self, data: bytes) -> None:
        """``xclip -i`` with ``data``, waited for at most CLIPBOARD_SECONDS. Refused once Stop came inside a phrase or a
        step (Cancelled); never tracked, since the process it leaves to serve the clipboard must outlive the paste."""
        token = helpers()
        if token is not None and token.cancelled:
            raise Cancelled()
        subprocess.run(["xclip", "-selection", "clipboard", "-i"], input=data, check=True, timeout=CLIPBOARD_SECONDS,
                       **_DETACHED)

    def _search(self, flag: str, value: str) -> list[int]:
        result = self._run(["xdotool", "search", flag, value])
        found = []
        for line in result.stdout.decode().split():
            try:
                found.append(int(line))
            except ValueError:
                continue
        return found

    def _id(self, *args: str) -> int | None:
        result = self._run(["xdotool", *args])
        text = result.stdout.decode().strip()
        if result.returncode != 0 or not text.isdigit():
            return None
        return int(text)

    def _typed(self, args: list[str], text: str, delay_ms: float) -> None:
        """``xdotool type``, with a time limit from the text's length; one that did not finish fails the call."""
        result = self._run(args, seconds=typing_seconds(text, delay_ms))
        if result.returncode != 0:
            raise HelperFailed(f"xdotool type ended with {result.returncode}")

    def _run(self, args: list[str], *, seconds: float = HELPER_SECONDS) -> subprocess.CompletedProcess[bytes]:
        """One helper, waited for at most ``seconds``. Inside a typing phrase (voice_os.cancel.helpers) it runs in a
        session of its own, tracked by the phrase's cancel token: Stop ends it (Cancelled), and one past its time or
        killed from outside fails the call (HelperFailed); either way it has been waited for (the C2 review's M2).
        Elsewhere one past its time is ended and reads as an exit that is not 0."""
        token = helpers()
        if token is None:
            try:
                return subprocess.run(args, capture_output=True, env=None, check=False, timeout=seconds)
            except subprocess.TimeoutExpired:
                return subprocess.CompletedProcess(args, -signal.SIGKILL, b"", b"")
        if token.cancelled:
            raise Cancelled()
        process = subprocess.Popen(args, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                   stderr=subprocess.DEVNULL, start_new_session=True)
        token.track(process)
        try:
            output, late = end_group(process, seconds)
        finally:
            token.untrack(process)
        if token.cancelled:
            raise Cancelled()
        code = process.returncode
        if late or code is None or code < 0:
            raise HelperFailed(f"{args[0]} {'ran past its time limit' if late else f'was ended ({code})'}")
        return subprocess.CompletedProcess(args, code, output, b"")
