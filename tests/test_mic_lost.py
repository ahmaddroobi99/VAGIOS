"""A microphone that stops delivering sound while Voice OS runs (panel findings C1 of lens C, A1 and A6 of lens A).

Nothing here opens a microphone, a window or a process: ``arecord`` and its listing are fakes, as in
tests/test_app_start.py; the window is a stand-in with no GTK, as in tests/test_approvals.py; the loop sleeps on a
fake clock.
"""

from __future__ import annotations

import io
import struct
import subprocess
import threading
import types
import unittest
from typing import Any
from unittest import mock

from voice_os import listen, panel
from voice_os.cancel import CancelToken
from voice_os.handsfree import HandsFree

CHUNK = 3200  # 0.1 s at 16 kHz, 16-bit, mono
QUIET = struct.pack("<1600h", *([10, -10] * 800))
LOUD = struct.pack("<1600h", *([5000, -5000] * 800))
# What a working microphone gives: a quiet room (long enough to calibrate on), one stretch of speech, quiet again.
ROOM_THEN_SPEECH = QUIET * 6 + LOUD * 10 + QUIET * 12
WEBCAM = "card 1: C920 [HD Pro Webcam C920], device 0: USB Audio [USB Audio]\n"
REPLUGGED = "card 2: C920 [HD Pro Webcam C920], device 0: USB Audio [USB Audio]\n"


class _Recorder:
    """A fake ``arecord``: what Popen gives. A device that is gone or busy gives a process that already ended with
    nothing on stdout (arecord prints "audio open error" to stderr and exits 1)."""

    def __init__(self, sound: bytes) -> None:
        self.stdout = io.BytesIO(sound)
        self.pid = 999999
        self.ended = not sound

    def poll(self) -> int | None:
        return 1 if self.ended else None

    def wait(self, timeout: float | None = None) -> int:
        return 1 if self.ended else 0

    def terminate(self) -> None:
        self.ended = True

    def kill(self) -> None:
        self.ended = True


class _Sound:
    """The machine's sound devices, changeable during a test: the listing ``arecord -l`` prints, the devices that
    deliver sound, and every recorder started (its ``-D`` device)."""

    def __init__(self, listing: str, alive: set[str]) -> None:
        self.listing = listing
        self.alive = alive
        self.started: list[str] = []

    def run(self, argv: list[str], **_kwargs: Any) -> subprocess.CompletedProcess[str]:
        return subprocess.CompletedProcess(argv, 0, stdout=self.listing, stderr="")

    def arecord(self, device: str, **_kwargs: Any) -> _Recorder:
        self.started.append(device)
        return _Recorder(ROOM_THEN_SPEECH if device in self.alive else b"")

    def patched(self) -> Any:
        """Started; ``.stop()`` ends it. The listing through subprocess.run, every recorder through listen._arecord."""
        stack = mock.patch.multiple(listen, _arecord=mock.DEFAULT)
        mocks = stack.start()
        mocks["_arecord"].side_effect = self.arecord
        run = mock.patch.object(listen.subprocess, "run", side_effect=self.run)
        run.start()
        return types.SimpleNamespace(stop=lambda: (run.stop(), stack.stop()))


class _Clock:
    def __init__(self) -> None:
        self.now = 0.0
        self.sleeps: list[float] = []

    def sleep(self, seconds: float) -> None:
        self.sleeps.append(seconds)
        self.now += seconds


def _resting_actor() -> types.SimpleNamespace:
    """What the window's resting line reads of the actor when nothing waits."""
    return types.SimpleNamespace(paused=False, runtime=types.SimpleNamespace(pending=None, read_only=False),
                                 forms=types.SimpleNamespace(pending=None), resume_hint=lambda: "")


def _window(actor: Any = None, device: tuple[str, str] | None = ("plughw:1,0", "HD Pro Webcam C920 USB Audio"),
            ) -> types.SimpleNamespace:
    """The window's state the microphone paths read, with no GTK; what it shows and says is kept."""
    shown: list[tuple[str, str]] = []
    spoken: list[str] = []
    fake = types.SimpleNamespace(
        actor=actor or _resting_actor(), device=device, _threshold=450.0, hands_free=None,
        memory_note="", shown=shown, spoken=spoken, _closed=False, _worker_alive=False,
        _worker_lock=threading.Lock(), holding=True, model_error="", transcriber=object(), collect_draft=False,
        cancel=CancelToken(), speaking=False,
        _set_heard=lambda _text: None, _idle_board=lambda: None, _confirm=spoken.append,
        _idle_show=lambda state, detail: shown.append((state, detail)),
        _speak=lambda text, _token: spoken.append(text), _back_to_rest=lambda: None,
        _finish_worker=lambda: False, _orb_reply=lambda _text: False,
    )
    fake._resting = lambda: panel.Panel._resting(fake)
    fake._hint = lambda: panel.Panel._hint(fake)
    return fake


def _hands_free(fake: types.SimpleNamespace, clock: _Clock, heard: str = "hey layla what time is it",
                most_turns: int = 400) -> tuple[HandsFree, list[str]]:
    """The window's hands-free loop, as panel._start_hands_free builds it, with the real recorder path."""
    acted: list[str] = []
    turns: list[int] = []

    def record(keep_going: Any) -> bytes | None:
        turns.append(1)
        if len(turns) >= most_turns:  # a loop that never pauses ends here instead of hanging the test
            loop.stop()
        return panel.Panel._hands_free_record(fake, keep_going)

    loop = HandsFree(record=record, decode=lambda _audio: heard, act=acted.append, ignored=lambda _words: None,
                     ready=lambda: True, actor=fake.actor, sleep=clock.sleep,
                     lost=lambda count: panel.Panel._hands_free_lost(fake, count),
                     back=lambda: panel.Panel._hands_free_back(fake))
    fake.hands_free = loop
    return loop, acted


class RecorderTests(unittest.TestCase):
    def test_a_recorder_that_ends_at_once_is_not_silence(self) -> None:
        sound = _Sound(WEBCAM, alive=set())
        stack = sound.patched()
        try:
            # The device is gone or busy: arecord started and ended before its first tenth of a second.
            lost = listen.record_utterance("plughw:1,0", 450.0)
            held = listen.record_held("plughw:1,0", lambda: True, CancelToken())
            self.assertIs(lost, listen.NO_SOUND)
            self.assertIs(held, listen.NO_SOUND)
            # Every other caller reads it as before: no audio at all.
            self.assertEqual((lost, len(lost)), (b"", 0))
            # Silence from a working device, and a hold let go before it began, are plain empty recordings.
            sound.alive.add("plughw:1,0")
            with mock.patch.object(listen, "_arecord", lambda *_a, **_k: _Recorder(QUIET * 30)):
                silent = listen.record_utterance("plughw:1,0", 450.0, max_seconds=1)
            self.assertEqual(silent, b"")
            self.assertIsNot(silent, listen.NO_SOUND)
            released = listen.record_held("plughw:1,0", lambda: False, CancelToken())
            self.assertEqual(released, b"")
            self.assertIsNot(released, listen.NO_SOUND)
            # A working one gives its speech.
            self.assertTrue(listen.record_utterance("plughw:1,0", 450.0))
        finally:
            stack.stop()
        # The recorder could not start at all (no arecord): None, in both.
        with mock.patch.object(listen.subprocess, "Popen", side_effect=FileNotFoundError(2, "No such file")):
            self.assertIsNone(listen.record_utterance("plughw:1,0", 450.0))
            self.assertIsNone(listen.record_held("plughw:1,0", lambda: True, CancelToken()))


if __name__ == "__main__":
    unittest.main()
