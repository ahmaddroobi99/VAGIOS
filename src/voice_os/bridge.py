"""Structured page access for Firefox: a paired add-on reports a page's controls, so clicks need no OCR there.

Snap Firefox is outside the accessibility tree, so on web pages Voice OS
reads words from the screen and cannot see icon buttons. The Voice OS Bridge
add-on (browser-extension/voice-os-bridge, installed only by you) reports the
active tab's controls: role, accessible name and box. It talks to this module
over HTTP on 127.0.0.1 only, and only after pairing with a token that Voice
OS keeps in state/browser-bridge.token (mode 600). The add-on asks for work
(long poll); Voice OS never reaches into the browser. Requests must name the
loopback host (no DNS rebinding), carry the token, and come from no web page
origin. Before the add-on sends its token or a page, Voice OS proves that it
holds the token too: it answers the add-on's fresh nonce with an HMAC (RFC
2104) of it under the token (``proof``, ``POST /v1/challenge``), so a program
that took the port gets neither. Bodies are size-limited and every field is checked, because page
content is untrusted: a name is data to match the words you said, never an
instruction. The add-on only reads; clicking stays with voice_os.clicks,
which checks tiers on the words and re-reads the controls just before it
clicks. BridgedScreen gives the click path these controls for Firefox
windows whose page title matches, and the accessibility tree otherwise.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import math
import os
import re
import secrets
import select
import socket
import threading
import time
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from voice_os.a11y import Control
from voice_os.paths import STATE, private_dir

TOKEN_FILE = STATE / "browser-bridge.token"
PORT = 47863
MAX_BODY = 512_000
MAX_ELEMENTS = 400
MAX_NAME = 200
# A control's dialog or form: its name and the path the form sends to.
MAX_CONTEXT = 400
# What a control shows: 200 characters, then each further word once, up to 200 more (content.js shownOf).
MAX_SHOWN = 420
MAX_TEXT = 2000
POLL_SECONDS = 20.0
# How long a connection may sit silent before the server closes it (a long poll answers within POLL_SECONDS).
HANDLER_SECONDS = 30.0
# Connections served at once, as the console (voice_os.console.server); one more is closed at once and never given
# a thread (FINAL_SECURITY_REVIEW S11). The add-on holds one or two.
MAX_CONNECTIONS = 32
# The add-on counts as connected while it has asked for work this recently.
CONNECTED_SECONDS = 45.0
ROLES = frozenset({"button", "link", "textbox", "searchbox", "checkbox", "radio", "combobox", "menuitem", "tab",
                   "option", "switch"})
# What Voice OS may ask the add-on for: the page's controls, or its readable text (with the controls).
KINDS = frozenset({"snapshot", "text"})
MAX_HEADINGS = 200
MAX_PAGE_TEXT = 40000
MAX_HISTORY = 6
# The largest character limit a field may report (content.js limitOf).
MAX_LIMIT = 1_000_000
# The server's proof of the pairing token (p7-p8 NFR-002.3): what the add-on asks with, and what is signed.
MAX_CHALLENGE = 256
NONCE = re.compile(r"[0-9a-f]{64}")
PROOF_CONTEXT = "voice-os-bridge/v1/server-proof"


@dataclass(frozen=True)
class Element:
    role: str
    name: str
    x: float
    y: float
    width: float
    height: float
    disabled: bool
    # Where a link leads: scheme, host and path, as the add-on reports them; "" for other controls.
    href: str = ""
    # The words the control shows when the page named it otherwise ("Place order" on a button the page labels
    # "Learn more"), and the name of the dialog or form it is in with the path that form sends to. Page text: it
    # only ever raises a click's tier (voice_os.clicks), never names the control.
    text: str = ""
    context: str = ""
    # A text field's character limit as the page sets it (0: none said), and whether it has the focus (base
    # SPEC-8.6: a drafted answer can be made to fit the field). Its label is ``name``; its value is never sent.
    limit: int = 0
    focused: bool = False


@dataclass(frozen=True)
class Tab:
    """Which tab the add-on reported, from Firefox's own tab list: its id (stable while it is open), its window, its
    place among that window's ``count`` tabs, whether it is still loading, and where it has been lately (scheme,
    host and path, oldest first), so a redirect can be told from a wrong page."""

    id: int
    window_id: int
    index: int
    count: int
    loading: bool
    history: tuple[str, ...]


@dataclass(frozen=True)
class Heading:
    """A heading of the page's text: its level (1–6), words, and top edge in CSS pixels of the visible page (negative
    above the view); ``visible`` when some of it is in view."""

    level: int
    name: str
    y: float
    visible: bool


@dataclass(frozen=True)
class Snapshot:
    """One tab's controls as the add-on saw them; coordinates in CSS pixels of the visible page.

    ``reader`` is "page" when the page itself answered, "tab" when only Firefox's tab list did (a PDF in Firefox's
    viewer, a page still loading): then there are no controls, and the place is the window's corner. ``headings``
    and ``text`` come only with a text report (kind "text"). ``view_width`` and ``view_height`` are the visible
    page's size (0 when an older add-on did not send it); each control's box is then its part inside the view, and
    a control wholly outside it is left out, so a click at a box's centre stays on the page
    (bridge/centre-outside-viewport). The page's ``url`` is its whole address, used to check where Firefox is;
    anything said or saved goes through voice_os.pagecontrol.source_link first.
    """

    url: str
    title: str
    screen_x: float
    screen_y: float
    ratio: float
    elements: tuple[Element, ...]
    tab: Tab | None = None
    reader: str = "page"
    headings: tuple[Heading, ...] = ()
    text: str = ""
    view_height: float = 0.0
    view_width: float = 0.0


def _plain_place(value: Any) -> bool:
    """A link destination or history entry as the add-on sends them: a web or file address, no query, no fragment."""
    return (isinstance(value, str) and 0 < len(value) <= MAX_TEXT
            and value.startswith(("https://", "http://", "file://")) and not any(mark in value for mark in "?# \t\n"))


def _integer(value: Any, low: int, high: int) -> int | None:
    if isinstance(value, bool) or not isinstance(value, int):
        return None
    return value if low <= value <= high else None


def parse_tab(data: Any) -> Tab | str:
    """The add-on's facts about the reported tab, checked; or why they were refused."""
    if not isinstance(data, dict):
        return "the tab facts were not an object"
    tab_id, window_id = _integer(data.get("id"), 0, 2**31), _integer(data.get("window_id"), -1, 2**31)
    index, count = _integer(data.get("index"), 0, 10000), _integer(data.get("count"), 1, 10000)
    status, history = data.get("status"), data.get("history", [])
    if tab_id is None or window_id is None or index is None or count is None or index >= count:
        return "the tab facts were missing or out of range"
    if status not in {"loading", "complete"}:
        return "the tab's state was not loading or complete"
    if not isinstance(history, list) or len(history) > MAX_HISTORY or not all(_plain_place(item) for item in history):
        return "the tab's history was not a short list of plain addresses"
    return Tab(tab_id, window_id, index, count, status == "loading", tuple(str(item) for item in history))


def _headings(raw: Any) -> tuple[Heading, ...] | str:
    if not isinstance(raw, list) or len(raw) > MAX_HEADINGS:
        return "the report's headings were not a short list"
    found: list[Heading] = []
    for item in raw:
        if not isinstance(item, dict):
            return "a heading in the report was not an object"
        level, name = _integer(item.get("level"), 1, 6), _text(item.get("name"), MAX_NAME)
        y, visible = _number(item.get("y"), -10_000_000, 10_000_000), item.get("visible")
        if level is None or name is None or y is None or not isinstance(visible, bool):
            return "a heading in the report had a field missing, of the wrong kind or out of range"
        if name:
            found.append(Heading(level, name, y, visible))
    return tuple(found)


def _number(value: Any, low: float, high: float) -> float | None:
    if isinstance(value, bool) or not isinstance(value, int | float):
        return None
    number = float(value)
    return number if math.isfinite(number) and low <= number <= high else None


def _text(value: Any, limit: int) -> str | None:
    if not isinstance(value, str) or len(value) > limit:
        return None
    return " ".join(value.split())


def _in_view(x: float, y: float, width: float, height: float, view_width: float,
             view_height: float) -> tuple[float, float, float, float] | None:
    """The part of a box inside the view (a size of 0 is unknown, and that side is not cut); None when none is."""
    left, top, right, bottom = x, y, x + width, y + height
    if view_width > 0:
        left, right = max(left, 0.0), min(right, view_width)
    if view_height > 0:
        top, bottom = max(top, 0.0), min(bottom, view_height)
    if right <= left or bottom <= top:
        return None
    return left, top, right - left, bottom - top


def parse_snapshot(data: Any) -> Snapshot | str:
    """A checked snapshot, or why the add-on's report was refused as a whole."""
    if not isinstance(data, dict):
        return "the report was not an object"
    view_width = _number(data.get("view_width", 0), 0, 100000)
    view_height = _number(data.get("view_height", 0), 0, 100000)
    if view_width is None or view_height is None:
        return "the report's view size was out of range"
    url, title = _text(data.get("url"), MAX_TEXT), _text(data.get("title"), MAX_TEXT)
    screen_x, screen_y = _number(data.get("screen_x"), -20000, 20000), _number(data.get("screen_y"), -20000, 20000)
    ratio = _number(data.get("ratio"), 0.25, 8)
    raw = data.get("elements")
    if url is None or title is None or screen_x is None or screen_y is None or ratio is None:
        return "the report's page fields were missing or out of range"
    if not url.startswith(("https://", "http://", "file://")):
        return "the report was not for a web page"
    if not isinstance(raw, list) or len(raw) > MAX_ELEMENTS:
        return "the report's control list was missing or too long"
    elements: list[Element] = []
    for item in raw:
        if not isinstance(item, dict):
            return "a control in the report was not an object"
        role, name = item.get("role"), _text(item.get("name"), MAX_NAME)
        box = [_number(item.get(key), -100000, 100000) for key in ("x", "y", "width", "height")]
        disabled = item.get("disabled", False)
        if role not in ROLES or name is None or None in box or not isinstance(disabled, bool):
            return "a control in the report had a field missing, of the wrong kind or out of range"
        x, y, width, height = (float(value) for value in box if value is not None)
        href = item.get("href", "")
        if not isinstance(href, str) or len(href) > MAX_TEXT or (href and (
                not href.startswith(("https://", "http://")) or any(mark in href for mark in "?# \t\n"))):
            return "a link in the report had a destination that is not a plain web address"
        shown, around = _text(item.get("text", ""), MAX_SHOWN), _text(item.get("context", ""), MAX_CONTEXT)
        if shown is None or around is None:
            return "a control in the report had words or a dialog that were not text, or too long"
        limit, focused = _integer(item.get("limit", 0), 0, MAX_LIMIT), item.get("focused", False)
        if limit is None or not isinstance(focused, bool):
            return "a field in the report had a character limit or a focus that was not a count or a yes or no"
        seen = _in_view(x, y, width, height, view_width, view_height) if width > 0 and height > 0 else None
        if seen is None:
            continue
        elements.append(Element(str(role), name, *seen, disabled, href, shown, around, limit, focused))
    tab: Tab | None = None
    if data.get("tab") is not None:
        checked = parse_tab(data.get("tab"))
        if isinstance(checked, str):
            return checked
        tab = checked
    reader = data.get("reader", "page")
    if reader not in {"page", "tab"} or (reader == "tab" and elements):
        return "the report said it came from neither the page nor the tab list"
    headings: tuple[Heading, ...] = ()
    if "headings" in data:
        parsed = _headings(data.get("headings"))
        if isinstance(parsed, str):
            return parsed
        headings = parsed
    text = data.get("text", "")
    if not isinstance(text, str) or len(text) > MAX_PAGE_TEXT:
        return "the report's page text was not text, or too long"
    return Snapshot(url, title, screen_x, screen_y, ratio, tuple(elements), tab, str(reader), headings,
                    text.strip(), view_height, view_width)


def controls_from(snapshot: Snapshot) -> list[Control]:
    """Enabled, named controls in screen pixels, as the accessibility tree reports them elsewhere. Each keeps, as
    its ``context``, the words it shows, the path its link leads to and its dialog or form, so a click is judged by
    the control found, not only by the name the page gave it (s1-click-target-from-page-controlled-name)."""
    controls: list[Control] = []
    for item in snapshot.elements:
        if item.disabled or not item.name:
            continue
        scale = snapshot.ratio
        controls.append(Control(
            "push button" if item.role == "button" else item.role,
            item.name,
            round((snapshot.screen_x + item.x) * scale),
            round((snapshot.screen_y + item.y) * scale),
            max(1, round(item.width * scale)),
            max(1, round(item.height * scale)),
            " ".join(part for part in (item.text, urlsplit(item.href).path if item.href else "", item.context)
                     if part),
        ))
    return controls


def ensure_token(path: Path = TOKEN_FILE) -> str:
    """The pairing token, made once (mode 600). A file others can read is replaced."""
    try:
        if path.stat().st_mode & 0o077 == 0:
            token = path.read_text(encoding="ascii").strip()
            if len(token) >= 32:
                return token
    except (OSError, UnicodeError):
        pass
    private_dir(path.parent)
    token = secrets.token_hex(24)
    temporary = path.with_suffix(".new")
    temporary.unlink(missing_ok=True)
    fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "w", encoding="ascii") as stream:
        stream.write(token + "\n")
    temporary.replace(path)
    return token


def proof(token: str, nonce: str, port: int) -> str:
    """HMAC-SHA256 (RFC 2104) keyed with the pairing token over ``nonce|PROOF_CONTEXT|port``, in lower-case hex.
    The port is the pairing line's other half: the right token's answer from a server on another port (a relay, a
    redirect) is not the proof for the port the add-on asked (background.js proofOf works out the same)."""
    message = f"{nonce}|{PROOF_CONTEXT}|{port}".encode()
    return hmac.new(token.encode(), message, hashlib.sha256).hexdigest()


class _Server(ThreadingHTTPServer):
    """A thread per connection while fewer than MAX_CONNECTIONS are served; one more is closed at once."""

    daemon_threads = True

    def __init__(self, address: tuple[str, int], handler: type[BaseHTTPRequestHandler]) -> None:
        self.connections = threading.BoundedSemaphore(MAX_CONNECTIONS)
        super().__init__(address, handler)

    def process_request(self, request: Any, client_address: Any) -> None:
        if not self.connections.acquire(blocking=False):
            self.shutdown_request(request)
            return
        try:
            super().process_request(request, client_address)
        except BaseException:
            self.connections.release()
            raise

    def process_request_thread(self, request: Any, client_address: Any) -> None:
        try:
            super().process_request_thread(request, client_address)
        finally:
            self.connections.release()


class BrowserBridge:
    """The loopback side of the add-on's long poll. ``start()`` serves; ``snapshot()`` asks for one tab's controls."""

    def __init__(self, token: str, port: int = PORT, clock: Callable[[], float] = time.monotonic) -> None:
        if len(token) < 32:
            raise ValueError("pairing token too short")
        self.token = token
        self.port = port
        self.clock = clock
        self.last_seen = -1e9
        self._lock = threading.Condition()
        self._asked: list[str] = []
        self._kinds: dict[str, str] = {}
        self._results: dict[str, Snapshot | str] = {}
        self._open: set[str] = set()
        self._server: ThreadingHTTPServer | None = None

    def start(self) -> int:
        """Serve on 127.0.0.1 in a daemon thread; the port actually bound (0 picks a free one)."""
        bridge = self

        class Handler(BaseHTTPRequestHandler):
            # A connection that sends nothing is closed, not held by a thread for ever.
            timeout = HANDLER_SECONDS

            def log_message(self, *_args: Any) -> None:
                pass

            def do_GET(self) -> None:
                bridge._handle(self, "GET")

            def do_POST(self) -> None:
                bridge._handle(self, "POST")

        self._server = _Server(("127.0.0.1", self.port), Handler)
        self.port = int(self._server.server_address[1])
        threading.Thread(target=self._server.serve_forever, daemon=True).start()
        return self.port

    def stop(self) -> None:
        if self._server is not None:
            self._server.shutdown()
            self._server.server_close()
            self._server = None

    @property
    def connected(self) -> bool:
        return self.clock() - self.last_seen < CONNECTED_SECONDS

    def snapshot(self, timeout: float = 2.0, kind: str = "snapshot") -> Snapshot | str:
        """The active tab's controls (``kind`` "snapshot"), or its readable text with them ("text"); or why there
        are none (not connected, timed out, refused report)."""
        if kind not in KINDS:
            raise ValueError(f"unknown request kind {kind!r}")
        if not self.connected:
            return "The browser bridge add-on is not connected."
        request = uuid.uuid4().hex
        with self._lock:
            self._asked.append(request)
            self._kinds[request] = kind
            self._open.add(request)
            self._lock.notify_all()
            end = time.monotonic() + timeout
            while request not in self._results:
                left = end - time.monotonic()
                if left <= 0:
                    self._open.discard(request)
                    self._kinds.pop(request, None)
                    if request in self._asked:
                        self._asked.remove(request)
                    # Not connected until the add-on asks for work again: the next request is not kept waiting
                    # on an add-on that has gone (bridge/dead-poll-and-stale-connection).
                    self.last_seen = -1e9
                    return "The browser bridge add-on did not answer in time."
                self._lock.wait(left)
            self._open.discard(request)
            self._kinds.pop(request, None)
            return self._results.pop(request)

    def _local(self, handler: BaseHTTPRequestHandler) -> bool:
        """The request names the loopback host and comes from no web page."""
        host = handler.headers.get("Host", "")
        if host not in {f"127.0.0.1:{self.port}", f"localhost:{self.port}"}:
            return False
        origin = handler.headers.get("Origin")
        return origin is None or origin.startswith("moz-extension://")

    def _allowed(self, handler: BaseHTTPRequestHandler) -> bool:
        if not self._local(handler):
            return False
        offered = handler.headers.get("Authorization", "").removeprefix("Bearer ").strip()
        return hmac.compare_digest(offered.encode(), self.token.encode())

    def _reply(self, handler: BaseHTTPRequestHandler, status: int, payload: dict[str, Any] | None = None) -> None:
        data = b"" if payload is None else json.dumps(payload).encode("utf-8")
        handler.send_response(status)
        handler.send_header("Content-Type", "application/json")
        handler.send_header("Content-Length", str(len(data)))
        handler.send_header("Cache-Control", "no-store")
        handler.end_headers()
        if data:
            handler.wfile.write(data)

    def _challenge(self, handler: BaseHTTPRequestHandler) -> None:
        """Prove the token over the add-on's nonce. Asked without the token (a listener shown the token could work
        out any proof itself); it hands out no work and is not the add-on being connected."""
        try:
            length = int(handler.headers.get("Content-Length") or 0)
        except ValueError:
            self._reply(handler, 400)
            return
        if length <= 0 or length > MAX_CHALLENGE:
            self._reply(handler, 413)
            return
        try:
            body = json.loads(handler.rfile.read(length).decode("utf-8"))
        except (ValueError, UnicodeError):
            self._reply(handler, 400)
            return
        nonce = body.get("nonce") if isinstance(body, dict) else None
        if not isinstance(nonce, str) or not NONCE.fullmatch(nonce):
            self._reply(handler, 400)
            return
        self._reply(handler, 200, {"proof": proof(self.token, nonce, self.port)})

    def _handle(self, handler: BaseHTTPRequestHandler, method: str) -> None:
        if method == "POST" and handler.path == "/v1/challenge" and self._local(handler):
            self._challenge(handler)
            return
        if not self._allowed(handler):
            self._reply(handler, 403)
            return
        if method == "GET" and handler.path == "/v1/poll":
            self.last_seen = self.clock()
            with self._lock:
                end = time.monotonic() + POLL_SECONDS
                while not self._asked and time.monotonic() < end:
                    self._lock.wait(end - time.monotonic())
                # A poll whose add-on has gone (Firefox closed, the add-on reloaded) leaves the request for the
                # next poll instead of taking it to a closed connection.
                if not self._asked or _gone(handler):
                    request, kind = "", ""
                else:
                    request = self._asked.pop(0)
                    kind = self._kinds.get(request, "snapshot")
            if not request:
                if not _gone(handler):
                    self.last_seen = self.clock()
                    self._reply(handler, 204)
                return
            try:
                self._reply(handler, 200, {"id": request, "kind": kind})
            except OSError:
                with self._lock:
                    if request in self._open:
                        self._asked.insert(0, request)
                        self._lock.notify_all()
                return
            self.last_seen = self.clock()
            return
        if method == "POST" and handler.path == "/v1/result":
            try:
                length = int(handler.headers.get("Content-Length") or 0)
            except ValueError:
                self._reply(handler, 400)
                return
            if length <= 0 or length > MAX_BODY:
                self._reply(handler, 413)
                return
            try:
                body = json.loads(handler.rfile.read(length).decode("utf-8"))
            except (ValueError, UnicodeError):
                self._reply(handler, 400)
                return
            answered = body.get("id") if isinstance(body, dict) else None
            with self._lock:
                if not isinstance(answered, str) or answered not in self._open or answered in self._results:
                    self._reply(handler, 409)
                    return
                self._results[answered] = parse_snapshot(body.get("snapshot"))
                self._lock.notify_all()
            self.last_seen = self.clock()
            self._reply(handler, 200, {"ok": True})
            return
        self._reply(handler, 404)


def _gone(handler: BaseHTTPRequestHandler) -> bool:
    """The client closed its side: its socket reads as ended (a long poll sends nothing more while it waits)."""
    connection = getattr(handler, "connection", None)
    if not isinstance(connection, socket.socket):
        return False
    try:
        ready, _, _ = select.select([connection], [], [], 0)
        return bool(ready) and connection.recv(1, socket.MSG_PEEK) == b""
    except (OSError, ValueError):
        return True


def wanted(settings: dict[str, object]) -> bool:
    """Off unless you turned it on (./voice-os bridge on): it opens a loopback port."""
    return settings.get("browser_bridge") is True


def start(token_file: Path = TOKEN_FILE, port: int = PORT) -> BrowserBridge | str:
    """The running bridge, or why it could not start (the port in use)."""
    bridge = BrowserBridge(ensure_token(token_file), port=port)
    try:
        bridge.start()
    except OSError as error:
        return f"The browser bridge could not listen on 127.0.0.1:{port}: {error.strerror or error}."
    return bridge


# Firefox's own words after a page's title in its window title: the browser's name and, with Firefox's profile
# manager (seen live), " — <name> profile" right before it. A private window ends "Mozilla Firefox Private Browsing".
_SUFFIX = re.compile(r"(?:\s+[—-]\s+Mozilla Firefox)?")
_PROFILE = re.compile(r" — ([^—]{1,40}\bprofile) — Mozilla Firefox$")
_PRIVATE = re.compile(r"\bPrivate Browsing\s*$", re.IGNORECASE)


def window_shows(window_title: str, page_title: str, profile: str | None = None) -> bool:
    """The Firefox window's title is the page's title, with only Firefox's own suffixes after it: a page titled
    "GitHub" is not the window "GitHub Enterprise Admin — Mozilla Firefox". The words before "Mozilla Firefox" are
    page text unless they are ``profile``, the profile name every Firefox window shows (``firefox_profile``), so a
    page titled "Settings — Edit profile" never passes for a page titled "Settings"."""
    window, page = " ".join(window_title.split()), " ".join(page_title.split())
    if not page or not window.startswith(page):
        return False
    rest = window[len(page):]
    return _SUFFIX.fullmatch(rest) is not None or (profile is not None and rest == f" — {profile} — Mozilla Firefox")


def firefox_profile(titles: list[str]) -> str | None:
    """The profile name in every one of these Firefox window titles, when they all end with the same one; None
    otherwise (no profile, or windows that differ: then words before "Mozilla Firefox" are never Firefox's)."""
    names = {found.group(1) if (found := _PROFILE.search(" ".join(title.split()))) else None for title in titles}
    return next(iter(names)) if len(names) == 1 else None


class BridgedScreen:
    """A Screen whose accessible controls come from the add-on for Firefox pages; everything else is delegated.

    Which source answered is kept, observable: ``last_source`` is "browser bridge" or "accessibility tree", and
    ``last_problem`` why the add-on was not used for the last request ("" when it was, or the window is not
    Firefox). The click path reports them with its evidence (voice_os.clicks.verify_click).
    """

    def __init__(self, screen: Any, bridge: BrowserBridge, desktop: Any) -> None:
        self._screen = screen
        self.bridge = bridge
        self.desktop = desktop
        self.last_source = ""
        self.last_problem = ""
        # Which Firefox window (its own id) each X window was found to be, with the process that drew it, once a
        # report matched it; dropped when the X window leaves the window list or another process owns its id.
        self._firefox_windows: dict[int, tuple[int | None, int]] = {}

    def __getattr__(self, name: str) -> Any:
        return getattr(self._screen, name)

    def accessible_controls(self, wid: int, wait: float = 2.0) -> list[Any]:
        controls = self.page_controls(wid)
        if controls is not None:
            self.last_source = "browser bridge"
            return controls
        self.last_source = "accessibility tree"
        return list(self._screen.accessible_controls(wid, wait))

    def tree_controls(self, wid: int, wait: float = 2.0) -> list[Any]:
        """The window's controls from its accessibility tree alone, never the add-on's: voice_os.perception reads the
        two sources apart and fuses them."""
        return list(self._screen.accessible_controls(wid, wait))

    def page_controls(self, wid: int) -> list[Control] | None:
        """The page's controls when ``wid`` is the Firefox window the add-on reported; None otherwise (also when only
        the tab list answered, as for a PDF: the accessibility tree is tried then)."""
        found = self._snapshot(wid)
        if found is None or found.reader != "page":
            return None
        return controls_from(found)

    def page_snapshot(self, wid: int) -> Snapshot | None:
        """The add-on's report of the page in Firefox window ``wid``: its address, title and controls; None when the
        add-on does not report this window's page now."""
        return self._snapshot(wid)

    def page_text(self, wid: int) -> Snapshot | None:
        """The add-on's text report of the page in Firefox window ``wid`` (headings and the main text, with the
        controls); None when the add-on does not report this window's page, or the page gave no text."""
        found = self._snapshot(wid, "text")
        if found is not None and found.reader == "page" and (found.text or found.headings):
            return found
        if found is not None:
            self.last_problem = "the page gave the add-on no text"
        return None

    def page_address(self, wid: int) -> str | None:
        """The address of the page the add-on reported for window ``wid`` (a saved summary's source); None otherwise."""
        found = self._snapshot(wid)
        return None if found is None else found.url

    def _snapshot(self, wid: int, kind: str = "snapshot") -> Snapshot | None:
        """The add-on's report when it is about the page in Firefox window ``wid``: the window's title is the page's
        title with only Firefox's own suffixes after it, the page sits inside the window, and its tab is in the
        Firefox window this X window was found to be before (bridge/page-identity-checks-loose). A private window is
        never read (bridge/private-windows-not-excluded)."""
        from voice_os.dictation import classify

        self.last_problem = ""
        try:
            if classify(self.desktop.wm_class(wid))[0] != "browser":
                return None
            if not self.bridge.connected:
                self.last_problem = "the add-on is not connected"
                return None
            title = str(self.desktop.title(wid) or "")
            left, top, width, height = self.desktop.geometry(wid)
        except Exception:
            self.last_problem = "the Firefox window could not be read"
            return None
        # The controls are asked for as in the first protocol; only a text report names its kind.
        if _PRIVATE.search(title):
            self.last_problem = "the window is a private window"
            return None
        found = self.bridge.snapshot() if kind == "snapshot" else self.bridge.snapshot(kind=kind)
        if isinstance(found, str):
            self.last_problem = found.rstrip(".").replace("The browser bridge add-on", "the add-on")
            return None
        if not found.title or not window_shows(title, found.title, self._profile(wid, title)):
            self.last_problem = "the add-on reported another tab or window"
            return None
        x, y = found.screen_x * found.ratio, found.screen_y * found.ratio
        # The page must sit inside this window: a report from another Firefox window is not used.
        if not (left <= x <= left + width and top <= y <= top + height):
            self.last_problem = "the add-on reported a page in another window"
            return None
        if found.tab is not None:
            listed, pid = self._window_facts(wid)
            known = self._firefox_windows.get(wid)
            if known is not None and known[0] == pid and known[1] != found.tab.window_id:
                self.last_problem = "the add-on reported a tab in another Firefox window"
                return None
            if listed:
                self._firefox_windows[wid] = (pid, found.tab.window_id)
        return found

    def _profile(self, wid: int, title: str) -> str | None:
        """The profile name all Firefox windows show (only ``wid`` when the windows cannot be listed)."""
        lister = getattr(self.desktop, "firefox_windows", None)
        titles = [title]
        if callable(lister):
            try:
                titles = [str(self.desktop.title(other) or "") for other in lister()] or [title]
            except Exception:
                return None
        return firefox_profile(titles)

    def _window_facts(self, wid: int) -> tuple[bool, int | None]:
        """Whether ``wid`` is still in the window list (bindings of windows no longer listed are dropped), and the
        process that owns it. A desktop without a window list or process names counts as listed, process None."""
        stacking, owner = getattr(self.desktop, "stacking", None), getattr(self.desktop, "pid", None)
        listed, pid = True, None
        try:
            if callable(stacking):
                alive = set(stacking())
                for gone in [other for other in self._firefox_windows if other not in alive]:
                    del self._firefox_windows[gone]
                listed = wid in alive
            if callable(owner):
                pid = int(owner(wid))
        except Exception:
            # Unreadable now: nothing new is bound, and a binding already made still holds.
            known = self._firefox_windows.get(wid)
            return False, None if known is None else known[0]
        return listed, pid
