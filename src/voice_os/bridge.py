"""Structured page access for Firefox: a paired add-on reports a page's controls, so clicks need no OCR there.

Snap Firefox is outside the accessibility tree, so on web pages Voice OS
reads words from the screen and cannot see icon buttons. The Voice OS Bridge
add-on (browser-extension/voice-os-bridge, installed only by you) reports the
active tab's controls: role, accessible name and box. It talks to this module
over HTTP on 127.0.0.1 only, and only after pairing with a token that Voice
OS keeps in state/browser-bridge.token (mode 600). The add-on asks for work
(long poll); Voice OS never reaches into the browser. Requests must name the
loopback host (no DNS rebinding), carry the token, and come from no web page
origin; bodies are size-limited and every field is checked, because page
content is untrusted: a name is data to match the words you said, never an
instruction. The add-on only reads; clicking stays with voice_os.clicks,
which checks tiers on the words and re-reads the controls just before it
clicks. BridgedScreen gives the click path these controls for Firefox
windows whose page title matches, and the accessibility tree otherwise.
"""

from __future__ import annotations

import hmac
import json
import math
import os
import secrets
import threading
import time
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

from voice_os.a11y import Control
from voice_os.paths import STATE, private_dir

TOKEN_FILE = STATE / "browser-bridge.token"
PORT = 47863
MAX_BODY = 512_000
MAX_ELEMENTS = 400
MAX_NAME = 200
MAX_TEXT = 2000
POLL_SECONDS = 20.0
# The add-on counts as connected while it has asked for work this recently.
CONNECTED_SECONDS = 45.0
ROLES = frozenset({"button", "link", "textbox", "searchbox", "checkbox", "radio", "combobox", "menuitem", "tab",
                   "option", "switch"})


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


@dataclass(frozen=True)
class Snapshot:
    """One tab's controls as the add-on saw them; coordinates in CSS pixels of the visible page."""

    url: str
    title: str
    screen_x: float
    screen_y: float
    ratio: float
    elements: tuple[Element, ...]


def _number(value: Any, low: float, high: float) -> float | None:
    if isinstance(value, bool) or not isinstance(value, int | float):
        return None
    number = float(value)
    return number if math.isfinite(number) and low <= number <= high else None


def _text(value: Any, limit: int) -> str | None:
    if not isinstance(value, str) or len(value) > limit:
        return None
    return " ".join(value.split())


def parse_snapshot(data: Any) -> Snapshot | str:
    """A checked snapshot, or why the add-on's report was refused as a whole."""
    if not isinstance(data, dict):
        return "the report was not an object"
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
        if width <= 0 or height <= 0:
            continue
        elements.append(Element(str(role), name, x, y, width, height, disabled, href))
    return Snapshot(url, title, screen_x, screen_y, ratio, tuple(elements))


def controls_from(snapshot: Snapshot) -> list[Control]:
    """Enabled, named controls in screen pixels, as the accessibility tree reports them elsewhere."""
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
        self._results: dict[str, Snapshot | str] = {}
        self._open: set[str] = set()
        self._server: ThreadingHTTPServer | None = None

    def start(self) -> int:
        """Serve on 127.0.0.1 in a daemon thread; the port actually bound (0 picks a free one)."""
        bridge = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *_args: Any) -> None:
                pass

            def do_GET(self) -> None:
                bridge._handle(self, "GET")

            def do_POST(self) -> None:
                bridge._handle(self, "POST")

        self._server = ThreadingHTTPServer(("127.0.0.1", self.port), Handler)
        self._server.daemon_threads = True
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

    def snapshot(self, timeout: float = 2.0) -> Snapshot | str:
        """The active tab's controls, or why there are none (not connected, timed out, refused report)."""
        if not self.connected:
            return "The browser bridge add-on is not connected."
        request = uuid.uuid4().hex
        with self._lock:
            self._asked.append(request)
            self._open.add(request)
            self._lock.notify_all()
            end = time.monotonic() + timeout
            while request not in self._results:
                left = end - time.monotonic()
                if left <= 0:
                    self._open.discard(request)
                    if request in self._asked:
                        self._asked.remove(request)
                    return "The browser bridge add-on did not answer in time."
                self._lock.wait(left)
            self._open.discard(request)
            return self._results.pop(request)

    def _allowed(self, handler: BaseHTTPRequestHandler) -> bool:
        host = handler.headers.get("Host", "")
        if host not in {f"127.0.0.1:{self.port}", f"localhost:{self.port}"}:
            return False
        origin = handler.headers.get("Origin")
        if origin is not None and not origin.startswith("moz-extension://"):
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

    def _handle(self, handler: BaseHTTPRequestHandler, method: str) -> None:
        if not self._allowed(handler):
            self._reply(handler, 403)
            return
        if method == "GET" and handler.path == "/v1/poll":
            self.last_seen = self.clock()
            with self._lock:
                end = time.monotonic() + POLL_SECONDS
                while not self._asked and time.monotonic() < end:
                    self._lock.wait(end - time.monotonic())
                request = self._asked.pop(0) if self._asked else ""
            self.last_seen = self.clock()
            if request:
                self._reply(handler, 200, {"id": request, "kind": "snapshot"})
            else:
                self._reply(handler, 204)
            return
        if method == "POST" and handler.path == "/v1/result":
            length = int(handler.headers.get("Content-Length") or 0)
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


class BridgedScreen:
    """A Screen whose accessible controls come from the add-on for Firefox pages; everything else is delegated."""

    def __init__(self, screen: Any, bridge: BrowserBridge, desktop: Any) -> None:
        self._screen = screen
        self.bridge = bridge
        self.desktop = desktop

    def __getattr__(self, name: str) -> Any:
        return getattr(self._screen, name)

    def accessible_controls(self, wid: int, wait: float = 2.0) -> list[Any]:
        controls = self.page_controls(wid)
        if controls is not None:
            return controls
        return list(self._screen.accessible_controls(wid, wait))

    def page_controls(self, wid: int) -> list[Control] | None:
        """The page's controls when ``wid`` is the Firefox window the add-on reported; None otherwise."""
        found = self._snapshot(wid)
        return None if found is None else controls_from(found)

    def page_snapshot(self, wid: int) -> Snapshot | None:
        """The add-on's report of the page in Firefox window ``wid``: its address, title and controls; None when the
        add-on does not report this window's page now."""
        return self._snapshot(wid)

    def page_address(self, wid: int) -> str | None:
        """The address of the page the add-on reported for window ``wid`` (a saved summary's source); None otherwise."""
        found = self._snapshot(wid)
        return None if found is None else found.url

    def _snapshot(self, wid: int) -> Snapshot | None:
        """The add-on's report when it is about the page in Firefox window ``wid``: its title and its place match."""
        from voice_os.dictation import classify

        try:
            if classify(self.desktop.wm_class(wid))[0] != "browser" or not self.bridge.connected:
                return None
            title = str(self.desktop.title(wid) or "")
            left, top, width, height = self.desktop.geometry(wid)
        except Exception:
            return None
        found = self.bridge.snapshot()
        if isinstance(found, str) or not found.title or not title.startswith(found.title):
            return None
        x, y = found.screen_x * found.ratio, found.screen_y * found.ratio
        # The page must sit inside this window: a report from another Firefox window is not used.
        if not (left <= x <= left + width and top <= y <= top + height):
            return None
        return found
