"""Layla: her name wakes her, she says who she is, she speaks with a female voice, and hands-free is switched and
answered by voice.

Nothing here opens the microphone, plays sound or reads the real screen: recording and decoding are scripted,
the desktop is a fake, and settings go to a temporary folder.
"""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tests.test_dictation import Box, Desk, _actor
from voice_os import speech
from voice_os.cancel import CancelToken
from voice_os.handsfree import MIN_AUDIO_BYTES, Gate, HandsFree, addressed
from voice_os.parse import command_grammar, page_grammar, strip_aios, strip_wake


class Clock:
    def __init__(self) -> None:
        self.now = 100.0

    def __call__(self) -> float:
        return self.now


def _desk() -> tuple[Desk, Box]:
    desk = Desk()
    page = Box("hello")
    desk.raise_(desk.add("mousepad mousepad", "notes.txt - Mousepad", [page]))
    # The orb's title is her name now; it is skipped as Voice OS's own window, as "Voice OS" was.
    desk.raise_(desk.add("python3 python3", "Layla"))
    return desk, page


class WakeTests(unittest.TestCase):
    def test_her_name_alone_or_after_a_greeting_wakes_her(self):
        for heard in ("layla open firefox", "hey layla open firefox", "hi layla open firefox",
                      "hello layla open firefox", "okay layla open firefox", "ok layla open firefox",
                      # The grammar pass heard Ryan's "hi Layla" as "i layla" in 2 of 4 runs.
                      "i layla open firefox"):
            with self.subTest(heard=heard):
                self.assertEqual(addressed(heard), ("open firefox", True))
        self.assertEqual(addressed("hey layla"), ("", True))
        self.assertEqual(addressed("layla"), ("", True))
        # A typed comma after the name counts.
        self.assertEqual(strip_wake("Layla, open firefox"), ("open firefox", True))
        # A question for the local model, an answer and a stop are for her too.
        self.assertEqual(addressed("layla what is a kalman filter"), ("what is a kalman filter", True))
        self.assertEqual(addressed("layla approve submit"), ("approve submit", True))
        self.assertEqual(addressed("layla stop"), ("stop", True))

    def test_the_older_names_still_wake(self):
        self.assertEqual(addressed("computer what is on my screen"), ("what is on my screen", True))
        self.assertEqual(addressed("hey a i o s open firefox"), ("open firefox", True))
        self.assertEqual(addressed("a owes scroll down"), ("scroll down", True))
        self.assertEqual(addressed("hey desktop scroll down"), ("scroll down", True))

    def test_other_readings_of_her_name_wake_only_before_a_command(self):
        self.assertEqual(addressed("leila open firefox"), ("open firefox", True))
        self.assertEqual(addressed("hey lila scroll down"), ("scroll down", True))
        self.assertEqual(addressed("leila is my friend")[1], False)
        self.assertEqual(addressed("lila")[1], False)

    def test_everyday_words_that_sound_like_her_name_do_not_wake(self):
        # What the grammar pass heard for ordinary sentences once her name was in it (synthetic Ryan, Amy and Lessac,
        # 2026-11-10): "lay it on the table" became "layla on the toggle" in 2 of 12 runs.
        for heard in ("layla on the toggle", "later", "later open firefox", "see you later", "lay it on the table",
                      "ok later that", "a layla later", "hey later", "my for layla coal", "well open firefox",
                      "hey louder"):
            with self.subTest(heard=heard):
                self.assertFalse(addressed(heard)[1])
        gate = Gate(Clock())
        desk, _page = _desk()
        self.assertIsNone(gate.admit("layla on the toggle", _actor(desk)))

    def test_push_to_talk_drops_her_name_but_dictation_keeps_it_unless_a_control_follows(self):
        self.assertEqual(strip_aios("layla what is a kalman filter"), "what is a kalman filter")
        self.assertEqual(strip_aios("hey layla, open firefox"), "open firefox")
        self.assertEqual(strip_aios("layla is my name", accept=lambda words: words == "stop dictation"),
                         "layla is my name")
        self.assertEqual(strip_aios("layla stop dictation", accept=lambda words: words == "stop dictation"),
                         "stop dictation")

    def test_her_name_and_her_settings_are_in_both_grammars(self):
        for phrase in ("layla", "hey layla", "hi layla", "hello layla", "ok layla", "okay layla", "stop layla",
                       "hands free on", "hands free off", "who are you"):
            with self.subTest(phrase=phrase):
                self.assertIn(f'"{phrase}"', command_grammar())
        self.assertIn('"hey layla"', page_grammar())
        self.assertIn('"stop layla"', page_grammar())
        self.assertIn('"hands free off"', page_grammar())


class IdentityTests(unittest.TestCase):
    def test_she_says_her_name(self):
        desk, _page = _desk()
        actor = _actor(desk)
        self.assertTrue(actor.accept("Layla, who are you").startswith("I'm Layla."))
        self.assertTrue(actor.accept("what is your name").startswith("I'm Layla."))
        self.assertTrue(actor.accept("hey layla what can i say").startswith(
            "I'm Layla. Simple commands such as open firefox need no name"))
        self.assertEqual(actor.accept("what are you doing"), "Layla is idle.")
        self.assertEqual(actor.accept("stop layla"), "Stopped.")

    def test_the_window_the_orb_and_the_menu_entry_are_named_layla(self):
        from voice_os.dictation import OWN_TITLES, PANEL_TITLE
        from voice_os.lifecycle import entry_text
        from voice_os.orb import TITLES
        from voice_os.panel import NOT_FOR_ME, intro_text

        self.assertEqual(PANEL_TITLE, "Layla")
        self.assertEqual(OWN_TITLES, {"Layla", "Voice OS"})
        entry = entry_text(Path("/home/ahmad/Desktop/OS/voice-os"), autostart=False)
        self.assertIn("\nName=Layla\n", entry)
        self.assertNotIn("Name=Voice OS", entry)
        self.assertEqual(TITLES["Hands-free"], "Say “Layla” or a simple command")
        self.assertIn("I'm Layla", intro_text(True))
        self.assertIn("“open Firefox”", intro_text(True))
        self.assertIn("“Layla, search for robotics”", intro_text(True))
        self.assertIn("“Layla”", NOT_FOR_ME)

    def test_a_window_titled_with_the_old_name_is_still_skipped(self):
        from voice_os.dictation import window_in_use

        desk, _page = _desk()
        desk.raise_(desk.add("python3 python3", "Voice OS"))
        found = window_in_use(desk)
        self.assertIsNotNone(found)
        self.assertIn("Mousepad", found.title)


class VoiceTests(unittest.TestCase):
    def setUp(self):
        self.previous = speech._ACTIVE

    def tearDown(self):
        speech._ACTIVE = self.previous
        speech._ENGINE.reset()

    def test_layla_speaks_with_amys_female_voice_and_ryan_stays_available(self):
        if not (speech._AMY.is_file() and speech._RYAN.is_file() and speech._PIPER.is_file()):
            self.skipTest("the Piper voices are not on this computer")
        self.assertEqual(speech._ACTIVE, "layla")
        self.assertEqual(speech.voice_label(), "Layla (en_US-amy-medium)")
        desk, _page = _desk()
        actor = _actor(desk)
        self.assertEqual(actor.accept("ryan voice"), "Ryan is speaking.")
        self.assertEqual(speech.voice_label(), "Ryan (en_US-ryan-medium)")
        self.assertEqual(actor.accept("Layla, use your own voice"), "Layla is speaking.")
        self.assertTrue(any(item.endswith("en_US-amy-medium.onnx") for item in speech.speak_argv("ready")))
        self.assertEqual(speech.use_voice("lessac"), "Lessac is speaking.")
        self.assertEqual(speech.voice_label(), "Lessac (en_US-lessac-medium)")

    def test_espeak_is_female_for_layla_and_male_for_ryan(self):
        missing = {"piper": Path("/tmp/voice-os-no-piper"), "model": Path("/tmp/voice-os-no-amy.onnx")}
        with mock.patch("voice_os.speech.shutil.which", return_value="/usr/bin/espeak"):
            speech._ACTIVE = "layla"
            self.assertEqual(speech.speak_argv("Hi", **missing), ["espeak", "-v", "en-us+f3", "-s", "155", "Hi"])
            speech._ACTIVE = "ryan"
            self.assertEqual(speech.speak_argv("Hi", **missing), ["espeak", "-s", "155", "Hi"])


class HandsFreeSwitchTests(unittest.TestCase):
    def test_hands_free_on_and_off_by_voice_is_saved(self):
        from voice_os.layla import saved_switch

        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "settings.json"
            path.write_text(json.dumps({"hands_free": False, "ui": "orb"}), encoding="utf-8")
            desk, _page = _desk()
            actor = _actor(desk)
            actor.hands_free_switch = saved_switch(path)
            said = actor.accept("Layla, hands free on")
            self.assertTrue(said.startswith("Hands-free is on. Simple commands need no name"), said)
            self.assertEqual(json.loads(path.read_text(encoding="utf-8")), {"hands_free": True, "ui": "orb"})
            self.assertTrue(actor.accept("turn off hands free").startswith("Hands-free is off."))
            self.assertFalse(json.loads(path.read_text(encoding="utf-8"))["hands_free"])
            self.assertTrue(actor.accept("hey layla listen all the time").startswith("Hands-free is on."))
            self.assertTrue(json.loads(path.read_text(encoding="utf-8"))["hands_free"])

    def test_the_window_turns_its_own_switch_and_saves_at_once(self):
        from voice_os.panel import Panel

        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "settings.json"
            fake = mock.Mock(settings_path=path)
            with mock.patch("gi.repository.GLib.idle_add") as idle:
                said = Panel._spoken_hands_free(fake, False)
            self.assertTrue(said.startswith("Hands-free is off."))
            self.assertEqual(json.loads(path.read_text(encoding="utf-8")), {"hands_free": False})
            idle.assert_called_once_with(fake.listen_toggle.set_active, False)

    def test_new_settings_listen_hands_free(self):
        from voice_os.lifecycle import hands_free_wanted

        self.assertTrue(hands_free_wanted({}))


class HandsFreeAnswersTests(unittest.TestCase):
    """Approve, reject, stop and pause by voice in hands-free, with no window shown: the loop alone."""

    def _run(self, heard: list[str]) -> tuple[list[tuple[str, str]], Desk, object]:
        desk, _page = _desk()
        actor = _actor(desk)
        clock = Clock()
        replies: list[tuple[str, str]] = []
        queue = list(heard)

        def act(text: str) -> None:
            # As the window does (panel._hands_free_act): every turn gets its own cancel token.
            actor.use_cancel(CancelToken())
            replies.append((text, actor.accept(text)))

        loop = HandsFree(record=lambda _keep_going: bytes(MIN_AUDIO_BYTES), decode=lambda _audio: queue.pop(0),
                         act=act, ignored=lambda words: replies.append((words, "(ignored)")), ready=lambda: True,
                         actor=actor, gate=Gate(clock))
        for _ in heard:
            loop.once()
            # Each turn comes after the follow-up window and the conversation: only the name or a waiting question
            # lets words act.
            clock.now += 120
        return replies, desk, actor

    def test_approve_and_reject_need_no_name_while_a_step_waits(self):
        replies, desk, _actor_ = self._run(["layla save the file", "reject", "layla save the file", "approve"])
        self.assertTrue(replies[0][1].startswith("Say approve to press the keys for save"), replies)
        self.assertEqual(replies[1], ("reject", "Rejected."))
        self.assertTrue(replies[3][1].startswith("Pressed Ctrl+S in Mousepad"), replies)
        self.assertEqual(desk.keys, ["ctrl+s"])

    def test_approve_submit_is_heard_and_plain_approve_never_sends(self):
        desk = Desk()
        page = Box(chat=True)
        desk.raise_(desk.add("navigator firefox_firefox", "ChatGPT — Mozilla Firefox", [page]))
        desk.raise_(desk.add("python3 python3", "Layla"))
        actor = _actor(desk)
        # The browser add-on reports the page's address (fix/sec-s1-field-send-proof: never the title alone).
        actor.field.page_address = lambda _wid: "https://chatgpt.com/"
        clock = Clock()
        # Unnamed "approve submit" is shown and sends nothing (sec-s2-approvals-and-audit, 2026-11-11: tier 3 needs her
        # name or the button); "Layla, approve submit" sends.
        queue = ["layla start dictation", "hello there", "layla send it", "approve", "approve submit",
                 "layla approve submit"]
        replies: list[str] = []
        ignored: list[str] = []
        hints: list[str] = []
        loop = HandsFree(record=lambda _keep_going: bytes(MIN_AUDIO_BYTES), decode=lambda _audio: queue.pop(0),
                         act=lambda text: replies.append(actor.accept(text)), ignored=ignored.append,
                         ready=lambda: True, actor=actor, gate=Gate(clock), say=hints.append)
        for _ in range(6):
            loop.once()
            clock.now += 120
        self.assertEqual(replies[2], 'I will send "Hello there" to chatgpt.com in Firefox. Say approve '
                                     "submit to send the message in Firefox.")
        self.assertEqual(replies[3], "Say approve submit.")
        self.assertEqual(ignored, ["approve submit"])
        # The bare words are answered with how to give them, and nothing is sent (review of 2026-11-11).
        self.assertEqual(hints, ["Say Layla, approve submit. Nothing has been sent."])
        self.assertEqual(replies[4], "Sent.")
        self.assertEqual(page.enters, 1)

    def test_stop_and_pause_by_voice_and_other_talk_is_ignored(self):
        replies, desk, actor = self._run(["stop", "stop layla", "so i told him the meeting moved",
                                          "layla pause listening", "open firefox", "layla resume listening"])
        self.assertEqual(replies[0], ("stop", "Stopped."))
        self.assertEqual(replies[1], ("stop layla", "Stopped."))
        # Talk that is no command is ignored (since 2026-11-14 a simple command such as "open firefox" acts without
        # the name).
        self.assertEqual(replies[2], ("so i told him the meeting moved", "(ignored)"))
        self.assertEqual(replies[3], ("pause listening", PAUSED_SAID))
        # While paused nothing else is acted on, and it is not even shown as heard.
        self.assertEqual(replies[4], ("resume listening", "Listening resumed."))
        self.assertEqual(len(replies), 5)
        self.assertFalse(actor.paused)
        self.assertEqual(desk.keys, [])


PAUSED_SAID = "Paused. Say Layla, resume to go on."


class PausedListeningTests(unittest.TestCase):
    """Paused in hands-free: the microphone listens only for "Layla, resume" (and stop), shown on the lamp and orb;
    everything else is dropped unshown and unkept (Ahmad's no-mouse goal, review of 2026-11-10)."""

    def setUp(self):
        desk, _page = _desk()
        self.actor = _actor(desk)
        self.gate = Gate(Clock())

    def test_the_gate_takes_only_her_name_with_resume_or_a_stop(self):
        self.actor.paused = True
        # A television saying "resume" no longer unpauses her.
        for heard in ("resume", "resume listening", "open firefox", "layla open firefox", "and resume the video",
                      "layla what time is it", "approve"):
            with self.subTest(heard=heard):
                self.assertIsNone(self.gate.admit(heard, self.actor))
        self.assertEqual(self.gate.admit("layla resume", self.actor), "resume")
        self.assertEqual(self.gate.admit("hey layla resume listening", self.actor), "resume listening")
        self.assertEqual(self.gate.admit("resume layla", self.actor), "resume")
        self.assertEqual(self.gate.admit("stop", self.actor), "stop")
        self.assertEqual(self.gate.admit("layla stop", self.actor), "stop")

    def test_the_loop_keeps_listening_and_drops_other_words_unshown(self):
        self.actor.paused = True
        acted: list[str] = []
        shown: list[str] = []
        heard = ["open firefox", "my password is hunter2", "layla resume"]
        loop = HandsFree(record=lambda _keep_going: bytes(MIN_AUDIO_BYTES), decode=lambda _audio: heard.pop(0),
                         act=acted.append, ignored=shown.append, ready=lambda: True, actor=self.actor,
                         gate=self.gate)
        self.assertEqual([loop.once(), loop.once(), loop.once()], ["ignored", "ignored", "acted"])
        self.assertEqual(acted, ["resume"])
        self.assertEqual(shown, [])

    def test_the_window_listens_while_paused_with_a_tiny_grammar_and_says_so(self):
        from voice_os.panel import Panel, decode_hold, paused_grammar

        fake = mock.Mock(hands_free_on=True, _closed=False, _worker_alive=False, holding=False, speaking=False,
                         collect_draft=False, _quiet_until=0.0)
        fake.actor.paused = True
        self.assertTrue(Panel._hands_free_ready(fake))
        self.assertEqual(Panel._decode_mode(fake), "paused")
        grammar = json.loads(paused_grammar())
        self.assertIn("layla resume", grammar)
        self.assertIn("stop", grammar)
        # Still tiny with the wake phrases of 2026-12-19 (voice_os.presence.WAKE_GRAMMAR: "Hey Layla", "Layla, wake up").
        self.assertLessEqual(len(grammar), 20)
        self.assertIn("hey layla", grammar)

        class Ears:
            def __init__(self, reading: str) -> None:
                self.reading = reading
                self.grammars: list[str | None] = []

            def choices(self, _audio: bytes, grammar: str | None, count: int = 5) -> list[tuple[str, float]]:
                self.grammars.append(grammar)
                return [(self.reading, 1.0)]

            def transcribe(self, _audio: bytes, grammar: str | None = None) -> str:
                raise AssertionError("no free pass while paused")

        ears = Ears("layla resume")
        self.assertEqual(decode_hold(ears, b"x", "paused"), "layla resume")
        self.assertEqual(ears.grammars, [paused_grammar()])
        self.assertEqual(decode_hold(Ears("stop [unk]"), b"x", "paused"), "")
        fake.hands_free.running = True
        fake.memory_note = ""
        state, line = Panel._resting(fake)
        self.assertEqual(state, "Paused")
        self.assertIn("listening only for “Layla, resume”", line)
        self.assertTrue(line.endswith("The microphone is on."))

    def test_the_orb_says_paused_and_listening_for_resume(self):
        from voice_os.orb import OrbModel

        model = OrbModel()
        model.show("Paused", "Paused: listening only for “Layla, resume”. Nothing else is heard or kept. "
                             "The microphone is on.")
        self.assertTrue(model.microphone)
        self.assertEqual(model.view().title, "Paused · say “Layla, resume”")
        model.show("Paused", "Paused. The microphone is off.")
        self.assertFalse(model.microphone)
        self.assertEqual(model.view().title, "Paused · microphone off")

    def test_a_voice_pause_and_resume_need_no_click(self):
        replies, _desk_, actor = HandsFreeAnswersTests()._run(["layla pause listening", "resume", "open firefox",
                                                               "layla resume"])
        self.assertEqual(replies, [("pause listening", PAUSED_SAID), ("resume", "Listening resumed.")])
        self.assertFalse(actor.paused)


class NarrowWakeTests(unittest.TestCase):
    def test_her_bare_name_in_a_sentence_about_someone_called_layla_does_not_wake(self):
        for heard in ("layla is my sister", "layla can be annoying", "layla will be here soon", "layla did you see that",
                      "layla can come tomorrow", "layla who is that", "layla please", "i layla went home",
                      "i layla blah blah"):
            with self.subTest(heard=heard):
                self.assertFalse(addressed(heard)[1])

    def test_her_bare_name_before_a_command_or_an_explicit_question_wakes(self):
        self.assertEqual(addressed("layla what time is it"), ("what time is it", True))
        self.assertEqual(addressed("layla how far along are you"), ("how far along are you", True))
        self.assertEqual(addressed("layla tell me a joke"), ("tell me a joke", True))
        self.assertEqual(addressed("i layla open firefox"), ("open firefox", True))
        self.assertEqual(addressed("i layla"), ("", True))
        # The greeting forms still count at once, as "hey AIOS" did.
        self.assertEqual(addressed("hey layla is it raining"), ("is it raining", True))


class RaiseWindowTests(unittest.TestCase):
    def test_the_running_window_is_raised_by_her_name_first_then_the_old_title(self):
        from voice_os.lifecycle import raise_window

        searched: list[str] = []

        def run(argv, **_kwargs):
            if argv[1] == "search":
                searched.append(argv[-1])
                return mock.Mock(stdout="42\n" if argv[-1] == "^Voice OS$" else "", returncode=0)
            return mock.Mock(stdout="", returncode=0)

        with mock.patch("voice_os.lifecycle.subprocess.run", side_effect=run):
            self.assertTrue(raise_window())
        self.assertEqual(searched, ["^Layla$", "^Voice OS$"])


if __name__ == "__main__":
    unittest.main()
