"""Shared helpers of the console tests (tests/test_console_*.py): a server on a free port over a temporary state
folder, plain HTTP requests to it, and the events of its live stream. Nothing here opens a browser or reads the real
state folder."""

from __future__ import annotations

import http.client
import json
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from voice_os.console.apps import App
from voice_os.console.security import TOKEN_HEADER
from voice_os.console.server import ConsoleConfig, ConsoleServer


@contextmanager
def serving(state: Path, apps: tuple[App, ...] = (), **config: Any) -> Iterator[ConsoleServer]:
    """A console on 127.0.0.1 and a free port, serving on its thread, stopped afterwards."""
    options: dict[str, Any] = {"poll_seconds": 0.05, "heartbeat_seconds": 0.5, "apps": ()}
    options.update(config)
    server = ConsoleServer(ConsoleConfig(state=state, port=0, **options), apps=apps)
    server.start()
    try:
        yield server
    finally:
        server.stop()


def request(server: ConsoleServer, path: str, *, token: bool = True, method: str = "GET", host: str | None = None,
            headers: dict[str, str] | None = None) -> tuple[int, dict[str, str], bytes]:
    """(status, headers, body) of one request; the token header is sent unless ``token`` is false."""
    sent = {"Host": host or f"127.0.0.1:{server.port}"}
    if token:
        sent[TOKEN_HEADER] = server.token
    sent.update(headers or {})
    connection = http.client.HTTPConnection("127.0.0.1", server.port, timeout=10)
    try:
        connection.request(method, path, headers=sent)
        response = connection.getresponse()
        return response.status, {key.lower(): value for key, value in response.getheaders()}, response.read()
    finally:
        connection.close()


def get_json(server: ConsoleServer, path: str) -> Any:
    status, _headers, body = request(server, path)
    assert status == 200, (status, body[:300])
    return json.loads(body)


@contextmanager
def stream(server: ConsoleServer, path: str = "/api/live/stream") -> Iterator[http.client.HTTPResponse]:
    """The live stream's response, open; closed afterwards."""
    connection = http.client.HTTPConnection("127.0.0.1", server.port, timeout=10)
    connection.request("GET", path, headers={"Host": f"127.0.0.1:{server.port}", TOKEN_HEADER: server.token})
    response = connection.getresponse()
    try:
        yield response
    finally:
        connection.close()


def next_event(response: http.client.HTTPResponse, kinds: set[str]) -> tuple[str, Any]:
    """The next event of one of ``kinds`` (the others, and comment lines, passed over)."""
    kind = ""
    data: list[str] = []
    while True:
        raw = response.readline()
        if not raw:
            raise AssertionError("the stream ended before the event came")
        line = raw.decode("utf-8").rstrip("\n")
        if line.startswith(":"):
            continue
        if line.startswith("event: "):
            kind = line.removeprefix("event: ")
        elif line.startswith("data: "):
            data.append(line.removeprefix("data: "))
        elif line == "" and data:
            if kind in kinds:
                return kind, json.loads("\n".join(data))
            kind, data = "", []


def record(**fields: Any) -> dict[str, Any]:
    """An audit record as voice_os.runtime.Runtime._log writes one, with ``fields`` over the defaults."""
    base: dict[str, Any] = {"ts": "2026-11-17T10:00:00Z", "task_id": "t1", "goal": "Open Firefox.", "step_id": "launch-1",
                            "capability": "launch_application", "arguments": {"app": "firefox"}, "tier": 1,
                            "approval": "not_required", "outcome": "Firefox is open.", "verified": True,
                            "evidence": "Mozilla Firefox", "dry_run": False, "read_only": False}
    base.update(fields)
    return base


def append(path: Path, *records: dict[str, Any]) -> None:
    with path.open("a", encoding="utf-8") as handle:
        for item in records:
            handle.write(json.dumps(item) + "\n")
