"""Stop a command between steps and kill the worker process group.

The token tracks only helpers Voice OS starts for the task itself: an allowlisted command, a test run, the
microphone recording, the spoken reply, the short-lived client that hands an address to a Firefox or VS Code
already open. Stop, Escape, a step past its time limit and the Voice OS window closing all cancel it, and each
tracked process group gets SIGTERM. A program a step opens for you (Firefox, a terminal, an editor, a file
manager, an app from the menu) is never tracked, so none of those ends it (REQ-P7-001.3, 001.5): Stop keeps it
from being brought forward and stops the steps after it, and the program stays open.
"""

from __future__ import annotations

import os
import signal
import subprocess


class Cancelled(Exception):
    """The user said stop. The caller must not take another step."""


class CancelToken:
    def __init__(self) -> None:
        self.cancelled = False
        self._groups: dict[int, int] = {}

    def cancel(self) -> None:
        self.cancelled = True
        for pgid in list(self._groups.values()):
            _signal(pgid)

    def check(self) -> None:
        if self.cancelled:
            raise Cancelled()

    def track(self, process: subprocess.Popen[bytes] | None) -> None:
        """A helper this task owns, ended by cancel. Never a program opened for the user."""
        if not isinstance(process, subprocess.Popen):
            return
        try:
            pgid = os.getpgid(process.pid)
        except OSError:
            return
        self._groups[process.pid] = pgid
        if self.cancelled:
            _signal(pgid)

    def untrack(self, process: subprocess.Popen[bytes] | None) -> None:
        if isinstance(process, subprocess.Popen):
            self._groups.pop(process.pid, None)


def _signal(pgid: int) -> None:
    if pgid <= 1:
        return
    try:
        os.killpg(pgid, signal.SIGTERM)
    except OSError:
        pass
