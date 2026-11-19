"""The console inside the running Voice OS: one server on a daemon thread, started the first time "open the console"
is said, kept until Voice OS exits, and the same server ``voice-os console`` runs (voice_os.console.server).

Its token stays in this process: the address with the token goes to the browser and is never said or logged; the
spoken reply names only the port.
"""

from __future__ import annotations

import http.client
import json
import threading
from pathlib import Path

from voice_os.console.security import TOKEN_HEADER
from voice_os.console.server import ConsoleConfig, ConsoleServer

_lock = threading.Lock()
_server: ConsoleServer | None = None


def ensure_running(state: Path) -> ConsoleServer:
    """The console of this process, started on a free port over ``state`` when none runs."""
    global _server
    with _lock:
        if _server is not None and _server.running():
            return _server
        server = ConsoleServer(ConsoleConfig(state=state))
        server.start()
        _server = server
        return server


def running() -> ConsoleServer | None:
    """The console of this process when it serves."""
    with _lock:
        return _server if _server is not None and _server.running() else None


def stop() -> None:
    """Stop the console of this process (tests, and Voice OS when it ends its own threads)."""
    global _server
    with _lock:
        server, _server = _server, None
    if server is not None:
        server.stop()


def answers(server: ConsoleServer, timeout: float = 2.0) -> bool:
    """True when the console answers its health route on 127.0.0.1 with its token, as the page will ask it."""
    connection = http.client.HTTPConnection("127.0.0.1", server.port, timeout=timeout)
    try:
        connection.request("GET", "/api/health", headers={"Host": f"127.0.0.1:{server.port}",
                                                          TOKEN_HEADER: server.token})
        response = connection.getresponse()
        body = response.read(256)
    except OSError:
        return False
    finally:
        connection.close()
    try:
        return response.status == 200 and json.loads(body) == {"ok": True}
    except ValueError:
        return False
