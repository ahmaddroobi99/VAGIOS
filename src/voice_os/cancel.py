"""Stop a command between steps and kill the worker process group."""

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
