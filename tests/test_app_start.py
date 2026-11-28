"""A program that cannot start, and a microphone that is not there, are said plainly (spec-milestones T14.5, T14.1).

Driven through the actor, as tests/test_m1.py does, with its fake desk and a fake spawn; the microphone listing and
the recorder are fakes too. No program is started, no device opened.
"""

from __future__ import annotations

import contextlib
import dataclasses
import io
import subprocess
import tempfile
import unittest
from pathlib import Path
from typing import Any
from unittest import mock

from tests.gateways import memory_log
from tests.test_m1 import Desk
from voice_os import __main__ as cli
from voice_os import apps, listen
from voice_os.cancel import CancelToken
from voice_os.ptt import Actor

# Plenty of memory, so the start is not refused for room (voice_os.memwatch.launch_headroom reads this, not /proc).
MEMINFO = "MemTotal: 16000000 kB\nMemAvailable: 12000000 kB\nSwapTotal: 4000000 kB\nSwapFree: 4000000 kB\n"


def _actor(desk: Desk, spawn: Any) -> Actor:
    actor = Actor(desk, CancelToken(), spawn=spawn, effects=memory_log())
    proc = Path(tempfile.mkdtemp())
    (proc / "meminfo").write_text(MEMINFO, encoding="ascii")
    actor.runtime.proc = proc
    return actor


class SpawnTests(unittest.TestCase):
    def test_a_missing_firefox_binary_is_said_and_raises_nothing_else(self) -> None:
        desk = Desk()
        tried: list[tuple[str, ...]] = []

        def spawn(argv: tuple[str, ...]) -> None:
            tried.append(tuple(argv))
            raise FileNotFoundError(2, "No such file or directory", argv[0])

        actor = _actor(desk, spawn)
        self.assertEqual(actor.accept("open firefox"), "Firefox could not be started.")
        self.assertEqual(tried, [("firefox",)])
        self.assertEqual(desk.activated, [])
        # A program that is there but may not be run is the same to the person.
        def denied(argv: tuple[str, ...]) -> None:
            raise PermissionError(13, "Permission denied", argv[0])

        self.assertEqual(_actor(Desk(), denied).accept("open mousepad"), "Mousepad could not be started.")
        # Directly, for the other callers of focus_or_launch (restart, agents): the same sentence, no exception.
        said = apps.focus_or_launch(apps.APPS["firefox"], Desk(), CancelToken(), spawn=spawn)
        self.assertEqual(said, "Firefox could not be started.")

    def test_a_firefox_that_starts_but_shows_no_window_did_not_open(self) -> None:
        desk = Desk()
        started: list[tuple[str, ...]] = []
        quick = dataclasses.replace(apps.APPS["firefox"], start_seconds=0.3)
        with mock.patch.dict(apps.APPS, {"firefox": quick}):
            actor = _actor(desk, lambda argv: started.append(tuple(argv)))
            said = actor.accept("open firefox")
        self.assertEqual(said, "Firefox did not open.")
        # "did not open" is a passing failure, tried once more (voice_os.autopilot._PASSING; C2-3): at most two starts.
        self.assertIn(len(started), (1, 2))
        self.assertEqual(set(started), {("firefox",)})
        self.assertEqual(desk.activated, [])

    def test_no_microphone_is_said_and_nothing_starts(self) -> None:
        """An empty `arecord -l` and a default device that gives nothing: no microphone, and nothing starts."""
        listed: list[list[str]] = []
        recorders: list[list[str]] = []

        def run(argv: list[str], **_kwargs: Any) -> subprocess.CompletedProcess[str]:
            listed.append(list(argv))
            return subprocess.CompletedProcess(argv, 1, stdout="", stderr="arecord: device_list:279: no soundcards found...\n")

        class Silent:
            def __init__(self, argv: list[str], **_kwargs: Any) -> None:
                recorders.append(list(argv))
                self.stdout = io.BytesIO(b"")

            def poll(self) -> int:
                return 1

            def wait(self, timeout: float | None = None) -> int:
                return 1

        with mock.patch.object(listen.subprocess, "run", side_effect=run), \
                mock.patch.object(listen.subprocess, "Popen", side_effect=Silent):
            # The window's path (panel._listen_and_act): pick the device, and with none, the actor says so.
            device = listen.pick_device()
            self.assertIsNone(device)
            desk = Desk()
            spawned: list[Any] = []
            actor = _actor(desk, lambda argv: spawned.append(argv))
            self.assertEqual(actor.accept("", microphone_open=False), "No microphone is available.")
            self.assertEqual((spawned, desk.activated), ([], []))
            # `./voice-os hear`: says so, loads no speech model and waits for no key.
            out = io.StringIO()
            with mock.patch("voice_os.stt.Transcriber", side_effect=AssertionError("no model is loaded")), \
                    mock.patch("builtins.input", side_effect=AssertionError("nothing is asked")), \
                    contextlib.redirect_stdout(out):
                self.assertEqual(cli._hear(), 1)
            self.assertEqual(out.getvalue(), "No microphone opened. Check that a capture device is connected.\n")
            # Listen mode: stops before it speaks or transcribes anything.
            speaker = mock.Mock()
            transcriber = mock.Mock()
            with self.assertRaises(RuntimeError) as raised:
                listen.run_voice(mock.Mock(), transcriber, speaker)
            self.assertIn("No microphone opened", str(raised.exception))
            speaker.assert_not_called()
            transcriber.transcribe.assert_not_called()
        # Only listings and the default device's probe ran; each probe gave no sound and was ended.
        self.assertTrue(listed)
        self.assertTrue(all(argv == ["arecord", "-l"] for argv in listed), listed)
        self.assertTrue(all(argv[:3] == ["arecord", "-D", "default"] for argv in recorders), recorders)


if __name__ == "__main__":
    unittest.main()
