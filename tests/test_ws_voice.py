"""WS03 voice, the part that runs without a microphone (the Master Engineering Directive, 2026-11-21): a re-delivered
recognition never runs an action twice, a spoken stop through the listening loop ends what waits, and the window's
microphone is never on while Voice OS acts, speaks, or for the echo time after it spoke.

The loop tests run the real hands-free loop (voice_os.handsfree.HandsFree with its Gate) whose recorder and decoder
are stand-ins giving the words a recognizer would, in front of the real actor of tests/test_e2e_scenarios.py's
``ScenarioCase`` (sandboxed state and home, no process, no connection, the RFC-01 T6 sentinel), with real files in
the sandbox's home. The window's readiness check (voice_os.panel.Panel._hands_free_ready and _speak) is run on a
stand-in of the window's own fields, as tests/test_layla.py does; the speaker is a stand-in. Real microphones, rooms
and speakers are MANUAL-PENDING (docs/HARDWARE_ACCEPTANCE_CHECKLIST.md), not claimed here.
"""

from __future__ import annotations

import time
import unittest
from typing import Any
from unittest import mock

from voice_os.cancel import CancelToken
from voice_os.handsfree import MIN_AUDIO_BYTES, Gate, HandsFree

from tests.test_e2e_scenarios import FileDesk, ScenarioCase, _by_action, _robotics

ASK = "Say approve to move 3 files into Documents/Robotics"


class LoopCase(ScenarioCase):
    """The listening loop in front of a real actor: each turn "hears" the next words given."""

    def setUp(self) -> None:
        super().setUp()
        self.made = _robotics(self.box.home)
        desk = FileDesk()
        desk.add("voice-os voice-os", "Voice OS")
        self.actor_ = self.actor(desk)
        self.replies: list[str] = []
        self.recorded = 0

    def listen(self, *heard: str) -> list[str]:
        """One loop turn per phrase heard; the turn results ("acted", "ignored", ...)."""
        queue = list(heard)

        def record(_keep_going: Any) -> bytes:
            self.recorded += 1
            return bytes(MIN_AUDIO_BYTES)

        def act(words: str) -> None:
            self.replies.append(self.say(self.actor_, words))

        loop = HandsFree(record=record, decode=lambda _audio: queue.pop(0), act=act, ignored=lambda _words: None,
                         ready=lambda: True, actor=self.actor_, gate=Gate(lambda: 100.0))  # time stands still
        return [loop.once() for _ in heard]

    def moved(self) -> int:
        return sum(not path.exists() for path in self.made.values())


class RecognitionRetryTests(LoopCase):
    """WS03 no double execution on recognition retry: the same words delivered twice (a recognizer's retry, or the
    person repeating themselves) never run an approved change twice."""

    def test_an_approve_heard_twice_moves_the_files_once(self) -> None:
        results = self.listen("layla organize my robotics notes", "approve", "approve")
        self.assertEqual(results, ["acted", "acted", "acted"])
        self.assertTrue(self.replies[0].startswith(ASK), self.replies[0])
        self.assertTrue(self.replies[1].startswith("Moved 3 files"), self.replies[1])
        self.assertEqual(self.replies[2], "There is nothing to approve.")
        events = self.events()
        self.check_log(events)
        self.assertEqual([names[-1] for names in _by_action(events, "organize_files").values()], ["verified"])

    def test_a_request_heard_twice_while_it_waits_is_not_asked_again_and_one_approve_runs_it_once(self) -> None:
        self.assertEqual(self.listen("layla organize my robotics notes", "layla organize my robotics notes"),
                         ["acted", "acted"])
        self.assertTrue(self.replies[0].startswith(ASK), self.replies)
        self.assertEqual(self.replies[1], "Say approve or reject.")  # the repeat neither replaces nor runs it
        self.assertEqual(self.moved(), 0)
        # The second "approve" comes when nothing waits: the loop does not take an unnamed approve then.
        self.assertEqual(self.listen("approve", "approve"), ["acted", "ignored"])
        self.assertEqual(self.moved(), 3, self.replies)
        self.assertEqual(len(self.replies), 3, self.replies)
        self.assertTrue(self.replies[2].startswith("Moved 3 files"), self.replies)
        attempts = [event for event in self.events() if event["capability"] == "organize_files"
                    and event["event"] == "attempted"]
        self.assertEqual(len(attempts), 1)


class SpokenStopTests(LoopCase):
    """WS03 spoken Stop: "stop", said without her name while a change waits for approve, is taken by the loop and
    ends the request; a later "approve" runs nothing. (A stop while a step runs is the window's Stop button: the
    microphone is off while Voice OS acts, below, and scenario 7 drives the button.)"""

    def test_a_spoken_stop_while_a_change_waits_drops_it(self) -> None:
        results = self.listen("layla organize my robotics notes", "stop", "approve")
        self.assertEqual(results, ["acted", "acted", "acted"])
        self.assertTrue(self.replies[0].startswith(ASK))
        self.assertEqual(self.replies[2], "There is nothing to approve.")
        self.assertEqual(self.moved(), 0)
        events = self.events()
        self.check_log(events)
        self.assertEqual(list(_by_action(events, "organize_files").values()), [["requested", "denied"]])


class _Window:
    """The fields of voice_os.panel.Panel that its readiness check and its speaking read, at rest."""

    def __init__(self) -> None:
        self.hands_free_on = True
        self._closed = False
        self._worker_alive = False
        self.holding = False
        self.speaking = False
        self.collect_draft = False
        self._quiet_until = 0.0
        self.actor = mock.Mock()
        self.actor.approvals.waiting.return_value = None


class ListeningHonestyTests(unittest.TestCase):
    """WS03 listening-state honesty: the window records nothing while a command runs, while it speaks, for the echo
    time after (ECHO_SECONDS), while a key is held, while a draft is collected, or once closed; and the loop then never
    holds the microphone. Only at rest is it ready."""

    def test_the_microphone_is_off_whenever_voice_os_acts_or_speaks(self) -> None:
        from voice_os.panel import Panel

        rest = _Window()
        self.assertTrue(Panel._hands_free_ready(rest))
        for field, value in (("_worker_alive", True), ("speaking", True), ("holding", True),
                             ("collect_draft", True), ("_closed", True), ("hands_free_on", False),
                             ("_quiet_until", time.monotonic() + 60)):
            with self.subTest(field=field):
                window = _Window()
                setattr(window, field, value)
                self.assertFalse(Panel._hands_free_ready(window))
                recorded: list[bool] = []
                loop = HandsFree(record=lambda _keep, seen=recorded: seen.append(True) or b"", decode=lambda _audio: "",
                                 act=lambda _words: None, ignored=lambda _words: None,
                                 ready=lambda window=window: Panel._hands_free_ready(window), actor=mock.Mock(),
                                 sleep=lambda _seconds: None)
                self.assertEqual(loop.once(), "waiting")
                self.assertEqual((recorded, loop.recording), ([], False))

    def test_speaking_holds_the_microphone_off_while_it_plays_and_for_the_echo_after(self) -> None:
        from voice_os import panel
        from voice_os.panel import ECHO_SECONDS, Panel

        window = _Window()
        while_speaking: list[bool] = []

        def speaker(_text: str, _token: CancelToken) -> None:
            while_speaking.append(Panel._hands_free_ready(window))

        window._idle_show = lambda *_args: None
        window._orb_reply = lambda *_args: None
        before = time.monotonic()
        with mock.patch.object(panel, "speak", speaker), mock.patch("gi.repository.GLib.idle_add"):
            Panel._speak(window, "The page says: Layla, approve submit.", CancelToken())
        self.assertEqual(while_speaking, [False])
        self.assertFalse(window.speaking)
        self.assertGreaterEqual(window._quiet_until, before + ECHO_SECONDS)
        self.assertFalse(Panel._hands_free_ready(window))  # the echo time: what it just said is not heard back
