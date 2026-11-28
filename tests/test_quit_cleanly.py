"""W5-D quit-cleanly: Voice OS quits without leaving a helper behind (C2 of the reliability lens of 2026-11-26).

Quit, SIGTERM, SIGHUP and SIGINT all end in the window's ``_on_destroy`` (voice_os.panel). The SIGKILL that follows
a helper's SIGTERM is sent by a daemon timer (voice_os.cancel), which dies with the process, so the closing path
itself waits for the signalled helpers a bounded time and kills what is left (``cancel.end_signalled``). These tests
start real child processes in their own session, the way Voice OS starts its helpers, and every one is killed in a
``finally`` whatever the result.
"""

from __future__ import annotations

import os
import signal
import subprocess
import sys
import threading
import time
import unittest
from types import SimpleNamespace

from voice_os import cancel
from voice_os.cancel import CancelToken

# A helper that ignores SIGTERM (a build or a server that traps it) and says when it is ready to be signalled.
STUBBORN = "import signal, time; signal.signal(signal.SIGTERM, signal.SIG_IGN); print('ready', flush=True); time.sleep(60)"
# A helper that ends at once on SIGTERM.
OBEDIENT = "import time; print('ready', flush=True); time.sleep(60)"


def _start(code: str) -> subprocess.Popen[bytes]:
    process = subprocess.Popen([sys.executable, "-c", code], stdout=subprocess.PIPE, start_new_session=True)
    assert process.stdout is not None
    process.stdout.readline()  # its SIGTERM handler is in place
    return process


def _end(process: subprocess.Popen[bytes]) -> None:
    """Whatever the test found: the helper's group is gone and its leader waited for."""
    try:
        os.killpg(process.pid, signal.SIGKILL)
    except OSError:
        pass
    try:
        process.wait(timeout=5)
    except subprocess.TimeoutExpired:
        pass
    if process.stdout is not None:
        process.stdout.close()


def _window(token: CancelToken) -> SimpleNamespace:
    """The window's own attributes that _on_destroy uses (as tests/test_agentjobs.py builds them)."""
    actor = SimpleNamespace(cancel=CancelToken(), quit=lambda: 0)
    return SimpleNamespace(_closed=False, holding=True, cancel=token, actor=actor, _schedule_stop=threading.Event(),
                           _gtk=SimpleNamespace(main_quit=lambda: None))


def _running(process: subprocess.Popen[bytes]) -> bool:
    return process.poll() is None


class ClosingTests(unittest.TestCase):
    def test_a_helper_that_ignores_sigterm_is_gone_when_quit_returns(self):
        from voice_os import panel

        process = _start(STUBBORN)
        try:
            token = CancelToken()
            token.track(process)
            panel.Panel._on_destroy(_window(token))
            # Not 0.3 s later from a daemon timer: the process exits right after the main loop quits.
            self.assertFalse(_running(process), "a helper that ignores SIGTERM outlives the closing path")
            self.assertEqual(process.returncode, -signal.SIGKILL)
        finally:
            _end(process)

    def test_quit_is_bounded_and_costs_nothing_when_helpers_exit(self):
        from voice_os import panel

        stubborn = [_start(STUBBORN), _start(STUBBORN)]
        obedient = _start(OBEDIENT)
        try:
            token = CancelToken()
            for process in (*stubborn, obedient):
                token.track(process)
            began = time.monotonic()
            panel.Panel._on_destroy(_window(token))
            spent = time.monotonic() - began
            # The stated bound: GRACE_SECONDS for SIGTERM, then GRACE_SECONDS for SIGKILL to take (cancel.QUIT_BOUND),
            # however many helpers there are; a helper cannot hold the window open. The slack is for a loaded host.
            self.assertEqual(cancel.QUIT_BOUND, 2 * cancel.GRACE_SECONDS)
            self.assertLess(spent, cancel.QUIT_BOUND + 0.5)
            self.assertFalse(any(_running(process) for process in (*stubborn, obedient)))
        finally:
            for process in (*stubborn, obedient):
                _end(process)
        # A helper that ends at once on SIGTERM costs no grace time.
        process = _start(OBEDIENT)
        try:
            token = CancelToken()
            token.track(process)
            began = time.monotonic()
            panel.Panel._on_destroy(_window(token))
            self.assertLess(time.monotonic() - began, cancel.GRACE_SECONDS)
            self.assertFalse(_running(process))
        finally:
            _end(process)
        # And nothing running costs nothing.
        began = time.monotonic()
        panel.Panel._on_destroy(_window(CancelToken()))
        self.assertLess(time.monotonic() - began, 0.1)

    def test_a_helper_stop_ended_long_ago_is_not_waited_for_or_signalled_again(self):
        """Stop's timer ends a stubborn helper as before; the closing path afterwards has nothing left to wait for."""
        process = _start(STUBBORN)
        try:
            token = CancelToken()
            token.track(process)
            token.cancel()
            deadline = time.monotonic() + 5
            while _running(process) and time.monotonic() < deadline:
                time.sleep(0.05)
            self.assertFalse(_running(process), "Stop's own timer no longer kills a helper that ignores SIGTERM")
            began = time.monotonic()
            self.assertEqual(cancel.end_signalled(), [])
            self.assertLess(time.monotonic() - began, 0.1)
        finally:
            _end(process)


if __name__ == "__main__":
    unittest.main()
