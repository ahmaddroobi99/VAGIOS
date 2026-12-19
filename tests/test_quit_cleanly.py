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
from pathlib import Path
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
    def test_stop_kills_a_stubborn_child_when_its_obedient_leader_ends_first(self):
        """Stop uses the same process-group kill path as Quit."""
        child_code = (
            "import signal,time;"
            "signal.signal(signal.SIGTERM,signal.SIG_IGN);"
            "print('ready',flush=True);"
            "time.sleep(60)"
        )
        leader_code = (
            "import subprocess,sys,time;"
            f"child=subprocess.Popen([sys.executable,'-c',{child_code!r}]);"
            "print(child.pid,flush=True);"
            "time.sleep(60)"
        )
        leader = subprocess.Popen(
            [sys.executable, "-c", leader_code],
            stdout=subprocess.PIPE,
            start_new_session=True,
        )
        assert leader.stdout is not None
        lines = [leader.stdout.readline().strip(), leader.stdout.readline().strip()]
        child_pid = int(next(line for line in lines if line != b"ready"))
        try:
            token = CancelToken()
            token.track(leader)
            token.cancel()

            deadline = time.monotonic() + 2
            while time.monotonic() < deadline:
                leader.poll()
                try:
                    os.killpg(leader.pid, 0)
                except OSError:
                    break
                time.sleep(0.05)
            else:
                self.fail("Stop left the stubborn child in the leader's process group")
        finally:
            try:
                os.killpg(leader.pid, signal.SIGKILL)
            except OSError:
                pass
            try:
                os.kill(child_pid, signal.SIGKILL)
            except OSError:
                pass
            try:
                leader.wait(timeout=5)
            except subprocess.TimeoutExpired:
                pass
            leader.stdout.close()

    def test_a_stubborn_child_survives_when_its_obedient_leader_ends_first(self):
        """N-run-17: Quit and Stop must kill every member of a tracked process group."""
        from voice_os import panel

        child_code = (
            "import signal,time;"
            "signal.signal(signal.SIGTERM,signal.SIG_IGN);"
            "print('ready',flush=True);"
            "time.sleep(60)"
        )
        leader_code = (
            "import subprocess,sys,time;"
            f"child=subprocess.Popen([sys.executable,'-c',{child_code!r}]);"
            "print(child.pid,flush=True);"
            "time.sleep(60)"
        )
        leader = subprocess.Popen(
            [sys.executable, "-c", leader_code],
            stdout=subprocess.PIPE,
            start_new_session=True,
        )
        assert leader.stdout is not None
        lines = [leader.stdout.readline().strip(), leader.stdout.readline().strip()]
        ready = [line for line in lines if line == b"ready"]
        assert ready
        child_pid = int(next(line for line in lines if line != b"ready"))
        try:
            token = CancelToken()
            token.track(leader)
            panel.Panel._on_destroy(_window(token))

            deadline = time.monotonic() + 2
            while time.monotonic() < deadline:
                try:
                    os.killpg(leader.pid, 0)
                except OSError:
                    break
                time.sleep(0.05)
            else:
                self.fail("the stubborn child is still in the leader's process group")
        finally:
            try:
                os.killpg(leader.pid, signal.SIGKILL)
            except OSError:
                pass
            try:
                os.kill(child_pid, signal.SIGKILL)
            except OSError:
                pass
            try:
                leader.wait(timeout=5)
            except subprocess.TimeoutExpired:
                pass
            leader.stdout.close()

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


class RecognizerTests(unittest.TestCase):
    """D2 rest: when vosk cannot be imported the window names the recognizer, not the model (handed over by W5-A)."""

    SHOWN = "The speech recognizer (vosk) is not installed. Run ./voice-os check."
    # "vosk" and "./voice-os" are not words of the small speech model: the spoken form leaves them out.
    SPOKEN = "The speech recognizer is not installed. Run voice OS check."

    def _load(self, error: BaseException) -> tuple[SimpleNamespace, list[tuple[str, str]]]:
        import tempfile
        from pathlib import Path
        from unittest import mock

        from voice_os import panel, stt

        shown: list[tuple[str, str]] = []
        window = SimpleNamespace(model_error="", transcriber=None, _idle_show=lambda *line: shown.append(line))
        with tempfile.TemporaryDirectory() as folder:
            (Path(folder) / "conf").mkdir()

            def refuse(*_args: object, **_kwargs: object) -> None:
                raise error

            with mock.patch.object(panel, "COMMAND_MODEL", Path(folder)), mock.patch.object(stt, "Transcriber", refuse):
                panel.Panel._load_model(window)
        return window, shown

    def test_a_missing_recognizer_is_named_and_points_to_the_check(self):
        window, shown = self._load(ModuleNotFoundError("No module named 'vosk'", name="vosk"))
        self.assertEqual(shown, [("Idle", f"{self.SHOWN} The microphone is off.")])
        # What push-to-talk says and shows from then on.
        self.assertEqual(window.model_error, self.SPOKEN)
        self.assertIsNone(window.transcriber)

    def test_any_other_failure_still_says_the_model_did_not_load(self):
        for error in (RuntimeError("Not enough available memory"), ModuleNotFoundError("No module named 'numpy'", name="numpy")):
            with self.subTest(error=error):
                window, shown = self._load(error)
                self.assertEqual(window.model_error, "The speech model did not load.")
                self.assertEqual(shown, [("Idle", "The speech model did not load. The microphone is off.")])

    def test_the_runbook_index_lists_the_windows_sentence(self):
        from pathlib import Path

        index = (Path(__file__).resolve().parents[1] / "docs" / "runbooks" / "README.md").read_text(encoding="utf-8")
        row = next((line for line in index.splitlines() if self.SHOWN in line), "")
        self.assertIn("speech-recognizer-missing.md", row)

    def test_every_spoken_word_is_in_the_small_speech_model(self):
        try:
            import vosk
        except ImportError:
            self.skipTest("vosk is not installed")
        from voice_os.paths import COMMAND_MODEL

        if not (COMMAND_MODEL / "conf").is_dir():
            self.skipTest("the small command model is not present")
        vosk.SetLogLevel(-1)
        model = vosk.Model(str(COMMAND_MODEL))
        words = "".join(ch if ch.isalpha() or ch == " " else " " for ch in self.SPOKEN.lower()).split()
        self.assertEqual([word for word in words if model.vosk_model_find_word(word) < 0], [])


class FirstRunEntryTests(unittest.TestCase):
    """D1 rest: the window's first-run question (and its start-at-login switch) writes no entry that cannot start,
    with the same check and the same sentence as ./voice-os install (__main__._lifecycle)."""

    def _window(self, root: Path, shown: list[tuple[str, str]]) -> SimpleNamespace:
        from voice_os import panel

        return SimpleNamespace(settings_path=root / "settings.json", ask_box=SimpleNamespace(hide=lambda: None),
                               launcher=root / "voice-os", _syncing=False, _sync_login_toggle=lambda: None,
                               _show=lambda *line: shown.append(line), _cannot_start=panel.Panel._cannot_start)

    def _run(self, venv: bool, act: str) -> tuple[list[tuple[str, str]], list[str], list[str]]:
        """Shown lines, entries written, and what ./voice-os install prints for the same tree."""
        import argparse
        import contextlib
        import io
        import tempfile
        from unittest import mock

        from voice_os import __main__ as cli, panel, paths

        written: list[str] = []
        shown: list[tuple[str, str]] = []
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            if venv:
                python = root / ".venv" / "bin" / "python"
                python.parent.mkdir(parents=True)
                python.write_text("#!/bin/sh\n")
                python.chmod(0o755)
            window = self._window(root, shown)
            with mock.patch.object(panel, "ROOT", root), mock.patch.object(paths, "ROOT", root), \
                    mock.patch.object(panel, "set_autostart", lambda on, _c: written.append(f"autostart {on}") or "A."), \
                    mock.patch.object(panel, "set_launcher", lambda on, _c: written.append(f"launcher {on}") or "L."), \
                    mock.patch("voice_os.lifecycle.set_launcher", lambda *_a, **_k: "L."):
                if act == "answer":
                    panel.Panel._answer_autostart(window, True)
                else:
                    panel.Panel._toggle_autostart(window, SimpleNamespace(get_active=lambda: True))
                printed = io.StringIO()
                with contextlib.redirect_stdout(printed):
                    cli._lifecycle("install", argparse.Namespace(autostart=False))
        return shown, written, printed.getvalue().splitlines()

    def test_no_entry_is_written_when_the_tree_has_no_venv(self):
        for act in ("answer", "toggle"):
            with self.subTest(act=act):
                shown, written, install = self._run(venv=False, act=act)
                self.assertEqual(written, [])
                self.assertEqual(len(install), 2)  # install refused with its two lines
                self.assertEqual(shown, [("Idle", " ".join(install))])

    def test_both_entries_are_written_when_the_tree_can_start(self):
        shown, written, _ = self._run(venv=True, act="answer")
        self.assertEqual(written, ["autostart True", "launcher True"])
        self.assertEqual(shown, [("Idle", "A. L.")])
        shown, written, _ = self._run(venv=True, act="toggle")
        self.assertEqual(written, ["autostart True"])


class RefusalTests(unittest.TestCase):
    """FC-1: run_panel's three refusals to start reach state/logs/panel.log as a dated start/stop line (the form of
    panel._life) as well as the terminal, so a start from the menu or at login that is refused is seen somewhere."""

    LINE = r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d Voice OS did not start: "

    def _start(self, case: str, tty: bool = False) -> tuple[int, str, str, list[str]]:
        """run_panel's exit code, its stderr, panel.log and the calls of quiet_output, for one way of starting."""
        import contextlib
        import io
        import tempfile
        from unittest import mock

        from voice_os import panel

        gi = SimpleNamespace(require_version=lambda *_a: None)
        if case == "no gtk":
            def refuse(*_a: object) -> None:
                raise ValueError("Namespace Gtk not available")

            gi = SimpleNamespace(require_version=refuse)
        repository = SimpleNamespace(Gtk=object())
        lock = SimpleNamespace(acquire=lambda: case != "running", release=lambda: None)
        quiet: list[str] = []
        stdout = SimpleNamespace(isatty=lambda: tty, write=lambda _s: 0, flush=lambda: None)
        errors = io.StringIO()
        environ = {} if case == "no display" else {"DISPLAY": ":0"}
        with tempfile.TemporaryDirectory() as folder:
            state = Path(folder) / "state"
            fake_window = SimpleNamespace(run=lambda: None, exit_reason="")
            with mock.patch.dict(os.environ, environ, clear=True), \
                    mock.patch.dict(sys.modules, {"gi": gi, "gi.repository": repository}), \
                    mock.patch.object(panel, "STATE", state), \
                    mock.patch.object(panel, "SingleInstance", lambda _path: lock), \
                    mock.patch.object(panel, "ask_running_window", lambda _path: False), \
                    mock.patch.object(panel, "raise_window", lambda: False), \
                    mock.patch.object(panel, "quiet_output", lambda log: quiet.append(str(log))), \
                    mock.patch.object(panel, "Panel", lambda read_only=False: fake_window), \
                    mock.patch("voice_os.report.settings_problem", lambda: ""), \
                    mock.patch.object(sys, "stdout", stdout), contextlib.redirect_stderr(errors):
                code = panel.run_panel()
            log = state / "logs" / "panel.log"
            text = log.read_text(encoding="utf-8") if log.exists() else ""
            if log.exists():
                self.assertEqual(log.stat().st_mode & 0o777, 0o600)
        return code, errors.getvalue(), text, quiet

    def test_a_refused_start_is_written_where_a_person_finds_it(self):
        import re

        for case, code, sentence in (
            ("no display", 1, "The status window needs a graphical session."),
            ("no gtk", 1, "The status window needs GTK 3, which did not load: Namespace Gtk not available"),
            ("running", 0, "Voice OS is already running."),
        ):
            with self.subTest(case):
                got, stderr, log, quiet = self._start(case)
                self.assertEqual(got, code)
                self.assertIn(sentence, stderr)  # the terminal, as before
                self.assertRegex(log, self.LINE + re.escape(sentence) + r"\n\Z")
                self.assertEqual(quiet, [])  # a refused start does not take over (or rotate) the running one's log

    def test_from_a_terminal_a_refusal_stays_on_the_terminal(self):
        got, stderr, log, _ = self._start("no display", tty=True)
        self.assertEqual((got, log), (1, ""))
        self.assertIn("The status window needs a graphical session.", stderr)

    def test_a_normal_start_is_unchanged(self):
        got, stderr, log, quiet = self._start("start")
        self.assertEqual(got, 0)
        self.assertEqual(len(quiet), 1)
        self.assertTrue(quiet[0].endswith("logs/panel.log"))
        self.assertNotIn("did not start", stderr + log)
        self.assertIn("Voice OS started, pid", stderr)


class ListenTests(unittest.TestCase):
    """C5: ./voice-os listen takes the window's single-instance lock (state/panel.lock), so the two never run at
    once: two recorders on one microphone, two actors on one desktop. Real flock locks in a temporary folder; the
    model, the engine and the recorder are stand-ins that record whether listening started."""

    SENTENCE = "Voice OS is already running. Quit it first, then run ./voice-os listen again."

    def _listen(self, state: Path, during: object = None) -> tuple[int, str, list[str]]:
        """_listen's exit code, its stderr and what it started; ``during`` runs while it listens."""
        import contextlib
        import io
        from unittest import mock

        from voice_os import __main__ as cli, paths

        started: list[str] = []

        def run_voice(*_a: object, **_k: object) -> None:
            started.append("listening")
            if callable(during):
                during()

        errors = io.StringIO()
        with mock.patch.object(paths, "STATE", state), \
                mock.patch.object(cli, "ensure_model", lambda: started.append("model")), \
                mock.patch.object(cli, "Engine", lambda *_a, **_k: object()), \
                mock.patch.object(cli, "Transcriber", lambda: object()), \
                mock.patch.object(cli, "run_voice", run_voice), \
                mock.patch("voice_os.authgate.EffectLog", lambda *_a, **_k: object()), \
                contextlib.redirect_stderr(errors):
            code = cli._listen(profile=None)
        return code, errors.getvalue(), started

    def test_listen_refuses_while_the_window_runs(self):
        import tempfile

        from voice_os.lifecycle import SingleInstance

        with tempfile.TemporaryDirectory() as folder:
            state = Path(folder) / "state"
            window = SingleInstance(state / "panel.lock")  # the running window's lock, as run_panel takes it
            self.assertTrue(window.acquire())
            try:
                code, stderr, started = self._listen(state)
            finally:
                window.release()
        self.assertEqual(code, 1)
        self.assertEqual(stderr.strip(), self.SENTENCE)
        self.assertEqual(started, [])  # no model loaded, no recorder, no actor

    def test_the_window_refuses_while_listen_runs(self):
        import contextlib
        import io
        import tempfile
        from unittest import mock

        from voice_os import panel

        seen: list[tuple[int, str]] = []
        windows: list[str] = []

        def start_the_window() -> None:
            errors = io.StringIO()
            gi = SimpleNamespace(require_version=lambda *_a: None)
            with mock.patch.dict(os.environ, {"DISPLAY": ":0"}), \
                    mock.patch.dict(sys.modules, {"gi": gi, "gi.repository": SimpleNamespace(Gtk=object())}), \
                    mock.patch.object(panel, "STATE", state), \
                    mock.patch.object(panel, "ask_running_window", lambda _path: False), \
                    mock.patch.object(panel, "raise_window", lambda: False), \
                    mock.patch.object(panel, "quiet_output", lambda _log: windows.append("quiet")), \
                    mock.patch.object(panel, "Panel", lambda read_only=False: windows.append("window")), \
                    contextlib.redirect_stderr(errors):
                seen.append((panel.run_panel(), errors.getvalue()))

        with tempfile.TemporaryDirectory() as folder:
            state = Path(folder) / "state"
            code, stderr, started = self._listen(state, during=start_the_window)
        self.assertEqual((code, stderr), (0, ""))
        self.assertEqual(started, ["model", "listening"])
        self.assertEqual(len(seen), 1)
        self.assertEqual(seen[0][0], 0)
        self.assertIn("Voice OS is already running.", seen[0][1])
        self.assertEqual(windows, [])  # no window was built and no log taken over

    def test_listen_frees_the_lock_when_it_ends(self):
        import tempfile

        from voice_os.lifecycle import SingleInstance

        with tempfile.TemporaryDirectory() as folder:
            state = Path(folder) / "state"
            code, _, started = self._listen(state)
            after = SingleInstance(state / "panel.lock")
            try:
                self.assertTrue(after.acquire())  # the window can start once listening ended
            finally:
                after.release()
        self.assertEqual((code, started), (0, ["model", "listening"]))


if __name__ == "__main__":
    unittest.main()
