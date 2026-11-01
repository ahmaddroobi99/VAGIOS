"""Page controls in the Firefox window the person used last, and YouTube results.

Keys go to Firefox only after it is the active window. Scrolling turns the
mouse wheel over the page, so it works while a text box has the keyboard, and
the pointer is put back. Snap Firefox is not in the accessibility tree, so
YouTube results are read with Tesseract OCR. A result is clicked only on its
own title text, and the window title must then match that title.
"""

from __future__ import annotations

import re
import time
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

from voice_os.cancel import CancelToken
from voice_os.screen import Word

_KEYS = {
    "back": "alt+Left",
    "forward": "alt+Right",
    "reload": "F5",
    "new_tab": "ctrl+t",
    "close_tab": "ctrl+w",
    "reopen_tab": "ctrl+shift+t",
    "next_tab": "ctrl+Page_Down",
    "previous_tab": "ctrl+Page_Up",
}
# Wheel clicks. Ten is about one screen in Firefox; sixty reaches the end of most pages.
_WHEEL = {"down": (10, True), "up": (10, False), "top": (60, False), "bottom": (60, True)}
_DONE = {
    "down": "Scrolled down.",
    "up": "Scrolled up.",
    "top": "At the top of the page.",
    "bottom": "At the bottom of the page.",
    "back": "Went back.",
    "forward": "Went forward.",
    "reload": "Reloaded the page.",
    "new_tab": "Opened a new tab.",
    "close_tab": "Closed the tab.",
    "reopen_tab": "Reopened the tab.",
    "next_tab": "Next tab.",
    "previous_tab": "Previous tab.",
}
_STILL = {
    "down": "The page did not move. It may be at the bottom.",
    "up": "The page did not move. It may be at the top.",
    "top": "Already at the top.",
    "bottom": "Already at the bottom.",
    "back": "There is no earlier page in this tab.",
    "forward": "There is no later page in this tab.",
    "reopen_tab": "There is no closed tab to reopen.",
    "next_tab": "There is no other tab.",
    "previous_tab": "There is no other tab.",
    "new_tab": "A new tab did not open.",
    "close_tab": "The tab did not close.",
}
TAB_ACTIONS = frozenset({"new_tab", "close_tab", "reopen_tab", "next_tab", "previous_tab"})
# Seconds to wait for the window title to change after a key. Tests shorten it.
TITLE_WAIT = 2.5


def target_browser(desktop: Any) -> int | None:
    """The Firefox window highest in the stacking order, which is the one used last."""
    windows = list(desktop.windows_by_class("firefox"))
    if not windows:
        return None
    try:
        order = list(desktop.stacking())
    except Exception:
        order = []
    for wid in reversed(order):
        if wid in windows:
            return int(wid)
    try:
        return int(max(windows, key=desktop.area))
    except Exception:
        return int(windows[0])


def _focus(desktop: Any, wid: int) -> bool:
    for _ in range(2):
        try:
            desktop.activate(wid)
        except Exception:
            return False
        active = desktop.active_window()
        if active is not None and active.id == wid:
            return True
    return False


def _title(desktop: Any, wid: int) -> str | None:
    try:
        if wid not in desktop.windows_by_class("firefox"):
            return None
        return str(desktop.title(wid))
    except Exception:
        return None


def _wait_title(desktop: Any, wid: int, before: str, cancel: CancelToken, timeout: float) -> str | None:
    """The first different title within ``timeout``. None when it did not change."""
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        cancel.check()
        title = _title(desktop, wid)
        if title is None:
            return ""
        if title and title != before:
            return title
        time.sleep(0.15)
    return None


def page_name(title: str) -> str:
    """The page part of a Firefox window title, without the site and browser names."""
    name = re.sub(r"\s+[—-]\s+Mozilla Firefox$", "", title.strip())
    name = re.sub(r"\s+-\s+YouTube$", "", name)
    return re.sub(r"^\(\d+\)\s+", "", name).strip()


def run_page_control(arguments: dict[str, str], ctx: Any) -> str:
    action = arguments["action"]
    desktop = ctx.desktop
    wid = target_browser(desktop)
    if wid is None:
        return "Firefox is not open."
    if not _focus(desktop, wid):
        return "Firefox did not take focus."
    ctx.cancel.check()
    before = _title(desktop, wid) or ""
    ctx.notes["page"] = (action, wid, before, b"")
    if action in _WHEEL:
        clicks, down = _WHEEL[action]
        picture = desktop.thumbnail(wid)
        ctx.notes["page"] = (action, wid, before, picture)
        ctx.cancel.check()
        desktop.scroll(wid, clicks, down=down)
        time.sleep(0.4)
        if picture and desktop.thumbnail(wid) == picture:
            return _STILL[action]
        return _DONE[action]
    ctx.cancel.check()
    desktop.key(_KEYS[action])
    if action == "reload":
        time.sleep(0.6)
        return _DONE[action]
    changed = _wait_title(desktop, wid, before, ctx.cancel, timeout=TITLE_WAIT)
    if action == "close_tab" and changed == "":
        return "Closed the tab. It was the last one, so the window closed."
    if changed is None:
        return _STILL[action]
    return _DONE[action]


def verify_page_control(arguments: dict[str, str], ctx: Any, said: str) -> tuple[bool, str]:
    action = arguments["action"]
    mark = ctx.notes.get("page")
    if mark is None or mark[0] != action:
        return False, said
    _action, wid, before, picture = mark
    desktop = ctx.desktop
    if said.startswith("Closed the tab. It was the last one"):
        return wid not in desktop.windows_by_class("firefox"), "window closed"
    if said != _DONE[action]:
        return False, said
    title = _title(desktop, wid)
    if title is None:
        return False, "window gone"
    if action in _WHEEL:
        now = desktop.thumbnail(wid)
        return bool(picture) and bool(now) and now != picture, "page image changed"
    if action == "reload":
        active = desktop.active_window()
        return active is not None and active.id == wid and bool(title), title
    if action == "new_tab":
        folded = title.casefold()
        return "new tab" in folded or folded == "mozilla firefox", title
    return title != before, title


@dataclass(frozen=True)
class Result:
    title: str
    target: Word


@dataclass
class _Line:
    words: list[Word]

    @property
    def text(self) -> str:
        return " ".join(word.text for word in self.words)

    @property
    def left(self) -> int:
        return min(word.left for word in self.words)

    @property
    def top(self) -> int:
        return min(word.top for word in self.words)

    @property
    def bottom(self) -> int:
        return max(word.top + word.height for word in self.words)

    @property
    def height(self) -> int:
        return max(word.height for word in self.words)


# The line under a video title: "1.2M • 12y ago" or "843K views • 11 years ago".
# OCR reads the bullet as "+", "«" or "-", so only the count and the age are matched.
_AGE = re.compile(
    r"\b\d+\s*(?:y|yr|yrs|years?|mo|mos|months?|w|wk|wks|weeks?|d|days?|h|hr|hrs|hours?"
    r"|m|min|mins|minutes?|s|sec|secs|seconds?)\s+ago\b"
)
_COUNT = re.compile(r"\b\d[\d.,]*\s*[kmb]?\b")
_LIVE = re.compile(r"\b\d[\d.,]*\s*[kmb]?\s+watching\b")


def _is_meta(text: str) -> bool:
    low = text.lower()
    age = _AGE.search(low)
    if age is not None and _COUNT.search(low[: age.start()]) is not None:
        return True
    return _LIVE.search(low) is not None


def _lines(words: Sequence[Word]) -> list[_Line]:
    groups: dict[tuple[int, int, int], list[Word]] = {}
    for word in words:
        if word.text.strip() and word.conf >= 0:
            groups.setdefault(word.line, []).append(word)
    lines = [_Line(sorted(group, key=lambda item: item.left)) for group in groups.values()]
    return sorted(lines, key=lambda line: (line.top, line.left))


def _clean_title(text: str) -> str:
    return " ".join(text.split()).strip(" |‘’'\"©")


def find_results(words: Sequence[Word]) -> list[Result]:
    """Video results in reading order, from OCR words of a YouTube results page.

    A result is a title line, taller than the count-and-age line directly under
    it and aligned with it. A row of count lines side by side is a Shorts shelf
    and is skipped. Ads, channels and mixes have no count-and-age line.
    """
    lines = _lines(words)
    metas = [line for line in lines if _is_meta(line.text)]
    rows = [
        meta
        for meta in metas
        if not any(
            other is not meta and abs(other.top - meta.top) <= 8 and abs(other.left - meta.left) > 40
            for other in metas
        )
    ]
    results: list[Result] = []
    for meta in rows:
        stack: list[_Line] = []
        cursor = meta
        while len(stack) < 3:
            above = [
                line
                for line in lines
                if line is not meta
                and line not in stack
                and line.bottom <= cursor.top + 2
                and cursor.top - line.bottom <= 14
                and abs(line.left - meta.left) <= 10
                and line.height >= meta.height + 3
            ]
            if not above:
                break
            nearest = max(above, key=lambda line: line.bottom)
            stack.append(nearest)
            cursor = nearest
        if not stack:
            continue
        stack.reverse()
        title = _clean_title(" ".join(line.text for line in stack))
        first = stack[0]
        if title:
            results.append(Result(title, first.words[len(first.words) // 2]))
    return results


def _tokens(text: str) -> set[str]:
    return {token for token in re.findall(r"[a-z0-9]+", text.casefold()) if len(token) >= 3}


def resembles(expected: str, title: str) -> bool:
    """True when most title words read on the page appear in the window title."""
    wanted = _tokens(expected)
    if not wanted:
        return False
    return len(wanted & _tokens(title)) / len(wanted) >= 0.5


def _short(title: str, limit: int = 60) -> str:
    clean = " ".join(title.split())
    if len(clean) <= limit:
        return clean
    return clean[:limit].rsplit(" ", 1)[0].rstrip(" -,:;|")


def _read_results(ctx: Any) -> tuple[int | None, list[Result], str]:
    screen = ctx.screen
    if screen is None:
        return None, [], "I cannot read the page."
    desktop = ctx.desktop
    wid = target_browser(desktop)
    if wid is None:
        return None, [], "Firefox is not open."
    title = _title(desktop, wid) or ""
    if "youtube" not in title.casefold():
        return None, [], "Open YouTube and search first."
    if not _focus(desktop, wid):
        return None, [], "Firefox did not take focus."
    ctx.cancel.check()
    found = find_results(screen.words(wid))
    ctx.cancel.check()
    if not found:
        return wid, [], "I cannot see a list of videos here. Search YouTube, or say scroll down."
    return wid, found, ""


def _count(number: int) -> str:
    return "1 video" if number == 1 else f"{number} videos"


# How long a chosen result may take to open in its new tab.
PICK_SECONDS = 15.0


def _fetched(ctx: Any) -> list[Any] | None:
    """The last search's results read from the site itself (voice_os.webresults), cached for this search;
    None when there was no search, fetching is off, or the site gave nothing (then the screen is read)."""
    from voice_os.webresults import fetch_allowed, web_results, youtube_results

    search = ctx.notes.get("last_search")
    if not isinstance(search, tuple) or not fetch_allowed():
        return None
    cached = ctx.notes.get("fetched")
    if isinstance(cached, tuple) and cached[0] == search:
        return list(cached[1]) or None
    site, query = search
    # Set only by the window and voice-os run on the real desktop (and by tests with a stand-in): never a
    # network request from a fake desktop.
    fetch = getattr(ctx, "fetch", None)
    if fetch is None:
        return None
    reader = youtube_results if site == "youtube" else web_results
    ctx.cancel.check()
    found = reader(query, fetch)
    ctx.notes["fetched"] = (search, tuple(found))
    return found or None


def _firefox_windows(desktop: Any) -> list[int]:
    try:
        return [int(wid) for wid in desktop.windows_by_class("firefox")]
    except Exception:
        return []


def _pick_fetched(arguments: dict[str, str], ctx: Any, found: list[Any]) -> str:
    """Open the chosen result in a new Firefox tab and check the page that opened by its title."""
    from voice_os.sites import _spawn

    raw = arguments["index"]
    index = len(found) if raw == "last" else int(raw)
    if index > len(found):
        return f"The search has {len(found)} results. Say a number up to {len(found)}."
    chosen = found[index - 1]
    desktop = ctx.desktop
    wid = target_browser(desktop)
    if wid is None:
        return "Firefox is not open."
    before = _title(desktop, wid) or ""
    ctx.notes["pick"] = chosen.title
    ctx.notes["pick_url"] = chosen.url
    ctx.cancel.check()
    process = (ctx.spawn or _spawn)(("firefox", "--new-tab", chosen.url))
    if process is not None:
        ctx.cancel.track(process)
    # Watch every Firefox window for the page: a new tab shows "New Tab" or the bare profile name while it loads,
    # and the window that shows it need not be the one in front before (both seen live, 2026-11-01).
    end = time.monotonic() + PICK_SECONDS
    shown: tuple[int, str] | None = None
    last = before
    while time.monotonic() < end:
        ctx.cancel.check()
        for candidate in [wid, *_firefox_windows(desktop)]:
            title = _title(desktop, candidate) or ""
            if title and title != before:
                last = title
            if title and resembles(chosen.title, title):
                shown = (candidate, title)
                break
        if shown is not None:
            break
        time.sleep(0.25)
    if shown is None:
        if last == before:
            return f"{_short(chosen.title)} did not open."
        return f"A different page opened: {_short(page_name(last))}."
    # The new tab's window in front, so the check (and the next step) sees it.
    _focus(desktop, shown[0])
    title = shown[1]
    if "youtube.com/watch" in chosen.url:
        return f"Playing {_short(page_name(title))}."
    return f"Opened {_short(page_name(title))}."


def run_pick_result(arguments: dict[str, str], ctx: Any) -> str:
    fetched = _fetched(ctx)
    if fetched is not None:
        return _pick_fetched(arguments, ctx, fetched)
    search = ctx.notes.get("last_search")
    if isinstance(search, tuple) and search[0] == "web":
        return ("I could not read the web results: the search site gave none or asked to check for a robot. "
                "Say click and words from the result's title.")
    wid, found, problem = _read_results(ctx)
    if problem or wid is None:
        return problem
    raw = arguments["index"]
    index = len(found) if raw == "last" else int(raw)
    if index > len(found):
        return f"I can see {_count(len(found))}. Say a number up to {len(found)}, or scroll down."
    chosen = found[index - 1]
    desktop = ctx.desktop
    before = _title(desktop, wid) or ""
    active = desktop.active_window()
    if active is None or active.id != wid:
        return "Firefox lost focus, so I did not click."
    ctx.cancel.check()
    ctx.notes["pick"] = chosen.title
    desktop.click_word(wid, chosen.target)
    title = _wait_title(desktop, wid, before, ctx.cancel, timeout=10.0)
    if not title:
        return f"{_short(chosen.title)} did not open."
    if not resembles(chosen.title, title):
        return f"A different page opened: {_short(page_name(title))}."
    return f"Playing {_short(page_name(title))}."


def verify_pick_result(_arguments: dict[str, str], ctx: Any, said: str) -> tuple[bool, str]:
    expected = ctx.notes.get("pick")
    if not said.startswith(("Playing ", "Opened ")) or not isinstance(expected, str):
        return False, said
    active = ctx.desktop.active_window()
    title = "" if active is None else (active.title or "")
    if said.startswith("Playing "):
        return "youtube" in title.casefold() and resembles(expected, title), title
    return resembles(expected, title), title


def run_list_results(_arguments: dict[str, str], ctx: Any) -> str:
    fetched = _fetched(ctx)
    if fetched is not None:
        shown_titles = [result.title for result in fetched[:10]]
        ctx.notes["results"] = shown_titles
        listed = " ".join(f"{number}: {_short(title)}." for number, title in enumerate(shown_titles, start=1))
        what = "videos" if "youtube.com/watch" in fetched[0].url else "results"
        return f"I can see {len(fetched)} {what}. {listed} Say open the first one, or another number."
    _wid, found, problem = _read_results(ctx)
    if problem:
        return problem
    shown = found[:10]
    ctx.notes["results"] = [result.title for result in shown]
    listed = " ".join(f"{number}: {_short(result.title)}." for number, result in enumerate(shown, start=1))
    return f"I can see {_count(len(found))}. {listed} Say play the first video, or another number."


def verify_list_results(_arguments: dict[str, str], ctx: Any, said: str) -> tuple[bool, str]:
    titles = ctx.notes.get("results")
    if not isinstance(titles, list) or not titles:
        return False, said
    return all(_short(title) in said for title in titles), f"{len(titles)} titles read"
