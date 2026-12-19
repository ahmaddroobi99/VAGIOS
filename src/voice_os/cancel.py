"""Stop a command between steps and kill the worker process group.

The token tracks only helpers Voice OS starts for the task itself: an allowlisted command, a test run, the
microphone recording, the spoken reply, the short-lived client that hands an address to a Firefox or VS Code
already open. Stop, Escape and the Voice OS window closing cancel it, and each tracked process group gets SIGTERM,
then SIGKILL after GRACE_SECONDS when its leader has not ended (a build or server that traps SIGTERM), so Stop's last
side effect stays under 500 ms (AGENTS.md section 4). That SIGKILL comes from a daemon timer, which dies with the
process, so Quit waits for the helpers it signalled, a bounded time, and kills what is left (``end_signalled``); a step past its time limit cancels its own token only (below). A program a step opens for you (Firefox, a terminal, an editor, a file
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
import time
import weakref
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass

# How long a signalled helper has to end on SIGTERM before its process group gets SIGKILL: Stop -> last side effect
# must stay under 500 ms (AGENTS.md section 4).
GRACE_SECONDS = 0.3
# The longest the closing path (end_signalled) holds Quit: GRACE_SECONDS for SIGTERM, then as long again for SIGKILL
# to take. A helper cannot hold the window open longer, however many there are.
QUIT_BOUND = 2 * GRACE_SECONDS


class Cancelled(Exception):
    """The user said stop. The caller must not take another step. Its message, when it has one, is what a step part
    way through says it left done, and is said instead of "Stopped." (voice_os.runtime.Runtime._stopped)."""


class Ended(Cancelled):
    """An action Stop ended while it ran, which turned the Stop into its own result (a phrase's "Stopped.", a job's
    last words): raised inside its grant's block, so the gateway records it ``cancelled`` (GATE-2 fix round 1, the C2
    review's M1), and caught by its caller, which says ``result``. Fix round 4 (the coordinator's N6 decision): the
    action says what Stop met, and the gateway never infers it. ``started`` False: it did nothing (it looked for Stop
    before its effect), so the record says ``not_started``. ``returned`` True: its effect ran to its end and its proof
    follows (``proved``, which its caller reports with ``Gateway.verified``), so the record says ``returned`` and then
    the proof."""

    def __init__(self, result: object, *, started: bool = True, returned: bool = False, proved: bool = False) -> None:
        super().__init__()
        self.result = result
        self.started = started
        self.returned = returned
        self.proved = proved


@dataclass(frozen=True)
class Helper:
    """A tracked helper: its process group, and the process itself, so the group is sent SIGKILL only while its
    leader has not been waited for (until then its process id, and so the group id, cannot be another program's)."""

    pgid: int
    process: subprocess.Popen[bytes]


class CancelToken:
    def __init__(self, parent: CancelToken | None = None) -> None:
        self.cancelled = False
        # Tracked helpers: process id -> its group and process.
        self._groups: dict[int, Helper] = {}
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
        for helper in groups.values():
            _signal(helper)
        if self._parent is not None:
            self._parent._forget(groups)

    def _stop(self) -> dict[int, Helper]:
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
        helper = Helper(pgid, process)
        token: CancelToken | None = self
        stopped = False
        while token is not None:
            with token._lock:
                token._groups[process.pid] = helper
                stopped = stopped or token.cancelled
            token = token._parent
        if stopped:
            self._forget({process.pid: helper})
            _signal(helper)

    def untrack(self, process: subprocess.Popen[bytes] | None) -> None:
        if isinstance(process, subprocess.Popen):
            self._forget({process.pid: Helper(0, process)})

    def _forget(self, groups: dict[int, Helper]) -> None:
        """Stop tracking these helpers, here and in every token above."""
        token: CancelToken | None = self
        while token is not None:
            with token._lock:
                for pid in groups:
                    token._groups.pop(pid, None)
            token = token._parent


def _signal(helper: Helper) -> None:
    """SIGTERM to the helper's group now; SIGKILL to it after GRACE_SECONDS if its leader still has not ended. A
    helper already waited for is not signalled at all: its process id, and so its group id, may be another
    program's now."""
    if helper.pgid <= 1 or helper.pgid == os.getpgrp() or helper.process.returncode is not None:
        return
    try:
        os.killpg(helper.pgid, signal.SIGTERM)
    except OSError:
        return
    with _SIGNALLED_LOCK:
        _SIGNALLED[helper.process.pid] = (helper, time.monotonic())
    # A daemon: it dies with the process, so Quit does not rely on it (end_signalled).
    timer = threading.Timer(GRACE_SECONDS, _kill, (helper,))
    timer.daemon = True
    timer.start()


# Helpers sent SIGTERM whose SIGKILL timer has not run yet: process id -> the helper and when it was signalled.
_SIGNALLED: dict[int, tuple[Helper, float]] = {}
_SIGNALLED_LOCK = threading.Lock()


def end_signalled() -> list[int]:
    """Quit (voice_os.panel.Panel._on_destroy, after it cancelled): the helpers signalled less than GRACE_SECONDS ago
    are waited for until their grace time is over, and each one still running then gets SIGKILL and up to
    GRACE_SECONDS more to end, so none outlives Voice OS with no parent (C2 of the reliability lens, 2026-11-26).
    Bounded by QUIT_BOUND; a helper that ended on SIGTERM costs no wait. The process ids that needed SIGKILL."""
    with _SIGNALLED_LOCK:
        pending = list(_SIGNALLED.values())
        _SIGNALLED.clear()
    left = [helper for helper, at in pending if not _waited(helper.process, at + GRACE_SECONDS)]
    # A leader may end on SIGTERM while a child in the same group ignores it.  Waiting for the leader alone
    # therefore cannot prove that the process group is gone; SIGKILL the tracked group after the grace deadline
    # even if the leader already ended.
    for helper in {helper.process.pid: helper for helper, _ in pending}.values():
        _kill(helper)
    for helper in left:
        _kill(helper)
    deadline = time.monotonic() + GRACE_SECONDS
    for helper in left:
        _waited(helper.process, deadline)
    return [helper.process.pid for helper in left]


def _waited(process: subprocess.Popen[bytes], deadline: float) -> bool:
    """Whether the helper's leader ended by ``deadline`` (time.monotonic)."""
    try:
        process.wait(timeout=max(0.0, deadline - time.monotonic()))
    except subprocess.TimeoutExpired:
        return False
    return True


def _kill(helper: Helper) -> None:
    """SIGKILL to a signalled helper's group while it is still its own group.

    The leader may have ended on SIGTERM while a child in the group is stubborn; its ``returncode`` is therefore
    not a reason to leave the group alive.  The process id remains the process-group id as long as a group member
    remains, and no leader wait can prove the child was gone.
    """
    with _SIGNALLED_LOCK:
        if _SIGNALLED.get(helper.process.pid, (None, 0.0))[0] is helper:
            del _SIGNALLED[helper.process.pid]
    process = helper.process
    if helper.pgid != process.pid:
        return
    try:
        os.killpg(helper.pgid, signal.SIGKILL)
    except OSError:
        pass


# The cancel token of the typing part whose phrase runs now (voice_os.phrases, the writer's replacement and undo): the
# desktop helpers started meanwhile (voice_os.desktop: xdotool, xclip) are tracked by it, so Stop ends them (GATE-2 fix
# round 1, the C2 review's M2). None outside such a phrase.
_HELPERS: ContextVar[CancelToken | None] = ContextVar("voice_os_helpers", default=None)


def helpers() -> CancelToken | None:
    """The token that tracks the desktop helpers started now (``tracking``), or None."""
    return _HELPERS.get()


@contextmanager
def tracking(token: object) -> Iterator[None]:
    """While the body runs, the desktop helpers it starts are tracked by ``token`` (a part's cancel token; anything
    else tracks nothing)."""
    reset = _HELPERS.set(token if isinstance(token, CancelToken) else None)
    try:
        yield
    finally:
        _HELPERS.reset(reset)


def end_group(process: subprocess.Popen[bytes], seconds: float) -> tuple[bytes, bool]:
    """Wait up to ``seconds`` for a helper started in its own session (start_new_session=True) and read its output:
    (output, whether it ran past ``seconds``). Past it, its group gets SIGTERM, then SIGKILL after GRACE_SECONDS, and
    the wait for its output is bounded too: a program that left the group and still holds the output open is not
    waited for (its output is not read)."""
    try:
        output, _ = process.communicate(timeout=seconds)
        return output or b"", False
    except subprocess.TimeoutExpired:
        pass
    for sent in (signal.SIGTERM, signal.SIGKILL):
        if process.returncode is None and process.pid != os.getpgrp():
            try:
                os.killpg(process.pid, sent)
            except OSError:
                pass
        try:
            output, _ = process.communicate(timeout=GRACE_SECONDS)
            return output or b"", True
        except subprocess.TimeoutExpired:
            continue
    if process.stdout is not None:
        process.stdout.close()
    try:
        process.wait(timeout=GRACE_SECONDS)
    except subprocess.TimeoutExpired:
        pass
    return b"", True
