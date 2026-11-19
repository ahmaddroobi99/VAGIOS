"""Hands-free listening (the name, follow-ups, what acts without it) and screen awareness.

Nothing here opens the microphone or reads the real screen: recording,
decoding, windows and OCR are fakes.
"""

from __future__ import annotations

import struct
import tempfile
import unittest
from pathlib import Path

from tests.test_dictation import Box, Desk, _actor
from voice_os.awareness import open_windows, screen_line
from voice_os.handsfree import CONVERSATION_SECONDS, FOLLOW_SECONDS, MIN_AUDIO_BYTES, Gate, HandsFree, addressed
from voice_os.listen import segment
from voice_os.screen import Word

LOUD = struct.pack("<1600h", *([3000, -3000] * 800))
QUIET = bytes(3200)


class Clock:
    def __init__(self) -> None:
        self.now = 100.0

    def __call__(self) -> float:
        return self.now


def _desk():
    desk = Desk()
    desk.add("code code", "notes.py - OS - Visual Studio Code")
    page = Box()
    firefox = desk.add("navigator firefox_firefox", "Install notes — Mozilla Firefox", [page])
    panel = desk.add("python3 python3", "Voice OS")
    desk.raise_(panel)
    return desk, firefox, page


class AddressTests(unittest.TestCase):
    def test_the_name_wakes_and_ordinary_words_do_not(self):
        self.assertEqual(addressed("a i o s open firefox"), ("open firefox", True))
        self.assertEqual(addressed("hey a i o s maximize it"), ("maximize it", True))
        self.assertEqual(addressed("computer what is on my screen"), ("what is on my screen", True))
        self.assertEqual(addressed("a owes scroll down"), ("scroll down", True))
        self.assertEqual(addressed("a i o s"), ("", True))
        # One name-like sound starts many sentences; it never wakes on its own.
        self.assertEqual(addressed("and open firefox"), ("and open firefox", False))
        self.assertEqual(addressed("i think we should open firefox"), ("i think we should open firefox", False))
        self.assertEqual(addressed("open firefox"), ("open firefox", False))

    def test_the_name_heard_as_sounds_wakes_a_sentence_of_several_commands(self):
        # "hey i o s" before one command already woke; before several it did not (synthetic voice, 2026-11-01).
        self.assertEqual(addressed("hey i o s open firefox and go to git hub"), ("open firefox and go to git hub", True))
        self.assertEqual(addressed("a is open text editor and write a summary of my current project"),
                         ("open text editor and write a summary of my current project", True))
        # A single sound still never wakes, and words that are not all commands do not either.
        self.assertEqual(addressed("is open firefox and go to git hub")[1], False)
        self.assertEqual(addressed("a is open firefox and then we talk")[1], False)
        # "ios" alone is distinctive enough before a command; never before ordinary words.
        self.assertEqual(addressed("ios open firefox and go to get hub"), ("open firefox and go to get hub", True))
        self.assertEqual(addressed("ios scroll down"), ("scroll down", True))
        self.assertEqual(addressed("ios is getting an update")[1], False)

    def test_an_open_of_any_other_name_after_name_like_sounds_is_a_sentence(self):
        # "open <name>" reaches the catch-all for names (voice_os.webplace), so these are everyday sentences, not
        # "AIOS, go to Paris": acting on them would search the web and open a page for talk nearby.
        for heard in ("and i go to paris", "and they go to berlin", "oh i go to the gym", "and i open the door",
                      "a i go to mars", "and i open settings", "and i open settings and scroll down"):
            with self.subTest(heard=heard):
                self.assertEqual(addressed(heard), (heard, False))
        # The name itself still wakes them, and a known page after the sounds is what it was.
        self.assertEqual(addressed("a i o s go to lichess"), ("go to lichess", True))
        self.assertEqual(addressed("hey a i o s open the calculator"), ("open the calculator", True))
        self.assertEqual(addressed("ios open lichess"), ("open lichess", True))
        self.assertEqual(addressed("and i open you tube"), ("open you tube", True))
        gate = Gate(Clock())
        desk, _firefox, _page = _desk()
        self.assertIsNone(gate.admit("and i go to paris tomorrow", _actor(desk)))

    def test_a_popular_site_or_an_installed_app_after_name_like_sounds_is_a_sentence_too(self):
        # Neither was a command before the catalogs (base 9e15985: not addressed). "open calculator" and "open
        # reddit" are grammar phrases now, and the 166 popular sites known pages: after the sounds they are still
        # everyday talk ("and I go to Amazon"), never a start of the calculator or a page without the name.
        for heard in ("and i open calculator", "and i open the calculator", "a i open calculator",
                      "and i go to amazon", "and i open reddit", "a i go to netflix", "and i open the economist",
                      "and i search reddit for cats"):
            with self.subTest(heard=heard):
                self.assertEqual(addressed(heard), (heard, False))
        # With the name, or "ios", they act; and the older pages after the sounds are what they were.
        self.assertEqual(addressed("a i o s open calculator"), ("open calculator", True))
        self.assertEqual(addressed("a i o s go to amazon"), ("go to amazon", True))
        self.assertEqual(addressed("ios open reddit"), ("open reddit", True))
        self.assertEqual(addressed("and i go to git hub"), ("go to git hub", True))


class GateTests(unittest.TestCase):
    def setUp(self):
        self.clock = Clock()
        self.gate = Gate(self.clock)
        desk, _firefox, _page = _desk()
        self.actor = _actor(desk)

    def test_paused_writing_takes_only_resume_and_stop_without_her_name(self):
        """Review of fb898c3 (high, pre-existing): while Mousepad writing was paused every word heard was admitted and
        run as a command, so a bystander or a video could act, and approve tier 2, without her name."""
        for part in ("writer", "page", "field"):
            with self.subTest(paused=part):
                target = getattr(self.actor, part)
                target.drafting, target.paused = True, True
                try:
                    for heard in ("search the web for robots", "minimize this window", "open firefox", "approve",
                                  "close this tab"):
                        self.assertIsNone(Gate(self.clock).admit(heard, self.actor), heard)
                    for heard in ("resume writing", "continue dictation", "resume"):
                        self.assertEqual(Gate(self.clock).admit(heard, self.actor), heard)
                    self.assertEqual(Gate(self.clock).admit("stop", self.actor), "stop")
                    self.assertEqual(Gate(self.clock).admit("layla minimize this window", self.actor),
                                     "minimize this window")
                finally:
                    target.drafting, target.paused = False, False

    def test_a_simple_command_needs_no_name_and_nothing_else_does(self):
        """Safe direct (Ahmad, 2026-11-14): with no name said and no conversation going, one whole fixed command phrase
        that needs no approval acts. Commands with words of your own, sentences of several, autopilot goals, clicks,
        writing, anything that asks first, questions for the model, approve submit and everyday talk do not."""
        for heard, admitted in (
            ("open firefox", "open firefox"), ("scroll down", "scroll down"), ("open reddit", "open reddit"),
            ("go to git hub", "go to git hub"), ("hands free off", "hands free off"),
            ("what can i say", "what can i say"), ("pause listening", "pause listening"),
            ("open firefox and go to git hub", None), ("autopilot play the second kalman filter video", None),
            ("search for robotics", None), ("go to amazon", None), ("click send", None), ("close this window", None),
            ("new email", None), ("continue the plan", None), ("fix the failing tests", None), ("amy voice", None),
            ("so i told him the meeting moved", None), ("and i go to paris tomorrow", None), ("go to paris", None),
            ("open the door", None), ("close it", None), ("press enter", None), ("where did i put my keys", None),
            ("take over the world", None), ("do it for me please", None), ("lay it on the table", None),
            ("thank you", None), ("what is a kalman filter", None), ("approve submit", None),
            # Review round 2: a tier bound at run time (a cloud route, the list item, the link), a recipe (autopilot),
            # and, Ahmad's choice, anything that deletes, cancels, overwrites or sends data.
            ("explain the architecture", None), ("why did the tests fail", None), ("open it", None),
            ("play the first video", None), ("find a dark theme", None), ("forget that", None),
            ("that is wrong", None), ("close this tab", None), ("copy that", None), ("summarize this page", None),
            ("discard the change", None), ("cancel the pipeline", None),
            ("zoom in", "zoom in"), ("press escape", "press escape"), ("pause the video", "pause the video"),
        ):
            with self.subTest(heard=heard):
                self.assertEqual(Gate(self.clock).admit(heard, self.actor), admitted)

    def test_a_simple_command_without_her_name_opens_no_window_and_never_names_her(self):
        # The words after it count only if they are a simple command too (review of 2026-11-14: a command said nearby
        # had opened 8 s in which any words, a question included, acted).
        self.assertEqual(self.gate.admit("open you tube", self.actor), "open you tube")
        # Right after it, the tier-3 words are not named by it (review round 2: checked after other words, a gate
        # that took the command as her name went unnoticed).
        self.assertIsNone(self.gate.admit("approve submit", self.actor))
        self.gate.acted()
        self.clock.now += 1
        self.assertIsNone(self.gate.admit("robotics", self.actor))
        self.assertIsNone(self.gate.admit("what is a kalman filter", self.actor))
        self.assertIsNone(self.gate.admit("approve submit", self.actor))
        self.assertEqual(self.gate.conversing(), 0)
        # With her name the window opens as before.
        self.assertEqual(self.gate.admit("a i o s open you tube", self.actor), "open you tube")
        self.gate.acted()
        self.clock.now += FOLLOW_SECONDS - 1
        self.assertEqual(self.gate.admit("robotics", self.actor), "robotics")

    def test_simple_commands_need_no_name_and_follow_ups_after_her_name_need_none(self):
        self.assertEqual(self.gate.admit("open firefox", self.actor), "open firefox")
        self.assertEqual(self.gate.admit("a i o s open you tube", self.actor), "open you tube")
        self.clock.now += FOLLOW_SECONDS - 1
        self.assertEqual(self.gate.admit("search for robotics", self.actor), "search for robotics")
        # Past the conversation's quiet limit the name is needed again, except for a simple command (2026-11-14).
        self.clock.now += CONVERSATION_SECONDS + 1
        self.assertIsNone(self.gate.admit("open the second result", self.actor))
        self.assertEqual(self.gate.admit("scroll down", self.actor), "scroll down")

    def test_the_window_restarts_after_a_reply_but_free_words_do_not_extend_it(self):
        self.assertEqual(self.gate.admit("a i o s open you tube", self.actor), "open you tube")
        # Opening the page and saying so took longer than the window.
        self.clock.now += FOLLOW_SECONDS + 3
        self.gate.acted()
        self.clock.now += FOLLOW_SECONDS - 1
        self.assertEqual(self.gate.admit("robotics", self.actor), "robotics")
        self.gate.acted()
        self.clock.now += 2
        # "robotics" was free words: the window from the reply has run out, so talk nearby is ignored.
        self.assertIsNone(self.gate.admit("said something or new to", self.actor))

    def test_a_command_follow_up_keeps_the_window_open(self):
        self.gate.admit("a i o s open you tube", self.actor)
        self.gate.acted()
        self.clock.now += FOLLOW_SECONDS - 1
        self.assertEqual(self.gate.admit("scroll down", self.actor), "scroll down")
        self.clock.now += 5
        self.gate.acted()
        self.clock.now += FOLLOW_SECONDS - 1
        self.assertEqual(self.gate.admit("pause the video", self.actor), "pause the video")

    def test_a_conversation_takes_commands_without_the_name_until_quiet_and_never_other_talk(self):
        self.assertEqual(self.gate.admit("a i o s open you tube", self.actor), "open you tube")
        self.gate.acted()
        self.clock.now += FOLLOW_SECONDS + 5
        # After the short follow-up window: commands, sentences of commands and goals still need no name ...
        self.assertEqual(self.gate.admit("scroll down", self.actor), "scroll down")
        self.gate.acted()
        self.clock.now += CONVERSATION_SECONDS - 2
        self.assertEqual(self.gate.admit("open firefox and go to git hub", self.actor), "open firefox and go to git hub")
        self.gate.acted()
        self.clock.now += FOLLOW_SECONDS + 1
        self.assertEqual(self.gate.admit("autopilot play the second kalman filter video", self.actor),
                         "autopilot play the second kalman filter video")
        self.assertGreater(self.gate.conversing(), 0)
        # ... while talk nearby that is no command is ignored, and does not keep the conversation open.
        self.gate.acted()
        self.clock.now += FOLLOW_SECONDS + 1
        self.assertIsNone(self.gate.admit("so I told him the meeting moved", self.actor))
        self.clock.now += CONVERSATION_SECONDS
        self.assertEqual(self.gate.conversing(), 0)
        # Since 2026-11-14 a simple command needs no name after the conversation either (it was ignored before).
        self.assertEqual(self.gate.admit("scroll down", self.actor), "scroll down")

    def test_a_sentence_about_going_somewhere_is_no_command_in_the_conversation(self):
        for heard, admitted in (("and i go to paris tomorrow", None), ("a i go to mars", None),
                                ("open lichess", "open lichess"), ("and i open you tube", "open you tube")):
            with self.subTest(heard=heard):
                gate = Gate(self.clock)
                self.assertEqual(gate.admit("a i o s open you tube", self.actor), "open you tube")
                gate.acted()
                self.clock.now += FOLLOW_SECONDS + 1
                self.assertEqual(gate.admit(heard, self.actor), admitted)

    def test_other_words_before_an_open_of_any_other_name_make_talk_in_the_conversation(self):
        # The parser lets polite and filler words come before "open" or "go to" (the holds of 2026-10-28), so these
        # everyday sentences parse as an open of a name: a web search and a click, or here LibreOffice ("office").
        # Without the name they are talk; said with its verb first, or with the name, a place still opens.
        for heard, admitted in (("so i go to paris tomorrow", None), ("now go to the office", None),
                                ("can you go to the office", None), ("i think i go to paris", None),
                                ("and i go to amazon", None), ("so i go to amazon", None),
                                ("go to amazon", "go to amazon"), ("open reddit", "open reddit"),
                                ("go to the office", "go to the office"), ("can you open you tube", "can you open you tube"),
                                ("a i o s can you go to the office", "can you go to the office")):
            with self.subTest(heard=heard):
                gate = Gate(self.clock)
                self.assertEqual(gate.admit("a i o s open you tube", self.actor), "open you tube")
                gate.acted()
                self.clock.now += FOLLOW_SECONDS + 1
                self.assertEqual(gate.admit(heard, self.actor), admitted)

    def test_thats_all_ends_the_conversation(self):
        self.gate.admit("a i o s open you tube", self.actor)
        self.gate.acted()
        self.clock.now += FOLLOW_SECONDS + 1
        self.assertIsNone(self.gate.admit("that's all", self.actor))
        # After it a command needs her name again, unless it is a simple one (since 2026-11-14).
        self.assertIsNone(self.gate.admit("search for robotics", self.actor))
        self.assertEqual(self.gate.admit("scroll down", self.actor), "scroll down")
        self.assertEqual(self.gate.admit("a i o s search for robotics", self.actor), "search for robotics")

    def test_stop_always_works_and_the_name_alone_waits_for_the_command(self):
        self.assertEqual(self.gate.admit("stop", self.actor), "stop")
        self.assertIsNone(self.gate.admit("a i o s", self.actor))
        self.assertEqual(self.gate.admit("scroll down", self.actor), "scroll down")

    def test_dictation_and_waiting_answers_need_no_name(self):
        self.actor.field.drafting = True
        self.assertEqual(self.gate.admit("hello there", self.actor), "hello there")
        self.actor.field.drafting = False
        self.assertIsNone(self.gate.admit("approve submit", self.actor))
        self.actor.runtime.pending = object()
        self.assertEqual(self.gate.admit("approve", self.actor), "approve")
        self.assertEqual(self.gate.admit("reject", self.actor), "reject")
        self.assertIsNone(self.gate.admit("delete everything", self.actor))
        # While it waits, a simple command without her name does not act either: it would take the question's place,
        # and the next approve would grant it (review of 2026-11-14). With her name it does.
        self.assertIsNone(self.gate.admit("scroll down", self.actor))
        self.assertEqual(self.gate.admit("a i o s scroll down", self.actor), "scroll down")
        # Dictation too: while it waits, dictated words are not typed and cannot take its place; answers still count
        # (review round 2: a nearby "send it" replaced the person's own tier-3 question during dictation).
        self.actor.field.drafting = True
        self.assertIsNone(self.gate.admit("hello there", self.actor))
        self.assertIsNone(self.gate.admit("send it", self.actor))
        self.assertEqual(self.gate.admit("reject", self.actor), "reject")
        self.actor.runtime.pending = None
        self.assertEqual(self.gate.admit("hello there", self.actor), "hello there")
        self.actor.field.drafting = False

    def test_every_yes_and_no_the_actor_takes_answers_what_waits(self):
        # Review round 3: the VS Code and coding-agent questions take "yep", "yes in the editor", "correct" and "no it
        # is not" too (ptt._YES, ptt._NO); while something waits they pass without her name like "yes" and "no".
        self.actor.runtime.pending = object()
        for heard in ("yes", "yep", "yes it is", "yes in the editor", "correct", "no", "nope", "no it is not"):
            with self.subTest(heard=heard):
                self.assertEqual(self.gate.admit(heard, self.actor), heard)
        self.actor.runtime.pending = None

    def test_thats_all_is_typed_while_dictating_in_a_conversation(self):
        # Review round 3: dictated words are typed, "that's all" too, as on main; it ends the conversation only when
        # nothing is being dictated.
        self.assertEqual(self.gate.admit("a i o s open you tube", self.actor), "open you tube")
        self.gate.acted()
        self.actor.field.drafting = True
        self.assertEqual(self.gate.admit("that's all", self.actor), "that's all")
        self.actor.field.drafting = False
        self.assertGreater(self.gate.conversing(), 0)

    def test_thats_all_still_ends_the_conversation_while_something_waits(self):
        # Review round 4: with an approval waiting, "that's all" runs nothing and still ends the conversation and
        # the follow-up window, as on main; afterwards an unnamed sentence of commands does not act.
        self.assertEqual(self.gate.admit("a i o s open you tube", self.actor), "open you tube")
        self.gate.acted()
        self.actor.runtime.pending = object()
        self.assertIsNone(self.gate.admit("that's all", self.actor))
        self.actor.runtime.pending = None
        self.assertEqual(self.gate.conversing(), 0)
        self.assertIsNone(self.gate.admit("robotics", self.actor))
        self.assertIsNone(self.gate.admit("open firefox and go to git hub", self.actor))

    def test_approve_submit_needs_her_name_even_while_an_approval_waits(self):
        # Tier 3 (send, submit, push, delete) is never granted by speech that did not address her (SPEC Appendix A
        # R7; speech-03). Before the fix (24ad410) the bare words passed while anything waited.
        self.actor.runtime.pending = object()
        self.assertIsNone(self.gate.admit("approve submit", self.actor))
        self.assertEqual(self.gate.admit("hey layla approve submit", self.actor), "approve submit")
        # Not in the follow-up window or the conversation after a named command either, nor while dictating.
        self.assertEqual(self.gate.admit("hey layla open you tube", self.actor), "open you tube")
        self.gate.acted()
        self.assertIsNone(self.gate.admit("approve submit", self.actor))
        self.actor.field.drafting = True
        self.assertIsNone(self.gate.admit("approve submit", self.actor))

    def test_paused_hears_only_resume(self):
        # Paused still listens (2026-11-10 review), so resume needs the name: a television saying "resume listening"
        # no longer unpauses.
        self.actor.paused = True
        self.assertIsNone(self.gate.admit("open firefox", self.actor))
        self.assertIsNone(self.gate.admit("resume listening", self.actor))
        self.assertEqual(self.gate.admit("a i o s resume listening", self.actor), "resume listening")


class LoopTests(unittest.TestCase):
    def _loop(self, heard, ready=True, audio=b"x" * MIN_AUDIO_BYTES):
        desk, _firefox, _page = _desk()
        actor = _actor(desk)
        log = {"acted": [], "ignored": [], "recorded": 0, "keep_going": []}

        def record(keep_going):
            log["recorded"] += 1
            log["keep_going"].append(keep_going())
            return audio

        loop = HandsFree(
            record=record,
            decode=lambda _audio: heard,
            act=log["acted"].append,
            ignored=log["ignored"].append,
            ready=lambda: ready,
            actor=actor,
            sleep=lambda _seconds: None,
        )
        return loop, log

    def test_addressed_speech_acts_and_other_speech_is_shown_not_run(self):
        loop, log = self._loop("a i o s what is on my screen")
        self.assertEqual(loop.once(), "acted")
        self.assertEqual(log["acted"], ["what is on my screen"])
        loop, log = self._loop("the weather is nice")
        self.assertEqual(loop.once(), "ignored")
        self.assertEqual((log["acted"], log["ignored"]), ([], ["the weather is nice"]))

    def test_no_microphone_while_not_ready_and_short_sounds_are_dropped(self):
        loop, log = self._loop("a i o s open firefox", ready=False)
        self.assertEqual(loop.once(), "waiting")
        self.assertEqual(log["recorded"], 0)
        loop, log = self._loop("a i o s open firefox", audio=b"x" * 100)
        self.assertEqual(loop.once(), "silence")
        self.assertEqual(log["acted"], [])

    def test_unnamed_approve_submit_is_shown_and_runs_nothing(self):
        # A tier-3 question of the actor's own waits: "forget my tasks" deletes the stored tasks.
        desk, _firefox, _page = _desk()
        actor = _actor(desk, tasks=Path(tempfile.mkdtemp()) / "tasks.sqlite3")
        actor.tasks.create("t-1", "look", ["what windows are open"], [0], "voice")
        self.assertTrue(actor.accept("forget my tasks").startswith("Say approve submit"))
        acted: list[str] = []
        ignored: list[str] = []
        heard = ["approve submit"]

        def act(text: str) -> None:
            acted.append(actor.accept(text))

        loop = HandsFree(record=lambda _keep: b"x" * MIN_AUDIO_BYTES, decode=lambda _audio: heard[0], act=act,
                         ignored=ignored.append, ready=lambda: True, actor=actor, sleep=lambda _seconds: None)
        self.assertEqual(loop.once(), "ignored")
        self.assertEqual((acted, ignored, actor.tasks.count()), ([], ["approve submit"], 1))
        # Without a say callback the hint is not spoken; the window passes one (panel._hands_free_hint).
        heard[0] = "hey layla approve submit"
        self.assertEqual(loop.once(), "acted")
        self.assertEqual((acted, actor.tasks.count()), (["Deleted 1 stored tasks. The audit log is kept."], 0))

    def test_stopping_the_loop_tells_the_recorder_to_let_go(self):
        loop, log = self._loop("a i o s open firefox")
        loop.stop()
        loop.once()
        self.assertEqual(log["keep_going"], [False])
        self.assertFalse(loop.recording)


class DefaultTests(unittest.TestCase):
    def test_listening_without_the_button_is_the_default_and_the_window_says_so(self):
        from voice_os.lifecycle import hands_free_wanted
        from voice_os.panel import intro_text, next_hint, talk_label

        self.assertTrue(hands_free_wanted({}))
        self.assertTrue(hands_free_wanted({"hands_free": True}))
        # A saved choice to hold the button is kept.
        self.assertFalse(hands_free_wanted({"hands_free": False}))
        self.assertIn("No button needed", intro_text(True))
        # Since 2026-11-14 simple commands need no name; others still start with it, then none for 30 seconds.
        self.assertIn("need no name until 30 seconds of quiet", intro_text(True).replace("\n", " "))
        self.assertIn("Simple commands such as “open Firefox”", intro_text(True))
        self.assertNotIn("Hold", intro_text(True))
        # The big button turns listening on and off; holding it is gone (Ahmad, 2026-11-01).
        self.assertTrue(talk_label(True).startswith("Listening"))
        self.assertEqual(talk_label(False), "Start listening")
        self.assertIn("what can I say", next_hint(True))
        self.assertIn("Start listening", intro_text(False))


class DirectPhraseTests(unittest.TestCase):
    def test_every_phrase_that_acts_without_her_name_is_simple(self):
        """Over every fixed command phrase, judged with constants of this test's own (not the module's): what acts
        without her name (handsfree.direct) is one of the window's controls, or plans to tier 0 or 1 from its words with
        no click, no writing, no recipe, nothing that changes data and no tier bound at run time other than the keys
        said (Ahmad's "safe direct", 2026-11-14, and review round 2)."""
        from voice_os.handsfree import direct
        from voice_os.installcap import browser_capabilities
        from voice_os.parse import command_phrases, strip_aios
        from voice_os.ptt import COMPOSE, WRITE_INTO
        from voice_os.recipes import recipe
        from voice_os.runtime import plan
        from voice_os.task import Task

        controls = {"what can i say", "help", "pause listening", "hands free on", "hands free off", "hands free mode",
                    "hands free mode on", "hands free mode off", "enable hands free", "disable hands free",
                    "go hands free", "always listen"}
        clicks = {"click_control", "click_hint", "click_pointer"}
        changes_data = {"discard_change", "cancel_agent_job", "cancel_agent_pipeline", "copy_selection",
                        "summarize_page", "summarize_it"}
        keys_said = {"key_action", "press_keys"}
        table = browser_capabilities()
        acting = [phrase for phrase in sorted(set(command_phrases())) if direct(phrase)]
        wrong = []
        for phrase in acting:
            if phrase in controls or phrase.startswith("help with "):
                continue
            task = plan(strip_aios(phrase), library=None)
            if (not isinstance(task, Task) or task.risk > 1 or phrase in {"new email", "write an email", "gmail compose"}
                    or COMPOSE.match(phrase) or WRITE_INTO.match(phrase) or recipe(strip_aios(phrase)) is not None):
                wrong.append(phrase)
                continue
            for step in task.steps:
                capability = table[step.capability]
                bound_later = capability.bind is not None or bool(capability.bound_arguments)
                if (step.capability in clicks or step.capability in changes_data or "memory" in capability.effects
                        or (step.capability == "page_control" and step.arguments.get("action") == "close_tab")
                        or (capability.tier_of is not None and bound_later and step.capability not in keys_said)):
                    wrong.append(phrase)
        self.assertEqual(wrong, [])
        # Not a count pinned to the grammar (config/spoken-names.txt adds phrases): enough simple commands act.
        self.assertGreater(len(acting), 300)
        for phrase in ("open firefox", "scroll down", "zoom in", "pause the video", "what can i say", "hands free off"):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, acting)


class LampTests(unittest.TestCase):
    def test_the_lamp_after_an_action_says_what_its_records_say(self):
        from voice_os.panel import outcome_lamp

        self.assertEqual(outcome_lamp([], "Hello."), "")
        self.assertEqual(outcome_lamp([{"capability": "launch_application", "verified": True, "outcome": "Firefox is open."}],
                                      "Firefox is open."), "Done")
        self.assertEqual(outcome_lamp([{"capability": "click_control", "verified": False, "approval": "pending",
                                        "outcome": "Say approve submit to click the send control.", "evidence": "waiting"}],
                                      "Say approve submit to click the send control."), "Approval")
        self.assertEqual(outcome_lamp([{"capability": "click_control", "verified": False, "approval": "not_required",
                                        "outcome": "I clicked save.", "evidence": "nothing changed after click"}],
                                      "I clicked save."), "Unconfirmed")
        self.assertEqual(outcome_lamp([{"capability": "launch_application", "verified": False, "approval": "cancelled",
                                        "outcome": "Stopped.", "evidence": "cancelled"}], "Stopped."), "Stopped")


class SegmentTests(unittest.TestCase):
    def test_speech_is_cut_from_the_quiet_around_it(self):
        audio = segment([QUIET] * 5 + [LOUD] * 6 + [QUIET] * 10, threshold=800)
        self.assertEqual(len(audio) // 3200, 16)
        self.assertEqual(segment([QUIET] * 40, threshold=800), b"")
        turns = iter([True, True, False])
        self.assertEqual(segment([LOUD] * 40, threshold=800, keep_going=lambda: next(turns, False)), b"")


class Screen:
    def __init__(self, words):
        self.words_list = words
        self.reads = 0

    def words_private(self, wid):
        self.reads += 1
        return self.words_list


def _word(text, left, top, line):
    return Word(text, left, top, 8 * len(text), 16, 95.0, line)


def _sentence(text, top, line):
    left = 40
    found = []
    for token in text.split():
        found.append(_word(token, left, top, line))
        left += 8 * len(token) + 8
    return found


PAGE_WORDS = _sentence("Installation guide", 200, (1, 1, 1)) + _sentence("Run the installer once.", 240, (2, 1, 1)) + _sentence(
    "token: abc123secret", 280, (3, 1, 1)
)


class AwarenessTests(unittest.TestCase):
    def test_what_is_on_my_screen_names_the_window_its_words_and_the_rest(self):
        desk, firefox, _page = _desk()
        screen = Screen(PAGE_WORDS)
        actor = _actor(desk, screen=screen)
        said = actor.accept("what is on my screen")
        self.assertTrue(said.startswith("Firefox is in front, showing Install notes. It reads: Installation guide"), said)
        self.assertIn("Also open: VS Code.", said)
        self.assertNotIn("abc123secret", said)
        record = actor.runtime.audit.records[-1]
        self.assertTrue(record["verified"])
        self.assertNotIn("Installation", record["outcome"])
        self.assertEqual(actor.accept("what windows are open"), "2 windows: Firefox, VS Code.")

    def test_describe_my_screen_uses_the_local_model_with_secrets_replaced(self):
        from tests.test_assistant import FakeAssistant
        from voice_os.assistant import Answer

        desk, _firefox, _page = _desk()
        local = FakeAssistant(answer=Answer(text="An installation guide.", model="qwen3:0.6b", stop_reason="end_turn"))
        actor = _actor(desk, screen=Screen(PAGE_WORDS), local_model=local)
        self.assertEqual(actor.accept("describe my screen"), "An installation guide.")
        prompt = local.prompts[0]
        self.assertIn("Program in front: Firefox", prompt)
        self.assertIn("Run the installer once.", prompt)
        self.assertNotIn("abc123secret", prompt)
        self.assertTrue(actor.runtime.audit.records[-1]["verified"])

    def test_the_screen_line_and_the_window_list(self):
        desk, _firefox, _page = _desk()
        self.assertEqual(screen_line(desk), "Screen: Firefox, Install notes")
        self.assertEqual(open_windows(desk), ["Firefox", "VS Code"])


class TierThreeLoopTests(unittest.TestCase):
    """The real Actor behind the real Gate, through the loop: "forget my tasks" waits at tier 3 (approve submit), so
    a grant shows as "Deleted 1 stored tasks." and an empty store. Every turn below is one stretch of speech."""

    HINT = "Say Layla, approve submit. Nothing has been sent."

    def _loop(self):
        desk, _firefox, _page = _desk()
        actor = _actor(desk, tasks=Path(tempfile.mkdtemp()) / "tasks.sqlite3")
        actor.tasks.create("t-1", "look", ["what windows are open"], [0], "voice")
        clock = Clock()
        log: dict[str, list[str]] = {"said": [], "ignored": [], "hints": []}
        heard: list[str] = []

        def act(text: str) -> None:
            log["said"].append(actor.accept(text))

        loop = HandsFree(record=lambda _keep: b"x" * MIN_AUDIO_BYTES, decode=lambda _audio: heard.pop(0), act=act,
                         ignored=log["ignored"].append, ready=lambda: True, actor=actor, gate=Gate(clock),
                         sleep=lambda _seconds: None, say=log["hints"].append)

        def turn(words: str) -> str:
            heard.append(words)
            return loop.once()

        return actor, clock, log, turn

    def _waiting(self, actor, turn) -> None:
        self.assertEqual(turn("hey layla forget my tasks"), "acted")
        self.assertTrue(actor.approvals.waiting() is not None and actor.approvals.waiting().tier == 3)

    def test_unnamed_tier_3_words_are_refused_however_the_actor_would_clean_them(self):
        # Review of 2026-11-11: the gate compared the raw words, and the actor's own cleaning (strip " ?.!", drop a
        # leading "i" or "a") turned "i approve submit" into a tier-3 grant in the follow-up window, the
        # conversation and after the name alone.
        for words in ("approve submit", "i approve submit", "a approve submit", "approve submit.", "approve submit?"):
            for where in ("follow-up", "conversation", "after the name alone"):
                with self.subTest(words=words, where=where):
                    actor, clock, log, turn = self._loop()
                    self._waiting(actor, turn)
                    if where in {"follow-up", "conversation"}:
                        self.assertEqual(turn("hey layla what windows are open"), "acted")
                        clock.now += 1 if where == "follow-up" else FOLLOW_SECONDS + 5
                    else:
                        turn("layla")
                    if where == "after the name alone" and words == "approve submit":
                        continue  # the name was said: test_the_name_alone_then_approve_submit_grants
                    self.assertEqual(turn(words), "ignored")
                    self.assertEqual(actor.tasks.count(), 1)
                    self.assertFalse(any(said.startswith("Deleted") for said in log["said"]), log["said"])
                    self.assertEqual(log["hints"], [self.HINT])

    def test_name_like_sounds_and_other_wake_words_do_not_name_tier_3(self):
        for words in ("and i approve submit", "a i approve submit", "ios approve submit", "a i o s approve submit",
                      "computer approve submit", "hey os approve submit"):
            with self.subTest(words=words):
                actor, _clock, log, turn = self._loop()
                self._waiting(actor, turn)
                _clock.now += CONVERSATION_SECONDS + 1
                self.assertEqual(turn(words), "ignored")
                self.assertEqual((actor.tasks.count(), log["hints"]), (1, [self.HINT]))

    def test_her_name_grants_tier_3(self):
        for words in ("hey layla approve submit", "layla approve submit", "hi layla approve submit."):
            with self.subTest(words=words):
                actor, clock, log, turn = self._loop()
                self._waiting(actor, turn)
                clock.now += CONVERSATION_SECONDS + 1
                self.assertEqual(turn(words), "acted")
                self.assertEqual((log["said"][-1], actor.tasks.count(), log["hints"]),
                                 ("Deleted 1 stored tasks. The audit log is kept.", 0, []))

    def test_the_name_alone_then_approve_submit_grants(self):
        actor, clock, log, turn = self._loop()
        self._waiting(actor, turn)
        clock.now += CONVERSATION_SECONDS + 1
        self.assertEqual(turn("layla"), "ignored")
        clock.now += 2
        self.assertEqual(turn("approve submit"), "acted")
        self.assertEqual((log["said"][-1], actor.tasks.count()), ("Deleted 1 stored tasks. The audit log is kept.", 0))
        # The name alone counts for the next words only.
        actor.tasks.create("t-2", "look", ["what windows are open"], [0], "voice")
        self._waiting(actor, turn)
        clock.now += CONVERSATION_SECONDS + 1
        turn("layla")
        turn("what is the weather like")
        self.assertEqual(turn("approve submit"), "ignored")
        self.assertEqual(actor.tasks.count(), 1)

    def test_her_own_hint_cannot_grant_and_is_said_once_per_request(self):
        # The hint holds a whole named grant ("Say Layla, approve submit."): an echo of her own voice heard just after
        # it must not grant, so tier 3 is refused for ECHO_GUARD_SECONDS after the hint ends (round-2 review).
        actor, clock, log, turn = self._loop()
        self._waiting(actor, turn)
        clock.now += CONVERSATION_SECONDS + 1
        self.assertEqual(turn("approve submit"), "ignored")
        self.assertEqual(log["hints"], [self.HINT])
        clock.now += 1
        self.assertEqual(turn("hey layla approve submit"), "ignored")
        self.assertEqual(actor.tasks.count(), 1)
        # The same request waits: unnamed words again are shown, with no second hint.
        self.assertEqual(turn("approve submit"), "ignored")
        self.assertEqual(log["hints"], [self.HINT])
        clock.now += 3
        self.assertEqual(turn("hey layla approve submit"), "acted")
        self.assertEqual((log["said"][-1], actor.tasks.count()), ("Deleted 1 stored tasks. The audit log is kept.", 0))

    def test_a_new_request_gets_its_own_hint(self):
        actor, clock, log, turn = self._loop()
        self._waiting(actor, turn)
        clock.now += CONVERSATION_SECONDS + 1
        turn("approve submit")
        clock.now += 3
        self.assertEqual(turn("hey layla reject"), "acted")
        self._waiting(actor, turn)
        clock.now += CONVERSATION_SECONDS + 1
        turn("approve submit")
        self.assertEqual(log["hints"], [self.HINT, self.HINT])

    def test_no_hint_when_nothing_of_tier_3_waits(self):
        actor, clock, log, turn = self._loop()
        self.assertEqual(turn("approve submit"), "ignored")
        self.assertEqual((log["hints"], log["ignored"]), ([], ["approve submit"]))


if __name__ == "__main__":
    unittest.main()
