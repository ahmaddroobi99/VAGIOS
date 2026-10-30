"""Keyboard, mouse, clipboard, and windows on this X11 desktop."""

from __future__ import annotations

import re
import subprocess
import time
from dataclasses import dataclass
from collections.abc import Callable
from typing import Any


# xclip -i stays in the background to serve the clipboard. Without these it would
# keep the caller's stdout open, so `./voice-os run ... | tee` never finished.
_DETACHED: dict[str, Any] = {"stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL}


class DesktopError(RuntimeError):
    pass


@dataclass
class Window:
    id: int
    title: str
    cls: str


class Desktop:
    def __init__(self, display: str | None = None):
        self.display = display

    def active_window(self) -> Window | None:
        wid = self._id("getactivewindow")
        if wid is None:
            return None
        return self.describe(wid)

    def describe(self, wid: int) -> Window:
        return Window(id=wid, title=self.title(wid), cls=self.window_class(wid))

    def title(self, wid: int) -> str:
        result = self._run(["xdotool", "getwindowname", str(wid)])
        return result.stdout.decode(errors="replace").strip()

    def window_class(self, wid: int) -> str:
        result = self._run(["xdotool", "getwindowclassname", str(wid)])
        return result.stdout.decode(errors="replace").strip()

    def activate(self, wid: int) -> None:
        self._run(["xdotool", "windowactivate", "--sync", str(wid)])
        time.sleep(0.15)

    def resize(self, wid: int, width: int, height: int) -> None:
        self._run(["xdotool", "windowsize", str(wid), str(width), str(height)])

    def move(self, wid: int, x: int, y: int) -> None:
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
        if window is None:
            args = ["xdotool", "mousemove", "--sync", str(int(x)), str(int(y)), "click", "1"]
        else:
            # Coordinates are inside the window image, not the whole screen.
            args = ["xdotool", "mousemove", "--window", str(window), "--sync", str(int(x)), str(int(y)), "click", "1"]
        self._run(args)
        time.sleep(0.15)

    def click_word(self, window: int, word) -> None:
        self.click(word.left + word.width // 2, word.top + word.height // 2, window=window)

    def key(self, combo: str) -> None:
        self._run(["xdotool", "key", "--clearmodifiers", combo])
        time.sleep(0.08)

    def key_repeat(self, combo: str, count: int) -> None:
        """Press one key several times in one xdotool call."""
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

    def maximize(self, wid: int) -> None:
        self._run(["wmctrl", "-i", "-r", hex(wid), "-b", "add,maximized_vert,maximized_horz"])

    def unmaximize(self, wid: int) -> None:
        self._run(["wmctrl", "-i", "-r", hex(wid), "-b", "remove,maximized_vert,maximized_horz"])

    def minimize(self, wid: int) -> None:
        self._run(["xdotool", "windowminimize", str(wid)])

    def close_window(self, wid: int) -> None:
        """Ask the window to close, as its title-bar button does. The program may ask to save first."""
        self._run(["wmctrl", "-i", "-c", hex(wid)])

    def stacking(self) -> list[int]:
        """Managed windows from bottom to top (EWMH ``_NET_CLIENT_LIST_STACKING``)."""
        result = self._run(["xprop", "-root", "_NET_CLIENT_LIST_STACKING"])
        text = result.stdout.decode(errors="replace")
        return [int(value, 16) for value in re.findall(r"0x[0-9a-fA-F]+", text)]

    def scroll(self, wid: int, clicks: int, *, down: bool) -> None:
        """Turn the wheel over the page, then put the pointer back where it was.

        The wheel scrolls even when a text box on the page has the keyboard.
        """
        here = self._run(["xdotool", "getmouselocation", "--shell"]).stdout.decode(errors="replace")
        place = dict(line.split("=", 1) for line in here.splitlines() if "=" in line)
        _x, _y, width, height = self.geometry(wid)
        self._run(
            [
                "xdotool",
                "mousemove",
                "--window",
                str(wid),
                "--sync",
                str(width // 2),
                str(int(height * 0.6)),
                "click",
                "--repeat",
                str(clicks),
                "--delay",
                "15",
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
        result = subprocess.run(
            ["xclip", "-selection", "clipboard", "-o"],
            capture_output=True,
            check=False,
        )
        if result.returncode != 0:
            return ""
        return result.stdout.decode("utf-8", errors="replace")

    def set_clipboard_text(self, text: str) -> None:
        subprocess.run(
            ["xclip", "-selection", "clipboard", "-i"],
            input=text.encode("utf-8"), check=True, **_DETACHED,
        )

    def paste_text(self, text: str, *, guard: Callable[[], bool] | None = None) -> bool:
        """Paste into the focused window and put the old clipboard back."""
        if text == "":
            return False
        return self._paste(text, guard=guard)

    def type_text(self, text: str) -> None:
        if text == "":
            return
        # Keystrokes keep the text inside the focused window. Paste is the
        # fallback for characters this keyboard layout cannot type.
        if text.isascii() and "\n" not in text:
            self._run(["xdotool", "type", "--delay", "8", "--clearmodifiers", text])
            return
        if self._paste(text):
            if "\n" in text:
                return
        lines = text.split("\n")
        for index, line in enumerate(lines):
            if line and line.isascii():
                self._run(["xdotool", "type", "--delay", "8", "--clearmodifiers", line])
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

    def _paste(self, text: str, *, guard: Callable[[], bool] | None = None) -> bool:
        previous = None
        try:
            previous = subprocess.run(
                ["xclip", "-selection", "clipboard", "-o"],
                capture_output=True, check=False, timeout=2,
            )
            # If the clipboard cannot be preserved, refuse to overwrite it.
            if previous.returncode != 0:
                return False
            subprocess.run(
                ["xclip", "-selection", "clipboard", "-i"],
                input=text.encode("utf-8"), check=True, timeout=2, **_DETACHED,
            )
            time.sleep(0.05)
            if guard is not None and not guard():
                return False
            self.key("ctrl+v")
            time.sleep(0.12)
            return True
        except (OSError, subprocess.SubprocessError):
            return False
        finally:
            # PRIMARY is never changed. Restore CLIPBOARD even if paste fails.
            if previous is not None and previous.returncode == 0:
                try:
                    subprocess.run(
                        ["xclip", "-selection", "clipboard", "-i"],
                        input=previous.stdout, check=False, timeout=2, **_DETACHED,
                    )
                except (OSError, subprocess.SubprocessError):
                    pass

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

    def _run(self, args: list[str]) -> subprocess.CompletedProcess:
        env = None
        return subprocess.run(args, capture_output=True, env=env, check=False)
