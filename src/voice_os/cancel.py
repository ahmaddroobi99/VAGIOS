"""Stop a command between steps and kill the worker process group.

The token tracks only helpers Voice OS starts for the task itself: an allowlisted command, a test run, the
microphone recording, the spoken reply, the short-lived client that hands an address to a Firefox or VS Code
already open. Stop, Escape and the Voice OS window closing cancel it, and each tracked process group gets SIGTERM;
a step past its time limit cancels its own token only (below). A program a step opens for you (Firefox, a terminal, an editor, a file
manager, an app from the menu) is never tracked, so none of those ends it (REQ-P7-001.3, 001.5): Stop keeps it
from being brought forward and stops the steps after it, and the program stays open.

Each step runs on a child of the utterance's token (``child``, voice_os.runtime.Runtime._once). A step past its
time limit cancels its own child only, so only the helpers that step started end; the spoken reply and the rest of
the utterance go on. Stop cancels the utterance's token and every child with it. Cancelling a second time is a
no-op: what was tracked was signalled once, and a process id that ended since may belong to another program now.
"""

from __future__ import annotations

import os
import signal
import subprocess
import threading
import weakref


class Cancelled(Exception):
    """The user said stop. The caller must not take another step."""


class CancelToken:
    def __init__(self) -> None:
        self.cancelled = False
        self._groups: dict[int, int] = {}
        # The steps' tokens (child): held weakly, so a finished step's token is not kept for the utterance's life.
        self._children: weakref.WeakSet[CancelToken] = weakref.WeakSet()
        # Stop comes from the window's thread while a step's worker tracks helpers and makes children.
        self._lock = threading.Lock()

    def cancel(self) -> None:
        """Signal every tracked helper's process group once and cancel every child; again, it does nothing."""
        with self._lock:
            if self.cancelled:
                return
            self.cancelled = True
            groups = list(self._groups.values())
            children = list(self._children)
        for pgid in groups:
            _signal(pgid)
        for child in children:
            child.cancel()

    def child(self) -> CancelToken:
        """A token for one step: cancelled with this one (Stop); cancelling it (the step's time limit) leaves this
        one and its helpers alone. Made after this one was cancelled, it is cancelled already."""
        token = CancelToken()
        with self._lock:
            stopped = self.cancelled
            if not stopped:
                self._children.add(token)
        if stopped:
            token.cancel()
        return token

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
        with self._lock:
            self._groups[process.pid] = pgid
            stopped = self.cancelled
        if stopped:
            _signal(pgid)

    def untrack(self, process: subprocess.Popen[bytes] | None) -> None:
        if isinstance(process, subprocess.Popen):
            with self._lock:
                self._groups.pop(process.pid, None)


def _signal(pgid: int) -> None:
    if pgid <= 1:
        return
    try:
        os.killpg(pgid, signal.SIGTERM)
    except OSError:
        pass
