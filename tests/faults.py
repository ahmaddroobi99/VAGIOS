"""Fault injection for tests (Phase 8 roadmap task 13a; critic C10 asks for it before Phase 8 features).

Each fault is switched on by a test and undone at that test's cleanup, so no fault outlives the test that made it:

- what a step acts on changes between an approval and the step it approved (``on_grant``): the person switches
  windows (``switch_on_grant``) or tabs, a file is replaced, another project comes to the front, a job ends and
  another starts;
- a process a step launched exits on its own, as an app that crashed or was closed does (``launch``, ``exit``);
- a step runs past its time limit while a helper of its own works for it (``hanging``);
- a file write fails, in a real folder made read-only (``read_only``: chmod 0o500, as roadmap finding T6 asks);
- the Bridge add-on stops answering while it still polls, so it looks connected (``bridge``, ``AddOnStandIn``).

The stand-in desktops are the existing fakes (tests.test_keyactions.KeyDesk, tests.test_windows.WindowDesk and their
kin); processes are real ``sleep`` processes in their own session, the way the launchers start Firefox or an editor;
the Bridge is the real loopback server (voice_os.bridge.BrowserBridge) with a Python stand-in for the add-on.
Nothing here touches the real desktop, the network or files outside the test's own temporary folders.
"""

from __future__ import annotations

import json
import os
import shutil
import signal
import subprocess
import threading
import time
import unittest
from collections.abc import Callable
from pathlib import Path
from typing import Any

from voice_os.bridge import BrowserBridge
from voice_os.registry import Capability

# The contract every capability states (voice_os.contracts); these fakes only stand in for one.
FAKE_CONTRACT = {"verify_level": "self_reported", "method": "read", "target_kind": "none",
                 "expects": "The fake step says what it did.", "effects": frozenset(),
                 "category": "search-information", "rollback": "", "reversible": "yes"}

SLEEP = shutil.which("sleep") or "/bin/sleep"
# Long enough for a SIGTERM'd sleep to be gone, so "still running" after it means it was not signalled.
GRACE = 0.5


def to_front(desk: Any, wid: int) -> None:
    """The person switches to ``wid``: it becomes the window directly under the Voice OS panel, which stays on top."""
    desk.order.remove(wid)
    desk.order.insert(len(desk.order) - 1, wid)


def running(process: subprocess.Popen[bytes]) -> bool:
    """Still running after the grace a SIGTERM needs."""
    try:
        process.wait(timeout=GRACE)
    except subprocess.TimeoutExpired:
        return True
    return False


def ended(process: subprocess.Popen[bytes]) -> bool:
    try:
        process.wait(timeout=3)
    except subprocess.TimeoutExpired:
        return False
    return True


class AddOnStandIn:
    """The add-on's loop over real loopback HTTP: it polls and answers each question with ``page`` until silenced.

    Silenced, it goes on polling (so the Bridge still counts it as connected) and answers nothing, as an add-on whose
    page hangs does; ``speak`` makes it answer again.
    """

    def __init__(self, bridge: BrowserBridge, page: dict[str, Any]) -> None:
        self.bridge = bridge
        self.page = page
        self.silent = False
        self.stopped = False
        self.answers = 0
        self.thread = threading.Thread(target=self._loop, daemon=True)
        self.thread.start()

    def _loop(self) -> None:
        from tests.test_bridge import _request

        while not self.stopped:
            try:
                status, payload = _request(self.bridge.port, "GET", "/v1/poll", token=self.bridge.token)
                if status != 200 or self.silent:
                    continue
                job = json.loads(payload)
                _request(self.bridge.port, "POST", "/v1/result", {"id": job["id"], "snapshot": self.page},
                         token=self.bridge.token)
                self.answers += 1
            except OSError:
                time.sleep(0.05)

    def silence(self) -> None:
        self.silent = True

    def speak(self) -> None:
        self.silent = False


class Faults:
    """The faults one test injects; everything it switched on is undone at the test's cleanup."""

    def __init__(self, test: unittest.TestCase) -> None:
        self.test = test
        self.started: list[subprocess.Popen[bytes]] = []
        # The helper each hanging step started on its token, in order.
        self.helpers: list[subprocess.Popen[bytes]] = []
        test.addCleanup(self._end_processes)

    # What a step acts on changes between an approval and its run.

    def on_grant(self, broker: Any, change: Callable[[], object]) -> None:
        """Once an approval is granted (voice_os.approvals.Broker.grant said yes), and before the step it approved
        runs, ``change`` happens, once: a refused grant changes nothing. Undone at cleanup."""
        grant = broker.grant
        changed: list[bool] = []

        def granted(*args: Any, **kwargs: Any) -> str:
            problem = str(grant(*args, **kwargs))
            if not problem and not changed:
                changed.append(True)
                change()
            return problem

        broker.grant = granted
        self.test.addCleanup(vars(broker).pop, "grant", None)

    def switch_on_grant(self, broker: Any, desk: Any, wid: int) -> None:
        """Once an approval is granted, and before the step it approved runs, the person switches to window
        ``wid`` (on_grant). Undone at cleanup."""
        self.on_grant(broker, lambda: to_front(desk, wid))

    # A process a step launched exits on its own.

    def launch(self) -> subprocess.Popen[bytes]:
        """A program as a launcher starts one (Firefox, an editor): its own session, never on a cancel token."""
        process = subprocess.Popen([SLEEP, "60"], start_new_session=True, stdout=subprocess.DEVNULL,
                                   stderr=subprocess.DEVNULL)
        self.started.append(process)
        return process

    def exit(self, process: subprocess.Popen[bytes]) -> None:
        """The program ends by itself (it crashed, or the person closed it); waited for, so its id is free again."""
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except OSError:
            pass
        process.wait(timeout=5)

    # A step runs past its time limit.

    def hanging(self, name: str = "inspect_active_window", seconds: float = 0.3, tier: int = 0) -> Capability:
        """A step named ``name`` that starts a helper of its own on the step's token and works until stopped, with a
        time limit of ``seconds``: it always runs past it."""

        def run(_arguments: dict[str, str], ctx: Any) -> str:
            helper = self.launch()
            ctx.cancel.track(helper)
            self.helpers.append(helper)
            while True:
                ctx.cancel.check()
                time.sleep(0.02)

        return Capability(name, tier, seconds, 0, False, frozenset(), run, lambda *_: (False, "not checked"), **FAKE_CONTRACT)

    # A file write fails.

    def read_only(self, folder: Path) -> Path:
        """``folder`` made read-only for real (chmod 0o500): creating or replacing a file in it fails. Undone at
        cleanup, so the temporary folder can be removed."""
        mode = folder.stat().st_mode & 0o777
        os.chmod(folder, 0o500)
        self.test.addCleanup(os.chmod, folder, mode)
        return folder

    # The Bridge stops answering.

    def bridge(self, page: dict[str, Any]) -> tuple[BrowserBridge, AddOnStandIn]:
        """A paired Bridge on a free loopback port with an add-on stand-in answering ``page``; stopped at cleanup."""
        bridge = BrowserBridge("f" * 48, port=0)
        bridge.start()
        self.test.addCleanup(bridge.stop)
        addon = AddOnStandIn(bridge, page)
        self.test.addCleanup(setattr, addon, "stopped", True)
        deadline = time.monotonic() + 3
        while not bridge.connected and time.monotonic() < deadline:
            time.sleep(0.02)
        return bridge, addon

    def _end_processes(self) -> None:
        for process in self.started:
            if process.poll() is None:
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except OSError:
                    pass
                process.wait(timeout=5)
