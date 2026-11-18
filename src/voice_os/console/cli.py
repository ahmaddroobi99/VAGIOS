"""``voice-os console [--port N] [--no-open] [--state DIR]``: serve the console until Ctrl+C.

It prints the address (with the run's token), opens it with ``xdg-open`` (Firefox when that is missing or fails)
unless ``--no-open`` is given, and serves until Ctrl+C or SIGTERM. Nothing starts at login and nothing keeps running
afterwards.
"""

from __future__ import annotations

import argparse
import shutil
import signal
import subprocess
import sys
import threading
from collections.abc import Callable
from pathlib import Path
from types import FrameType
from typing import Any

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


def open_in_browser(url: str) -> bool:
    """Open ``url`` with xdg-open, or Firefox when xdg-open is missing or fails to start. True when one started."""
    for program in ("xdg-open", "firefox"):
        path = shutil.which(program)
        if path is None:
            continue
        try:
            subprocess.Popen([path, url], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL, start_new_session=True)
        except OSError:
            continue
        return True
    return False


def run(args: argparse.Namespace, opener: Opener = open_in_browser, stop: threading.Event | None = None) -> int:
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
