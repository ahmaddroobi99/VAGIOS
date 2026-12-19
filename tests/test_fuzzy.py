"""Misheard commands (voice_os.fuzzy) and the actor's "Did you mean …?" (voice_os.ptt).

Near misses map to the command meant, ordinary sentences to nothing, the tier and a short list decide what runs
unasked, and yes, no, other words and time end a question. Fakes stand in for the desktop; every actor here has
a fake launcher, so nothing starts on the real computer.
"""

from __future__ import annotations

import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

import voice_os.pagecontrol as pagecontrol
import voice_os.parse as parsing
from tests.test_controls import PageDesk, _actor
from tests.test_dictation import _actor as _dictation_actor, _firefox
from voice_os import controls, fuzzy, packs, ptt
from voice_os.appcatalog import NO_SUCH_APP, REMOTE, SHARING, SYSTEM
from voice_os.files import FileLibrary
from voice_os.parse import Command
from voice_os.registry import CAPABILITIES
from voice_os.runtime import plan

NEAR = {
    "scroll town": "scroll down",
    "scroll dawn": "scroll down",
    "next tap": "next tab",
    "previous tap": "previous tab",
    "close this tub": "close this tab",
    "clothes this tab": "close this tab",
    "read the result": "read the results",
    "volume op": "volume up",
    "paws the video": "pause the video",
    "reload the bage": "reload the page",
    "open fire fogs": "open firefox",
    "open mouse pad": "open mousepad",
    "open termnal": "open terminal",
    "open vs cold": "open vs code",
    "open cloud code": "open claude code",
    "play the turd video": "play the third video",
    "play the second fideo": "play the second video",
    "skip ahead tree minutes": "skip ahead three minutes",
    "volume to forty per cent": "volume to forty percent",
    "what is on my desk top": "what is on my desktop",
    "open the lab projects folder on my desk top": "open the lab projects folder on my desktop",
    "open classroom os in vs cold": "open classroom os in vs code",
    "find installation on the bage": "find installation on the page",
    "paws": "pause",
}
# Dictation, chat, and phrases whose meaning is recorded (tests/fixtures/parse-golden.json): never corrected.
ORDINARY = (
    "hello world this is a test", "the meeting is at three pm tomorrow", "open your mind to new ideas",
    "open the door for me please", "thank you", "good morning", "how are you today", "i will call you back later",
    "let me think about it", "that sounds good to me", "can you hear me", "see you tomorrow",
    "the weather is nice today", "i need to buy milk and bread", "please send me the report by friday",
    "my name is ahmad", "we should go to the beach", "the kalman filter estimates the state",
    "robots are learning to walk", "i love jazz piano", "dinner is ready", "where did i put my keys",
    "it is raining outside", "happy birthday to you", "never mind", "not now", "hold on a second", "okay thanks",
    "sounds good", "no problem", "i am back", "excuse me", "good night", "what a beautiful day", "see you later",
    "do not open firefox", "make me a sandwich", "open calculator", "can you open calculator", "open gimp",
    "open reddit", "open stack overflow", "focus explorer", "go to line forty two", "go to tab three", "hello",
    "beach", "cats", "again", "banana split", "open the file ../etc/passwd", "open my secrets folder", "music",
    "cooking pasta", "stephen wolfram", "close the door", "open the window", "turn on the light", "go home",
    # Short phrases of two or three words: the ones the actor does correct, since longer ones go to the planner.
    "next time", "close call", "the end", "go away", "come back", "hold on", "good job", "read more", "stop it",
    "back up", "show me", "go ahead", "why not", "all right", "well done", "slow down", "calm down", "turn down",
    "next stop", "close the shop", "read the room", "play the radio", "open up",
)


def _planner(phrase: str):
    return plan(phrase, FileLibrary(roots=()))


class SoundTests(unittest.TestCase):
    def test_words_the_small_model_trades_share_a_key(self):
        for left, right in (("town", "down"), ("dawn", "down"), ("tap", "tab"), ("tub", "tab"), ("third", "turd"),
                            ("three", "tree"), ("paws", "pause"), ("bage", "page"), ("op", "up"),
                            ("cloud", "claude"), ("terminal", "termnal")):
            with self.subTest(pair=(left, right)):
                self.assertEqual(fuzzy.sound(left), fuzzy.sound(right))
        self.assertEqual(fuzzy.sound("town"), "TN")
        self.assertNotEqual(fuzzy.sound("hello"), fuzzy.sound("help"))
        self.assertNotEqual(fuzzy.sound("calculator"), fuzzy.sound("calendar"))

    def test_a_word_that_sounds_the_same_costs_least(self):
        self.assertEqual(fuzzy.word_cost("down", "down"), 0.0)
        self.assertLess(fuzzy.word_cost("town", "down"), fuzzy.word_cost("town", "up"))
        self.assertTrue(fuzzy.alike("town", "down"))
        self.assertTrue(fuzzy.alike("cold", "code"))
        self.assertFalse(fuzzy.alike("calculator", "calendar"))
        self.assertFalse(fuzzy.alike("has", "pause"))

    def test_a_leading_vowel_is_a_syllable_not_a_sound_heard_wrong(self):
        # The key keeps a vowel only at the start (A): "editor" (ATR) is "door" (TR) with a syllable more, so they
        # are not alike though their keys are one edit apart; nor are "open" (APN) and "reopen" (RPN).
        self.assertEqual((fuzzy.sound("door"), fuzzy.sound("editor")), ("TR", "ATR"))
        for heard, known in (("door", "editor"), ("editor", "door"), ("pen", "open"), ("open", "reopen")):
            with self.subTest(pair=(heard, known)):
                self.assertFalse(fuzzy.alike(heard, known))
        # A consonant heard wrong, added or lost is still alike: "west" for "list", "cause" for "close".
        for heard, known in (("west", "list"), ("cause", "close"), ("cold", "code"), ("town", "down")):
            with self.subTest(pair=(heard, known)):
                self.assertTrue(fuzzy.alike(heard, known))
        self.assertIsNone(fuzzy.suggest("close the door"))
        for heard, meant in (("cause the menu", "close the menu"), ("west every command", "list every command")):
            with self.subTest(heard=heard):
                found = fuzzy.suggest(heard)
                self.assertEqual(found.phrase if found is not None else None, meant)


class SuggestTests(unittest.TestCase):
    def test_near_misses_map_to_the_command_meant(self):
        for heard, meant in NEAR.items():
            with self.subTest(heard=heard):
                found = fuzzy.suggest(heard)
                assert found is not None
                self.assertEqual(found.phrase, meant)

    def test_one_word_off_by_sound_is_sure_and_anything_more_is_not(self):
        for heard in ("scroll town", "next tap", "play the turd video", "open mouse pad",
                      "open the lab projects folder on my desk top"):
            with self.subTest(heard=heard):
                found = fuzzy.suggest(heard)
                assert found is not None
                self.assertTrue(found.sure)
        # Not the same sound key, a word added, one word alone, or letters too far apart ("top" for "tab").
        for heard in ("clothes this tab", "read the result", "open vs cold", "paws", "close this top", "next tip",
                      "go big", "skip it"):
            with self.subTest(heard=heard):
                found = fuzzy.suggest(heard)
                assert found is not None
                self.assertFalse(found.sure)

    def test_ordinary_sentences_and_unknown_programs_map_to_nothing(self):
        self.assertGreaterEqual(len(ORDINARY), 30)
        for heard in ORDINARY:
            with self.subTest(heard=heard):
                self.assertIsNone(fuzzy.suggest(heard))

    def test_one_word_stands_for_two_only_when_each_of_them_is_heard_in_it(self):
        # The key drops vowels and merges a repeated sound, so "date" adds nothing to "the" (both T, and "the
        # date" is T) and "ai" nothing to "meta": "that" is not "the date", "meet" is not "meta ai", and "the"
        # is not "the edit".
        for heard in ("what is that", "what is death", "what is tea", "open meet", "open the menu"):
            with self.subTest(heard=heard):
                self.assertIsNone(fuzzy.suggest(heard))
        # Two words that each sound in the pair still join or split: "fire fogs" is "firefox".
        for heard, meant in (("open fire fogs", "open firefox"), ("open mouse pad", "open mousepad"),
                             ("volume to forty per cent", "volume to forty percent"),
                             ("what is on my desk top", "what is on my desktop")):
            with self.subTest(heard=heard):
                found = fuzzy.suggest(heard)
                assert found is not None
                self.assertEqual((found.phrase, found.sure), (meant, True))

    def test_known_phrases_negations_and_never_offered_words_map_to_nothing(self):
        for heard in ("scroll down", "yes", "no", "stop", "approve", "approve submit", "",
                      "do not scroll town", "never scroll town", "approve submet", "a prove", "reject it",
                      "sent it", "submit the farm", "stop a i o s", "download the you block origin extensions"):
            with self.subTest(heard=heard):
                self.assertIsNone(fuzzy.suggest(heard))

    def test_every_stop_word_of_the_actor_is_never_offered(self):
        # Only the person stops: "stop riding" is not asked as "stop writing", which halts everything on a yes.
        self.assertLessEqual(ptt._STOP | ptt._STOP_WRITING, fuzzy._NEVER)
        for heard in ("stop riding", "stop righting", "stop rating", "stop dictating please"):
            with self.subTest(heard=heard):
                self.assertIsNone(fuzzy.suggest(heard))

    def test_the_universe_holds_forms_and_never_an_answer_or_an_install(self):
        known = fuzzy.universe()
        forms = {item.words for item in known if item.meaning is None}
        self.assertIn(("play", "the", fuzzy.ORD, "video"), forms)
        self.assertIn(("volume", "to", fuzzy.NUM, "percent"), forms)
        # From the desktop folders pack's planner commands (voice_os.packs).
        self.assertIn(("open", "the", fuzzy.NAME, "folder", "on", "my", "desktop"), forms)
        # A phrase whose number is a slot is offered only as its form.
        self.assertNotIn(("volume", "to", "fifty", "percent"), {item.words for item in known})
        for item in known:
            with self.subTest(phrase=item.phrase):
                self.assertNotIn(item.words[0], {"approve", "reject", "yes", "no", "download", "install", "submit",
                                                 "send"})
                self.assertNotIn("aios", item.words)
                self.assertNotIn(" ".join(item.words), {"stop", "cancel", "cancel everything"})
                # A grammar lead-in is no command by itself.
                self.assertNotEqual(item.words[-1], "for")

    def test_a_packs_phrases_join_the_universe_when_it_is_read(self):
        def match(phrase: str) -> packs.Match:
            return ("list_desktop", {}) if phrase == "show the zebra board" else None

        probe = packs.Pack("probe", (), match, phrases=lambda: ("show the zebra board",))

        def caches() -> None:
            for cached in (fuzzy.universe, fuzzy._index, fuzzy._known_texts, parsing._command_set):
                cached.cache_clear()

        self.assertIsNone(fuzzy.suggest("show the zebra bored"))
        self.addCleanup(caches)
        with mock.patch.object(packs, "_loaded", (*packs.packs(), probe)):
            caches()
            found = fuzzy.suggest("show the zebra bored")
            assert found is not None
            self.assertEqual((found.phrase, found.sure), ("show the zebra board", True))
            self.assertEqual(fuzzy.decide(found, _planner, CAPABILITIES), fuzzy.RUN)


class DecideTests(unittest.TestCase):
    def _decide(self, heard: str) -> str:
        found = fuzzy.suggest(heard)
        assert found is not None
        return fuzzy.decide(found, _planner, CAPABILITIES)

    def test_only_a_sure_suggestion_of_tier_zero_or_one_runs_unasked(self):
        for heard in ("scroll town", "page town", "previous tap", "new tap", "volume op", "skip ahead tree minutes",
                      "maximize the windo", "what is the volum"):
            with self.subTest(heard=heard):
                self.assertEqual(self._decide(heard), fuzzy.RUN)
        self.assertEqual(self._decide("read the result"), fuzzy.ASK)
        # close_window is tier 2: asked even when sure.
        found = fuzzy.suggest("close this windo")
        assert found is not None and found.sure and found.phrase == "close this window"
        self.assertEqual(fuzzy.decide(found, _planner, CAPABILITIES), fuzzy.ASK)
        # "click send" is tier 3: never offered at all.
        found = fuzzy.suggest("click sent")
        assert found is not None and found.phrase == "click send"
        self.assertEqual(fuzzy.decide(found, _planner, CAPABILITIES), "")
        # Letters too far apart for a sure suggestion: asked.
        self.assertEqual(self._decide("go big"), fuzzy.ASK)

    def test_what_names_leaves_ends_writes_or_asks_a_model_is_asked_even_when_sure(self):
        # Opens, focuses or switches by name; leaves or reloads the page; closes; clicks a result; writes the
        # clipboard; opens a section by name; sends the page to a model. All tier 1 or less, all asked.
        for heard in ("open mouse pad", "open cloud code", "open termnal", "open the termnal", "open fire fogs",
                      "focus termnal", "focus mouse pad", "go back to you tub", "reload the bage", "refresh the bage",
                      "go fore ward", "close this tub", "the turd one", "copy dat", "my drife",
                      "summarize this bage"):
            with self.subTest(heard=heard):
                found = fuzzy.suggest(heard)
                assert found is not None
                self.assertTrue(found.sure)
                self.assertEqual(fuzzy.decide(found, _planner, CAPABILITIES), fuzzy.ASK)
        # "kaggle" and "google" share a sound key: a new name can sound like a known one.
        self.assertEqual(fuzzy.sound("kaggle"), fuzzy.sound("google"))

    def test_what_may_run_unasked_is_a_short_list_of_tier_zero_or_one_capabilities(self):
        for name in fuzzy._UNASKED:
            with self.subTest(capability=name):
                self.assertIn(name, CAPABILITIES)
                self.assertLessEqual(CAPABILITIES[name].tier, 1)
        page = fuzzy._UNASKED[controls.PAGE]
        assert page is not None
        self.assertLessEqual(page[1], controls.PAGE_ACTIONS)
        self.assertTrue(page[1].isdisjoint({"back", "forward", "reload", "close_tab"}))
        self.assertTrue(fuzzy.unasked(controls.PAGE, {"action": "down"}))
        self.assertFalse(fuzzy.unasked(controls.PAGE, {"action": "reload"}))
        self.assertTrue(fuzzy.unasked(controls.WINDOW, {"action": "maximize", "window": "this"}))
        self.assertFalse(fuzzy.unasked(controls.WINDOW, {"action": "maximize", "window": "firefox"}))
        self.assertFalse(fuzzy.unasked(controls.MENU, {"action": "open", "menu": "file"}))
        self.assertFalse(fuzzy.unasked("launch_application", {"app": "firefox"}))
        self.assertFalse(fuzzy.unasked(controls.COPY, {}))

    def test_the_actors_own_phrases_are_asked_and_refusals_and_dead_forms_are_not_offered(self):
        def made(phrase: str, filled: bool = False) -> fuzzy.Suggestion:
            return fuzzy.Suggestion(phrase, "heard", 0.99, 0.99, 1, True, filled=filled)

        self.assertEqual(fuzzy.decide(made("pause"), _planner, CAPABILITIES), fuzzy.ASK)
        self.assertEqual(fuzzy.decide(made("shut down the computer"), _planner, CAPABILITIES), "")
        # A filled form with no plan names nothing that runs, and an open with no plan would only say "I cannot
        # open that." again. (Both were "open calculator", which the web pack now opens: see below.)
        self.assertEqual(fuzzy.decide(made("open the door for me please", filled=True), _planner, CAPABILITIES), "")
        self.assertEqual(fuzzy.decide(made("open the editor"), _planner, CAPABILITIES), "")
        # Changed on purpose: since the web pack, "open calculator" opens the calculator app, or finds it on the
        # web (open_web_place): a name, so asked, never run unasked.
        self.assertEqual(fuzzy.decide(made("open calculator"), _planner, CAPABILITIES), fuzzy.ASK)


class ActorTests(unittest.TestCase):
    def setUp(self):
        self._wait = pagecontrol.TITLE_WAIT
        pagecontrol.TITLE_WAIT = 0.2
        self.addCleanup(setattr, pagecontrol, "TITLE_WAIT", self._wait)
        self.spawned: list[tuple[str, ...]] = []
        self.desk = PageDesk()
        # An empty application menu, never this computer's: "open <name>" looks names up there (voice_os.appcatalog).
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.empty = Path(folder.name)
        self.actor = self._hermetic(_actor(self.desk, spawn=self._spawn))

    def _hermetic(self, actor):
        actor.runtime.application_dirs = (self.empty,)
        actor.runtime.home = self.empty
        return actor

    def _spawn(self, argv):
        self.spawned.append(tuple(argv))
        return None

    def test_a_sure_tier_one_suggestion_runs_and_says_what_was_understood(self):
        said = self.actor.accept("scroll town")
        self.assertEqual(said, "I heard 'scroll town' as 'scroll down'. Scrolled down.")
        self.assertEqual(self.desk.scrolls, [(10, True)])
        record = self.actor.runtime.audit.records[-1]
        self.assertEqual((record["capability"], record["verified"]), ("page_control", True))
        self.assertIsNone(self.actor.suggested)
        self.assertEqual(self.actor.accept("what did you hear"), "I heard scroll town.")

    def test_a_program_name_heard_wrong_is_asked_then_opened_by_its_real_name(self):
        def spawn(argv):
            self.spawned.append(tuple(argv))
            self.desk.add("xfce4-terminal", "Voice OS terminal")

        actor = self._hermetic(_actor(self.desk, spawn=spawn))
        self.assertEqual(actor.accept("open termnal"), "Did you mean open terminal? Say yes or no.")
        self.assertEqual(self.spawned, [])
        self.assertEqual(actor.accept("yes"), "Terminal is open.")
        self.assertEqual(self.spawned[0][0], "xfce4-terminal")
        # A name that sounds like nothing known is not asked about. "open the editor" is refused as before; "open
        # calculator" (changed on purpose) is the web pack's own guess since its merge, an installed app or else a
        # web search, which this actor has no screen for. Neither starts anything more.
        self.assertEqual(actor.accept("open the editor"), "I cannot open that.")
        said = actor.accept("open calculator")
        self.assertFalse(said.startswith(("Did you mean", "I heard")), said)
        self.assertIn("calculator", said)
        self.assertEqual(len(self.spawned), 1)
        self.assertIsNone(actor.suggested)

    def test_a_name_no_app_has_is_asked_as_the_program_it_sounds_like(self):
        # "open the <name>" looks the name up among the installed apps (voice_os.appcatalog). When none has it, the
        # words may be a misheard command, as after "I cannot open that.": asked, and yes opens the program meant.
        self.assertEqual(self.actor.accept("open the fire fogs"), "Did you mean open the firefox? Say yes or no.")
        self.assertEqual(self.actor.accept("yes"), "Firefox is open.")
        self.assertIsNone(self.actor.suggested)
        # A name that sounds like nothing known keeps the lookup's own answer; after a question, no runs nothing.
        self.assertEqual(self.actor.accept("open the zebra"), "There is no app called zebra on this computer.")
        self.assertIsNone(self.actor.suggested)
        self.assertEqual(self.actor.accept("open the fire fogs"), "Did you mean open the firefox? Say yes or no.")
        self.assertEqual(self.actor.accept("no"), "Nothing ran. Say the command again.")
        # The never list's refusals and a web search's result list are answers, not dead ends.
        self.assertEqual(self.actor.accept("open the transmission"), SHARING)
        self.assertIsNone(self.actor.suggested)
        for said in (SHARING, SYSTEM, REMOTE,
                     "No result names zebra. The first results are: one. Say open the first result to open one."):
            with self.subTest(said=said):
                self.assertFalse(ptt._dead_end(said))
        self.assertTrue(ptt._dead_end(NO_SUCH_APP + "zebra on this computer."))
        self.assertEqual(self.spawned, [])

    def test_a_suggestion_that_is_not_sure_waits_for_yes(self):
        self.assertEqual(self.actor.accept("clothes this tab"), "Did you mean close this tab? Say yes or no.")
        self.assertEqual(self.desk.keys, [])
        self.assertEqual(self.actor.next_step(), "Say yes to close this tab, or no.")
        # "yes" runs the phrase by the normal path: tier 2 since I-3, so it asks first.
        self.assertEqual(self.actor.accept("yes"), "Say approve to Close this tab.")
        self.assertEqual(self.desk.keys, [])
        self.assertEqual(self.actor.accept("approve"), "Closed the tab.")
        self.assertEqual(self.desk.keys, ["ctrl+w"])
        self.assertIsNone(self.actor.suggested)

    def test_no_or_other_words_drop_the_suggestion_and_nothing_runs(self):
        self.assertEqual(self.actor.accept("clothes this tab"), "Did you mean close this tab? Say yes or no.")
        self.assertEqual(self.actor.accept("no"), "Nothing ran. Say the command again.")
        self.assertEqual(self.actor.accept("yes"), "I did not catch that.")
        self.assertEqual(self.actor.accept("clothes this tab"), "Did you mean close this tab? Say yes or no.")
        self.assertEqual(self.actor.accept("scroll down"), "Scrolled down.")
        self.assertEqual(self.actor.accept("yes"), "I did not catch that.")
        self.assertEqual(self.desk.keys, [])
        self.assertEqual(self.actor.accept("clothes this tab"), "Did you mean close this tab? Say yes or no.")
        self.assertEqual(self.actor.accept("stop"), "Stopped.")
        self.assertIsNone(self.actor.suggested)

    def test_a_suggestion_expires_after_twenty_seconds(self):
        self.actor.accept("clothes this tab")
        assert self.actor.suggested is not None
        phrase, until, heard = self.actor.suggested
        self.assertEqual((phrase, heard), ("close this tab", ""))
        self.assertAlmostEqual(until - time.monotonic(), fuzzy.SUGGEST_SECONDS, delta=1.0)
        self.actor.suggested = (phrase, time.monotonic() - 0.1, heard)
        self.assertNotIn("close this tab", self.actor.next_step())
        self.assertEqual(self.actor.accept("yes"), "That question expired. Say the command again.")
        self.assertEqual(self.desk.keys, [])

    def test_a_tier_two_command_heard_wrong_is_asked_then_still_waits_for_approve(self):
        desk = PageDesk()
        actor = self._hermetic(_actor(desk, spawn=self._spawn))
        self.assertEqual(actor.accept("close this windo"), "Did you mean close this window? Say yes or no.")
        said = actor.accept("yes")
        self.assertIn("approve", said.lower())
        self.assertIsNotNone(actor.runtime.pending)
        # While an approval is pending nothing is suggested.
        self.assertEqual(actor.accept("scroll town"), "Say approve or reject.")
        self.assertIsNone(actor.suggested)

    def test_goals_for_the_planner_and_unknown_programs_are_left_as_they_were(self):
        # Four words or more go to the planner (voice_os.planning.looks_like_task), as before.
        self.assertEqual(self.actor.accept("play the turd video"), "I did not catch that.")
        self.assertEqual(self.actor.accept("make me a sandwich"), "I did not catch that.")
        self.assertEqual(self.actor.accept("open the door for me please"), "I cannot open that.")
        # A greeting is greeted back (voice_os.presence, 2026-12-19), never guessed at.
        self.assertTrue(self.actor.accept("hello").endswith("What can I do for you?"))
        # A question as common as any: never "Did you mean what is the date?".
        self.assertEqual(self.actor.accept("what is that"), "I did not catch that.")
        self.assertIsNone(self.actor.suggested)
        self.assertEqual(self.desk.keys, [])
        self.assertEqual(self.spawned, [])

    def test_no_suggestion_while_dictating(self):
        desk, _wid, _panel, page = _firefox()
        actor = _dictation_actor(desk)
        actor.accept("start dictation")
        self.assertEqual(actor.accept("scroll town"), "Wrote that.")
        self.assertEqual(page.text, "Scroll town")
        self.assertIsNone(actor.suggested)

    def test_no_suggestion_during_a_task_on_a_topic_page_or_in_a_brainstorm(self):
        said = "I did not catch that."
        self.actor.agent_steps = ["scroll town"]
        self.assertEqual(self.actor._suggest("scroll town", said), said)
        self.actor.agent_steps = []
        self.actor.site_mode = "web"
        self.assertEqual(self.actor._suggest("scroll town", said), said)
        self.actor.site_mode = ""
        self.actor.session = "ideas"
        self.assertEqual(self.actor._suggest("scroll town", said), said)
        self.actor.session = ""
        # Any question of the approvals broker that waits.
        self.actor.approvals.ask("actor", capability="close_window", arguments={}, tier=2, summary="Close it?",
                                 seconds=30.0)
        self.assertEqual(self.actor._suggest("scroll town", said), said)
        self.actor.approvals.cancel()
        self.assertIsNone(self.actor.suggested)
        self.assertEqual(self.desk.scrolls, [])
        self.assertEqual(self.actor.accept("scroll town"), "I heard 'scroll town' as 'scroll down'. Scrolled down.")

    def test_a_guess_at_a_new_name_is_asked_first_and_no_runs_the_guess(self):
        # The web pack's search for an unknown place (open_web_place) is faked: parse names it, the runtime
        # records what it was asked to run.
        guessed = {"open fire fogs", "open lichess"}
        real_parse, real_command = parsing.parse, self.actor.runtime.command
        ran: list[str] = []

        def parse(text: str) -> Command:
            return Command("action", name="open_web_place", target=text[5:]) if text in guessed else real_parse(text)

        def command(text: str) -> str:
            ran.append(text)
            return "Searched the web for it." if text in guessed else real_command(text)

        self.actor.runtime.command = command
        with mock.patch("voice_os.ptt.parse", parse):
            self.assertEqual(self.actor.accept("open fire fogs"), "Did you mean open firefox? Say yes or no.")
            self.assertEqual(ran, [])
            self.assertEqual(self.actor.accept("no"), "Searched the web for it.")
            self.assertEqual(ran, ["open fire fogs"])
            self.assertIsNone(self.actor.suggested)
            self.assertEqual(self.actor.accept("open fire fogs"), "Did you mean open firefox? Say yes or no.")
            self.actor.accept("yes")
            self.assertEqual(ran[-1], "open firefox")
            # A name that sounds like nothing known goes straight to the search.
            self.assertEqual(self.actor.accept("open lichess"), "Searched the web for it.")
            self.assertEqual(ran[-1], "open lichess")
            self.assertIsNone(self.actor.suggested)
            # A guess answered after twenty seconds runs nothing.
            self.actor.accept("open fire fogs")
            assert self.actor.suggested is not None
            phrase, _until, heard = self.actor.suggested
            self.actor.suggested = (phrase, time.monotonic() - 0.1, heard)
            count = len(ran)
            self.assertEqual(self.actor.accept("no"), "That question expired. Say the command again.")
            self.assertEqual(len(ran), count)
        self.assertEqual(self.spawned, [])

    def test_what_a_suggested_phrase_says_is_not_corrected_again(self):
        made = {"ccc ddd": fuzzy.Suggestion("eee fff", "ccc ddd", 0.9, 0.9, 1, True, cost=0.2),
                "eee fff": fuzzy.Suggestion("ccc ddd", "eee fff", 0.9, 0.9, 1, True, cost=0.2)}
        asked: list[str] = []

        def suggest(heard: str) -> fuzzy.Suggestion | None:
            asked.append(heard)
            return made.get(heard)

        with mock.patch.object(fuzzy, "suggest", suggest), mock.patch.object(fuzzy, "decide", lambda *_: fuzzy.RUN):
            said = self.actor.accept("ccc ddd")
        self.assertEqual(said, "I heard 'ccc ddd' as 'eee fff'. I did not catch that.")
        self.assertEqual(asked, ["ccc ddd"])
        self.assertFalse(self.actor.correcting)

    def test_a_dry_run_previews_the_command_understood(self):
        actor = self._hermetic(_actor(PageDesk(), dry_run=True, spawn=self._spawn))
        said = actor.accept("scroll town")
        self.assertTrue(said.startswith("I heard 'scroll town' as 'scroll down'. "), said)
        self.assertNotEqual(said, "I heard 'scroll town' as 'scroll down'. Scrolled down.")


if __name__ == "__main__":
    unittest.main()
