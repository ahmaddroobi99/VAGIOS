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
    """The user said stop. The caller must not take another step. Its message, when it has one, is what a step part
    way through says it left done, and is said instead of "Stopped." (voice_os.runtime.Runtime._stopped)."""


class CancelToken:
    def __init__(self, parent: CancelToken | None = None) -> None:
        self.cancelled = False
        # Tracked helpers: process id -> process group id.
        self._groups: dict[int, int] = {}
        # The steps' tokens (child), for Stop to cancel: held weakly, as their helpers are the parent's too.
        self._children: weakref.WeakSet[CancelToken] = weakref.WeakSet()
        self._parent = parent
        # Stop comes from the window's thread while a step's worker tracks helpers and makes children.
        self._lock = threading.Lock()

    def cancel(self) -> None:
        """Signal every tracked helper's process group once and cancel every child; again, it does nothing.

        A step's token signals only the helpers that step started, and the utterance's token forgets them, so a later
        Stop never signals them again."""
        groups = self._stop()
        for pgid in groups.values():
            _signal(pgid)
        if self._parent is not None:
            self._parent._forget(groups)

    def _stop(self) -> dict[int, int]:
        """Mark this token and its children cancelled; this token's own helpers, which the caller signals. A child's
        helpers are this token's too (track), so they are signalled once, here, not again by the child."""
        with self._lock:
            if self.cancelled:
                return {}
            self.cancelled = True
            groups = dict(self._groups)
            children = list(self._children)
        for child in children:
            child._stop()
        return groups

    def child(self) -> CancelToken:
        """A token for one step: cancelled with this one (Stop); cancelling it (the step's time limit) leaves this
        one and its other helpers alone. Made after this one was cancelled, it is cancelled already."""
        token = CancelToken(self)
        with self._lock:
            token.cancelled = self.cancelled
            if not token.cancelled:
                self._children.add(token)
        return token

    def check(self) -> None:
        if self.cancelled:
            raise Cancelled()

    def track(self, process: subprocess.Popen[bytes] | None) -> None:
        """A helper this task owns, ended by cancel. Never a program opened for the user.

        A step's helper is tracked by the utterance's token as well, so Stop ends it even after the step is over. One
        tracked on a token that is cancelled already (a step past its time limit whose worker went on) is signalled
        once and remembered nowhere, so a later Stop never signals its process id, which may be another program's by
        then."""
        if not isinstance(process, subprocess.Popen):
            return
        try:
            pgid = os.getpgid(process.pid)
        except OSError:
            return
        token: CancelToken | None = self
        stopped = False
        while token is not None:
            with token._lock:
                token._groups[process.pid] = pgid
                stopped = stopped or token.cancelled
            token = token._parent
        if stopped:
            self._forget({process.pid: pgid})
            _signal(pgid)

    def untrack(self, process: subprocess.Popen[bytes] | None) -> None:
        if isinstance(process, subprocess.Popen):
            self._forget({process.pid: 0})

    def _forget(self, groups: dict[int, int]) -> None:
        """Stop tracking these helpers, here and in every token above."""
        token: CancelToken | None = self
        while token is not None:
            with token._lock:
                for pid in groups:
                    token._groups.pop(pid, None)
            token = token._parent


def _signal(pgid: int) -> None:
    if pgid <= 1:
        return
    try:
        os.killpg(pgid, signal.SIGTERM)
    except OSError:
        pass
