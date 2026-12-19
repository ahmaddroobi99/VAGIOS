"""Opening and closing (voice_os.presence, Ahmad 2026-12-19): the greeting at start, sleep, waking, goodbye, hello.

The actor keeps the state, hands-free's gate decides what is for her while she sleeps, and the window says the
greeting; each is driven here with the fakes the other tests use, so nothing is spoken or opened.
"""

from __future__ import annotations

import io
import json
import os
import shutil
import threading
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from tests.test_dictation import _actor
from tests.test_handsfree import Clock, _desk
from voice_os import power, presence
from voice_os.cancel import CancelToken
from voice_os.handsfree import Gate, stop_phrases
from voice_os.parse import command_phrases, is_command_phrase, paused_grammar


class WordsTests(unittest.TestCase):
    def test_the_part_of_day_follows_the_clock(self):
        self.assertEqual([presence.part_of_day(hour) for hour in (5, 11, 12, 16, 17, 21, 22, 0, 4)],
                         ["morning", "morning", "afternoon", "afternoon", "evening", "evening", "night", "night",
                          "night"])

    def test_the_opening_is_short_when_all_is_well_and_names_only_what_is_wrong(self):
        self.assertEqual(presence.opening(8, listening=True), "Good morning. I'm listening.")
        self.assertEqual(presence.opening(23, listening=True), "Hello. I'm listening.")
        said = presence.opening(14, listening=False, problems=["No cloud model is ready, so only fixed commands work."],
                                waiting="A task was interrupted: say “Layla, resume the task”.")
        self.assertTrue(said.startswith("Good afternoon. I'm ready. Click the orb"))
        self.assertIn("No cloud model is ready", said)
        self.assertTrue(said.endswith("resume the task”."))

    def test_goodbye_fits_the_hour_and_says_how_to_wake_her(self):
        self.assertEqual(presence.farewell("goodbye", 9), "Goodbye. Have a good day. Say “Hey Layla” when you need me.")
        self.assertTrue(presence.farewell("goodbye", 18).startswith("Goodbye. Have a good evening."))
        self.assertTrue(presence.farewell("bye", 23).startswith("Good night."))
        self.assertTrue(presence.farewell("good night", 15).startswith("Good night."))

    def test_waking_greets_the_new_part_of_the_day_only_after_a_long_sleep(self):
        self.assertEqual(presence.waking(9, 60.0), "I'm here. I'm listening.")
        self.assertEqual(presence.waking(9, 8 * 3600.0), "Good morning. I'm listening.")

    def test_her_name_after_a_closing_phrase_names_her_and_after_other_words_does_not(self):
        self.assertEqual(presence.named_after("goodbye layla"), "goodbye")
        self.assertEqual(presence.named_after("wake up layla"), "wake up")
        for words in ("call layla", "i told layla", "layla", "goodbye"):
            self.assertEqual(presence.named_after(words), "", words)

    def test_the_grammars_hold_the_phrases(self):
        phrases = set(command_phrases())
        for phrase in ("go to sleep", "goodbye", "good night", "goodbye layla", "good morning"):
            self.assertIn(phrase, phrases)
            self.assertTrue(is_command_phrase(f"layla {phrase}"), phrase)
        paused = json.loads(paused_grammar())
        for phrase in ("hey layla", "layla wake up", "wake up layla"):
            self.assertIn(phrase, paused)
        self.assertNotIn("layla", paused)


class ActorTests(unittest.TestCase):
    def setUp(self):
        desk, _firefox, _page = _desk()
        self.actor = _actor(desk)

    def _at(self, hour: int):
        return mock.patch("voice_os.presence.time.localtime", return_value=SimpleNamespace(tm_hour=hour))

    def test_go_to_sleep_pauses_her_asleep_and_wake_up_wakes_her(self):
        self.assertEqual(self.actor.accept("go to sleep"), presence.SLEEP_SAID)
        self.assertTrue(self.actor.paused)
        self.assertTrue(self.actor.asleep)
        with self._at(10):
            said = self.actor.accept("wake up")
        self.assertEqual(said, "I'm here. I'm listening.")
        self.assertFalse(self.actor.paused)
        self.assertFalse(self.actor.asleep)

    def test_goodbye_is_said_for_the_hour_and_she_sleeps(self):
        with self._at(22):
            said = self.actor.accept("goodbye")
        self.assertEqual(said, "Good night. Say “Hey Layla” when you need me.")
        self.assertTrue(self.actor.asleep)

    def test_a_long_sleep_wakes_with_the_part_of_the_day(self):
        self.actor.accept("good night")
        self.actor.slept_at -= 9 * 3600
        with self._at(7):
            self.assertEqual(self.actor.accept("good morning"), "Good morning. I'm listening.")

    def test_a_deliberate_turn_while_asleep_wakes_her_and_is_heard(self):
        """Hands-free passes only waking and stop words while she sleeps; other words come from the button, the orb
        or a typed line, so they wake her and are handled as usual (not the paused refusal)."""
        self.actor.accept("go to sleep")
        said = self.actor.accept("what time is it")
        self.assertFalse(self.actor.asleep)
        self.assertFalse(self.actor.paused)
        self.assertNotIn("paused", said.lower())

    def test_pause_listening_still_says_its_own_words(self):
        self.actor.accept("pause listening")
        self.assertTrue(self.actor.paused)
        self.assertFalse(self.actor.asleep)
        self.assertEqual(self.actor.accept("open firefox"), "Layla is paused. Say resume listening.")
        self.assertEqual(self.actor.accept("resume listening"), "Listening resumed.")

    def test_hello_gets_a_greeting_back(self):
        with self._at(15):
            self.assertEqual(self.actor.accept("hello"), "Good afternoon. What can I do for you?")
        self.assertEqual(self.actor.accept("how are you"), "I'm running fine, thank you. What can I do for you?")

    def test_dictated_words_are_never_taken_as_goodbye(self):
        self.actor.writer.drafting = True
        try:
            self.assertIsNone(presence.turn(self.actor, "goodbye", set(), set()))
            self.assertFalse(self.actor.asleep)
        finally:
            self.actor.writer.drafting = False

    def test_the_new_stop_words_stop(self):
        for words in ("stop what you're doing", "stop everything"):
            with self.subTest(words=words):
                self.assertEqual(self.actor.accept(words), "Stopped.")


class PowerTests(unittest.TestCase):
    """"Turn off the computer" (Ahmad, 2026-12-19): the capability power_off (voice_os.power, tier 2) says what ends
    and waits for approve; only the window wires the session tool in (Runtime.power_start), and reject, stop,
    read-only and other words start nothing."""

    def setUp(self):
        desk, _firefox, _page = _desk()
        self.actor = _actor(desk)
        self.started: list[str] = []
        self.actor.runtime.power_start = lambda action: self.started.append(action) or ""

    def test_the_phrases_are_whole_requests_of_the_computer(self):
        for words, action in (("shut down the computer", "shutdown"), ("turn off the computer", "shutdown"),
                              ("shut down", "shutdown"), ("power off", "shutdown"), ("reboot", "restart"),
                              ("restart my computer", "restart"), ("log out of this session", "logout"),
                              ("please shut down the laptop now", "shutdown")):
            self.assertEqual(presence.power_action(words), action, words)
        for words in ("turn off", "turn off the lights", "turn off the", "log out", "restart", "shut down the",
                      "log out of my account", "restart firefox"):
            self.assertEqual(presence.power_action(words), "", words)

    def test_it_says_what_ends_and_approve_starts_the_session_tool(self):
        asked = self.actor.accept("turn off the computer")
        self.assertIn("Say approve to shut down the computer; open apps will close, and unsaved work in them may be "
                      "lost", asked)
        self.assertEqual(self.started, [])
        self.assertIn("Shutting down the computer. Goodbye.", self.actor.accept("approve"))
        self.assertEqual(self.started, ["shutdown"])

    def test_reject_and_stop_start_nothing(self):
        self.actor.accept("restart the computer")
        self.assertNotIn("Restarting", self.actor.accept("reject"))
        self.actor.accept("shut down")
        self.actor.accept("stop")
        self.actor.use_cancel(CancelToken())  # the window's next turn has a token of its own
        self.assertNotIn("Shutting down", self.actor.accept("approve"))
        self.assertEqual(self.started, [])

    def test_without_the_window_nothing_is_started(self):
        self.actor.runtime.power_start = None
        self.actor.accept("shut down the computer")
        said = self.actor.accept("approve")
        self.assertIn(power.NOT_HERE, said)
        self.assertNotIn("Shutting down", said)

    def test_a_session_tool_that_refuses_is_said_and_not_claimed(self):
        self.actor.runtime.power_start = lambda _action: "The session tool refused, so nothing was changed."
        self.actor.accept("log out of this computer")
        said = self.actor.accept("approve")
        self.assertIn("The session tool refused", said)
        self.assertNotIn("Logging out", said)

    def test_read_only_refuses_before_asking(self):
        desk, _firefox, _page = _desk()
        actor = _actor(desk, read_only=True)
        actor.runtime.power_start = lambda action: self.started.append(action) or ""
        said = actor.accept("shut down the computer")
        self.assertNotIn("Say approve", said)
        actor.accept("approve")
        self.assertEqual(self.started, [])

    def test_the_session_tool_is_xfce_s_own_then_logind_s(self):
        from voice_os.lifecycle import power_argv

        xfce = {"xfce4-session-logout": "/usr/bin/xfce4-session-logout", "systemctl": "/usr/bin/systemctl"}
        self.assertEqual(power_argv("shutdown", xfce.get), ("xfce4-session-logout", "--halt"))
        self.assertEqual(power_argv("restart", xfce.get), ("xfce4-session-logout", "--reboot"))
        plain = {"systemctl": "/usr/bin/systemctl", "loginctl": "/usr/bin/loginctl"}
        self.assertEqual(power_argv("shutdown", plain.get), ("systemctl", "poweroff"))
        self.assertEqual(power_argv("logout", plain.get, {"XDG_SESSION_ID": "3"}), ("loginctl", "terminate-session", "3"))
        self.assertEqual(power_argv("logout", plain.get, {}), ())
        self.assertEqual(power_argv("shutdown", {}.get), ())


class GateTests(unittest.TestCase):
    def setUp(self):
        self.clock = Clock()
        desk, _firefox, _page = _desk()
        self.actor = _actor(desk)

    def test_asleep_only_a_greeting_with_her_name_or_a_wake_word_wakes_her(self):
        self.actor.paused = self.actor.asleep = True
        for heard, admitted in (("hey layla", "wake up"), ("hi layla", "wake up"), ("layla wake up", "wake up"),
                                ("wake up layla", "wake up"), ("good morning layla", "good morning"),
                                ("layla i'm back", "i'm back"), ("stop", "stop")):
            with self.subTest(heard=heard):
                self.assertEqual(Gate(self.clock).admit(heard, self.actor), admitted)
        for heard in ("layla", "open firefox", "wake up", "good morning", "layla open firefox", "approve"):
            with self.subTest(heard=heard):
                self.assertIsNone(Gate(self.clock).admit(heard, self.actor))

    def test_awake_a_goodbye_needs_her_name_before_or_after_it(self):
        for heard, admitted in (("layla go to sleep", "go to sleep"), ("goodbye layla", "goodbye"),
                                ("good night layla", "good night"), ("hey layla goodbye", "goodbye")):
            with self.subTest(heard=heard):
                self.assertEqual(Gate(self.clock).admit(heard, self.actor), admitted)
        for heard in ("goodbye", "good night", "go to sleep"):
            with self.subTest(heard=heard):
                self.assertIsNone(Gate(self.clock).admit(heard, self.actor))

    def test_the_new_stop_words_act_without_her_name_and_are_in_the_stop_grammar(self):
        for words in ("stop what you're doing", "stop everything"):
            self.assertEqual(Gate(self.clock).admit(words, self.actor), words)
            self.assertIn(words, stop_phrases())


class PowerGateTests(unittest.TestCase):
    def test_hands_free_takes_the_computer_s_power_only_with_her_name(self):
        desk, _firefox, _page = _desk()
        actor = _actor(desk)
        self.assertIsNone(Gate(Clock()).admit("shut down the computer", actor))
        self.assertEqual(Gate(Clock()).admit("layla shut down the computer", actor), "shut down the computer")


class BargeInTests(unittest.TestCase):
    """A stop said while she speaks a reply ends it (Ahmad, 2026-12-19: interrupt her); her own words heard back from
    the speakers do not, and "barge_in": false keeps the older rule (nothing heard while she speaks)."""

    def _window(self, **state):
        from voice_os.panel import Panel

        loop = SimpleNamespace(delivering=lambda: True)
        window = SimpleNamespace(hands_free_on=True, _closed=False, _worker_alive=True, holding=False, speaking=True,
                                 collect_draft="", _quiet_until=0.0, hands_free=loop, barge_in=True,
                                 _spoken_now="Here are the results for robots.")
        for name, value in state.items():
            setattr(window, name, value)
        return Panel, window

    def test_a_stop_is_heard_while_she_speaks(self):
        panel, window = self._window()
        self.assertTrue(panel._stop_ready(window))
        with mock.patch("voice_os.panel.decode_hold", return_value="stop"):
            self.assertEqual(panel._hear_stop(window, None, b"audio"), "stop")

    def test_her_own_words_heard_back_are_no_stop(self):
        panel, window = self._window(_spoken_now="Stopped. Say cancel everything to end it all.")
        with mock.patch("voice_os.panel.decode_hold", return_value="stop"):
            self.assertEqual(panel._hear_stop(window, None, b"audio"), "")
        with mock.patch("voice_os.panel.decode_hold", return_value="layla cancel everything"):
            self.assertEqual(panel._hear_stop(window, None, b"audio"), "")
        window.speaking, window._quiet_until = False, 0.0  # long after she spoke, the same words are a stop
        with mock.patch("voice_os.panel.decode_hold", return_value="stop"):
            self.assertEqual(panel._hear_stop(window, None, b"audio"), "stop")

    def test_barge_in_off_hears_nothing_while_she_speaks(self):
        panel, window = self._window(barge_in=False)
        self.assertFalse(panel._stop_ready(window))
        window.speaking = False
        self.assertTrue(panel._stop_ready(window))


class QuitTests(unittest.TestCase):
    """`voice-os quit` (2026-12-19): the running window takes a request file and quits as Quit Layla does; with no
    window holding the lock nothing is asked and the exit code is 1. No process is signalled."""

    def setUp(self):
        import tempfile

        from voice_os import panel

        self.state = Path(tempfile.mkdtemp(dir=os.environ.get("TMPDIR")))
        self.addCleanup(shutil.rmtree, self.state, True)
        for name, value in (("STATE", self.state), ("QUIT_REQUEST", self.state / "quit.request")):
            patcher = mock.patch.object(panel, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)

    def test_with_no_window_running_nothing_is_asked(self):
        from voice_os.__main__ import NOT_RUNNING_QUIT, _quit

        with mock.patch("sys.stderr", new_callable=io.StringIO) as err:
            self.assertEqual(_quit(wait=1.0), 1)
        self.assertIn(NOT_RUNNING_QUIT, err.getvalue())
        self.assertFalse((self.state / "quit.request").exists())

    def test_the_running_window_takes_the_request_and_its_lock_is_free_once_it_closed(self):
        from voice_os.__main__ import _quit
        from voice_os.lifecycle import SingleInstance, take_request

        window = SingleInstance(self.state / "panel.lock")
        self.assertTrue(window.acquire())
        closed = threading.Event()

        def run_window() -> None:
            while not closed.is_set():
                if take_request(self.state / "quit.request"):
                    window.release()  # the window closes
                    closed.set()
                    return
                time.sleep(0.05)

        threading.Thread(target=run_window, daemon=True).start()
        self.addCleanup(closed.set)
        with mock.patch("sys.stdout", new_callable=io.StringIO) as out:
            self.assertEqual(_quit(wait=5.0), 0)
        self.assertIn("Voice OS has quit.", out.getvalue())


class KnowledgeQuestionTests(unittest.TestCase):
    """A question about the world is answered in words also with the autopilot on (2026-12-19 live run: "what is a
    kalman filter" was planned as steps and refused); one about this computer or the news of the day is the
    autopilot's, which can look."""

    def test_questions_about_the_world_and_about_the_computer(self):
        from voice_os.planning import knowledge_question

        for words in ("what is a kalman filter", "who wrote hamlet", "why is the sky blue", "explain quantum tunneling",
                      "how does a transformer work", "what's the capital of france"):
            self.assertTrue(knowledge_question(words), words)
        for words in ("what is on my screen", "what is this page about", "what is the weather today",
                      "what is the latest news", "what is it", "how many tabs are open", "open firefox"):
            self.assertFalse(knowledge_question(words), words)

    def test_the_autopilot_leaves_a_question_about_the_world_to_the_answer(self):
        desk, _firefox, _page = _desk()
        actor = _actor(desk)
        auto = SimpleNamespace(autonomy="auto")
        with mock.patch("voice_os.ptt.agent_settings", return_value=auto), \
                mock.patch.object(actor.autopilot, "ready", return_value=""), \
                mock.patch.object(actor, "_answer", return_value="A Kalman filter estimates a state.") as answer, \
                mock.patch.object(actor, "_autopilot", return_value="planned") as autopilot:
            self.assertEqual(actor._model_plan("what is a kalman filter"), "A Kalman filter estimates a state.")
            self.assertEqual(actor._model_plan("what is on my screen"), "planned")
        answer.assert_called_once_with("what is a kalman filter")
        autopilot.assert_called_once_with("what is on my screen")


class GreetingTests(unittest.TestCase):
    def _window(self, **settings):
        from voice_os.panel import Panel

        said: list[str] = []
        chain = SimpleNamespace(ready=lambda: "")
        window = SimpleNamespace(
            _closed=False, settings_path=mock.sentinel.settings, model_error="", hands_free_on=True,
            device=("plughw:0,7", "mic"), hands_free=SimpleNamespace(running=True),
            actor=SimpleNamespace(runtime=SimpleNamespace(agent_model=chain), resume_hint=lambda: ""),
            _speak=lambda text, _token: said.append(text), _idle_show=lambda *_line: None,
            _resting=lambda: ("Hands-free", ""),
        )
        loaded = mock.patch("voice_os.panel.load_settings", return_value=dict(settings))
        hour = mock.patch("voice_os.panel.time.localtime", return_value=SimpleNamespace(tm_hour=9))
        return Panel, window, said, loaded, hour

    def test_the_start_greets_once_for_the_hour(self):
        panel, window, said, loaded, hour = self._window()
        with loaded, hour:
            panel._greet(window)
        self.assertEqual(said, ["Good morning. I'm listening."])

    def test_the_start_names_what_is_wrong(self):
        panel, window, said, loaded, hour = self._window()
        window.model_error = "The speech model did not load."
        window.hands_free = None
        window.actor.runtime.agent_model = SimpleNamespace(ready=lambda: "No model is ready.")
        with loaded, hour:
            panel._greet(window)
        self.assertEqual(len(said), 1)
        self.assertIn("The speech model did not load. I cannot hear you yet.", said[0])
        self.assertIn("No cloud model is ready", said[0])
        self.assertIn("I'm ready. Click the orb", said[0])

    def test_greeting_false_keeps_the_start_silent(self):
        panel, window, said, loaded, hour = self._window(greeting=False)
        with loaded, hour:
            panel._greet(window)
        self.assertEqual(said, [])


if __name__ == "__main__":
    unittest.main()
