"""Voice: "open the console" starts the console inside the running Voice OS and opens its page (GENERAL_OS_DESIGN §3).

Tier 1: it opens a local page and changes nothing else; the page only reads. Effects (C1): ``spawn`` (the browser
opener, xdg-open or Firefox); the server is a thread of Voice OS listening on 127.0.0.1 only, and nothing leaves the
computer. The check reads the effect back: the console answers its health route with its token on 127.0.0.1, and the
opener started. The reply names the port, never the token (the reply is kept in the audit log).

A pack module imports only leaf modules at import time (voice_os.packs); the console itself is imported when the step
runs.
"""

from __future__ import annotations

from typing import Any

from voice_os.packs import Match, Pack, PackCapability
from voice_os.paths import STATE

PHRASES = ("open the console", "show the console", "open the voice console", "show the voice console")
OPENED = "The console is open in your browser"


def match(phrase: str) -> Match:
    return ("open_console", {}) if phrase in PHRASES else None


def _no_arguments(arguments: dict[str, str]) -> bool:
    return arguments == {}


def _opener(url: str) -> bool:
    from voice_os.console.cli import open_in_browser

    return open_in_browser(url)


def run_open_console(_arguments: dict[str, str], _ctx: Any) -> str:
    from voice_os.console import embed

    try:
        server = embed.ensure_running(STATE)
    except OSError as exc:
        return f"The console could not start: {exc.strerror or exc}."
    if not _opener(server.url):
        return (f"The console is running on this computer at port {server.port}, but the browser did not open. "
                "Run voice-os console in a terminal for its address.")
    return f"{OPENED}, at port {server.port} on this computer. It only reads."


def verify_open_console(_arguments: dict[str, str], _ctx: Any, said: str) -> tuple[bool, str]:
    from voice_os.console import embed

    server = embed.running()
    if server is None:
        return False, "console not running"
    if not embed.answers(server):
        return False, f"console not answering on 127.0.0.1:{server.port}"
    if not said.startswith(OPENED):
        return False, f"console answering on 127.0.0.1:{server.port}; the browser did not open"
    return True, f"console answering on 127.0.0.1:{server.port}; page handed to the browser"


PACK = Pack(
    name="console",
    capabilities=(
        PackCapability(
            name="open_console",
            tier=1,
            arguments=frozenset(),
            run=run_open_console,
            verify=verify_open_console,
            valid=_no_arguments,
            goal=lambda _arguments: "Open the Voice OS console in the browser.",
            timeout_s=15.0,
            # Each time opens another tab.
            idempotent=False,
            verify_level="effect",
            method="subprocess",
            target_kind="none",
            effects=frozenset({"spawn"}),
            category="desktop-app-control",
            rollback="",
            reversible="yes",
            expects="The console answers on this computer and its page is handed to the browser.",
            retry_limit=0,
        ),
    ),
    match=match,
    phrases=lambda: PHRASES,
)
