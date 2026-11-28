"""Stop from anywhere (W2-D of the 2026-11-25 completion run): ``voice-os stop`` from outside the window (detailed-b
SEC-007). Nothing here starts Voice OS, a window, the microphone or a desktop program: the running window is a stand-in
whose timer (voice_os.panel.Panel._follow) and Stop (Panel.stop_now) are the real ones, the request file is in a
temporary folder, and the only processes are sleepers this test starts and ends."""

from __future__ import annotations

import io
import os
import stat
import threading
import time
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest import mock
import tempfile

from tests.test_cancel_safety import Processes, ended, running
from tests.test_dictation import Desk, _actor
from tests.test_orb import FIREFOX, FakeGdk, FakeWindow
from voice_os import __main__ as cli
from voice_os import panel
from voice_os.cancel import Cancelled, CancelToken


def _window(actor) -> SimpleNamespace:
    """A stand-in for the running window: what Panel._follow and Panel.stop_now use, and nothing on screen."""
    shown: list[tuple[str, str]] = []
    window = SimpleNamespace(
        _closed=False, orb=SimpleNamespace(xid=lambda: None, follow=lambda _front, _area: None, refresh=lambda: None),
        overlay=SimpleNamespace(xid=lambda: None, follow=lambda _front: None),
        window=SimpleNamespace(get_window=lambda: None), _gdk=FakeGdk(FakeWindow(7, FIREFOX)), _follow_problem="",
        show_details=lambda: shown.append(("details", "")), holding=True, _space_down=True, cancel=actor.cancel,
        actor=actor, pause=SimpleNamespace(set_label=lambda _text: None), hands_free=None,
        _show=lambda lamp, line: shown.append((lamp, line)), _apply_board=lambda: None, stops=0, shown=shown)

    def stop_now() -> None:
        window.stops += 1
        panel.Panel.stop_now(window)

    window.stop_now = stop_now
    return window


def _ticking(window, until: threading.Event) -> threading.Thread:
    """The window's 0.7 s timer, faster: Panel._follow until ``until`` is set."""

    def tick() -> None:
        while not until.is_set():
            panel.Panel._follow(window)
            time.sleep(0.02)

    thread = threading.Thread(target=tick, daemon=True)
    thread.start()
    return thread


class StopCommandTests(unittest.TestCase):
    def setUp(self) -> None:
        self.state = Path(tempfile.mkdtemp())
        self.request = self.state / "stop.request"
        patcher = mock.patch.object(panel, "STOP_REQUEST", self.request)
        patcher.start()
        self.addCleanup(patcher.stop)

    def _stop(self) -> tuple[int, str, str]:
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = cli.main(["stop"])
        return code, out.getvalue(), err.getvalue()

    def test_a_stop_request_ends_the_step_and_its_helpers(self):
        processes = Processes(self)
        actor = _actor(Desk())
        token = CancelToken()
        actor.use_cancel(token)
        window = _window(actor)
        helper, yours = processes.start(), processes.start()
        token.track(helper)
        step_ended = threading.Event()

        def step() -> None:
            # A step that works until Stop reaches it, checking its token as every step does.
            try:
                while True:
                    token.check()
                    time.sleep(0.01)
            except Cancelled:
                step_ended.set()

        threading.Thread(target=step, daemon=True).start()
        done = threading.Event()
        ticker = _ticking(window, done)
        try:
            code, out, _err = self._stop()
        finally:
            done.set()
            ticker.join(5)
        self.assertEqual(code, 0)
        self.assertEqual(out.strip(), "Stopped.")
        self.assertEqual(window.stops, 1)
        self.assertTrue(step_ended.wait(3), "the running step went on after the stop request")
        self.assertTrue(ended(helper), "the step's helper process outlived the stop request")
        self.assertTrue(running(yours), "the stop request ended a program the step never started")
        self.assertTrue(actor.cancel.cancelled)
        self.assertFalse(actor.field.drafting)
        self.assertEqual(window.shown[-1], ("Idle", "Stopped. The microphone is off."))
        self.assertFalse(self.request.exists())

    def test_stop_with_nothing_running_exits_1_and_changes_nothing(self):
        (self.state / "settings.json").write_text("{}\n", encoding="utf-8")
        before = sorted((path.name, path.stat().st_mtime_ns) for path in self.state.iterdir())
        with mock.patch.object(cli, "STOP_WAIT", 0.1):
            code, out, err = self._stop()
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        self.assertEqual(err.strip(), "Voice OS is not running, so nothing was stopped.")
        self.assertEqual(sorted((path.name, path.stat().st_mtime_ns) for path in self.state.iterdir()), before)
        # With no state folder at all no Voice OS can run here (its lock is in that folder): none is made.
        missing = self.state / "gone"
        with mock.patch.object(panel, "STOP_REQUEST", missing / "stop.request"):
            code, out, err = self._stop()
        self.assertEqual((code, out), (1, ""))
        self.assertFalse(missing.exists())

    def test_the_request_file_is_private_and_removed_once_taken(self):
        mask = os.umask(0o002)
        self.addCleanup(os.umask, mask)
        modes: list[tuple[int, int]] = []
        exists = Path.exists

        def watch(path: Path) -> bool:
            if path == self.request and exists(path):
                modes.append((stat.S_IMODE(path.parent.stat().st_mode), stat.S_IMODE(path.stat().st_mode)))
            return exists(path)

        actor = _actor(Desk())
        window = _window(actor)
        with mock.patch.object(Path, "exists", watch), mock.patch.object(cli, "STOP_WAIT", 0.3):
            # No window takes it yet: the command removes its own request when the wait is over.
            self.assertEqual(self._stop()[0], 1)
        self.assertTrue(modes, "the request was never seen on disk")
        self.assertEqual(modes[0], (0o700, 0o600))
        self.assertFalse(self.request.exists())
        done = threading.Event()
        ticker = _ticking(window, done)
        try:
            self.assertEqual(self._stop()[0], 0)
            time.sleep(0.2)  # more ticks: a request taken once is not taken again
        finally:
            done.set()
            ticker.join(5)
        self.assertEqual(window.stops, 1)
        self.assertFalse(self.request.exists())

    def test_the_command_only_stops_and_a_request_left_before_a_start_is_dropped(self):
        """The stop subcommand takes no phrase or option (it can start nothing), and a request a window that is not
        running yet finds when it starts is stale: it is removed there and stops nothing."""
        import inspect

        with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            cli.main(["stop", "open", "firefox"])
        run = inspect.getsource(panel.Panel.run)
        self.assertIn("take_request(STOP_REQUEST)", run)
        self.assertLess(run.index("take_request(STOP_REQUEST)"), run.index("GLib.timeout_add(FOLLOW_MS, self._follow)"))


if __name__ == "__main__":
    unittest.main()
