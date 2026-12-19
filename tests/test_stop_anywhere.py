"""Stop from anywhere (W2-D of the 2026-11-25 completion run): ``voice-os stop`` from outside the window (detailed-b
SEC-007), the orb's Stop and Reject (UI-004), and a spoken stop heard while a command runs in hands-free mode (S3).
Nothing here starts Voice OS, a window, the microphone or a desktop program: the running window is a stand-in whose
timer (voice_os.panel.Panel._follow) and Stop (Panel.stop_now) are the real ones, the request file is in a temporary
folder, the recorder and the recognizer are fakes, and the only processes are sleepers this test starts and ends."""

from __future__ import annotations

import contextlib
import inspect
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
        _show=lambda lamp, line: shown.append((lamp, line)), _apply_board=lambda: None, stops=0, shown=shown,
        _worker_alive=False, _stop_watch=None, _stop_asked=[])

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

    def _stop_over(self, window, before=None) -> tuple[int, str, str]:
        """`voice-os stop` while the window's timer runs; ``before`` runs once the timer has started."""
        done = threading.Event()
        out, err = io.StringIO(), io.StringIO()
        with redirect_stderr(err):
            ticker = _ticking(window, done)
            try:
                if before is not None:
                    before()
                with redirect_stdout(out):
                    code = cli.main(["stop"])
            finally:
                done.set()
                ticker.join(5)
        return code, out.getvalue(), err.getvalue()

    def test_a_failed_stop_is_said_exits_1_and_the_timer_tick_goes_on(self):
        """C3 of review r1 and the coordinator's answer 1: "Stopped." only when the window says its Stop was done; a
        Stop that fails in the window is said by the command, which exits 1, is written to the window's start log, and
        the rest of that timer tick (the orb's placement and redraw) still runs."""
        actor = _actor(Desk())
        window = _window(actor)
        refreshed: list[int] = []
        window.orb = SimpleNamespace(xid=lambda: None, follow=lambda _front, _area: None,
                                     refresh=lambda: refreshed.append(1))
        actor.halt = mock.Mock(side_effect=OSError(28, "No space left on device"))
        code, out, err = self._stop_over(window)
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        self.assertIn("Voice OS took the stop request, but its Stop failed: OSError: [Errno 28] No space left on "
                      "device", err)
        self.assertNotIn("Stopped.", err)
        self.assertEqual(window.stops, 1)
        self.assertIn("Voice OS stop failed part way: OSError: [Errno 28] No space left on device", err)
        # One tick that takes a request whose Stop fails: the orb is still placed and redrawn in that tick.
        self.request.write_text("feedc0de\n", encoding="utf-8")
        refreshed.clear()
        with redirect_stderr(io.StringIO()) as tick:
            self.assertTrue(panel.Panel._follow(window))
        self.assertEqual(window.stops, 2)
        self.assertEqual(refreshed, [1], "the timer tick that took the request ended before the orb was redrawn")
        self.assertNotIn("orb: OSError", tick.getvalue())
        self.assertFalse(self.request.exists())

    def test_stopped_is_said_only_once_a_command_still_ending_has_ended(self):
        """The window answers once the command its Stop found running has ended (Panel._watch_stop); if it has not
        STOP_LATE_SECONDS after the Stop, the command says so and exits 1."""
        actor = _actor(Desk())
        window = _window(actor)
        window._worker_alive = True  # a command that ends only when told to, as one still saying "Stopped."
        timer = threading.Timer(0.5, lambda: setattr(window, "_worker_alive", False))
        self.addCleanup(timer.cancel)
        began = time.monotonic()
        code, out, _err = self._stop_over(window, before=timer.start)
        self.assertEqual((code, out.strip()), (0, "Stopped."))
        self.assertGreaterEqual(time.monotonic() - began, 0.5, "Stopped. was said before the command had ended")
        window._worker_alive = True  # and one that does not end
        with mock.patch.object(panel, "STOP_LATE_SECONDS", 0.2):
            code, out, err = self._stop_over(window)
        self.assertEqual((code, out), (1, ""))
        self.assertIn("Voice OS took the stop request, but a command had not ended 0.2 seconds later.", err)

    def test_the_request_is_never_written_through_a_link_or_over_a_file_it_did_not_make(self):
        """Item 7 of the coordinator's answer 1: the request is a new private file of the command's own (no link is
        followed, nothing that was there is truncated or removed); a request already there is left alone."""
        target = self.state / "settings.json"
        target.write_text('{"kept": true}\n', encoding="utf-8")
        self.request.symlink_to(target)
        with mock.patch.object(cli, "STOP_WAIT", 0.1):
            code, out, err = self._stop()
        self.assertEqual((code, out), (1, ""))
        self.assertIn("A stop request is already waiting", err)
        self.assertEqual(target.read_text(encoding="utf-8"), '{"kept": true}\n')
        self.assertTrue(self.request.is_symlink())
        self.request.unlink()
        self.request.write_text("someone else's\n", encoding="utf-8")
        with mock.patch.object(cli, "STOP_WAIT", 0.1):
            code, out, err = self._stop()
        self.assertEqual((code, out), (1, ""))
        self.assertEqual(self.request.read_text(encoding="utf-8"), "someone else's\n")
        source = inspect.getsource(cli._stop)
        self.assertIn("O_EXCL", source)
        self.assertIn("O_NOFOLLOW", source)


class OrbControlTests(unittest.TestCase):
    """The orb's Stop and Reject controls (detailed-b UI-004) run the window's own paths: the Stop button's
    Panel.stop_now, and for Reject the word "reject" through the turn words heard hands-free take."""

    def test_the_orb_is_given_the_stop_button_and_the_spoken_reject(self):
        import inspect

        built = inspect.getsource(panel.Panel.__init__)
        self.assertIn("on_stop=self.stop_now", built)
        self.assertIn("on_reject=self.reject_now", built)

    def test_reject_on_the_orb_refuses_what_waits_as_the_spoken_word_does(self):
        from tests.test_approvals import Clock, Spoken
        from tests.test_controls import _actor as controls_actor
        from tests.test_m1 import Desk as PlainDesk

        home = Path(tempfile.mkdtemp())
        (home / "Documents").mkdir()
        actor = controls_actor(PlainDesk())
        actor.runtime.home = home
        clock = Clock()
        actor.runtime.clock = clock
        actor.runtime.notes["reports"] = [("Page one", "First finding.", "https://example.org/one")]
        spoken = Spoken(actor, clock)
        asked = spoken.hands_free("save the summary to a text file called robotics findings")
        self.assertIn("Say approve", asked)
        self.assertIsNotNone(actor.approvals.waiting())
        fake = spoken._window()
        fake._hands_free_act = lambda text: panel.Panel._hands_free_act(fake, text)
        before = len(spoken.said)
        with mock.patch.object(panel, "speak", spoken._play), mock.patch("gi.repository.GLib.idle_add", return_value=1):
            panel.Panel.reject_now(fake)
            deadline = time.monotonic() + 5
            while len(spoken.said) == before and time.monotonic() < deadline:
                time.sleep(0.01)
        self.assertGreater(len(spoken.said), before, "Reject on the orb said nothing")
        self.assertIsNone(actor.approvals.waiting())
        self.assertIsNone(actor.runtime.pending)
        # The approval was refused: approving now makes nothing.
        spoken.hands_free("approve")
        self.assertFalse((home / "Documents" / "robotics-findings.txt").exists())

    def test_while_an_approved_form_fill_runs_the_orb_offers_stop_not_reject(self):
        """S1 of review r1 (its probe StaleRejectProbe): after "approve" for a waiting form fill, the fill runs (a
        browser operation) while the orb's approval line is still the question's, refreshed only after the turn. A
        Reject box then would do nothing (reject_now finds the worker busy): the orb offers Stop, which the Stop
        button's path reaches. The window's real _hands_free_act runs on the stand-in, and a real OrbModel is fed as
        Panel._show and _apply_board feed it."""
        from tests.test_approvals import Clock, Spoken
        from tests.test_controls import _actor as controls_actor
        from tests.test_m1 import Desk as PlainDesk
        from voice_os.orb import OrbModel

        actor = controls_actor(PlainDesk())
        clock = Clock()
        actor.runtime.clock = clock
        spoken = Spoken(actor, clock)
        model = OrbModel()
        fake = spoken._window()
        fake._idle_show = lambda state, detail: model.show(state, detail)
        fake._idle_board = lambda: model.approval(actor.board_lines()[1])
        actor.runtime.on_plan = lambda text: panel.Panel._idle_plan(fake, text)
        actor.forms.pending = SimpleNamespace(until=1e12)  # a fill waits: the board's approval line is not "none"
        fake._idle_board()
        model.show("Approval", "Waiting for you. Say approve or reject. The microphone is on.")
        self.assertEqual(model.view().control, "Reject")
        seen: list[str] = []

        def fill() -> str:
            actor.forms.pending = None  # as the real approve_fill takes the proposal first
            seen.append(model.view().control)  # what the orb offers while the fill runs
            return "I filled the form."

        with mock.patch.object(actor.forms, "approve_fill", fill), mock.patch.object(panel, "speak", spoken._play), \
                mock.patch("gi.repository.GLib.idle_add", side_effect=lambda call, *args: call(*args)):
            panel.Panel._hands_free_act(fake, "approve")
        self.assertEqual(seen, ["Stop"], "while the approved fill ran the orb offered a Reject that does nothing")

    def test_while_an_approved_file_save_is_written_the_orb_offers_stop_not_reject(self):
        """S1 of review r1, its second path (the runtime's approved step, probe test_runtime_step_calibration): at the
        moment makefiles._write_new writes the approved file the orb offers Stop. The real _hands_free_act, Actor and
        runtime on the stand-in, and a real OrbModel fed as the window feeds it."""
        from tests.test_approvals import Clock, Spoken
        from tests.test_controls import _actor as controls_actor
        from tests.test_m1 import Desk as PlainDesk
        from voice_os import makefiles
        from voice_os.orb import OrbModel

        home = Path(tempfile.mkdtemp())
        (home / "Documents").mkdir()
        actor = controls_actor(PlainDesk())
        actor.runtime.home = home
        clock = Clock()
        actor.runtime.clock = clock
        actor.runtime.notes["reports"] = [("Page one", "First finding.", "https://example.org/one")]
        spoken = Spoken(actor, clock)
        spoken.hands_free("save the summary to a text file called robotics findings")
        model = OrbModel()
        fake = spoken._window()
        fake._idle_show = lambda state, detail: model.show(state, detail)
        fake._idle_board = lambda: model.approval(actor.board_lines()[1])
        actor.runtime.on_plan = lambda text: panel.Panel._idle_plan(fake, text)
        fake._idle_board()
        model.show("Approval", "Waiting for you. Say approve or reject. The microphone is on.")
        self.assertEqual(model.view().control, "Reject")
        real = makefiles._write_new
        seen: list[str] = []

        def write(*args, **kwargs):
            seen.append(model.view().control)  # what the orb offers as the approved file is written
            return real(*args, **kwargs)

        with mock.patch.object(makefiles, "_write_new", write), mock.patch.object(panel, "speak", spoken._play), \
                mock.patch("gi.repository.GLib.idle_add", side_effect=lambda call, *args: call(*args)):
            panel.Panel._hands_free_act(fake, "approve")
        self.assertTrue((home / "Documents" / "robotics-findings.txt").exists())
        self.assertEqual(seen, ["Stop"], "while the approved save was written the orb offered a Reject that does nothing")


class OwnClickTests(unittest.TestCase):
    """S2 of review r1 (decided in the coordinator's answer 1): a click Voice OS sends never lands on the orb's Stop
    box, and one the orb could have taken is never reported as done. The window wraps its desktop's pointer actions
    so the orb steps aside for each (panel.keep_clicks_off_the_orb); the orb is the real OrbWindow on the recording
    GTK fakes of tests/test_orb.py, the desktop a stand-in that records what the orb's input shape was at each
    action (nothing reaches xdotool or a display)."""

    def _orb(self):
        from tests.test_orb import FAKE_GDK, FAKE_GTK, _model
        from voice_os.orb import OrbWindow, control_rect

        model, _clock = _model()
        window = OrbWindow(FAKE_GTK, FAKE_GDK, model, on_left=lambda: None, on_right=lambda: None,
                           on_stop=lambda: None, on_reject=lambda: None)
        with mock.patch("gi.repository.GLib.timeout_add", return_value=1):
            model.show("Working", "Heard: click two")
            window.refresh()
        x, y, width, height = control_rect(model.view())
        middle = (x + width // 2, y + height // 2)
        return window, lambda: window.window.called("input_shape_combine_region")[-1][0].contains_point(*middle)

    def _desk(self, box_takes_clicks):
        seen: list[tuple[str, bool]] = []

        class Desk:
            def _action(self, name):
                seen.append((name, box_takes_clicks()))

            def click(self, x, y, window=None):
                self._action("click")

            def point(self, x, y, window=None):
                self._action("point")

            def press_button(self, button, count=1):
                self._action("press_button")

            def wheel(self, button, clicks):
                self._action("wheel")

            def scroll(self, wid, clicks, *, down):
                self._action("scroll")

            def click_word(self, window, word):
                self.click(0, 0, window=window)

        return Desk(), seen

    def test_voice_os_s_pointer_actions_run_with_the_orb_aside(self):
        window, box_takes_clicks = self._orb()
        desk, seen = self._desk(box_takes_clicks)
        panel.keep_clicks_off_the_orb(desk, window)
        self.assertTrue(box_takes_clicks())
        desk.click(310, 20)
        desk.click_word(7, SimpleNamespace(left=0, top=0, width=4, height=4))
        desk.point(310, 20)
        desk.press_button(1)
        desk.wheel(5, 3)
        desk.scroll(7, 3, down=True)
        self.assertEqual(seen, [(name, False) for name in ("click", "click", "point", "press_button", "wheel",
                                                           "scroll")])
        self.assertTrue(box_takes_clicks(), "the Stop box did not come back after Voice OS's own clicks")
        self.assertIn("keep_clicks_off_the_orb(desktop, self.orb)", inspect.getsource(panel.Panel.__init__))

    def test_a_click_the_orb_could_take_is_refused_not_reported(self):
        from voice_os.orb import OrbInTheWay

        window, box_takes_clicks = self._orb()
        desk, seen = self._desk(box_takes_clicks)
        panel.keep_clicks_off_the_orb(desk, window)
        failed: list[BaseException] = []

        def worker() -> None:
            try:
                desk.click(310, 20)
            except OrbInTheWay as exc:
                failed.append(exc)

        with mock.patch("gi.repository.GLib.idle_add", return_value=1), mock.patch("voice_os.orb.ASIDE_WAIT", 0.05):
            thread = threading.Thread(target=worker)
            thread.start()
            thread.join(5)
        self.assertEqual(len(failed), 1, "a click went ahead while the orb's Stop box could take it")
        self.assertEqual(seen, [])
        self.assertTrue(box_takes_clicks())


SPEECH = b"x" * 9600  # handsfree.MIN_AUDIO_BYTES: one stretch of speech


class SpokenStopTests(unittest.TestCase):
    """S3 of the coordinator (2026-11-28): in hands-free mode a spoken stop is heard while a command runs. The loop is
    the real voice_os.handsfree.HandsFree; the window's parts it is given (Panel._hands_free_ready, _stop_ready,
    _stop_heard, stop_now) are the real ones on a stand-in; the recorder and the recognizer are fakes, so no
    microphone opens."""

    def setUp(self) -> None:
        from voice_os.handsfree import Gate, HandsFree

        self.actor = _actor(Desk())
        self.token = CancelToken()
        self.actor.use_cancel(self.token)
        window = _window(self.actor)
        window.cancel = self.token
        window.holding = False
        window.hands_free_on = True
        window._worker_alive = False
        window.speaking = False
        window.collect_draft = False
        window._quiet_until = 0.0
        window.heard = []
        window._set_heard = window.heard.append
        self.window = window
        self.recorded = 0
        self.during: list[bool] = []
        self.stop_words: list[str] = []  # what the stop recognizer hears, one per recording while the command runs
        self.outcome: list[str] = []
        self.dropped_after = 0  # the command ends by itself after this many recordings while it runs (0: never)
        self.speaks_while_running = False  # she starts speaking as the command starts (a reply, a progress line)
        self.recorded_while_running = threading.Event()

        def record(keep_going) -> bytes:
            if not keep_going():
                return b""
            self.recorded += 1
            running = window._worker_alive
            self.during.append(running)
            if running:
                time.sleep(0.02)
                if self.dropped_after and self.during.count(True) >= self.dropped_after:
                    self.recorded_while_running.set()
            return SPEECH

        def command(text: str) -> None:
            # The window's turn: the worker is alive until the step ends, by Stop or by itself.
            if self.speaks_while_running:
                window.speaking = True
            window._worker_alive = True
            try:
                end = time.monotonic() + 5
                while time.monotonic() < end:
                    if self.token.cancelled:
                        self.outcome.append(f"{text}: stopped")
                        return
                    if self.recorded_while_running.is_set():
                        self.outcome.append(f"{text}: finished")
                        return
                    time.sleep(0.01)
                self.outcome.append(f"{text}: still running")
            finally:
                window._worker_alive = False

        window.hands_free = HandsFree(
            record=record, decode=lambda _audio: "layla run the tests", act=command, ignored=window.heard.append,
            ready=lambda: panel.Panel._hands_free_ready(window), actor=self.actor, gate=Gate(),
            sleep=lambda _seconds: None, stop_ready=lambda: panel.Panel._stop_ready(window),
            hear_stop=lambda _audio: self.stop_words.pop(0) if self.stop_words else "",
            on_stop=lambda: panel.Panel._stop_heard(window))
        self.loop = window.hands_free
        idle = mock.patch("gi.repository.GLib.idle_add", side_effect=lambda call, *args: call(*args))
        idle.start()
        self.addCleanup(idle.stop)

    def test_stop_said_while_a_command_runs_stops_it(self):
        self.stop_words = ["", "stop"]
        began = time.monotonic()
        self.assertEqual(self.loop.once(), "acted")
        self.assertLess(time.monotonic() - began, 3)
        self.assertEqual(self.outcome, ["run the tests: stopped"])
        self.assertTrue(self.token.cancelled)
        self.assertEqual(self.window.stops, 1, "the Stop button's own stop_now did not run")
        self.assertEqual(self.window.shown[-1], ("Hands-free", "Stopped. Still listening. The microphone is on."))
        self.assertGreaterEqual(self.during.count(True), 2)

    def test_other_words_heard_while_a_command_runs_are_dropped_and_logged_nowhere(self):
        self.stop_words = ["open firefox", "layla resume", "delete my files", "approve"]
        self.dropped_after = 4
        audit_before = len(self.actor.runtime.audit.records)
        out, err = io.StringIO(), io.StringIO()
        with mock.patch.object(self.actor, "accept", wraps=self.actor.accept) as accept, redirect_stdout(out), \
                redirect_stderr(err):
            self.assertEqual(self.loop.once(), "acted")
        self.assertEqual(self.outcome, ["run the tests: finished"])
        self.assertFalse(self.token.cancelled)
        self.assertEqual(self.window.stops, 0)
        accept.assert_not_called()
        self.assertEqual(self.window.heard, [])
        self.assertEqual((out.getvalue(), err.getvalue()), ("", ""))
        self.assertEqual(len(self.actor.runtime.audit.records), audit_before)
        self.assertIsNone(self.actor.approvals.waiting())
        # Nothing was kept for later: the next turn hears only what is said then (once her name's follow-up is over).
        self.loop.gate.follow_until = self.loop.gate.talk_until = 0.0
        self.window.hands_free.decode = lambda _audio: "this is just people talking"
        self.assertEqual(self.loop.once(), "ignored")
        self.assertEqual(self.outcome, ["run the tests: finished"])

    def test_a_spoken_stop_ends_a_command_of_the_window_s_own_turn_and_other_words_reach_nothing(self):
        """The reviewer's probe SpokenStopRealActProbe (review r1, adopted at the coordinator's answer 1): the loop wired
        as Panel._start_hands_free wires it, with the window's real _hands_free_act, _hands_free_ready, _stop_ready and
        _stop_heard; a command that works until cancelled is stopped by a spoken stop, and "open firefox" and
        "approve" heard meanwhile reach nothing."""
        from tests.test_approvals import Clock, Spoken
        from tests.test_controls import _actor as controls_actor
        from tests.test_m1 import Desk as PlainDesk
        from voice_os.handsfree import Gate, HandsFree

        actor = controls_actor(PlainDesk())
        spoken = Spoken(actor, Clock())
        fake = spoken._window()
        fake.holding = False
        fake.hands_free_on, fake.collect_draft = True, False
        fake.stops = 0

        def stop_now() -> None:
            fake.stops += 1
            fake.cancel.cancel()

        fake.stop_now = stop_now
        accepted: list[str] = []
        real_accept = actor.accept

        def accept(text):
            accepted.append(text)
            if text != "run the tests":
                return real_accept(text)
            end = time.monotonic() + 5
            try:
                while time.monotonic() < end:
                    fake.cancel.check()
                    time.sleep(0.01)
            except Cancelled:
                return "Stopped."
            return "Still running."

        heard = iter(["open firefox", "approve", "stop"])
        loop = HandsFree(
            record=lambda keep: (time.sleep(0.05), SPEECH)[1] if keep() else b"",
            decode=lambda _a: "layla run the tests", act=lambda text: panel.Panel._hands_free_act(fake, text),
            ignored=lambda _h: None, ready=lambda: panel.Panel._hands_free_ready(fake), actor=actor, gate=Gate(),
            sleep=lambda _s: None, stop_ready=lambda: panel.Panel._stop_ready(fake),
            hear_stop=lambda _a: next(heard, ""), on_stop=lambda: panel.Panel._stop_heard(fake))
        fake.hands_free = loop
        out = io.StringIO()
        began = time.monotonic()
        with mock.patch.object(actor, "accept", accept), mock.patch.object(panel, "speak", spoken._play), \
                mock.patch("gi.repository.GLib.idle_add", side_effect=lambda call, *args: call(*args)), \
                redirect_stdout(out):
            self.assertEqual(loop.once(), "acted")
        self.assertLess(time.monotonic() - began, 3)
        self.assertEqual(accepted, ["run the tests"])
        self.assertEqual(fake.stops, 1)
        self.assertNotIn("open firefox", out.getvalue())
        self.assertNotIn("approve", out.getvalue())

    def test_nothing_is_heard_while_layla_speaks(self):
        self.stop_words = ["stop", "stop", "stop"]
        self.speaks_while_running = True  # she speaks the whole time the command runs
        speaking_ends = threading.Timer(0.4, lambda: setattr(self.window, "speaking", False))
        timer = threading.Timer(0.3, self.recorded_while_running.set)  # the command ends after 0.3 s, while she speaks
        timer.start()
        speaking_ends.start()
        self.addCleanup(timer.cancel)
        self.addCleanup(speaking_ends.cancel)
        self.assertEqual(self.loop.once(), "acted")
        self.assertEqual(self.outcome, ["run the tests: finished"])
        self.assertEqual(self.during.count(True), 0, "the microphone recorded while she spoke")
        self.assertEqual(self.window.stops, 0)
        # The echo guard after she spoke counts as speaking.
        self.window.speaking = False
        self.window._quiet_until = time.monotonic() + 60
        self.window._worker_alive = True
        self.assertFalse(panel.Panel._stop_ready(self.window))

    def test_push_to_talk_does_not_record_while_a_command_runs(self):
        self.window.hands_free_on = False
        self.window._worker_alive = True  # a command from the held button runs
        self.assertFalse(panel.Panel._stop_ready(self.window))
        self.assertFalse(panel.Panel._hands_free_ready(self.window))
        self.assertEqual(self.loop.once(), "waiting")
        self.assertEqual(self.recorded, 0)
        # Space held in hands-free mode: the recording is the hold's, not the stop listener's.
        self.window.hands_free_on, self.window.holding = True, True
        self.assertFalse(panel.Panel._stop_ready(self.window))

    def test_the_lamp_and_the_orb_say_the_microphone_is_on_meanwhile(self):
        from voice_os.orb import OrbModel

        self.loop.acting = True
        line = panel.working_line(self.loop, "Heard: run the tests")
        self.assertTrue(line.startswith("Heard: run the tests"))
        self.assertTrue(line.endswith("The microphone is on."), line)
        model = OrbModel()
        model.show("Working", line)
        self.assertTrue(model.view().microphone)
        # Not listening (no loop command, or a lost microphone): the line says nothing it cannot keep.
        self.loop.missed = 1
        self.assertEqual(panel.working_line(self.loop, "Heard: run the tests"), "Heard: run the tests")
        self.loop.missed, self.loop.acting = 0, False
        self.assertEqual(panel.working_line(self.loop, "Step 2 of 5"), "Step 2 of 5")
        self.assertEqual(panel.working_line(None, "Step 2 of 5"), "Step 2 of 5")
        built = inspect.getsource(panel.Panel._hands_free_act) + inspect.getsource(panel.Panel._idle_plan)
        self.assertEqual(built.count("working_line(self.hands_free, "), 2)
        # The stop words are decoded in _hear_stop since barge-in (2026-12-19), which _start_hands_free hands the loop.
        built = inspect.getsource(panel.Panel._start_hands_free)
        self.assertIn("Panel._hear_stop(self, transcriber, audio)", built)
        self.assertIn('decode_hold(transcriber, audio, "stops")', inspect.getsource(panel.Panel._hear_stop))

    def test_every_stop_word_is_heard_while_a_command_runs(self):
        """C2 of review r1: every stop word the gate takes without her name (handsfree._STOP), alone or after her name,
        is heard by the decoding _start_hands_free gives the loop for a command's duration; anything else said then is
        nothing. The recognizer is a fake that hears a phrase only when it is in the grammar it is given, as Vosk does."""
        import json

        from voice_os.handsfree import _STOP

        class Grammar:
            def __init__(self, words: str) -> None:
                self.words = words

            def transcribe(self, _audio, grammar=None):
                return self.words if grammar is not None and self.words in json.loads(grammar) else ""

        said = sorted(_STOP) + [f"layla {word}" for word in sorted(_STOP) if "layla" not in word]
        missed = [word for word in said if panel.decode_hold(Grammar(word), SPEECH, "stops") != word]
        self.assertEqual(missed, [], "stop words not heard while a command runs")
        for other in ("open firefox", "approve", "reject", "layla resume", "delete my files"):
            with self.subTest(other=other):
                self.assertEqual(panel.decode_hold(Grammar(other), SPEECH, "stops"), "")



class LostMicrophoneLampTests(unittest.TestCase):
    """F4 of the review of mic-lost (W5-B, review r1): Stop and Pause, pressed while hands-free runs but the microphone
    delivers no sound, put the lamp back to a line that said "The microphone is on." The window's own stop_now,
    toggle_pause and _resting run on a stand-in; the loop is the real HandsFree, told of one recording with no sound."""

    def _lost(self, delivering: bool = False) -> SimpleNamespace:
        from voice_os.handsfree import HandsFree

        actor = _actor(Desk())
        window = _window(actor)
        window.memory_note = ""
        window._resting = lambda: panel.Panel._resting(window)
        window.hands_free = HandsFree(record=lambda _keep: None, decode=lambda _audio: "", act=lambda _text: None,
                                      ignored=lambda _words: None, ready=lambda: True, actor=actor)
        window.hands_free.missed = 0 if delivering else 1
        return window

    def test_stop_with_a_lost_microphone_does_not_say_it_is_on(self):
        window = self._lost()
        panel.Panel.stop_now(window)
        state, line = window.shown[-1]
        self.assertEqual(state, "Idle")
        self.assertTrue(line.startswith("Stopped."), line)
        self.assertIn(panel.MIC_LOST_LINE, line)
        self.assertTrue(line.endswith("The microphone is off."), line)
        # With the microphone delivering, the line is as before.
        window = self._lost(delivering=True)
        panel.Panel.stop_now(window)
        self.assertEqual(window.shown[-1], ("Hands-free", "Stopped. Still listening. The microphone is on."))

    def test_pause_with_a_lost_microphone_does_not_say_it_is_on(self):
        window = self._lost()
        panel.Panel.toggle_pause(window)
        self.assertTrue(window.actor.paused)
        state, line = window.shown[-1]
        self.assertNotIn("The microphone is on.", line)
        self.assertEqual((state, line), panel.Panel._resting(window))
        self.assertIn(panel.MIC_LOST_LINE, line)
        # With the microphone delivering, the paused line is as before.
        window = self._lost(delivering=True)
        panel.Panel.toggle_pause(window)
        self.assertEqual(window.shown[-1], ("Paused", panel.PAUSED_LINE))


STOPPED_A_COMMAND = r"^stopped: a command, \d+\.\d s after the stop request$"


class OwnerStopCaseTests(unittest.TestCase):
    """The owner's eight Stop cases (DIRECTIVE_11_FINAL_EXECUTION.md section 5; W2-D, 2026-11-28; C1 of review r1),
    each through Panel.stop_now, the one method behind the Stop button, Escape, the orb's Stop box, a spoken stop and
    `voice-os stop` (Panel._follow), on the window stand-in with the real Actor.halt. In every case a program the
    person started (a sleeper this test starts and Voice OS never tracks) runs on afterwards, and the start log
    (Panel's _life lines) tells "stop requested" (what was running, by kind) apart from "stopped" (what ended), and a
    command still ending is followed by the 0.7 s timer until it ends."""

    def setUp(self) -> None:
        self.processes = Processes(self)
        self.yours = self.processes.start()
        patcher = mock.patch.object(panel, "STOP_REQUEST", Path(tempfile.mkdtemp()) / "stop.request")
        patcher.start()
        self.addCleanup(patcher.stop)

    def tearDown(self) -> None:
        self.assertTrue(running(self.yours), "Stop signalled a program Voice OS never started")

    def _window(self, actor=None) -> SimpleNamespace:
        actor = actor if actor is not None else _actor(Desk())
        token = CancelToken()
        actor.use_cancel(token)
        window = _window(actor)
        window.cancel = token
        return window

    @staticmethod
    def _logged(call) -> list[str]:
        """The start-log lines ``call`` writes (Panel's _life: "<time> Voice OS <event>"), events only."""
        err = io.StringIO()
        with redirect_stderr(err):
            call()
        return [line.split(" Voice OS ", 1)[1] for line in err.getvalue().splitlines() if " Voice OS " in line]

    def _follow(self, window) -> list[str]:
        return self._logged(lambda: panel.Panel._follow(window))

    def _command(self, window, each=None, failing: bool = False) -> SimpleNamespace:
        """The window's worker running one step that works until Stop reaches its token, as every step checks it, with
        a helper process the step started (tracked by the token). Once cancelled it is still "alive" until
        ``release`` is set, as the window's worker is while it says "Stopped.". ``failing``: the step's tool fails on
        every try and is tried again."""
        token = window.cancel
        helper = self.processes.start()
        token.track(helper)
        step = SimpleNamespace(helper=helper, seen=threading.Event(), release=threading.Event(), failures=[])
        window._worker_alive = True

        def work() -> None:
            try:
                while True:
                    token.check()
                    if each is not None:
                        each()
                    if failing:
                        try:
                            raise OSError(5, "Input/output error")
                        except OSError as exc:
                            step.failures.append(exc)
                    time.sleep(0.01)
            except Cancelled:
                step.seen.set()
                step.release.wait(5)
            finally:
                window._worker_alive = False

        step.thread = threading.Thread(target=work, daemon=True)
        step.thread.start()
        return step

    def _saved(self):
        """An actor with a save waiting for "approve" (the runtime's question), and the hands-free turns to answer."""
        from tests.test_approvals import Clock, Spoken
        from tests.test_controls import _actor as controls_actor
        from tests.test_m1 import Desk as PlainDesk

        home = Path(tempfile.mkdtemp())
        (home / "Documents").mkdir()
        actor = controls_actor(PlainDesk())
        actor.runtime.home = home
        clock = Clock()
        actor.runtime.clock = clock
        actor.runtime.notes["reports"] = [("Page one", "First finding.", "https://example.org/one")]
        spoken = Spoken(actor, clock)
        self.assertIn("Say approve", spoken.hands_free("save the summary to a text file called robotics findings"))
        return actor, spoken, home / "Documents" / "robotics-findings.txt"

    def test_stop_while_idle_is_a_safe_no_op(self):
        window = self._window()
        audit = list(window.actor.runtime.audit.records)
        self.assertEqual(self._logged(window.stop_now), ["stop requested; nothing was running"])
        self.assertEqual(window.shown[-1], ("Idle", "Stopped. The microphone is off."))
        self.assertEqual(window.actor.runtime.audit.records, audit)
        self.assertIsNone(window.actor.approvals.waiting())
        self.assertEqual(self._follow(window), [])

    def test_stop_while_a_step_runs_cancels_it_ends_its_helper_and_says_when_it_ended(self):
        window = self._window()
        step = self._command(window)
        self.assertEqual(self._logged(window.stop_now), ["stop requested; running: a command",
                                                          "not stopped yet: a command"])
        self.assertTrue(step.seen.wait(3), "the running step went on after Stop")
        self.assertTrue(ended(step.helper), "the step's helper outlived Stop")
        self.assertEqual(self._follow(window), [])  # still saying "Stopped."
        with mock.patch.object(panel, "STOP_LATE_SECONDS", 0.0):
            self.assertEqual(self._follow(window), ["not stopped 0 s after the stop request: a command"])
            self.assertEqual(self._follow(window), [])  # said once
        step.release.set()
        step.thread.join(5)
        lines = self._follow(window)
        self.assertEqual(len(lines), 1, lines)
        self.assertRegex(lines[0], STOPPED_A_COMMAND)
        self.assertEqual(self._follow(window), [])

    def test_stop_during_a_browser_operation_ends_only_voice_os_s_own_action(self):
        from tests.test_dictation import _firefox

        desk, firefox_window, _panel_window, page = _firefox()
        firefox = self.processes.start()  # the person's Firefox, which the step types into: never Voice OS's
        window = self._window(_actor(desk))
        typed: list[str] = []
        step = self._command(window, each=lambda: typed.append("x"))
        deadline = time.monotonic() + 3
        while not typed and time.monotonic() < deadline:
            time.sleep(0.01)
        self.assertEqual(self._logged(window.stop_now)[0], "stop requested; running: a command")
        self.assertTrue(step.seen.wait(3))
        count = len(typed)
        time.sleep(0.1)
        self.assertEqual(len(typed), count, "the browser operation went on typing after Stop")
        self.assertTrue(ended(step.helper), "the operation's own helper outlived Stop")
        self.assertTrue(running(firefox), "Stop ended the person's browser")
        self.assertIn(firefox_window, desk.windows, "Stop closed the browser window")
        self.assertEqual(page.text, "")
        step.release.set()
        step.thread.join(5)
        self.assertRegex(self._follow(window)[0], STOPPED_A_COMMAND)

    def test_stop_during_dictation_ends_it(self):
        from tests.test_reliability import _form

        desk, name, _comment, actor = _form()
        actor.accept("start dictation")
        self.assertTrue(actor.field.drafting)
        pastes = len(desk.pastes)
        window = self._window(actor)
        self.assertEqual(self._logged(window.stop_now), ["stop requested; running: dictation", "stopped: dictation"])
        self.assertFalse(actor.field.drafting)
        self.assertEqual(len(desk.pastes), pastes)
        self.assertEqual(name.text, "")

    def test_stop_while_a_question_waits_cancels_it_and_a_later_approve_runs_nothing(self):
        actor, spoken, made = self._saved()
        self.assertIsNotNone(actor.approvals.waiting())
        window = self._window(actor)
        self.assertEqual(self._logged(window.stop_now), ["stop requested; running: a waiting question",
                                                          "stopped: a waiting question"])
        self.assertIsNone(actor.approvals.waiting())
        self.assertIsNone(actor.runtime.pending)
        spoken.hands_free("approve")
        self.assertFalse(made.exists(), "an approve after Stop ran the question Stop cancelled")

    def test_stop_after_completion_changes_nothing(self):
        actor, spoken, made = self._saved()
        spoken.clock.now += 1.0
        spoken.hands_free("approve")
        self.assertTrue(made.is_file())
        content = made.read_bytes()
        audit = list(actor.runtime.audit.records)
        window = self._window(actor)
        self.assertEqual(self._logged(window.stop_now), ["stop requested; nothing was running"])
        self.assertEqual(made.read_bytes(), content)
        self.assertEqual(actor.runtime.audit.records, audit)
        self.assertEqual(window.shown[-1], ("Idle", "Stopped. The microphone is off."))

    def test_stop_twice_gives_the_same_result(self):
        window = self._window()
        step = self._command(window)
        first = self._logged(window.stop_now)
        shown = window.shown[-1]
        self.assertTrue(step.seen.wait(3))
        second = self._logged(window.stop_now)  # pressed again while the command still says "Stopped."
        self.assertEqual(first, ["stop requested; running: a command", "not stopped yet: a command"])
        self.assertEqual(second, first)
        self.assertEqual(window.shown[-1], shown)
        self.assertTrue(ended(step.helper))
        step.release.set()
        step.thread.join(5)
        lines = self._follow(window)
        self.assertEqual(len(lines), 1, lines)  # one command, one end
        self.assertRegex(lines[0], STOPPED_A_COMMAND)
        self.assertEqual(self._logged(window.stop_now), ["stop requested; nothing was running"])  # and once more
        self.assertEqual(window.shown[-1], shown)

    def test_stop_while_a_step_is_failing_leaves_a_clean_state(self):
        from tests.test_reliability import _form

        _desk, _name, _comment, actor = _form()
        window = self._window(actor)
        step = self._command(window, failing=True)
        deadline = time.monotonic() + 3
        while not step.failures and time.monotonic() < deadline:
            time.sleep(0.01)
        self.assertTrue(step.failures)
        self.assertEqual(self._logged(window.stop_now)[0], "stop requested; running: a command")
        self.assertTrue(step.seen.wait(3))
        self.assertTrue(ended(step.helper))
        step.release.set()
        step.thread.join(5)
        self.assertRegex(self._follow(window)[0], STOPPED_A_COMMAND)
        # A clean state: nothing runs or waits, nothing is paused or dictated, and the next command works.
        self.assertFalse(window._worker_alive)
        self.assertIsNone(actor.approvals.waiting())
        self.assertIsNone(actor.runtime.pending)
        self.assertEqual((actor.phase, actor.paused, actor.field.drafting), ("idle", False, False))
        actor.use_cancel(CancelToken())  # the window gives every turn a fresh token
        actor.accept("start dictation")
        self.assertTrue(actor.field.drafting)


class _Started(Exception):
    """Raised by the first call after the effect guard's lines in Panel.__init__: the test needs no more of a start."""


class EffectGuardStartLineTests(unittest.TestCase):
    """SEC-3 remainder (handed over by W2-0a, 2026-11-26): the start log says the effect guard's mode, in the words
    `voice-os check` prints. Panel.__init__ runs up to the line after the guard's; GTK is a stand-in, so no window,
    display connection or desktop program is touched."""

    def _start(self, mode: str) -> str:
        import gi
        import sys

        from voice_os import authgate, installcap
        from voice_os import report

        fakes = {f"gi.repository.{name}": SimpleNamespace() for name in ("Gdk", "GdkX11", "Gtk")}
        err = io.StringIO()
        with mock.patch.dict(sys.modules, fakes), mock.patch.object(gi, "require_version"), \
                mock.patch.object(report, "guard_setting", return_value=mode), \
                mock.patch.object(authgate, "LIMIT", authgate.LIMIT), \
                mock.patch.object(installcap, "browser_planner", side_effect=_Started), redirect_stderr(err), \
                self.assertRaises(_Started):
            panel.Panel()
        return err.getvalue()

    def test_a_panel_started_with_each_mode_logs_it_once(self):
        from voice_os import __main__ as main_module

        for mode in ("off", "observe", "enforce"):
            with self.subTest(mode=mode):
                lines = [line for line in self._start(mode).splitlines() if "Effect guard" in line]
                self.assertEqual(len(lines), 1, lines)
                self.assertTrue(lines[0].endswith(f"Voice OS Effect guard (config/agent.txt): {mode}"), lines[0])
        # The same words as `voice-os check` (voice_os.__main__).
        self.assertIn('"Effect guard (config/agent.txt): ', inspect.getsource(main_module))


@contextlib.contextmanager
def _full_stderr():
    """stderr on a full disk: /dev/full, whose every write fails with ENOSPC, as the start log (state/logs/panel.log in
    a menu start) does once the state folder's disk is full."""
    full = open("/dev/full", "w", buffering=1)
    try:
        with redirect_stderr(full):
            yield
    finally:
        with contextlib.suppress(OSError):
            full.close()


class FullDiskStopTests(unittest.TestCase):
    """R1 of review r2 and the coordinator's answer 2: Stop first, records last, and no record can stop a Stop. With
    the start log on a full disk every Stop path still cancels the step and ends its helper, and the window's timer
    goes on taking stop requests. The step, the helper and the person's own program are sleepers this test starts."""

    def setUp(self) -> None:
        self.state = Path(tempfile.mkdtemp())
        self.request = self.state / "stop.request"
        patcher = mock.patch.object(panel, "STOP_REQUEST", self.request)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_stop_with_its_log_on_a_full_disk_still_cancels_the_step_and_ends_its_helper(self):
        """The reviewer's probe FullDiskStopNowProbe (review r2 R1), with dictation on as well."""
        from tests.test_reliability import _form

        processes = Processes(self)
        _desk, _name, _comment, actor = _form()
        token = CancelToken()
        actor.use_cancel(token)
        window = _window(actor)
        window.cancel = token
        actor.accept("start dictation")
        self.assertTrue(actor.field.drafting)
        helper, yours = processes.start(), processes.start()
        token.track(helper)
        stopped = threading.Event()

        def step() -> None:
            try:
                while True:
                    token.check()
                    time.sleep(0.01)
            except Cancelled:
                stopped.set()

        threading.Thread(target=step, daemon=True).start()
        raised = None
        with _full_stderr():
            try:
                panel.Panel.stop_now(window)
            except Exception as exc:  # noqa: BLE001 - what escaped is the finding
                raised = exc
        self.assertIsNone(raised, "a log line that could not be written raised out of Stop")
        self.assertTrue(stopped.wait(2), "Stop on a full disk did not cancel the running step")
        self.assertTrue(ended(helper), "the step's helper outlived Stop on a full disk")
        self.assertTrue(running(yours), "Stop signalled a program Voice OS never started")
        self.assertFalse(actor.field.drafting, "Stop on a full disk left dictation on")
        self.assertEqual(window.shown[-1], ("Idle", "Stopped. The microphone is off."))

    def test_voice_os_stop_on_a_full_disk_is_taken_and_the_timer_goes_on(self):
        """`voice-os stop` (Panel._follow) with the start log on a full disk, and a Stop whose own part fails: the
        token is cancelled first, the failure is answered to the command, the tick does not raise (GLib would drop the
        timer for good), and a later request is still taken."""
        actor = _actor(Desk())
        token = CancelToken()
        actor.use_cancel(token)
        window = _window(actor)
        window.cancel = token
        actor.halt = mock.Mock(side_effect=OSError(28, "No space left on device"))
        self.request.write_text("feedc0de\n", encoding="utf-8")
        with _full_stderr():
            try:
                kept = panel.Panel._follow(window)
            except Exception as exc:  # noqa: BLE001 - what escaped is the finding
                self.fail(f"the timer tick raised {exc!r}: GLib drops a timer whose callback raises")
        self.assertTrue(kept)
        self.assertTrue(token.cancelled, "the step's token was not cancelled before Stop's records")
        self.assertEqual(window.stops, 1)
        self.assertEqual(panel.stop_answer("feedc0de", wait=0), "failed OSError: [Errno 28] No space left on device")
        self.assertFalse(self.request.exists())
        actor.halt = mock.Mock()
        self.request.write_text("c0ffee00\n", encoding="utf-8")
        with _full_stderr():
            self.assertTrue(panel.Panel._follow(window))
        self.assertEqual(window.stops, 2, "a later stop request was not taken")
        self.assertEqual(panel.stop_answer("c0ffee00", wait=0), "stopped")


class StopAnswerTests(unittest.TestCase):
    """R4 of review r2: two `voice-os stop` commands that wait at once each read the window's answer to their own
    request; one answer never takes the other's place."""

    def setUp(self) -> None:
        self.state = Path(tempfile.mkdtemp())
        patcher = mock.patch.object(panel, "STOP_REQUEST", self.state / "stop.request")
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_two_waiting_stop_commands_each_read_their_own_answer(self):
        window = _window(_actor(Desk()))
        window._stop_asked, window._stop_left = ["aaaa1111", "bbbb2222"], []
        panel.Panel._watch_stop(window)
        modes = {path.name: stat.S_IMODE(path.stat().st_mode) for path in self.state.iterdir()}
        self.assertEqual(len(modes), 2, modes)
        self.assertEqual(set(modes.values()), {0o600})
        self.assertEqual(panel.stop_answer("aaaa1111", wait=0), "stopped")
        self.assertEqual(panel.stop_answer("bbbb2222", wait=0), "stopped")
        panel.answer_stop("cccc3333", "not-stopped a command")
        panel.answer_stop("dddd4444", "failed OSError: disk")
        self.assertEqual(panel.stop_answer("dddd4444", wait=0), "failed OSError: disk")
        self.assertEqual(panel.stop_answer("cccc3333", wait=0), "not-stopped a command")
        self.assertEqual(list(self.state.iterdir()), [], "an answer was left once read")


CHUNK = "the robot arm moved slowly"


class StopWritingWhileDictatingTests(unittest.TestCase):
    """R3 of review r2 and the coordinator's answer 2: while dictation is on, "stop writing" and "stop dictation" keep
    their documented meaning also while a dictated chunk is being typed in hands-free mode: that chunk is cancelled and
    the dictation ends ("Dictation stopped."), and nothing else (coding-agent jobs, the autopilot's plan, a waiting
    question). The plain stop words still run the full Stop. The loop is the real HandsFree, wired as
    Panel._start_hands_free wires it, with the window's real _hands_free_act, _hands_free_ready, _stop_ready,
    _stop_heard and stop_now on a stand-in, and the real Actor in field dictation; the coding agents' stop is a mock,
    so nothing real is signalled."""

    def _say_during_a_chunk(self, words: str) -> SimpleNamespace:
        from tests.test_approvals import Clock, Spoken
        from tests.test_reliability import _form
        from voice_os.handsfree import Gate, HandsFree

        _desk, _name, _comment, actor = _form()
        actor.use_cancel(CancelToken())
        actor.accept("start dictation")
        self.assertTrue(actor.field.drafting)
        spoken = Spoken(actor, Clock())
        fake = spoken._window()
        fake.holding, fake._space_down = False, False
        fake.hands_free_on, fake.collect_draft = True, False
        fake.cancel = actor.cancel
        fake.pause = SimpleNamespace(set_label=lambda _text: None)
        fake._show = lambda _lamp, _line: None
        fake._apply_board = lambda: None
        fake._stop_watch, fake._stop_asked = None, []
        fake.stops = 0

        def stop_now() -> None:
            fake.stops += 1
            panel.Panel.stop_now(fake)

        fake.stop_now = stop_now
        chunks: list[str] = []
        real_accept = actor.accept

        def accept(text):
            if text != CHUNK:
                return real_accept(text)
            token = fake.cancel  # the chunk's own token (Panel._hands_free_act gives every turn a fresh one)
            end = time.monotonic() + 5
            while time.monotonic() < end:  # a chunk being typed that outlasts the words said meanwhile
                if token.cancelled:
                    chunks.append("cancelled")
                    return "Stopped."
                time.sleep(0.01)
            chunks.append("typed in full")
            return real_accept(text)

        heard = iter([words])
        loop = HandsFree(
            record=lambda keep: (time.sleep(0.05), SPEECH)[1] if keep() else b"",
            decode=lambda _a: CHUNK, act=lambda text: panel.Panel._hands_free_act(fake, text),
            ignored=lambda _h: None, ready=lambda: panel.Panel._hands_free_ready(fake), actor=actor, gate=Gate(),
            sleep=lambda _s: None, stop_ready=lambda: panel.Panel._stop_ready(fake),
            hear_stop=lambda _a: next(heard, ""), on_stop=lambda: panel.Panel._stop_heard(fake))
        fake.hands_free = loop
        began = time.monotonic()
        with mock.patch.object(actor, "accept", accept), mock.patch.object(panel, "speak", spoken._play), \
                mock.patch("voice_os.agentpipes.stop_all", return_value=0) as agents, \
                mock.patch.object(actor.autopilot, "drop", wraps=actor.autopilot.drop) as plan_dropped, \
                mock.patch("gi.repository.GLib.idle_add", side_effect=lambda call, *args: call(*args)), \
                redirect_stdout(io.StringIO()):
            self.assertEqual(loop.once(), "acted")
        self.assertLess(time.monotonic() - began, 3, "the chunk was not cancelled")
        return SimpleNamespace(actor=actor, window=fake, chunks=chunks, said=spoken.said, agents=agents.call_count,
                               plan_dropped=plan_dropped.call_count)

    def test_stop_writing_said_while_a_chunk_is_typed_ends_only_the_dictation(self):
        for words in ("stop writing", "stop dictation", "layla stop writing", "layla stop dictation"):
            with self.subTest(words=words):
                run = self._say_during_a_chunk(words)
                self.assertEqual(run.window.stops, 0, f"{words!r} while dictating ran the full Stop")
                self.assertEqual(run.agents, 0, f"{words!r} while dictating stopped the coding agents")
                self.assertEqual(run.plan_dropped, 0, f"{words!r} while dictating dropped the autopilot's plan")
                self.assertEqual(run.chunks, ["cancelled"])
                self.assertFalse(run.actor.field.drafting, "the dictation did not end")
                self.assertEqual(run.said[-1:], ["Dictation stopped."])

    def test_a_plain_stop_said_while_a_chunk_is_typed_still_runs_the_full_stop(self):
        for words in ("stop", "cancel", "layla stop", "stop listening"):
            with self.subTest(words=words):
                run = self._say_during_a_chunk(words)
                self.assertEqual(run.chunks, ["cancelled"])
                self.assertEqual(run.window.stops, 1)
                self.assertEqual(run.agents, 1, "the full Stop did not reach the coding agents")
                self.assertFalse(run.actor.field.drafting)


if __name__ == "__main__":
    unittest.main()
