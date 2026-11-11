"""Read words on a window and turn them into a click point."""

from __future__ import annotations

import io
import os
import signal
import subprocess
import tempfile
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Any, cast

from voice_os.cancel import CancelToken
from voice_os.desktop import Desktop
from voice_os.paths import private_dir


@dataclass
class Word:
    text: str
    left: int
    top: int
    width: int
    height: int
    conf: float
    line: tuple[int, int, int]
    origin_x: int = 0
    origin_y: int = 0

    @property
    def cx(self) -> int:
        return self.origin_x + self.left + self.width // 2

    @property
    def cy(self) -> int:
        return self.origin_y + self.top + self.height // 2


@dataclass(frozen=True)
class Shot:
    """What one screenshot of a window showed: its words, and the picture as PNG bytes held in memory (never a file
    left on disk)."""

    words: list[Word]
    picture: bytes

    def buttons(self) -> list[Word]:
        """Filled Photon-blue rectangles in the picture, as find_photon_buttons finds them."""
        return find_photon_buttons(self.picture)

    def height(self, default: int = 820) -> int:
        """The picture's height in pixels; ``default`` when there is no picture or it cannot be opened."""
        if not self.picture:
            return default
        try:
            from PIL import Image
        except ImportError:
            return default
        with Image.open(io.BytesIO(self.picture)) as image:
            return int(image.size[1])


def find_phrase(words: list[Word], phrase: str) -> Word | None:
    matches = find_phrases(words, phrase)
    if not matches:
        return None
    return sorted(matches, key=lambda item: (item.top, item.left))[0]


def _token(text: str) -> str:
    return (
        text.lower()
        .replace("-", "")
        .replace("–", "")
        .replace("—", "")
        .replace("'", "")
    )


def find_phrases(words: list[Word], phrase: str) -> list[Word]:
    tokens = [_token(part) for part in phrase.split() if _token(part)]
    if not tokens:
        return []
    lines: dict[tuple[int, int, int], list[Word]] = {}
    for word in words:
        if word.conf < 15 or not word.text.strip():
            continue
        lines.setdefault(word.line, []).append(word)
    found = []
    for line_words in lines.values():
        ordered = sorted(line_words, key=lambda item: item.left)
        texts = [_token(item.text) for item in ordered]
        for start in range(len(texts) - len(tokens) + 1):
            if texts[start : start + len(tokens)] != tokens:
                continue
            chunk = ordered[start : start + len(tokens)]
            found.append(_union(chunk, phrase))
    return found


def best_name_hit(words: list[Word], name: str) -> Word | None:
    """Pick the heading that is this add-on, not a longer name that starts the same way."""
    tokens = name.lower().split()
    if not tokens:
        return None
    lines: dict[tuple[int, int, int], list[Word]] = {}
    for word in words:
        if word.conf < 0 or not word.text.strip():
            continue
        lines.setdefault(word.line, []).append(word)
    ranked: list[tuple[int, int, Word]] = []
    for line_words in lines.values():
        ordered = sorted(line_words, key=lambda item: item.left)
        texts = [_token(item.text) for item in ordered]
        joined = " ".join(part for part in texts if part)
        target = " ".join(_token(part) for part in tokens)
        if joined == target:
            score = 0
        elif joined.startswith(target + " "):
            score = 50 + len(joined)
        else:
            continue
        ranked.append((score, ordered[0].top, _union(ordered[: len(tokens)] if joined != target else ordered, name)))
    if not ranked:
        return find_phrase(words, name)
    ranked.sort(key=lambda item: (item[0], item[1]))
    return ranked[0][2]


class Screen:
    def __init__(self, desktop: Desktop):
        self.desktop = desktop

    def accessible_controls(self, wid: int, wait: float = 2.0) -> list[Any]:
        """Clickable controls of the window from the accessibility tree; [] when it does not answer within ``wait``.

        A program that hangs on the accessibility bus must not hang a click,
        so the reading runs in its own thread and is abandoned after ``wait``.
        """
        from voice_os.a11y import controls_in

        try:
            pid = self.desktop.pid(wid)
            title = str(self.desktop.title(wid) or "")
        except Exception:
            return []
        if pid <= 0:
            return []
        box: dict[str, list[Any]] = {}

        def read() -> None:
            box["found"] = list(controls_in(pid, title))

        worker = threading.Thread(target=read, daemon=True)
        worker.start()
        worker.join(wait)
        return box.get("found", [])

    def accessible_lists(self, wid: int, wait: float = 2.0) -> list[Any]:
        """The window's showing lists and their items (voice_os.a11y.lists_in); [] when it does not answer in time."""
        from voice_os.a11y import lists_in

        found = self._window_call(wid, wait, lambda pid, title: list(lists_in(pid, title)))
        return found if isinstance(found, list) else []

    def accessible_press(self, wid: int, path: tuple[tuple[str, str], ...], wait: float = 3.0) -> str:
        """Press the one control at ``path`` in the window (voice_os.a11y.press_in): "pressed", or why not."""
        from voice_os.a11y import MISSING, press_in

        found = self._window_call(wid, wait, lambda pid, title: press_in(pid, title, path))
        return found if isinstance(found, str) else MISSING

    def accessible_focus(self, wid: int, wait: float = 2.0) -> Any:
        """What has the keyboard in the window's program (voice_os.a11y.focused_field_in); None when unknown."""
        from voice_os.a11y import focused_field_in

        return self._window_call(wid, wait, lambda pid, _title: focused_field_in(pid))

    def terminal_text(self, wid: int, wait: float = 2.0) -> str | None:
        """The screen of the window's terminal widget (voice_os.a11y.terminal_text_in); None when it is not readable."""
        from voice_os.a11y import terminal_text_in

        found = self._window_call(wid, wait, lambda pid, title: terminal_text_in(pid, title))
        return found if isinstance(found, str) else None

    def location(self, wid: int, wait: float = 2.0) -> str | None:
        """The path a file manager's location box shows (voice_os.a11y.location_in); None when none shows."""
        from voice_os.a11y import location_in

        found = self._window_call(wid, wait, lambda pid, title: location_in(pid, title))
        return found if isinstance(found, str) else None

    def go_location(self, wid: int, old: str, new: str, wait: float = 3.0) -> str:
        """Change the location box from ``old`` to ``new`` and activate it (voice_os.a11y.go_location_in)."""
        from voice_os.a11y import MISSING, go_location_in

        found = self._window_call(wid, wait, lambda pid, title: go_location_in(pid, title, old, new))
        return found if isinstance(found, str) else MISSING

    def _window_call(self, wid: int, wait: float, call: Any) -> Any:
        """``call(pid, title)`` for the window, in its own thread, abandoned after ``wait`` (as accessible_controls)."""
        try:
            pid = self.desktop.pid(wid)
            title = str(self.desktop.title(wid) or "")
        except Exception:
            return None
        if pid <= 0:
            return None
        box: dict[str, Any] = {}

        def run() -> None:
            try:
                box["found"] = call(pid, title)
            except Exception:
                box["found"] = None

        worker = threading.Thread(target=run, daemon=True)
        worker.start()
        worker.join(wait)
        return box.get("found")

    def words(self, wid: int) -> list[Word]:
        """Words on the window from a screenshot that is deleted as soon as it is read."""
        return self.shot(wid).words

    def shot(self, wid: int) -> Shot:
        """Words on the window and the picture they were read from, kept in memory only: the file is deleted as
        soon as it is read. The add-on installer looks for its white-on-blue buttons, which OCR cannot read, in
        that same picture."""
        handle, name = tempfile.mkstemp(prefix="voice-os-screen-", suffix=".png")
        os.close(handle)
        path = Path(name)
        try:
            self.capture(wid, path)
            origin_x, origin_y = _frame_origin(wid)
            words = read_tsv(ocr(path), origin_x, origin_y)
            try:
                picture = path.read_bytes()
            except OSError:
                picture = b""
            return Shot(words, picture)
        finally:
            path.unlink(missing_ok=True)

    def capture(self, wid: int, path: Path, cancel: CancelToken | None = None) -> None:
        """The window's picture into ``path``; with ``cancel``, Stop ends the helper and raises Cancelled (_run)."""
        private_dir(path.parent)
        try:
            # A screenshot shows whatever the window shows: the file import makes is 600.
            _run(["import", "-silent", "-window", str(wid), str(path)], 8, cancel, umask=0o077)
        except subprocess.TimeoutExpired:
            return

    def words_private(self, wid: int) -> list[Word]:
        """The same as words(), whose screenshot is also deleted as soon as it is read (2026-11-11)."""
        return self.words(wid)

    def control_words(self, wid: int, scale: int = 2, cancel: CancelToken | None = None) -> list[Word]:
        """Words on buttons and links: a grey picture at twice the size, read as sparse text, then scaled back.

        The page pass (--psm 3) read a bordered “More” button as “|More|” at
        confidence 0 and missed a second “More” and “Send” on 2026-10-31; the
        same picture doubled and read as sparse text (--psm 11) gave all four
        labels at 96, in 0.34 s. The screenshot is deleted as soon as it is read.
        With ``cancel`` (the step's token) each helper is tracked, so Stop ends
        the screenshot, convert or tesseract at once and raises Cancelled.
        """
        handle, name = tempfile.mkstemp(prefix="voice-os-controls-", suffix=".png")
        os.close(handle)
        path = Path(name)
        try:
            self.capture(wid, path, cancel)
            _run(["convert", str(path), "-colorspace", "Gray", "-resize", f"{scale * 100}%", str(path)], 10, cancel)
            read = _run(["tesseract", str(path), "stdout", "--psm", "11", "tsv"], 40, cancel)
        except (OSError, subprocess.SubprocessError):
            return []
        finally:
            path.unlink(missing_ok=True)
        origin_x, origin_y = _frame_origin(wid)
        return [
            Word(
                text=word.text,
                left=word.left // scale,
                top=word.top // scale,
                width=max(1, word.width // scale),
                height=max(1, word.height // scale),
                conf=word.conf,
                line=word.line,
                origin_x=origin_x,
                origin_y=origin_y,
            )
            for word in read_tsv(read.decode("utf-8", errors="replace"))
        ]

    def bottom_text(self, wid: int, strip: int = 80) -> str:
        """Text along the bottom edge of the window, such as Firefox's find bar.

        A whole-window pass missed the bar's small grey words on 2026-10-30; the
        same words read cleanly from a cropped strip at twice the size. With a
        dark theme (2026-10-31) light words on the dark bar read as noise until
        the strip was inverted, made black and white, and tripled. The
        screenshot is deleted as soon as it is read.
        """
        handle, name = tempfile.mkstemp(prefix="voice-os-bottom-", suffix=".png")
        os.close(handle)
        path = Path(name)
        try:
            self.capture(wid, path)
            subprocess.run(
                ["convert", str(path), "-gravity", "South", "-crop", f"0x{strip}+0+0", "+repage", "-colorspace", "Gray", str(path)],
                capture_output=True, timeout=8, check=False,
            )
            look = ["-resize", "300%", "-negate", "-threshold", "50%"] if _dark(path) else ["-resize", "200%"]
            subprocess.run(["convert", str(path), *look, str(path)], capture_output=True, timeout=8, check=False)
            result = subprocess.run(
                ["tesseract", str(path), "stdout", "--psm", "6"], capture_output=True, text=True, timeout=20, check=False
            )
        except (OSError, subprocess.SubprocessError):
            return ""
        finally:
            path.unlink(missing_ok=True)
        return " ".join(result.stdout.split())

    def see(self, wid: int, phrase: str) -> Word | None:
        return find_phrase(self.words(wid), phrase)

    def region_words(self, wid: int, box: tuple[int, int, int, int], *, scale: int = 2, psm: int = 4) -> list[Word]:
        """Words in one part of the window, read from that part alone at ``scale`` times its size.

        ``box`` is (left, top, width, height) in the window picture, as Word coordinates are, and the words come
        back in those coordinates. Read with the rest of VS Code at its own size, the side bar lost dim and coloured
        names (".venv" as "venv", ".mypy_cache" as "amypy_cache"); the side bar alone, grey and doubled, read as one
        column of lines (--psm 4), gave all 26 names but ".ruff_cache", which lost its dot (2026-11-01,
        tests/fixtures/vscode-window.tsv). A dark part is inverted first, as in bottom_text. The screenshot is
        deleted as soon as it is read.
        """
        left, top, width, height = (int(value) for value in box)
        if width <= 0 or height <= 0 or scale < 1:
            return []
        handle, name = tempfile.mkstemp(prefix="voice-os-region-", suffix=".png")
        os.close(handle)
        path = Path(name)
        try:
            self.capture(wid, path)
            subprocess.run(
                ["convert", str(path), "-crop", f"{width}x{height}+{left}+{top}", "+repage", "-colorspace", "Gray",
                 str(path)],
                capture_output=True, timeout=10, check=False,
            )
            look = ["-negate"] if _dark(path) else []
            subprocess.run(["convert", str(path), *look, "-resize", f"{scale * 100}%", str(path)],
                           capture_output=True, timeout=10, check=False)
            result = subprocess.run(
                ["tesseract", str(path), "stdout", "--psm", str(psm), "tsv"], capture_output=True, text=True, timeout=40,
                check=False,
            )
        except (OSError, subprocess.SubprocessError):
            return []
        finally:
            path.unlink(missing_ok=True)
        origin_x, origin_y = _frame_origin(wid)
        return [
            Word(
                text=word.text,
                left=left + word.left // scale,
                top=top + word.top // scale,
                width=max(1, word.width // scale),
                height=max(1, word.height // scale),
                conf=word.conf,
                line=word.line,
                origin_x=origin_x,
                origin_y=origin_y,
            )
            for word in read_tsv(result.stdout or "")
        ]


def _run(argv: list[str], timeout: float, cancel: CancelToken | None = None, *, umask: int = -1) -> bytes:
    """A helper's standard output. Without ``cancel``, a plain subprocess.run. With it, the helper runs in its own
    process group tracked by the token (voice_os.cancel.CancelToken.track), so Stop signals it at once; Cancelled is
    raised when the token was cancelled, and subprocess.TimeoutExpired, after its group is ended, past ``timeout``."""
    if cancel is None:
        return subprocess.run(argv, capture_output=True, timeout=timeout, check=False, umask=umask).stdout or b""
    cancel.check()
    process = subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                               start_new_session=True, umask=umask)
    cancel.track(process)
    try:
        output, _ = process.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        try:
            os.killpg(process.pid, signal.SIGTERM)
        except OSError:
            pass
        process.communicate()
        raise
    finally:
        cancel.untrack(process)
    cancel.check()
    return output or b""


def _dark(path: Path) -> bool:
    """True when a grey picture is mostly dark, as a dark theme's bar is."""
    try:
        result = subprocess.run(["convert", str(path), "-format", "%[fx:mean]", "info:"], capture_output=True, text=True, timeout=8, check=False)
        return float(result.stdout.strip() or 1.0) < 0.5
    except (OSError, subprocess.SubprocessError, ValueError):
        return False


def _frame_origin(wid: int) -> tuple[int, int]:
    """Top-left of the window frame, which is what a window screenshot starts at.

    xdotool's geometry is the client area, inset by the title bar. Adding that
    inset again puts clicks below the widget the text was read from.
    """
    result = subprocess.run(["xwininfo", "-id", str(wid)], capture_output=True, text=True, check=False)
    absolute_x = absolute_y = relative_x = relative_y = 0
    for line in result.stdout.splitlines():
        text = line.strip()
        if text.startswith("Absolute upper-left X:"):
            absolute_x = int(text.split()[-1])
        elif text.startswith("Absolute upper-left Y:"):
            absolute_y = int(text.split()[-1])
        elif text.startswith("Relative upper-left X:"):
            relative_x = int(text.split()[-1])
        elif text.startswith("Relative upper-left Y:"):
            relative_y = int(text.split()[-1])
    return absolute_x - relative_x, absolute_y - relative_y


def ocr(path: Path) -> str:
    result = subprocess.run(
        ["tesseract", str(path), "stdout", "--psm", "3", "tsv"],
        capture_output=True,
        text=True,
        timeout=40,
        check=False,
    )
    return result.stdout or ""


def read_tsv(tsv: str, origin_x: int = 0, origin_y: int = 0) -> list[Word]:
    words = []
    for line in tsv.splitlines()[1:]:
        parts = line.split("\t")
        if len(parts) < 12:
            continue
        if parts[0] != "5":
            continue
        text = parts[11].strip()
        if not text:
            continue
        try:
            conf = float(parts[10])
            word = Word(
                text=text,
                left=int(parts[6]),
                top=int(parts[7]),
                width=int(parts[8]),
                height=int(parts[9]),
                conf=conf,
                line=(int(parts[2]), int(parts[3]), int(parts[4])),
                origin_x=origin_x,
                origin_y=origin_y,
            )
        except ValueError:
            continue
        words.append(word)
    return words


def _is_photon_blue(red: int, green: int, blue: int) -> bool:
    """Filled Firefox blue, including the darker shade used while the pointer is on the button.

    Rest is #0060df (0, 96, 223). Hover is #003eaa (0, 62, 170). The install prompt's
    Add button is #3584e4 (53, 132, 228). White lettering on all three is invisible to
    Tesseract. Links that use the same blue are only a few pixels tall, so the button
    filter keeps the filled rectangle and drops the text.
    """
    return red < 80 and 40 <= green <= 180 and 150 <= blue <= 255 and (blue - green) >= 40 and blue > red + 40


def find_photon_buttons(picture: Path | bytes) -> list[Word]:
    """Filled Photon-blue rectangles in a window screenshot (a file, or its PNG bytes). Coordinates match that
    image."""
    try:
        from PIL import Image
    except ImportError:
        return []
    if isinstance(picture, bytes):
        if not picture:
            return []
        image = Image.open(io.BytesIO(picture)).convert("RGB")
    else:
        if not picture.exists():
            return []
        image = Image.open(picture).convert("RGB")
    width, height = image.size
    pixels = image.load()
    if pixels is None:
        return []
    stride = 2
    grid_w = (width + stride - 1) // stride
    grid_h = (height + stride - 1) // stride
    grid = [bytearray(grid_w) for _ in range(grid_h)]
    for gy in range(grid_h):
        y = min(gy * stride, height - 1)
        row = grid[gy]
        for gx in range(grid_w):
            x = min(gx * stride, width - 1)
            red, green, blue = cast(tuple[int, int, int], pixels[x, y])
            if _is_photon_blue(red, green, blue):
                row[gx] = 1
    seen = [bytearray(grid_w) for _ in range(grid_h)]
    buttons: list[Word] = []
    for gy in range(grid_h):
        for gx in range(grid_w):
            if not grid[gy][gx] or seen[gy][gx]:
                continue
            stack = [(gx, gy)]
            seen[gy][gx] = 1
            cells = 0
            min_x = max_x = gx
            min_y = max_y = gy
            while stack:
                x, y = stack.pop()
                cells += 1
                if x < min_x:
                    min_x = x
                if x > max_x:
                    max_x = x
                if y < min_y:
                    min_y = y
                if y > max_y:
                    max_y = y
                for nx, ny in ((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)):
                    if nx < 0 or ny < 0 or nx >= grid_w or ny >= grid_h:
                        continue
                    if grid[ny][nx] and not seen[ny][nx]:
                        seen[ny][nx] = 1
                        stack.append((nx, ny))
            box_w = (max_x - min_x + 1) * stride
            box_h = (max_y - min_y + 1) * stride
            if box_w < 48 or box_h < 22 or box_h > 110:
                continue
            if cells * stride * stride < box_w * box_h * 0.45:
                continue
            buttons.append(
                Word(
                    text="button",
                    left=min_x * stride,
                    top=min_y * stride,
                    width=box_w,
                    height=box_h,
                    conf=100,
                    line=(0, 0, 0),
                )
            )
    return buttons


def choose_page_add_button(buttons: list[Word], image_height: int) -> Word | None:
    """The wide Add to Firefox button on an add-on page, under the browser chrome."""
    candidates = [
        button
        for button in buttons
        if button.width >= 280 and 36 <= button.height <= 96 and 160 <= button.top <= image_height * 0.72
    ]
    if not candidates:
        return None
    return max(candidates, key=lambda button: button.width * button.height)


def choose_confirm_button(buttons: list[Word]) -> Word | None:
    """The small blue Add on the install prompt. Cancel is gray, so the blue one is Add."""
    candidates = [
        button
        for button in buttons
        if 36 <= button.width <= 260 and 20 <= button.height <= 70 and button.top < 560
    ]
    if not candidates:
        return None
    return max(candidates, key=lambda button: button.left)


def _union(chunk: list[Word], phrase: str) -> Word:
    left = min(item.left for item in chunk)
    top = min(item.top for item in chunk)
    right = max(item.left + item.width for item in chunk)
    bottom = max(item.top + item.height for item in chunk)
    return Word(
        text=phrase,
        left=left,
        top=top,
        width=right - left,
        height=bottom - top,
        conf=min(item.conf for item in chunk),
        line=chunk[0].line,
        origin_x=chunk[0].origin_x,
        origin_y=chunk[0].origin_y,
    )
