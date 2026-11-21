"""``voice-os console [--port N] [--no-open] [--state DIR]``: serve the console until Ctrl+C.

It prints the address (with the run's token), opens it with ``xdg-open`` (Firefox when that is missing or fails)
unless ``--no-open`` is given — through a private launch file, so the token never appears in another process's
arguments — and serves until Ctrl+C or SIGTERM. Nothing starts at login and nothing keeps running
afterwards.
"""

from __future__ import annotations

import argparse
import html
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
from collections.abc import Callable
from pathlib import Path
from types import FrameType
from typing import Any
from voice_os.authgate import require

Opener = Callable[[str], bool]


def add_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--port", type=int, default=0,
                        help="Port on 127.0.0.1 (default: any free port).")
    parser.add_argument("--no-open", action="store_true", help="Print the address; do not open the browser.")
    parser.add_argument("--state", type=Path, default=None,
                        help="Read the state files from this folder instead of the project's state folder.")


def parser() -> argparse.ArgumentParser:
    made = argparse.ArgumentParser(prog="voice-os console",
                                   description="The local dashboard and live action log, read only.")
    add_arguments(made)
    return made


LAUNCH_SECONDS = 60.0


def launch_folder() -> Path:
    """Where launch files go: the session's private runtime folder (mode 700) when there is one, else the temp folder
    (the file itself is mode 600 either way)."""
    runtime = os.environ.get("XDG_RUNTIME_DIR", "")
    if runtime and Path(runtime).is_dir():
        return Path(runtime)
    return Path(tempfile.gettempdir())


def launch_file(url: str, folder: Path | None = None, seconds: float = LAUNCH_SECONDS) -> Path:
    """A private HTML file (mode 600) that sends the browser on to ``url``, removed after ``seconds``. Review of
    fb898c3: the address with the token, given to xdg-open or Firefox as an argument, was readable by any local
    process; the browser is now given only this file's path (as Jupyter does)."""
    descriptor, name = tempfile.mkstemp(prefix="voice-os-console-", suffix=".html", dir=folder or launch_folder())
    escaped = html.escape(url, quote=True)
    page = (f'<!doctype html><meta charset="utf-8"><meta name="referrer" content="no-referrer">'
            f'<meta http-equiv="refresh" content="0;url={escaped}"><title>Voice OS console</title>'
            f'<p><a href="{escaped}">Open the Voice OS console</a></p>\n')
    with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
        handle.write(page)
    path = Path(name)
    timer = threading.Timer(seconds, lambda: path.unlink(missing_ok=True))
    timer.daemon = True
    timer.start()
    return path


def open_in_browser(url: str) -> bool:
    """Open ``url`` (the open_console capability, voice_os.console.pack): the effect guard's spawn primitive, then
    ``_launch``."""
    require("spawn", "console.cli.open_in_browser")
    return _launch(url)


def open_own(url: str) -> bool:
    """Open Voice OS's own console page for the person's typed ``voice-os console`` (``run``'s default): Voice OS's own
    window (authgate.INTERNAL), so it needs no grant; ``_launch``."""
    return _launch(url)


def _launch(url: str) -> bool:
    """Open ``url`` with xdg-open, or Firefox when xdg-open is missing or fails to start, through a launch file: the
    token is never an argument of another process. True when one started."""
    try:
        target = launch_file(url).as_uri()
    except OSError:
        return False
    for program in ("xdg-open", "firefox"):
        path = shutil.which(program)
        if path is None:
            continue
        try:
            subprocess.Popen([path, target], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL, start_new_session=True)
        except OSError:
            continue
        return True
    return False


def run(args: argparse.Namespace, opener: Opener = open_own, stop: threading.Event | None = None) -> int:
    """Serve until Ctrl+C, SIGTERM or ``stop``; 0 when it served, 1 when the port could not be had."""
    from voice_os.console.server import ConsoleConfig, ConsoleServer
    from voice_os.paths import STATE

    port = int(args.port)
    if not 0 <= port <= 65535:
        print("The port is a number from 0 to 65535.", file=sys.stderr)
        return 2
    state = (args.state or STATE).expanduser()
    try:
        server = ConsoleServer(ConsoleConfig(state=state, port=port))
    except OSError as exc:
        print(f"The console could not listen on 127.0.0.1:{port}: {exc.strerror or exc}", file=sys.stderr)
        return 1
    done = stop or threading.Event()
    previous: list[tuple[signal.Signals, Any]] = []
    if threading.current_thread() is threading.main_thread():

        def _stop(_signal: int, _frame: FrameType | None) -> None:
            done.set()

        for number in (signal.SIGTERM, signal.SIGHUP):
            previous.append((number, signal.signal(number, _stop)))
    server.start()
    print(f"Voice OS console (read only), reading {state}")
    print(f"  {server.url}")
    unavailable = [app for app in server.apps if not app.available]
    for app in unavailable:
        print(f"  App {app.name} is unavailable: {app.error}")
    if not args.no_open and not opener(server.url):
        print("  The browser did not open; open the address above yourself.")
    print("Ctrl+C stops it.", flush=True)
    try:
        while not done.wait(0.5):
            pass
    except KeyboardInterrupt:
        print()
    finally:
        server.stop()
        for number, handler in previous:
            signal.signal(number, handler)
    print("The console stopped.", flush=True)
    return 0


def main(argv: list[str] | None = None) -> int:
    return run(parser().parse_args(argv))
