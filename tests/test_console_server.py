"""The console's server keeps to this computer's own browser and its own files (voice_os.console.security, server):
the token, the Host and Origin checks, GET only, safe static paths, the response headers, JSON that cannot be read as
markup, the live stream (an appended record arrives; a truncated file is read again), and an app's failure staying
the app's. Servers listen on 127.0.0.1 and a free port over a temporary state folder; no browser is opened."""

from __future__ import annotations

import json
import os
import threading
import time
from collections.abc import Mapping
from pathlib import Path
from types import MappingProxyType

import pytest

from tests.console_helpers import append, get_json, next_event, record, request, serving, stream
from voice_os.console.apps import App
from voice_os.console.security import CSP, resolve_static


def test_every_api_route_needs_the_token(tmp_path: Path) -> None:
    with serving(tmp_path) as server:
        for path in ("/api/health", "/api/info", "/api/apps", "/api/live/recent", "/api/live/stream",
                     "/api/dashboard", "/api/capabilities"):
            status, _headers, body = request(server, path, token=False)
            assert status == 401, path
            assert b"X-Console-Token" in body
            status, _headers, _body = request(server, path, token=False, headers={"X-Console-Token": "wrong"})
            assert status == 401, path
        assert request(server, "/api/health")[0] == 200


def test_the_token_is_new_each_run_and_in_the_printed_address(tmp_path: Path) -> None:
    with serving(tmp_path) as first, serving(tmp_path) as second:
        assert first.token != second.token
        assert len(first.token) >= 30
        assert first.url == f"http://127.0.0.1:{first.port}/?t={first.token}"
        assert first.server_address[0] == "127.0.0.1"


def test_a_wrong_host_is_refused_even_with_the_token(tmp_path: Path) -> None:
    with serving(tmp_path) as server:
        for host in ("evil.example", f"evil.example:{server.port}", f"127.0.0.1:{server.port + 1}", "127.0.0.1",
                     f"0.0.0.0:{server.port}"):
            assert request(server, "/api/health", host=host)[0] == 403, host
            assert request(server, "/", host=host)[0] == 403, host
        assert request(server, "/api/health", host=f"localhost:{server.port}")[0] == 200
        assert request(server, "/", host=f"127.0.0.1:{server.port}")[0] == 200


def test_another_origin_is_refused(tmp_path: Path) -> None:
    with serving(tmp_path) as server:
        assert request(server, "/api/health", headers={"Origin": "http://evil.example"})[0] == 403
        assert request(server, "/api/health", headers={"Sec-Fetch-Site": "cross-site"})[0] == 403
        assert request(server, "/api/health", headers={"Origin": f"http://127.0.0.1:{server.port}",
                                                       "Sec-Fetch-Site": "same-origin"})[0] == 200


@pytest.mark.parametrize("method", ["POST", "PUT", "DELETE", "PATCH", "OPTIONS", "HEAD", "TRACE", "BREW"])
def test_only_get_is_served(tmp_path: Path, method: str) -> None:
    with serving(tmp_path) as server:
        status, headers, _body = request(server, "/api/health", method=method)
        assert status == 405
        assert headers.get("allow") == "GET"
        # No CORS answer to a preflight, ever.
        assert not any(name.startswith("access-control-") for name in headers)


def test_every_response_carries_the_csp_and_nosniff(tmp_path: Path) -> None:
    with serving(tmp_path) as server:
        for path, token in (("/", False), ("/static/console.css", False), ("/static/live.js", False),
                            ("/api/health", True), ("/api/health", False), ("/nothing", False)):
            _status, headers, _body = request(server, path, token=token)
            assert headers["content-security-policy"] == CSP, path
            assert "default-src 'self'" in headers["content-security-policy"]
            assert "frame-ancestors 'none'" in headers["content-security-policy"]
            assert headers["x-content-type-options"] == "nosniff", path
            assert headers["x-frame-options"] == "DENY"
            assert headers["cache-control"] == "no-store"
            assert not any(name.startswith("access-control-") for name in headers)
        _status, headers, body = request(server, "/")
        assert headers["content-type"].startswith("text/html")
        assert b"<script>" not in body  # no inline script: the CSP would block it


@pytest.mark.parametrize("path", [
    "/static/../server.py", "/static/%2e%2e/server.py", "/static/..%2fserver.py", "/static/%2E%2E%2Fserver.py",
    "/static/./../server.py", "/static//etc/passwd", "/static/%2fetc%2fpasswd", "/static/..\\server.py",
    "/static/.hidden", "/static/%00index.html", "/static/index.html%00", "/static/%ff", "/../../etc/passwd",
])
def test_static_paths_cannot_leave_their_folder(tmp_path: Path, path: str) -> None:
    with serving(tmp_path) as server:
        status, _headers, body = request(server, path)
        assert status == 404, (path, body[:100])
        assert b"def " not in body and b"root:" not in body


def test_a_symlink_out_of_the_static_folder_is_not_followed(tmp_path: Path) -> None:
    static = tmp_path / "static"
    static.mkdir()
    (static / "index.html").write_text("<!doctype html><title>ok</title>", encoding="utf-8")
    (static / "app.js").write_text("// ok", encoding="utf-8")
    secret = tmp_path / "secret.txt"
    secret.write_text("private words", encoding="utf-8")
    (static / "leak.txt").symlink_to(secret)
    (static / "inner").symlink_to(tmp_path)
    (static / "notes.py").write_text("x = 1", encoding="utf-8")
    assert resolve_static(static, "leak.txt") is None
    assert resolve_static(static, "inner/secret.txt") is None
    assert resolve_static(static, "notes.py") is None  # not a served type
    assert resolve_static(static, "app.js") == (static / "app.js").resolve()
    assert resolve_static(static, "") == (static / "index.html").resolve()
    with serving(tmp_path, static=static) as server:
        assert request(server, "/static/leak.txt")[0] == 404
        assert request(server, "/static/inner/secret.txt")[0] == 404
        status, headers, body = request(server, "/static/app.js")
        assert (status, body) == (200, b"// ok")
        assert headers["content-type"].startswith("text/javascript")


def test_api_json_cannot_be_read_as_markup(tmp_path: Path) -> None:
    goal = "<script>alert(1)</script> & <img src=x onerror=alert(2)>"
    append(tmp_path / "audit.jsonl", record(goal=goal, outcome="</script>"))
    with serving(tmp_path) as server:
        status, headers, body = request(server, "/api/live/recent?n=5")
        assert status == 200
        assert headers["content-type"] == "application/json"
        assert b"<" not in body and b">" not in body and b"&" not in body
        data = json.loads(body)
        assert data["traces"][0]["goal"] == goal
        assert data["traces"][0]["outcome"] == "</script>"


def test_the_stream_delivers_a_record_appended_after_it_opened(tmp_path: Path) -> None:
    audit = tmp_path / "audit.jsonl"
    append(audit, record(capability="old_step"))
    with serving(tmp_path) as server, stream(server) as response:
        assert response.status == 200
        assert response.getheader("Content-Type", "").startswith("text/event-stream")
        assert response.getheader("Content-Security-Policy") == CSP
        _kind, hello = next_event(response, {"hello"})
        assert hello["cursor"].endswith(f":{audit.stat().st_size}")
        append(audit, record(capability="search_web", goal="Search the web for owls.", effects=["network", "spawn"]))
        kind, data = next_event(response, {"trace"})
        assert kind == "trace"
        assert data["capability"] == "search_web"
        assert data["goal"] == "Search the web for owls."
        assert data["effects"] == ["network", "spawn"]
        assert data["status"] == "succeeded"
        _kind, cursors = next_event(response, {"cursor"})
        assert cursors["cursor"].endswith(f":{audit.stat().st_size}")


def test_the_stream_continues_from_the_cursor_recent_gave(tmp_path: Path) -> None:
    audit = tmp_path / "audit.jsonl"
    append(audit, record(capability="first"))
    with serving(tmp_path) as server:
        recent = get_json(server, "/api/live/recent?n=10")
        assert [trace["capability"] for trace in recent["traces"]] == ["first"]
        # Written between the history and the stream: it must not be lost.
        append(audit, record(capability="between"))
        with stream(server, f"/api/live/stream?cursor={recent['cursor']}") as response:
            _kind, data = next_event(response, {"trace"})
            assert data["capability"] == "between"


def test_the_stream_reads_a_truncated_log_again(tmp_path: Path) -> None:
    audit = tmp_path / "audit.jsonl"
    append(audit, record(capability="before"), record(capability="before_too"))
    with serving(tmp_path) as server, stream(server) as response:
        next_event(response, {"hello"})
        audit.write_text(json.dumps(record(capability="after_truncation")) + "\n", encoding="utf-8")
        kind, reset = next_event(response, {"reset", "trace"})
        assert (kind, reset) == ("reset", {"file": "audit", "why": "truncated"})
        _kind, data = next_event(response, {"trace"})
        assert data["capability"] == "after_truncation"


def test_the_stream_sends_runtime_log_lines_and_heartbeats(tmp_path: Path) -> None:
    (tmp_path / "logs").mkdir()
    panel = tmp_path / "logs" / "panel.log"
    panel.write_text("2026-11-17T21:08:26 Voice OS started, pid 3092\n", encoding="utf-8")
    with serving(tmp_path) as server, stream(server) as response:
        next_event(response, {"hello"})
        with panel.open("a", encoding="utf-8") as handle:
            handle.write("2026-11-17T21:09:00 Voice OS stopped: signal SIGTERM\n")
        _kind, line = next_event(response, {"panel"})
        assert line == {"ts": "2026-11-17T21:09:00", "text": "Voice OS stopped: signal SIGTERM", "level": "info"}
        deadline = time.monotonic() + 5
        seen_ping = False
        while time.monotonic() < deadline and not seen_ping:
            seen_ping = response.readline().startswith(b": ping")
        assert seen_ping


def test_stop_ends_an_open_stream_quickly(tmp_path: Path) -> None:
    with serving(tmp_path) as server, stream(server) as response:
        next_event(response, {"hello"})
        started = time.monotonic()
        server.stop()
        assert time.monotonic() - started < 3
        assert not server.running()


def test_too_many_streams_are_refused(tmp_path: Path) -> None:
    with serving(tmp_path) as server:
        server.streams = threading.BoundedSemaphore(1)
        with stream(server) as first:
            next_event(first, {"hello"})
            status, _headers, body = request(server, "/api/live/stream")
            assert status == 503
            assert b"too many" in body


def _app(tmp_path: Path) -> App:
    static = tmp_path / "fake_static"
    static.mkdir()
    (static / "index.html").write_text("<!doctype html><title>Fake</title>", encoding="utf-8")

    def hello(query: Mapping[str, str]) -> tuple[int, str, bytes]:
        return 200, "application/json", json.dumps({"query": dict(query)}).encode()

    def boom(_query: Mapping[str, str]) -> tuple[int, str, bytes]:
        raise RuntimeError("the app broke")

    def shapeless(_query: Mapping[str, str]) -> object:
        return "not a response"

    def header_injection(_query: Mapping[str, str]) -> tuple[int, str, bytes]:
        return 200, "text/plain\r\nSet-Cookie: x=1", b""

    routes = {"hello": hello, "boom": boom, "shapeless": shapeless, "inject": header_injection, "deep/path": hello}
    return App(module="tests.fake", name="fake", title="Fake", static=static.resolve(),
               routes=MappingProxyType(routes))


def test_an_app_is_served_and_its_failure_stays_its_own(tmp_path: Path) -> None:
    with serving(tmp_path, apps=(_app(tmp_path),)) as server:
        status, headers, body = request(server, "/apps/fake/")
        assert (status, body) == (200, b"<!doctype html><title>Fake</title>")
        assert headers["content-security-policy"] == CSP
        status, headers, _body = request(server, "/apps/fake")
        assert (status, headers["location"]) == (301, "/apps/fake/")
        assert request(server, "/apps/fake/../../audit.jsonl")[0] == 404
        assert request(server, "/apps/nothing/")[0] == 404
        assert get_json(server, "/api/fake/hello?project=os&a=1&a=2") == {"query": {"project": "os", "a": "2"}}
        assert get_json(server, "/api/fake/deep/path")["query"] == {}
        assert request(server, "/api/fake/hello", token=False)[0] == 401
        status, _headers, body = request(server, "/api/fake/boom")
        assert status == 500
        assert b"the app broke" in body
        assert request(server, "/api/fake/shapeless")[0] == 500
        status, headers, _body = request(server, "/api/fake/inject")
        assert status == 500 and "set-cookie" not in headers
        assert request(server, "/api/fake/missing")[0] == 404
        # The console runs on.
        assert get_json(server, "/api/health") == {"ok": True}
        apps = get_json(server, "/api/apps")["apps"]
        assert apps == [{"module": "tests.fake", "name": "fake", "title": "Fake", "available": True, "error": "",
                         "routes": ["boom", "deep/path", "hello", "inject", "shapeless"], "has_page": True}]


def test_info_names_the_state_folder_and_reads_nothing_else(tmp_path: Path) -> None:
    append(tmp_path / "audit.jsonl", record())
    before = sorted(os.listdir(tmp_path))
    with serving(tmp_path) as server:
        info = get_json(server, "/api/info")
        assert info["read_only"] is True
        assert info["state"] == str(tmp_path)
        assert info["files"] == {"audit": True, "tasks": False, "panel_log": False, "memory_log": False,
                                 "model_usage": False}
        get_json(server, "/api/dashboard")
        get_json(server, "/api/live/recent")
    assert sorted(os.listdir(tmp_path)) == before


def test_connections_beyond_the_cap_are_closed_without_a_thread(tmp_path: Path) -> None:
    # Review of fb898c3: slow connections without the token each held a thread, without limit.
    import socket
    import time

    from voice_os.console import server as server_module
    from voice_os.console.server import ConsoleConfig, ConsoleServer

    console = ConsoleServer(ConsoleConfig(state=tmp_path, apps=()))
    console.start()
    held: list[socket.socket] = []
    try:
        for _ in range(server_module.MAX_CONNECTIONS + 10):
            connection = socket.create_connection(("127.0.0.1", console.port), timeout=5)
            connection.sendall(b"G")
            held.append(connection)
        time.sleep(0.5)
        handlers = [thread for thread in threading.enumerate() if "process_request_thread" in thread.name
                    and thread.is_alive()]
        assert len(handlers) <= server_module.MAX_CONNECTIONS
    finally:
        for connection in held:
            connection.close()
        console.stop()
