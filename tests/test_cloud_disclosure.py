"""I-1: the person's words and a page's text reach a cloud model only after a question that names the provider and
says what is sent (Ahmad, 2026-11-16: "Ask every time"; docs/gios/phase-c/I1_CLOUD_DISCLOSURE.md).

Six capabilities send today at tier 0 or 1 with no question: ``choose_option`` and ``open_best`` (the person's words,
and search results while ``cloud_page_text`` is on), ``find_folder`` and ``open_folder_for`` (the person's words),
``summarize_page`` and ``summarize_it`` (the page's title and text). The tests marked ``GAP`` show that on the code
before the fix. Each is a strict expected failure, and only a failed check of this file's own counts as the expected
one: the test classes raise ``Gap`` for a failed check (unittest's ``failureException``), so a bare ``assert`` inside
Voice OS, a broken fixture or any other error fails the run. The fix removes each marker; a marker left on a test that
passes fails the run (strict).

Run them with pytest; ``pytest --runxfail tests/test_cloud_disclosure.py`` runs the marked tests as ordinary ones and
shows how each fails. unittest alone ignores the markers and reports the 16 marked tests as failures.
Every model here is a fake: nothing reaches a network or a paid model.
"""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import pytest

from tests.test_assistant import FakeAssistant
from tests.test_autonomy import Scripted
from tests.test_browse import NOTES, BrowserDesk, BrowserScreen, _browser, sentence
from tests.test_choose import RESULTS, _web
from tests.test_folderpick import _home
from tests.test_m1 import Desk
from tests.test_remember import MemoryTestCase
from tests.test_routes import _cloud
from voice_os.assistant import Answer
from voice_os.cancel import CancelToken
from voice_os.choose import LIKES
from voice_os.codehelp import run_summarize_page
from voice_os.handsfree import Gate
from voice_os.llm import ModelChain
from voice_os.ptt import Actor
from voice_os.report import AgentSettings

FLASH = "OpenRouter deepseek/deepseek-v4.1-flash"
SUMMARY = "It explains how to install the program."


class Gap(AssertionError):
    """A failed check of this file's own: the only failure a GAP marker expects."""


GAP = pytest.mark.xfail(strict=True, raises=Gap,
                        reason="I-1 (before the fix): sent to a cloud model at tier 0 or 1 with no question")


class Cloud(FakeAssistant):
    """A cloud provider's stand-in (voice_os.report.is_cloud reads ``cloud``); its label names the provider."""

    label = FLASH
    cloud = True


class Local(FakeAssistant):
    label = "qwen3 on this computer"
    cloud = False


class CloudScripted(Scripted):
    label = FLASH


def _settings(**changes: object) -> mock._patch[object]:
    return mock.patch("voice_os.report.load_settings", return_value=AgentSettings(**changes))  # type: ignore[arg-type]


def _summary(model: object, **actor: object) -> tuple[BrowserDesk, BrowserScreen, Actor]:
    desk, screen, made = _browser(["Install notes"], {"Install notes": NOTES}, agent_model=model, **actor)
    return desk, screen, made


def _sent(model: object) -> str:
    prompts = getattr(model, "prompts", [])
    return f"the cloud model got {len(prompts)} request(s){': ' + repr(prompts[0][:120]) if prompts else ''}"


def _folders(model: object, *, read_only: bool = False) -> tuple[Actor, list[tuple[str, ...]]]:
    """As tests/test_folderpick.py's actor, with the read-only switch."""
    desk = Desk()
    spawned: list[tuple[str, ...]] = []

    def spawn(argv: list[str]) -> None:
        spawned.append(tuple(argv))
        desk.add("thunar", f"{argv[-1].rsplit('/', 1)[-1]} - Thunar")

    actor = Actor(desk, CancelToken(), spawn=spawn, agent_model=model, read_only=read_only)
    actor.runtime.home = _home()
    return actor, spawned


class PageSummaryTests(unittest.TestCase):
    """"summarize this page" (summarize_page, tier 0) sends the page's title and up to 6,000 characters of its text."""

    failureException = Gap

    @GAP
    def test_a_cloud_summary_asks_first_naming_the_provider_and_the_page_and_sends_after_approve(self):
        cloud = Cloud(answer=Answer(text=SUMMARY, model="deepseek", stop_reason="end_turn"))
        _desk, _screen, actor = _summary(cloud)
        with _settings(cloud_page_text=True):
            asked = actor.accept("summarize this page")
            self.assertTrue(asked.startswith("Say approve to send "), f"no question first; said {asked!r}; "
                                                                       f"{_sent(cloud)}")
            self.assertIn("OpenRouter", asked)
            self.assertIn("title and text", asked)
            self.assertEqual(cloud.prompts, [])
            self.assertEqual(actor.accept("approve"), f"Install notes. {SUMMARY}")
        self.assertEqual(len(cloud.prompts), 1)
        self.assertIn("Run the installer once.", cloud.prompts[0])
        record = actor.runtime.audit.records[-1]
        self.assertEqual((record["capability"], record["tier"], record["approval"]), ("summarize_page", 2, "spoken"))

    @GAP
    def test_a_rejected_summary_sends_nothing(self):
        cloud = Cloud(answer=Answer(text=SUMMARY, model="deepseek", stop_reason="end_turn"))
        _desk, _screen, actor = _summary(cloud)
        with _settings(cloud_page_text=True):
            first = actor.accept("summarize this page")
            actor.accept("reject")
        self.assertEqual(cloud.prompts, [], f"said {first!r}; {_sent(cloud)}")

    @GAP
    def test_read_only_mode_sends_no_page_text_to_a_cloud_model(self):
        cloud = Cloud(answer=Answer(text=SUMMARY, model="deepseek", stop_reason="end_turn"))
        _desk, _screen, actor = _summary(cloud, read_only=True)
        with _settings(cloud_page_text=True):
            said = actor.accept("summarize this page")
        self.assertEqual(cloud.prompts, [], f"said {said!r}; {_sent(cloud)}")

    @GAP
    def test_providers_that_changed_after_the_question_get_nothing(self):
        cloud = Cloud(answer=Answer(text=SUMMARY, model="deepseek", stop_reason="end_turn"))
        local = Local(answer=Answer(text="A local summary.", model="qwen3", stop_reason="end_turn"))
        _desk, _screen, actor = _summary(ModelChain([cloud, local]))
        with _settings(cloud_page_text=True):
            asked = actor.accept("summarize this page")
            self.assertTrue(asked.startswith("Say approve to send "), f"no question first; said {asked!r}; "
                                                                       f"{_sent(cloud)}")
            cloud.key = ""  # the key is gone before the answer: the route is not the one asked about
            said = actor.accept("approve")
        self.assertIn("sent nothing", said)
        self.assertEqual((cloud.prompts, local.prompts), ([], []))

    @GAP
    def test_a_page_that_changed_after_the_question_is_not_sent(self):
        cloud = Cloud(answer=Answer(text=SUMMARY, model="deepseek", stop_reason="end_turn"))
        desk, screen, actor = _summary(cloud)
        # The other page has words of its own, so only the binding to the page asked about can keep them here.
        screen.page_words["Bank statement"] = sentence("Account 4417 balance 2,310 dollars", 200, (1, 1, 1))
        with _settings(cloud_page_text=True):
            asked = actor.accept("summarize this page")
            self.assertTrue(asked.startswith("Say approve to send "), f"no question first; said {asked!r}; "
                                                                       f"{_sent(cloud)}")
            desk._show("Bank statement")  # another page in that tab before the answer
            said = actor.accept("approve")
        self.assertIn("changed since you asked", said)
        self.assertEqual(cloud.prompts, [])

    @GAP
    def test_a_summary_run_without_a_bound_route_sends_nothing_to_a_cloud_model(self):
        # Fail closed: a run that no question bound to a cloud route (a direct call) keeps the text on this computer.
        cloud = Cloud(answer=Answer(text=SUMMARY, model="deepseek", stop_reason="end_turn"))
        desk = BrowserDesk(["Notes - Mozilla Firefox"])
        ctx = SimpleNamespace(agent_model=cloud, local_model=None, desktop=desk, notes={}, cancel=CancelToken(),
                              screen=BrowserScreen(desk, {"Notes - Mozilla Firefox": NOTES}))
        with _settings(cloud_page_text=True):
            said = run_summarize_page({}, ctx)
        self.assertEqual(cloud.prompts, [], f"said {said!r}; {_sent(cloud)}")

    def test_a_local_route_summarizes_at_once_and_the_cloud_gets_nothing(self):
        # Unchanged by the fix: the first ready model runs here, so nothing is asked and nothing leaves.
        cloud = Cloud(key="", answer=Answer(text="unused", model="deepseek", stop_reason="end_turn"))
        local = Local(answer=Answer(text=SUMMARY, model="qwen3", stop_reason="end_turn"))
        _desk, _screen, actor = _summary(ModelChain([cloud, local]))
        with _settings(cloud_page_text=True):
            said = actor.accept("summarize this page")
        self.assertEqual(said, f"Install notes. {SUMMARY}")
        self.assertEqual(cloud.prompts, [])
        self.assertIn("Run the installer once.", local.prompts[0])
        self.assertEqual(actor.runtime.audit.records[-1]["tier"], 0)

    def test_with_cloud_page_text_off_nothing_is_sent_and_the_local_model_is_not_asked(self):
        # Unchanged by the fix: no question, no cloud request, and the local model behind the cloud one is not asked
        # either; the page's own key sentences when it has any (this one has none), else why not. A real CloudModel
        # with a fake transport, as tests/test_routes.py:143-155 uses for the same rule through a direct call.
        seen: list[str] = []
        with tempfile.TemporaryDirectory() as folder:
            groq = _cloud("groq", Path(folder) / "usage.jsonl", seen)
            local = Local(answer=Answer(text="A local summary.", model="qwen3", stop_reason="end_turn"))
            _desk, _screen, actor = _summary(ModelChain([groq, local]))
            with _settings(cloud_page_text=False):
                said = actor.accept("summarize this page")
        self.assertEqual(said, "Summarizing needs a language model: sending page text to a cloud model is off in "
                               "config/agent.txt (cloud_page_text). Say read this page instead.")
        self.assertEqual((seen, local.prompts), ([], []))


class RememberedPageTests(MemoryTestCase):
    """"summarize it" (summarize_it, tier 0): the page opened last, while it is in front."""

    failureException = Gap

    @GAP
    def test_summarize_it_asks_first_naming_the_provider_and_the_page(self):
        model = CloudScripted(SUMMARY, cloud=True)
        actor = self.actor(model)
        with _settings(cloud_page_text=True):
            actor.accept("open the second result")
            asked = actor.accept("summarize it")
        self.assertTrue(asked.startswith("Say approve to send "), f"no question first; said {asked!r}; "
                                                                   f"{_sent(model)}")
        self.assertIn("OpenRouter", asked)
        self.assertIn("title and text", asked)
        self.assertEqual(model.prompts, [])


class ChoiceTests(unittest.TestCase):
    """"which one is about …" (choose_option, tier 0) and "open the one about …" (open_best, tier 1) over search
    results in Firefox: the person's words always, and the results while cloud_page_text is on."""

    failureException = Gap

    @GAP
    def test_choosing_among_search_results_asks_first_naming_the_provider_the_words_and_the_results(self):
        model = CloudScripted({"pick": 1, "why": "It explains the basics."}, cloud=True)
        actor, _desk, world, patches = _web(model)
        with patches, _settings(cloud_choice_text=False, cloud_page_text=True):
            asked = actor.accept("which one is about control")
        self.assertTrue(asked.startswith("Say approve to send "), f"no question first; said {asked!r}; "
                                                                   f"{_sent(model)}")
        self.assertIn("OpenRouter", asked)
        self.assertIn("words", asked)
        self.assertIn("results", asked)
        self.assertEqual(model.prompts, [])

    @GAP
    def test_the_words_alone_are_asked_about_too(self):
        # With both switches off only the words would go (voice_os.options.choose); they are the person's own.
        model = CloudScripted({"prefer": ["control"], "avoid": []}, cloud=True)
        actor, _desk, world, patches = _web(model)
        with patches, _settings(cloud_choice_text=False, cloud_page_text=False):
            asked = actor.accept("which one is about control")
        self.assertTrue(asked.startswith("Say approve to send "), f"no question first; said {asked!r}; "
                                                                   f"{_sent(model)}")
        self.assertIn("words", asked)
        self.assertNotIn("results", asked)
        self.assertEqual(model.prompts, [])

    @GAP
    def test_only_the_data_the_question_named_is_sent(self):
        # Bound with the approval: the results stay here when the question named only the words, even if the switch
        # that lets them go is turned on before the answer.
        model = CloudScripted({"prefer": ["control"], "avoid": []}, cloud=True)
        actor, _desk, world, patches = _web(model)
        with patches:
            with _settings(cloud_choice_text=False, cloud_page_text=False):
                asked = actor.accept("which one is about control")
            self.assertTrue(asked.startswith("Say approve to send "), f"no question first; said {asked!r}; "
                                                                       f"{_sent(model)}")
            self.assertNotIn("results", asked)
            with _settings(cloud_choice_text=False, cloud_page_text=True):
                actor.accept("approve")
        self.assertEqual(len(model.prompts), 1)
        for title in RESULTS:
            self.assertNotIn(title, model.prompts[0])

    @GAP
    def test_choose_for_me_names_the_remembered_words_before_it_sends_them(self):
        # "choose for me" plans with no words of its own; it sends what the person said they like earlier.
        model = CloudScripted({"pick": 2, "why": "It explains Kalman filters."}, cloud=True)
        actor, _desk, world, patches = _web(model)
        actor.runtime.notes[LIKES] = "kalman filters"
        with patches, _settings(cloud_choice_text=False, cloud_page_text=True):
            asked = actor.accept("choose for me")
        self.assertTrue(asked.startswith("Say approve to send "), f"no question first; said {asked!r}; "
                                                                   f"{_sent(model)}")
        self.assertIn("kalman filters", asked)
        self.assertEqual(model.prompts, [])

    @GAP
    def test_open_the_one_about_asks_first_and_after_approve_sends_once_and_opens(self):
        model = CloudScripted({"pick": 4, "why": "It is about robot arms."}, cloud=True)
        actor, _desk, world, patches = _web(model)
        with patches, _settings(cloud_choice_text=False, cloud_page_text=True):
            asked = actor.accept("open the one about robot arms")
            self.assertTrue(asked.startswith("Say approve to send "), f"no question first; said {asked!r}; "
                                                                       f"{_sent(model)}; opened {world.picks}")
            self.assertEqual((model.prompts, world.picks), ([], []))
            actor.accept("approve")
        # The pick inside open_best is the approved send: the cloud model is asked once, and the pick opens.
        self.assertEqual(len(model.prompts), 1)
        self.assertEqual(world.picks, ["Robot arm kinematics - Wikipedia"])

    @GAP
    def test_hands_free_words_without_the_name_send_nothing_to_a_cloud_model(self):
        # "which one is about robots" is one of the 9 fixed phrases that act without her name today (I-1). Whether
        # it then needs the name or asks is the fix's choice; either way nothing leaves before an approve.
        model = CloudScripted({"pick": 4, "why": "It is about robot arms."}, cloud=True)
        actor, _desk, world, patches = _web(model)
        gate = Gate()
        with patches, _settings(cloud_choice_text=False, cloud_page_text=True):
            heard = gate.admit("which one is about robots", actor)
            said = actor.accept(heard) if heard is not None else ""
        self.assertEqual(model.prompts, [], f"admitted {heard!r}; said {said!r}; {_sent(model)}")

    def test_a_local_model_chooses_at_once_from_the_results(self):
        # Unchanged by the fix: a model that runs here sees the results with no question.
        model = Scripted({"pick": 1, "why": "It explains the basics."})
        actor, _desk, world, patches = _web(model)
        with patches, _settings(cloud_choice_text=False, cloud_page_text=True):
            said = actor.accept("which one is about control")
        self.assertTrue(said.startswith("I would pick number 1"), said)
        self.assertIn("PID control explained simply", model.prompts[0])


class FolderTests(unittest.TestCase):
    """"which folder has …" (find_folder, tier 0) and "open the folder for …" (open_folder_for, tier 1): the
    person's words, and the folder list only with cloud_choice_text."""

    failureException = Gap

    @GAP
    def test_which_folder_asks_first_naming_the_provider_and_the_words(self):
        model = CloudScripted({"prefer": ["robot", "simulation"], "avoid": []}, cloud=True)
        actor, spawned = _folders(model)
        with _settings(cloud_choice_text=False):
            asked = actor.accept("which folder has my robotics work")
        self.assertTrue(asked.startswith("Say approve to send "), f"no question first; said {asked!r}; "
                                                                   f"{_sent(model)}")
        self.assertIn("OpenRouter", asked)
        self.assertIn("words", asked)
        self.assertEqual(model.prompts, [])

    @GAP
    def test_open_the_folder_for_asks_before_it_sends_or_opens_anything(self):
        model = CloudScripted({"prefer": ["robot", "simulation"], "avoid": []}, cloud=True)
        actor, spawned = _folders(model)
        with _settings(cloud_choice_text=False):
            asked = actor.accept("open the folder for my robotics work")
        self.assertTrue(asked.startswith("Say approve to send "), f"no question first; said {asked!r}; "
                                                                   f"{_sent(model)}; opened {spawned}")
        self.assertEqual((model.prompts, spawned), ([], []))

    @GAP
    def test_read_only_mode_sends_no_words_to_a_cloud_model(self):
        model = CloudScripted({"prefer": ["robot", "simulation"], "avoid": []}, cloud=True)
        actor, _spawned = _folders(model, read_only=True)
        with _settings(cloud_choice_text=False):
            said = actor.accept("which folder has my robotics work")
        self.assertEqual(model.prompts, [], f"said {said!r}; {_sent(model)}")


if __name__ == "__main__":
    unittest.main()
