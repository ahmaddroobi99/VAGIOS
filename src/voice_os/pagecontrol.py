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
import urllib.parse
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Any

from voice_os.cancel import CancelToken, Cancelled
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
    """The page part of a Firefox window title, without the site, profile and browser names."""
    name = re.sub(r"\s+[—-]\s+Mozilla Firefox$", "", title.strip())
    # Firefox's profile manager adds the profile's name ("… — Original profile — Mozilla Firefox", seen live).
    name = re.sub(r"\s+—\s+[^—]{1,40}\bprofile$", "", name, flags=re.IGNORECASE)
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
    # The address line shown with a web result ("https://www.kalmanfilter.net › default.aspx"), "" when none was read:
    # where the result should lead, checked against the address Firefox then shows (voice_os.pagecontrol.same_place).
    address: str = ""
    # From the bridge add-on: the link's centre in screen pixels, and ``address`` is its exact destination.
    screen: tuple[int, int] | None = None


def address_parts(shown: str) -> tuple[str, list[str]]:
    """The host and path words of an address as a results page shows it: "https://www.kalmanfilter.net › kalman ›
    default.aspx" → ("kalmanfilter.net", ["kalman", "default.aspx"]); ("", []) when it names no host."""
    found = re.match(r"\s*(?:https?://)?([a-z0-9.-]+\.[a-z]{2,})(.*)$", shown.strip().casefold())
    if found is None:
        return "", []
    host = found.group(1).removeprefix("www.")
    path = [part for part in re.split(r"[\s›»/]+", found.group(2)) if part and part not in {"…", "...", "·"}]
    return host, path


def same_place(expected: str, actual: str) -> bool:
    """The page Firefox shows (``actual``, its exact address) is where a result's address line (``expected``) said it
    leads: the same host (a subdomain of it counts), and the last path word shown, when one was, in the address.
    The way to confirm a document (a PDF names itself, not the result) and a page whose title differs."""
    want_host, want_path = address_parts(expected)
    got_host, _rest = address_parts(actual)
    if not want_host or not got_host:
        return False
    if got_host != want_host and not got_host.endswith("." + want_host):
        return False
    if not want_path:
        return True
    last = want_path[-1].rstrip(".…").casefold()
    return len(last) < 3 or last in actual.casefold()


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


_URL_LINE = re.compile(r"https?://\S+")


def find_web_results(words: Sequence[Word]) -> list[Result]:
    """Web results in order from OCR words of a DuckDuckGo results page in Firefox.

    Each result there is an address line ("https://blogs.nvidia.com » blog › …") with its title line just
    below it, aligned with the snippet (live layout, 2026-11-01). The title is what is clicked. Lines above the
    first address (the search box, Search Assist) are never results.
    """
    lines = _lines(words)
    results: list[Result] = []
    for line in lines:
        if not _URL_LINE.search(line.text):
            continue
        below = [other for other in lines
                 if other is not line and 0 <= other.top - line.bottom <= 45 and abs(other.left - line.left) <= 70
                 and not _URL_LINE.search(other.text) and len(other.text.split()) >= 2]
        if not below:
            continue
        title_line = min(below, key=lambda other: other.top)
        title = _clean_title(title_line.text.rstrip(".…"))
        if title and all(title != result.title for result in results):
            address = _URL_LINE.search(line.text)
            shown = line.text[address.start():] if address else ""
            results.append(Result(title, title_line.words[len(title_line.words) // 2], shown))
    return results


# DuckDuckGo's own sites: their links on a results page are the site's, never results.
_SEARCH_HOSTS = ("duckduckgo.com", "duck.com", "duck.ai")
# Other engines' search pages ("search on Google"), which a results page may link to.
_OTHER_ENGINES = ("google.com", "bing.com")


def _on_host(host: str, sites: tuple[str, ...]) -> bool:
    """``host`` is one of ``sites`` or a subdomain of one (never a name that only ends the same: notgoogle.com)."""
    return any(host == site or host.endswith("." + site) for site in sites)


def search_address(address: str) -> bool:
    """A DuckDuckGo search: the page's own host (or a subdomain, html.duckduckgo.com) with a ``q`` in its query,
    not an address that only names DuckDuckGo somewhere (bridge/page-identity-checks-loose)."""
    try:
        parts = urllib.parse.urlsplit(address)
    except ValueError:
        return False
    host = (parts.hostname or "").casefold()
    return (parts.scheme in {"https", "http"} and _on_host(host, ("duckduckgo.com",))
            and bool(urllib.parse.parse_qs(parts.query).get("q")))


def _title_links(snapshot: Any) -> list[tuple[Any, str, str]]:
    """The links of the add-on's report that can be results, as (element, destination, name): links that leave the
    search site (and do not open another engine's search), named like a title (not an address), in the report's
    order. A short title counts ("NumPy"), and so does a page on google.com or bing.com other than their search
    (bridge/ddg-result-filter-drops-results)."""
    found: list[tuple[Any, str, str]] = []
    for item in getattr(snapshot, "elements", ()):
        href = str(getattr(item, "href", "") or "")
        name = " ".join(str(getattr(item, "name", "")).split())
        if getattr(item, "role", "") != "link" or not href or getattr(item, "disabled", False) or len(name) < 2:
            continue
        host, path = address_parts(href)
        if not host or _on_host(host, _SEARCH_HOSTS) or (_on_host(host, _OTHER_ENGINES) and path[:1] == ["search"]):
            continue
        # The address line of a result is a link too ("kalmanfilter.net › default.aspx"): not a title.
        if "›" in name or "»" in name or name.casefold().startswith(("http", "www.")) or (" " not in name and "." in name):
            continue
        found.append((item, href, name))
    return found


def indistinct_results(snapshot: Any) -> bool:
    """The add-on's report cannot tell some results apart: links named as different titles lead to one destination.
    It sends a link's scheme, host and path only (never the query), so two videos both lead to youtube.com/watch,
    and a list of one result per destination would drop one of them. A name within the other ("Wikipedia" and
    "Kalman filter - Wikipedia", or a thumbnail named as its title) is the same result."""
    names: dict[str, list[set[str]]] = {}
    for _item, href, name in _title_links(snapshot):
        words = _tokens(name)
        if any(not (words <= other or other <= words) for other in names.get(href, [])):
            return True
        names.setdefault(href, []).append(words)
    return False


def web_results_from(snapshot: Any) -> list[Result]:
    """Search results from the bridge add-on's report of a results page: links that leave the search site, named
    like a title (not an address), one per destination (its longest name), top to bottom. Exact, with no OCR."""
    best: dict[str, tuple[Any, str]] = {}
    for item, href, name in _title_links(snapshot):
        kept = best.get(href)
        if kept is None or len(name) > len(kept[1]):
            best[href] = (item, name)
    ordered = sorted(best.items(), key=lambda entry: (entry[1][0].y, entry[1][0].x))
    results: list[Result] = []
    ratio = float(getattr(snapshot, "ratio", 1.0) or 1.0)
    for href, (item, name) in ordered:
        x = round((snapshot.screen_x + item.x + item.width / 2) * ratio)
        y = round((snapshot.screen_y + item.y + item.height / 2) * ratio)
        word = Word(text=name, left=x, top=y, width=1, height=1, conf=100.0, line=(0, 0, 0))
        results.append(Result(name, word, href, (x, y)))
    return results


def _bridge_snapshot(ctx: Any, wid: int) -> Any:
    """The bridge add-on's report of the page in Firefox window ``wid``, or None (no add-on, another page, a failure)."""
    reader = getattr(getattr(ctx, "screen", None), "page_snapshot", None)
    if not callable(reader):
        return None
    try:
        return reader(wid)
    except Exception:
        return None


def _bridge_read(ctx: Any, wid: int) -> list[Result] | None:
    snapshot = _bridge_snapshot(ctx, wid)
    if snapshot is None or not search_address(str(getattr(snapshot, "url", ""))):
        return None
    if indistinct_results(snapshot):
        # Its list would hold fewer results than the screen shows, numbered otherwise: the screen is read instead,
        # as without the add-on (and a result read from it before is not clicked by the add-on's place).
        return None
    tab = getattr(snapshot, "tab", None)
    # The tab's places as listed now: read just before a click (_bridge_target), they mark where its redirect starts.
    history = tuple(str(place) for place in (getattr(tab, "history", ()) or ())) if tab is not None else None
    ctx.notes["results_page"] = (str(snapshot.url), getattr(tab, "id", None), history)
    return web_results_from(snapshot)


def _bridge_places(found: list[Result]) -> list[tuple[str, tuple[int, int] | None]]:
    return [(result.address, result.screen) for result in found]


def _bridge_results(ctx: Any, wid: int) -> list[Result] | None:
    """Results from the bridge add-on for this Firefox window's search page, once two reports in a row agree on
    each link's destination and place (a page still loading moves them, as on the screen: see ``_settled``); None
    when the add-on does not report this window's page, and the screen is read instead."""
    found = _bridge_read(ctx, wid)
    for _ in range(SETTLE_READS - 1):
        if not found:
            return found
        ctx.cancel.check()
        again = _bridge_read(ctx, wid)
        if again is None or _bridge_places(again) == _bridge_places(found):
            return found if again is None else again
        found = again
    return found


def _bridge_target(ctx: Any, wid: int, chosen: Result) -> Result | None:
    """``chosen`` where the add-on reports it now, read again just before the click: the same exact destination,
    at its current place (it may have moved since the list was read). None when that link is no longer on the page,
    or the add-on stopped reporting it: then nothing is clicked."""
    again = _bridge_read(ctx, wid)
    if not again:
        return None
    same = [result for result in again if result.address == chosen.address]
    return same[0] if len(same) == 1 else None


# Times the pointer goes to a link that moved while it glided there before the pick gives up.
HOLD_TRIES = 2


def _held_target(ctx: Any, wid: int, chosen: Result) -> Result | None:
    """``chosen`` where the add-on reports it, with the pointer moved onto it (the visible glide, ~320 ms) and the
    page read again there: the link with the same exact destination at the same place. A page that moves meanwhile
    (an answer box loading above the results) is followed once more; None when the link is gone or keeps moving,
    and nothing is clicked."""
    current = _bridge_target(ctx, wid, chosen)
    for _ in range(HOLD_TRIES):
        if current is None or current.screen is None:
            return None
        ctx.desktop.point(*current.screen)
        ctx.cancel.check()
        again = _bridge_target(ctx, wid, chosen)
        if again is not None and again.screen == current.screen:
            return again
        current = again
    return None


def _tokens(text: str) -> set[str]:
    return {token for token in re.findall(r"[a-z0-9]+", text.casefold()) if len(token) >= 3}


def resembles(expected: str, title: str) -> bool:
    """True when most title words read on the page appear in the window title."""
    wanted = _tokens(expected)
    if not wanted:
        return False
    return len(wanted & _tokens(title)) / len(wanted) >= 0.5


# Pages that ask the visitor to prove they are human. They are never answered (AGENTS.md: no CAPTCHA solving), and
# never summarized: a live summary of one read out the person's IP address (2026-11-01).
_ROBOT_TITLE = re.compile(r"^(?:just a moment|attention required|access denied|are you a robot|verify you are human|"
                          r"security check|one more step|captcha|please verify|human verification)", re.IGNORECASE)
_ROBOT_TEXT = re.compile(r"verify you are human|checking your browser|are you a robot|complete the captcha|"
                         r"prove you are human|security check to access", re.IGNORECASE)


def robot_check(title: str, text: str = "") -> bool:
    """The page in front is a robot check (by its title, or its first words)."""
    return bool(_ROBOT_TITLE.match(page_name(title))) or bool(_ROBOT_TEXT.search(text[:600]))


# Pages that say the page did not load. Firefox keeps the address it tried (in the address bar and the tab) on its own
# error pages, and a site's "not found" page sits at the link's own address, so the address cannot tell them from the
# result; their titles can. Firefox's own, whole: its en-US titles in the installed Firefox 159 (netError.ftl,
# certError.ftl, aboutHttpsOnlyError.ftl, blockedSite.ftl; read from its omni.ja, 2026-11-07, not seen live). A site's
# HTTP error page, by its first words ("404 Not Found", "Error 404 (Not Found)", "Page not found – Site").
_FIREFOX_ERROR_TITLE = re.compile(
    r"problem loading page|server not found|invalid url|blocked page|log in to network|"
    r"warning: potential security risk ahead|warning: security risk|did not connect: potential security issue|"
    r"secure site not available|deceptive site ahead|visiting this website may harm your computer|"
    r"the site ahead may contain (?:harmful programs|malware)|site blocked for your safety", re.IGNORECASE)
_HTTP_ERROR_TITLE = re.compile(
    r"^(?:(?:http\s+)?(?:error\s*)?(?:400|401|403|404|410|429|500|502|503|504)\b|(?:page|file|document)\s+not\s+found\b|"
    r"not\s+found\b|forbidden\b|(?:internal\s+)?server\s+error\b|bad\s+gateway\b|"
    r"service\s+(?:temporarily\s+)?unavailable\b|gateway\s+time-?\s?out\b)", re.IGNORECASE)


def error_page(title: str) -> bool:
    """The page in front says it did not load: one of Firefox's own error pages, or a site's HTTP error page."""
    name = page_name(title)
    return bool(_FIREFOX_ERROR_TITLE.fullmatch(name)) or bool(_HTTP_ERROR_TITLE.match(name))


def opened_result(expected: str, title: str) -> bool:
    """The window shows the web result titled ``expected``: its title resembles the result's, or is all words of
    the result's title without the site name ("Robotics - arXiv.org" opened as "Robotics", seen live)."""
    if resembles(expected, title):
        return True
    shown = _tokens(page_name(title))
    head = re.split(r"\s+[-|—·]\s+(?=[^-|—·]*$)", expected.strip(), maxsplit=1)[0]
    return bool(shown) and shown <= _tokens(head)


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
    if not _focus(desktop, wid):
        return None, [], "Firefox did not take focus."
    title = _back_to_results(ctx, wid, title)
    web = "duckduckgo" in title.casefold()
    if "youtube" not in title.casefold() and not web:
        return None, [], "Open YouTube or search the web first."
    found = (_bridge_results(ctx, wid) if web else None) or _settled(screen, wid, find_web_results if web
                                                                     else find_results, ctx.cancel)
    if not found:
        what = "results" if web else "a list of videos"
        return wid, [], f"I cannot see {what} here. Search again, or say scroll down."
    return wid, found, ""


def _back_to_results(ctx: Any, wid: int, title: str) -> str:
    """Back to the web results when the page in front is still the result opened from them ("open the first
    result", then "open the second result"), the way a person presses Back. Any other page is left alone."""
    opened = ctx.notes.get("web_pick")
    if not isinstance(opened, tuple) or opened[0] != wid or not opened_result(opened[1], title):
        return title
    ctx.cancel.check()
    ctx.desktop.key("alt+Left")
    end = time.monotonic() + PICK_SECONDS
    while time.monotonic() < end:
        ctx.cancel.check()
        now = _title(ctx.desktop, wid) or ""
        if "duckduckgo" in now.casefold():
            ctx.notes.pop("web_pick", None)
            if opened[2:] and opened[2]:
                time.sleep(0.4)
                ctx.desktop.scroll(wid, int(opened[2]), down=False)
            return now
        time.sleep(0.15)
    return _title(ctx.desktop, wid) or ""


# Reads of the results page before its layout counts as settled.
SETTLE_READS = 4


def _settled(
    screen: Any, wid: int, find: Callable[[Sequence[Word]], list[Result]], cancel: CancelToken
) -> list[Result]:
    """Results from two reads in a row that agree on titles and places. A page still loading moves its results
    (DuckDuckGo adds its answer box above them), and a click there lands on something else (seen live,
    2026-11-01: the click on the second result met the reloading page)."""
    found: list[Result] = []
    for _ in range(SETTLE_READS):
        cancel.check()
        again = find(screen.words(wid))
        if found and _places(again) == _places(found):
            return again
        found = again
    cancel.check()
    return found


def _places(found: list[Result]) -> list[tuple[str, int, int]]:
    return [(result.title, result.target.left // 8, result.target.top // 8) for result in found]


def _count(number: int, web: bool = False) -> str:
    noun = "result" if web else "video"
    return f"1 {noun}" if number == 1 else f"{number} {noun}s"


# Screens scrolled down for a result below the first screen: DuckDuckGo's answer box can fill most of it (live,
# 2026-11-01: one result visible).
MORE_SCREENS = 2


def _more_results(ctx: Any, wid: int, found: list[Result], wanted: int, web: bool) -> tuple[list[Result], int]:
    """The results in order, scrolling down a screen at a time until ``wanted`` are known; and the wheel clicks
    scrolled. A result seen again keeps its rank and takes its new place on the screen."""
    scrolled = 0
    for _ in range(MORE_SCREENS):
        if wanted <= len(found):
            break
        ctx.cancel.check()
        ctx.desktop.scroll(wid, 10, down=True)
        scrolled += 10
        time.sleep(0.4)
        seen = (_bridge_results(ctx, wid) if web else None) or _settled(ctx.screen, wid, find_web_results if web
                                                                        else find_results, ctx.cancel)
        latest = {result.title: result for result in seen}
        found = [latest.pop(result.title, result) for result in found] + list(latest.values())
    return found, scrolled


# How long a chosen result may take to open in its new tab.
PICK_SECONDS = 15.0


def _fetched(ctx: Any) -> list[Any] | None:
    """The last search's results read from the site itself (voice_os.webresults), cached for this search;
    None when there was no search, fetching is off, or the site gave nothing (then the screen is read)."""
    from voice_os.webresults import fetch_allowed, youtube_results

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
    if site != "youtube":
        # Web results come from the page Firefox shows (find_web_results), never from separate requests to the
        # search site: those met DuckDuckGo's robot check on 2026-11-01.
        return None
    ctx.cancel.check()
    found = youtube_results(query, fetch)
    ctx.notes["fetched"] = (search, tuple(found))
    return found or None


# After the title first changes, how long it may take to become the chosen page's: a page can pass through other
# titles while it loads.
SETTLE_SECONDS = 3.0


def _wait_page(desktop: Any, wid: int, before: str, expected: str, cancel: CancelToken,
               same: Callable[[str, str], bool] = resembles) -> str | None:
    """The first title that is ``expected`` (by ``same``) within PICK_SECONDS; otherwise the last different title
    seen, SETTLE_SECONDS after the first change; None when the title never changed."""
    end = time.monotonic() + PICK_SECONDS
    last: str | None = None
    while time.monotonic() < end:
        cancel.check()
        title = _title(desktop, wid)
        if title is None:
            return last or ""
        if title and title != before:
            if same(expected, title):
                return title
            if last is None:
                end = min(end, time.monotonic() + SETTLE_SECONDS)
            last = title
        time.sleep(0.15)
    return last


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
    if _destination_changed(arguments, str(chosen.url)):
        return "That result's destination changed or needs approval. Say which result to open again."
    changed = _not_expected(arguments, chosen.title, index)
    if changed:
        return changed
    desktop = ctx.desktop
    wid = target_browser(desktop)
    if wid is None:
        return "Firefox is not open."
    before = _title(desktop, wid) or ""
    # Each Firefox window's title now: a window counts only when its title changes from this (one that already showed
    # a similar title, in another window, is not the page that opened).
    earlier = {candidate: _title(desktop, candidate) or "" for candidate in [wid, *_firefox_windows(desktop)]}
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
            if not title or title == earlier.get(candidate, ""):
                continue
            last = title
            if resembles(chosen.title, title):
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


def same_title(first: str, second: str) -> bool:
    """Two readings of one result's title: equal, or nearly (OCR can read a letter differently from one screenshot to
    the next). Ratcliff/Obershelp similarity (difflib) of at least 0.85: one misread letter stays far above it."""
    if first == second:
        return True
    from difflib import SequenceMatcher

    plain = [" ".join(text.casefold().split()) for text in (first, second)]
    if not (plain[0] and plain[1]):
        return False
    # One reading can take in the snippet's first words with the title ("… with Live Python kalman filter for
    # beginners", live on 2026-11-03): a title that holds the other whole, and is not much longer, is the same.
    shorter, longer = sorted(plain, key=len)
    if len(shorter) >= 15 and shorter in longer and len(shorter) >= 0.5 * len(longer):
        return True
    return SequenceMatcher(None, plain[0], plain[1]).ratio() >= 0.85


def _moved_to(arguments: dict[str, str], found: list[Result], index: int) -> int:
    """The number the expected title has now, when it is not at ``index`` but exactly one result read has it (the
    page loaded a result or an answer box above it since it was read); else ``index`` unchanged."""
    expected = arguments.get("expect", "")
    if not expected or same_title(found[index - 1].title, expected):
        return index
    places = [number for number, result in enumerate(found, start=1) if same_title(result.title, expected)]
    return places[0] if len(places) == 1 else index


def _not_expected(arguments: dict[str, str], title: str, index: int) -> str:
    """When the caller says which title it expects at this number (a pick by meaning, voice_os.choose), a different
    one there means the results changed since they were read: nothing is clicked. "" when it is the one."""
    expected = arguments.get("expect", "")
    if not expected or same_title(title, expected):
        return ""
    return f"The results changed, so number {index} is no longer {_short(expected)}. Say read the results."


_DOWNLOAD_SUFFIXES = frozenset({"deb", "rpm", "appimage", "exe", "msi", "msix", "dmg", "pkg", "zip", "7z",
                                "rar", "tar", "gz", "bz2", "xz", "iso", "sh", "bat", "cmd", "ps1", "jar", "xpi", "crx"})


def pick_tier(arguments: dict[str, str]) -> int:
    """Installer/archive links require explicit submission approval (REQ-P8-006.2), from code and URL only.

    The destination is an address, or an address line as a results page shows it and OCR reads it
    ("example.com › releases › app.deb"): its last part is then the file's name (s3-download-navigation-tier-1).
    """
    # A long address line is shortened with "…" or "..." on the results page (and OCR may read a "·" after it).
    raw = re.sub(r"(?:\s*(?:…|\.\.\.|·))+\s*$", "", arguments.get("destination", "").strip())
    try:
        path = urllib.parse.unquote(urllib.parse.urlsplit(raw).path).casefold()
    except ValueError:
        return 3
    # OCR reads the results page's separator as ›, » or >.
    shown = re.split(r"\s+[›»>]\s+", raw.strip())[-1].casefold() if re.search(r"\s[›»>]\s", raw) else ""
    return 3 if any(part.rsplit(".", 1)[-1] in _DOWNLOAD_SUFFIXES for part in (path, shown) if "." in part) else 1


def downloads_now(ctx: Any) -> frozenset[str] | None:
    """The names in the Downloads folder now (a file still arriving included), None when it cannot be listed."""
    from pathlib import Path

    from voice_os.folders import FOLDERS

    folder = Path(getattr(ctx, "home", None) or Path.home()) / FOLDERS["downloads"]
    try:
        return frozenset(path.name for path in folder.iterdir() if not path.name.startswith("."))
    except OSError:
        return None


def saved_since(ctx: Any, before: frozenset[str] | None) -> str:
    """A file Firefox put in Downloads since ``before`` was listed (its name without a partial ending), or "": a
    navigation that downloads opens no page, and is then said and logged as a download, not as a page that did not
    open (s3-download-navigation-tier-1)."""
    after = downloads_now(ctx)
    if before is None or after is None:
        return ""
    new = sorted(after - before)
    if not new:
        return ""
    return re.sub(r"\.(?:part|crdownload|partial|download)$", "", new[0], flags=re.IGNORECASE)


def valid_pick(arguments: dict[str, object]) -> bool:
    if arguments.get("index") not in {"1", "2", "3", "4", "5", "6", "7", "8", "9", "10", "last"}:
        return False
    address = arguments.get("destination")
    if address is None:
        return True
    if not isinstance(address, str):
        return False
    try:
        url = urllib.parse.urlsplit(address)
        return url.scheme in {"http", "https"} and bool(url.hostname) and not url.username and not url.password
    except ValueError:
        return False


def bind_pick_result(arguments: dict[str, str], ctx: Any) -> str:
    """Read an available Bridge destination before approval; never navigate or click during binding.

    Without the Bridge the existing OCR path stays usable, but a later exact installer/archive link is refused by
    run_pick_result unless this binder included that exact address in the approval's arguments.
    """
    if "destination" in arguments:
        return ""
    wid = target_browser(ctx.desktop)
    if wid is None:
        return ""
    page = _bridge_snapshot(ctx, wid)
    if page is None or not search_address(str(getattr(page, "url", ""))):
        return ""
    # The action may navigate back from an article to the search before reading results. Its settling and final
    # click checks must observe that current page, never reuse this pre-approval observation.
    if indistinct_results(page):
        return ""
    found = web_results_from(page)
    raw = arguments.get("index", "")
    index = len(found) if raw == "last" else int(raw) if raw.isdigit() else 0
    if 1 <= index <= len(found) and pick_tier({"destination": found[index - 1].address}) >= 3:
        arguments["destination"] = found[index - 1].address
    return ""


def _download_said(title: str, saved: str) -> str:
    return (f"{_short(title)} opened no page: Firefox saved a file, {saved}, to your Downloads folder. I did not "
            "open it.")


def _destination_changed(arguments: dict[str, str], actual: str) -> bool:
    bound = arguments.get("destination")
    if bound:
        return bound != actual
    return pick_tier({"destination": actual}) >= 3


def run_pick_result(arguments: dict[str, str], ctx: Any) -> str:
    for stale in ("pick_address", "pick_check", "pick_title"):
        ctx.notes.pop(stale, None)
    fetched = _fetched(ctx)
    if fetched is not None:
        return _pick_fetched(arguments, ctx, fetched)
    wid, found, problem = _read_results(ctx)
    if problem or wid is None:
        return problem
    desktop = ctx.desktop
    before = _title(desktop, wid) or ""
    web = "duckduckgo" in before.casefold()
    raw = arguments["index"]
    index = len(found) if raw == "last" else int(raw)
    found, scrolled = _more_results(ctx, wid, found, index, web)
    if index > len(found):
        if scrolled:
            desktop.scroll(wid, scrolled, down=False)
        return f"I can see {_count(len(found), web)}. Say a number up to {len(found)}, or scroll down."
    index = _moved_to(arguments, found, index)
    chosen = found[index - 1]
    if _destination_changed(arguments, chosen.address):
        if chosen.screen is None and pick_tier({"destination": chosen.address}) >= 3:
            # Read from the screen: no exact address to approve, so a file download is never clicked.
            return f"{_short(chosen.title)} downloads a file, so I did not click it."
        if chosen.screen is None:
            return ("That result's address differs from the one I checked, so I did not click it. Say which result "
                    "to open again.")
        return "That result's destination changed or needs approval. Say which result to open again."
    changed = _not_expected(arguments, chosen.title, index)
    if changed:
        if scrolled:
            desktop.scroll(wid, scrolled, down=False)
        return changed
    active = desktop.active_window()
    if active is None or active.id != wid:
        return "Firefox lost focus, so I did not click."
    ctx.cancel.check()
    ctx.notes["pick"] = chosen.title
    ctx.notes.pop("pick_check", None)
    held = downloads_now(ctx)
    if chosen.screen is not None:
        # The add-on's exact place of the link, in screen pixels, read again just before the click: the link with
        # this exact destination, wherever it is now.
        current = _held_target(ctx, wid, chosen)
        if current is None or current.screen is None:
            return f"{_short(chosen.title)} is no longer on the page, so I did not click. Say read the results."
        ctx.cancel.check()
        chosen = current
        if _destination_changed(arguments, chosen.address):
            return "That result's destination changed or needs approval. Say which result to open again."
        # The pointer is already on the link, so the click's own glide does not move it: the press is at the place
        # read last (bridge/relocate-then-glide).
        desktop.click(*current.screen)
    else:
        desktop.click_word(wid, chosen.target)
    same = opened_result if web else resembles
    title = _wait_page(desktop, wid, before, chosen.title, ctx.cancel, same)
    if not title:
        saved = saved_since(ctx, held)
        if saved:
            ctx.notes["pick_download"] = saved
            return _download_said(chosen.title, saved)
        return f"{_short(chosen.title)} did not open."
    if web and robot_check(title):
        # Back to the results from here too, so the next result can be tried.
        ctx.notes["web_pick"] = (wid, page_name(title), scrolled)
        return f"{_short(chosen.title)} asks for a robot check, which I do not answer. Try another result."
    if web:
        return _judged_pick(ctx, wid, chosen, before, title, scrolled)
    if not same(chosen.title, title):
        return f"A different page opened: {_short(page_name(title))}."
    return f"Playing {_short(page_name(title))}."


def _observe(ctx: Any, wid: int, title: str, read_bar: bool) -> Any:
    """What Firefox shows in ``wid`` now (voice_os.pageverify.Observed): from the bridge add-on when it reports the
    page (address, tab, recent places, loading), else the window title, and the address bar only when ``read_bar``
    (that read presses keys in Firefox, so it is done only when the title cannot decide)."""
    from voice_os.pageverify import Observed

    snapshot = _bridge_snapshot(ctx, wid)
    if snapshot is not None:
        tab = getattr(snapshot, "tab", None)
        return Observed(title=title, url=str(snapshot.url), history=tuple(getattr(tab, "history", ()) or ()),
                        tab_id=getattr(tab, "id", None), loading=bool(getattr(tab, "loading", False)),
                        url_source="browser bridge")
    if not read_bar:
        return Observed(title=title)
    actual, _problem = read_address(ctx, wid)
    return Observed(title=title, url=actual, url_source="address bar" if actual else "")


def _judged_pick(ctx: Any, wid: int, chosen: Result, before: str, title: str, scrolled: int) -> str:
    """The web result's page judged by every signal there is (voice_os.pageverify): the address, the title, the
    tab. Success is said only on a SUCCESS; an UNCERTAIN page is said to be unconfirmed, never opened."""
    from voice_os.pageverify import Expected, Verdict, judge

    page = ctx.notes.get("results_page") if chosen.screen is not None else None
    before_url, tab_id, before_history = page if isinstance(page, tuple) and len(page) == 3 else ("", None, None)
    expected = Expected(title=chosen.title, address=chosen.address, exact=chosen.screen is not None,
                        before_title=before, before_url=str(before_url or ""), tab_id=tab_id,
                        before_history=before_history)
    observed = _observe(ctx, wid, title, read_bar=False)
    check = judge(expected, observed)
    failed = check.signal("error page") is not None
    if not observed.url and chosen.address and not failed:
        # The add-on did not report the page: a second signal, the address Firefox shows against the result's own,
        # also when the title alone agrees (a mirror or ad can copy a title exactly, tests/T3). A document (a PDF)
        # names itself, not the result, so only its address can (live, 2026-11-03). An error page's title has
        # decided: Firefox keeps the address it tried there, so the address bar cannot help.
        observed = _observe(ctx, wid, title, read_bar=True)
        check = judge(expected, observed)
    ctx.notes["pick_check"] = check
    ctx.notes["pick_title"] = title
    shown = _short(page_name(title))
    if check.verdict is Verdict.SUCCESS:
        # Back returns to the results where they were scrolled to; the next pick scrolls up that much first.
        ctx.notes["web_pick"] = (wid, chosen.title, scrolled)
        address = check.signal("address")
        if address is not None and address.agrees and observed.url:
            # Said, logged and remembered only as source_link gives it: an address it refuses is not named at all.
            place = source_link(observed.url)
            if not place:
                return f"Opened {_short(chosen.title)}."
            ctx.notes["pick_address"] = place
            return f"Opened {_short(chosen.title)}, at {place}."
        if not observed.url:
            # The title matched and nothing could read the address: said so, never as a checked page (tests/T3).
            return f"Opened {shown} (I could not check its address)."
        return f"Opened {shown}."
    if check.verdict is Verdict.UNCERTAIN:
        # Back from here too, so the next result can be tried.
        ctx.notes["web_pick"] = (wid, page_name(title), scrolled)
        return f"A page opened, {shown}, but I cannot confirm it is the result I picked: {check.reason}."
    if check.signal("error page") is not None:
        # Back from here too, so the next result can be tried.
        ctx.notes["web_pick"] = (wid, page_name(title), scrolled)
        return f"{_short(chosen.title)} did not open: Firefox shows {shown}. Try another result."
    if _DOCUMENT_TITLE.search(title):
        return (f"A document opened, titled {shown}. Neither its title nor its address confirms it is the one "
                "I picked.")
    return f"A different page opened: {shown}."


_DOCUMENT_TITLE = re.compile(r"\.(?:pdf|dvi|ps)\b|\bPDF\b", re.IGNORECASE)


def verify_pick_result(_arguments: dict[str, str], ctx: Any, said: str) -> tuple[bool, str]:
    expected = ctx.notes.get("pick")
    if not said.startswith(("Playing ", "Opened ")) or not isinstance(expected, str):
        return False, said
    active = ctx.desktop.active_window()
    title = "" if active is None else (active.title or "")
    if said.startswith("Playing "):
        return "youtube" in title.casefold() and resembles(expected, title), title
    from voice_os.pageverify import Judgement, Verdict

    check = ctx.notes.get("pick_check")
    if isinstance(check, Judgement):
        # Judged on every signal when it opened (pageverify); here, that the page is still the one judged.
        still = title == ctx.notes.get("pick_title")
        address = check.signal("address")
        # Verified on the title alone, with the weaker proof named in the trail (tests/T3): no address was read.
        unchecked = "address unchecked; " if address is None or address.agrees is None else ""
        return (check.verdict is Verdict.SUCCESS and still,
                unchecked + check.evidence() + ("" if still else f"; the window now says {title}"))
    return opened_result(expected, title), title


# "read the results" lists at least this many when there are more: the answer box can leave one result on the first
# screen (live, 2026-11-01), and "open the second result" finds the second one below it anyway. At most LIST_MOST.
LIST_AT_LEAST = 3
LIST_MOST = 10


def run_list_results(arguments: dict[str, str], ctx: Any) -> str:
    """The results in order, found the way a pick finds its result (_more_results), so the numbers said are the
    numbers "open the third result" uses. ``count`` ("read the first five results", voice_os.resultlist) asks
    for that many; the page is scrolled back to where the results start afterwards."""
    count = int(arguments.get("count") or 0)
    fetched = _fetched(ctx)
    if fetched is not None:
        shown_titles = [result.title for result in fetched[: count or LIST_MOST]]
        ctx.notes["results"] = shown_titles
        listed = " ".join(f"{number}: {_short(title)}." for number, title in enumerate(shown_titles, start=1))
        what = "videos" if "youtube.com/watch" in fetched[0].url else "results"
        if count and len(fetched) >= count:
            return f"The first {count} {what}. {listed} Say open the first one, or another number."
        return f"I can see {len(fetched)} {what}. {listed} Say open the first one, or another number."
    wid, found, problem = _read_results(ctx)
    if problem or wid is None:
        return problem
    web = "duckduckgo" in (_title(ctx.desktop, wid) or "").casefold()
    found, scrolled = _more_results(ctx, wid, found, count or LIST_AT_LEAST, web)
    if scrolled:
        # Back where the results start: a pick counts from the first result on the screen.
        ctx.cancel.check()
        ctx.desktop.scroll(wid, scrolled, down=False)
    shown = found[: count or LIST_MOST]
    ctx.notes["results"] = [result.title for result in shown]
    listed = " ".join(f"{number}: {_short(result.title)}." for number, result in enumerate(shown, start=1))
    noun = "results" if web else "videos"
    head = (f"The first {count} {noun}." if count and len(found) >= count
            else f"I can see {_count(len(found), web=web)}.")
    if web:
        return f"{head} {listed} Say open the first result, or another number."
    return f"{head} {listed} Say play the first video, or another number."


def verify_list_results(_arguments: dict[str, str], ctx: Any, said: str) -> tuple[bool, str]:
    titles = ctx.notes.get("results")
    if not isinstance(titles, list) or not titles:
        return False, said
    return all(_short(title) in said for title in titles), f"{len(titles)} titles read"


# Query and fragment names whose values may be private (sign-in links, signed downloads): dropped from a saved link.
# A whole name or a part of one between "_", "-" or "." ("access_token", "X-Amz-Signature"), so "author" and
# "zipcode" stay.
_PRIVATE_NAME = re.compile(r"(?:^|[_.-])(?:token|key|apikey|secret|password|passwd|pwd|auth|session|sessionid|sid|sig|"
                           r"signature|code|credential|otp|jwt)(?:$|[_.-])", re.IGNORECASE)
MAX_ADDRESS = 2048
# Addresses that are themselves a credential (S3 2026-11-11 memory/sanitizer-blocklist-gaps): whoever holds a webhook
# address can post with it, and a reset, sign-in, invitation or verification link carries its one-time key in the path.
# A blocklist cannot know every shape, so this covers the known webhook hosts and paths, a path segment shaped like a
# key (24 or more letters and digits with upper case, lower case and digits mixed), and a segment of 16 or more letters
# and digits after a path word that names such a link.
_WEBHOOK_HOSTS = ("hooks.slack.com", "hooks.zapier.com", "webhook.office.com", "maker.ifttt.com")
_WEBHOOK_PATH = re.compile(r"/webhooks?/(?=[^/]*[0-9])[^/]{8,}", re.IGNORECASE)
_KEY_SEGMENT = re.compile(r"(?=[A-Za-z0-9]*[a-z])(?=[A-Za-z0-9]*[A-Z])(?=[A-Za-z0-9]*[0-9])[A-Za-z0-9]{24,}")
_ONE_TIME_WORD = re.compile(r"reset|passw|token|verif|confirm|invit|magic|login|log-in|signin|sign-in|auth|activat|"
                            r"unsubscribe|secret|apikey|api-key|api_key|session|recover", re.IGNORECASE)
_ONE_TIME_KEY = re.compile(r"(?=[A-Za-z0-9_-]*[0-9])[A-Za-z0-9_-]{16,}")


def secret_address(parts: urllib.parse.SplitResult) -> bool:
    """True when an address's host or path is itself a credential: a webhook, or a path segment that holds a key
    (above); its query and fragment are judged by _public."""
    host = (parts.hostname or "").casefold().rstrip(".")
    if any(host == known or host.endswith("." + known) for known in _WEBHOOK_HOSTS):
        return True
    if _WEBHOOK_PATH.search(parts.path):
        return True
    segments = [urllib.parse.unquote(segment) for segment in parts.path.split("/") if segment]
    for index, segment in enumerate(segments):
        if _KEY_SEGMENT.fullmatch(segment):
            return True
        if _ONE_TIME_KEY.fullmatch(segment) and any(_ONE_TIME_WORD.search(word) for word in segments[:index]):
            return True
    return False


def _public(part: str) -> str:
    """``name=value&…`` without the pairs whose name looks private; other text is kept as it was written."""
    if "=" not in part:
        return part
    kept = [pair for pair in part.split("&") if pair and not _PRIVATE_NAME.search(pair.split("=", 1)[0])]
    return "&".join(kept)


def replay_link(text: str) -> str:
    """A remembered page's address as "open it again" may replay it: https, host and path only. A query or fragment
    (a confirm, unsubscribe or one-time link's token) is never sent again on a spoken "again"
    (s3-open-again-replays-query); "" when the address is not https."""
    link = source_link(text)
    if not link.startswith("https://"):
        return ""
    parts = urllib.parse.urlsplit(link)
    return urllib.parse.urlunsplit((parts.scheme, parts.netloc, parts.path or "/", "", ""))


def source_link(text: str) -> str:
    """A web address fit to write next to a page's summary: http or https, one line, without a user name or
    password and without query values whose names look private; "" when ``text`` is no such address, or when the
    address is itself a credential (secret_address: a webhook, a key in the path)."""
    from voice_os.llm import scrub

    raw = text.strip()
    if not raw or len(raw) > MAX_ADDRESS or any(char.isspace() or ord(char) < 32 for char in raw):
        return ""
    try:
        parts = urllib.parse.urlsplit(raw)
        port = parts.port
    except ValueError:
        return ""
    if parts.scheme.casefold() not in {"http", "https"} or not parts.hostname or secret_address(parts):
        return ""
    host = (f"[{parts.hostname}]" if ":" in parts.hostname else parts.hostname) + (f":{port}" if port else "")
    link = urllib.parse.urlunsplit((parts.scheme.casefold(), host, parts.path, _public(parts.query),
                                    _public(parts.fragment)))
    # A key in the path itself (rare) withholds the whole address.
    return link if scrub(link) == link else ""


# Clipboard reads, 50 ms apart, after the copy key in the address bar.
ADDRESS_READS = 8


def read_address(ctx: Any, wid: int) -> tuple[str, str]:
    """The address of the page in Firefox window ``wid``, and "" or why it could not be read. Nothing is invented.

    From the bridge add-on when it reports this window's page (no keys). Otherwise from the address bar
    (``bar_text``). Escape then closes the address bar's list, only after an address was read there.
    """
    reported = getattr(getattr(ctx, "screen", None), "page_address", None)
    if callable(reported):
        try:
            link = source_link(str(reported(wid) or ""))
        except Exception:
            link = ""
        if link:
            return link, ""
    copied, problem = bar_text(ctx, wid)
    if problem:
        return "", problem
    link = source_link(copied)
    if not link:
        return "", "the address bar gave no web address"
    if _in_front(ctx.desktop, wid):
        ctx.desktop.key("Escape")
    return link, ""


def _in_front(desktop: Any, wid: int) -> bool:
    try:
        active = desktop.active_window()
        return active is not None and active.id == wid and wid in desktop.windows_by_class("firefox")
    except Exception:
        return False


def bar_text(ctx: Any, wid: int) -> tuple[str, str]:
    """What Firefox's address bar in ``wid`` holds, and "" or why it could not be read.

    Ctrl+L, then Ctrl+Insert, Firefox's copy key, which means nothing to a terminal (voice_os.copying), with a
    placeholder on the clipboard first; the clipboard is put back as it was whatever happens. Each key goes only
    after ``wid`` is proved to be the active Firefox window. When Ctrl+L does not reach the bar (a page that takes
    the key), nothing is selected, the placeholder stays, and the answer is "the address bar gave no web address".
    """
    from voice_os.copying import PLACEHOLDER

    desktop = ctx.desktop
    save = getattr(desktop, "save_clipboard", None)
    if not callable(save):
        return "", "the clipboard cannot be read here"
    if not _in_front(desktop, wid):
        return "", "Firefox was not in front"
    previous = save()
    if previous is None:
        return "", "the clipboard could not be read, so I left it alone"
    copied = PLACEHOLDER
    try:
        desktop.set_clipboard_text(PLACEHOLDER)
        for combo in ("ctrl+l", "ctrl+Insert"):
            ctx.cancel.check()
            if not _in_front(desktop, wid):
                return "", "Firefox lost focus"
            desktop.key(combo)
            time.sleep(0.2 if combo == "ctrl+l" else 0.05)
        for _ in range(ADDRESS_READS):
            copied = str(desktop.clipboard_text() or "")
            if copied != PLACEHOLDER:
                break
            time.sleep(0.05)
    except Cancelled:
        raise
    except Exception:
        return "", "the address bar could not be read"
    finally:
        desktop.restore_clipboard(previous)
    if copied == PLACEHOLDER:
        return "", "the address bar gave no web address"
    return copied.strip(), ""
