"""The console's HTTP server: 127.0.0.1 only, GET only, a token on every API request (voice_os.console.security).

Routes:

- ``/`` and ``/static/<file>``: the console's own page (static/), ``/apps/<name>/<file>``: an app's STATIC folder.
- ``/api/health``, ``/api/info``, ``/api/apps``: the server, its state folder and the apps.
- ``/api/live/recent?n=``: the last n traces and runtime log lines, with the cursors a stream continues from.
- ``/api/live/stream?cursor=&panel_cursor=``: Server-Sent Events (text/event-stream) of new traces (``trace``),
  runtime log lines (``panel``), a file replaced or cut short (``reset``) and the cursors after each batch
  (``cursor``), polled every ``poll_seconds``; a comment line every ``heartbeat_seconds`` keeps the connection seen.
  The page reads it with fetch, which can send the token header (EventSource cannot).
- ``/api/dashboard?days=``, ``/api/capabilities``: voice_os.console.dashboard and voice_os.console.catalog.
- ``/api/<app>/<route>``: the app's handler, called with the query arguments.

It only reads: no route runs a capability, approves, types, clicks or starts anything (an app's route does what that
app does, and the apps of APPS read and write only their own files). Each request is answered on its own thread
(ThreadingHTTPServer); a live stream holds its thread until the page goes or the server stops, at most MAX_STREAMS
at once.
"""

from __future__ import annotations

import json
import os
import sys
import threading
import time
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, cast
from urllib.parse import parse_qs, urlsplit

from voice_os.console import catalog, dashboard, live
from voice_os.console.apps import APPS, App, Handler, find, load_apps
from voice_os.console.follow import Cursor
from voice_os.console.security import (HEADERS, TOKEN_HEADER, content_type, host_ok, new_token, origin_ok,
                                       resolve_static, token_ok)
from voice_os.console.sources import Sources

STATIC = Path(__file__).resolve().parent / "static"
HOST = "127.0.0.1"
MAX_STREAMS = 8
# Connections served at once; one more is closed at once, never given a thread (review of fb898c3: 3000 slow
# connections without the token held 2995 threads, inside Voice OS when the console is embedded).
MAX_CONNECTIONS = 32
MAX_QUERY_FIELDS = 40


@dataclass(frozen=True)
class ConsoleConfig:
    """What one console serves: the state folder it reads, the port (0: any free one), its page and its apps."""

    state: Path
    port: int = 0
    static: Path = STATIC
    apps: tuple[str, ...] = APPS
    poll_seconds: float = 0.25
    heartbeat_seconds: float = 15.0


def json_bytes(value: Any) -> bytes:
    """``value`` as JSON in ASCII, with <, > and & escaped, so it can never be read as markup."""
    text = json.dumps(value, ensure_ascii=True, separators=(",", ":"), default=str)
    return text.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026").encode("ascii")


class ConsoleServer(ThreadingHTTPServer):
    """The server, its token and its apps. ``start`` serves on a thread; ``stop`` ends the streams and the server."""

    daemon_threads = True

    def __init__(self, config: ConsoleConfig, apps: tuple[App, ...] | None = None, token: str | None = None):
        self.config = config
        self.sources = Sources(config.state)
        self.apps = load_apps(config.apps, config.state) if apps is None else apps
        self.token = token or new_token()
        self.stopping = threading.Event()
        self.streams = threading.BoundedSemaphore(MAX_STREAMS)
        self.connections = threading.BoundedSemaphore(MAX_CONNECTIONS)
        self.started = datetime.now(UTC)
        self._thread: threading.Thread | None = None
        super().__init__((HOST, config.port), ConsoleHandler)

    @property
    def port(self) -> int:
        return int(self.server_address[1])

    def process_request(self, request: Any, client_address: Any) -> None:
        """A thread for the connection while fewer than MAX_CONNECTIONS are served; else it is closed at once."""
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

    def handle_error(self, request: Any, client_address: Any) -> None:
        """One quiet line, no traceback: a client that drops or stalls is not the console's error."""
        kind = sys.exc_info()[0]
        print(f"console: a connection ended early ({kind.__name__ if kind else 'unknown'})", file=sys.stderr)

    @property
    def url(self) -> str:
        """The address to open: the page, with the token it keeps."""
        return f"http://{HOST}:{self.port}/?t={self.token}"

    def start(self) -> threading.Thread:
        """Serve on a daemon thread until ``stop``."""
        if self._thread is None:
            self._thread = threading.Thread(target=self.serve_forever, kwargs={"poll_interval": 0.2},
                                            name="voice-os-console", daemon=True)
            self._thread.start()
        return self._thread

    def running(self) -> bool:
        return self._thread is not None and self._thread.is_alive() and not self.stopping.is_set()

    def stop(self) -> None:
        """End every live stream, stop serving and close the socket."""
        self.stopping.set()
        if self._thread is not None and self._thread.is_alive():
            self.shutdown()
            self._thread.join(timeout=5)
        self.server_close()


class ConsoleHandler(BaseHTTPRequestHandler):
    server_version = "VoiceOSConsole/1"
    sys_version = ""
    # A request has 30 seconds to arrive; a stream's write that cannot go out for that long ends the stream.
    timeout = 30

    @property
    def console(self) -> ConsoleServer:
        return cast(ConsoleServer, self.server)

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002 - the base class's name
        # Quiet: the request line of the page holds the token, and the terminal shows only the address.
        return

    def parse_request(self) -> bool:
        if not super().parse_request():
            return False
        if self.command != "GET":
            self.close_connection = True
            self._send(405, "text/plain; charset=utf-8", b"Only GET is served here.\n", [("Allow", "GET")])
            return False
        return True

    # Responses

    def _send(self, status: int, kind: str, body: bytes, extra: Iterable[tuple[str, str]] = ()) -> None:
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        for name, value in (*HEADERS, *extra):
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(body)

    def _json(self, status: int, value: Any) -> None:
        self._send(status, "application/json", json_bytes(value))

    def _not_found(self) -> None:
        self._send(404, "text/plain; charset=utf-8", b"Not found.\n")

    def _static(self, folder: Path, path: str) -> None:
        target = resolve_static(folder, path)
        if target is None:
            self._not_found()
            return
        try:
            body = target.read_bytes()
        except OSError:
            self._not_found()
            return
        self._send(200, content_type(target), body)

    # Routing

    def do_GET(self) -> None:  # noqa: N802 - the base class's name
        if not host_ok(self.headers.get("Host"), self.console.port):
            self._send(403, "text/plain; charset=utf-8", b"This console answers only at 127.0.0.1 and localhost.\n")
            return
        url = urlsplit(self.path)
        path = url.path
        if path in {"/", "/index.html"}:
            self._static(self.console.config.static, "index.html")
        elif path.startswith("/static/"):
            self._static(self.console.config.static, path.removeprefix("/static/"))
        elif path.startswith("/apps/"):
            name, slash, rest = path.removeprefix("/apps/").partition("/")
            app = find(self.console.apps, name)
            if app is None or app.static is None:
                self._not_found()
            elif not slash:
                self._send(301, "text/plain; charset=utf-8", b"", [("Location", f"/apps/{app.name}/")])
            else:
                self._static(app.static, rest)
        elif path.startswith("/api/"):
            self._api(path.removeprefix("/api/").strip("/"), url.query)
        else:
            self._not_found()

    def _api(self, route: str, raw_query: str) -> None:
        if not origin_ok(self.headers.get("Origin"), self.headers.get("Sec-Fetch-Site"), self.console.port):
            self._json(403, {"error": "requests from another site are refused"})
            return
        if not token_ok(self.console.token, self.headers.get(TOKEN_HEADER)):
            self._json(401, {"error": f"the {TOKEN_HEADER} header is missing or wrong; open the address "
                                      "voice-os console printed"})
            return
        try:
            parsed = parse_qs(raw_query, keep_blank_values=True, max_num_fields=MAX_QUERY_FIELDS)
        except ValueError:
            self._json(400, {"error": "too many query arguments"})
            return
        query = {key: values[-1] for key, values in parsed.items()}
        own = {
            "health": lambda: self._json(200, {"ok": True}),
            "info": lambda: self._json(200, self._info()),
            "apps": lambda: self._json(200, {"apps": [app.describe() for app in self.console.apps]}),
            "live/recent": lambda: self._json(200, live.recent(self.console.sources, _whole(query.get("n"), 200))),
            "live/stream": lambda: self._stream(query),
            "dashboard": lambda: self._json(200, dashboard.summary(
                self.console.sources, days=max(1, min(_whole(query.get("days"), 30), 90)))),
            "capabilities": lambda: self._json(200, catalog.catalog()),
        }
        if route in own:
            own[route]()
            return
        name, _, rest = route.partition("/")
        app = find(self.console.apps, name)
        handler = app.routes.get(rest) if app is not None else None
        if app is None or handler is None:
            self._json(404, {"error": f"no route {route!r}"})
            return
        self._app(app, rest, handler, query)

    def _info(self) -> dict[str, Any]:
        sources = self.console.sources
        return {"name": "Voice OS console", "read_only": True, "started": self.console.started.isoformat(),
                "pid": os.getpid(), "state": str(sources.state),
                "files": {name: getattr(sources, name).is_file()
                          for name in ("audit", "tasks", "panel_log", "memory_log", "model_usage")},
                "apps": [app.describe() for app in self.console.apps]}

    def _app(self, app: App, route: str, handler: Handler, query: Mapping[str, str]) -> None:
        try:
            result = handler(query)
        except Exception as exc:  # noqa: BLE001 - an app's failure is its answer, not the console's end
            print(f"voice-os console: {app.name}/{route} failed: {type(exc).__name__}: {exc}", file=sys.stderr)
            self._json(500, {"error": f"{app.name}/{route} failed: {type(exc).__name__}: {exc}"[:500]})
            return
        if not (isinstance(result, tuple) and len(result) == 3 and isinstance(result[0], int)
                and 100 <= result[0] <= 599 and isinstance(result[1], str) and isinstance(result[2], bytes)
                and not any(mark in result[1] for mark in "\r\n")):
            self._json(500, {"error": f"{app.name}/{route} did not return (status, content type, body bytes)"})
            return
        self._send(*result)

    # Live stream

    def _event(self, kind: str, data: Any) -> None:
        self.wfile.write(b"event: " + kind.encode("ascii") + b"\ndata: " + json_bytes(data) + b"\n\n")

    def _stream(self, query: Mapping[str, str]) -> None:
        console = self.console
        if not console.streams.acquire(blocking=False):
            self._json(503, {"error": "too many live pages are open"})
            return
        self.close_connection = True
        try:
            feed = live.LiveFeed(console.sources, Cursor.parse(query.get("cursor", "")),
                                 Cursor.parse(query.get("panel_cursor", "")))
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream; charset=utf-8")
            for name, value in HEADERS:
                self.send_header(name, value)
            self.send_header("X-Accel-Buffering", "no")
            self.end_headers()
            self._event("hello", feed.cursors())
            beat = time.monotonic()
            while not console.stopping.is_set():
                events = feed.poll()
                for kind, data in events:
                    self._event(kind, data)
                if events:
                    self._event("cursor", feed.cursors())
                    beat = time.monotonic()
                elif time.monotonic() - beat >= console.config.heartbeat_seconds:
                    self.wfile.write(b": ping\n\n")
                    beat = time.monotonic()
                self.wfile.flush()
                console.stopping.wait(console.config.poll_seconds)
        except OSError:
            # The page went away (broken pipe, reset, a write that timed out).
            pass
        finally:
            console.streams.release()


def _whole(text: str | None, default: int) -> int:
    return int(text) if text is not None and text.isdigit() and len(text) < 7 else default
