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

from tests.test_app_start import _actor
from tests.test_m1 import Desk
from voice_os import handsfree, listen, panel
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


class _QuietRoom(_Sound):
    """A working microphone in a quiet room: nobody speaks (review r2 R1)."""

    def arecord(self, device: str, **_kwargs: Any) -> _Recorder:
        self.started.append(device)
        return _Recorder(QUIET * 200 if device in self.alive else b"")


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
    fake._say_failure = lambda token: panel.Panel._say_failure(fake, token)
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

    def test_a_recorder_that_gives_a_few_bytes_then_ends_is_not_silence(self) -> None:
        """Review r1 F3: a running arecord never ends by itself, so one that ends before a second of sound is gone."""
        for sound in (b"\x01\x00" * 50, QUIET * 5):  # 100 bytes; half a second of a quiet room
            with self.subTest(len(sound)), mock.patch.object(listen, "_arecord", lambda *_a, s=sound, **_k: _Recorder(s)):
                self.assertIs(listen.record_utterance("plughw:1,0", 450.0), listen.NO_SOUND)
        # Speech that was delivered before the recorder ended, even under a second, is still the speech.
        with mock.patch.object(listen, "_arecord", lambda *_a, **_k: _Recorder(QUIET * 2 + LOUD * 5)):
            self.assertTrue(listen.record_utterance("plughw:1,0", 450.0))


class HandsFreeTests(unittest.TestCase):
    def test_a_lost_microphone_is_retried_with_a_pause_and_never_in_a_tight_loop(self) -> None:
        sound = _Sound(WEBCAM, alive=set())
        clock = _Clock()
        fake = _window()
        loop, acted = _hands_free(fake, clock)
        stack = sound.patched()
        try:
            while loop.running and clock.now < 120.0:
                loop.once()
        finally:
            stack.stop()
        first, ceiling = handsfree.LOST_FIRST_PAUSE, handsfree.LOST_MAX_PAUSE
        # A pause before every next try, from a second, doubling to the ceiling, never shorter.
        self.assertEqual(first, 1.0)
        self.assertEqual(clock.sleeps[:4], [first, 2 * first, 4 * first, min(8 * first, ceiling)])
        self.assertEqual(max(clock.sleeps), ceiling)
        self.assertTrue(all(pause >= first for pause in clock.sleeps), clock.sleeps)
        # The recorder starts, pinned: one recording on the first try; on each later one the device is chosen again
        # (one probe of the webcam, one of the default device) and, while none delivers, nothing is recorded.
        tries = len(clock.sleeps)
        self.assertLessEqual(tries, 4 + 120 / ceiling)
        self.assertEqual(len(sound.started), 1 + 2 * (tries - 1))
        self.assertEqual(sound.started[:4], ["plughw:1,0", "plughw:1,0", "default", "plughw:1,0"])
        self.assertEqual(acted, [])

    def test_the_lamp_does_not_say_the_microphone_is_on_while_it_is_lost(self) -> None:
        sound = _Sound(WEBCAM, alive=set())
        clock = _Clock()
        fake = _window()
        loop, _acted = _hands_free(fake, clock)
        stack = sound.patched()
        try:
            for _ in range(handsfree.LOST_SAY_AFTER + 3):
                loop.once()
                self.assertNotIn("The microphone is on", panel.Panel._resting(fake)[1])
        finally:
            stack.stop()
        self.assertTrue(fake.shown)
        for state, detail in fake.shown:
            self.assertNotIn("microphone is on", detail)
            self.assertNotIn(state, {"Hands-free", "Listening"})
        self.assertIn(panel.MIC_LOST_LINE, fake.shown[-1][1])
        # Said once, after a few in a row; not on every try.
        self.assertEqual(fake.spoken, [panel.MIC_LOST_SAID])
        # No device delivered: the window forgets the webcam, so its hint names none.
        self.assertIsNone(fake.device)

    def test_sound_coming_back_resumes_listening(self) -> None:
        sound = _Sound(WEBCAM, alive=set())
        clock = _Clock()
        fake = _window()
        loop, acted = _hands_free(fake, clock)
        stack = sound.patched()
        try:
            for _ in range(handsfree.LOST_SAY_AFTER + 1):
                self.assertEqual(loop.once(), "lost")
            # Plugged in again: the USB card comes back under another number.
            sound.listing = REPLUGGED
            sound.alive = {"plughw:2,0"}
            self.assertEqual(loop.once(), "acted")
        finally:
            stack.stop()
        self.assertEqual(acted, ["what time is it"])
        self.assertEqual(fake.device, ("plughw:2,0", "HD Pro Webcam C920 USB Audio"))
        self.assertEqual(loop.missed, 0)
        # The lamp says so, and listening goes on with the microphone on.
        state, detail = fake.shown[-1]
        self.assertEqual(state, "Hands-free")
        self.assertIn(panel.MIC_BACK_LINE, detail)
        self.assertTrue(detail.endswith("The microphone is on."), detail)
        self.assertTrue(panel.Panel._resting(fake)[1].endswith("The microphone is on."))
        self.assertEqual(fake.spoken, [panel.MIC_LOST_SAID])
        # The next loss is counted from one again.
        sound.alive = set()
        stack = sound.patched()
        try:
            clock.sleeps.clear()
            self.assertEqual(loop.once(), "lost")
        finally:
            stack.stop()
        self.assertEqual(clock.sleeps, [handsfree.LOST_FIRST_PAUSE])
        # And the next loss is said too, once it has lasted as long (review r2 R2).
        stack = sound.patched()
        try:
            for _ in range(handsfree.LOST_SAY_AFTER - 1):
                self.assertEqual(loop.once(), "lost")
        finally:
            stack.stop()
        self.assertEqual(fake.spoken, [panel.MIC_LOST_SAID, panel.MIC_LOST_SAID])

    def test_the_lamp_says_the_microphone_is_on_before_a_device_found_again_is_recorded(self) -> None:
        """Review r1 F1: the first recording after the microphone came back, which is acted on, is made with the lamp
        on, from the measuring of the room (calibrate) on; "works again" is said once sound was delivered."""
        sound = _Sound(WEBCAM, alive=set())
        clock = _Clock()
        fake = _window()
        loop, acted = _hands_free(fake, clock)
        seen: list[tuple[str, str]] = []

        def watch(real: Any) -> Any:
            def spy(*args: Any, **kwargs: Any) -> Any:
                seen.append(fake.shown[-1])  # what the window shows while the microphone records
                return real(*args, **kwargs)
            return spy

        stack = sound.patched()
        try:
            for _ in range(handsfree.LOST_SAY_AFTER + 1):
                loop.once()
            sound.listing = REPLUGGED
            sound.alive = {"plughw:2,0"}
            with mock.patch.object(panel, "calibrate", watch(panel.calibrate)), \
                    mock.patch.object(panel, "record_utterance", watch(panel.record_utterance)):
                self.assertEqual(loop.once(), "acted")
        finally:
            stack.stop()
        self.assertEqual(acted, ["what time is it"])
        self.assertEqual(len(seen), 2, seen)  # the room measured, then the speech recorded
        for state, detail in seen:
            self.assertEqual(state, "Hands-free")
            self.assertTrue(detail.endswith("The microphone is on."), detail)
            self.assertNotIn(panel.MIC_LOST_LINE, detail)
        self.assertIn(panel.MIC_BACK_LINE, fake.shown[-1][1])

    def test_a_recorder_that_gives_a_few_bytes_then_ends_is_retried_with_a_pause(self) -> None:
        """Review r1 F3: every device opens, gives under a tenth of a second and ends. Before, 200 turns started 200
        recorders with no pause, and after a loss the lamp said the microphone works again."""
        started: list[str] = []

        def arecord(device: str, **_kwargs: Any) -> _Recorder:
            started.append(device)
            return _Recorder(b"\x01\x00" * 50)

        sound = _Sound(WEBCAM, alive=set())
        clock = _Clock()
        fake = _window()
        loop, acted = _hands_free(fake, clock, most_turns=10_000)
        stack = sound.patched()
        try:
            with mock.patch.object(listen, "_arecord", side_effect=arecord):
                while loop.running and clock.now < 60.0:
                    self.assertEqual(loop.once(), "lost")
        finally:
            stack.stop()
        ceiling = handsfree.LOST_MAX_PAUSE
        self.assertEqual(clock.sleeps[:4], [1.0, 2.0, 4.0, ceiling])
        self.assertTrue(all(pause >= handsfree.LOST_FIRST_PAUSE for pause in clock.sleeps), clock.sleeps)
        # One recording on the first try; then on each try one probe of the webcam and one recording.
        tries = len(clock.sleeps)
        self.assertLessEqual(tries, 4 + 60 / ceiling)
        self.assertEqual(len(started), 1 + 2 * (tries - 1))
        self.assertEqual(acted, [])
        self.assertFalse([detail for _state, detail in fake.shown if panel.MIC_BACK_LINE in detail], fake.shown)
        self.assertIn(panel.MIC_LOST_LINE, fake.shown[-1][1])
        self.assertEqual(fake.spoken, [panel.MIC_LOST_SAID])

    def test_hands_free_turned_on_with_no_device_known_starts_and_finds_it(self) -> None:
        """Review r1 F2: a hold forgot the gone device; it is plugged in again and hands-free is turned on (the switch
        or "Layla, hands free on"). Before, no loop started and nothing was shown or said."""
        actor = _actor(Desk(), lambda _argv: None)
        fake = _window(actor)
        sound = _Sound(WEBCAM, alive=set())
        stack = sound.patched()
        try:
            self.assertEqual(panel.Panel._listen_and_act(fake, CancelToken()), "No microphone is available.")
        finally:
            stack.stop()
        self.assertIsNone(fake.device)
        acted: list[str] = []
        fake.hands_free_on = True
        fake._hands_free_record = lambda keep_going: panel.Panel._hands_free_record(fake, keep_going)
        fake._hands_free_lost = lambda count: panel.Panel._hands_free_lost(fake, count)
        fake._hands_free_back = lambda: panel.Panel._hands_free_back(fake)
        fake._hands_free_act, fake._hands_free_ready, fake._hands_free_hint = acted.append, lambda: True, lambda _l: None
        threads: list[Any] = []
        # Turned on while the webcam is still away: the loop starts, and its lamp says the microphone is off.
        stack = sound.patched()
        try:
            with mock.patch.object(panel.threading, "Thread", lambda target, daemon: mock.Mock(
                    start=lambda: threads.append(target))):
                panel.Panel._start_hands_free(fake)
        finally:
            stack.stop()
        loop = fake.hands_free
        self.assertIsNotNone(loop)
        self.assertEqual(threads, [loop.run])
        self.assertFalse(loop.delivering())
        self.assertEqual(fake.shown[-1], ("Idle", panel.MIC_LOST_LINE + " The microphone is off."))
        # Plugged in again: the first turn chooses it, and what is said is heard.
        clock = _Clock()
        loop.sleep, loop.decode = clock.sleep, lambda _audio: "hey layla what time is it"
        sound.alive = {"plughw:1,0"}
        stack = sound.patched()
        try:
            self.assertEqual(loop.once(), "acted")
        finally:
            stack.stop()
        self.assertEqual(acted, ["what time is it"])
        self.assertEqual(fake.device, ("plughw:1,0", "HD Pro Webcam C920 USB Audio"))
        self.assertTrue(fake.shown[-1][1].endswith("The microphone is on."), fake.shown[-1])

    def _measured(self, fake: types.SimpleNamespace, loop: HandsFree, sound: _Sound,
                  turns: int) -> tuple[list[str], list[float], list[int]]:
        """``turns`` hands-free turns in a quiet room: the devices the room was measured on, the threshold each
        recording was made with, and the length of each stretch sent to the speech model."""
        calibrated: list[str] = []
        thresholds: list[float] = []
        decoded: list[int] = []
        real_record, real_calibrate = panel.record_utterance, panel.calibrate

        def record(device: str, threshold: float, *args: Any, **kwargs: Any) -> Any:
            thresholds.append(threshold)
            return real_record(device, threshold, *args, **kwargs)

        def measure(device: str) -> float:
            calibrated.append(device)
            return real_calibrate(device)

        loop.decode = lambda audio: (decoded.append(len(audio)), "")[1]
        stack = sound.patched()
        try:
            with mock.patch.object(panel, "record_utterance", record), mock.patch.object(panel, "calibrate", measure):
                for _ in range(turns):
                    loop.once()
        finally:
            stack.stop()
        return calibrated, thresholds, decoded

    def _hold_chooses(self, fake: types.SimpleNamespace, sound: _Sound) -> None:
        """One press of the button that chooses the device; let go before anything is recorded."""
        real_pick = panel.pick_device

        def pick() -> Any:
            chosen = real_pick()
            fake.holding = False
            return chosen

        fake.holding = True
        stack = sound.patched()
        try:
            with mock.patch.object(panel, "pick_device", pick):
                self.assertEqual(panel.Panel._listen_and_act(fake, CancelToken()), "")
        finally:
            stack.stop()

    def test_hands_free_started_with_no_device_measures_the_room_once_a_hold_chose_it(self) -> None:
        """Review r2 R1: hands-free started with no device known measures nothing at start, and the window's threshold
        is 0.0 (Panel.__init__). A hold then chose the device without measuring, and the loop found the same one, so
        before, every turn recorded 12 s of a quiet room at threshold 0.0 and sent it to the speech model."""
        actor = _actor(Desk(), lambda _argv: None)
        fake = _window(actor, device=None)
        fake._threshold = 0.0  # as Panel.__init__
        fake.hands_free_on = True
        fake._hands_free_record = lambda keep_going: panel.Panel._hands_free_record(fake, keep_going)
        fake._hands_free_lost = lambda count: panel.Panel._hands_free_lost(fake, count)
        fake._hands_free_back = lambda: panel.Panel._hands_free_back(fake)
        fake._hands_free_act, fake._hands_free_ready, fake._hands_free_hint = (lambda _t: None), (lambda: True), (
            lambda _l: None)
        sound = _QuietRoom(WEBCAM, alive=set())
        stack = sound.patched()
        try:
            with mock.patch.object(panel.threading, "Thread", lambda target, daemon: mock.Mock(start=lambda: None)):
                panel.Panel._start_hands_free(fake)
        finally:
            stack.stop()
        loop = fake.hands_free
        self.assertIsNotNone(loop)
        loop.sleep = _Clock().sleep
        sound.alive = {"plughw:1,0"}  # plugged in again
        self._hold_chooses(fake, sound)
        self.assertEqual(fake.device, ("plughw:1,0", "HD Pro Webcam C920 USB Audio"))
        calibrated, thresholds, decoded = self._measured(fake, loop, sound, turns=3)
        self.assertEqual(calibrated, ["plughw:1,0"])
        self.assertEqual(len(thresholds), 3)
        self.assertTrue(all(threshold >= 450.0 for threshold in thresholds), thresholds)
        self.assertEqual(decoded, [])  # a quiet room is not sent to the speech model

    def test_a_device_a_hold_chose_after_a_loss_is_measured_before_hands_free_records_from_it(self) -> None:
        """Review r2 R1, the same path after a room was measured: the loss forgot the webcam, it came back under
        another number and a hold chose it; before, hands-free recorded from it with the old device's threshold."""
        actor = _actor(Desk(), lambda _argv: None)
        fake = _window(actor)
        fake._threshold = 2000.0  # measured on plughw:1,0
        sound = _QuietRoom(WEBCAM, alive=set())
        clock = _Clock()
        loop, _acted = _hands_free(fake, clock)
        stack = sound.patched()
        try:
            for _ in range(handsfree.LOST_SAY_AFTER + 1):
                self.assertEqual(loop.once(), "lost")
        finally:
            stack.stop()
        self.assertIsNone(fake.device)
        sound.listing = REPLUGGED
        sound.alive = {"plughw:2,0"}
        self._hold_chooses(fake, sound)
        self.assertEqual(fake.device, ("plughw:2,0", "HD Pro Webcam C920 USB Audio"))
        calibrated, thresholds, decoded = self._measured(fake, loop, sound, turns=2)
        self.assertEqual(calibrated, ["plughw:2,0"])
        self.assertEqual(thresholds, [450.0, 450.0])  # the quiet room, measured on the device recorded from
        self.assertEqual(decoded, [])

    def test_the_lost_sentence_is_said_once_even_after_a_stop_or_a_busy_moment(self) -> None:
        """Review r1 F5: the sentence used the window's token, which stays cancelled after Stop, and was said only at
        exactly the third miss, so a command running then meant it was never said."""
        for case in ("stopped", "busy"):
            with self.subTest(case):
                sound = _Sound(WEBCAM, alive=set())
                clock = _Clock()
                fake = _window()
                said: list[tuple[str, CancelToken]] = []
                # As Panel._speak: a cancelled token says nothing.
                fake._speak = lambda text, token, said=said: None if token.cancelled else said.append((text, token))
                loop, _acted = _hands_free(fake, clock)
                if case == "stopped":
                    fake.cancel.cancel()  # Stop was pressed before the microphone went away
                stack = sound.patched()
                try:
                    for turn in range(1, handsfree.LOST_SAY_AFTER + 4):
                        fake._worker_alive = case == "busy" and turn == handsfree.LOST_SAY_AFTER
                        loop.once()
                finally:
                    stack.stop()
                self.assertEqual([text for text, _token in said], [panel.MIC_LOST_SAID])
                # Stop reaches it: the token it is said with is the window's.
                self.assertIs(said[0][1], fake.cancel)


class PushToTalkTests(unittest.TestCase):
    def test_a_hold_with_a_lost_microphone_says_so_and_chooses_again(self) -> None:
        actor = _actor(Desk(), lambda _argv: None)
        fake = _window(actor)
        sound = _Sound(WEBCAM, alive=set())
        stack = sound.patched()
        try:
            said = panel.Panel._listen_and_act(fake, CancelToken())
        finally:
            stack.stop()
        # Today's words for no device, not "I did not catch that."
        self.assertEqual(said, "No microphone is available.")
        self.assertEqual(sound.started, ["plughw:1,0"])
        # The device is forgotten: the hint stops naming the webcam, and the next hold chooses again.
        self.assertIsNone(fake.device)
        hint = panel.Panel._hint(fake)
        self.assertTrue(hint.startswith("No microphone is available."), hint)
        self.assertNotIn("C920", hint)
        chosen: list[int] = []

        def pick() -> tuple[str, str]:
            chosen.append(1)
            fake.holding = False  # let go: nothing is recorded
            return ("plughw:2,0", "HD Pro Webcam C920 USB Audio")

        with mock.patch.object(panel, "pick_device", pick):
            self.assertEqual(panel.Panel._listen_and_act(fake, CancelToken()), "")
        self.assertEqual((chosen, fake.device), ([1], ("plughw:2,0", "HD Pro Webcam C920 USB Audio")))


class ErrorTests(unittest.TestCase):
    def test_an_error_in_a_hands_free_turn_is_said_and_shown(self) -> None:
        audit = types.SimpleNamespace(mark=lambda: 0, since=lambda _mark: [])

        def boom(_text: str) -> str:
            raise RuntimeError("planner crashed")

        actor = types.SimpleNamespace(paused=False, use_cancel=lambda _token: None, accept=boom,
                                      runtime=types.SimpleNamespace(audit=audit))
        fake = _window(actor)
        fake._resting = lambda: ("Hands-free", "Listening. The microphone is on.")
        with mock.patch.object(panel.threading, "Timer"):
            panel.Panel._hands_free_act(fake, "open firefox")
        self.assertEqual(fake.spoken, ["That did not finish."])
        self.assertEqual(fake.shown[-1], ("Failed", "That did not finish. Listening. The microphone is on."))
        # The held button's path says it too, not only shows it.
        fake = _window(actor)
        fake._resting = lambda: ("Idle", "")

        def fails(_token: CancelToken) -> str:
            raise RuntimeError("planner crashed")

        fake._listen_and_act = fails
        with mock.patch("gi.repository.GLib.idle_add", return_value=1):
            panel.Panel._worker(fake, CancelToken())
        self.assertEqual(fake.spoken, ["That did not finish."])
        self.assertEqual(fake.shown[-1], ("Idle", "That did not finish. The microphone is off."))


class RunbookTests(unittest.TestCase):
    def test_the_runbook_says_what_is_seen_and_that_plugging_in_again_is_enough(self) -> None:
        from pathlib import Path

        page = (Path(__file__).resolve().parents[1] / "docs" / "runbooks" / "no-microphone.md").read_text()
        words = " ".join(page.split())
        # What the person sees and hears, in the code's own words (pinned above by HandsFreeTests and PushToTalkTests).
        for said in (panel.MIC_LOST_LINE, panel.MIC_LOST_SAID, panel.MIC_BACK_LINE, "No microphone is available."):
            with self.subTest(said):
                self.assertIn(said, words)
        # Plugging it in again is enough: no restart (test_sound_coming_back_resumes_listening pins that).
        self.assertIn("no restart is needed", words)
        self.assertIn(f"every {handsfree.LOST_MAX_PAUSE:g} s", words)


if __name__ == "__main__":
    unittest.main()
